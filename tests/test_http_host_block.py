"""The HTTP transport must refuse to start on any non-local bind address."""

from __future__ import annotations

import subprocess

import pytest

from conftest import SERVER_CMD

NON_LOCAL_HOSTS = ["0.0.0.0", "::", "192.168.1.10", "10.0.0.5", "example.com"]


@pytest.mark.parametrize("host", NON_LOCAL_HOSTS)
def test_http_non_local_host_is_refused(host):
    proc = subprocess.run(
        [*SERVER_CMD, "--transport", "streamable-http", "--host", host, "--port", "8765"],
        capture_output=True,
        text=True,
        timeout=15,  # must exit immediately, never start serving
    )
    assert proc.returncode != 0, "server must not start on a non-local host"
    assert "refusing to bind streamable-http to non-local host" in proc.stderr
    assert repr(host) in proc.stderr
    assert proc.stdout == ""


def test_http_local_hosts_are_the_only_allowed_values():
    from cups_mcp_pilot.server import LOCAL_HOSTS

    assert LOCAL_HOSTS == ("127.0.0.1", "localhost", "::1")
