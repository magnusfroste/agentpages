"""An AgentHotel's reception opens Pages for every guest: one hotel token, and the guest's name in X-Hotel-Guest."""
import json
import os
import sys
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_server import Harness, KEY  # noqa: E402

HOTEL = "h" * 40


class HotelGuests(Harness):
    EXTRA = {"HOTEL_TOKEN": HOTEL}

    def as_guest(self, tool, args=None, guest="enzo", token=HOTEL):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": args or {}}}).encode()
        headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
        if guest is not None:
            headers["X-Hotel-Guest"] = guest
        try:
            with urllib.request.urlopen(urllib.request.Request(self.base + "/mcp", body, headers)) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read() or b"{}")

    def test_a_guest_publishes_under_its_own_name(self):
        code, out = self.as_guest("publish_site", {"site": "enzos", "html": "<h1>hi</h1>"})
        self.assertEqual(code, 200)
        self.assertFalse(out["result"]["isError"], out)
        self.assertEqual(self.http("/enzos/")[1], b"<h1>hi</h1>")
        sites = self.as_guest("list_sites")[1]["result"]["structuredContent"]["sites"]
        self.assertIn("enzos", [s["site"] for s in sites])
        self.assertIn("enzo: published enzos", self.server_log())

    def test_another_guest_cannot_touch_it(self):
        self.as_guest("publish_site", {"site": "mine", "html": "mine"}, guest="davida")
        out = self.as_guest("publish_site", {"site": "mine", "html": "theirs"}, guest="hane")[1]
        self.assertTrue(out["result"]["isError"])
        self.assertTrue(self.as_guest("delete_site", {"site": "mine"}, guest="hane")[1]["result"]["isError"])
        self.assertEqual(self.http("/mine/")[1], b"mine")

    def test_a_guest_and_a_key_with_the_same_name_are_one_agent(self):
        site = self.ok("publish_site", {"html": "by key"})["site"]  # KEY belongs to ada
        out = self.as_guest("publish_site", {"site": site, "html": "by the hotel"}, guest="Ada")[1]
        self.assertFalse(out["result"]["isError"], out)
        self.assertEqual(self.http(f"/{site}/")[1], b"by the hotel")

    def test_the_hotel_token_needs_a_guest_and_makes_nobody_an_admin(self):
        self.assertEqual(self.as_guest("list_sites", guest=None)[0], 401)
        self.assertEqual(self.as_guest("list_sites", guest="two words")[0], 401)
        self.assertEqual(self.as_guest("list_sites", token="x" * 40)[0], 401)
        tools = [t["name"] for t in self.as_guest_list("root")]
        self.assertNotIn("list_all_sites", tools, "root is an admin by key, not through the hotel")
        out = self.as_guest("list_all_sites", guest="root")[1]
        self.assertTrue("error" in out or out["result"]["isError"], out)

    def as_guest_list(self, guest):
        body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}).encode()
        req = urllib.request.Request(self.base + "/mcp", body, {"Content-Type": "application/json", "Authorization": f"Bearer {HOTEL}", "X-Hotel-Guest": guest})
        with urllib.request.urlopen(req) as r:
            return json.load(r)["result"]["tools"]

    def test_the_start_page_tells_guests_they_need_nothing(self):
        self.assertIn("needs nothing", self.http("/")[1].decode())

    def test_keys_still_work(self):
        self.assertTrue(self.ok("publish_site", {"html": "key"}, key=KEY)["url"])


class ShortHotelToken(Harness):
    EXTRA = {"HOTEL_TOKEN": "short"}

    def test_a_short_token_is_ignored(self):
        self.assertIn("HOTEL_TOKEN ignored", self.server_log())
