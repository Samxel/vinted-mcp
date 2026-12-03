"""What the model reads on every turn stays small."""

import json

import pytest
from mcp import Client

from vinted import server

pytestmark = pytest.mark.anyio


async def _tools():
    async with Client(server.mcp) as client:
        return (await client.list_tools()).tools


async def test_schemas_carry_no_titles_or_null_branches():
    for tool in await _tools():
        text = json.dumps(tool.input_schema)
        assert '"title"' not in text, tool.name
        assert '{"type": "null"}' not in text, tool.name


async def test_enums_are_listed_once():
    search = next(t for t in await _tools() if t.name == "search_vinted")
    assert json.dumps(search.input_schema).count('"multicolour"') == 1


async def test_every_tool_is_read_only():
    assert all(t.annotations.read_only_hint for t in await _tools())


async def test_results_are_compact_and_pruned(vinted, call):
    from tests import samples
    vinted.on("/svc-catalogue/items", samples.page([samples.item(1)]))
    async with Client(server.mcp) as client:
        result = await client.call_tool("search_vinted", {"keyword": "x", "rows": 1})
    text = result.content[0].text
    assert ": " not in text and "null" not in text
