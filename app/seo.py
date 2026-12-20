"""What a search engine and a link preview see of a published site, and what to tell the agent that published it.

An agent cannot look at its page the way a crawler does, so the publish answer names what costs a site its place in
search results or its picture in a shared link: a missing title or description, a page that is empty until
JavaScript runs, a share image given as a relative path, links to files the site does not have."""
import html.parser
import posixpath
import re
import urllib.parse

SKIP = {"script", "style", "template", "svg"}
LINKING = {"a": "href", "link": "href", "img": "src", "script": "src", "source": "src", "iframe": "src", "video": "src", "audio": "src"}
NOT_FILES = {"canonical", "alternate", "preconnect", "dns-prefetch", "me", "author", "license", "external"}
SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:", re.I)
WORD = re.compile(r"\w+", re.U)


class Page(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.lang, self.meta, self.headings = None, None, {}, []
        self.refs, self.no_alt, self.scripts, self.text = [], 0, 0, []
        self._skip, self._in_title = 0, False

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        if tag == "html":
            self.lang = a.get("lang", "").strip() or None
        elif tag == "title":
            self._in_title, self.title = True, self.title or ""
        elif tag == "meta":
            key = (a.get("name") or a.get("property") or "").strip().lower()
            if key:
                self.meta.setdefault(key, a.get("content", "").strip())
        elif re.fullmatch(r"h[1-6]", tag):
            self.headings.append(int(tag[1]))
        elif tag == "img" and "alt" not in a:
            self.no_alt += 1
        if tag == "script":
            self.scripts += 1
        if tag in SKIP:
            self._skip += 1
        attr = LINKING.get(tag)
        if attr and a.get(attr) and not (tag == "link" and set(a.get("rel", "").lower().split()) & NOT_FILES):
            self.refs.append(a[attr].strip())

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag in SKIP:
            self._skip -= 1

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        elif tag in SKIP and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif not self._skip:
            self.text.append(data)

    def words(self):
        return len(WORD.findall(" ".join(self.text)))


def parse(data):
    page = Page()
    try:
        page.feed(data.decode("utf-8", "replace"))
        page.close()
    except Exception:  # a page the parser chokes on still gets served; it just gets no advice
        pass
    return page


def target(page_path, ref, root_ok):
    """The file a relative link points at, or None when it is not a link to a file of this site."""
    ref = ref.split("#", 1)[0].split("?", 1)[0]
    if not ref or ref.startswith("//") or SCHEME.match(ref) or "{" in ref or "$" in ref:
        return None
    ref = urllib.parse.unquote(ref)
    if ref.startswith("/"):
        if not root_ok:  # on a shared host the root is not the site's; warnings_for already says so
            return None
        path = posixpath.normpath(ref.lstrip("/") or ".")
    else:
        path = posixpath.normpath(posixpath.join(posixpath.dirname(page_path), ref))
    if ref.endswith("/") or path == ".":
        path = posixpath.join("" if path == "." else path, "index.html")
    return path


def broken_links(files, root_ok):
    out = []
    for name in sorted(files):
        if not name.lower().endswith((".html", ".htm")):
            continue
        for ref in dict.fromkeys(parse(files[name]).refs):
            path = target(name, ref, root_ok)
            if path is None:
                continue
            if path.startswith("..") or (path not in files and f"{path}/index.html" not in files):
                out.append(f"link: {name} points to {ref}, which is not a file of this site, so it will be a 404.")
    if len(out) > 6:
        out = out[:5] + [f"link: and {len(out) - 5} more links to files the site does not have."]
    return out


def advice(files, url, indexed, root_ok):
    """Warnings for a publish. url is where the site lives (ends in /); indexed says whether search engines may index it.
    search: only when they may; share: and link: always, since a link to the site gets shared either way."""
    index = files.get("index.html")
    out = []
    if index is not None:
        p = parse(index)
        robots = p.meta.get("robots", "").lower()
        searchable = indexed and "noindex" not in robots
        title = " ".join((p.title or "").split())
        desc = p.meta.get("description", "")
        words = p.words()
        built_by_script = words < 40 and p.scripts > 0
        if searchable:
            if not title:
                out.append("search: index.html has no <title>. It is the line a search result and a browser tab show.")
            elif len(title) > 65:
                out.append(f"search: the <title> is {len(title)} characters; search results cut it at about 60.")
            if not desc:
                out.append('search: no <meta name="description">. A search result shows it under the title, and link previews use it: '
                           "write about 150 characters on what the site offers.")
            elif len(desc) < 50:
                out.append(f"search: the description is {len(desc)} characters; search results show about 150, so say more about what the site offers.")
            elif len(desc) > 170:
                out.append(f"search: the description is {len(desc)} characters; search results cut it at about 155.")
            if not p.lang:
                out.append('search: <html> has no lang. Say the language (<html lang="en">, lang="sv") so search engines and screen '
                           "readers read it right.")
            if "viewport" not in p.meta:
                out.append('search: no <meta name="viewport" content="width=device-width, initial-scale=1">. Without it a phone shows '
                           "the page shrunk, and search counts it as not made for phones.")
            if built_by_script:
                out.append(f"search: index.html holds only about {words} words; the rest is built by JavaScript. Google may run it "
                           "later, but link previews and most AI crawlers never do. Put the title, the description, the og: tags and "
                           "a few sentences about the site in index.html itself (a <noscript> block counts).")
            else:
                h1 = p.headings.count(1)
                if h1 == 0:
                    out.append("search: index.html has no <h1>. One headline that says what the page is about helps it rank.")
                elif h1 > 1:
                    out.append(f"search: index.html has {h1} <h1> headlines. Keep one, and make the others <h2>.")
                if words < 80:
                    out.append(f"search: only about {words} words. Search engines rank a page on what it says; under 80 words gives them little to go on.")
            if p.no_alt:
                out.append(f"search: {p.no_alt} <img> without alt in index.html. Say what each picture shows (alt=\"\" for decoration): "
                           "image search and screen readers read it.")
        image = p.meta.get("og:image", "")
        missing = []
        if not image:
            missing.append('picture (<meta property="og:image" content="https://…">, a full address, about 1200×630)')
        if not p.meta.get("og:title") and not title:
            missing.append("headline (<title> or og:title)")
        if not p.meta.get("og:description") and not desc:
            missing.append('text under its headline (<meta name="description"> or og:description)')
        if missing:
            out.append("share: a link to this site, shared in a chat or a post, has no " + ", no ".join(missing) + ".")
        if image and not re.match(r"^https?://", image, re.I):
            out.append(f'share: og:image is "{image}"; link previews need the full address, such as '
                       f'"{urllib.parse.urljoin(url, image)}".')
    return out + broken_links(files, root_ok)


def sitemap(url, meta):
    """Every HTML page of the site but its 404, index pages as their folder."""
    from datetime import datetime, timezone
    day = datetime.fromtimestamp(meta["updated"], timezone.utc).strftime("%Y-%m-%d")
    pages = sorted((p for p in meta["files"] if p.lower().endswith((".html", ".htm")) and posixpath.basename(p) != "404.html"),
                   key=lambda p: (p != "index.html", p.count("/"), p))
    rows = []
    for p in pages:
        loc = url + urllib.parse.quote(p[:-len("index.html")] if posixpath.basename(p) == "index.html" else p)
        rows.append(f"<url><loc>{html_escape(loc)}</loc><lastmod>{day}</lastmod></url>")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "\n".join(rows) + "\n</urlset>\n")


def html_escape(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
