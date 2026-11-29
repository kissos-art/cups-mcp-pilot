"""Protocol compatibility tests for the pilot server.

Legacy  = initialize handshake (MCP 2024-11-05 .. 2025-11-25). Many MCP clients
          still connect with `initialize`, so this era is required.
Modern  = stateless per-request `_meta` (MCP 2026-07-28), `server/discover`.

Spec: https://modelcontextprotocol.io/specification/2026-07-28/basic/versioning
"""

from __future__ import annotations

import pytest

from cups_mcp_pilot import SERVICE_NAME, __version__
from conftest import http_post, http_server

LEGACY_VERSIONS = ["2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"]
MODERN_VERSION = "2026-07-28"
EXPECTED = {"service": SERVICE_NAME, "version": __version__, "status": "ok"}


def modern_meta(version: str = MODERN_VERSION) -> dict:
    return {
        "io.modelcontextprotocol/protocolVersion": version,
        "io.modelcontextprotocol/clientInfo": {"name": "pilot-test", "version": "0"},
        "io.modelcontextprotocol/clientCapabilities": {},
    }


def assert_hello_tool(tools: list[dict]) -> None:
    assert [t["name"] for t in tools] == ["cups_sap_hello"], "exactly one tool expected"
    t = tools[0]
    assert t["annotations"]["readOnlyHint"] is True
    assert t["annotations"]["destructiveHint"] is False
    assert t["inputSchema"]["type"] == "object" and not t["inputSchema"].get("properties")
    assert set(t["outputSchema"]["required"]) == {"service", "version", "status"}


def assert_hello_result(result: dict) -> None:
    assert result.get("isError") in (None, False)
    assert result["structuredContent"] == EXPECTED


# ---------------------------------------------------------------- stdio, legacy


@pytest.mark.parametrize("version", LEGACY_VERSIONS)
def test_stdio_legacy_handshake(stdio, version):
    init = stdio.request(
        "initialize",
        {"protocolVersion": version, "capabilities": {}, "clientInfo": {"name": "pilot-test", "version": "0"}},
    )
    r = init["result"]
    assert r["protocolVersion"] == version
    assert r["serverInfo"] == {"name": SERVICE_NAME, "version": __version__}
    assert "tools" in r["capabilities"]
    stdio.notify("notifications/initialized")

    assert_hello_tool(stdio.request("tools/list")["result"]["tools"])
    assert_hello_result(stdio.request("tools/call", {"name": "cups_sap_hello", "arguments": {}})["result"])


def test_stdio_legacy_unknown_version_is_countered(stdio):
    """Spec (legacy lifecycle): server answers with a version it supports."""
    init = stdio.request(
        "initialize",
        {"protocolVersion": "1999-01-01", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}},
    )
    assert init["result"]["protocolVersion"] in LEGACY_VERSIONS


def test_stdio_unknown_tool_is_error(stdio):
    stdio.request(
        "initialize",
        {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}},
    )
    stdio.notify("notifications/initialized")
    resp = stdio.request("tools/call", {"name": "does_not_exist", "arguments": {}})
    assert "error" in resp or resp["result"].get("isError") is True


# ---------------------------------------------------------------- stdio, modern


def test_stdio_modern_discover(stdio):
    r = stdio.request("server/discover", {"_meta": modern_meta()})["result"]
    assert MODERN_VERSION in r["supportedVersions"]
    assert "tools" in r["capabilities"]
    assert r["_meta"]["io.modelcontextprotocol/serverInfo"]["name"] == SERVICE_NAME


def test_stdio_modern_tools(stdio):
    tools = stdio.request("tools/list", {"_meta": modern_meta()})["result"]
    assert_hello_tool(tools["tools"])
    res = stdio.request("tools/call", {"name": "cups_sap_hello", "arguments": {}, "_meta": modern_meta()})["result"]
    assert res.get("resultType", "complete") == "complete"
    assert_hello_result(res)


def test_stdio_modern_unsupported_version(stdio):
    resp = stdio.request("server/discover", {"_meta": modern_meta("2099-01-01")})
    assert "error" in resp
    assert resp["error"]["code"] == -32022  # UnsupportedProtocolVersionError
    assert MODERN_VERSION in resp["error"]["data"]["supported"]


# ---------------------------------------------------------------- streamable HTTP


def test_http_legacy_handshake():
    with http_server() as url:
        st, hdrs, body = http_post(
            url,
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}},
            },
        )
        assert st == 200, body
        assert body["result"]["serverInfo"]["name"] == SERVICE_NAME
        sid = {k.lower(): v for k, v in hdrs.items()}.get("mcp-session-id")
        h = {"MCP-Protocol-Version": "2025-06-18"}
        if sid:
            h["Mcp-Session-Id"] = sid
        http_post(url, {"jsonrpc": "2.0", "method": "notifications/initialized"}, h)
        st, _, body = http_post(
            url, {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "cups_sap_hello", "arguments": {}}}, h
        )
        assert st == 200, body
        assert_hello_result(body["result"])


def test_http_modern_tools_call():
    with http_server() as url:
        h = {"MCP-Protocol-Version": MODERN_VERSION, "Mcp-Method": "tools/call", "Mcp-Name": "cups_sap_hello"}
        st, _, body = http_post(
            url,
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/call",
                "params": {"name": "cups_sap_hello", "arguments": {}, "_meta": modern_meta()},
            },
            h,
        )
        assert st == 200, body
        assert_hello_result(body["result"])


def test_http_rejects_foreign_host_header():
    """DNS-rebinding protection: a non-local Host must not be served."""
    with http_server() as url:
        st, _, _ = http_post(
            url,
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}},
            },
            {"Host": "evil.example.com"},
        )
        assert st in (400, 403, 421), f"expected rejection, got {st}"
