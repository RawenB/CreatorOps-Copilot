import asyncio
import json

import pytest
from mcp import Client

from creatorops.mcp_server.server import mcp

pytestmark = pytest.mark.usefixtures("tiny_corpus")


def call(name, arguments=None):
    """Call a tool on the server in-process and return the decoded JSON."""

    async def go():
        async with Client(mcp) as client:
            return await client.call_tool(name, arguments or {})

    result = asyncio.run(go())
    items = [json.loads(block.text) for block in result.content]
    return items[0] if len(items) == 1 else items


def test_server_lists_all_tools():
    async def go():
        async with Client(mcp) as client:
            return [t.name for t in (await client.list_tools()).tools]

    names = asyncio.run(go())
    assert set(names) == {"search_policies", "compare_policy_versions", "find_clause",
                          "explain_schema", "run_sql", "check_post_compliance"}  # fmt: skip


def test_search_policies_returns_sources():
    result = call("search_policies", {"query": "paid partnership label"})
    assert result["sources"][0]["doc_id"] == "bc"


def test_run_sql_is_read_only():
    assert call("run_sql", {"query": "SELECT COUNT(*) FROM creators"})["rows"] == [[8]]
    assert "error" in call("run_sql", {"query": "DROP TABLE creators"})
