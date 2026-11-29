# cups-mcp-pilot

A minimal [Model Context Protocol](https://modelcontextprotocol.io) server. Its only job is to test that MCP clients can connect to it.

It exposes **one read-only tool**, `cups_sap_hello`. The tool takes no input and returns:

```json
{"service": "cups-mcp-pilot", "version": "0.1.0", "status": "ok"}
```

The server does **not**:
- access any business system or data;
- hold secrets or read environment variables;
- use a database, an LLM, or outbound network calls.

Guardrail tests enforce this (`tests/test_guardrails.py`).

| Item | Value |
|---|---|
| MCP SDK | official Python SDK `mcp==2.3.0` (pinned) |
| Protocol versions | `initialize` handshake: 2024-11-05, 2025-03-26, 2025-06-18, 2025-11-25. Stateless: 2026-07-28 |
| Transport | stdio (default). Streamable HTTP for local testing only (`--transport streamable-http`, binds 127.0.0.1) |
| Python | ≥ 3.10 |

## Use as an MCP server (stdio)

Pin to a full commit SHA:

```json
{
  "mcpServers": {
    "cups-mcp-pilot": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/<OWNER>/cups-mcp-pilot@<FULL_COMMIT_SHA>", "cups-mcp-pilot"],
      "env": {}
    }
  }
}
```

## Run tests

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[test]"
pytest -v
```
