"""Build the product and documentation sites with Python's standard library."""
from base64 import b64encode
import argparse
from copy import deepcopy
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
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; media-src 'self'; font-src data:; "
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
    r"\{(market|trades|catalog|helper)_commit\}",
    lambda match: (RELEASES["limdex-market"]["helper_commit"] if match[1] == "helper"
                   else RELEASES["limdex-" + match[1]]["commit"]),
    (ROOT / "guides.json").read_text(encoding="utf8"),
))
FEATURES = json.loads((ROOT / "features.json").read_text(encoding="utf8"))
FEATURE_FOLDERS = {"rolimons": "market", "trade-bot": "trades"}
GLYPHS = {
    "send": "M3 5l18-2-8 18-3-8-7-8Zm7 8 11-10M4 14H2m5 4H3m7 3H6",
    "poster": "M3 10v4a1 1 0 0 0 1 1h3l11 4V5L7 9H4a1 1 0 0 0-1 1Zm4-1v6l2 5h4l-2-4m10-6v4",
    "alert": "M5 11V9a7 7 0 1 1 14 0v2c0 3 2 4 2 6H3c0-2 2-3 2-6Zm5 9a2 2 0 0 0 4 0",
    "trade-bot": "M3 8h18l-5-5M21 16H3l5 5",
    "rolimons": "M3 19V9m6 10V5m6 14v-6m6 6V3",
    "catalog": "M3 4h7v7H3zM14 4h7v7h-7zM3 15h7v6H3zM14 15h7v6h-7z",
    "arrow": "M4 12h16m-7-7 7 7-7 7",
    "out": "M5 19 19 5M6 5h13v13",
    "down": "m6 9 6 6 6-6",
    "download": "M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4",
    "moon": "M21 14A9 9 0 0 1 10 3a9 9 0 1 0 11 11Z",
    "sun": "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 1v2m0 18v2M1 12h2m18 0h2M4 4l1 1m14 14 1 1M4 20l1-1M19 5l1-1",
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
                feature["label"] not in labels[owner] or
                not isinstance(feature["guide"], int) or not 1 <= feature["guide"] <= guides[owner]):
            raise ValueError("Invalid feature page")
    for repo, release in RELEASES.items():
        if (not re.fullmatch(r"[0-9a-f]{40}", release["commit"]) or
                not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", release["version"])):
            raise ValueError("Invalid release revision or version")
        if "windows_commit" in release and not re.fullmatch(r"[0-9a-f]{40}", release["windows_commit"]):
            raise ValueError("Invalid Windows build revision")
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
    setup = "".join(
        f'<a href="downloads.html#{p["id"]}">{icon(p["id"])}<span>{escape(p["name"])}'
        f'<small>{"Chrome extension" if p["id"] == "catalog" else "Windows setup"}</small></span>'
        f'{icon("arrow")}</a>' for p in PRODUCTS
    )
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
<meta name="theme-color" content="">
<meta name="referrer" content="no-referrer">
<link rel="icon" href="assets/mark.svg" type="image/svg+xml">
<link rel="stylesheet" href="assets/palette.css">
<link rel="stylesheet" href="style.css">
<script src="theme.js"></script>
{index}
<script src="main.js" defer></script>
</head>
<body>
<a href="#main" class="skip">Skip to content</a>
<header><div class="wrap bar">
<a class="brand" href="index.html" translate="no"><img src="assets/mark.svg" width="34" height="34" alt="">Limdex</a>
<button id="mobile" aria-expanded="false" aria-controls="navigation" aria-label="Main menu">{icon('menu')}{icon('close')}</button>
<nav id="navigation" aria-label="Main">
<details class="products-menu"><summary>Products {icon("down")}</summary>
<div class="flyout">{''.join(nav[:4])}</div></details>{nav[4]}
<a href="{GITHUB}limdex">GitHub {icon("out")}</a></nav>
<button id="theme" aria-label="Switch color theme">{icon('moon')}{icon('sun')}</button>
<div class="quick-setup"><a class="button" href="{destination}"{active}>Get Limdex {icon("down")}</a>
<div class="flyout" id="setup-panel" hidden>{setup}</div></div>
</div></header>
<main id="main" tabindex="-1">{body}</main>
<footer><div class="wrap">
<p><a class="brand" href="index.html" translate="no"><img src="assets/mark.svg" width="24" height="24" alt="">Limdex</a>Independent tools for Roblox traders aged 13+.<br>Unaffiliated with Roblox or Rolimon’s.</p>
<nav aria-label="Support and source"><a href="docs-privacy-policy.html">Privacy</a>
<a href="docs-terms.html">Terms</a>
<a href="docs-troubleshooting.html">Troubleshooting</a>
<a href="mailto:support@limdex.app">Support</a>
<a href="docs.html#part-4">Licenses</a>
<a href="docs-source.html">Source &amp; builds</a>
<a href="{GITHUB}limdex">GitHub {icon('out')}</a></nav></div></footer>
<dialog id="viewer" aria-label="Product screenshot">
<div class="viewer-bar"><strong id="view-label"></strong><span class="viewer-cue" hidden>Pan to explore</span>
<button id="close" aria-label="Close screenshot" autofocus>{icon('close')}</button></div>
<div class="canvas" tabindex="0" role="region" aria-label="Screenshot"></div>
</dialog>
</body></html>"""
    if parent:
        # Shared templates use site-root paths. Keep fragment links on the current
        # page and preserve the install prefix on both HTTPS and file://.
        html = re.sub(r'((?:href|src|srcset|data-light-href)=")(?!#|https:|mailto:)', r'\g<1>../../', html)
    return html


def still(stem, *, first=False, caption_override=None):
    if stem == "popup":
        return '<img class="native-popup" src="assets/popup.webp" data-light-href="assets/popup-light.webp" data-theme-image="popup" width="320" height="348" alt="Chrome companion export showing five IDs, Copy, Download and Stage">'
    if stem == "store-export":
        return '<img class="native-popup" src="assets/store-export.webp" data-light-href="assets/store-export-light.webp" data-theme-image="store-export" width="320" height="390" alt="Store edition export showing five IDs, Copy, Download and Turn off">'
    if stem not in IMAGES:
        raise ValueError(f"Unknown screenshot: {stem}")
    data = IMAGES[stem]
    w, h = data["full"]
    description = data["caption"]
    if stem == "trades-inventory":
        description = "Send / Inventory \u00b7 " + description
    if caption_override and not description.startswith(caption_override):
        head, separator, tail = description.partition(" \u00b7 ")
        if separator and caption_override.endswith(head):
            description = caption_override + " \u00b7 " + tail
        else:
            description = caption_override + " \u00b7 " + description
    caption = escape(description)
    title = {
        "review": "Unsent offer",
        "trades-inventory": "3 offers staged · 0 sent",
        "ad-poster": "2 ads · Poster stopped",
        "market-wanted": "Wanted · 50% extra",
    }[stem]
    priority = 'fetchpriority="high"' if first else 'loading="lazy"'
    return f"""<figure><a class="shot {stem}" href="assets/{stem}.webp" data-light-href="assets/{stem}-light.webp"
    aria-label="Enlarge screenshot. {caption}" data-description="{caption}" data-title="{escape(title)}">
    <span class="image"><img width="{w}" height="{h}" src="assets/{stem}.webp"
    alt="" {priority}></span></a></figure>"""


DISCORD_GUIDES = {"trade-bot": "docs-trade-bot.html#part-7", "rolimons": "docs-rolimons.html#part-6"}


# Five verified companion matches. Percentages are shown to two decimal places.
# Each filter is demonstrated independently against the same sample.
CATALOG_SAMPLE = (
    ('8-Bit Royal Crown', 755, 126648, 251522, 4.38, -4.76),
    ('Verdant Crown', 628, 564707, 1203707, 0.44, -13.36),
    ('Gold Clockwork Headphones', 572, 130876, 262687, 4.51, -14.29),
    ('Flaming Pink Horned Helmet', 312, 167012, 388226, 0.55, -1.67),
    ('Perfectly Legitimate Business Hat', 309, 401503, 648612, 2.76, -23.37),
)


def catalog_preview():
    filters = ("Sellers", "Owners", "Total Copies", "Hoarded %", "Upmark %")
    options = "".join(f'<li>{name}</li>' for name in filters)
    results = "".join(
        f'<li data-metrics="{",".join(map(str, metrics))}"><span>{escape(name)}</span>'
        f'<i aria-hidden="true"></i><b>{metrics[0]:,}</b><span class="match"></span></li>'
        for name, *metrics in CATALOG_SAMPLE
    )
    return f"""<figure class="catalog-preview">
      <div class="catalog-flow">
        <div class="sample-heading"><strong>Custom filters</strong><span aria-live="polite" id="matches-count"></span></div>
        <ul class="filter-list">{options}</ul>
        <label class="threshold" hidden><span>Min sellers</span><input type="range"><b></b></label>
        <noscript>Sellers</noscript>
        <ul class="matches">{results}</ul>
      </div>
    </figure>"""


# Each product leads with its primary action. All motion has a still alternative.
WALKS = {
    "trade-bot": [
        ("trade-send", "Send bulk offers", "Prepare a batch, match owners and follow the send report."),
        ("trade-down", "Downgrades", "Find combinations of smaller items for one limited."),
        ("trade-up", "Upgrades", "Combine items for a higher-value limited."),
        ("trade-custom", "Custom trades", "Choose both sides and add the offer to your queue."),
        ("trade-inventory", "Protect copies", "Keep specific copies out of your offers."),
    ],
    "rolimons": [
        ("market-post", "Ad Poster", "Create and post ads on Rolimon’s and RoUtility."),
        ("market-alert", "Trade Alerts", "Get notified when an ad matches your filters."),
        ("market-deals", "Adurite Deals", "Watch selected listings for price matches."),
        ("market-discord", "Discord Sender", "Schedule messages and files for a channel."),
    ],
    "catalog": [
        ("catalog-filters", "Custom Filters", "Rolimon’s Custom Filters with 300 minimum sellers and 100,000 minimum owners. Five limiteds match."),
        ("catalog-trades", "Copy IDs for Trades", "Use matching items in the trade generator."),
        ("catalog-market", "Stage for Market", "Load your selection in Adurite Deals with the Windows helper."),
    ],
}


def picture(stem, description, *, primary=False):
    if stem == "market-discord":
        w, h = 1060, 400
    elif stem.startswith("market-") or stem in {"catalog-market", "catalog-filters"}:
        w, h = 1264, 821
    else:
        w, h = 1424, 861
    loading = 'fetchpriority="high"' if primary else 'loading="lazy"'
    return (f'<img src="assets/{stem}-dark.webp" data-light-href="assets/{stem}-light.webp" '
            f'data-theme-image="{stem}" width="{w}" height="{h}" alt="{escape(description)}" {loading}>')


def walkthrough(entry, primary=False):
    stem, title, description = entry
    return f"""<figure class="walk" data-dark-src="assets/{stem}-dark.webm" data-light-src="assets/{stem}-light.webm">
      {picture(stem, description, primary=primary)}
      <video muted loop playsinline preload="none" aria-hidden="true" disablepictureinpicture></video>
    </figure>"""


def home():
    jumps, scenes, final = [], [], []
    aliases = (("trades-inventory", "review"), ("ad-poster", "market-wanted"), ("popup",))
    for number, p in enumerate(PRODUCTS):
        key = p["id"]
        short = escape(p["name"].removeprefix("Limdex "))
        platform = "Chrome extension" if key == "catalog" else "Windows"
        jumps.append(f"""<a class="jump" href="#show-{key}">{icon(key)}
          <span><strong>{short}</strong><small>{escape(p["job"])}</small></span>{icon("down")}</a>""")
        stem, title, description = WALKS[key][0]
        visual = picture(stem, description, primary=not number)
        if key == "catalog":
            visual = f'<div id="catalog-results">{visual}</div>'
        fragments = "".join(f'<span id="screen-{a}"></span>' for a in aliases[number])
        extras = ""
        if key == "catalog":
            extras = f'<a class="text" href="catalog.html#catalog-results">Try filters {icon("arrow")}</a>'
        scenes.append(f"""<section class="scene" id="show-{key}" tabindex="-1" aria-labelledby="label-{key}">
          {fragments}<div class="scene-body">
            <div class="scene-heading"><h2 id="label-{key}">{escape(p["name"])}</h2><span>{platform}</span></div>
            <p class="scene-note">{escape(p["job"])}</p><div class="scene-window">{visual}</div>
            <div class="actions"><a class="button" href="downloads.html#{key}">Get {short}</a>
            <a class="text" id="pick-{key}" href="{key}.html">Explore {short} {icon("arrow")}</a>{extras}</div>
          </div></section>""")
        final.append(f"""<a href="downloads.html#{key}">{icon(key)}
          <span>Get {short}<small>{platform}</small></span>{icon("arrow")}</a>""")
    # One field of fine curves, reused for the pointer reveal.
    paths = "".join(f'<path d="M-120 {430+i*13} C430 {990-i*8} 850 {-180+i*7} 1650 {170+i*20} S2030 {460-i*6} 2330 {350+i*13}"/>' for i in range(36))
    field = f"""<div class="wave-field" aria-hidden="true">
      <svg viewBox="0 0 2000 960" preserveAspectRatio="none"><g id="waves">{paths}</g></svg>
      <svg viewBox="0 0 2000 960" preserveAspectRatio="none" class="wave-light"><use href="#waves"/></svg>
    </div>"""
    legacy = '<noscript><p><a id="by-value" href="trade-bot.html#by-value">Value comparison</a> <a id="by-rap" href="trade-bot.html#by-rap">Recent average price comparison</a></p></noscript>'
    return page("index", "Roblox Trading Tools", "Generate and send trades in bulk, post trade ads automatically, or add filters to Rolimon’s.", f"""
    {field}<div class="wrap flight" id="tools">
      <div class="flight-index"><h1>Roblox trading tools</h1><p>Free and open source.</p>
        <nav aria-label="Explore products">{"".join(jumps)}</nav>
        <a class="scroll-cue" href="#show-rolimons">{icon("down")} Scroll to explore</a>
      </div><div class="scenes">{"".join(scenes)}</div>
    </div>
    <section class="wrap finish" id="get-tools"><h2>Get Limdex</h2><div>{"".join(final)}</div></section>{legacy}""")


def feature_path(slug):
    folder = FEATURE_FOLDERS[FEATURES[slug]["product"]]
    return f"{folder}/{slug}/index.html"


def feature_links(product, current=None):
    links = []
    for slug, f in FEATURES.items():
        if f["product"] == product and current != slug:
            links.append(f'<a href="{feature_path(slug)}">{escape(f["label"])}</a>')
    if product in DISCORD_GUIDES:
        links.append(f'<a href="{DISCORD_GUIDES[product]}">Discord alerts</a>')
    return "".join(links)


def feature_page(slug):
    f = FEATURES[slug]
    key = f["product"]
    product = next(p["name"] for p in PRODUCTS if p["id"] == key)
    short = product.removeprefix("Limdex ")
    notes = "".join(f'<div><dt>{escape(title)}</dt><dd{' id="public-only"' if slug == "adurite-deals" and title == "Check a copy’s history" else ""}>{inline(body)}</dd></div>'
                    for title, body in f["notes"])
    examples = {
        "upgrade-finder": ("Example value", [("Offer", "8,000 + 4,500 = 12,500"), ("Request", "12,000 exceeds each offered item")]),
        "downgrade-finder": ("Example comparison", [("Value", "12,000 \u2192 12,500"), ("Recent average price", "10,280 \u2192 10,955")]),
        "ad-poster": ("Draft values: offer \u2192 request", [("Draft 1", "12,500 \u2192 12,000"), ("Draft 2", "42,000 \u2192 41,000")]),
        "trade-alerts": ("Example maximum", [("Wanted value", "8,000"), ("50% extra", "4,000"), ("Total limit", "12,000")]),
        "adurite-deals": ("Illustrative price limit", [("Rate", "$3 per 1,000 value"), ("Value", "12,000"), ("Maximum price", "$36")]),
    }
    example_title, example_rows = examples[slug]
    values = "".join(f'<div><dt>{escape(label)}</dt><dd>{escape(value)}</dd></div>' for label, value in example_rows)
    calculation = f'<section class="feature-example" id="amount"><h2>{escape(example_title)}</h2><dl>{values}</dl></section>'
    eligibility = '<p>Adurite Deals is <a href="docs-terms.html#part-1">for adults only</a>.</p>' if slug == "adurite-deals" else ""
    alerts = slug == "trade-alerts"
    poster = slug == "ad-poster"
    return page(slug, f'{f["title"]} · {product}', f["description"], f"""
    <div class="wrap feature-page{' feature-alerts' if alerts else ''}">
    <div class="feature-lead">
      <div class="intro">
        <h1>{escape(f["title"])}</h1><p>{inline(f["description"])}</p>{eligibility}
        <p class="product-name"><a href="{key}.html">{icon(key)} {escape(product)}</a> <span>Windows</span></p>
        <div class="actions">
          <a class="button" href="downloads.html#{key}">Build {escape(short)} from source</a>
          <a class="text" href="docs-{key}.html#part-{f["guide"]}">{escape(f["label"])} guide {icon("arrow")}</a>
        </div>
        {calculation if alerts else ""}
      </div>
      {still("market-wanted", first=True, caption_override="Trade Alerts \u00b7 Wanted") if alerts else f'<div id="amount">{still("ad-poster", first=True)}</div>' if poster else calculation}
    </div>
    <dl class="workflow">{notes}</dl>
    <nav class="related" aria-label="Related features"><strong>More in {escape(short)}</strong>
      {feature_links(key, slug)}</nav>
    </div>""", parent=key)


def extensions():
    return page("extensions", "Optional browser extensions",
                "Compare the optional Chrome extensions, their permissions and how to remove them.", f"""
    <div class="wrap extension-hub">
      <div class="feature-lead">
        <div class="intro"><h1>Browser extensions</h1>
          <p>Use Catalog on its own. On Windows, Market can also detect three optional Chrome extensions. Adurite Deals and Adurite Helper are <a href="docs-terms.html#part-1">for adults only</a>.</p>
          <div class="actions"><a class="text" href="docs.html#market-connections">Check connections in Market {icon("arrow")}</a></div>
        </div>
      </div>
      <section id="catalog" class="extension-choice">
        <div><h2>Catalog</h2><p class="package-meta">Desktop Chrome companion</p></div>
        <div><p>Add filters to Rolimon’s. Copy matching IDs for <a href="docs-trade-bot.html#catalog-ids">Trades</a> or stage them for Market with the Windows helper. Get the Chrome companion ZIP or build it from source. Chrome and Firefox store editions are available only as local test builds.</p>
        <p><a href="docs-catalog.html#part-6">Compare editions</a> · <a href="catalog-privacy.html">Store privacy</a></p>
        <div class="actions"><a class="button" href="downloads.html#catalog">Chrome companion downloads</a>
          <a class="text" href="docs-catalog.html#part-1">Install in Chrome</a>
          <a class="text" href="docs-catalog.html#part-3">Connect to Market</a></div></div>
      </section>
      <section id="adurite-helper" class="extension-choice">
        <div><h2>Adurite Helper</h2><p class="package-meta">Chrome with Market</p></div>
        <div><p>Highlight the matching listing from a <a href="{feature_path('adurite-deals')}">deal alert</a>. It never places an order.</p>
        <div class="actions"><a class="button" href="docs-rolimons.html#part-5">Adurite Helper setup</a></div></div>
      </section>
      <section id="credential-sync" class="extension-choice">
        <div><h2>Credential Sync</h2><p class="package-meta">Chrome with Trades and Market on Windows</p></div>
        <div><p>Shares selected sessions. Keep sync off. Credential Sync 1.2.2 with apps 0.2.2 or later protects stored sessions; older copies may be unencrypted.</p>
        <div class="actions"><a class="button" href="{GITHUB}limdex-trades/tree/{RELEASES["limdex-trades"]["commit"]}/extension">Extension source</a>
          <a class="text" href="docs-privacy.html#part-2">Review permissions</a></div></div>
      </section>
      <div class="support-links"><a href="docs-privacy.html#part-1">What extensions share</a>
      <a href="docs-privacy.html#part-4">Remove an extension</a></div>
    </div>""")


def product(p):
    key, name = p["id"], p["name"]
    routes = {f["label"]: feature_path(slug) for slug, f in FEATURES.items() if f["product"] == key}
    routes.update({"Review": "docs-trade-bot.html#part-2", "Send": "docs-trade-bot.html#part-4",
                   "Discord Sender": "docs-rolimons.html#part-7",
                   "Copy IDs for Trades": "docs-trade-bot.html#catalog-ids", "Stage for Market": "docs-catalog.html#part-3",
                   "Deals & profiles": "docs-catalog.html#part-7",
                   "Drop Detection": "docs-catalog.html#drop-detection"})
    features = ""
    for label, benefit in p["features"]:
        title = escape(label)
        dt_id = {("rolimons", "Trade Alerts"): "trade-alerts", ("rolimons", "Adurite Deals"): "deals",
                 ("catalog", "Drop Detection"): "drop-settings"}.get((key, label))
        dt = f' id="{dt_id}"' if dt_id else ""
        if label in routes:
            link_id = (' id="scraper"' if key == "rolimons" and label == "Adurite Deals" else
                       ' id="prepared-matches"' if key == "trade-bot" and label == "Send" else "")
            title = f'<a{link_id} href="{routes[label]}">{title} {icon("arrow")}</a>'
        description = inline(benefit)
        if key == "trade-bot" and label == "Review":
            description = description.replace('<a href=', '<a id="owned-copies" href=', 1)
        features += f'<div><dt{dt}>{title}</dt><dd>{description}</dd></div>'
    anchor = {"trade-bot": "review", "rolimons": "ad-poster", "catalog": "filters"}[key]
    guide_target = "#part-1" if key == "rolimons" else ""
    platform = "Desktop Chrome" if key == "catalog" else "64-bit Windows"
    intro = f'''<div class="intro"><h1><span class="product-label">{escape(name)}<span>{platform}</span></span>{escape(p["headline"])}</h1>
    <p>{inline(p["summary"])}</p>
    <div class="actions"><a class="button" href="downloads.html#{key}">Get {escape(name.removeprefix("Limdex "))}</a>
    <a class="text" href="docs-{key}.html{guide_target}" aria-label="{escape(name)} guide">Guide {icon("arrow")}</a></div></div>'''
    lead, *rest = WALKS[key]
    links = "".join(f'<a href="#{stem}">{title}</a>' for stem, title, _ in rest)
    chapters = ""
    for entry in rest:
        stem, title, description = entry
        aliases = ""
        if stem == "trade-down":
            aliases = '<span id="by-value" class="legacy-anchor"></span><span id="by-rap" class="legacy-anchor"></span>'
        chapters += f"""<section class="chapter" id="{stem}">{aliases}
          <div><h2>{title}</h2><p>{description}</p></div>{walkthrough(entry)}</section>"""
    if key == "catalog":
        chapters += f'<section class="chapter" id="catalog-results"><div id="popup"><h2>Try the filters</h2></div><div class="scene-window">{catalog_preview()}</div></section>'
    body = f"""<section class="chapter opening" id="{anchor}">
      <div>{intro}<nav aria-label="Walkthroughs" class="walk-links">{links}</nav></div>
      {walkthrough(lead, primary=True)}</section>
      {chapters}<dl class="product-features">{features}</dl>"""
    return page(key, name, p["headline"] + ". " + p["summary"], f'<div class="wrap product">{body}</div>')


def architecture(group):
    return f"""<fieldset class="architecture">
    <legend>App build for 64-bit Windows</legend>
    <label><input type="radio" name="{group}" value="x64" checked>64-bit (x64)</label>
    <label><input type="radio" name="{group}" value="x86">32-bit (x86)</label>
    <p data-x86-only hidden>32-bit apps need the x86 runtime.</p><noscript><p>32-bit apps need the x86 runtime.</p></noscript>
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
    return f"""<details class="helpers">
    <summary id="extensions-heading">Optional Chrome extensions {icon("down")}</summary>
    <p id="extensions">Adurite Deals and Adurite Helper are <a href="docs-terms.html#part-1">for adults only</a>.</p>
    <div class="actions"><a class="text" href="extensions.html">Compare extensions</a>
    <a class="text" href="docs.html#market-connections">Check connections in Market</a></div>
    <div class="helper">
      <div><h3>Catalog</h3><p class="package-meta">Works on its own</p></div>
      <div><p>Add filters to Rolimon’s. Copy IDs for Trades or stage them for Market.</p>
      <div class="actions"><a class="text" href="#catalog" data-catalog-link>Get Catalog {icon("arrow")}</a>
      <a class="text" href="docs-catalog.html#part-3">Connect to Market</a></div></div>
    </div>
    <div id="adurite-helper" class="helper">
      <div><h3>Adurite Helper</h3><p class="package-meta">For Market</p></div>
      <div><p>Highlight the item and price from a deal alert.</p>
      <div class="actions">{download}<a class="text" href="docs-rolimons.html#part-5">Adurite Helper setup</a>
      <a class="text" href="{helper_url}">Source code {icon("out")}</a></div>{verify}</div>
    </div>
    <div id="credential-sync" class="helper">
      <div><h3>Credential Sync</h3><p class="package-meta">For Trades and Market</p></div>
      <div><p>Shares selected sessions. Keep sync off. Credential Sync 1.2.2 with apps 0.2.2 or later protects stored sessions; older copies may be unencrypted.</p>
      <div class="actions"><a class="text" href="docs-privacy.html#part-2">Review permissions</a>
      <a class="text" href="{sync_url}">Extension source {icon("out")}</a></div></div>
    </div></details>"""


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
                        + '<p class="editions" data-x86-only>Use the 32-bit app on 64-bit Windows. '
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
            setup = f"docs-install.html?product={key}"
            requirements = "Windows requirements and build steps"
            build_steps = (
                '<p class="build-context">Build on 64-bit Windows with Git and 64-bit Python 3.12. Builds are unsigned.</p>'
                '<p>Open PowerShell in an empty folder and run this script.</p>'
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
            target = 'href="docs-source.html#part-3"' if is_catalog else f'href="#build-{key}" data-build'
            label_text = 'Build for Chrome' if is_catalog else '<span data-build-label>Show Windows build steps</span>'
            action = f'<a class="button" {target}>{label_text} {icon("arrow")}</a>'
            if not is_catalog:
                action += f'<a class="button build-close" href="#{key}">Hide Windows build steps {icon("arrow")}</a>'
            variant = f' data-x86="{r["filename_x86"]}.sha256"' if not is_catalog else ""
            other = "" if is_catalog else f'<noscript> or <code translate="no">{r["filename_x86"]}.sha256</code> for x86</noscript>'
            check = f'<p data-zip-check>For local builds, compare all 64 characters with <code translate="no"{variant}>{r["filename"]}.sha256</code>{other} from the same build.</p>'
        label = "Verify this ZIP" if packaged or not is_catalog else "Verify your build"
        checksum = '(Get-FileHash -Algorithm SHA256 .\\{}).Hash'
        verify = command(checksum.format(r["filename"]), None if is_catalog else checksum.format(r["filename_x86"]))
        edition = ("""<p class="editions">Chrome and Firefox store editions are for local testing only.
          <span><a href="docs-source.html#part-3">Build test editions</a><a href="docs-catalog.html#part-6">Compare editions</a><a href="catalog-privacy.html">Store privacy</a></span></p>"""
                   if is_catalog else "")
        if is_catalog:
            requirements_block = f"""<details id="build-details-{key}"><summary><span data-requirements>{requirements}</span> {icon('down')}</summary>
            <p>{instructions}</p></details>"""
        else:
            requirements_block = f"""<div id="build-{key}" class="build-panel" role="region" aria-labelledby="build-heading-{key}">
            <h3 id="build-heading-{key}" data-build-heading data-requirements tabindex="-1">{requirements}</h3>
            {build_steps}<p>{instructions}</p></div>"""
        verify_block = f"""<details><summary>{label} {icon('down')}</summary>
        <p>Before extracting, run this in PowerShell from the ZIP folder.</p>
        {verify}
        {check}<p>Stop if the checksum differs. After extraction, match the commit in <code>BUILD.json</code> to this revision.</p>
        <code class="digest">{r['commit']}</code></details>"""
        shortcut = f'<a class="text shortcuts-link" href="{reference[key]}">Keyboard shortcuts {icon("arrow")}</a>'
        setup_label = "Catalog setup guide" if is_catalog else f"Verify and install {short}"
        detail_blocks = (verify_block + requirements_block + shortcut if is_catalog else requirements_block + shortcut + verify_block)
        description = p['download'] if is_catalog else "Build on 64-bit Windows with Git and 64-bit Python 3.12. Builds are unsigned."
        windows_revision = "" if is_catalog else f' data-windows-revision="{r.get("windows_commit", r["commit"])}"'
        rows.append(f"""<section id="{key}" class="release" aria-labelledby="get-{key}" data-revision="{r['commit']}"{windows_revision}>
        <div class="release-overview">
          <div><h2>{name}</h2><p class="description"{' data-build-overview' if not is_catalog else ''}>{escape(description)}</p>
          {selector}{edition}
          <div class="actions">{action}<a class="text" href="{setup}">{setup_label}</a></div>
          <p class="package-meta"><span data-release-info>{escape(p['platform'])} · v{r['version']} · {availability}</span> · <a href="docs-terms.html#part-1">Terms (13+)</a></p></div>
        </div>
        {detail_blocks}
        <div class="release-links"><a class="text" href="docs-updates.html">Update or roll back</a>
        <a class="text" href="{source}" aria-label="Source for {name} {r['version']}">Source code {icon('out')}</a></div>
        </section>""")
    return page("downloads", "Build or download Limdex", "Get Limdex for Chrome and Windows and check your package.", f"""
    <div class="wrap downloads" id="access">
    <div class="download-heading"><h1>Choose a Limdex build</h1>
    <a class="text" href="#extensions" data-extensions-link>Optional extensions {icon("down")}</a></div>
    <p class="phone-handoff download-handoff">Open this page on your computer for setup.</p>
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
            case "title" | "install_products":
                continue
            case "paragraphs":
                out.extend(f"<p>{inline(x)}</p>" for x in values)
            case "catalog_ids":
                out.append('<h3 id="catalog-ids" tabindex="-1">Use IDs from Catalog</h3>')
                out.extend(f'<p>{inline(text)}</p>' for text in values)
            case "drop_detection":
                out.append('<h3 id="drop-detection" tabindex="-1">Drop Detection</h3>')
                out.extend(f'<p>{inline(text)}</p>' for text in values)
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
                products = section.get("install_products", {})
                items = ""
                for i, text in enumerate(values):
                    product_id = products.get(str(i))
                    variant = f' data-install-product="{escape(product_id)}"' if product_id else ""
                    items += f'<li{variant}>{inline(text)}</li>'
                out.append(f"<{tag}>{items}</{tag}>")
            case "details":
                anchor = f' id="{escape(values["id"])}"' if values.get("id") else ""
                content = "".join(f"<p{anchor if index == 0 else ''}>{inline(text)}</p>"
                                  for index, text in enumerate(values["paragraphs"]))
                out.append(f'<details><summary>{escape(values["summary"])} {icon("down")}</summary>{content}</details>')
            case "note":
                out.append(f'<div class="note">{inline(values)}</div>')
            case "architecture":
                out.append(architecture("windows-architecture"))
            case "install_next_actions":
                out.append('<p data-install-generic>Continue with <a href="docs-trade-bot.html#part-1">your first proposal</a> or <a href="docs-rolimons.html#part-1">an ad draft</a>. Review <a href="docs-privacy.html">local data and permissions</a> before using the apps.</p>'
                           '<p data-install-next-product="trade-bot" hidden>Continue with <a href="docs-trade-bot.html#part-1">your first proposal</a>. Review <a href="docs-privacy.html">local data and permissions</a> before using the app.</p>'
                           '<p data-install-next-product="rolimons" hidden>Continue with <a href="docs-rolimons.html#part-1">your first ad draft</a>. Review <a href="docs-privacy.html">local data and permissions</a> before using the app.</p>')
            case "build_choices":
                out.append('<p>Build from source: <a data-install-product="trade-bot" href="downloads.html#build-trade-bot">Trades</a>'
                           '<span data-install-separator> or </span><a data-install-product="rolimons" href="downloads.html#build-rolimons">Market</a>.</p>')
            case "command_labels":
                continue
            case "commands" | "finish_build":
                for index, value in enumerate(values):
                    labels = section.get("command_labels", []) if key == "commands" else []
                    product = ("trade-bot", "rolimons")[index] if section.get("build_choices") and index < 2 else None
                    if product: out.append(f'<div data-install-product="{product}">')
                    if index < len(labels): out.append(f'<p class="command-label">{escape(labels[index])}</p>')
                    alternative = value.replace("x64", "x86") if section.get("architecture") and "x64" in value else None
                    out.append(command(value, alternative))
                    if product: out.append('</div>')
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


def docs(helper=None):
    guides = deepcopy(GUIDES)
    market = next(guide for guide in guides if guide["id"] == "rolimons")
    market["sections"][4]["steps"][1] = (
        "Get the Helper ZIP from [Downloads](downloads.html#adurite-helper), compare its SHA-256 with the listed digest and extract it. You can also build it using the commands below."
        if helper is not None else
        "Run the commands below in a new folder to build the Helper ZIP from the pinned clean Market revision. Extract `build\\adurite-helper.zip` to a permanent folder."
    )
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
            words = []
            for key, value in section.items():
                if key == "shortcuts":
                    words.extend(combo + " " + plain(action) for combo, action in SHORTCUTS[value])
                elif key in {"install_products", "install_next_actions"}:
                    continue
                elif key == "build_choices":
                    words.append("build source trades market")
                elif key == "tools":
                    words.extend(p["name"] + " " + p["job"] for p in PRODUCTS)
                elif key == "architecture":
                    words.append("Windows x64 64-bit x86 32-bit")
                elif key == "market_x86":
                    words.extend(plain(x) for x in value.values())
                elif key == "details":
                    words.append(plain(value["summary"]))
                    words.extend(plain(x) for x in value["paragraphs"])
                elif key not in {"title", "shot"}:
                    words.extend(plain(x) for x in (value if isinstance(value, list) else [value]))
            index.append([document(guide) + "#" + anchor, guide["title"], section["title"], " ".join(words)])
        following = lookup[guide["next"]]
        effective = (f'<p class="package-meta">Effective {escape(guide["effective"])}</p>'
                     if guide.get("effective") else "")
        next_link = f'<a class="next" href="{document(following)}"><span>Next guide</span>{escape(following["title"])} {icon("arrow")}</a>'
        if guide["id"] == "install":
            next_link = (f'<a class="next" data-install-generic href="{document(following)}"><span>Next guide</span>{escape(following["title"])} {icon("arrow")}</a>'
                         f'<a class="next" data-install-next-product="trade-bot" href="docs-trade-bot.html" hidden><span>Next guide</span>Use Limdex Trades {icon("arrow")}</a>'
                         f'<a class="next" data-install-next-product="rolimons" href="docs-rolimons.html" hidden><span>Next guide</span>Use Limdex Market {icon("arrow")}</a>')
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
        <h1>{escape(guide['title'])}</h1>{effective}{"" if guide["id"] == "start" else f'<p class="lead">{inline(guide["intro"])}</p>'}
        <details class="local-toc"><summary>On this page {icon('down')}</summary>
        <nav aria-label="Sections">{''.join(toc)}</nav></details>
        {''.join(sections)}
        {next_link}</article>
        <nav class="contents" aria-label="On this page"><strong>On this page</strong>{''.join(toc)}</nav>
        </div>"""
        pages[document(guide)] = page(document(guide)[:-5], guide["title"], guide["intro"], body, docs=True)
    pages["search.js"] = "window.guideIndex = " + json.dumps(index, ensure_ascii=False) + ";"
    return pages


def asset_path(name):
    if name not in {"manrope.woff2", "OFL.txt", "mark.svg", "palette.css"} and not re.fullmatch(r"[a-z0-9-]+\.(?:webp|webm)", name):
        raise ValueError("Unexpected asset")
    path = ROOT / "assets" / name
    if path.resolve() != path or not path.is_file():
        raise ValueError("Missing or redirected asset")
    return path


def copy_static(source, destination):
    # Windows checkouts may use CRLF. Preserve all other bytes, including final whitespace.
    if source.name in {"LICENSE", "OFL.txt", "palette.css"} or source.suffix == ".svg":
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
    files = {"index.html": home(), "downloads.html": downloads(package, helper), "_headers": HEADERS, **docs(helper)}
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
