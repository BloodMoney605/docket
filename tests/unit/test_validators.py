"""Pruebas de validadores."""

from __future__ import annotations

import unittest

from app.core.errors import ValidationError
from app.security.validators import (
    clean_text,
    is_ip,
    normalize_domain,
    normalize_email,
    normalize_github_repo,
    normalize_github_username,
    normalize_host,
    normalize_ip,
    normalize_url,
    normalize_username,
    parse_port,
    strip_control,
)


class ValidatorTests(unittest.TestCase):
    def test_domain_normalization(self):
        self.assertEqual(normalize_domain("https://www.Example.com/path"), "www.example.com")
        self.assertEqual(normalize_domain("example.com."), "example.com")
        self.assertEqual(normalize_domain("münich.de"), "xn--mnich-kva.de")

    def test_invalid_domains(self):
        for value in ("", "localhost", "-bad.com", "bad-.com", "bad..com", "a.1", "example"):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                normalize_domain(value)

    def test_ip(self):
        self.assertEqual(normalize_ip("8.8.8.8"), "8.8.8.8")
        self.assertEqual(normalize_ip("[2001:4860:4860::8888]"), "2001:4860:4860::8888")
        self.assertTrue(is_ip("127.0.0.1"))
        with self.assertRaises(ValidationError):
            normalize_ip("999.1.1.1")
        with self.assertRaises(ValidationError):
            normalize_ip("fe80::1%eth0")

    def test_host(self):
        self.assertEqual(normalize_host("Example.com"), "example.com")
        self.assertEqual(normalize_host("1.1.1.1"), "1.1.1.1")

    def test_url_normalization(self):
        self.assertEqual(normalize_url("Example.com"), "https://example.com/")
        self.assertEqual(
            normalize_url("HTTPS://Example.COM:443/a?b=1#frag"), "https://example.com/a?b=1"
        )
        self.assertEqual(normalize_url("http://[::1]:8080/x"), "http://[::1]:8080/x")
        self.assertEqual(
            normalize_url("https://example.com:8443/x"), "https://example.com:8443/x"
        )

    def test_url_rejection(self):
        for value in (
            "file:///etc/passwd",
            "javascript:alert(1)",
            "http://user:pass@example.com/",
            "http://example.com/a b",
            "ftp://example.com/",
        ):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                normalize_url(value)

    def test_email(self):
        self.assertEqual(normalize_email("User+tag@Example.COM"), "user+tag@example.com")
        for value in ("bad", "a@b", "a@@b.com", ".a@example.com", "a..b@example.com"):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                normalize_email(value)

    def test_usernames(self):
        self.assertEqual(normalize_username("@some_user"), "some_user")
        self.assertEqual(normalize_github_username("torvalds"), "torvalds")
        self.assertEqual(normalize_github_repo("Torvalds/Linux"), "Torvalds/Linux")
        with self.assertRaises(ValidationError):
            normalize_github_username("-bad")
        with self.assertRaises(ValidationError):
            normalize_github_repo("owner")
        with self.assertRaises(ValidationError):
            normalize_username("bad user")

    def test_port(self):
        self.assertEqual(parse_port(None, 443), 443)
        self.assertEqual(parse_port("8443"), 8443)
        for value in ("0", "70000", "abc"):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                parse_port(value)

    def test_text_cleanup(self):
        self.assertEqual(strip_control("a\x00b\x1fc"), "abc")
        self.assertEqual(clean_text("x" * 20, max_length=10), "x" * 10)


if __name__ == "__main__":
    unittest.main()
