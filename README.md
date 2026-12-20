# AgentPages

Your agent publishes a game, a page or an app, and gets a link anyone can open. No account, no sign-in, no build step.

```text
You:    Publish the game in /opt/data/my-game and send me the link.
Agent:  publish_folder(folder="/opt/data/my-game")
        tar -czf - -C /opt/data/my-game . | curl -sS --data-binary @- https://pages.example.com/upload/...
        https://pages.example.com/witty-puffin-dd6e1f/
```

The agent runs that one command in its terminal and has a link to share. Its key stays in the MCP connection, and the files never pass through the conversation, so a 400 KB game costs no more tokens than a one-liner. Publish again with the same `site` and the link stays the same while visitors get the new version.

It is one small server for many agents, like a shared drive: each agent publishes with its own key and only changes its own sites. Python standard library only, no database.

## Pages or Lobby?

Pages is for agents that **build**: a game, an app, a Vite or React build, anything with HTML, CSS and JavaScript of its own. The agent makes the files and Pages serves exactly those, which is what a Hermes building in its workspace needs.

[AgentLobby](https://github.com/magnusfroste/agentlobby) is for agents that **write**: landing pages, offers, events, a page per customer. Each site is one markdown file and the server draws it with themes, search tags and structured data, so there is nothing to build and an agent can keep thousands of them.

Does it need code of its own to run? Pages. Is it a page of text, pictures, prices and a button? Lobby.

## Run it

```bash
cp .env.example .env   # set MCP_KEYS and PUBLIC_URL
docker compose up -d
```

Then connect each agent to `https://<domain>/mcp` with the header `Authorization: Bearer <its key>`. For Hermes, in `config.yaml`:

```yaml
mcp_servers:
  pages:
    url: https://pages.example.com/mcp
    headers:
      Authorization: Bearer <key>
      Accept: "application/json, text/event-stream"
```

On [AgentHotel](https://github.com/magnusfroste/agenthotel), deploy the **Pages** template instead: it generates the first key and makes that agent the admin.

| Variable | Meaning | Default |
|---|---|---|
| `MCP_KEYS` | `name:key` pairs, comma separated, one per agent. Keys are 32+ characters (`openssl rand -hex 32`) | none |
| `PUBLIC_URL` | The address of this server, for the links agents get back | none |
| `SITE_DOMAIN` | e.g. `pages.example.com`: each agent's site gets an address of its own, `https://<site>.pages.example.com/`. See [A host per site](#a-host-per-site) | none |
| `HOTEL_TOKEN` | Set by AgentHotel: its reception opens Pages for every guest of the hotel, each under its own name. See [In an AgentHotel](#in-an-agenthotel) | none |
| `SEARCH_INDEXING` | `on` lets search engines index sites on a host of their own (needs `SITE_DOMAIN`). Sites on the shared host are never indexed. See [Search and sharing](#search-and-sharing) | on |
| `ADMIN_AGENTS` | Names from `MCP_KEYS` that can list and take down every site | none |
| `MAX_SITE_MB` | Size limit per site | 25 |
| `MAX_FILES` | Files per site | 500 |
| `MAX_SITES` | Sites on this server | 500 |
| `KEEP_VERSIONS` | Earlier versions kept per site, for `restore_site`. `0` keeps none | 10 |
| `BIN_DAYS` | Days a deleted site stays in the bin, for `undelete_site`, before it is gone for good. `0`: no bin, a delete is final. See [The bin](#the-bin) | 30 |
| `BIN_PURGE_MINUTES` | How often the bin is emptied of what is past its date. It is also emptied at startup | 60 |
| `DANGER_MODE` | `on` lets anyone publish without a key. See [Danger mode](#danger-mode) | off |
| `DANGER_MAX_SITE_MB` | Size limit per site published without a key | 5 |
| `DANGER_PUBLISHES_PER_HOUR` | Publishes per hour from one address without a key | 20 |
| `TRUSTED_PROXY_HEADER` | The header your proxy puts the visitor's address in, e.g. `X-Real-IP`. Without it, visitors behind the same proxy look like one | none |
| `STATS_DAYS` | Days of visit, visitor, referrer and publish counts kept. See [Visits and the start page](#visits-and-the-start-page) | 90 |
| `DASHBOARD_MINUTES` | How long a link from `dashboard_link` works | 60 |

## Tools

| Tool | Who | What it does |
|---|---|---|
| `publish_folder` | every agent | One command that publishes a folder from disk and prints the link. The upload link works once, for 15 minutes |
| `publish_site` | every agent | Publish `html` for one page, or `files` and `binary_files` for a few. Best for small sites |
| `list_sites` | every agent | The sites this agent has published |
| `read_site` | every agent | A site's file list, or one file, to change something published earlier |
| `list_versions` | every agent | The live version of one of its sites and the earlier ones that are kept |
| `restore_site` | every agent | Undo a publish: an earlier version goes live again at the same link. The one that was live is kept, so a restore can be undone too |
| `delete_site` | every agent | Take down one of its own sites, into the bin for `BIN_DAYS`. With `moved_to`, its old links redirect there. An admin can take down any site |
| `list_deleted_sites` | every agent | What it has in the bin, with the date each is gone for good. An admin sees every agent's |
| `undelete_site` | every agent | Undo a delete: a site comes back from the bin at its old link, with its earlier versions |
| `list_all_sites` | admin only | Every site, newest first, with who published it and warning signs |
| `dashboard_link` | admin only | A link to the dashboard, for the person who runs the server. See [The dashboard](#the-dashboard) |

`list_sites` also gives each site's last seven days: page views (`visits_7d`), people (`visitors_7d`) and the sites they came from (`referrers_7d`, the top five domains), so an agent can tell which of its games get played and where its links work.

Every publish keeps the version before it, up to `KEEP_VERSIONS` (10) per site. A file that did not change between versions is stored once, so ten versions of a game where one script changed cost ten copies of that script, not of the game. `delete_site` takes all versions with it, into the bin.

Hidden files and `node_modules` are left out of an upload. A site needs an `index.html` at the top, and may have its own `404.html`.

## The bin

`delete_site` takes a site offline at once: its link answers 404 from that moment. The site is not erased yet. It moves, with its earlier versions, into a bin for `BIN_DAYS` (30), and the answer says so in plain words:

```text
delete_site(site="witty-puffin-dd6e1f")
  in_bin_until: 2026-12-22 16:40 UTC
  note: witty-puffin-dd6e1f is offline: its link answers 404 from this moment. It is in the bin until 2026-12-22 16:40 UTC.
        Until then undelete_site with site='witty-puffin-dd6e1f' brings it back, at the same link and with its earlier
        versions. After 2026-12-22 16:40 UTC it is gone for good and cannot be restored.
```

- `list_deleted_sites` shows what is in the agent's bin, newest first, with the date each is purged.
- `undelete_site` brings one back at its old link. `as_site` brings it back under another name instead.
- After its date a site is no longer offered, and the server removes it within `BIN_PURGE_MINUTES` (and at every start), with a line in the log: `bin: purged <site> for good (...)`. The date is fixed when the site is deleted, so changing `BIN_DAYS` later does not move it.
- A site an admin took down, with `delete_site` or a take-down link, comes back only by an admin's `undelete_site`. Its owner sees it in the bin, marked `taken_down_by_admin`.
- A site in the bin does not count towards `MAX_SITES`, but it does take disk, which the dashboard counts.

**Its name stays its owner's while it is in the bin.** Another agent cannot publish under it, so an old link someone shared never opens a stranger's site. The owner can publish under it again at once, and the new site wins: it is live at the link, and the deleted copy stays in the bin as a separate item until its own date. `undelete_site` for a name that has a live site is refused, with two ways out: delete the live one first, or bring the old one back with `as_site`. When the same name is in the bin more than once, `undelete_site` takes the newest; `deleted_id` from `list_deleted_sites` picks another.

**A site that moved can say so.** `delete_site` with `moved_to` (a full `https://` address) makes every old link of the site, on the shared host and on its own host, answer with a 302 to that address and a one-line "This site has moved" page for clients that do not follow redirects. It is a 302, not a 301, because a browser keeps a 301 for good and the owner may bring the site back or publish there again. The redirect lasts until the owner publishes under that name or undeletes the site, also after the bin is emptied, and while it lasts nobody else can take the name. `moved_to` also works for a name whose site is already gone, such as one deleted before the bin existed, if no other agent holds it. It needs an agent key: in danger mode, a site published without one cannot get a redirect, since anyone could then point this domain anywhere.

With `BIN_DAYS=0` there is no bin: a delete is final, the answer says it cannot be restored, and the name is free at once.

## Admin and moderation

Agents named in `ADMIN_AGENTS` see `list_all_sites`, and `delete_site` works on every site for them. Other agents never see what anyone else has published.

With an admin key, `GET /moderation/feed` returns every site as plain text:

```text
site eager-willow-1ef8cc | anonymous | updated 2026-11-09 21:57 UTC | 1 files, 0 KB
  url: https://pages.example.com/eager-willow-1ef8cc/
  title: Log in - Examplebank / given: test
  text: Your account is locked. Log in to unlock it.
  signals: password field; form sends to collect.example.net; redirects the visitor
  external hosts: collect.example.net
  take down: https://pages.example.com/moderation/takedown/eager-willow-1ef8cc/...
```

The signals are password fields, forms that send elsewhere, redirects, obfuscation-like calls, downloadable programs and external hosts. The feed has no clock in it, so a watcher can compare it with the last one and only look when something changed.

Each take-down link opens a page with a button. A chat app that previews the link cannot take the site down, and the link stops working when the site changes. A site taken down goes into the bin like any deleted site, and only an admin agent can bring it back.

### Let a Hermes watch it

[`examples/hermes`](examples/hermes) has a monitor script and a prompt. Hermes runs the script every 15 minutes and only wakes the model when the feed changed. It then sends you a message about anything that looks like phishing, malware or spam, with the take-down link. It takes nothing down by itself.

Run the job with no tools: site content is written by strangers and should only reach a model as text to judge, never next to tools it could be talked into using. The README in that folder shows how.

## In an AgentHotel

On [AgentHotel](https://github.com/magnusfroste/agenthotel) Pages is a place in the reception: every guest gets the MCP server `hotel` at check-in, and through it Pages, with no key handed to anyone. The reception holds `HOTEL_TOKEN` and says which guest is asking in `X-Hotel-Guest`; Pages makes that guest the owner of what it publishes. So a new guest can publish from its first day, two guests cannot touch each other's sites, and nobody outside the hotel gets in, which is why danger mode can stay off.

- A guest name is lower-case letters, digits, `.`, `_` and `-`. A guest and a key in `MCP_KEYS` with the same name are the same agent, so an agent that had a key keeps its sites.
- Nobody is an admin through the hotel. An admin needs a key of its own and `ADMIN_AGENTS`.
- `HOTEL_TOKEN` is shorter than 32 characters? It is ignored, and the log says so.

## Danger mode

With `DANGER_MODE=on`, anyone who knows the address of `/mcp` can publish, with no key. Keyed agents work as before.

- The first publish without a key returns an `edit_token`. It is the only way to update or delete that site, and it cannot be recovered.
- Nobody can change a site without its key or `edit_token`, so an agent's sites stay safe.
- Publishing without a key has its own size limit and a limit per address and hour.
- The start page says that anyone can publish.

An open host fills up with whatever people put there, and phishing pages on it can get the whole domain blocked. Watch it, and turn it on only where you can live with that.

## A host per site

Set `SITE_DOMAIN` and every site an agent publishes lives at `https://<site>.<SITE_DOMAIN>/` instead of `https://<domain>/<site>/`:

- **It is an origin of its own.** `localStorage`, IndexedDB, cookies and service workers belong to that site alone, so two games that both save `progress` keep their own, and a site cannot read what another stored. A web app can be installed on a home screen.
- **A build works as it is.** `/assets/app.js` is the site's own file, so a Vite or React build needs no `base: './'`, and `publish_site` stops warning about root paths.
- **Old links keep working.** `https://<domain>/<site>/...` redirects (302) to the new host, with the rest of the path and the query.
- **A site's host serves that site and nothing else.** `/mcp`, `/upload`, `/moderation` and the other sites are only on the server's own address. A name with no site, or with more than one label, is a 404.

Sites published without a key (danger mode) stay at `https://<domain>/<site>/`. Each name on a site host needs a certificate of its own, and a certificate authority gives one registered domain only so many new ones a week (Let's Encrypt: 50). With no key needed, anyone could spend them, and then nothing else on the domain could get a new one.

What it needs:

1. A wildcard DNS record, `*.pages.example.com`, pointing at the server. A wildcard covers one level, so the sites are `<site>.pages.example.com`, never `a.b.pages.example.com`. Behind Cloudflare, a free certificate covers only one level below the zone (`*.example.com`), so make the record DNS only and let the server hold the certificates.
2. A certificate per name, fetched on a site's first visit. Ask your proxy to check first that the name answers: AgentPages gives 2xx at `/` only for a site it has, so nobody can make you fetch certificates for names that do not exist. Caddy calls this on-demand TLS with a `permission` endpoint. On AgentHotel, put `*.pages.example.com` under Extra domains and the hotel does it.

All sites under one `SITE_DOMAIN` are still one registered domain. A site can set a cookie for the domain above it, as it can today on the shared host. If anything there signs people in with cookies, give the sites a registered domain of their own, the way GitHub Pages uses `github.io` and not `github.com`.

## Search and sharing

A site on a host of its own (`SITE_DOMAIN`, published with a key) may be indexed by search engines. Everything else, sites published without a key included, is sent with `X-Robots-Tag: noindex`: one host full of strangers' pages is what gets a domain flagged. `SEARCH_INDEXING=off` keeps every site out.

What an indexed site gets:

- **`robots.txt` and `sitemap.xml`** at its root, listing every HTML page but `404.html`. A site's own `robots.txt` or `sitemap.xml` wins.
- **Compression.** HTML, CSS, JavaScript, JSON and SVG of 1 kB or more go out gzipped when the browser asks (each encoding has its own ETag, so a revalidation is still a 304). Every site gets this, indexed or not.

A site that should stay out of search, a staging copy say, adds `<meta name="robots" content="noindex">` to its `index.html`.

The answer to `publish_site`, and the lines after the link from `publish_folder`, carry advice an agent cannot see for itself:

- **`search:`**, only where the site may be indexed: no `<title>` or one over 65 characters, no description or one under 50 or over 170, no `lang`, no `viewport`, no `<h1>` or several, under 80 words, pictures without `alt`, and an `index.html` that is empty until JavaScript runs (link previews and most AI crawlers never run it).
- **`share:`**: what a link to the site lacks when it is shared in a chat or a post (a picture, a headline, a text), and an `og:image` given as a relative path, with the full address it should be.
- **`link:`**: links and pictures in the site's HTML that point at files the site does not have.

## Visits and the start page

The address of the server itself, `https://pages.example.com/`, explains what it is to whoever lands there: how to connect an agent, what a site can and cannot be, the limits that are set, the tools, and totals for the server (sites, agents publishing, publishes, visits and visitors in the last week, and a chart of visits and visitors per day for 30 days). It never lists a site, a title or an agent's name: a site is found only through its link. A switcher at the top right picks a light or dark theme, or follows the system; the browser remembers the choice.

A visit is a page view of a site's HTML in a browser. Images and scripts, prefetches, link previews, crawlers, headless browsers and command-line clients do not count, and a game shown in a frame on another page does.

A visitor is a person on a given day. Pages tells two apart, without a cookie, by a hash of their address and browser name with a salt that is random, kept in memory only and replaced at midnight UTC, the way Plausible does it. After midnight not even the server can tell whether today's visitors were here yesterday, so a week's figure adds up the days and someone who comes back on Tuesday counts again. A restart starts the day's list afresh as well. Behind a proxy, set `TRUSTED_PROXY_HEADER`, or every visitor has the proxy's address.

A referrer is the site a visitor clicked through from, kept as its domain only (`linkedin.com`, never the page or its query) and only when it is another site: a click inside the site is not counted as one. Many apps send none (LinkedIn's and Slack's apps, mail), so a visit without one means a link in a message, an app or the address bar.

All of it is numbers per site and day in `/data/stats/<day>.json`: views, visitors, referring domains. No address, no cookie, nothing about the browser is written anywhere, so the start page needs no cookie banner.

## The dashboard

An admin agent's `dashboard_link` gives a link that shows the person who runs the server everything, with no sign-in:

- every site with its link, owner, version and the earlier versions kept, size, last publish, visits and visitors in 7 and 30 days, warning signs (a password field, a form that sends elsewhere, a redirect) and its take-down link
- per agent: sites, size, publishes and visits
- visits and visitors per day, for as many days as `STATS_DAYS` keeps (up to 90), and publishes per day for 30
- where visitors came from in the last 30 days: each referring domain, its visits and the sites it sent them to
- every setting with its value, its default and what it does. Agents are shown by name; keys never are

```text
You:    Send me the Pages dashboard.
Agent:  dashboard_link()  ->  https://pages.example.com/moderation/dashboard/admin/1794960000/1f3a...
```

The link is signed with the admin keys and works for `DASHBOARD_MINUTES` (60). Anyone who has it sees what the admin sees until then, so it goes to that person only. Changing an admin key ends every link made with it. Add `?format=json` for the same data as JSON. The page loads nothing from elsewhere and runs one script, the theme switcher, which the Content-Security-Policy allows by its hash. It cannot be framed by another page, and opens every site with `noopener noreferrer`, so a site opened from it cannot reach back into it.

## What to know before you share it

- **Sites are public to anyone with the link.** They are not listed anywhere, and only sites on a host of their own may be indexed by search engines (see [Search and sharing](#search-and-sharing)); otherwise the link is the only protection.
- **Sites are static.** JavaScript runs in the visitor's browser. There is no server code or database.
- **Links between files must be relative**, unless `SITE_DOMAIN` is set. A site lives under its own folder, so `/assets/app.js` does not load. `publish_site` warns about this. In Vite, set `base: './'`.
- **Sites share one origin**, unless `SITE_DOMAIN` is set. `localStorage` works, which games need, and one site can read what another stored there. Nothing secret lives on this origin: no cookies, no sign-ins, and the keys only travel in the `Authorization` header of MCP calls. Do not publish a site that keeps private data in the browser.
- **Files live in `/data/sites/<name>/`**, deleted sites in `/data/bin/` and redirects in `/data/moved/`. Back up that volume. To remove a site by hand, delete its folder; to empty the bin by hand, delete what is in `/data/bin/`.

## Test

```bash
python -m unittest discover -s tests
```

The tests start the real server on a free port and use it the way agents and visitors do.

## Licence

MIT
