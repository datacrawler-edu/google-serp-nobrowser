#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Matrix benchmark for /xhtml, gbv=1, and 10 Google country hosts.

Phases:
  1) 15 variants x 4 client/device combinations at start=0 (60 requests)
  2) Negative controls WITHOUT the adtest parameter trio
  3) Exact result overlap vs www.google.com/search at start=0 (normalized title|domain)

Optional proxy settings are read from PROXY_URL / PROXY_URL_TEMPLATE env vars.
Outputs are written to output/alias_hosts_verify.json.
"""
from __future__ import annotations

import json
import time
from urllib.parse import urlparse

from common import (
    COUNTRY_HOSTS,
    OUTPUT_DIR,
    UA_DESKTOP_CHROME,
    UA_IPHONE_SAFARI,
    build_url,
    compare_keys,
    fetch_with_retries,
)

CLIENTS_MATRIX = [
    ("req_desktop_chrome__K800i", "requests", UA_DESKTOP_CHROME, "SonyEricssonK800i"),
    ("curl_android__K750i", "curl", "chrome131_android", "SonyEricssonK750i"),
    ("req_iphone__Nokia6230", "requests", UA_IPHONE_SAFARI, "Nokia6230"),
    ("curl_chrome__K810i", "curl", "chrome", "SonyEricssonK810i"),
]


def main() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    results: dict = {
        "timestamp": time.strftime("%Y%m%d_%H%M%S"),
        "query": "rust webview2",
        "hl": "es",
        "phase1_matrix_start0": [],
        "phase2_controls_no_adtest": [],
        "phase3_compare_start0": {},
    }

    variants = [
        ("A_control", "www.google.com", "/search", False),
        ("xhtml", "www.google.com", "/xhtml", False),
        ("gbv1", "www.google.com", "/search", True),
        ("xhtml_google_es", "www.google.es", "/xhtml", False),
        ("xhtml_google_de", "www.google.de", "/xhtml", False),
    ]
    variants += [(f"host_{h.split('.', 1)[1].replace('.', '_')}", h, "/search", False) for h in COUNTRY_HOSTS]

    print("== Phase 1: 15 variants x 4 client/device combos (start=0, q='rust webview2') ==", flush=True)
    for vname, host, path, gbv in variants:
        for cname, kind, val, dev in CLIENTS_MATRIX:
            url = build_url(q="rust webview2", host=host, path=path, hl="es", lr="", device=dev, gbv=gbv)
            rec = fetch_with_retries(url, kind=kind, client_value=val, want_results=True, tries=3)
            save_html = rec.pop("html", "")
            rec.update(
                {
                    "variant": vname,
                    "host": host,
                    "path": path,
                    "gbv": gbv,
                    "device": dev,
                    "client_name": cname,
                }
            )
            results["phase1_matrix_start0"].append(rec)

            if cname == CLIENTS_MATRIX[0][0] and vname in ("A_control", "xhtml", "gbv1", "host_google_es", "host_google_de"):
                (OUTPUT_DIR / f"sample_{vname}_s0.html").write_text(save_html, encoding="utf-8")

            print(
                f"  {vname:18s} {cname:28s} HTTP {rec['status']} att={rec['attempts']} "
                f"valid={rec['valid']:2d} bytes={rec['bytes']:6d} "
                f"final={urlparse(rec['final_url']).netloc} xhtml={rec['xhtml']} chall={rec['challenge']}",
                flush=True,
            )
            time.sleep(0.12)

    print("\n== Phase 2: negative controls WITHOUT adtest trio ==", flush=True)
    controls = [
        ("xhtml_no_adtest", "www.google.com", "/xhtml", False),
        ("gbv1_no_adtest", "www.google.com", "/search", True),
        ("host_es_no_adtest", "www.google.es", "/search", False),
        ("host_de_no_adtest", "www.google.de", "/search", False),
    ]
    for vname, host, path, gbv in controls:
        url = build_url(q="rust webview2", host=host, path=path, hl="es", lr="", gbv=gbv, adtest=False)
        rec = fetch_with_retries(url, kind="requests", client_value=UA_DESKTOP_CHROME, want_results=False, tries=2)
        rec.pop("html", None)
        rec.pop("results", None)
        rec.update({"variant": vname, "host": host, "path": path, "gbv": gbv})
        results["phase2_controls_no_adtest"].append(rec)
        print(
            f"  {vname:22s} HTTP {rec['status']} valid={rec['valid']:2d} "
            f"bytes={rec['bytes']:6d} chall={rec['challenge']} head={rec['text_head'][:60]!r}",
            flush=True,
        )
        time.sleep(0.12)

    print("\n== Phase 3: overlap vs A_control at start=0 (normalized title|domain) ==", flush=True)
    base = next(r for r in results["phase1_matrix_start0"] if r["variant"] == "A_control")
    first_client = CLIENTS_MATRIX[0][0]
    for vname, *_ in variants:
        row = next(r for r in results["phase1_matrix_start0"] if r["variant"] == vname and r["client_name"] == first_client)
        cmp = compare_keys(base["keys"], row["keys"])
        results["phase3_compare_start0"][vname] = cmp
        print(
            f"  {vname:18s} valid={row['valid']:2d} common={cmp['common']:2d} "
            f"exact_set={cmp['exact_set']} same_order={cmp['same_order']}",
            flush=True,
        )

    out_path = OUTPUT_DIR / "alias_hosts_verify.json"
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved: {out_path}", flush=True)


if __name__ == "__main__":
    main()
