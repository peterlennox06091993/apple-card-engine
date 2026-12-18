import asyncio, json, os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SAMPLE = os.path.join(ROOT, "data", "sample", "apple-card.sample.json")
try:
    import mcp  # noqa
    HAVE = True
except ImportError:
    HAVE = False
sys.path.insert(0, os.path.join(ROOT, "mcp_server"))
os.environ["APPLE_CARD_DATA"] = SAMPLE


@unittest.skipUnless(HAVE, "mcp package not installed (pip install -r requirements-dev.txt)")
class McpServer(unittest.TestCase):
    def test_functions_read_the_data(self):
        import server
        s = server.get_status(); self.assertEqual(s["owed_now"], "$1,846.20"); self.assertEqual(s["charges"], 10)
        self.assertTrue(all(u["amount"].startswith("$") for u in server.list_unpaid()))
        self.assertEqual(len(server.list_payments("capital one")) + len(server.list_payments("sofi")), 3)

    def test_over_stdio_like_a_real_client(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        async def go():
            p = StdioServerParameters(command=sys.executable, args=[os.path.join(ROOT, "mcp_server", "server.py")], env=dict(os.environ, APPLE_CARD_DATA=SAMPLE))
            async with stdio_client(p) as (r, w):
                async with ClientSession(r, w) as s:
                    await s.initialize()
                    names = {t.name for t in (await s.list_tools()).tools}
                    res = await s.call_tool("get_status", {})
                    return names, res
        names, res = asyncio.run(asyncio.wait_for(go(), 60))
        self.assertEqual(names, {"get_status", "list_unpaid", "list_payments", "run_health_check"})
        self.assertIn("1,846.20", json.dumps([c.text for c in res.content]))

    def test_server_is_read_only(self):
        src = open(os.path.join(ROOT, "mcp_server", "server.py")).read()
        for bad in ("open(DATA, \"w\"", "requests", "urllib", "socket", "sheet", "write"): self.assertNotIn(bad, src.replace("Writes nothing", "").replace("never writes", "").replace("Never writes", "").replace("\"Writes", ""))

if __name__ == "__main__": unittest.main()
