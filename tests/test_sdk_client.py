"""End-to-end check with the official MCP Python SDK client over stdio."""

from __future__ import annotations

import sys

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from cups_mcp_pilot import SERVICE_NAME, __version__


async def _run() -> dict:
    params = StdioServerParameters(command=sys.executable, args=["-m", "cups_mcp_pilot"])
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            assert [t.name for t in tools.tools] == ["cups_sap_hello"]
            res = await session.call_tool("cups_sap_hello", {})
            return res.structured_content  # type: ignore[return-value]


def test_official_sdk_client_roundtrip():
    out = anyio.run(_run)
    assert out == {"service": SERVICE_NAME, "version": __version__, "status": "ok"}
