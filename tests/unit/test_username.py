"""Pruebas de Username Intelligence."""

from __future__ import annotations

import json
import unittest
from urllib.parse import urlsplit

from app.modules.username.module import _steam_profile, run
from app.modules.username.sites import SITES
from tests.unit.fake_client import FakeResponse, make_ctx


def handler(kind, url, kwargs):
    host = urlsplit(url).hostname
    if kind == "fetch" and "api.github.com/users/" in url:
        return FakeResponse(
            200,
            body='{"login":"octocat"}',
            headers={"Content-Type": "application/json"},
            final_url=url,
        )
    if kind == "fetch" and "gitlab.com/api/v4/users" in url:
        return FakeResponse(200, body="[]", headers={"Content-Type": "application/json"}, final_url=url)
    if kind == "fetch" and "codeforces.com/api/user.info" in url:
        return FakeResponse(
            400,
            body='{"status":"FAILED","comment":"User with handle demo_user not found"}',
            headers={"Content-Type": "application/json"},
            final_url=url,
        )
    if host == "github.com":
        return FakeResponse(200, body="<html>profile</html>", final_url=url)
    if host == "www.reddit.com":
        return FakeResponse(404, final_url=url)
    if host == "www.instagram.com":
        return FakeResponse(200, body="<html>log in</html>", final_url=url)
    if host == "x.com":
        return FakeResponse(200, body="this account doesn’t exist", final_url=url)
    if host == "www.tiktok.com":
        return FakeResponse(200, body="couldn't find this account", final_url=url)
    if host == "t.me":
        raise RuntimeError("sin respuesta")
    return FakeResponse(404, final_url=url)


class UsernameTests(unittest.TestCase):
    def test_steam_profile_country(self):
        body = """
        <script>
        var g_rgProfileData = {"personaname":"kyuler","avatarfull":"https://avatars.example/kyuler.jpg","country":"RU","summary":"public bio"};
        </script>
        <div class="profile_location">Russia</div>
        """
        entry = _steam_profile(body, "kyuler", "https://steamcommunity.com/id/kyuler", {"state": "found"})
        profile = entry["profile"]
        self.assertEqual(profile["name"], "kyuler")
        self.assertEqual(profile["country_code"], "RU")
        self.assertEqual(profile["country_es"], "Rusia")
        self.assertEqual(profile["location"], "Russia")

    def test_steam_xml_profile_country(self):
        body = """<?xml version="1.0" encoding="UTF-8"?>
        <profile><steamID>kYuLeR</steamID><customURL>Kyuler</customURL>
        <avatarFull>https://avatars.example/kyuler.jpg</avatarFull>
        <location>Russian Federation</location><summary>public bio</summary></profile>"""
        entry = _steam_profile(body, "kyuler", "https://steamcommunity.com/id/kyuler", {"state": "found"})
        profile = entry["profile"]
        self.assertEqual(profile["name"], "kYuLeR")
        self.assertEqual(profile["country_code"], "RU")
        self.assertEqual(profile["country_es"], "Rusia")

    def test_states(self):
        result = run(make_ctx("octocat", handler, target_type="username"))
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.data["checked"], len(SITES))
        by_site = {item["site"]: item for item in result.data["results"]}
        self.assertEqual(by_site["GitHub"]["state"], "found")
        self.assertEqual(by_site["GitHub"]["confidence"], "alta")
        self.assertEqual(by_site["Reddit"]["state"], "not_found")
        self.assertEqual(by_site["Instagram"]["state"], "uncertain")
        self.assertEqual(by_site["X (Twitter)"]["state"], "not_found")
        self.assertEqual(by_site["TikTok"]["state"], "not_found")
        self.assertEqual(by_site["Telegram"]["state"], "uncertain")
        self.assertEqual(by_site["GitLab"]["state"], "not_found")
        self.assertEqual(by_site["Codeforces"]["state"], "not_found")
        self.assertGreaterEqual(result.data["found_count"], 1)
        self.assertTrue(result.sources)
        source_names = [source.name for source in result.sources]
        self.assertIn("Perfil: GitHub", source_names)
        self.assertNotIn("Perfil: Instagram", source_names)
        self.assertNotIn("Perfil: Telegram", source_names)

    def test_api_found(self):
        def api_found(kind, url, kwargs):
            if "gitlab.com/api/v4/users" in url:
                return FakeResponse(
                    200,
                    body='[{"username":"demo_user","name":"Demo User"}]',
                    headers={"Content-Type": "application/json"},
                    final_url=url,
                )
            if "codeforces.com/api/user.info" in url:
                return FakeResponse(
                    200,
                    body='{"status":"OK","result":[{"handle":"demo_user","rating":1500}]}',
                    headers={"Content-Type": "application/json"},
                    final_url=url,
                )
            return FakeResponse(404, final_url=url)

        result = run(make_ctx("demo_user", api_found, target_type="username"))
        by_site = {item["site"]: item for item in result.data["results"]}
        self.assertEqual(by_site["GitLab"]["state"], "found")
        self.assertEqual(by_site["GitLab"]["confidence"], "alta")
        self.assertEqual(by_site["Codeforces"]["state"], "found")
        self.assertIn("1500", by_site["Codeforces"]["detail"])

    def test_no_200_blind_found(self):
        def all_200(kind, url, kwargs):
            return FakeResponse(200, body="ok", final_url=url)

        result = run(make_ctx("octocat", all_200, target_type="username"))
        # Un 200 sin API ni marcador positivo no debe convertirse en "found".
        by_site = {item["site"]: item for item in result.data["results"]}
        self.assertEqual(by_site["Instagram"]["state"], "uncertain")
        self.assertEqual(by_site["Facebook"]["state"], "uncertain")
        self.assertEqual(by_site["Bitbucket"]["state"], "uncertain")

    def test_github_html_fallback_when_api_rate_limited(self):
        def handler(kind, url, kwargs):
            if "api.github.com" in url:
                return FakeResponse(403, body="{}", headers={"Content-Type": "application/json"}, final_url=url)
            if "github.com" in url:
                return FakeResponse(200, body="<div class='vcard-details'>profile</div>", final_url=url)
            return FakeResponse(404, final_url=url)

        result = run(make_ctx("torvalds", handler, target_type="username"))
        by_site = {item["site"]: item for item in result.data["results"]}
        self.assertEqual(by_site["GitHub"]["state"], "found")
        self.assertIn("github.com", by_site["GitHub"]["url"])

    def test_github_profile_data(self):
        def handler(kind, url, kwargs):
            if "api.github.com/users/demo" in url:
                return FakeResponse(
                    200,
                    body=json.dumps(
                        {
                            "login": "demo",
                            "name": "Demo User",
                            "avatar_url": "https://avatars.githubusercontent.com/u/1",
                            "bio": "Bio de GitHub",
                            "followers": 10,
                            "following": 2,
                            "public_repos": 7,
                        }
                    ),
                    headers={"Content-Type": "application/json"},
                    final_url=url,
                )
            return FakeResponse(404, final_url=url)

        result = run(make_ctx("demo", handler, target_type="username"))
        entry = {item["site"]: item for item in result.data["results"]}["GitHub"]
        self.assertEqual(entry["state"], "found")
        self.assertEqual(entry["profile"]["name"], "Demo User")
        self.assertEqual(entry["profile"]["repos"], 7)
        self.assertIn("avatars.githubusercontent.com", entry["profile"]["avatar"])

    def test_roblox_api_found(self):
        def handler(kind, url, kwargs):
            if "users.roblox.com/v1/users/search" in url:
                return FakeResponse(
                    200,
                    body=json.dumps(
                        {
                            "data": [
                                {
                                    "id": 123,
                                    "name": "Demo",
                                    "displayName": "Demo User",
                                    "hasVerifiedBadge": True,
                                }
                            ]
                        }
                    ),
                    headers={"Content-Type": "application/json"},
                    final_url=url,
                )
            if "thumbnails.roblox.com/v1/users/avatar-headshot" in url:
                return FakeResponse(
                    200,
                    body=json.dumps(
                        {"data": [{"imageUrl": "https://tr.rbxcdn.com/avatar.png"}]}
                    ),
                    headers={"Content-Type": "application/json"},
                    final_url=url,
                )
            return FakeResponse(404, final_url=url)

        result = run(make_ctx("Demo", handler, target_type="username"))
        entry = {item["site"]: item for item in result.data["results"]}["Roblox"]
        self.assertEqual(entry["state"], "found")
        self.assertEqual(entry["profile"]["id"], 123)
        self.assertEqual(entry["profile"]["name"], "Demo User")
        self.assertTrue(entry["profile"]["verified"])
        self.assertIn("rbxcdn.com", entry["profile"]["avatar"])
        self.assertIn("/users/123/profile", entry["url"])

    def test_roblox_api_missing_user(self):
        def handler(kind, url, kwargs):
            if "users.roblox.com/v1/users/search" in url:
                return FakeResponse(
                    200,
                    body='{"data":[]}',
                    headers={"Content-Type": "application/json"},
                    final_url=url,
                )
            return FakeResponse(404, final_url=url)

        result = run(make_ctx("nadie", handler, target_type="username"))
        entry = {item["site"]: item for item in result.data["results"]}["Roblox"]
        self.assertEqual(entry["state"], "not_found")
        self.assertEqual(entry["confidence"], "alta")

    def test_instagram_api_found(self):
        def handler(kind, url, kwargs):
            if "instagram.com/api/v1/users/web_profile_info" in url:
                return FakeResponse(
                    200,
                    body=json.dumps(
                        {
                            "data": {
                                "user": {
                                    "username": "demo_user",
                                    "full_name": "Demo User",
                                    "biography": "Bio de Instagram",
                                    "profile_pic_url_hd": "https://scontent.cdninstagram.com/avatar.jpg",
                                    "edge_followed_by": {"count": 1234},
                                    "edge_follow": {"count": 56},
                                    "edge_owner_to_timeline_media": {"count": 78},
                                    "is_verified": True,
                                    "is_private": False,
                                }
                            }
                        }
                    ),
                    headers={"Content-Type": "application/json"},
                    final_url=url,
                )
            return FakeResponse(404, final_url=url)

        result = run(make_ctx("demo_user", handler, target_type="username"))
        entry = {item["site"]: item for item in result.data["results"]}["Instagram"]
        self.assertEqual(entry["state"], "found")
        self.assertEqual(entry["confidence"], "alta")
        self.assertIn("Instagram API", entry["detail"])
        self.assertEqual(entry["profile"]["name"], "Demo User")
        self.assertEqual(entry["profile"]["followers"], 1234)
        self.assertTrue(entry["profile"]["verified"])
        self.assertIn("cdninstagram.com", entry["profile"]["avatar"])

    def test_instagram_api_missing_user(self):
        def handler(kind, url, kwargs):
            if "instagram.com/api/v1/users/web_profile_info" in url:
                return FakeResponse(
                    200,
                    body='{"data":{"user":null}}',
                    headers={"Content-Type": "application/json"},
                    final_url=url,
                )
            return FakeResponse(404, final_url=url)

        result = run(make_ctx("nadie", handler, target_type="username"))
        entry = {item["site"]: item for item in result.data["results"]}["Instagram"]
        self.assertEqual(entry["state"], "not_found")
        self.assertEqual(entry["confidence"], "alta")

    def test_minecraft_api_found(self):
        def handler(kind, url, kwargs):
            if "api.minecraftservices.com/minecraft/profile/lookup/name/demo" in url:
                return FakeResponse(
                    200,
                    body=json.dumps(
                        {"id": "069a79f444e94726a5befca90e38aaf5", "name": "Demo"}
                    ),
                    headers={"Content-Type": "application/json"},
                    final_url=url,
                )
            return FakeResponse(404, final_url=url)

        result = run(make_ctx("demo", handler, target_type="username"))
        entry = {item["site"]: item for item in result.data["results"]}["Minecraft"]
        self.assertEqual(entry["state"], "found")
        self.assertEqual(entry["confidence"], "alta")
        self.assertIn("Mojang API", entry["detail"])
        self.assertEqual(entry["profile"]["name"], "Demo")
        self.assertEqual(entry["profile"]["uuid"], "069a79f444e94726a5befca90e38aaf5")
        self.assertIn("mc-heads.net", entry["profile"]["avatar"])

    def test_minecraft_api_missing_user(self):
        def handler(kind, url, kwargs):
            if "api.minecraftservices.com" in url:
                return FakeResponse(
                    404,
                    body='{"errorMessage":"Couldn\'t find any profile"}',
                    headers={"Content-Type": "application/json"},
                    final_url=url,
                )
            return FakeResponse(404, final_url=url)

        result = run(make_ctx("nadie", handler, target_type="username"))
        entry = {item["site"]: item for item in result.data["results"]}["Minecraft"]
        self.assertEqual(entry["state"], "not_found")
        self.assertEqual(entry["confidence"], "alta")

    def test_instagram_html_fallback_when_api_blocked(self):
        page = (
            '<script>require([{"__bbox":{"result":{"data":{"xig_user_by_igid_v2":'
            '{"full_name":"Demo User","username":"demo_user","biography":"Bio",'
            '"is_verified":true,"follower_count":321,"following_count":12,'
            '"is_private":false,"profile_pic_url":"https://scontent.cdninstagram.com/a.jpg"}'
            '}}}]);</script>'
        )

        def handler(kind, url, kwargs):
            if "instagram.com/api/v1/users/web_profile_info" in url:
                return FakeResponse(429, body="", final_url=url)
            if "instagram.com/demo_user/" in url:
                return FakeResponse(200, body=page, final_url=url)
            return FakeResponse(404, final_url=url)

        result = run(make_ctx("demo_user", handler, target_type="username"))
        entry = {item["site"]: item for item in result.data["results"]}["Instagram"]
        self.assertEqual(entry["state"], "found")
        self.assertEqual(entry["confidence"], "alta")
        self.assertIn("HTML público", entry["detail"])
        self.assertEqual(entry["profile"]["name"], "Demo User")
        self.assertEqual(entry["profile"]["followers"], 321)
        self.assertTrue(entry["profile"]["verified"])


if __name__ == "__main__":
    unittest.main()
