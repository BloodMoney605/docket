"""Pruebas de Web & Social Mentions."""

from __future__ import annotations

import json
import unittest
from urllib.parse import urlsplit

from app.core.mentions import (
    build_queries,
    clean_alias,
    dedupe_results,
    parse_github_users,
    parse_hackernews,
    parse_mastodon,
    parse_stackexchange,
    platform_links,
)
from app.modules.mentions.module import run
from tests.unit.fake_client import FakeResponse, make_ctx


def _raw_handler(kind, url, kwargs):
    host = urlsplit(url).hostname
    if host == "api.github.com" and "/search/users" in url:
        return FakeResponse(
            200,
            body=json.dumps(
                {
                    "items": [
                        {
                            "login": "Demo_User",
                            "html_url": "https://github.com/Demo_User",
                            "type": "User",
                        },
                        {
                            "login": "otro",
                            "html_url": "https://github.com/otro",
                            "type": "User",
                        },
                    ]
                }
            ),
            final_url=url,
        )
    if host == "gitlab.com":
        return FakeResponse(
            200,
            body=json.dumps(
                [
                    {
                        "username": "demo_user",
                        "name": "Blood Money",
                        "web_url": "https://gitlab.com/demo_user",
                        "bio": "Perfil de GitLab",
                    },
                    {"username": "otro", "name": "Otro"},
                ]
            ),
            final_url=url,
        )
    if host == "hn.algolia.com":
        return FakeResponse(
            200,
            body=json.dumps(
                {
                    "hits": [
                        {
                            "objectID": "1",
                            "title": "Proyecto de demo_user",
                            "url": "https://example.com/proyecto",
                            "story_text": "Menciona a demo_user",
                            "author": "alice",
                            "created_at": "2026-01-01T00:00:00Z",
                        },
                        {
                            "objectID": "2",
                            "title": "Otra cosa",
                            "url": "https://example.com/otra",
                            "story_text": "sin relación",
                        },
                    ]
                }
            ),
            final_url=url,
        )
    if host == "api.stackexchange.com":
        return FakeResponse(
            200,
            body=json.dumps(
                {
                    "items": [
                        {
                            "title": "Pregunta sobre demo_user",
                            "link": "https://stackoverflow.com/questions/1",
                            "body": "<p>demo_user en el cuerpo</p>",
                            "creation_date": 1767225600,
                        },
                        {
                            "title": "Otra pregunta",
                            "link": "https://stackoverflow.com/questions/2",
                            "body": "sin relación",
                        },
                    ]
                }
            ),
            final_url=url,
        )
    if host == "mastodon.social":
        return FakeResponse(
            200,
            body=json.dumps(
                {
                    "accounts": [],
                    "statuses": [
                        {
                            "content": "<p>Hablo de demo_user</p>",
                            "url": "https://mastodon.social/@alice/1",
                            "account": {"username": "alice"},
                            "created_at": "2026-01-01T00:00:00Z",
                        },
                        {
                            "content": "<p>Otra publicación</p>",
                            "url": "https://mastodon.social/@alice/2",
                            "account": {"username": "alice"},
                        },
                    ],
                }
            ),
            final_url=url,
        )
    return FakeResponse(404, body="{}", final_url=url)


def handler(kind, url, kwargs):
    """Adapta la respuesta al contrato real de ``get_json``."""
    result = _raw_handler(kind, url, kwargs)
    if isinstance(result, FakeResponse):
        return result.json(), result
    return result


class MentionParserTests(unittest.TestCase):
    def test_alias_and_platform_links(self):
        self.assertEqual(clean_alias(" @Demo_User "), "Demo_User")
        links = platform_links("demo_user")
        names = {item["name"] for item in links}
        self.assertIn("LinkedIn", names)
        self.assertIn("X / Twitter", names)
        self.assertIn("Instagram", names)
        self.assertIn("Facebook", names)
        self.assertIn("Reddit", names)
        self.assertIn("GitHub", names)
        self.assertIn("Mastodon", names)
        self.assertIn("Stack Overflow", names)
        linkedin = next(item for item in links if item["name"] == "LinkedIn")
        self.assertIn("/in/demo_user/", linkedin["profile_url"])
        self.assertIn("keywords=demo_user", linkedin["search_url"])
        self.assertIn("site%3Alinkedin.com", linkedin["site_search_url"])

    def test_queries_cover_linkedin_and_other_networks(self):
        queries = build_queries("demo_user")
        texts = " ".join(item["query"] for item in queries)
        self.assertIn("site:linkedin.com", texts)
        self.assertIn("site:x.com", texts)
        self.assertIn("site:instagram.com", texts)
        self.assertIn("site:github.com", texts)
        self.assertIn("site:reddit.com", texts)
        self.assertIn('"demo_user"', texts)
        for item in queries:
            self.assertEqual(set(item["links"]), {"google", "bing", "duckduckgo", "qwant"})
            self.assertTrue(all(url.startswith("https://") for url in item["links"].values()))

    def test_full_name_links_are_searches_not_fake_profiles(self):
        links = platform_links("John Doe", named=True)
        linkedin = next(item for item in links if item["name"] == "LinkedIn")
        self.assertEqual(linkedin["profile_url"], "")
        self.assertIn("keywords=John+Doe", linkedin["search_url"])
        self.assertIn("site%3Alinkedin.com", linkedin["site_search_url"])

    def test_github_only_exact_login(self):
        payload = {
            "items": [
                {"login": "Demo_User", "html_url": "https://github.com/Demo_User"},
                {"login": "demo_user2", "html_url": "https://github.com/demo_user2"},
            ]
        }
        results = parse_github_users(payload, "demo_user")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "@Demo_User")
        self.assertEqual(results[0]["confidence"], "alta")

    def test_github_name_candidates_are_marked_medium(self):
        payload = {
            "items": [
                {"login": "alice", "html_url": "https://github.com/alice"},
                {"login": "alice2", "html_url": "https://github.com/alice2"},
            ]
        }
        results = parse_github_users(payload, "Alice Doe", allow_partial=True)
        self.assertEqual(len(results), 2)
        self.assertTrue(all(item["confidence"] == "media" for item in results))

    def test_parsers_ignore_non_matching_items(self):
        hn = parse_hackernews(
            {
                "hits": [
                    {"title": "demo_user", "url": "https://example.com/a", "objectID": "1"},
                    {"title": "otra", "url": "https://example.com/b", "objectID": "2"},
                ]
            },
            "demo_user",
        )
        self.assertEqual(len(hn), 1)
        stack = parse_stackexchange(
            {
                "items": [
                    {"title": "x", "body": "demo_user", "link": "https://stackoverflow.com/q/1"},
                    {"title": "y", "body": "nada", "link": "https://stackoverflow.com/q/2"},
                ]
            },
            "demo_user",
        )
        self.assertEqual(len(stack), 1)
        mastodon = parse_mastodon(
            {
                "statuses": [
                    {
                        "content": "<p>demo_user</p>",
                        "url": "https://mastodon.social/@a/1",
                        "account": {"username": "a"},
                    }
                ]
            },
            "demo_user",
        )
        self.assertEqual(len(mastodon), 1)
        self.assertEqual(mastodon[0]["kind"], "mention")

    def test_dedupe_prefers_profile(self):
        results = dedupe_results(
            [
                {"kind": "mention", "url": "https://example.com/x/", "platform": "A"},
                {"kind": "profile", "url": "https://example.com/x", "platform": "A"},
            ]
        )
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["kind"], "profile")


class MentionModuleTests(unittest.TestCase):
    def test_module_combines_live_sources_and_manual_searches(self):
        result = run(make_ctx("demo_user", handler, target_type="username"))
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.data["counts"]["profiles"], 2)
        self.assertEqual(result.data["counts"]["mentions"], 3)
        self.assertEqual(len(result.data["checked_sources"]), 5)
        self.assertEqual(len(result.data["platforms"]), 16)
        self.assertEqual(len(result.data["queries"]), 9)
        platforms = {item["platform"] for item in result.data["results"]}
        self.assertEqual(platforms, {"GitHub", "GitLab", "Hacker News", "Stack Overflow", "Mastodon"})
        self.assertTrue(any(item["url"] == "https://github.com/Demo_User" for item in result.data["results"]))
        self.assertEqual(len(result.sources), 5)

    def test_module_supports_full_name_as_text(self):
        result = run(make_ctx("John Doe", handler, target_type="text"))
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.data["query"], "John Doe")
        self.assertEqual(len(result.data["platforms"]), 16)
        self.assertTrue(all(item["profile_url"] == "" for item in result.data["platforms"]))

    def test_source_failures_keep_manual_links(self):
        def failing(kind, url, kwargs):
            raise RuntimeError("sin red")

        result = run(make_ctx("demo_user", failing, target_type="username"))
        self.assertEqual(result.status, "partial")
        self.assertEqual(result.data["results"], [])
        self.assertEqual(len(result.data["source_errors"]), 5)
        self.assertEqual(len(result.data["platforms"]), 16)
        self.assertTrue(result.data["queries"])
        self.assertTrue(result.errors)


if __name__ == "__main__":
    unittest.main()
