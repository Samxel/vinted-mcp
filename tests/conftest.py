"""Shared fixtures: an in-process MCP client and a fake Vinted standing in for
``vinted.api``'s requests, so the tools are exercised end to end without the network."""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import vinted.api as vinted_api  # noqa: E402
from vinted import server  # noqa: E402
from mcp import Client  # noqa: E402

from tests import samples  # noqa: E402


@pytest.fixture
def anyio_backend():
    return "asyncio"


class FakeVinted:
    """Answers API paths and page paths from canned responses (a dict or str,
    a callable taking the params, or an exception to raise) and records every call."""

    def __init__(self):
        self.responses = {"/svc-navigation/navigation_catalogs": samples.TREE}
        self.pages = {}
        self.calls = []

    def on(self, path, response):
        self.responses[path] = response
        return self

    def page(self, path, html):
        self.pages[path] = html
        return self

    @staticmethod
    def _answer(response, arg):
        if isinstance(response, Exception):
            raise response
        return response(arg) if callable(response) else response

    async def get_json(self, path, params=None, *, country="at", locale=None):
        self.calls.append((path, dict(params or {}), country))
        if path not in self.responses:
            raise vinted_api.NotFound(f"Vinted knows no '{path}'.", 404)
        return self._answer(self.responses[path], params or {})

    async def get_page(self, path, *, country="at"):
        self.calls.append((path, {}, country))
        if path not in self.pages:
            raise vinted_api.NotFound(f"Vinted has no page {path}.", 404)
        return self._answer(self.pages[path], path)

    def sent(self, path):
        return [params for name, params, _ in self.calls if name == path]


@pytest.fixture
def vinted(monkeypatch):
    fake = FakeVinted()
    monkeypatch.setattr(vinted_api, "get_json", fake.get_json)
    monkeypatch.setattr(vinted_api, "get_page", fake.get_page)
    vinted_api._tree.clear()
    vinted_api._conditions.clear()
    return fake


class ToolFailed(Exception):
    """The call came back with ``is_error`` set; the message is its text."""


async def call_tool(tool, **args):
    """Call a tool through a real MCP client and decode its JSON text."""
    async with Client(server.mcp) as client:
        result = await client.call_tool(tool, args)
    text = "".join(block.text for block in result.content if block.type == "text")
    if result.is_error:
        raise ToolFailed(text)
    return json.loads(text)


@pytest.fixture
def call():
    return call_tool
