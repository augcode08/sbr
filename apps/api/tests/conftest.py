"""Pytest configuration blocking all live network sockets in tests.

Owns test-time socket guard; permits only local loopback (asyncio self-pipe and PostgreSQL).
"""

import socket
from collections.abc import Generator
from typing import Any

import pytest

_ORIG_CONNECT = socket.socket.connect
_ORIG_GETADDRINFO = socket.getaddrinfo
_ALLOWED_LOCAL_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})


@pytest.fixture(autouse=True)
def block_live_sockets(monkeypatch: pytest.MonkeyPatch) -> Generator[None, None, None]:
    """Block all outbound network DNS lookups and connections during tests."""

    def guarded_getaddrinfo(
        host: Any, port: Any, family: int = 0, type: int = 0, proto: int = 0, flags: int = 0
    ) -> Any:
        if host not in _ALLOWED_LOCAL_HOSTS and host is not None:
            raise RuntimeError(f"Live network calls are forbidden in tests: {host!r}")
        return _ORIG_GETADDRINFO(host, port, family, type, proto, flags)

    def guarded_connect(self: socket.socket, address: Any) -> None:
        if isinstance(address, tuple) and len(address) >= 2 and address[0] in _ALLOWED_LOCAL_HOSTS:
            _ORIG_CONNECT(self, address)
            return
        raise RuntimeError(f"Live network calls are forbidden in tests: {address!r}")

    monkeypatch.setattr(socket, "getaddrinfo", guarded_getaddrinfo)
    monkeypatch.setattr(socket.socket, "connect", guarded_connect)
    yield
