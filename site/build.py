"""Build the product and documentation sites with Python's standard library."""
from base64 import b64encode
import json
import re
import shutil
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "dist"
GITHUB = "https://github.com/limdexapp/"
PRODUCTS = json.loads((ROOT / "products.json").read_text(encoding="utf8"))
RELEASES = json.loads((ROOT / "releases.json").read_text(encoding="utf8"))
GLYPHS = {
    "trade-bot": "M3 8h18l-5-5M21 16H3l5 5",
    "rolimons": "M3 19V9m6 10V5m6 14v-6m6 6V3",
    "catalog": "M3 4h7v7H3zM14 4h7v7h-7zM3 15h7v6H3zM14 15h7v6h-7z",
    "arrow": "M4 12h16m-7-7 7 7-7 7",
    "out": "M5 19 19 5M6 5h13v13",
    "down": "m6 9 6 6 6-6",
    "download": "M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
    "moon": "M21 14A9 9 0 0 1 10 3a9 9 0 1 0 11 11Z",
    "sun": "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 1v2m0 18v2M1 12h2m18 0h2M4 4l1 1m14 14 1 1M4 20l1-1M19 5l1-1",
    "shield": "M12 2 3 5v6q0 7 9 11 9-4 9-11V5zM8 12l3 3 5-6",
    "book": "M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14",
    "search": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
    "menu": "M3 6h18M3 12h18M3 18h18",
}


def icon(key):
    return (f'<svg aria-hidden="true" class="icon {key}" viewBox="0 0 24 24" '
            f'fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" '
            f'stroke-linejoin="round"><path d="{GLYPHS[key]}"/></svg>')


def symbol(product):
    key = product["id"]
    return f'<span class="symbol {key}">{icon(key)}</span>'


def write(name, text):
    (OUTPUT / name).write_text(text.strip() + "\n", encoding="utf8")


def page(name, title, description, body, *, docs=False):
    page_title = title if "Limdex" in title else f"{title} · Limdex"
    brand = '<a class="brand" href="index.html"><img src="assets/mark.svg" width="32" height="32" alt="">Limdex</a>'
    options = ''.join(f'<a href="{p["id"]}.html">{symbol(p)}{p["name"]}</a>' for p in PRODUCTS)
    active = 'aria-current="page"' if docs else ''
    write(name + ".html", f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(page_title)}</title>
<meta name="description" content="{escape(description)}">
<meta name="theme-color" content="#f5f5f7">
<link rel="icon" href="assets/mark.svg" type="image/svg+xml">
<link rel="stylesheet" href="assets/palette.css">
<script src="theme.js"></script>
<link rel="stylesheet" href="style.css">
<script src="main.js" defer></script>
</head>
<body>
<a href="#main" class="skip">Skip to content</a>
<header><div class="wrap bar">
{brand}
<nav id="navigation" aria-label="Main">
<details class="products"><summary>Products {icon('down')}</summary><div>{options}</div></details>
<a {active} href="docs.html">Documentation</a>
<a href="{GITHUB}trading-ecosystem">GitHub {icon('out')}</a>
</nav>
<div class="actions">
<button id="theme" aria-label="Switch color theme">{icon('moon')}{icon('sun')}</button>
<a class="button small" aria-label="Downloads" href="downloads.html">{icon('download')} Downloads</a>
<button id="mobile" aria-expanded="false" aria-controls="navigation" aria-label="Main menu">{icon('menu')}</button>
</div></div></header>
<main id="main">{body}</main>
<footer><div class="wrap">{brand}<a href="docs-privacy.html">Privacy &amp; local data</a>
<a href="docs-troubleshooting.html">Troubleshooting</a><a href="{GITHUB}trading-ecosystem">GitHub {icon('out')}</a>
<p>Independent tools for Roblox limiteds. Unaffiliated with Roblox or Rolimon’s.</p></div></footer>
</body></html>""")


def home():
    cards = ''.join(f"""<a class="card" href="{p['id']}.html">
    {symbol(p)}<span class="platform">{p['platform']}</span>{icon('arrow')}
    <h3>{p['name']}</h3><p>{p['summary']}</p></a>""" for p in PRODUCTS)
    page('index', 'Tools for Roblox limiteds', 'Review trades, track listings and filter the catalog on Windows and Chrome.', f"""
<section class="hero"><div class="wrap split">
<div class="pitch"><div class="eyebrow">Roblox limiteds</div>
<h1>Your trades,<br><em>your call.</em></h1>
<p>Review offers, protect rare serials and track deals with two Windows apps and a Chrome extension.</p>
<div class="row"><a class="button" href="#tools">Explore tools {icon('arrow')}</a>
<a class="button secondary" href="docs.html">{icon('book')} Read the docs</a></div></div>
<div class="art" aria-hidden="true"><div class="grid"></div>
<img src="assets/crown.webp" width="1280" height="1280" fetchpriority="high" alt="">
<span class="pin">{icon('shield')} Protected <b>#0042</b></span>
</div></div></section>
<section class="wrap tools" id="tools"><h2>Pick your tool</h2><div class="cards">{cards}</div></section>
<section class="wrap demo"><div><div class="eyebrow">Interactive example</div>
<h2>Same item. Different serial.</h2><p>Try protecting a copy of the crown and see which serials stay eligible for a trade. This example uses fictional items and never connects to an account.</p>
<a class="link" href="docs-trade-bot.html">How copy protection works {icon('arrow')}</a></div>
<fieldset><legend>Protect a copy</legend>
{''.join(f'<label><input type="checkbox" value="{n}" {"checked" if n=="0042" else ""}>Crown #{n}<span></span></label>' for n in ['0042','0781','2105'])}
<output aria-live="polite"></output></fieldset></section>""")


def product(p):
    key, name = p["id"], p["name"]
    figures = []
    for i, (file, heading, description) in enumerate(p["shots"]):
        w, h = {"popup": (680, 392), "drop-settings": (680, 546)}.get(file, (1280, 944))
        load = 'loading="lazy"' if i else 'fetchpriority="high"'
        figures.append(f"""<figure><figcaption><span class="platform">0{i+1} / {len(p["shots"]):02}</span>
        <h2>{heading}</h2><p>{description}</p></figcaption>
        <a href="assets/{file}.webp"><img src="assets/{file}.webp" width="{w}" height="{h}" {load}
        alt="Open full-size {name} screenshot showing {heading.lower()} with example data"></a></figure>""")
    page(key, name, p["summary"], f"""<section class="wrap product">
    <div class="product-name">{symbol(p)}{name} · {p['platform']}</div>
    <h1>{p['headline']}</h1><p>{p['summary']}</p><div class="row">
    <a class="button" href="downloads.html#{key}">{icon('download')} Get the release</a>
    <a class="button secondary" href="docs-{key}.html">Read the guide {icon('arrow')}</a>
    </div><p class="caption">Screenshots use example data. Select one to enlarge it.</p>
    {''.join(figures)}</section>""")


def downloads():
    rows = []
    for p in PRODUCTS:
        r = RELEASES[p["repo"]]
        href = f'{GITHUB}{p["repo"]}/releases/tag/{r["version"]}'
        rows.append(f"""<section id="{p['id']}" class="release">{symbol(p)}
        <div><h2>{p['name']}</h2><p>{p['platform']} · {r['version']}</p>
        <details><summary>Verify ZIP</summary><code>{r['filename']}</code>
        <p>SHA-256</p><code>{r['sha256']}</code></details></div>
        <a class="button secondary" href="{href}">GitHub release {icon('out')}</a></section>""")
    page('downloads', 'Downloads', 'Find Windows and Chrome packages and verify ZIP checksums.', f"""
    <div class="wrap downloads"><div class="eyebrow">Releases</div><h1>Downloads</h1>
    <p>These releases are private. Sign in to GitHub with repository access to see the ZIP files.
    Local preview changes are separate from these builds.</p>
    <a class="link" href="docs-install.html">Installation guide {icon('arrow')}</a>
    {''.join(rows)}<a class="link" href="docs-updates.html">Update without losing settings {icon('arrow')}</a></div>""")


def inline(value):
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", escape(value))


def render(section):
    out = []
    for key, values in section.items():
        match key:
            case "title":
                continue
            case "paragraphs":
                out.extend(f"<p>{inline(x)}</p>" for x in values)
            case "steps" | "bullets":
                tag = "ol" if key == "steps" else "ul"
                items = "".join(f"<li>{inline(x)}</li>" for x in values)
                out.append(f"<{tag}>{items}</{tag}>")
            case "note":
                out.append(f'<div class="note">{inline(values)}</div>')
            case _:
                raise ValueError(key)
    return "".join(out)


def document(guide):
    return "docs" + ("" if guide["id"] == "start" else "-" + guide["id"]) + ".html"


def docs():
    guides = json.loads((ROOT / "guides.json").read_text(encoding="utf8"))
    index = []
    for pos, guide in enumerate(guides):
        nav, toc, sections = [], [], []
        group = None
        for entry in guides:
            if group != entry["group"]:
                if group:
                    nav.append('</div>')
                group = entry["group"]
                nav.append(f'<div class="group"><strong>{escape(group)}</strong>')
            active = 'aria-current="page"' if entry is guide else ''
            nav.append(f'<a {active} href="{document(entry)}">{escape(entry["title"])}</a>')
        nav.append('</div>')
        for num, section in enumerate(guide['sections'], 1):
            title = escape(section["title"])
            anchor = f"part-{num}"
            toc.append(f'<a href="#{anchor}">{title}</a>')
            sections.append(f'<h2 id="{anchor}">{title}</h2>{render(section)}')
            index.append([document(guide) + "#" + anchor, guide["title"], section["title"],
                          guide["intro"] + " " + json.dumps(section, ensure_ascii=False)])
        following = guides[(pos + 1) % len(guides)]
        page(document(guide)[:-5], guide["title"], guide["intro"], f"""
        <script src="search.js"></script>
        <div class="wrap docs">
        <div class="sidebar">
        <div class="search">{icon('search')}<input type="search" name="q" aria-label="Search all guides"
        placeholder="Search guides…" autocomplete="off" spellcheck="false" maxlength="100"></div>
        <div id="count" role="status"></div>
        <nav aria-label="Search results" hidden id="results"></nav>
        <button id="browse" aria-expanded="false" aria-controls="guides">Browse guides {icon('down')}</button>
        <nav id="guides" aria-label="Guides">{''.join(nav)}</nav></div>
        <article><div class="eyebrow">{escape(guide['group'])}</div>
        <h1>{escape(guide['title'])}</h1><p class="intro">{inline(guide['intro'])}</p>
        {''.join(sections)}
        <a class="link" href="{document(following)}">Next · {escape(following['title'])} {icon('arrow')}</a></article>
        <nav class="contents" aria-label="On this page"><strong>On this page</strong>{''.join(toc)}</nav>
        </div>""", docs=True)
    write("search.js", "const guideIndex = " + json.dumps(index, ensure_ascii=False) + ";")


def build():
    OUTPUT.mkdir(exist_ok=True)
    shutil.copyfile(ROOT.parent / "LICENSE", OUTPUT / "LICENSE.txt")
    shutil.copytree(ROOT / "assets", OUTPUT / "assets", dirs_exist_ok=True)
    # Inline the font so opening index.html directly also works with file URL isolation.
    font = b64encode((ROOT / "assets/manrope.woff2").read_bytes()).decode("ascii")
    css = (ROOT / "style.css").read_text(encoding="utf8")
    write("style.css", css.replace("assets/manrope.woff2", "data:font/woff2;base64," + font))
    for file in ("theme.js", "main.js"):
        shutil.copyfile(ROOT / file, OUTPUT / file)
    home()
    for p in PRODUCTS:
        product(p)
    downloads()
    docs()


if __name__ == "__main__":
    build()
