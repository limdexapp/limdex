"""Build the product and documentation sites with Python's standard library."""
from base64 import b64encode
import argparse
import hashlib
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
SHORTCUTS = json.loads((ROOT / "shortcuts.json").read_text(encoding="utf8"))
GUIDES = json.loads((ROOT / "guides.json").read_text(encoding="utf8"))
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
<a href="{GITHUB}limdex">GitHub {icon('out')}</a></nav></div></footer>
<dialog id="viewer" aria-labelledby="view-label">
<div class="viewer-bar"><strong id="view-label">Example data</strong>
<button id="zoom" aria-pressed="false">Actual size</button>
<button id="close" aria-label="Close screenshot" autofocus>{icon('close')}</button></div>
<div class="canvas" tabindex="0" role="region" aria-label="Screenshot"></div>
</dialog>
</body></html>"""
    return html


def picture(stem, *, first=False, compact=False):
    data = IMAGES[stem]
    crop = "phone" if compact and "phone" in data else "detail"
    w, h = data[crop]
    ratio = f"--detail:{w}/{h}"
    source = ""
    if "phone" in data and not compact:
        sw, sh = data["phone"]
        ratio += f";--phone:{sw}/{sh}"
        source = (f'<source media="(prefers-color-scheme: light) and (max-width: 600px)" '
                  f'data-light-media="(max-width: 600px)" width="{sw}" height="{sh}" '
                  f'srcset="assets/{stem}-phone-light.webp">'
                  f'<source media="(max-width: 600px)" width="{sw}" height="{sh}" '
                  f'srcset="assets/{stem}-phone.webp">')
    source += (f'<source media="(prefers-color-scheme: light)" data-light-media="all" '
               f'srcset="assets/{stem}-{crop}-light.webp">')
    caption = escape(data["caption"])
    label = "Example data" if compact else "Example data · " + caption
    priority = 'fetchpriority="high"' if first else 'loading="lazy"'
    return f"""<a class="shot {stem}" href="assets/{stem}.webp" data-light-href="assets/{stem}-light.webp"
    aria-label="Enlarge example. {caption}">
    <span class="image" style="{ratio}"><picture>{source}<img width="{w}" height="{h}" src="assets/{stem}-{crop}.webp"
    alt="{caption}" {priority}></picture></span>
    <span class="caption"><span>{label}</span>{icon("enlarge")}</span></a>"""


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
    # Let the browser select the themed crop before fetching step images.
    # Only the active home preview needs to load ahead of layout.
    for stem, heading, description in p["shots"]:
        media = demo(stem) if stem in DEMOS else still(stem)
        articles.append(f"""<section class="step" id="{stem}"><div>
        <h2>{escape(heading)}</h2><p>{escape(description)}</p></div>{media}</section>""")
    return page(key, name, p["summary"], f"""
    <div class="wrap product"><div class="intro">
    <p class="product-name">{icon(key)} {name} <span>{p['platform']}</span></p>
    <h1>{p['headline']}</h1><p>{p['summary']}</p>
    <div class="actions"><a class="button" href="downloads.html#{key}">{"Get Catalog" if key == "catalog" else "Build and install"}</a>
    <a class="text" href="docs-{key}.html">Read the guide {icon('arrow')}</a></div></div>
    {''.join(articles)}</div>""")


def command(value):
    return f"""<div class="command"><pre><code translate="no">{escape(value)}</code></pre>
    <button class="copy" aria-live="polite">Copy</button></div>"""


def catalog_package(path):
    if path is None:
        return None
    record = RELEASES["limdex-catalog"]
    if path.name != record["filename"] or path.name != "rolimons-extension.zip":
        raise ValueError("Select the reviewed Catalog ZIP")
    package = path.read_bytes()
    if hashlib.sha256(package).hexdigest() != record["sha256"]:
        raise ValueError("Catalog ZIP differs from the reviewed SHA-256")
    return package


def shortcut_list(product):
    def keys(combo):
        return '<span class="chord">' + "+".join(
            f'<kbd>{escape(key)}</kbd>' for key in combo.split("+")
        ) + "</span>"

    rows = []
    for binding, action in SHORTCUTS[product]:
        combos = " or ".join(keys(combo) for combo in binding.split(" or "))
        rows.append(f'<div><dt>{combos}</dt><dd>{inline(action)}</dd></div>')
    return '<dl class="shortcuts">' + "".join(rows) + "</dl>"


def downloads(package=None):
    tabs, rows = [], []
    guide = next(g for g in GUIDES if g["id"] == "shortcuts")
    reference = {s["shortcuts"]: f"{document(guide)}#part-{i}"
                 for i, s in enumerate(guide["sections"], 1)}
    for p in PRODUCTS:
        r = RELEASES[p["repo"]]
        key, name = p["id"], p["name"]
        short = name.removeprefix("Limdex ")
        is_catalog = key == "catalog"
        packaged = is_catalog and package is not None
        tabs.append(f'<button id="get-{key}" role="tab" aria-controls="{key}">{icon(key)}{short}</button>')
        source = f'{GITHUB}{p["repo"]}/tree/{r["commit"]}'
        if is_catalog:
            setup = "docs-catalog.html"
            requirements = "Install in Chrome"
            instructions = ('Extract the verified ZIP. In <code>chrome://extensions</code>, enable '
                            '<code>Developer mode</code> and choose <code>Load unpacked</code>. '
                            'Select the folder containing <code>manifest.json</code> and reload the catalog. '
                            'You can export IDs without installing a Windows app.')
            size = f" · {len(package) / 1000:.1f} KB ZIP" if packaged else " · Source build"
        else:
            setup = "docs-install.html"
            requirements = "System requirements and setup"
            instructions = (f'Use 64-bit Windows with Microsoft Visual C++ v14 x64 and WebView2 Evergreen. '
                            f'The built ZIP includes Python. Extract it into <code>{r["folder"]}\\dist</code> '
                            f'and open <code>{r["executable"]}</code>. Keep <code>_internal</code> beside it.')
            size = f' · About {r["reference_bytes"] / 1_000_000:.1f} MB ZIP'
        if packaged:
            action = f'<a class="button" download href="downloads/{r["filename"]}">{icon("download")} Download Catalog ZIP</a>'
            check = f'<p>Expected SHA-256</p><code class="digest">{r["sha256"]}</code>'
        else:
            section = "part-3" if is_catalog else "part-4"
            platform = "Chrome" if is_catalog else "Windows"
            action = f'<a class="button" href="docs-source.html#{section}">Build for {platform} {icon("arrow")}</a>'
            check = f'<p>Compare all 64 characters with <code>{r["filename"]}.sha256</code> from the same build.</p>'
        label = "Verify this ZIP" if packaged else "Verify your build"
        rows.append(f"""<section id="{key}" class="release" aria-labelledby="get-{key}">
        <div class="release-overview">
          <div><h2>{name}</h2><p class="description">{escape(p['download'])}</p>
          <div class="actions">{action}<a class="text" href="{setup}">Setup guide</a></div>
          <p class="package-meta">{p['platform']} · v{r['version']}{size}</p></div>
          {picture(p["feature"], compact=True)}
        </div>
        <details><summary>{requirements} {icon('down')}</summary>
        <p>{instructions}</p></details>
        <details><summary>Keyboard shortcuts {icon('down')}</summary>
        {shortcut_list(key)}
        <a class="text" href="{reference[key]}">Open the shortcuts guide {icon('arrow')}</a></details>
        <details><summary>{label} {icon('down')}</summary>
        <p>Before extracting, open PowerShell in the ZIP folder and run this command.</p>
        {command('(Get-FileHash -Algorithm SHA256 .\\' + r["filename"] + ').Hash')}
        {check}<p>Stop if the checksum differs. After extraction, match the commit in <code>BUILD.json</code> to this revision.</p>
        <code class="digest">{r['commit']}</code></details>
        <div class="release-links"><a class="text" href="docs-updates.html">Update or roll back</a>
        <a class="text" href="{source}" aria-label="Source for {name} {r['version']}">Source code {icon('out')}</a></div>
        </section>""")
    return page("downloads", "Download Limdex", "Get Limdex for Chrome and Windows and check your package.", f"""
    <div class="wrap downloads" id="access"><h1>Download Limdex</h1>
    <div class="download-tabs" role="tablist" aria-label="Choose a product" hidden>{''.join(tabs)}</div>
    {''.join(rows)}</div>""")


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
            case "shortcuts":
                out.append(shortcut_list(values))
            case _:
                raise ValueError(key)
    return "".join(out)


def document(guide):
    return "docs" + ("" if guide["id"] == "start" else "-" + guide["id"]) + ".html"


def docs():
    guides = GUIDES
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
                if key == "shortcuts":
                    words.extend(combo + " " + plain(action) for combo, action in SHORTCUTS[value])
                elif key not in {"title", "shot"}:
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


def build(catalog_zip=None):
    package = catalog_package(catalog_zip)
    files = {"index.html": home(), "downloads.html": downloads(package), **docs()}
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
        if package is not None:
            folder = stage / "downloads"
            folder.mkdir()
            (folder / "rolimons-extension.zip").write_bytes(package)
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog-zip", type=Path, help="Include the reviewed Limdex Catalog package")
    build(parser.parse_args().catalog_zip)
