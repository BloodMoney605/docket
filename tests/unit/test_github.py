"""Pruebas de GitHub y forks."""

from __future__ import annotations

import unittest
from urllib.parse import urlsplit

from app.modules.github.module import run
from tests.unit.fake_client import FakeResponse, make_ctx

PROFILE = {
    "login": "octocat",
    "name": "The Octocat",
    "bio": "bio",
    "company": "GitHub",
    "blog": "https://example.com",
    "location": "Earth",
    "email": None,
    "twitter_username": "octo",
    "avatar_url": "https://example.com/avatar.png",
    "html_url": "https://github.com/octocat",
    "created_at": "2010-01-01T00:00:00Z",
    "updated_at": "2026-01-01T00:00:00Z",
    "type": "User",
    "public_repos": 2,
    "public_gists": 1,
    "followers": 5,
    "following": 3,
}
REPOS = [
    {
        "full_name": "octocat/Hello-World",
        "html_url": "https://github.com/octocat/Hello-World",
        "description": "demo",
        "language": "Python",
        "stargazers_count": 10,
        "forks_count": 2,
        "open_issues_count": 0,
        "fork": False,
        "archived": False,
        "created_at": "2010-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z",
        "pushed_at": "2026-01-01T00:00:00Z",
        "topics": ["demo"],
    },
    {
        "full_name": "octocat/fork",
        "html_url": "https://github.com/octocat/fork",
        "description": "",
        "language": "Go",
        "stargazers_count": 1,
        "forks_count": 0,
        "open_issues_count": 0,
        "fork": True,
        "archived": False,
        "created_at": "2020-01-01T00:00:00Z",
        "updated_at": "2025-01-01T00:00:00Z",
        "pushed_at": "2025-01-01T00:00:00Z",
        "topics": [],
    },
]
REPO = {
    "full_name": "o/r",
    "html_url": "https://github.com/o/r",
    "description": "repo",
    "language": "Python",
    "stargazers_count": 10,
    "forks_count": 2,
    "network_count": 2,
    "subscribers_count": 3,
    "open_issues_count": 1,
    "default_branch": "main",
    "license": {"spdx_id": "MIT"},
    "homepage": "https://example.com",
    "owner": {"login": "o"},
    "fork": False,
    "archived": False,
    "created_at": "2020-01-01T00:00:00Z",
    "updated_at": "2026-01-01T00:00:00Z",
    "pushed_at": "2026-01-01T00:00:00Z",
    "topics": ["osint"],
}
FORKS = [
    {
        "owner": {"login": "f1"},
        "html_url": "https://github.com/f1/r",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2025-01-01T00:00:00Z",
        "pushed_at": "2025-01-01T00:00:00Z",
        "stargazers_count": 5,
        "forks_count": 0,
        "open_issues_count": 0,
        "default_branch": "main",
    }
]
EVENTS = [
    {
        "type": "PushEvent",
        "created_at": "2026-01-01T00:00:00Z",
        "repo": {"name": "octocat/Hello-World"},
        "payload": {"commits": [{"author": {"email": "octo@example.com"}}]},
    }
]


def handler_factory(token_seen=None):
    def handler(kind, url, kwargs):
        if token_seen is not None:
            token_seen.append(kwargs.get("headers", {}).get("Authorization", ""))
        path = urlsplit(url).path
        rate = {"x-ratelimit-limit": "60", "x-ratelimit-remaining": "59", "x-ratelimit-reset": "1700000000"}
        if path == "/users/octocat":
            return PROFILE, FakeResponse(200, headers=rate)
        if path == "/users/octocat/repos":
            return REPOS, FakeResponse(200, headers=rate)
        if path == "/users/octocat/orgs":
            return [{"login": "github"}], FakeResponse(200, headers=rate)
        if path == "/users/octocat/gists":
            return [{"id": "1", "description": "gist", "html_url": "https://gist.github.com/1"}], FakeResponse(200, headers=rate)
        if path == "/users/octocat/events/public":
            return EVENTS, FakeResponse(200, headers=rate)
        if path == "/repos/o/r":
            return REPO, FakeResponse(200, headers=rate)
        if path == "/repos/o/r/forks":
            return FORKS, FakeResponse(200, headers=rate)
        if path == "/repos/o/r/contributors":
            return [{"login": "alice", "contributions": 10, "html_url": "https://github.com/alice"}], FakeResponse(200, headers=rate)
        if path == "/repos/o/r/commits":
            return [{"author": {"email": "a@example.com"}, "committer": {"email": "c@example.com"}}], FakeResponse(200, headers=rate)
        return None, FakeResponse(404, headers=rate)

    return handler


class GitHubTests(unittest.TestCase):
    def test_user(self):
        result = run(make_ctx("octocat", handler_factory()))
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.data["mode"], "user")
        self.assertEqual(result.data["profile"]["login"], "octocat")
        self.assertEqual(result.data["stats"]["forked_repos"], 1)
        self.assertEqual(result.data["forks"]["count"], 1)
        self.assertIn("octo@example.com", result.data["emails"])
        self.assertEqual(result.data["organizations"], ["github"])
        self.assertTrue(any("Sin token" in warning for warning in result.warnings))

    def test_repo_forks(self):
        result = run(make_ctx("o/r", handler_factory()))
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.data["mode"], "repo")
        self.assertEqual(result.data["forks"]["count"], 2)
        self.assertEqual(result.data["forks"]["returned"], 1)
        self.assertEqual(result.data["forks"]["items"][0]["owner"], "f1")
        self.assertEqual(result.data["forks"]["top_by_stars"][0]["stars"], 5)
        self.assertEqual(result.data["contributors"][0]["login"], "alice")
        self.assertIn("a@example.com", result.data["emails"])

    def test_repo_partial_when_contributors_blocked(self):
        base = handler_factory()

        def partial(kind, url, kwargs):
            if "/contributors" in url:
                return None, FakeResponse(403, headers={"x-ratelimit-remaining": "40"})
            return base(kind, url, kwargs)

        result = run(make_ctx("o/r", partial))
        self.assertEqual(result.status, "partial")
        self.assertEqual(result.errors[0]["code"], "partial_source")
        self.assertIn("contributors", result.errors[0]["message"])
        self.assertEqual(result.data["stats"]["stars"], 10)
        self.assertEqual(result.data["forks"]["returned"], 1)

    def test_not_found(self):
        def missing(kind, url, kwargs):
            return None, FakeResponse(404, headers={"x-ratelimit-remaining": "10"})

        result = run(make_ctx("octocat", missing))
        self.assertEqual(result.errors[0]["code"], "not_found")

    def test_rate_limit(self):
        def limited(kind, url, kwargs):
            return None, FakeResponse(
                403,
                headers={"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1700000000"},
            )

        result = run(make_ctx("octocat", limited))
        self.assertEqual(result.errors[0]["code"], "rate_limited")

    def test_token_header_and_no_leak(self):
        from pathlib import Path
        from tests.unit.support import make_settings

        seen = []
        settings = make_settings(Path("."), github_token="secret-token-value")
        result = run(make_ctx("octocat", handler_factory(seen), settings=settings))
        self.assertTrue(any(value == "Bearer secret-token-value" for value in seen))
        self.assertNotIn("secret-token-value", str(result.to_dict()))

    def test_invalid_github_username(self):
        result = run(make_ctx("bad.name", handler_factory(), target_type="username"))
        self.assertEqual(result.status, "error")
        self.assertEqual(result.errors[0]["code"], "github_error")


if __name__ == "__main__":
    unittest.main()
