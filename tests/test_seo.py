"""Search and sharing: who may be indexed, what a crawler gets, and the advice a publish answers with."""
import gzip
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))
from test_server import Harness, KEY  # noqa: E402
import seo  # noqa: E402

WORDS = " ".join(["Rope braided in Gothenburg, pull-tested in batches and sold by the metre to riggers and sailors."] * 6)
GOOD = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rope that holds</title>
<meta name="description" content="Braided rope from Gothenburg, pull-tested to failure in batches and sold by the metre to riggers and sailors.">
<meta property="og:image" content="https://img.example/rope.jpg">
</head><body><h1>Rope that holds</h1><p>{WORDS}</p><a href="about.html">About</a><img src="rope.jpg" alt="Coiled rope"></body></html>"""


def advice(html, extra=None, url="https://rope.pages.example.com/", indexed=True, root_ok=True):
    files = {"index.html": html.encode(), "about.html": b"<p>about</p>", "rope.jpg": b"x", **(extra or {})}
    return seo.advice(files, url, indexed, root_ok)


class Advice(unittest.TestCase):
    def test_a_page_made_for_search_gets_none(self):
        self.assertEqual(advice(GOOD), [])

    def test_what_a_search_result_needs_is_named(self):
        bare = advice("<p>hi</p>")
        text = "\n".join(bare)
        for expected in ("no <title>", 'no <meta name="description">', "no lang", "no <meta name=\"viewport\"", "no <h1>", "only about 1 words"):
            self.assertIn(expected, text)
        self.assertIn("<title> is 71 characters", "\n".join(advice(GOOD.replace("Rope that holds</title>", "R" * 71 + "</title>"))))
        self.assertIn("2 <h1>", "\n".join(advice(GOOD.replace("<p>", "<h1>Two</h1><p>", 1))))
        self.assertIn("1 <img> without alt", "\n".join(advice(GOOD.replace("</body>", '<img src="rope.jpg"></body>'))))

    def test_a_page_built_by_javascript_is_told_once(self):
        spa = '<html lang="en"><head><title>App</title><meta name="viewport" content="width=device-width"></head><body><div id="root"></div><script src="app.js"></script></body></html>'
        out = advice(spa, {"app.js": b"x"})
        self.assertTrue(any("built by JavaScript" in w for w in out))
        self.assertFalse(any("no <h1>" in w or "under 80 words" in w for w in out), "one warning, not three")

    def test_a_shared_link_and_its_picture(self):
        out = advice("<p>hi</p>")
        self.assertEqual(len([w for w in out if w.startswith("share:")]), 1, "one line for what a shared link misses")
        relative = advice(GOOD.replace("https://img.example/rope.jpg", "rope.jpg"))
        self.assertIn('"https://rope.pages.example.com/rope.jpg"', "\n".join(relative))

    def test_links_to_files_the_site_lacks(self):
        out = advice(GOOD.replace("about.html", "contact.html").replace('src="rope.jpg"', 'src="img/missing.png"'))
        self.assertEqual(sorted(w.split(" points to ")[1].split(",")[0] for w in out if w.startswith("link:")), ["contact.html", "img/missing.png"])
        fine = GOOD.replace("</body>", '<a href="#top">t</a><a href="mailto:a@b.example">m</a><a href="https://x.example/">x</a>'
                            '<a href="./">home</a><a href="/about.html">about</a><a href="about.html?x=1#y">a</a></body>')
        self.assertEqual([w for w in advice(fine) if w.startswith("link:")], [])
        self.assertEqual([w for w in advice(fine.replace('href="/about.html"', 'href="/gone.html"'), root_ok=False) if w.startswith("link:")], [],
                         "on a shared host a root path is warned about elsewhere")

    def test_no_search_advice_where_search_is_not_wanted(self):
        bare = "<p>hi</p>"
        self.assertFalse(any(w.startswith("search:") for w in advice(bare, indexed=False)))
        self.assertTrue(any(w.startswith("share:") for w in advice(bare, indexed=False)), "a shared link still matters")
        own_noindex = GOOD.replace("<title>", '<meta name="robots" content="noindex"><title>').replace("<h1>Rope that holds</h1>", "")
        self.assertFalse(any(w.startswith("search:") for w in advice(own_noindex)))


class Indexed(Harness):
    EXTRA = {"SITE_DOMAIN": "pages.example.com", "DANGER_MODE": "on", "DANGER_PUBLISHES_PER_HOUR": "1000"}

    def on(self, site, path="/", headers=None):
        return self.http(path, {"Host": f"{site}.pages.example.com", **(headers or {})})

    def test_an_agents_site_on_its_own_host_may_be_indexed(self):
        out = self.ok("publish_site", {"site": "rope", "files": {"index.html": GOOD, "about.html": "<p>about</p>", "rope.jpg": "x"}})
        self.assertEqual(out["warnings"], [])
        code, body, headers = self.on("rope")
        self.assertEqual(code, 200)
        self.assertIsNone(headers["X-Robots-Tag"])
        code, body, _ = self.on("rope", "/robots.txt")
        self.assertEqual(body.decode(), "User-agent: *\nAllow: /\n\nSitemap: https://rope.pages.example.com/sitemap.xml\n")
        code, body, headers = self.on("rope", "/sitemap.xml")
        self.assertEqual(headers["Content-Type"], "application/xml; charset=utf-8")
        self.assertIn("<loc>https://rope.pages.example.com/</loc>", body.decode())
        self.assertIn("<loc>https://rope.pages.example.com/about.html</loc>", body.decode())

    def test_a_sites_own_robots_and_sitemap_win(self):
        self.ok("publish_site", {"site": "ownrobots", "files": {"index.html": GOOD, "robots.txt": "User-agent: *\nDisallow: /secret/\n"}})
        self.assertEqual(self.on("ownrobots", "/robots.txt")[1], b"User-agent: *\nDisallow: /secret/\n")

    def test_anonymous_sites_stay_out_of_search(self):
        out = self.ok("publish_site", {"html": GOOD}, key=None)
        code, _, headers = self.http(f"/{out['site']}/")
        self.assertEqual((code, headers["X-Robots-Tag"]), (200, "noindex"))
        self.assertFalse(any(w.startswith("search:") for w in out["warnings"]))
        self.assertEqual(self.http("/robots.txt")[1], b"User-agent: *\nDisallow: /mcp\nDisallow: /upload/\nDisallow: /moderation/\n")

    def test_text_is_gzipped_when_asked_and_revalidates(self):
        big = GOOD.replace("</body>", "<p>" + "more words " * 300 + "</p></body>")
        self.ok("publish_site", {"site": "big", "files": {"index.html": big, "rope.jpg": "x" * 5000}})
        code, body, headers = self.on("big", "/", {"Accept-Encoding": "gzip, deflate"})
        self.assertEqual((code, headers["Content-Encoding"], headers["Vary"]), (200, "gzip", "Accept-Encoding"))
        self.assertEqual(gzip.decompress(body).decode(), big)
        self.assertLess(len(body), len(big) / 3)
        self.assertEqual(self.on("big", "/", {"Accept-Encoding": "gzip", "If-None-Match": headers["ETag"]})[0], 304)
        code, body, plain = self.on("big")
        self.assertEqual((plain["Content-Encoding"], body.decode()), (None, big))
        self.assertNotEqual(plain["ETag"], headers["ETag"], "each encoding has its own ETag")
        self.assertIsNone(self.on("big", "/", {"Accept-Encoding": "gzip;q=0"})[2]["Content-Encoding"])
        self.assertIsNone(self.on("big", "/rope.jpg", {"Accept-Encoding": "gzip"})[2]["Content-Encoding"], "pictures are compressed already")


    def test_the_start_page_says_who_is_found_and_when_to_use_lobby(self):
        page = self.http("/")[1].decode()
        self.assertIn("Pages or Lobby?", page)
        self.assertIn("may show up in search", page)


class NotIndexed(Harness):
    EXTRA = {"SITE_DOMAIN": "pages.example.com", "SEARCH_INDEXING": "off"}

    def test_search_indexing_off_keeps_every_site_out(self):
        out = self.ok("publish_site", {"site": "rope", "html": "<p>hi</p>"})
        self.assertFalse(any(w.startswith("search:") for w in out["warnings"]))
        code, _, headers = self.http("/", {"Host": "rope.pages.example.com"})
        self.assertEqual(headers["X-Robots-Tag"], "noindex")
        self.assertEqual(self.http("/robots.txt", {"Host": "rope.pages.example.com"})[1], b"User-agent: *\nDisallow: /\n")
        self.assertEqual(self.http("/sitemap.xml", {"Host": "rope.pages.example.com"})[0], 404)


if __name__ == "__main__":
    unittest.main()
