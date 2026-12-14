"""Build the product and documentation sites with Python's standard library."""
from base64 import b64encode
import json
import re
import shutil
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "dist"
GITHUB = "https://github.com/limdexapp/"
PRODUCTS = json.loads((ROOT / "products.json").read_text(encoding="utf8"))
RELEASES = json.loads((ROOT / "releases.json").read_text(encoding="utf8"))
IMAGES = json.loads((ROOT / "images.json").read_text(encoding="utf8"))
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
    "enlarge": "M9 4H4v5m11-5h5v5M4 15v5h5m6 0h5v-5",
    "link": "M10 14l4-4m-6 1-3 3a4 4 0 0 0 6 6l3-3m-4-10 3-3a4 4 0 0 1 6 6l-3 3",
    "close": "m5 5 14 14M5 19 19 5",
    "search": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
    "menu": "M3 6h18M3 12h18M3 18h18",
}


def icon(key):
    return (f'<svg aria-hidden="true" class="icon {key}" viewBox="0 0 24 24" '
            f'fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" '
            f'stroke-linejoin="round"><path d="{GLYPHS[key]}"/></svg>')


def page(name, title, description, body, *, docs=False):
    page_title = title if "Limdex" in title else f"{title} · Limdex"
    links = {p["id"]: p["name"].removeprefix("Limdex ") for p in PRODUCTS}
    links["docs"] = "Guides"
    nav = []
    for key, label in links.items():
        current = ' aria-current="page"' if key == name else (
            ' aria-current="true"' if key == "docs" and docs else "")
        nav.append(f'<a href="{key}.html"{current}>{label}</a>')
    active = ' aria-current="page"' if name == "downloads" else ""
    index = '<script src="search.js" defer></script>' if docs else ""
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(page_title)}</title>
<meta name="description" content="{escape(plain(description))}">
<meta name="theme-color" content="#f5f5f7">
<meta name="referrer" content="no-referrer">
<link rel="icon" href="assets/mark.svg" type="image/svg+xml">
<link rel="stylesheet" href="assets/palette.css">
<script src="theme.js"></script>
<link rel="stylesheet" href="style.css">
{index}
<script src="main.js" defer></script>
</head>
<body>
<a href="#main" class="skip">Skip to content</a>
<header><div class="wrap bar">
<a class="brand" href="index.html"><img src="assets/mark.svg" width="34" height="34" alt="">Limdex</a>
<button id="mobile" aria-expanded="false" aria-controls="navigation" aria-label="Main menu">{icon('menu')}{icon('close')}</button>
<nav id="navigation" aria-label="Main">{''.join(nav)}</nav>
<button id="theme" aria-label="Switch color theme">{icon('moon')}{icon('sun')}</button>
<a class="button" href="downloads.html"{active}>{icon('download')} Downloads</a>
</div></header>
<main id="main" tabindex="-1">{body}</main>
<footer><div class="wrap">
<p>Independent tools for Roblox limiteds.<br>Unaffiliated with Roblox or Rolimon’s.</p>
<nav aria-label="Support and source"><a href="docs-privacy.html">Privacy</a>
<a href="docs-troubleshooting.html">Troubleshooting</a>
<a href="docs-source.html">Source &amp; builds</a>
<a href="{GITHUB}trading-ecosystem">GitHub {icon('out')}</a></nav></div></footer>
<dialog id="viewer" aria-labelledby="view-label">
<div class="viewer-bar"><strong id="view-label">Example data</strong>
<button id="zoom" aria-pressed="false">Actual size</button>
<button id="close" aria-label="Close screenshot" autofocus>{icon('close')}</button></div>
<div class="canvas" tabindex="0" role="region" aria-label="Screenshot"></div>
</dialog>
</body></html>"""
    return html


def picture(stem, *, first=False):
    data = IMAGES[stem]
    w, h = data["detail"]
    ratio = f"--detail:{w}/{h}"
    source = ""
    if "phone" in data:
        sw, sh = data["phone"]
        ratio += f";--phone:{sw}/{sh}"
        source = (f'<source media="(prefers-color-scheme: light) and (max-width: 600px)" '
                  f'data-light-media="(max-width: 600px)" width="{sw}" height="{sh}" '
                  f'srcset="assets/{stem}-phone-light.webp">'
                  f'<source media="(max-width: 600px)" width="{sw}" height="{sh}" '
                  f'srcset="assets/{stem}-phone.webp">')
    source += (f'<source media="(prefers-color-scheme: light)" data-light-media="all" '
               f'srcset="assets/{stem}-detail-light.webp">')
    caption = escape(data["caption"])
    priority = 'fetchpriority="high"' if first else 'loading="lazy"'
    return f"""<a class="shot {stem}" href="assets/{stem}.webp" data-light-href="assets/{stem}-light.webp"
    aria-label="Enlarge example. {caption}">
    <span class="image" style="{ratio}"><picture>{source}<img width="{w}" height="{h}" src="assets/{stem}-detail.webp"
    alt="{caption}" {priority}></picture></span>
    <span class="caption"><span>Example data · {caption}</span>{icon("enlarge")}</span></a>"""


def still(stem, *, first=False):
    return f'<figure>{picture(stem, first=first)}</figure>'


def home():
    choices, views = [], []
    for i, p in enumerate(PRODUCTS):
        key, name = p["id"], p["name"].removeprefix("Limdex ")
        choices.append(f"""<button id="pick-{key}" aria-controls="show-{key}" aria-selected="{'false' if i else 'true'}"
        role="tab" tabindex="{'-1' if i else '0'}">{icon(key)}
        <span><strong>{name}</strong><small>{p['job']}</small></span>
        <span class="platform">{p['platform']}</span></button>""")
        views.append(f"""<section id="show-{key}" aria-labelledby="pick-{key}" role="tabpanel" {'hidden' if i else ''}>
        <div class="selection"><h2>{p['name']}</h2><span>{p['platform']}</span></div>
        <p class="selected-job">{p['job']}</p>
        {still(p["feature"], first=not i)}
        <div class="actions"><a class="button" href="{key}.html">Explore {name}</a>
        <a class="text" href="docs-{key}.html">{name} guide {icon('arrow')}</a></div></section>""")
    return page('index', 'Tools for Roblox limiteds',
                'Compare trades, plan ads and filter Roblox limiteds with Limdex for Windows and Chrome.', f"""
    <div class="wrap chooser" id="tools">
    <div class="pitch"><h1>Tools for Roblox limiteds</h1>
    <p>Review trade offers, plan ads and export item IDs from the Rolimon’s catalog.</p>
    <div role="tablist" aria-label="Preview a tool">{''.join(choices)}</div></div>
    <div class="preview">{''.join(views)}</div></div>""")


# Each frame is a separate capture of a completed action in the offline app.
DEMOS = {
    "owned-copies": ("all-copies", "owned-copies", "Exclude serial 42", "Restore serial 42"),
    "prepared-matches": ("prepared-matches", "filtered-matches", "Search for one owner", "Clear the search"),
    "popup": ("popup", "comma-list", "Use commas", "Use new lines"),
}


def demo(stem):
    start, end, *labels = DEMOS[stem]
    frames = "".join(f"""<div class="frame" {'hidden' if i else ''}>{picture(file)}</div>""" for i, file in enumerate((start, end)))
    return f"""<figure class="demo">
    <figcaption>Try this step</figcaption>
    <div aria-live="polite" aria-atomic="true">{frames}</div>
    <div class="demo-controls"><button class="change" data-labels="{escape('|'.join(labels))}">{labels[0]}</button>
    <button class="play">Play demo</button></div></figure>"""


def product(p):
    key, name = p["id"], p["name"]
    articles = []
    for i, (stem, heading, description) in enumerate(p["shots"]):
        media = demo(stem) if stem in DEMOS else still(stem, first=not i)
        articles.append(f"""<section class="step" id="{stem}"><div>
        <h2>{escape(heading)}</h2><p>{escape(description)}</p></div>{media}</section>""")
    return page(key, name, p["summary"], f"""
    <div class="wrap product"><div class="intro">
    <p class="product-name">{icon(key)} {name} <span>{p['platform']}</span></p>
    <h1>{p['headline']}</h1><p>{p['summary']}</p>
    <div class="actions"><a class="button" href="downloads.html#{key}">Get {name.removeprefix("Limdex ")}</a>
    <a class="text" href="docs-{key}.html">Read the guide {icon('arrow')}</a></div></div>
    {''.join(articles)}</div>""")


def command(value):
    return f"""<div class="command"><pre><code translate="no">{escape(value)}</code></pre>
    <button class="copy" aria-live="polite">Copy</button></div>"""


def downloads():
    rows = []
    for p in PRODUCTS:
        r = RELEASES[p["repo"]]
        key, name = p["id"], p["name"]
        href = f'{GITHUB}{p["repo"]}/releases/tag/{r["version"]}'
        guide = "catalog" if key == "catalog" else "install"
        rows.append(f"""<section id="{key}" class="release">
        <div><h2>{icon(key)}{name}</h2><p>{p['platform']} · {r['version']} · <a href="#access">Access</a></p></div>
        <div class="actions"><a class="text" aria-label="Setup guide for {name}" href="docs-{guide}.html">Setup guide</a>
        <a class="button" aria-label="Private release for {name} {r['version']}" href="{href}">Private release {icon('out')}</a></div>
        <details><summary>Verify {r['filename']} {icon('down')}</summary>
        <p>Run in PowerShell in the folder containing this ZIP. Compare the full digest before extracting.</p>
        {command('(Get-FileHash -Algorithm SHA256 .\\' + r["filename"] + ').Hash')}
        <p>Expected SHA-256</p><code class="digest">{r['sha256']}</code></details></section>""")
    return page("downloads", "Downloads", "Check private release versions, verify a ZIP and install Limdex.", f"""
    <div class="wrap downloads" id="access"><h1>Downloads</h1>
    <p>Releases are private. Open GitHub with repository access to get the listed version.
    Without access you may see a 404. The examples show the current interface. These earlier releases may look different.</p>
    <p>Check the owner and repository against the <a href="docs-source.html">source links</a>.
    If the hash differs, stop before extracting.</p>
    <p>Extract into an empty folder. These ZIPs include their own product folders. Leave the optional Credential Sync helper in Trades v0.1.2 uninstalled for the walkthroughs.</p>
    {''.join(rows)}
    <a class="text" href="docs-updates.html">Back up, update or roll back {icon('arrow')}</a></div>""")


TOKENS = re.compile(r"`([^`]+)`|\[([^\]]+)\]\(([^)]+)\)")


def plain(value):
    return TOKENS.sub(lambda match: match[1] or match[2], value)


def inline(value):
    output, offset = [], 0
    for match in TOKENS.finditer(value):
        output.append(escape(value[offset:match.start()]))
        code, label, href = match.groups()
        if code:
            output.append(f'<code translate="no">{escape(code)}</code>')
        elif href.startswith(GITHUB) or re.fullmatch(r"[a-z-]+\.html(#[\w-]+)?", href):
            suffix = " " + icon("out") if href.startswith(GITHUB) else ""
            output.append(f'<a href="{escape(href)}">{escape(label)}{suffix}</a>')
        else:
            raise ValueError(f"Unexpected guide link: {href}")
        offset = match.end()
    return "".join(output) + escape(value[offset:])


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
            case "commands":
                out.extend(command(x) for x in values)
            case "shot":
                out.append(still(values))
            case _:
                raise ValueError(key)
    return "".join(out)


def document(guide):
    return "docs" + ("" if guide["id"] == "start" else "-" + guide["id"]) + ".html"


def docs():
    guides = json.loads((ROOT / "guides.json").read_text(encoding="utf8"))
    lookup = {g["id"]: g for g in guides}
    pages, index = {}, []
    for guide in guides:
        nav, toc, sections = [], [], []
        group = None
        for entry in guides:
            if group != entry["group"]:
                group = entry["group"]
                nav.append(f'<strong>{escape(group)}</strong>')
            active = ' aria-current="page"' if entry is guide else ""
            nav.append(f'<a href="{document(entry)}"{active}>{escape(entry["title"])}</a>')
        for num, section in enumerate(guide["sections"], 1):
            title = escape(section["title"])
            anchor = f"part-{num}"
            toc.append(f'<a href="#{anchor}">{title}</a>')
            sections.append(f"""<section><h2 id="{anchor}" tabindex="-1">
                <a href="#{anchor}">{title} {icon('link')}</a></h2>{render(section)}</section>""")
            words = [plain(guide["intro"])]
            for key, value in section.items():
                if key not in {"title", "shot"}:
                    words.extend(plain(x) for x in (value if isinstance(value, list) else [value]))
            index.append([document(guide) + "#" + anchor, guide["title"], section["title"], " ".join(words)])
        following = lookup[guide["next"]]
        body = f"""
        <div class="wrap docs">
        <div class="sidebar">
        <div class="search-box">{icon('search')}<input type="search" name="q" aria-label="Search all guides"
        placeholder="Search guides…" aria-controls="results" autocomplete="off" spellcheck="false" maxlength="100"></div>
        <div id="count" role="status"></div>
        <nav aria-label="Search results" hidden id="results"></nav>
        <button id="browse" aria-expanded="false" aria-controls="guides">Browse guides {icon('down')}</button>
        <nav id="guides" aria-label="Guides">{''.join(nav)}</nav></div>
        <article>
        <div class="location"><a href="docs.html">Guides</a> / {escape(guide['group'])}</div>
        <h1>{escape(guide['title'])}</h1><p class="lead">{inline(guide['intro'])}</p>
        <details class="local-toc"><summary>On this page {icon('down')}</summary>
        <nav aria-label="Sections">{''.join(toc)}</nav></details>
        {''.join(sections)}
        <a class="next" href="{document(following)}"><span>Next guide</span>
        {escape(following['title'])} {icon('arrow')}</a></article>
        <nav class="contents" aria-label="On this page"><strong>On this page</strong>{''.join(toc)}</nav>
        </div>"""
        pages[document(guide)] = page(document(guide)[:-5], guide["title"], guide["intro"], body, docs=True)
    pages["search.js"] = "window.guideIndex = " + json.dumps(index, ensure_ascii=False) + ";"
    return pages


def build():
    files = {"index.html": home(), "downloads.html": downloads(), **docs()}
    for product_info in PRODUCTS:
        files[product_info["id"] + ".html"] = product(product_info)
    # Inline the font for direct file opening without a cross-origin font fetch.
    font = b64encode((ROOT / "assets/manrope.woff2").read_bytes()).decode("ascii")
    css = (ROOT / "style.css").read_text(encoding="utf8")
    files["style.css"] = css.replace("assets/manrope.woff2", "data:font/woff2;base64," + font)
    for name in ("theme.js", "main.js"):
        files[name] = (ROOT / name).read_text(encoding="utf8")
    sources = "\n".join(files.values())
    assets = set(re.findall(r'assets/([a-z0-9.-]+)', sources)) | {"OFL.txt"}
    # Stage before replacing generated output. Never follow a redirected dist folder.
    if OUTPUT.is_symlink() or OUTPUT.is_junction():
        raise ValueError("Refusing to replace linked output")
    with TemporaryDirectory(dir=OUTPUT.parent) as temp:
        stage = Path(temp) / "site"
        (stage / "assets").mkdir(parents=True)
        shutil.copyfile(ROOT.parent / "LICENSE", stage / "LICENSE.txt")
        for asset in sorted(assets):
            shutil.copyfile(ROOT / "assets" / asset, stage / "assets" / asset)
        for name, content in files.items():
            (stage / name).write_text(content.strip() + "\n", encoding="utf8", newline="\n")
        if OUTPUT.exists():
            OUTPUT.rename(Path(temp) / "previous")
        try:
            stage.rename(OUTPUT)
        except OSError:
            if (Path(temp) / "previous").exists():
                (Path(temp) / "previous").rename(OUTPUT)
            raise


if __name__ == "__main__":
    build()
