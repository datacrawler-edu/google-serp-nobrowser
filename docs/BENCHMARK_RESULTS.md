# Benchmark Results — `/xhtml`, `gbv=1`, and Country Hosts (`adtest=preview`)

Detailed experimental results recorded on **December 19, 2026** (single session, Python 3.13.3, `curl_cffi` 0.15.0, `requests` 2.34.2, `beautifulsoup4` + `lxml`, sticky proxy exiting in Spain, **no session cookies** — only `Cookie: CONSENT=YES+;`).

---

## 1. Test Matrix Setup

| ID | HTTP Client | User-Agent / TLS Impersonation | `adtest-useragent` |
| :--- | :--- | :--- | :--- |
| `req_desktop_chrome__K800i` | `requests` | Chrome 146 desktop (Windows 10) | `SonyEricssonK800i` |
| `curl_android__K750i` | `curl_cffi` | `impersonate="chrome131_android"` | `SonyEricssonK750i` |
| `req_iphone__Nokia6230` | `requests` | iPhone Safari 18.1 (iOS 18) | `Nokia6230` |
| `curl_chrome__K810i` | `curl_cffi` | `impersonate="chrome"` (desktop) | `SonyEricssonK810i` |

Headers: `Accept: */*`; `requests` also sent `Accept-Language: es-ES,es;q=0.9`. Up to 3 attempts per page with a fresh proxy IP slot on 403/429, `/sorry`, JS challenge, or empty response.

---

## 2. Phase 1 — 15 Variants × 4 Client/Device Combos (`start=0`, `q="rust webview2"`, `hl=es`)

Each cell shows `valid_results (attempts)`:

| Variant | `req_desktop_chrome__K800i` | `curl_android__K750i` | `req_iphone__Nokia6230` | `curl_chrome__K810i` | Success |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `www.google.com/search` (control) | 10 (1) | 10 (1) | 10 (3) | 10 (1) | 4/4 |
| `www.google.com/xhtml` | 10 (1) | 10 (1) | 10 (1) | 10 (1) | 4/4 |
| `gbv=1` | 10 (1) | 10 (1) | 10 (1) | 10 (1) | 4/4 |
| `www.google.es/xhtml` | 10 (1) | 10 (1) | **0 (403, 3)** | 10 (1) | 3/4 |
| `www.google.de/xhtml` | 10 (1) | 10 (1) | 10 (1) | 10 (1) | 4/4 |
| `www.google.es/search` | 10 (1) | 10 (1) | 10 (2) | 10 (1) | 4/4 |
| `www.google.de/search` | 10 (1) | 10 (2) | 10 (1) | 10 (1) | 4/4 |
| `www.google.co.uk/search` | 10 (1) | 10 (1) | 10 (1) | 10 (1) | 4/4 |
| `www.google.com.mx/search` | 10 (1) | 10 (1) | 10 (1) | 10 (1) | 4/4 |
| `www.google.fr/search` | 10 (1) | 10 (1) | 10 (1) | 10 (1) | 4/4 |
| `www.google.it/search` | 10 (1) | 10 (1) | 10 (1) | 10 (1) | 4/4 |
| `www.google.com.ar/search` | 10 (1) | 10 (1) | 10 (2) | 10 (1) | 4/4 |
| `www.google.com.co/search` | 10 (1) | 10 (1) | 10 (1) | 10 (1) | 4/4 |
| `www.google.com.pe/search` | 10 (1) | 10 (1) | 10 (1) | 10 (1) | 4/4 |
| `www.google.cl/search` | 10 (1) | 10 (1) | 10 (1) | 10 (1) | 4/4 |

- **Total:** `59/60` HTTP 200 responses with `10/10` valid XHTML results (`19.4–19.6 KB`).
- **Single failure:** `www.google.es/xhtml` with `req_iphone__Nokia6230` (persistent HTTP 403 across 3 attempts, attributable to proxy IP; worked with the other 3 clients and `www.google.es/search` worked on attempt 2 with the same client).
- **No redirects to `.com`:** Every country host preserved its domain in `final_url`, and `/xhtml` preserved its path.

---

## 3. Phase 2 — Negative Controls Without the `adtest` Trio

Client: `requests` desktop Chrome, `start=0`, `q="rust webview2"`:

| Variant (no `adtest`) | HTTP | Bytes | Results | Signal |
| :--- | :---: | ---: | ---: | :--- |
| `/xhtml` | 200 | 95,255 | 0 | JS challenge (`enablejs`/`sg_ss`) |
| `gbv=1` | 200 | 34,318 | 0 | Consent / login promo ("Before you continue to Google Search") |
| `google.es/search` | 200 | 94,720 | 0 | JS challenge |
| `google.de/search` | 200 | 94,355 | 0 | JS challenge |

All three `adtest` parameters (`adtest=on`, `adtest-useragent=<model>`, `adtest=preview`) are strictly required.

---

## 4. Phase 3 — Overlap vs `www.google.com/search` at `start=0`

Using normalized `title|display_url` (`requests` desktop Chrome + `SonyEricssonK800i`, `q="rust webview2"`):

| Variant Group | Common with Control | Same Order |
| :--- | :---: | :---: |
| `/xhtml` | 10/10 | Yes |
| `gbv=1` | 10/10 | Yes |
| `/xhtml` on `google.es` and `google.de` | 10/10 | Yes |
| All 10 country hosts | 10/10 | Yes |

Returned results (identical order across all 15 variants): Docs.rs `webview2 - Rust`, GitHub `webview2-rs`, crates.io `webview2-com`, Microsoft Edge WebView2 (`developer.microsoft.com`), Rust Users Forum, GitHub `wravery/webview2-rs`, Lib.rs `webview2-com-sys`, Reddit, Docs.rs `winio-webview2`, and `ttys3.dev`.

---

## 5. Phase 4 — Deep Pagination (`start=0..320`)

Query: `inteligencia artificial`, `hl=es`, `lr=lang_es`, `adtest-useragent=SonyEricssonK800i`, `curl_cffi` (`impersonate="chrome"`). Valid results per `start`:

| Variant | 0 | 10 | 20 | 30 | 50 | 100 | 150 | 200 | 250 | 290 | 300 | 310 | 320 |
| :--- | -: | -: | -: | -: | -: | -: | -: | -: | -: | -: | -: | -: | -: |
| `www.google.com/search` | 9 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 1 | 0 | 0 |
| `/xhtml` | 9 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 1 | 0 | 0 |
| `gbv=1` | 9 | 9 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 1 | 0 | 0 |
| `google.es` | 9 | 9 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 7 | 1 | 0 | 0 |
| `google.de` | 9 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 1 | 0 | 0 |
| `google.co.uk` | 9 | 9 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 1 | 0 | 0 |
| `google.com.mx` | 9 | 9 | 10 | 0* | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 |
| `google.fr` | 9 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 |
| `google.it` | 9 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 2 | 10 | 10 | 10 |
| `google.com.ar` | 9 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 |

\*`google.com.mx` at `start=30` returned 0 after 3 attempts (transient IP block; all other offsets succeeded).

- **Tail probe (`start=330, 400, 410`):** 39 probes across all 13 variants (up to 2 attempts each) returned **0 results** in every case.
- **Unique counts across the 13 sampled offsets** (not full coverage): `.com` 99, `/xhtml` 97, `gbv=1` 97, `.es` 88, `.de` 97, `.co.uk` 93, `.com.mx` 115, `.fr` 128, `.it` 119, `.com.ar` 114.

### Alternative Client Check (`requests` desktop Chrome)

| Variant | `start=10` | `start=100` | `start=300` |
| :--- | :---: | :---: | :---: |
| `/xhtml` | 10 valid (10 common) | 10 (8 common) | 10 (control had 1) |
| `gbv=1` | 10 (10 common) | 10 (8 common) | 10 |
| `google.es` | 10 (6 common) | 10 (4 common) | 1 (identical) |
| `google.de` | 10 (9 common) | 10 (10 common, same order) | 1 (identical) |

---

## 6. Phase 5 — Same-IP Variance Control (`A` vs `A_repeat`)

Slot 1 (all 55 requests succeeded on the first attempt with the exact same sticky IP). Values shown are `common / variant_valid` compared to `A`:

| Variant | `start=0` | `start=10` | `start=50` | `start=100` | `start=290` |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `A_repeat` (identical URL) | 9/9 | 10/10 | 10/10 | 10/10 | **4/6** |
| `/xhtml` | 9/9 | 10/10 | 7/10 | 2/10 | 10/10 |
| `gbv=1` | 9/9 | 7/10 | 10/10 | 10/10 | 10/10 |
| `google.es` | 9/9 | 10/10 | 10/10 | 10/10 | 10/10 |
| `google.de` | 9/9 | 10/10 | 10/10 | 10/10 | 10/10 |
| `google.co.uk` | 9/9 | 10/10 | 10/10 | 10/10 | 10/10 |
| `google.com.mx` | 9/9 | 10/10 | 10/10 | 10/10 | 10/10 |
| `google.fr` | 9/9 | 10/10 | 10/10 | 4/10 | 10/10 |
| `google.it` | 9/9 | 10/10 | 10/10 | 10/10 | 10/10 |
| `google.com.ar` | **8/9** | **9/10** | **3/10** | **4/10** | **5/10** |

**Interpretation:** Even repeating the exact same URL (`A_repeat`) on the same sticky IP varied at `start=290` (`4/6` overlap vs `10`). Isolated drops on `/xhtml` (`2/10`), `gbv=1` (`7/10`), or `google.fr` (`4/10`) fall within that same backend variance. `google.com.ar` showed lower overlap consistently in Slot 1, though in Slot 2 (where retries rotated IPs) it matched `9–10/10` while other hosts fluctuated (`google.es`: `8/9, 9/10, 4/10, 4/10, 5/10`; `google.co.uk`: `6/10, 3/10`).
