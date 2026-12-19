#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quick CLI to query Google's lightweight XHTML SERP without session cookies
or a headless browser using the adtest preview parameters.

Supports single-page fetches and multi-page pagination (past the page-3 login
wall) with automatic deduplication by normalized title|display_url.

Examples:
  python quick_search.py "rust webview2"
  python quick_search.py "rust webview2" --pages 5 --delay 0.5
  python quick_search.py "rust webview2" --path /xhtml --start 20
  python quick_search.py "rust webview2" --host www.google.es --gbv --json
  python quick_search.py "artificial intelligence" --hl en --client requests --device Nokia6230
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from typing import Any, Dict, List

from common import UA_DESKTOP_CHROME, build_url, fetch_with_retries


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch Google's lightweight XHTML SERP with adtest=preview (no cookies, no browser)."
    )
    parser.add_argument("query", help="Search query string")
    parser.add_argument("--host", default="www.google.com", help="Google host (e.g. www.google.es, www.google.de)")
    parser.add_argument("--path", default="/search", choices=["/search", "/xhtml"], help="Endpoint path")
    parser.add_argument("--hl", default="es", help="Interface language (default: es)")
    parser.add_argument("--lr", default="", help="Language restrict (e.g. lang_es)")
    parser.add_argument("--start", type=int, default=0, help="Initial result offset (0, 10, 20, ...)")
    parser.add_argument("--pages", type=int, default=1, help="Number of pages to fetch sequentially (default: 1)")
    parser.add_argument("--delay", type=float, default=0.5, help="Delay in seconds between pages (default: 0.5)")
    parser.add_argument("--device", default="SonyEricssonK800i", help="Value for adtest-useragent")
    parser.add_argument("--gbv", action="store_true", help="Add gbv=1")
    parser.add_argument("--no-adtest", action="store_true", help="Omit adtest trio (negative control)")
    parser.add_argument("--no-dedupe", action="store_true", help="Keep duplicate results across pages")
    parser.add_argument("--client", choices=["curl", "requests"], default="curl", help="HTTP client")
    parser.add_argument("--tries", type=int, default=3, help="Max attempts per page on block/empty response")
    parser.add_argument("--proxy", default=None, help="Optional proxy URL (overrides PROXY_URL env var)")
    parser.add_argument("--json", action="store_true", help="Print JSON output")
    args = parser.parse_args()

    if args.pages < 1:
        parser.error("--pages must be >= 1")

    client_val = "chrome" if args.client == "curl" else UA_DESKTOP_CHROME
    seen_keys: set[str] = set()
    all_results: List[Dict[str, Any]] = []
    pages_meta: List[Dict[str, Any]] = []
    any_ok = False

    for page_idx in range(args.pages):
        offset = args.start + page_idx * 10
        url = build_url(
            q=args.query,
            host=args.host,
            path=args.path,
            hl=args.hl,
            lr=args.lr,
            start=offset,
            device=args.device,
            gbv=args.gbv,
            adtest=not args.no_adtest,
        )
        res = fetch_with_retries(
            url,
            kind=args.client,
            client_value=client_val,
            want_results=not args.no_adtest,
            tries=args.tries,
            proxy_url=args.proxy,
            hl=args.hl,
        )
        if res.get("status") == 200:
            any_ok = True

        page_results = []
        for item in res.get("results", []):
            key = item["key"]
            if not args.no_dedupe and key in seen_keys:
                continue
            seen_keys.add(key)
            enriched = {**item, "page_offset": offset}
            page_results.append(enriched)
            all_results.append(enriched)

        pages_meta.append(
            {
                "start": offset,
                "status": res.get("status"),
                "attempts": res.get("attempts"),
                "seconds": res.get("seconds"),
                "bytes": res.get("bytes"),
                "valid": res.get("valid"),
                "added": len(page_results),
                "xhtml": res.get("xhtml"),
                "challenge": res.get("challenge"),
                "page_indicator": res.get("page_indicator"),
                "notices": res.get("notices"),
                "final_url": res.get("final_url"),
                "error": res.get("error"),
            }
        )

        if not args.json:
            print(
                f"[start={offset:3d}] HTTP {res.get('status')} | attempts={res.get('attempts')} | "
                f"valid={res.get('valid')} | added={len(page_results)} | bytes={res.get('bytes')} | "
                f"xhtml={res.get('xhtml')} | challenge={res.get('challenge')} | page={res.get('page_indicator')}"
            )
            if res.get("error"):
                print(f"  Error: {res['error']}")
            if res.get("notices"):
                print("  Notices:", " | ".join(res["notices"]))

        if not args.no_adtest and res.get("valid", 0) == 0:
            break
        if page_idx + 1 < args.pages and args.delay > 0:
            time.sleep(args.delay)

    if args.json:
        payload = {
            "query": args.query,
            "host": args.host,
            "path": args.path,
            "hl": args.hl,
            "lr": args.lr,
            "gbv": args.gbv,
            "adtest": not args.no_adtest,
            "device": args.device,
            "total_results": len(all_results),
            "pages": pages_meta,
            "results": all_results,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0 if any_ok else 1

    print(f"\nTotal results ({'deduplicated' if not args.no_dedupe else 'raw'}): {len(all_results)}")
    for idx, item in enumerate(all_results, start=1):
        print(f"{idx:3d}. {item['title']}  [{item['display_url']}]")
        if item.get("snippet"):
            print(f"     {item['snippet']}")
    return 0 if any_ok else 1


if __name__ == "__main__":
    sys.exit(main())
