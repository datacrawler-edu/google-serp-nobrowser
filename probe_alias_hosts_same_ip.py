#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Same-IP variance control comparing A, A_repeat, /xhtml, gbv=1, and 7 country hosts.

For each sticky-IP slot and offset, fetches all variants back-to-back so natural
Google backend variance (measured via A_repeat) is separated from endpoint differences.

Outputs are written to output/alias_hosts_same_ip.json.
"""
from __future__ import annotations

import json
import time
import uuid
from urllib.parse import urlparse

from common import OUTPUT_DIR, build_url, compare_keys, fetch_with_retries

VARIANTS = [
    ("A", "www.google.com", "/search", False),
    ("A_repeat", "www.google.com", "/search", False),
    ("xhtml", "www.google.com", "/xhtml", False),
    ("gbv1", "www.google.com", "/search", True),
    ("host_es", "www.google.es", "/search", False),
    ("host_de", "www.google.de", "/search", False),
    ("host_co_uk", "www.google.co.uk", "/search", False),
    ("host_com_mx", "www.google.com.mx", "/search", False),
    ("host_fr", "www.google.fr", "/search", False),
    ("host_it", "www.google.it", "/search", False),
    ("host_com_ar", "www.google.com.ar", "/search", False),
]
STARTS = [0, 10, 50, 100, 290]


def main() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    out: dict = {
        "timestamp": time.strftime("%Y%m%d_%H%M%S"),
        "query": "inteligencia artificial",
        "hl": "es",
        "lr": "lang_es",
        "device": "SonyEricssonK800i",
        "starts": STARTS,
        "slots": [],
        "rows": [],
        "compare": {},
    }

    for slot_idx in range(2):
        slot = f"sameip{uuid.uuid4().hex[:8]}"
        out["slots"].append(slot)
        print(f"== Slot {slot_idx + 1}: {slot} ==", flush=True)
        for st in STARTS:
            per: dict = {}
            for vname, host, path, gbv in VARIANTS:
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
                rec = fetch_with_retries(
                    url,
                    kind="curl",
                    client_value="chrome",
                    want_results=True,
                    tries=3,
                    slot=slot,
                    rotate_slot_on_retry=False,
                )
                row = {
                    "slot_index": slot_idx,
                    "slot": slot,
                    "start": st,
                    "variant": vname,
                    "host": host,
                    "path": path,
                    "gbv": gbv,
                    "status": rec["status"],
                    "attempts": rec["attempts"],
                    "valid": rec["valid"],
                    "bytes": rec["bytes"],
                    "page_indicator": rec["page_indicator"],
                    "final_host": urlparse(rec["final_url"]).netloc,
                    "notices": rec["notices"],
                    "results": rec["results"],
                    "keys": rec["keys"],
                }
                out["rows"].append(row)
                per[vname] = row
                print(
                    f"  s{slot_idx + 1} start={st:3d} {vname:12s} HTTP {rec['status']} "
                    f"att={rec['attempts']} valid={rec['valid']:2d} page={rec['page_indicator']}",
                    flush=True,
                )
                time.sleep(0.08)

            base = per["A"]["keys"]
            for vname, row in per.items():
                if vname == "A":
                    continue
                c = compare_keys(base, row["keys"])
                out["compare"].setdefault(vname, []).append(
                    {
                        "slot_index": slot_idx,
                        "start": st,
                        "base_valid": len(base),
                        "var_valid": row["valid"],
                        **c,
                    }
                )

    print("\n== Summary vs A (same IP, same start) ==", flush=True)
    summary = {}
    for vname, items in out["compare"].items():
        n = len(items)
        exact = sum(1 for c in items if c["exact_set"] and c["var_valid"] == c["base_valid"])
        same_order = sum(1 for c in items if c["same_order"] and c["var_valid"] == c["base_valid"])
        avg_common = round(sum(c["common"] for c in items) / n, 2)
        summary[vname] = {
            "n": n,
            "same_set": exact,
            "same_order_all": same_order,
            "avg_common": avg_common,
            "min_common": min(c["common"] for c in items),
            "valid_diffs": sum(1 for c in items if c["var_valid"] != c["base_valid"]),
        }
        print(
            f"  {vname:12s} same_set={exact:2d}/{n} | same_order={same_order:2d}/{n} | "
            f"avg_common={avg_common:4.1f} | min={summary[vname]['min_common']} | "
            f"valid_diffs={summary[vname]['valid_diffs']}",
            flush=True,
        )

    out["summary"] = summary
    out_path = OUTPUT_DIR / "alias_hosts_same_ip.json"
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved: {out_path}", flush=True)


if __name__ == "__main__":
    main()
