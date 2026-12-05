"""Pruebas del grafo, timeline y reporte sin red."""

from __future__ import annotations

import unittest

from app.core.graph import build_graph
from app.core.graph_export import graphml, neo4j
from app.core.report import build_report
from app.core.timeline import build_timeline


def investigation() -> dict:
    return {
        "id": 1,
        "target": "example.com",
        "target_type": "domain",
        "status": "completed",
        "mode": "fast",
        "created_at": "2026-01-01T00:00:00+00:00",
        "started_at": "2026-01-01T00:00:01+00:00",
        "finished_at": "2026-01-01T00:00:03+00:00",
        "duration_ms": 2000,
        "modules": [
            {
                "module": "dns",
                "status": "ok",
                "started_at": "2026-01-01T00:00:01+00:00",
                "finished_at": "2026-01-01T00:00:02+00:00",
                "duration_ms": 1000,
                "data": {
                    "domain": "example.com",
                    "A": [{"value": "93.184.216.34"}],
                    "MX": [{"value": "mail.example.com"}],
                },
                "sources": [{"name": "DoH", "url": "https://dns.example/"}],
            },
            {
                "module": "http",
                "status": "ok",
                "started_at": "2026-01-01T00:00:02+00:00",
                "finished_at": "2026-01-01T00:00:03+00:00",
                "duration_ms": 1000,
                "data": {
                    "domain": "example.com",
                    "url": "https://example.com/",
                    "email": "security@mail.example.com",
                },
                "sources": [{"name": "HTTP", "url": "https://example.com/"}],
            },
        ],
    }


class GraphTests(unittest.TestCase):
    def test_graph_extracts_and_correlates_entities(self):
        graph = build_graph(investigation())
        self.assertIn("analytics", graph)
        self.assertGreater(graph["analytics"]["average_degree"], 0)
        self.assertTrue(graph["analytics"]["components"])
        types = {node["type"] for node in graph["nodes"]}
        self.assertIn("domain", types)
        self.assertIn("ip", types)
        self.assertIn("email", types)
        self.assertIn("url", types)
        self.assertTrue(any(edge["relation"] == "resolves_to" for edge in graph["edges"]))
        self.assertFalse(any(node["type"] == "source" for node in graph["nodes"]))
        self.assertTrue(graph["sources"])
        self.assertTrue(
            any(item["value"] == "mail.example.com" and item["count"] >= 2 for item in graph["correlations"])
        )

    def test_graph_ignores_search_navigation(self):
        data = {
            "target": "alice",
            "target_type": "username",
            "modules": [
                {
                    "module": "dorks",
                    "status": "ok",
                    "data": {
                        "dorks": [
                            {
                                "label": "Búsqueda",
                                "query": '"alice"',
                                "links": {
                                    "google": "https://www.google.com/search?q=alice",
                                    "bing": "https://www.bing.com/search?q=alice",
                                },
                            }
                        ]
                    },
                },
                {
                    "module": "mentions",
                    "status": "ok",
                    "data": {
                        "query": "alice",
                        "results": [
                            {
                                "platform": "GitHub",
                                "kind": "profile",
                                "title": "@alice",
                                "url": "https://github.com/alice",
                            }
                        ],
                        "platforms": [
                            {
                                "name": "LinkedIn",
                                "search_url": "https://www.linkedin.com/search/results/all/?keywords=alice",
                            }
                        ],
                        "queries": [{"query": '"alice"', "links": {"google": "https://www.google.com/search?q=alice"}}],
                    },
                },
            ],
        }
        graph = build_graph(data)
        values = {node["value"] for node in graph["nodes"]}
        self.assertIn("https://github.com/alice", values)
        self.assertNotIn("https://www.google.com/search?q=alice", values)
        self.assertNotIn("https://www.linkedin.com/search/results/all/?keywords=alice", values)

    def test_profile_edges_only_link_matching_urls(self):
        data = {
            "target": "alice",
            "target_type": "username",
            "modules": [
                {
                    "module": "mentions",
                    "status": "ok",
                    "data": {
                        "query": "alice",
                        "results": [
                            {"platform": "GitHub", "url": "https://github.com/alice"},
                            {"platform": "Other", "url": "https://example.net/about"},
                        ],
                    },
                }
            ],
        }
        graph = build_graph(data)
        profile_edges = [edge for edge in graph["edges"] if edge["relation"] == "profile_at"]
        self.assertEqual(len(profile_edges), 1)
        target_url = next(node for node in graph["nodes"] if node["value"] == "https://github.com/alice")
        self.assertEqual(profile_edges[0]["target"], target_url["id"])

    def test_graph_excludes_uncertain_and_not_found_profiles(self):
        data = {
            "target": "alice",
            "target_type": "username",
            "modules": [
                {
                    "module": "username",
                    "status": "ok",
                    "data": {
                        "username": "alice",
                        "results": [
                            {
                                "site": "GitHub",
                                "url": "https://github.com/alice",
                                "state": "found",
                            },
                            {
                                "site": "LinkedIn",
                                "url": "https://www.linkedin.com/in/alice/",
                                "state": "uncertain",
                            },
                            {
                                "site": "Other",
                                "url": "https://example.net/not-found",
                                "state": "not_found",
                            },
                        ],
                    },
                    "sources": [
                        {"name": "Perfil: GitHub", "url": "https://github.com/alice"},
                        {"name": "Perfil: LinkedIn", "url": "https://www.linkedin.com/in/alice/"},
                        {"name": "Perfil: Other", "url": "https://example.net/not-found"},
                    ],
                }
            ],
        }
        graph = build_graph(data)
        urls = {node["value"]: node for node in graph["nodes"] if node["type"] == "url"}
        self.assertIn("https://github.com/alice", urls)
        self.assertNotIn("https://www.linkedin.com/in/alice/", urls)
        self.assertNotIn("https://example.net/not-found", urls)
        self.assertFalse(any("state" in node for node in graph["nodes"]))
        source_urls = {item["url"] for item in graph["sources"]}
        self.assertIn("https://github.com/alice", source_urls)
        self.assertNotIn("https://www.linkedin.com/in/alice/", source_urls)
        self.assertNotIn("https://example.net/not-found", source_urls)

    def test_graph_attaches_explicit_profile_country(self):
        data = {
            "target": "alice",
            "target_type": "username",
            "modules": [
                {
                    "module": "username",
                    "status": "ok",
                    "data": {
                        "username": "alice",
                        "results": [
                            {
                                "site": "GitHub",
                                "url": "https://github.com/alice",
                                "state": "found",
                                "profile": {"location": "Moscow, Russia"},
                            }
                        ],
                    },
                }
            ],
        }
        graph = build_graph(data)
        url = next(node for node in graph["nodes"] if node["value"] == "https://github.com/alice")
        self.assertEqual(url["country_code"], "RU")
        self.assertEqual(url["country_es"], "Rusia")

    def test_graph_exports(self):
        graph = build_graph(investigation())
        xml = graphml(graph)
        self.assertIn("<graphml", xml)
        self.assertIn("example.com", xml)
        self.assertIn("<edge", xml)
        exported = neo4j(graph)
        self.assertTrue(exported["nodes"])
        self.assertTrue(exported["relationships"])
        self.assertTrue(all("labels" in node for node in exported["nodes"]))

    def test_timeline_and_report(self):
        graph = build_graph(investigation())
        timeline = build_timeline(investigation(), graph)
        report = build_report(investigation(), graph, timeline)
        self.assertGreaterEqual(timeline["count"], 6)
        self.assertEqual(report["summary"]["graph_nodes"], len(graph["nodes"]))
        self.assertGreater(report["summary"]["modules"], 0)
        self.assertTrue(report["entities"])


if __name__ == "__main__":
    unittest.main()
