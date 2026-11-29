"""MCP compatibility pilot server.

Exposes exactly one read-only tool, ``cups_sap_hello``, that returns the
service name, version and health status. It reads no business data, holds no
secrets, uses no database, makes no network calls and calls no LLM.
"""

from __future__ import annotations

import argparse
from typing import Literal

from mcp.server.mcpserver import MCPServer
from mcp_types import ToolAnnotations
from pydantic import BaseModel, Field

from . import SERVICE_NAME, __version__


LOCAL_HOSTS = ("127.0.0.1", "localhost", "::1")


class HelloResult(BaseModel):
    service: str = Field(description="Service name")
    version: str = Field(description="Server version (SemVer)")
    status: Literal["ok"] = Field(description="Health status")


def build_server() -> MCPServer:
    server = MCPServer(
        name=SERVICE_NAME,
        version=__version__,
        instructions="Compatibility pilot. One read-only health-check tool.",
        log_level="WARNING",
    )

    @server.tool(
        name="cups_sap_hello",
        title="Health check",
        description="Returns the service name, version and health status. No side effects.",
        annotations=ToolAnnotations(
            readOnlyHint=True,
            destructiveHint=False,
            idempotentHint=True,
            openWorldHint=False,
        ),
    )
    def cups_sap_hello() -> HelloResult:
        return HelloResult(service=SERVICE_NAME, version=__version__, status="ok")

    return server


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="cups-mcp-pilot", description=__doc__)
    parser.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1", help="HTTP bind address (default: localhost only)")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--version", action="version", version=f"{SERVICE_NAME} {__version__}")
    args = parser.parse_args(argv)

    if args.transport == "streamable-http" and args.host not in LOCAL_HOSTS:
        # Hard block: the pilot has no authentication and must never listen on a non-local address.
        parser.error(
            f"refusing to bind streamable-http to non-local host {args.host!r}; "
            f"allowed hosts: {', '.join(LOCAL_HOSTS)}"
        )

    server = build_server()
    if args.transport == "stdio":
        server.run("stdio")
    else:
        server.run("streamable-http", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
