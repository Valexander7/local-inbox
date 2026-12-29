"""Subprocess tests through the SDK's actual stdio client, with only demo data."""

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

from localinbox import demo
from localinbox.vault import open_store


@unittest.skipUnless(importlib.util.find_spec("mcp"), "Install requirements-mcp.lock for stdio tests")
class Protocol(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        from mcp.client.stdio import StdioServerParameters

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        db = open_store(root, create=True)
        try:
            demo.seed(db)
        finally:
            db.close()
        self.params = StdioServerParameters(
            command=sys.executable,
            args=["-m", "localinbox", "--home", str(root), "mcp"],
            cwd=Path(__file__).resolve().parent.parent,
        )

    async def test_default_readonly(self):
        from mcp.client import Client

        async with Client(self.params, read_timeout_seconds=10) as client:
            tools = await client.list_tools()
            self.assertEqual(
                {tool.name for tool in tools.tools},
                {
                    "inbox_status",
                    "inbox_chats",
                    "inbox_read",
                    "inbox_search",
                    "inbox_drafts",
                    "inbox_delta",
                },
            )
            answer = await client.call_tool("inbox_search", {"query": "side entrance"})
            self.assertFalse(answer.is_error)
            self.assertEqual(len(answer.structured_content["result"]["items"]), 1)

    async def test_allow_drafts(self):
        from mcp.client import Client

        self.params.args.append("--permit-drafts")
        async with Client(self.params, read_timeout_seconds=10) as client:
            names = {tool.name for tool in (await client.list_tools()).tools}
            self.assertEqual(len(names), 7)
            self.assertIn("inbox_draft", names)
            chat = (await client.call_tool("inbox_chats", {"limit": 1})).structured_content["result"][
                "items"
            ][0]
            req = {
                "chat": chat["chat"],
                "revision": chat["revision"],
                "body": "MCP local sample",
                "request": "mcp_laboratory",
            }
            reply = await client.call_tool("inbox_draft", req)
            self.assertFalse(reply.is_error)
            self.assertEqual(reply.structured_content["result"]["delivery"], "disabled")
            self.assertEqual(
                (await client.call_tool("inbox_drafts")).structured_content["result"]["items"][0][
                    "body"
                ],
                req["body"],
            )
