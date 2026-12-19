"""Build the product and documentation sites with Python's standard library."""
from base64 import b64encode
import argparse
import hashlib
import json
import re
import shutil
from html import escape
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "dist"
GITHUB = "https://github.com/limdexapp/"
REPOSITORIES = {"trade-bot": "limdex-trades", "rolimons": "limdex-market", "catalog": "limdex-catalog"}
# Only these policy destinations may leave the site alongside the project repositories.
POLICY_LINKS = frozenset({
    "mailto:privacy@limdex.app",
    "mailto:support@limdex.app",
    "https://www.rolimons.com/catalog",
    "https://www.rolimons.com/termsandprivacy",
    "https://developer.chrome.com/docs/webstore/program-policies/user-data-faq",
    "https://developer.chrome.com/docs/webstore/program-policies/limited-use",
    "https://en.help.roblox.com/hc/en-us/articles/115004647846-Roblox-Terms-of-Use",
    "https://en.help.roblox.com/hc/en-us/articles/203313310-Trading-on-Roblox",
    "https://en.help.roblox.com/hc/en-us/articles/56300668614548-Third-Party-Programs-and-Your-Roblox-Account",
    "https://about.roblox.com/community-standards",
    "https://adurite.com/terms-of-service",
    "https://routility.io/",
    "https://routility.io/terms",
    "https://www.cloudflare.com/privacypolicy/",
})
NOTICES = {"ATTRIBUTION.txt", "LICENSE.txt", "assets/OFL.txt"}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src data:; "
       "connect-src 'none'; worker-src 'none'; base-uri 'none'; form-action 'none'")
HEADERS = f"""/*
  Content-Security-Policy: {CSP}; frame-ancestors 'none'
  X-Content-Type-Options: nosniff
  X-Frame-Options: DENY
  Referrer-Policy: no-referrer
  Permissions-Policy: camera=(), geolocation=(), microphone=(), payment=(), usb=()
  Cross-Origin-Opener-Policy: same-origin
  Cross-Origin-Resource-Policy: same-origin
  Cache-Control: no-cache
"""
PRODUCTS = json.loads((ROOT / "products.json").read_text(encoding="utf8"))
RELEASES = json.loads((ROOT / "releases.json").read_text(encoding="utf8"))
IMAGES = json.loads((ROOT / "images.json").read_text(encoding="utf8"))
SHORTCUTS = json.loads((ROOT / "shortcuts.json").read_text(encoding="utf8"))
# Render the same pinned revision in setup commands, Downloads and the search index.
GUIDES = json.loads(re.sub(
    r"\{(market|trades|catalog)_commit\}",
    lambda match: RELEASES["limdex-" + match[1]]["commit"],
    (ROOT / "guides.json").read_text(encoding="utf8"),
))
FEATURES = json.loads((ROOT / "features.json").read_text(encoding="utf8"))
FEATURE_FOLDERS = {"rolimons": "market", "trade-bot": "trades"}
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


def validate_content():
    # Route IDs are also output paths, anchor names and search destinations.
    ids = [g["id"] for g in GUIDES]
    if (len(ids) != len(set(ids)) or "start" not in ids or
            any(not re.fullmatch(r"[a-z]+(?:-[a-z]+)*", key) for key in [*ids, *IMAGES])):
        raise ValueError("Invalid guide or screenshot ID")
    if (len(PRODUCTS) != len(REPOSITORIES) or set(RELEASES) != set(REPOSITORIES.values()) or
            {p["id"]: p["repo"] for p in PRODUCTS} != REPOSITORIES):
        raise ValueError("Unexpected product or release repository")
    labels = {p["id"]: {label for label, _ in p["features"]} for p in PRODUCTS}
    guides = {g["id"]: len(g["sections"]) for g in GUIDES}
    for slug, feature in FEATURES.items():
        owner = feature["product"]
        if (not re.fullmatch(r"[a-z]+(?:-[a-z]+)*", slug) or owner not in FEATURE_FOLDERS or
                feature["label"] not in labels[owner] or feature["image"] not in IMAGES or
                not isinstance(feature["guide"], int) or not 1 <= feature["guide"] <= guides[owner]):
            raise ValueError("Invalid feature page")
    for repo, release in RELEASES.items():
        if (not re.fullmatch(r"[0-9a-f]{40}", release["commit"]) or
                not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", release["version"])):
            raise ValueError("Invalid release revision or version")
        if repo == "limdex-market" and not re.fullmatch(r"[0-9a-f]{40}", release.get("helper_commit", "")):
            raise ValueError("Invalid Adurite Helper revision")
        if repo == "limdex-market" and not re.fullmatch(r"[0-9a-f]{64}", release["helper_sha256"]):
            raise ValueError("Invalid Adurite Helper digest")
        if repo == "limdex-catalog":
            if (release["filename"] != "rolimons-extension.zip" or
                    not re.fullmatch(r"[0-9a-f]{64}", release["sha256"])):
                raise ValueError("Invalid Catalog filename or digest")
        elif (not re.fullmatch(r"[a-z-]+-windows-x64\.zip", release["filename"]) or
              release["filename_x86"] != release["filename"].replace("-x64.zip", "-x86.zip") or
              not re.fullmatch(r"[A-Za-z]+\.exe", release["executable"]) or
              not re.fullmatch(r"[A-Za-z]+(?: [A-Za-z]+)*", release["folder"])):
            raise ValueError("Invalid Windows release metadata")


def icon(key):
    return (f'<svg aria-hidden="true" class="icon {key}" viewBox="0 0 24 24" '
            f'fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" '
            f'stroke-linejoin="round"><path d="{GLYPHS[key]}"/></svg>')


def page(name, title, description, body, *, docs=False, parent=None):
    page_title = title if "Limdex" in title else f"{title} · Limdex"
    links = {p["id"]: p["name"].removeprefix("Limdex ") for p in PRODUCTS}
    links["extensions"] = "Extensions"
    links["docs"] = "Guides"
    nav = []
    for key, label in links.items():
        current = ' aria-current="page"' if key == name else (
            ' aria-current="true"' if key == parent or (key == "docs" and docs) else "")
        nav.append(f'<a href="{key}.html"{current}>{escape(label)}</a>')
    active = ' aria-current="page"' if name == "downloads" else ""
    product_id = parent or name.removeprefix("docs-")
    destination = "downloads.html" + (f"#{product_id}" if product_id in REPOSITORIES else "")
    index = '<script src="search.js" defer></script>' if docs else ""
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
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
<a class="brand" href="index.html" translate="no"><img src="assets/mark.svg" width="34" height="34" alt="">Limdex</a>
<button id="mobile" aria-expanded="false" aria-controls="navigation" aria-label="Main menu">{icon('menu')}{icon('close')}</button>
<nav id="navigation" aria-label="Main">{''.join(nav)}</nav>
<button id="theme" aria-label="Switch color theme">{icon('moon')}{icon('sun')}</button>
<a class="button" href="{destination}"{active}>{icon('download')} Downloads</a>
</div></header>
<main id="main" tabindex="-1">{body}</main>
<footer><div class="wrap">
<p>Independent tools for Roblox traders aged 13+.<br>Unaffiliated with Roblox or Rolimon’s.</p>
<nav aria-label="Support and source"><a href="docs-privacy-policy.html">Privacy</a>
<a href="docs-terms.html">Terms</a>
<a href="docs-troubleshooting.html">Troubleshooting</a>
<a href="mailto:support@limdex.app">Support</a>
<a href="docs-source.html">Source &amp; builds</a>
<a href="{GITHUB}limdex">GitHub {icon('out')}</a></nav></div></footer>
<dialog id="viewer" aria-labelledby="view-label">
<div class="viewer-bar"><strong id="view-label">Product screenshot</strong>
<button id="zoom" aria-pressed="false">Actual size</button>
<button id="close" aria-label="Close screenshot" autofocus>{icon('close')}</button></div>
<div class="canvas" tabindex="0" role="region" aria-label="Screenshot"></div>
</dialog>
</body></html>"""
    if parent:
        # Shared templates use site-root paths. Keep fragment links on the current
        # page and preserve the install prefix on both HTTPS and file://.
        html = re.sub(r'((?:href|src|srcset|data-light-href)=")(?!#|https:|mailto:)', r'\g<1>../../', html)
    return html


ITEM_DATA = frozenset({
    "review", "owned-copies", "all-copies", "upgrade", "downgrade",
    "ad-poster", "trade-alerts", "deals", "scraper",
})
CREDIT = ('<span class="source-credit"><a href="https://routility.io/">Data from RoUtility</a>'
          ' · <time datetime="2026-12-19">19 Dec 2026</time> UTC</span>')


def picture(stem, *, first=False, compact=False):
    data = IMAGES[stem]
    crop = "phone" if compact and "phone" in data else "detail"
    w, h = data[crop]
    source = ""
    if "phone" in data and not compact:
        sw, sh = data["phone"]
        source = (f'<source media="(prefers-color-scheme: light) and (max-width: 600px)" '
                  f'data-light-media="(max-width: 600px)" width="{sw}" height="{sh}" '
                  f'srcset="assets/{stem}-phone-light.webp">'
                  f'<source media="(max-width: 600px)" width="{sw}" height="{sh}" '
                  f'srcset="assets/{stem}-phone.webp">')
    source += (f'<source media="(prefers-color-scheme: light)" data-light-media="all" '
               f'srcset="assets/{stem}-{crop}-light.webp">')
    caption = escape(data["caption"])
    label = caption
    if stem == "filters":
        label = "Custom Filters · 8 matches in the offline export"
    elif stem == "scraper":
        label = "Watch criteria · Adurite 18+"
    elif stem == "review":
        label = "Offline comparison · " + caption
    elif stem == "ad-poster":
        label = "Offline draft · " + caption
    credit = CREDIT if stem in ITEM_DATA else ""
    priority = 'fetchpriority="high"' if first else 'loading="lazy"'
    return f"""<a class="shot {stem}" href="assets/{stem}.webp" data-light-href="assets/{stem}-light.webp"
    aria-label="Enlarge screenshot. {label}" data-description="{caption}">
    <span class="image"><picture>{source}<img width="{w}" height="{h}" src="assets/{stem}-{crop}.webp"
    alt="" {priority}></picture></span>
    <span class="caption"><span>{label}</span>{icon("enlarge")}</span></a>{credit}"""


def still(stem, *, first=False, compact=False):
    return f'<figure>{picture(stem, first=first, compact=compact)}</figure>'


def home():
    choices, views = [], []
    for i, p in enumerate(PRODUCTS):
        key, name = p["id"], escape(p["name"].removeprefix("Limdex "))
        choices.append(f"""<a id="pick-{key}" href="{key}.html" aria-controls="show-{key}"
        aria-selected="{'false' if i else 'true'}" role="tab">{icon(key)}
        <span><strong>{name}</strong><small>{escape(p['job'])}</small></span></a>""")
        topics = feature_links(key)
        shortcuts = f'<nav class="topics" aria-label="{name} features">{topics}</nav>' if topics else ""
        views.append(f"""<section id="show-{key}" aria-labelledby="pick-{key}" role="tabpanel" {'hidden' if i else ''}>
        <div class="selection"><h2>{escape(p['name'])}</h2>
        <p class="selected-job">{escape(p['job'])}</p><span>{escape(p['platform'])}</span></div>
        {still(p["feature"], first=not i)}
        <div class="actions"><a class="button" href="{key}.html">Explore {name}</a>
        <a class="text" href="docs-{key}.html">{name} guide {icon('arrow')}</a></div>{shortcuts}</section>""")
    return page('index', 'Tools for Roblox limiteds',
                'Compare trades, plan ads and filter Roblox limiteds with Limdex for Windows and Chrome.', f"""
    <div class="wrap chooser" id="tools">
    <div class="pitch"><h1>Tools for Roblox limiteds</h1>
    <div role="tablist" aria-label="Preview a tool">{''.join(choices)}</div></div>
    <div class="preview">{''.join(views)}</div></div>""")


# Each frame is a separate capture of a completed action in the offline app.
DEMOS = {
    "owned-copies": ("all-copies", "owned-copies", "Exclude Pinstripe Fedora", "Restore Pinstripe Fedora"),
    "popup": ("popup", "comma-list", "Use commas", "Use new lines"),
}


def demo(stem):
    start, end, *labels = DEMOS[stem]
    frames = "".join(f"""<div class="frame" {'hidden' if i else ''}>{picture(file)}</div>""" for i, file in enumerate((start, end)))
    return f"""<figure class="demo">
    <div aria-live="polite" aria-atomic="true">{frames}</div>
    <div class="demo-controls"><button class="change" data-labels="{escape('|'.join(labels))}">{labels[0]}</button>
    <button class="play">Play demo</button></div></figure>"""


def feature_path(slug):
    folder = FEATURE_FOLDERS[FEATURES[slug]["product"]]
    return f"{folder}/{slug}/index.html"


def feature_links(product, current=None):
    links = []
    for slug, f in FEATURES.items():
        if f["product"] == product and current != slug:
            links.append(f'<a href="{feature_path(slug)}">{escape(f["label"])}</a>')
    return "".join(links)


def example(slug):
    option = ""
    controls = "amount"
    if slug == "ad-poster":
        return """<div class="rotation">
        <ol aria-label="Example drafts" aria-live="polite">
          <li>Silverthorn Antlers and Verdant Crown for Pinstripe Fedora</li>
          <li>Pinstripe Fedora for Silverthorn Antlers and Verdant Crown</li>
        </ol>
        <button type="button" class="swap" hidden>Swap drafts</button></div>"""
    if slug == "adurite-deals":
        label, low, high, step, value = "Max rate per 1,000", 0.01, 10, 0.01, 3
        amount, limit, result = "$3.00", "Maximum price $36.00", "Any UAID"
        controls += " public-only"
        option = """<label class="copy-filter" hidden>
          <input id="public-only" type="checkbox"> Public UAID only</label>"""
    elif slug == "trade-alerts":
        label, low, high, step, value = "Max extra value", 0, 100, 5, 50
        amount, limit, result = "50%", "Up to 4,000 in extras", "The request exceeds your limit."
    else:
        label, low, high, step, value = "Second item target", 3000, 5000, 100, 4500
        amount, limit = "4,500", "Two items worth 12,500"
        result = "You give 500 more in value." if slug == "upgrade-finder" else "You get 500 more in value."
    return f"""<div class="calculation" data-example="{slug}">
      <div class="range-title"><label for="amount">{label}</label><strong>{amount}</strong></div>
      <input id="amount" type="range" min="{low}" max="{high}" step="{step}" value="{value}"
        aria-valuetext="{amount}" disabled>
      {option}
      <output for="{controls}"><b>{limit}</b> <span>{result}</span></output>
    </div>"""


def feature_page(slug):
    f = FEATURES[slug]
    key = f["product"]
    product = next(p["name"] for p in PRODUCTS if p["id"] == key)
    short = product.removeprefix("Limdex ")
    notes = "".join(f"<div><dt>{escape(title)}</dt><dd>{inline(body)}</dd></div>"
                    for title, body in f["notes"])
    return page(slug, f'{f["title"]} · {product}', f["description"], f"""
    <div class="wrap feature-page">
    <div class="feature-lead">
      <div class="intro">
        <p class="product-name"><a href="{key}.html">{icon(key)} {escape(product)}</a> <span>Windows</span></p>
        <h1>{escape(f["title"])}</h1><p>{inline(f["description"])}</p>
        <div class="actions">
          <a class="button" href="downloads.html#{key}">{icon("download")} Get {escape(short)}</a>
          <a class="text" href="docs-{key}.html#part-{f["guide"]}">Setup guide {icon("arrow")}</a>
        </div>
      </div>
      {still(f["image"], first=True)}
    </div>
    <section class="worked-example"><div><h2>{escape(f["example"])}</h2>
      <p>{escape(f["scenario"])}</p>{CREDIT}</div>{example(slug)}</section>
    <dl class="workflow">{notes}</dl>
    <nav class="related" aria-label="Related features"><strong>More in {escape(short)}</strong>
      {feature_links(key, slug)}<a href="{key}.html">All {escape(short)} features</a></nav>
    </div>""", parent=key)


def extensions():
    return page("extensions", "Optional browser extensions",
                "Compare the optional Chrome extensions, their permissions and how to remove them.", f"""
    <div class="wrap extension-hub">
      <div class="feature-lead">
        <div class="intro"><h1>Browser extensions</h1>
          <p>Use Catalog on its own. On Windows, Market can also detect three optional Chrome extensions.</p>
          <div class="actions"><a class="text" href="docs.html#part-3">Check connections in Market {icon("arrow")}</a></div>
        </div>
        {still("connections", first=True)}
      </div>
      <section id="catalog" class="extension-choice">
        <div><h2>Catalog</h2><p class="package-meta">Desktop Chrome and Firefox</p></div>
        <div><p>Filter Rolimon’s and export matching item IDs. Only the GitHub companion for Chrome
        adds Deals, player filters and optional staging for Adurite Deals.
        The Chrome and Firefox store editions are not listed yet.</p>
        <p><a href="docs-catalog.html#part-6">Compare editions</a> · <a href="catalog-privacy.html">Store privacy</a></p>
        <div class="actions"><a class="button" href="downloads.html#catalog">Get Chrome companion</a>
          <a class="text" href="docs-catalog.html#part-1">Install in Chrome</a>
          <a class="text" href="docs-catalog.html#part-3">Connect to Market (18+)</a></div></div>
      </section>
      <section id="adurite-helper" class="extension-choice">
        <div><h2>Adurite Helper</h2><p class="package-meta">Chrome with Market · <a href="docs-terms.html#part-1">18+</a></p></div>
        <div><p>Open a new <a href="{feature_path('adurite-deals')}">deal alert</a> to highlight the matching item and price. It never places an order.
        Without the helper, new alerts open Adurite’s homepage.</p>
        <div class="actions"><a class="button" href="downloads.html#adurite-helper">Get Adurite Helper</a>
          <a class="text" href="docs-rolimons.html#part-5">Replace the userscript</a></div></div>
      </section>
      <section id="credential-sync" class="extension-choice">
        <div><h2>Credential Sync</h2><p class="package-meta">Chrome with Trades and Market on Windows</p></div>
        <div><p>Leave Credential Sync off. It can save session cookies in unencrypted files on your PC.
        Never share your Roblox cookies.</p>
        <div class="actions"><a class="button" href="downloads.html#credential-sync">Check sync risks</a>
          <a class="text" href="docs-privacy.html#part-2">Review permissions</a></div></div>
      </section>
      <div class="support-links"><a href="docs-privacy.html#part-1">What extensions share</a>
      <a href="docs-privacy.html#part-4">Remove an extension</a>
      <a href="docs-troubleshooting.html">Troubleshooting</a>
      <a href="mailto:support@limdex.app">Support</a></div>
    </div>""")


def product(p):
    key, name = p["id"], p["name"]
    routes = {f["label"]: feature_path(slug) for slug, f in FEATURES.items() if f["product"] == key}
    features = ""
    for label, benefit in p["features"]:
        title = escape(label)
        if label in routes:
            title = f'<a href="{routes[label]}">{title} {icon("arrow")}</a>'
        features += f'<div><dt>{title}</dt><dd>{escape(benefit)}</dd></div>'
    addon = {"trade-bot": "credential-sync", "rolimons": "adurite-helper"}.get(key)
    more = (f'<a class="text" href="extensions.html#{addon}">Optional extensions</a>'
            if addon else '<a class="text" href="docs-catalog.html#part-6">Compare editions</a>')
    articles = []
    # Preserve links to the original first walkthrough steps.
    anchor = {"trade-bot": "review", "rolimons": "deals", "catalog": "filters"}[key]
    for stem, heading, description in p["shots"]:
        # Retain the original deep link while showing item selection before Prepare.
        capture = "upgrade" if stem == "prepared-matches" else stem
        media = demo(capture) if capture in DEMOS else still(capture)
        articles.append(f"""<section class="step" id="{stem}"><div>
        <h2>{escape(heading)}</h2><p>{inline(description)}</p></div>{media}</section>""")
    media_id = ' id="ad-poster"' if key == "rolimons" else ""
    return page(key, name, p["summary"], f"""
    <div class="wrap product"><div class="feature-lead" id="{anchor}"><div class="intro"{media_id}>
    <p class="product-name">{icon(key)} {escape(name)} <span>{escape(p['platform'])}</span></p>
    <h1>{escape(p['headline'])}</h1><p>{inline(p['summary'])}</p>
    <div class="actions"><a class="button" href="downloads.html#{key}">{"Get Chrome companion" if key == "catalog" else "Get " + name.removeprefix("Limdex ")}</a>
    <a class="text" href="docs-{key}.html">Read the guide {icon('arrow')}</a>{more}</div></div>
    {still(p["feature"], first=True)}</div>
    <dl class="product-features">{features}</dl>
    {''.join(articles)}</div>""")


def architecture(group):
    return f"""<fieldset class="architecture">
    <legend>Windows build</legend>
    <label><input type="radio" name="{group}" value="x64" checked>64-bit (x64)</label>
    <label><input type="radio" name="{group}" value="x86">32-bit (x86)</label>
    </fieldset>
    <noscript><p>Use only the commands for your build. Unmarked steps apply to both.</p></noscript>"""


def command(value, x86=None, *, scrollable=False):
    variant = f' data-x86="{escape(x86)}"' if x86 else ""
    region = ' tabindex="0" role="region" aria-label="PowerShell build commands"' if scrollable else ""
    # Keep both complete variants readable without scripting. In particular,
    # Market needs an extra build step for x86 before installing the lockfile.
    fallback = ""
    if x86:
        fallback = (f'<noscript><p><strong>32-bit (x86)</strong></p>'
                    f'<div class="command"><pre{region}><code translate="no">{escape(x86)}</code></pre></div></noscript>')
    label = '<noscript><p><strong>64-bit (x64)</strong></p></noscript>' if x86 else ""
    return f"""{label}<div class="command"><pre{region}><code translate="no"{variant}>{escape(value)}</code></pre>
    <button class="copy" aria-live="polite">Copy</button></div>{fallback}"""


def verified_extension(path, label, revision, digest, expected_version=None):
    """Keep the download, its embedded revision and the linked source in sync."""
    package = path.read_bytes()
    if hashlib.sha256(package).hexdigest() != digest:
        raise ValueError(f"{label} ZIP differs from the reviewed SHA-256")
    try:
        with ZipFile(BytesIO(package)) as archive:
            for name in ("BUILD.json", "manifest.json"):
                if archive.namelist().count(name) != 1 or archive.getinfo(name).file_size > 65536:
                    raise ValueError(f"Invalid {label} {name}")
            meta = json.loads(archive.read("BUILD.json"))
            manifest = json.loads(archive.read("manifest.json"))
    except (BadZipFile, json.JSONDecodeError) as exc:
        raise ValueError(f"Invalid {label} ZIP metadata") from exc
    if not isinstance(meta, dict) or meta.get("commit") != revision:
        raise ValueError(f"{label} ZIP does not match the linked source revision")
    if not isinstance(manifest, dict) or not meta.get("version") or meta["version"] != manifest.get("version"):
        raise ValueError(f"{label} ZIP version differs from its manifest")
    if expected_version and meta["version"] != expected_version:
        raise ValueError(f"{label} ZIP version differs from Downloads")
    return package


def catalog_package(path):
    if path is None:
        return None
    record = RELEASES["limdex-catalog"]
    if path.name != record["filename"] or path.name != "rolimons-extension.zip":
        raise ValueError("Select the reviewed Catalog ZIP")
    return verified_extension(path, "Catalog", record["commit"], record["sha256"], record["version"])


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


def optional_extensions(helper):
    trades = RELEASES["limdex-trades"]["commit"]
    market = RELEASES["limdex-market"]["helper_commit"]
    sync_url = f"{GITHUB}limdex-trades/tree/{trades}/extension"
    helper_url = f"{GITHUB}limdex-market/tree/{market}/adurite-extension"
    download = ""
    verify = ""
    if helper is not None:
        checksum = command(r'(Get-FileHash -Algorithm SHA256 .\adurite-helper.zip).Hash')
        digest = RELEASES["limdex-market"]["helper_sha256"]
        download = f'<a class="text" download href="downloads/adurite-helper.zip">{icon("download")} Download Helper ZIP</a>'
        verify = f"""<details><summary>Verify the ZIP {icon("down")}</summary>
        {checksum}
        <p>Expected SHA-256</p><code class="digest">{digest}</code></details>"""
    return f"""<section class="helpers" id="extensions" aria-labelledby="extensions-heading">
    <h2 id="extensions-heading">Optional Chrome extensions</h2>
    <div class="actions"><a class="text" href="extensions.html">Compare extensions</a>
    <a class="text" href="docs.html#part-3">Check connections in Market</a></div>
    <div class="helper">
      <div><h3>Catalog</h3><p class="package-meta">Works on its own</p></div>
      <div><p>The Chrome companion exports IDs and can send a list to Adurite Deals on Windows.</p>
      <div class="actions"><a class="text" href="#catalog">Get Catalog {icon("arrow")}</a>
      <a class="text" href="docs-catalog.html#part-3">Connect to Market (18+)</a></div></div>
    </div>
    <div id="adurite-helper" class="helper">
      <div><h3>Adurite Helper</h3><p class="package-meta">For Market · <a href="docs-terms.html#part-1">18+</a></p></div>
      <div><p>Open a new alert to highlight the matching item and price. Without the helper, alerts open Adurite’s homepage.</p>
      <div class="actions">{download}<a class="text" href="docs-rolimons.html#part-5">Setup guide</a>
      <a class="text" href="{helper_url}">Source code {icon("out")}</a></div>{verify}</div>
    </div>
    <div id="credential-sync" class="helper">
      <div><h3>Credential Sync</h3><p class="package-meta">For Trades and Market</p></div>
      <div><p>Leave sync off. This separate extension can save unencrypted cookies in multiple app folders. Never share your Roblox cookies.</p>
      <div class="actions"><a class="text" href="docs-privacy.html#part-2">Review permissions</a>
      <a class="text" href="{sync_url}">Extension source {icon("out")}</a></div></div>
    </div></section>"""


def windows_build(repo, target):
    """A single clean checkout and build, with no automatic installation or app launch."""
    r = RELEASES[repo]
    steps = [
        f'git clone --no-checkout {GITHUB}{repo}.git "{r["folder"]}"',
        f'Set-Location -LiteralPath "{r["folder"]}"',
        f'git switch --detach {r["commit"]}',
        f'python -I tools/release_env.py --arch {target}',
        r"$env:Path = (Resolve-Path -LiteralPath '.\.venv\Scripts').Path + ';' + $env:Path",
    ]
    if repo == "limdex-market" and target == "x86":
        steps.append("python -I tools/build_curl_x86.py")
    steps.extend([
        "python -m pip install -r requirements.lock.txt",
        "python -m pip check",
        r".\build.bat",
        f'python tools/prepare_release.py --exe {r["executable"]} --arch {target}',
    ])
    lines = ["& {", "  $ErrorActionPreference = 'Stop'", "  $pathBefore = $env:Path",
             "  $folderBefore = Get-Location", "  try {"]
    for step in steps:
        lines.append("    " + step)
        if step.startswith(("python ", "git ", ".\\")):
            lines.append("    if ($LASTEXITCODE) { throw 'Build stopped. Check the error above.' }")
    lines.extend([r"    (Resolve-Path -LiteralPath '.\build\release').Path", "  } finally {",
                  "    $env:Path = $pathBefore", "    Set-Location -LiteralPath $folderBefore", "  }", "}"])
    return "\n".join(lines)


def downloads(package=None, helper=None):
    tabs, rows = [], []
    guide = next(g for g in GUIDES if g["id"] == "shortcuts")
    reference = {s["shortcuts"]: f"{document(guide)}#part-{i}"
                 for i, s in enumerate(guide["sections"], 1)}
    for p in PRODUCTS:
        r = RELEASES[p["repo"]]
        key, name = p["id"], escape(p["name"])
        short = name.removeprefix("Limdex ")
        is_catalog = key == "catalog"
        packaged = is_catalog and package is not None
        selector = ""
        if not is_catalog:
            selector = (architecture(key + "-architecture")
                        + '<p class="editions" data-x86-only>We tested x86 on 64-bit Windows (AMD64). '
                          '32-bit Windows and Windows on ARM remain unverified.</p>')
        tabs.append(f'<a id="get-{key}" role="tab" aria-controls="{key}" href="#{key}">{icon(key)}{short}</a>')
        source = f'{GITHUB}{p["repo"]}/tree/{r["commit"]}'
        build_steps = ""
        if is_catalog:
            setup = "docs-catalog.html"
            requirements = "Install the companion in Chrome"
            instructions = ('Extract the verified ZIP. In <code>chrome://extensions</code>, enable '
                            '<code>Developer mode</code> and choose <code>Load unpacked</code>. '
                            'Select the folder containing <code>manifest.json</code> and reload the catalog.')
            availability = f"{len(package) / 1000:.1f} KB ZIP" if packaged else "Source build"
        else:
            setup = "docs-install.html"
            requirements = "System requirements and setup"
            build_steps = (
                '<p>Use 64-bit Windows with Git and 64-bit Python 3.12. Open PowerShell in a new, empty folder. '
                f'Run one script to build {name} from the listed revision.</p>'
                '<div class="build-script">'
                + command(windows_build(p["repo"], "x64"), windows_build(p["repo"], "x86"), scrollable=True)
                + '</div><p>Open the <code>build\\release</code> folder printed in PowerShell. '
                'Verify it below before extracting. <a href="docs-source.html#part-4">Build guide</a></p>')
            instructions = ('To run the app, install WebView2 Evergreen and '
                            '<span data-x86="Microsoft Visual C++ v14 x86">Microsoft Visual C++ v14 x64</span>'
                            '<noscript> for 64-bit builds or Microsoft Visual C++ v14 x86 for 32-bit builds</noscript>. '
                            f'Extract the whole ZIP into <code>{r["folder"]}\\dist</code>. '
                            f'Open <code>{r["executable"]}</code> with <code>_internal</code> beside it. '
                            'The ZIP includes Python.')
            availability = "Source build"
        if packaged:
            action = f'<a class="button" download href="downloads/{r["filename"]}">{icon("download")} Download Chrome companion</a>'
            check = f'<p>Expected SHA-256</p><code class="digest">{r["sha256"]}</code>'
        else:
            platform = "Chrome" if is_catalog else "Windows"
            target = 'href="docs-source.html#part-3"' if is_catalog else 'href="docs-source.html#part-4" data-build'
            action = f'<a class="button" {target}>Build for {platform} {icon("arrow")}</a>'
            variant = f' data-x86="{r["filename_x86"]}.sha256"' if not is_catalog else ""
            other = "" if is_catalog else f'<noscript> or <code translate="no">{r["filename_x86"]}.sha256</code> for x86</noscript>'
            check = f'<p data-zip-check>For local builds, compare all 64 characters with <code translate="no"{variant}>{r["filename"]}.sha256</code>{other} from the same build.</p>'
        label = "Verify this ZIP" if packaged else "Verify your build"
        checksum = '(Get-FileHash -Algorithm SHA256 .\\{}).Hash'
        verify = command(checksum.format(r["filename"]), None if is_catalog else checksum.format(r["filename_x86"]))
        edition = ("""<p class="editions">Chrome and Firefox store editions are not listed yet.
          <span><a href="docs-catalog.html#part-6">Compare editions</a><a href="catalog-privacy.html">Store privacy</a></span></p>"""
                   if is_catalog else "")
        rows.append(f"""<section id="{key}" class="release" aria-labelledby="get-{key}" data-revision="{r['commit']}">
        <div class="release-overview">
          <div><h2>{name}</h2><p class="description">{escape(p['download'])}</p>
          {selector}{edition}
          <div class="actions">{action}<a class="text" href="{setup}">Setup guide</a></div>
          <p class="package-meta"><span data-release-info>{escape(p['platform'])} · v{r['version']} · {availability}</span> · <a href="docs-terms.html#part-1">Terms (13+)</a></p></div>
          {still(p["feature"], compact=True)}
        </div>
        <details><summary><span data-requirements>{requirements}</span> {icon('down')}</summary>
        {build_steps}
        <p>{instructions}</p></details>
        <details><summary>Keyboard shortcuts {icon('down')}</summary>
        {shortcut_list(key)}
        <a class="text" href="{reference[key]}">Open the shortcuts guide {icon('arrow')}</a></details>
        <details><summary>{label} {icon('down')}</summary>
        <p>Before extracting, run this in PowerShell from the ZIP folder.</p>
        {verify}
        {check}<p>Stop if the checksum differs. After extraction, match the commit in <code>BUILD.json</code> to this revision.</p>
        <code class="digest">{r['commit']}</code></details>
        <div class="release-links"><a class="text" href="docs-updates.html">Update or roll back</a>
        <a class="text" href="{source}" aria-label="Source for {name} {r['version']}">Source code {icon('out')}</a></div>
        </section>""")
    return page("downloads", "Download Limdex", "Get Limdex for Chrome and Windows and check your package.", f"""
    <div class="wrap downloads" id="access">
    <div class="download-heading"><h1>Download Limdex</h1>
    <a class="text" href="#extensions">Optional extensions {icon("down")}</a></div>
    <div class="download-tabs" role="tablist" aria-label="Choose a product">{''.join(tabs)}</div>
    {''.join(rows)}{optional_extensions(helper)}</div>""")


TOKENS = re.compile(r"`([^`]+)`|\[([^\]]+)\]\(([^)]+)\)")


def attribution_text(markdown):
    """Resolve the source notice's two Markdown links for the flat static archive."""
    return (markdown.strip().removeprefix("# ")
            .replace("[MIT License](../LICENSE)", "MIT License (LICENSE.txt)")
            .replace("[SIL Open Font License](../site/assets/OFL.txt)",
                     "SIL Open Font License (assets/OFL.txt)"))


def plain(value):
    return TOKENS.sub(lambda match: match[1] or match[2], value)


def inline(value):
    output, offset = [], 0
    for match in TOKENS.finditer(value):
        output.append(escape(value[offset:match.start()]))
        code, label, href = match.groups()
        if code:
            output.append(f'<code translate="no">{escape(code)}</code>')
        elif (re.fullmatch(re.escape(GITHUB) + r"limdex(?:-market|-trades|-catalog)?(?:/commits/main/)?", href)
              or re.fullmatch(r"[a-z-]+\.html(#[a-z0-9-]+)?", href)
              or href in POLICY_LINKS or href in NOTICES
              or href in {feature_path(slug) for slug in FEATURES}):
            suffix = " " + icon("out") if href.startswith("https://") else ""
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
            case "tools":
                out.append('<nav class="guide-tools" aria-label="Product guides">')
                for product in PRODUCTS:
                    key = product["id"]
                    name = escape(product["name"].removeprefix("Limdex "))
                    out.append(f'<a href="docs-{key}.html">{icon(key)}<strong>{name}</strong>'
                               f'<span>{escape(product["job"])}</span>{icon("arrow")}</a>')
                out.append("</nav>")
            case "steps" | "bullets":
                tag = "ol" if key == "steps" else "ul"
                items = "".join(f"<li>{inline(x)}</li>" for x in values)
                out.append(f"<{tag}>{items}</{tag}>")
            case "note":
                out.append(f'<div class="note">{inline(values)}</div>')
            case "architecture":
                out.append(architecture("windows-architecture"))
            case "commands" | "finish_build":
                for value in values:
                    alternative = value.replace("x64", "x86") if section.get("architecture") and "x64" in value else None
                    out.append(command(value, alternative))
            case "market_x86":
                out.append(f'<div data-x86-only hidden><p>{inline(values["instruction"])}</p>'
                           f'{command(values["command"])}</div>')
                out.append(f'<noscript><p>{inline(values["instruction"])}</p><pre><code>'
                           f'{escape(values["command"])}</code></pre></noscript>')
            case "shot":
                out.append(still(values))
            case "shortcuts":
                out.append(shortcut_list(values))
            case _:
                raise ValueError(key)
    return "".join(out)


def document(guide):
    if guide["id"] == "catalog-privacy":
        return "catalog-privacy.html"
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
                elif key == "tools":
                    words.extend(p["name"] + " " + p["job"] for p in PRODUCTS)
                elif key == "architecture":
                    words.append("Windows x64 64-bit x86 32-bit")
                elif key == "market_x86":
                    words.extend(plain(x) for x in value.values())
                elif key not in {"title", "shot"}:
                    words.extend(plain(x) for x in (value if isinstance(value, list) else [value]))
            index.append([document(guide) + "#" + anchor, guide["title"], section["title"], " ".join(words)])
        following = lookup[guide["next"]]
        effective = (f'<p class="package-meta">Effective {escape(guide["effective"])}</p>'
                     if guide.get("effective") else "")
        body = f"""
        <div class="wrap docs">
        <div class="sidebar">
        <label class="search-box">{icon('search')}<input type="search" name="q" aria-label="Search all guides"
        placeholder="Search guides…" aria-controls="results" aria-keyshortcuts="Control+k Meta+k"
        autocomplete="off" spellcheck="false" maxlength="100"><kbd aria-hidden="true">Ctrl K</kbd></label>
        <div id="count" role="status"></div>
        <nav aria-label="Search results" hidden id="results"></nav>
        <button id="browse" aria-expanded="false" aria-controls="guides">Browse guides {icon('down')}</button>
        <nav id="guides" aria-label="Guides">{''.join(nav)}</nav></div>
        <article>
        <div class="location"><a href="docs.html">Guides</a> / {escape(guide['group'])}</div>
        <h1>{escape(guide['title'])}</h1>{effective}<p class="lead">{inline(guide['intro'])}</p>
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


def asset_path(name):
    if name not in {"manrope.woff2", "OFL.txt", "mark.svg", "palette.css"} and not re.fullmatch(r"[a-z-]+\.webp", name):
        raise ValueError("Unexpected asset")
    path = ROOT / "assets" / name
    if path.resolve() != path or not path.is_file():
        raise ValueError("Missing or redirected asset")
    return path


def copy_static(source, destination):
    # Windows checkouts may use CRLF. Preserve all other bytes, including final whitespace.
    if source.name in {"LICENSE", "OFL.txt", "mark.svg", "palette.css"}:
        destination.write_bytes(source.read_bytes().replace(b"\r\n", b"\n"))
    else:
        shutil.copyfile(source, destination)


def build(catalog_zip=None, adurite_zip=None):
    validate_content()
    package = catalog_package(catalog_zip)
    helper = None
    if adurite_zip is not None:
        if adurite_zip.name != "adurite-helper.zip":
            raise ValueError("Select the reviewed Adurite Helper ZIP")
        record = RELEASES["limdex-market"]
        helper = verified_extension(adurite_zip, "Adurite Helper", record["helper_commit"], record["helper_sha256"])
    files = {"index.html": home(), "downloads.html": downloads(package, helper), "_headers": HEADERS, **docs()}
    files["extensions.html"] = extensions()
    notice = ROOT.parent / "docs" / "attribution.md"
    files["ATTRIBUTION.txt"] = attribution_text(notice.read_text(encoding="utf8"))
    for slug in FEATURES:
        files[feature_path(slug)] = feature_page(slug)
    for product_info in PRODUCTS:
        files[product_info["id"] + ".html"] = product(product_info)
    # Inline the font for direct file opening without a cross-origin font fetch.
    font = b64encode(asset_path("manrope.woff2").read_bytes()).decode("ascii")
    css = (ROOT / "style.css").read_text(encoding="utf8")
    files["style.css"] = css.replace("assets/manrope.woff2", "data:font/woff2;base64," + font)
    for name in ("theme.js", "main.js"):
        files[name] = (ROOT / name).read_text(encoding="utf8")
    sources = "\n".join(files.values())
    assets = set(re.findall(r'(?:href|src|srcset)="(?:\.\./\.\./)?assets/([a-z0-9.-]+)"', sources)) | {"OFL.txt"}
    # Stage before replacing generated output. Never follow a redirected dist folder.
    if OUTPUT.is_symlink() or OUTPUT.is_junction():
        raise ValueError("Refusing to replace linked output")
    with TemporaryDirectory(dir=OUTPUT.parent) as temp:
        stage = Path(temp) / "site"
        (stage / "assets").mkdir(parents=True)
        for filename, data in (("rolimons-extension.zip", package), ("adurite-helper.zip", helper)):
            if data is not None:
                folder = stage / "downloads"
                folder.mkdir(exist_ok=True)
                (folder / filename).write_bytes(data)
        copy_static(ROOT.parent / "LICENSE", stage / "LICENSE.txt")
        for asset in sorted(assets):
            copy_static(asset_path(asset), stage / "assets" / asset)
        for name, content in files.items():
            (stage / name).parent.mkdir(parents=True, exist_ok=True)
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
    parser.add_argument("--adurite-zip", type=Path, help="Include the reviewed Adurite Helper package")
    args = parser.parse_args()
    build(args.catalog_zip, args.adurite_zip)
