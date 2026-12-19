#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Shared helpers for querying and parsing Google's lightweight XHTML SERP
using the adtest preview parameters (no session cookies, no browser).

Proxy configuration is completely optional and read from environment variables
or a local `.env` file (auto-loaded without extra dependencies):
  - PROXY_URL: static proxy URL (e.g. http://USERNAME:PASSWORD@proxy.example.com:8080)
  - PROXY_URL_TEMPLATE: sticky-session template supporting {slot} and {attempt}
"""
from __future__ import annotations

import os
import re
import time
import unicodedata
import uuid
import warnings
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence
from urllib.parse import parse_qs, urlencode, urlparse

import requests
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

try:
    from curl_cffi import requests as creq
except ImportError:
    creq = None

ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "output"

# Static consent cookie only — no session cookies (SID/NID/SOCS/DV) are required.
CONSENT_COOKIE = "CONSENT=YES+;"

UA_DESKTOP_CHROME = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/146.0.0.0 Safari/537.36"
)
UA_IPHONE_SAFARI = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1"
)

DEFAULT_DEVICES = [
    "SonyEricssonK800i",
    "SonyEricssonK750i",
    "SonyEricssonK810i",
    "Nokia6230",
]

COUNTRY_HOSTS = [
    "www.google.es",
    "www.google.de",
    "www.google.co.uk",
    "www.google.com.mx",
    "www.google.fr",
    "www.google.it",
    "www.google.com.ar",
    "www.google.com.co",
    "www.google.com.pe",
    "www.google.cl",
]

_ACCEPT_LANG_MAP = {
    "es": "es-ES,es;q=0.9",
    "en": "en-US,en;q=0.9",
    "de": "de-DE,de;q=0.9",
    "fr": "fr-FR,fr;q=0.9",
    "it": "it-IT,it;q=0.9",
    "pt": "pt-BR,pt;q=0.9",
}


def load_dotenv(path: Optional[Path] = None) -> Dict[str, str]:
    """Load KEY=VALUE pairs from a local .env file without overriding existing env vars."""
    env_path = path or (ROOT / ".env")
    loaded: Dict[str, str] = {}
    if not env_path.is_file():
        return loaded

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        if key and key not in os.environ:
            os.environ[key] = val
            loaded[key] = val
    return loaded


def accept_language_for(hl: str = "es") -> str:
    """Derive a sensible Accept-Language header from Google's hl parameter."""
    code = (hl or "en").strip().lower()
    if not code:
        return "en-US,en;q=0.9"
    if code in _ACCEPT_LANG_MAP:
        return _ACCEPT_LANG_MAP[code]
    if "-" in code:
        base = code.split("-", 1)[0]
        return f"{code},{base};q=0.9"
    return f"{code},{code};q=0.9,en;q=0.8"


def norm(text: str) -> str:
    """Normalize text for stable deduplication (lowercase, ASCII, alphanumeric tokens)."""
    cleaned = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"\W+", " ", cleaned).strip()


def result_key(title: str, display_url: str) -> str:
    """Stable identity key across requests (unlike the ephemeral /url?q= token)."""
    return f"{norm(title)}|{norm(display_url)}"


def compare_keys(base_keys: Sequence[str], other_keys: Sequence[str]) -> Dict[str, Any]:
    """Compare two lists of result keys for set overlap and order identity."""
    base_list = list(base_keys or [])
    other_list = list(other_keys or [])
    a, b = set(base_list), set(other_list)
    union = a | b
    return {
        "common": len(a & b),
        "only_a": len(a - b),
        "only_b": len(b - a),
        "jaccard": round(len(a & b) / len(union), 3) if union else None,
        "exact_set": a == b,
        "same_order": base_list == other_list,
    }


def resolve_proxies(
    proxy_url: Optional[str] = None,
    slot: Optional[str] = None,
    attempt: int = 0,
) -> Optional[Dict[str, str]]:
    """Build a requests/curl_cffi proxies dict from explicit arg or env vars.

    Returns None when no proxy is configured (direct connection).
    """
    if proxy_url:
        return {"http": proxy_url, "https": proxy_url}

    template = os.environ.get("PROXY_URL_TEMPLATE", "").strip()
    if template:
        resolved_slot = slot or uuid.uuid4().hex[:10]
        url = template.format(slot=resolved_slot, attempt=attempt)
        return {"http": url, "https": url}

    env_proxy = os.environ.get("PROXY_URL", "").strip()
    if env_proxy:
        return {"http": env_proxy, "https": env_proxy}

    return None


def build_url(
    q: str = "rust webview2",
    host: str = "www.google.com",
    path: str = "/search",
    hl: str = "es",
    lr: str = "",
    start: int = 0,
    device: str = "SonyEricssonK800i",
    gbv: bool = False,
    adtest: bool = True,
) -> str:
    """Construct a Google SERP URL for the XHTML preview format."""
    args = [
        ("q", q),
        ("sca_esv", "1"),
        ("hl", hl),
        ("lr", lr),
        ("cr", ""),
        ("ie", "utf8"),
        ("oe", "utf8"),
    ]
    if start:
        args.append(("start", str(start)))
    if gbv:
        args.append(("gbv", "1"))
    if adtest:
        args += [("adtest", "on"), ("adtest-useragent", device), ("adtest", "preview")]
    return f"https://{host}{path}?" + urlencode(args)


def parse_serp(html: str) -> Dict[str, Any]:
    """Parse Google's lightweight XHTML mobile SERP (div.zMzFAb cards)."""
    out: Dict[str, Any] = {
        "results": [],
        "notices": [],
        "title": "",
        "challenge": False,
        "xhtml": False,
        "update_browser": False,
        "page_indicator": None,
        "text_head": "",
    }
    if not html:
        return out

    low = html.lower()
    out["xhtml"] = html.lstrip().startswith("<?xml")
    out["update_browser"] = "actualiza tu navegador" in low or "update your browser" in low
    if "enablejs" in low or "sg_ss" in low:
        out["challenge"] = True
        return out

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", XMLParsedAsHTMLWarning)
        soup = BeautifulSoup(html, "lxml")
    results: List[Dict[str, str]] = []
    notices: List[str] = []

    for card in soup.select("div.zMzFAb"):
        a = card.select_one("a.fuLhoc")
        t = card.select_one("span.CVA68e")
        href = a.get("href", "") if a else ""
        if not (a and t and href.startswith("/url?")):
            txt = " ".join(card.get_text(" ", strip=True).split())
            if txt and len(notices) < 2:
                notices.append(txt[:220])
            continue

        q_token = (parse_qs(urlparse(href).query).get("q") or [""])[0]
        if not q_token:
            continue

        disp = card.select_one("span.dXDvrc span.fYyStc")
        sn = card.select_one("span.FrIlee span.fYyStc:not(.YVIcad)") or card.select_one("span.FrIlee")
        title = " ".join(t.get_text(" ", strip=True).split())[:200]
        display_url = (" ".join(disp.get_text(" ", strip=True).split()) if disp else "")[:140]
        snippet = (" ".join(sn.get_text(" ", strip=True).split()) if sn else "")[:240]

        results.append(
            {
                "title": title,
                "display_url": display_url,
                "snippet": snippet,
                "q_token": q_token[:400],
                "href": href,
                "key": result_key(title, display_url),
            }
        )

    out["results"] = results
    out["notices"] = notices
    out["title"] = (soup.title.get_text(" ", strip=True) if soup.title else "")[:120]
    full_text = " ".join(soup.get_text(" ", strip=True).split())
    out["text_head"] = full_text[:160]

    match = re.search(r"(?:P[aá]gina|Page)\s+(\d+)", full_text)
    out["page_indicator"] = int(match.group(1)) if match else None
    return out


def http_get(
    url: str,
    kind: str = "curl",
    client_value: str = "chrome",
    proxies: Optional[Dict[str, str]] = None,
    timeout: int = 22,
    accept_language: Optional[str] = None,
    hl: str = "es",
) -> Dict[str, Any]:
    """Perform a single HTTP GET using either requests or curl_cffi."""
    t0 = time.perf_counter()
    lang_header = accept_language or accept_language_for(hl)

    if kind == "requests":
        headers = {
            "Accept": "*/*",
            "Accept-Language": lang_header,
            "Cookie": CONSENT_COOKIE,
        }
        if client_value:
            headers["User-Agent"] = client_value
        session = requests.Session()
        session.trust_env = False
        try:
            r = session.get(url, headers=headers, proxies=proxies, timeout=timeout)
            return {
                "status": int(r.status_code),
                "final_url": str(r.url),
                "html": r.text,
                "seconds": round(time.perf_counter() - t0, 2),
                "error": "",
            }
        except Exception as exc:
            return {
                "status": 0,
                "final_url": "",
                "html": "",
                "seconds": round(time.perf_counter() - t0, 2),
                "error": f"{type(exc).__name__}: {str(exc)[:100]}",
            }
        finally:
            session.close()

    if creq is None:
        raise RuntimeError("curl_cffi is not installed. Run: pip install -r requirements.txt")

    session = creq.Session(impersonate=client_value or "chrome")
    try:
        r = session.get(
            url,
            headers={"Accept": "*/*", "Cookie": CONSENT_COOKIE},
            proxies=proxies,
            timeout=timeout,
        )
        return {
            "status": int(r.status_code),
            "final_url": str(r.url),
            "html": r.text,
            "seconds": round(time.perf_counter() - t0, 2),
            "error": "",
        }
    except Exception as exc:
        return {
            "status": 0,
            "final_url": "",
            "html": "",
            "seconds": round(time.perf_counter() - t0, 2),
            "error": f"{type(exc).__name__}: {str(exc)[:100]}",
        }
    finally:
        session.close()


def fetch_with_retries(
    url: str,
    kind: str = "curl",
    client_value: str = "chrome",
    want_results: bool = True,
    tries: int = 3,
    proxy_url: Optional[str] = None,
    slot: Optional[str] = None,
    rotate_slot_on_retry: bool = True,
    sleep_between: float = 0.25,
    hl: str = "es",
    accept_language: Optional[str] = None,
) -> Dict[str, Any]:
    """Fetch and parse a SERP URL, retrying on blocks or empty pages."""
    last: Optional[Dict[str, Any]] = None
    for attempt in range(tries):
        effective_slot = (
            uuid.uuid4().hex[:10]
            if (slot is None or rotate_slot_on_retry)
            else slot
        )
        proxies = resolve_proxies(proxy_url=proxy_url, slot=effective_slot, attempt=attempt)
        raw = http_get(
            url,
            kind=kind,
            client_value=client_value,
            proxies=proxies,
            hl=hl,
            accept_language=accept_language,
        )
        parsed = parse_serp(raw.get("html", ""))
        valid = len(parsed["results"])
        blocked = (
            bool(raw.get("error"))
            or raw["status"] != 200
            or "/sorry/" in raw.get("final_url", "")
            or parsed["challenge"]
        )
        empty_bad = want_results and valid == 0

        last = {
            "url": url,
            "status": raw["status"],
            "final_url": raw.get("final_url", ""),
            "attempts": attempt + 1,
            "seconds": raw["seconds"],
            "bytes": len(raw.get("html", "")),
            "valid": valid,
            "challenge": parsed["challenge"],
            "xhtml": parsed["xhtml"],
            "update_browser": parsed["update_browser"],
            "title": parsed["title"],
            "page_indicator": parsed["page_indicator"],
            "notices": parsed["notices"],
            "text_head": parsed["text_head"],
            "results": parsed["results"],
            "keys": [x["key"] for x in parsed["results"]],
            "html": raw.get("html", ""),
            "error": raw.get("error", ""),
        }
        if not blocked and not empty_bad:
            return last
        if attempt + 1 < tries:
            time.sleep(sleep_between)

    return last or {"status": 0, "attempts": tries, "valid": 0, "results": [], "keys": [], "error": "no data"}


# Automatically load a local .env file if present (never overrides OS env vars).
load_dotenv()
