"""Pruebas del servidor MCP y de sus adaptadores de módulos."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from app.core.results import ModuleResult
from app.engine.registry import ModuleRegistry, ModuleSpec

HAS_MCP = importlib.util.find_spec("mcp") is not None

if HAS_MCP:
    from app import APP_NAME
    from app.mcp_server import (
        _detect,
        _timed_run,
        crypto_intelligence,
        file_intelligence,
        investigate,
        list_modules,
        pcap_intelligence,
        phone_intelligence,
        typosquatting_scan,
        web_mentions,
    )
    from mcp.client.session import ClientSession
    from mcp.client.stdio import StdioServerParameters, stdio_client

from tests.unit.support import make_settings


def _spec(name: str, runner, target_types=("domain",), timeout: float | None = 5.0):
    return ModuleSpec(
        name=name,
        label=name.upper(),
        description=f"fake {name}",
        target_types=frozenset(target_types),
        runner=runner,
        timeout=timeout,
    )


def _ok(name: str):
    def runner(ctx):
        return ModuleResult.ok(
            module=name,
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            data={"module": name},
        )

    return runner


def _partial(name: str):
    def runner(ctx):
        return ModuleResult.partial(
            module=name,
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            data={"module": name},
            warnings=["partial result"],
        )

    return runner


def _fail(name: str):
    def runner(ctx):
        return ModuleResult.failure(
            module=name,
            target=ctx.target.value,
            target_type=ctx.target.type.value,
            code="fake_failure",
            message="controlled failure",
        )

    return runner


def _slow(name: str, seconds: float = 2.0):
    def runner(ctx):
        for _ in range(int(seconds / 0.01)):
            ctx.check_cancelled()
            time.sleep(0.01)
        return ModuleResult.ok(
            module=name,
            target=ctx.target.value,
            target_type=ctx.target.type.value,
        )

    return runner


@unittest.skipUnless(HAS_MCP, "instala el extra mcp para ejecutar estas pruebas")
class MCPToolTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings = make_settings(Path(self.tmp.name))
        self.registry = ModuleRegistry()
        self.registry.register(_spec("fake_ok", _ok("fake_ok")))
        self.registry.register(_spec("fake_partial", _partial("fake_partial")))
        self.registry.register(_spec("fake_error", _fail("fake_error")))
        self.registry.register(_spec("fake_slow", _slow("fake_slow"), timeout=1))
        self.registry.register(_spec("fake_ip", _ok("fake_ip"), target_types=("ip",)))

        self.patches = [
            patch("app.mcp_server.DEFAULT_REGISTRY", self.registry),
            patch("app.mcp_server.get_settings", return_value=self.settings),
        ]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)

    def test_detect_target(self):
        domain = _detect("example.com")
        self.assertTrue(domain["ok"])
        self.assertEqual(domain["target_type"], "domain")
        self.assertEqual(domain["value"], "example.com")

        url = _detect("https://example.com/path")
        self.assertEqual(url["target_type"], "url")

        email = _detect("user@example.com")
        self.assertEqual(email["target_type"], "email")

    def test_run_module_ok(self):
        result = _timed_run("fake_ok", "example.com")
        self.assertTrue(result["ok"])
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["module"], "fake_ok")
        self.assertEqual(result["data"], {"module": "fake_ok"})
        self.assertGreaterEqual(result["duration_ms"], 0)

    def test_partial_is_ok_with_warning(self):
        result = _timed_run("fake_partial", "example.com")
        self.assertTrue(result["ok"])
        self.assertEqual(result["status"], "partial")
        self.assertIn("partial result", result["warnings"])

    def test_module_failure_exposes_error(self):
        result = _timed_run("fake_error", "example.com")
        self.assertFalse(result["ok"])
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["error"]["code"], "fake_failure")
        self.assertEqual(result["error"]["message"], "controlled failure")

    def test_typosquatting_tool_options(self):
        with patch("app.mcp_server._timed_run", return_value={"ok": True}) as run:
            typosquatting_scan("example.com")
            run.assert_called_once_with(
                "typosquat",
                "example.com",
                target_type="domain",
                options={"http": False},
                timeout=75,
            )
        with patch("app.mcp_server._timed_run", return_value={"ok": True}) as run:
            typosquatting_scan("example.com", check_http=True)
            run.assert_called_once_with(
                "typosquat",
                "example.com",
                target_type="domain",
                options={"http": True},
                timeout=150,
            )

    def test_phone_forensic_and_mentions_tools_call_expected_modules(self):
        with patch("app.mcp_server._timed_run", return_value={"ok": True}) as run:
            phone_intelligence("+54 9 11 1234-5678")
            run.assert_called_once_with(
                "phone", "+54 9 11 1234-5678", target_type="phone"
            )
        with patch("app.mcp_server._timed_run", return_value={"ok": True}) as run:
            file_intelligence("C:\\sample.pdf")
            run.assert_called_once_with("file_intel", "C:\\sample.pdf", target_type="file")
        with patch("app.mcp_server._timed_run", return_value={"ok": True}) as run:
            pcap_intelligence("C:\\sample.pcap")
            run.assert_called_once_with("pcap_intel", "C:\\sample.pcap", target_type="pcap")
        with patch("app.mcp_server._timed_run", return_value={"ok": True}) as run:
            crypto_intelligence("0x52908400098527886E0F7030069857D2E4169EE7")
            run.assert_called_once_with(
                "crypto",
                "0x52908400098527886E0F7030069857D2E4169EE7",
                target_type="crypto",
            )
        with patch("app.mcp_server._timed_run", return_value={"ok": True}) as run:
            web_mentions("demo_user")
            run.assert_called_once_with(
                "mentions",
                "demo_user",
                target_type="username",
                timeout=60,
            )

    def test_incompatible_target(self):
        result = _timed_run("fake_ip", "example.com", target_type="domain")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], "incompatible_target")

    def test_unknown_module(self):
        result = _timed_run("missing", "example.com")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], "unknown_module")

    def test_unavailable_module_returns_clear_error(self):
        self.registry.register(
            ModuleSpec(
                name="fake_unavailable",
                label="Unavailable",
                description="visible but disabled",
                target_types=frozenset({"domain"}),
                runner=_ok("fake_unavailable"),
                available=False,
                unavailable_reason="Disabled for this test.",
            )
        )
        result = _timed_run("fake_unavailable", "example.com", target_type="domain")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], "module_unavailable")
        self.assertEqual(result["error"]["message"], "Disabled for this test.")

    def test_invalid_target(self):
        result = _timed_run("fake_ok", "not a domain", target_type="domain")
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], "invalid_target")

    def test_timeout_returns_promptly(self):
        started = time.monotonic()
        result = _timed_run("fake_slow", "example.com", timeout=1)
        elapsed = time.monotonic() - started
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"]["code"], "timeout")
        self.assertLess(elapsed, 1.8)

    def test_investigate_uses_plan(self):
        self.registry.register(_spec("dns", _ok("dns")))
        self.registry.register(_spec("rdap", _ok("rdap")))
        self.registry.register(_spec("tls", _ok("tls")))
        self.registry.register(_spec("http", _ok("http")))
        result = investigate("example.com", "fast")
        self.assertTrue(result["ok"])
        self.assertEqual(result["plan"], ["dns", "rdap", "tls", "http"])
        self.assertEqual(result["summary"]["modules"], 4)
        self.assertEqual(result["summary"]["ok"], 4)

    def test_investigate_all_failed(self):
        self.registry.register(_spec("dns", _fail("dns")))
        self.registry.register(_spec("rdap", _fail("rdap")))
        self.registry.register(_spec("tls", _fail("tls")))
        self.registry.register(_spec("http", _fail("http")))
        result = investigate("example.com", "fast")
        self.assertFalse(result["ok"])
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["error"]["code"], "no_results")
        self.assertEqual(result["summary"]["error"], 4)

    def test_list_modules(self):
        result = list_modules()
        self.assertTrue(result["ok"])
        self.assertEqual(result["count"], 5)
        names = {item["name"] for item in result["modules"]}
        self.assertIn("fake_ok", names)

    def test_hints_follow_language(self):
        import app.mcp_server as server

        previous = server.CURRENT_LANG
        self.addCleanup(setattr, server, "CURRENT_LANG", previous)
        server.CURRENT_LANG = "es"
        spanish = server._add_hint({"error": {"code": "timeout"}})
        self.assertIn("Aumentá", spanish["error"]["hint"])
        server.CURRENT_LANG = "en"
        english = server._add_hint({"error": {"code": "timeout"}})
        self.assertIn("Increase", english["error"]["hint"])


@unittest.skipUnless(HAS_MCP, "instala el extra mcp para ejecutar estas pruebas")
class MCPProtocolTests(unittest.TestCase):
    def test_stdio_server_lists_and_calls_tools(self):
        root = Path(__file__).resolve().parents[2]

        async def scenario():
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "app.mcp_server"],
                cwd=str(root),
            )
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    init = await session.initialize()
                    self.assertIn(APP_NAME, init.server_info.name)
                    tools = await session.list_tools()
                    names = {tool.name for tool in tools.tools}
                    self.assertIn("dns_lookup", names)
                    self.assertIn("investigate", names)
                    self.assertIn("toolbox", names)
                    self.assertIn("darkweb_search", names)
                    self.assertEqual(len(names), 23)

                    result = await session.call_tool(
                        "detect_target", {"value": "example.com"}
                    )
                    payload = json.loads(result.content[0].text)
                    self.assertTrue(payload["ok"])
                    self.assertEqual(payload["target_type"], "domain")

                    unavailable = await session.call_tool(
                        "darkweb_search", {"query": "test query"}
                    )
                    unavailable_payload = json.loads(unavailable.content[0].text)
                    self.assertFalse(unavailable_payload["ok"])
                    self.assertEqual(
                        unavailable_payload["error"]["code"], "module_unavailable"
                    )

        asyncio.run(scenario())

    def test_stdio_server_speaks_spanish(self):
        root = Path(__file__).resolve().parents[2]

        async def scenario():
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "app.mcp_server", "--lang", "es"],
                cwd=str(root),
            )
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as session:
                    init = await session.initialize()
                    self.assertIn("Docket es", init.instructions or "")
                    tools = await session.list_tools()
                    descriptions = {tool.name: tool.description for tool in tools.tools}
                    self.assertIn("Resuelve registros", descriptions["dns_lookup"])
                    self.assertIn("Clasifica", descriptions["detect_target"])

                    result = await session.call_tool(
                        "dns_lookup", {"domain": "not a domain"}
                    )
                    payload = json.loads(result.content[0].text)
                    self.assertFalse(payload["ok"])
                    self.assertEqual(payload["error"]["code"], "invalid_target")
                    self.assertIn("detect_target", payload["error"]["hint"])

        asyncio.run(scenario())


if __name__ == "__main__":
    unittest.main()
