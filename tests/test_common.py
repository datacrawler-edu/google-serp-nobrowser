#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline unit tests for common.py (no network calls, no proxies required)."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from common import (
    accept_language_for,
    build_url,
    compare_keys,
    load_dotenv,
    norm,
    parse_serp,
    resolve_proxies,
    result_key,
)

SAMPLE_XHTML = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html PUBLIC "-//WAPFORUM//DTD XHTML Mobile 1.0//EN" "http://www.wapforum.org/DTD/xhtml-mobile10.dtd">
<html xmlns="http://www.w3.org/1999/xhtml" lang="es">
  <head><title>rust webview2 - Buscar con Google</title></head>
  <body>
    <div>Página 3</div>
    <div class="zMzFAb">
      <a class="fuLhoc" href="/url?q=EPHEMERAL_TOKEN_1&amp;sa=U">
        <span class="CVA68e">webview2 - Rust</span>
      </a>
      <span class="dXDvrc"><span class="fYyStc">docs.rs</span></span>
      <span class="FrIlee"><span class="fYyStc">Rust bindings for WebView2.</span></span>
    </div>
    <div class="zMzFAb">
      <a class="fuLhoc" href="/url?q=EPHEMERAL_TOKEN_2&amp;sa=U">
        <span class="CVA68e">Guía de WebView2 en Español</span>
      </a>
      <span class="dXDvrc"><span class="fYyStc">example.org</span></span>
      <span class="FrIlee"><span class="fYyStc">Documentación de ejemplo.</span></span>
    </div>
    <div class="zMzFAb">
      <span>Para mostrarte los resultados más relevantes, hemos omitido algunas entradas.</span>
    </div>
  </body>
</html>
"""

SAMPLE_CHALLENGE_HTML = """<!doctype html>
<html><head><title>Google</title></head>
<body><script>var sg_ss = 'abc'; // enablejs required</script></body>
</html>
"""

SAMPLE_PROMO_HTML = """<!doctype html>
<html><head><title>Antes de ir a la Búsqueda de Google</title></head>
<body><p>Iniciar sesión para continuar</p></body>
</html>
"""


class TestBuildUrl(unittest.TestCase):
    def test_default_adtest_trio(self) -> None:
        url = build_url(q="rust webview2", host="www.google.com", path="/search")
        parsed = urlparse(url)
        qs = parse_qs(parsed.query, keep_blank_values=True)
        self.assertEqual(parsed.netloc, "www.google.com")
        self.assertEqual(parsed.path, "/search")
        self.assertEqual(qs["q"], ["rust webview2"])
        self.assertEqual(qs["adtest"], ["on", "preview"])
        self.assertEqual(qs["adtest-useragent"], ["SonyEricssonK800i"])
        self.assertNotIn("start", qs)
        self.assertNotIn("gbv", qs)

    def test_xhtml_gbv_country_and_start(self) -> None:
        url = build_url(
            q="test",
            host="www.google.es",
            path="/xhtml",
            start=30,
            device="Nokia6230",
            gbv=True,
        )
        parsed = urlparse(url)
        qs = parse_qs(parsed.query)
        self.assertEqual(parsed.netloc, "www.google.es")
        self.assertEqual(parsed.path, "/xhtml")
        self.assertEqual(qs["start"], ["30"])
        self.assertEqual(qs["gbv"], ["1"])
        self.assertEqual(qs["adtest-useragent"], ["Nokia6230"])

    def test_no_adtest_negative_control(self) -> None:
        url = build_url(q="test", adtest=False)
        qs = parse_qs(urlparse(url).query)
        self.assertNotIn("adtest", qs)
        self.assertNotIn("adtest-useragent", qs)


class TestParseSerp(unittest.TestCase):
    def test_parse_valid_xhtml(self) -> None:
        parsed = parse_serp(SAMPLE_XHTML)
        self.assertTrue(parsed["xhtml"])
        self.assertFalse(parsed["challenge"])
        self.assertFalse(parsed["update_browser"])
        self.assertEqual(parsed["page_indicator"], 3)
        self.assertEqual(len(parsed["results"]), 2)
        self.assertEqual(parsed["results"][0]["title"], "webview2 - Rust")
        self.assertEqual(parsed["results"][0]["display_url"], "docs.rs")
        self.assertEqual(parsed["results"][0]["snippet"], "Rust bindings for WebView2.")
        self.assertEqual(parsed["results"][0]["key"], "webview2 rust|docs rs")
        self.assertEqual(parsed["results"][1]["key"], "guia de webview2 en espanol|example org")
        self.assertEqual(len(parsed["notices"]), 1)

    def test_parse_js_challenge(self) -> None:
        parsed = parse_serp(SAMPLE_CHALLENGE_HTML)
        self.assertTrue(parsed["challenge"])
        self.assertEqual(parsed["results"], [])

    def test_parse_login_promo(self) -> None:
        parsed = parse_serp(SAMPLE_PROMO_HTML)
        self.assertFalse(parsed["challenge"])
        self.assertFalse(parsed["xhtml"])
        self.assertEqual(parsed["results"], [])
        self.assertIn("Antes de ir", parsed["title"])


class TestNormalizationAndComparison(unittest.TestCase):
    def test_norm_and_result_key_ignore_accents_and_punctuation(self) -> None:
        self.assertEqual(norm("  Guía: WebView2!  "), "guia webview2")
        self.assertEqual(
            result_key("Guía WebView2", "Example.org/es"),
            result_key("guia webview2", "example org es"),
        )

    def test_compare_keys(self) -> None:
        same = compare_keys(["a", "b"], ["a", "b"])
        self.assertTrue(same["exact_set"])
        self.assertTrue(same["same_order"])
        self.assertEqual(same["common"], 2)

        reordered = compare_keys(["a", "b"], ["b", "a"])
        self.assertTrue(reordered["exact_set"])
        self.assertFalse(reordered["same_order"])

        partial = compare_keys(["a", "b", "c"], ["b", "c", "d"])
        self.assertEqual(partial["common"], 2)
        self.assertEqual(partial["only_a"], 1)
        self.assertEqual(partial["only_b"], 1)
        self.assertEqual(partial["jaccard"], 0.5)


class TestHelpers(unittest.TestCase):
    def test_accept_language_for(self) -> None:
        self.assertEqual(accept_language_for("es"), "es-ES,es;q=0.9")
        self.assertEqual(accept_language_for("en"), "en-US,en;q=0.9")
        self.assertEqual(accept_language_for("de"), "de-DE,de;q=0.9")
        self.assertEqual(accept_language_for("ja"), "ja,ja;q=0.9,en;q=0.8")

    def test_resolve_proxies_precedence(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(resolve_proxies())

        with patch.dict(os.environ, {"PROXY_URL": "http://a:b@proxy.example.com:8080"}, clear=True):
            self.assertEqual(
                resolve_proxies()["https"],
                "http://a:b@proxy.example.com:8080",
            )
            self.assertEqual(
                resolve_proxies(proxy_url="http://explicit.example.com:9000")["https"],
                "http://explicit.example.com:9000",
            )

        with patch.dict(
            os.environ,
            {"PROXY_URL_TEMPLATE": "http://u-{slot}-{attempt}:p@proxy.example.com:8080"},
            clear=True,
        ):
            self.assertEqual(
                resolve_proxies(slot="s1", attempt=2)["http"],
                "http://u-s1-2:p@proxy.example.com:8080",
            )

    def test_load_dotenv_does_not_override_existing(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            env_file = Path(tmpdir) / ".env"
            env_file.write_text(
                '# comment\nPROXY_URL="http://from-file.example.com:8080"\nEXTRA_TEST_VAR=hello\n',
                encoding="utf-8",
            )
            with patch.dict(os.environ, {"PROXY_URL": "http://from-os.example.com:8080"}, clear=True):
                loaded = load_dotenv(env_file)
                self.assertEqual(os.environ["PROXY_URL"], "http://from-os.example.com:8080")
                self.assertEqual(os.environ["EXTRA_TEST_VAR"], "hello")
                self.assertEqual(loaded, {"EXTRA_TEST_VAR": "hello"})


if __name__ == "__main__":
    unittest.main()
