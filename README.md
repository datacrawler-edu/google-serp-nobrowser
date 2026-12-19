# Google SERP Without a Browser: `/xhtml`, `gbv=1`, and Country Hosts (`adtest=preview`)

Lightweight Python toolkit and experimental benchmark documenting how to fetch Google's mobile XHTML SERP **over plain HTTP, with no session cookies, no login, no headless browser, and past the page-3 login wall (~300 results)** by passing the `adtest` preview parameter trio.

**Full article (Spanish):** [Google SERP sin navegador: /xhtml, gbv=1 y hosts de país](https://edudata.dev/blog/google-serp-sin-navegador-xhtml-gbv?utm_source=github&utm_medium=readme&utm_campaign=google-serp-nobrowser)

> **Disclaimer:** This repository is for educational and research purposes only. `adtest=preview` is an undocumented Google parameter whose behavior, availability, and pagination depth can change at any time. No proxy credentials, personal data, or session cookies are included in this repository.

---

## Key Findings (Dec 19, 2026)

- **Works without a browser or session cookies:** Only a static `Cookie: CONSENT=YES+;` header is sent (no `SID`, `NID`, `SOCS`, or `DV` cookies to fetch or refresh).
- **No page-3 login wall:** Unlike classic web search (which blocks unauthenticated pagination around `start=20–30`), this XHTML format paginates cleanly up to **~300 results** (`9` results on page 1 for broad queries / `10` for specific queries, `10` on intermediate pages, partial tail page).
- **The full `adtest` trio is mandatory:** Without `adtest=on&adtest-useragent=<model>&adtest=preview`, `/xhtml` and country hosts return a JS challenge (~94–95 KB, 0 results) and `gbv=1` returns the login/consent promo (~34 KB, 0 results).
- **15 variants × 4 client/device combos = 59/60 OK:** Every tested endpoint (`/search`, `/xhtml`, `gbv=1`, and 10 country TLDs) works with both `requests` and `curl_cffi` across desktop, Android, and iPhone user agents. The single failure was a transient proxy-IP HTTP 403.
- **Country hosts do not redirect to `.com`:** All 10 tested TLDs (`google.es`, `google.de`, `google.co.uk`, `google.com.mx`, `google.fr`, `google.it`, `google.com.ar`, `google.com.co`, `google.com.pe`, `google.cl`) kept their original host in `final_url`.
- **Identical results at `start=0`:** All 14 aliases/hosts returned the exact same 10 results in the exact same order as `www.google.com/search` (`rust webview2`, `hl=es`).
- **Deep-page variance is mostly Google backend noise:** Repeating the exact same `www.google.com/search` URL on the same sticky IP varied at `start=290` (`4/6` common vs `10`). Only `google.com.ar` showed consistently lower overlap in the clean same-IP slot.
- **Transient >300 extensions:** Some country TLDs served 10 results at `start=300`, `310`, and `320`, while tail probes at `start=330`, `400`, and `410` returned `0` results across all 13 variants (39 probes).

See [docs/BENCHMARK_RESULTS.md](docs/BENCHMARK_RESULTS.md) for the complete tables and analysis.

---

## How the Request Works

```http
GET /search?q=<query>&sca_esv=1&hl=es&lr=<lr>&cr=&ie=utf8&oe=utf8
    &start=<0,10,20,...>
    &adtest=on&adtest-useragent=SonyEricssonK800i&adtest=preview HTTP/1.1
Host: www.google.com
Accept: */*
Cookie: CONSENT=YES+;
```

Equivalent URL patterns:

| Variant | Host | Path | Extra Param |
| :--- | :--- | :--- | :--- |
| Standard | `www.google.com` | `/search` | — |
| XHTML alias | `www.google.com` | `/xhtml` | — |
| Basic HTML param | `www.google.com` | `/search` | `gbv=1` |
| Country host | `www.google.es` (or `.de`, `.co.uk`, `.com.mx`, `.fr`, `.it`, `.com.ar`, `.com.co`, `.com.pe`, `.cl`) | `/search` or `/xhtml` | — |

The HTTP client and real `User-Agent` header are independent of `adtest-useragent` (tested with `SonyEricssonK800i`, `SonyEricssonK750i`, `SonyEricssonK810i`, and `Nokia6230`).

---

## XHTML Response Structure & Deduplication Gotcha

Google responds with ~17–33 KB of XHTML (`<?xml version="1.0" encoding="UTF-8"?>`, `~19.4–19.6 KB` for `rust webview2`):

```xml
<div class="zMzFAb">                     <!-- result card -->
  <a class="fuLhoc" href="/url?q=...">   <!-- link (ephemeral q token) -->
    <span class="CVA68e">Title</span>
  </a>
  <span class="dXDvrc"><span class="fYyStc">visible domain</span></span>
  <span class="FrIlee"><span class="fYyStc">snippet</span></span>
</div>
```

> **Important deduplication warning:** The `q` parameter inside `/url?q=...` is an **ephemeral encrypted token** that changes between requests even when the exact same 10 results are returned. Comparing by `q` token yielded `0/10` overlap against the same URL. Always deduplicate by normalized **`title|display_url`** (or resolve the final destination URL).

### Common Failure Signals

- **JS Challenge:** ~94–96 KB HTML containing `enablejs` / `sg_ss` and 0 `div.zMzFAb` cards.
- **Login / Consent Promo (`gbv=1` without `adtest`):** ~34 KB HTML with 0 cards.
- **End of Pagination:** *"did not match any documents"* / *"no obtuvo ningún resultado"*, or the similarity omission notice.

---

## Installation

Requires **Python 3.10+** (tested on Python 3.13.3).

```bash
git clone https://github.com/datacrawler-edu/google-serp-nobrowser.git
cd google-serp-nobrowser
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

---

## Quick Start

### 1. Run a single-page or multi-page search (no proxy required)

```bash
# Single page (page 1)
python quick_search.py "rust webview2"

# Multi-page pagination past the page-3 login wall (5 pages, deduplicated)
python quick_search.py "rust webview2" --pages 5 --delay 0.5

# Jump directly to page 3 via /xhtml
python quick_search.py "rust webview2" --path /xhtml --start 20

# Country host + gbv=1 + JSON output
python quick_search.py "rust webview2" --host www.google.es --gbv --json

# English query with requests + Nokia6230 (Accept-Language adapts to --hl)
python quick_search.py "artificial intelligence" --hl en --client requests --device Nokia6230
```

### 2. Optional proxy configuration

All scripts work directly without a proxy for small tests. For larger runs, you can plug in any sticky residential proxy — the benchmarks in this repo were run using [DataImpulse](https://dataimpulse.com/?aff=bac5d002-33e1-491f-858a-6ca850abbbb0&utm_source=github&utm_campaign=google-serp-nobrowser) *(affiliate link)*:

<p align="center">
  <a href="https://dataimpulse.com/?aff=bac5d002-33e1-491f-858a-6ca850abbbb0&utm_source=github&utm_medium=banner&utm_campaign=google-serp-nobrowser">
    <img src="assets/dataimpulse-banner.png" alt="DataImpulse — Web scraping with Fast Residential Proxies ($1 per 1 GB)" width="520" />
  </a>
</p>

Either copy `.env.example` to `.env` (auto-loaded by `common.py` without extra dependencies) or export environment variables:

```bash
# Option A: local .env file (git-ignored, auto-loaded)
cp .env.example .env

# Option B: environment variables
export PROXY_URL="http://USERNAME:PASSWORD@proxy.example.com:8080"

# Or sticky-session template (supports {slot} and {attempt} placeholders)
export PROXY_URL_TEMPLATE="http://USERNAME-session-{slot}-{attempt}:PASSWORD@proxy.example.com:8080"
```

On Windows PowerShell:

```powershell
Copy-Item .env.example .env
# or set directly in the current shell:
$env:PROXY_URL = "http://USERNAME:PASSWORD@proxy.example.com:8080"
```

### 3. Reproduce the benchmarks

All benchmark outputs are saved locally inside `output/` (git-ignored):

```bash
# Phase 1 (15 variants x 4 clients), Phase 2 (no-adtest controls), Phase 3 (start=0 overlap)
python probe_alias_hosts.py

# Deep pagination (start=0..320), title|domain overlap, requests desktop check
python probe_alias_hosts_deep.py

# Same as above + the 39 deep tail probes (start=330, 400, 410 across 13 variants)
python probe_alias_hosts_deep.py --include-tail

# Same-IP variance control (A vs A_repeat vs /xhtml, gbv=1, 7 country hosts)
python probe_alias_hosts_same_ip.py
```

### 4. Run offline unit tests

No network requests or proxies are needed:

```bash
python -m unittest discover -s tests -v
```

---

## Repository Structure

| File | Description |
| :--- | :--- |
| `common.py` | Shared URL builder, XHTML parser (`div.zMzFAb`), text normalization, `compare_keys`, dynamic `Accept-Language`, `.env` loader, optional proxy resolver, and retry wrapper (`requests` + `curl_cffi`). |
| `quick_search.py` | CLI for single-page and multi-page searches (`--pages`, `--delay`, automatic deduplication) with configurable `--host`, `--path`, `--gbv`, `--start`, `--device`, `--hl`, `--client`, and `--json`. |
| `probe_alias_hosts.py` | 15×4 client/device matrix at `start=0`, negative controls without `adtest`, and exact overlap check vs `www.google.com/search`. |
| `probe_alias_hosts_deep.py` | Deep pagination sweep (`start=0..320`), `title|domain` comparison, `requests` desktop check (`start=10/100/300`), and optional `--include-tail` (`start=330/400/410`). |
| `probe_alias_hosts_same_ip.py` | Same-IP sticky variance control comparing `A`, `A_repeat`, `/xhtml`, `gbv=1`, and 7 country hosts at `start=0,10,50,100,290`. |
| `tests/test_common.py` | Offline unit tests for URL construction, XHTML/challenge/promo parsing, normalization, overlap metrics, proxy resolution, and `.env` loading. |
| `docs/BENCHMARK_RESULTS.md` | Full experimental tables, methodology, failure signals, and limitations from the Dec 19, 2026 test run. |
| `.env.example` | Placeholder-only environment variable template for optional proxies. |

---

## Practical Takeaways

1. **Use `/xhtml`, `gbv=1`, and country hosts as fallbacks:** If `www.google.com/search` returns 403/429 or an empty response, retry the same offset against another alias or TLD with the same `adtest` trio.
2. **Don't expect brand-new results from aliases:** `/xhtml` and `gbv=1` mirror `/search`; country hosts usually do too (`google.com.ar` showed the largest divergence in deep pages).
3. **Retry empty pages before stopping:** Both the ~300 cutoff and temporary empty pages depend on backend/IP routing.
4. **Deduplicate by `title|display_url` or resolved URL**, never by `/url?q=`.

---

## Limitations

- Single test window (December 19, 2026; proxy exit country: Spain).
- Client×device matrix tested 4 combinations (plus `requests` desktop in deep pagination), not every possible `adtest-useragent` model on every host.
- Queries tested: `rust webview2` and `inteligencia artificial` with `hl=es` / `lr=lang_es`.
- Unauthenticated deep SERPs are non-deterministic even on the same sticky IP (`A_repeat` varied at `start=290`).

---

## License

[MIT](LICENSE)
