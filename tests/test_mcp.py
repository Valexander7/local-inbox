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


@unittest.skipUnless(importlib.util.find_spec("mcp"), "Requires the optional MCP SDK")
class WireCompatibility(unittest.TestCase):
    def test_earlier_versions_negotiate_read_only(self):
        import json
        import select
        import subprocess

        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp).resolve()
            db = open_store(home, create=True)
            try:
                demo.seed(db)
            finally:
                db.close()
            for version in ("2025-06-18", "2025-11-25"):
                args = [sys.executable, "-m", "localinbox", "--home", str(home), "mcp"]
                requests = [
                    {
                        "id": 1,
                        "method": "initialize",
                        "params": {
                            "protocolVersion": version,
                            "capabilities": {},
                            "clientInfo": {"name": "offline-compatibility", "version": "0.1"},
                        },
                    },
                    {"method": "notifications/initialized"},
                    {"id": 2, "method": "tools/list", "params": {}},
                ]
                with subprocess.Popen(
                    args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True
                ) as child:
                    try:
                        for req in requests:
                            child.stdin.write(json.dumps({"jsonrpc": "2.0", **req}) + "\n")
                            child.stdin.flush()
                            if "id" not in req:
                                continue
                            ready, _, _ = select.select([child.stdout], [], [], 10)
                            self.assertTrue(ready, "Timed out waiting for MCP")
                            response = json.loads(child.stdout.readline())["result"]
                            if req["id"] == 1:
                                self.assertEqual(response["protocolVersion"], version)
                            else:
                                names = {x["name"] for x in response["tools"]}
                                self.assertEqual(
                                    names,
                                    {
                                        "inbox_chats",
                                        "inbox_read",
                                        "inbox_search",
                                        "inbox_drafts",
                                        "inbox_status",
                                        "inbox_delta",
                                    },
                                )
                        child.stdin.close()
                        self.assertEqual(child.wait(timeout=10), 0)
                    finally:
                        if child.poll() is None:
                            child.terminate()
