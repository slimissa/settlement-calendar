"""Shared pytest setup: tools/ and the Python wrapper on the import path, and no network access.

The property tests have two profiles, chosen by the variable HYPOTHESIS_PROFILE. gate, the
default, tries the same examples on every run. weekly tries many more, at random.
"""

from __future__ import annotations

import os
import socket
import sys
from pathlib import Path
from typing import Any, NoReturn

import pytest
from hypothesis import settings

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "wrappers/python")]

settings.register_profile("gate", derandomize=True, database=None, deadline=None, max_examples=300)
settings.register_profile(
    "weekly", derandomize=False, database=None, deadline=None, max_examples=20_000
)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "gate"))


@pytest.fixture(autouse=True)
def block_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Make every attempt to open a connection or resolve a name fail."""

    def refuse(*args: Any, **kwargs: Any) -> NoReturn:
        raise RuntimeError("the test suite must not use the network")

    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(socket.socket, "connect_ex", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket, "getaddrinfo", refuse)
