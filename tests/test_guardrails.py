"""Static guardrails: the pilot must stay free of business-system access, network, DB, LLM and secrets."""

from __future__ import annotations

import ast
import re
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "cups_mcp_pilot"
ALLOWED_IMPORTS = {"__future__", "argparse", "sys", "typing", "mcp", "mcp_types", "pydantic"}
FORBIDDEN_TEXT = re.compile(
    r"(?i)(password\s*=|passwd|secret\s*=|token\s*=|api[_-]?key|BEGIN [A-Z ]*PRIVATE KEY"
    r"|anthropic|openai|sqlite|psycopg|requests|httpx|urllib|socket)"
)


def _py_files():
    return sorted(SRC.rglob("*.py"))


def test_only_allowed_imports():
    for f in _py_files():
        for node in ast.walk(ast.parse(f.read_text())):
            if isinstance(node, ast.Import):
                mods = [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.level:  # relative import within the package
                    continue
                mods = [(node.module or "").split(".")[0]]
            else:
                continue
            for m in mods:
                assert m in ALLOWED_IMPORTS, f"{f.name}: forbidden import {m}"


def test_no_network_llm_or_secret_markers():
    for f in _py_files():
        hits = FORBIDDEN_TEXT.findall(f.read_text())
        assert not hits, f"{f.name}: {hits}"


def test_exactly_one_tool_registered():
    from cups_mcp_pilot.server import build_server
    import anyio

    async def names():
        return [t.name for t in await build_server().list_tools()]

    assert anyio.run(names) == ["cups_sap_hello"]
