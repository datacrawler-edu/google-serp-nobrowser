#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deep pagination benchmark (start=0..320) for /xhtml, gbv=1, and country hosts.

Compares results against www.google.com/search using normalized (title|display_url)
instead of the ephemeral /url?q= token, checks requests desktop compatibility, and
optionally probes deep tail offsets (start=330, 400, 410) with --include-tail.

Outputs are written to output/alias_hosts_deep_verify.json.
"""
from __future__ import annotations

import argparse
import json
import time

from common import COUNTRY_HOSTS, OUTPUT_DIR, UA_DESKTOP_CHROME, build_url, compare_keys, fetch_with_retries

TAIL_STARTS = [330, 400, 410]


def main() -> None:
    parser = argparse.ArgumentParser(description="Deep pagination benchmark for Google XHTML preview SERP.")
    parser.add_argument(
        "--include-tail",
        action="store_true",
        help="Also run the 39 tail probes (start=330, 400, 410 across 13 variants, up to 2 attempts each).",
    )
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(exist_ok=True)
    starts = [0, 10, 20, 30, 50, 100, 150, 200, 250, 290, 300, 310, 320]
    variants = [
        ("A_control", "www.google.com", "/search", False),
        ("xhtml", "www.google.com", "/xhtml", False),
        ("gbv1", "www.google.com", "/search", True),
    ]
    variants += [
        (f"host_{h.split('.', 1)[1].replace('.', '_')}", h, "/search", False)
        for h in [
            "www.google.es",
            "www.google.de",
            "www.google.co.uk",
            "www.google.com.mx",
            "www.google.fr",
            "www.google.it",
            "www.google.com.ar",
        ]
    ]

    out: dict = {
        "timestamp": time.strftime("%Y%m%d_%H%M%S"),
        "query": "inteligencia artificial",
        "hl": "es",
        "lr": "lang_es",
        "device": "SonyEricssonK800i",
        "starts": starts,
        "variants": {},
        "compare_vs_A": {},
        "client_check": [],
        "tail_probe": [],
    }

    print("== Phase A: deep sweep (curl chrome, SonyEricssonK800i) ==", flush=True)
    for vname, host, path, gbv in variants:
        rows = []
        for st in starts:
            url = build_url(
                q="inteligencia artificial",
                host=host,
                path=path,
                hl="es",
                lr="lang_es",
                start=st,
                device="SonyEricssonK800i",
                gbv=gbv,
            )
            rec = fetch_with_retries(url, kind="curl", client_value="chrome", want_results=True, tries=3)
            row = {
                "start": st,
                "status": rec["status"],
                "attempts": rec["attempts"],
                "seconds": rec["seconds"],
                "bytes": rec["bytes"],
                "valid": rec["valid"],
                "page_indicator": rec["page_indicator"],
                "notices": rec["notices"],
                "xhtml": rec["xhtml"],
                "final_url": rec["final_url"],
                "results": rec["results"],
                "keys": rec["keys"],
            }
            rows.append(row)
            notice = f"| {rec['notices'][0][:50]}" if rec["notices"] else ""
            print(
                f"  {vname:15s} start={st:3d} att={rec['attempts']} valid={rec['valid']:2d} "
                f"page={rec['page_indicator']} {notice}",
                flush=True,
            )
            time.sleep(0.12)

        unique_keys = len({k for r in rows for k in r["keys"]})
        starts_with_results = [r["start"] for r in rows if r["valid"] > 0]
        out["variants"][vname] = {
            "host": host,
            "path": path,
            "gbv": gbv,
            "rows": rows,
            "unique_total": unique_keys,
            "starts_with_results": starts_with_results,
        }
        print(f"  -> {vname}: unique={unique_keys} starts_with_results={starts_with_results}", flush=True)

    print("\n== Phase B: overlap per start vs A_control (title|domain) ==", flush=True)
    base = {r["start"]: r["keys"] for r in out["variants"]["A_control"]["rows"]}
    for vname, data in out["variants"].items():
        if vname == "A_control":
            continue
        per = {}
        for r in data["rows"]:
            c = compare_keys(base.get(r["start"], []), r["keys"])
            per[str(r["start"])] = {"base_valid": len(base.get(r["start"], [])), "var_valid": r["valid"], **c}
        out["compare_vs_A"][vname] = per
        n = len(per)
        exact = sum(1 for c in per.values() if c["exact_set"] and c["var_valid"] == c["base_valid"])
        order = sum(1 for c in per.values() if c["same_order"] and c["var_valid"] == c["base_valid"])
        print(f"  {vname:15s} same set+order: {order}/{n}; same set: {exact}/{n}", flush=True)

    print("\n== Phase C: requests desktop Chrome check (start=10, 100, 300) ==", flush=True)
    for vname in ("xhtml", "gbv1", "host_google_es", "host_google_de"):
        meta = out["variants"][vname]
        for st in (10, 100, 300):
            url = build_url(
                q="inteligencia artificial",
                host=meta["host"],
                path=meta["path"],
                hl="es",
                lr="lang_es",
                start=st,
                device="SonyEricssonK800i",
                gbv=meta["gbv"],
            )
            rec = fetch_with_retries(url, kind="requests", client_value=UA_DESKTOP_CHROME, want_results=True, tries=3)
            c = compare_keys(base.get(st, []), rec["keys"])
            out["client_check"].append(
                {
                    "variant": vname,
                    "start": st,
                    "valid": rec["valid"],
                    "attempts": rec["attempts"],
                    "page_indicator": rec["page_indicator"],
                    **c,
                }
            )
            print(
                f"  {vname:15s} requests-desktop start={st:3d} att={rec['attempts']} "
                f"valid={rec['valid']:2d} common={c['common']} same_order={c['same_order']}",
                flush=True,
            )
            time.sleep(0.12)

    if args.include_tail:
        print("\n== Phase D: tail probe (start=330, 400, 410 across 13 variants) ==", flush=True)
        tail_variants = [
            ("A_control", "www.google.com", "/search", False),
            ("xhtml", "www.google.com", "/xhtml", False),
            ("gbv1", "www.google.com", "/search", True),
        ] + [(f"host_{h.split('.', 1)[1].replace('.', '_')}", h, "/search", False) for h in COUNTRY_HOSTS]

        for vname, host, path, gbv in tail_variants:
            for st in TAIL_STARTS:
                url = build_url(
                    q="inteligencia artificial",
                    host=host,
                    path=path,
                    hl="es",
                    lr="lang_es",
                    start=st,
                    device="SonyEricssonK800i",
                    gbv=gbv,
                )
                rec = fetch_with_retries(url, kind="curl", client_value="chrome", want_results=True, tries=2)
                out["tail_probe"].append(
                    {
                        "variant": vname,
                        "start": st,
                        "status": rec["status"],
                        "attempts": rec["attempts"],
                        "valid": rec["valid"],
                        "page_indicator": rec["page_indicator"],
                        "notices": rec["notices"],
                    }
                )
                print(
                    f"  {vname:18s} start={st:3d} HTTP {rec['status']} att={rec['attempts']} valid={rec['valid']:2d}",
                    flush=True,
                )
                time.sleep(0.12)

    out_path = OUTPUT_DIR / "alias_hosts_deep_verify.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved: {out_path}", flush=True)


if __name__ == "__main__":
    main()
