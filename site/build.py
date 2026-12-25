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
CHROME_STORE = "https://chromewebstore.google.com/detail/limdex-catalog/bhdhbhoeibkjhcajcpanjknkigcnkhmd"
FIREFOX_STORE = "https://addons.mozilla.org/firefox/addon/limdex-catalog/"
COMMUNITY = {
    "Discord": "https://discord.gg/fBh9XFJJyP",
    "YouTube": "https://www.youtube.com/@LimdexApp",
    "X": "https://x.com/LimdexApp",
}
SHARE_IMAGE = "limdex-share.png"
REPOSITORIES = {"trade-bot": "limdex-trades", "rolimons": "limdex-market", "catalog": "limdex-catalog"}
# Exact external destinations permitted in guide text.
POLICY_LINKS = frozenset({
    "mailto:privacy@limdex.app",
    "mailto:support@limdex.app",
    "https://www.rolimons.com/catalog",
    "https://www.rolimons.com/termsandprivacy",
    "https://developer.chrome.com/docs/webstore/program-policies/user-data-faq",
    "https://developer.chrome.com/docs/webstore/program-policies/limited-use",
    "https://en.help.roblox.com/hc/en-us/articles/115004647846-Roblox-Terms-of-Use",
    "https://en.help.roblox.com/hc/en-us/articles/203313310-Trading-on-Roblox",
    "https://en.help.roblox.com/hc/en-us/articles/212459863-Add-2-Step-Verification-to-Your-Account",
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
CATALOG = RELEASES["limdex-catalog"]
FIREFOX_VERSION = CATALOG["firefox_version"]


def supports_market(version):
    return bool(version) and tuple(map(int, version.split("."))) >= (1, 4, 0)


CONNECTED_BROWSERS = " and ".join(
    name for name, version in (("Chrome", CATALOG["version"]), ("Firefox", FIREFOX_VERSION))
    if supports_market(version)
)
BROWSER_LABEL = "Chrome and Firefox" if FIREFOX_VERSION else "Chrome"
PLATFORM = "Desktop " + BROWSER_LABEL
EXTENSION_LABEL = "Browser extension" if FIREFOX_VERSION else "Chrome extension"
catalog_product = next(item for item in PRODUCTS if item["id"] == "catalog")
catalog_product["platform"] = PLATFORM
if not CONNECTED_BROWSERS:
    catalog_product["features"] = [
        ["Custom Filters", "Combine minimum and maximum values."],
        ["Saved setups", "Clear keeps your named setups."],
        *[pair for pair in catalog_product["features"] if pair[0] not in {"Send to Market", "Deals & profiles"}],
    ]
else:
    for pair in catalog_product["features"]:
        if pair[0] in {"Send to Market", "Deals & profiles"}:
            pair[1] = f"Catalog 1.4 for {CONNECTED_BROWSERS}. {pair[1]}"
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
    "lock": "M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3m-4 4v3",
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
            firefox = release["firefox_version"]
            if firefox is not None and not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", firefox):
                raise ValueError("Invalid Firefox version")
            if (release["filename"] != f"limdex-catalog-chrome-{release['version']}.zip" or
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


def product_slug(key):
    # Release metadata and the Windows download adapter still use the original IDs.
    return FEATURE_FOLDERS.get(key, key)


# Simple Icons 13.21.0, rendered locally so the header makes no external requests.
SOCIAL_PATHS = {
    "discord": "M20.317 4.3698a19.7913 19.7913 0 00-4.8851-1.5152.0741.0741 0 00-.0785.0371c-.211.3753-.4447.8648-.6083 1.2495-1.8447-.2762-3.68-.2762-5.4868 0-.1636-.3933-.4058-.8742-.6177-1.2495a.077.077 0 00-.0785-.037 19.7363 19.7363 0 00-4.8852 1.515.0699.0699 0 00-.0321.0277C.5334 9.0458-.319 13.5799.0992 18.0578a.0824.0824 0 00.0312.0561c2.0528 1.5076 4.0413 2.4228 5.9929 3.0294a.0777.0777 0 00.0842-.0276c.4616-.6304.8731-1.2952 1.226-1.9942a.076.076 0 00-.0416-.1057c-.6528-.2476-1.2743-.5495-1.8722-.8923a.077.077 0 01-.0076-.1277c.1258-.0943.2517-.1923.3718-.2914a.0743.0743 0 01.0776-.0105c3.9278 1.7933 8.18 1.7933 12.0614 0a.0739.0739 0 01.0785.0095c.1202.099.246.1981.3728.2924a.077.077 0 01-.0066.1276 12.2986 12.2986 0 01-1.873.8914.0766.0766 0 00-.0407.1067c.3604.698.7719 1.3628 1.225 1.9932a.076.076 0 00.0842.0286c1.961-.6067 3.9495-1.5219 6.0023-3.0294a.077.077 0 00.0313-.0552c.5004-5.177-.8382-9.6739-3.5485-13.6604a.061.061 0 00-.0312-.0286zM8.02 15.3312c-1.1825 0-2.1569-1.0857-2.1569-2.419 0-1.3332.9555-2.4189 2.157-2.4189 1.2108 0 2.1757 1.0952 2.1568 2.419 0 1.3332-.9555 2.4189-2.1569 2.4189zm7.9748 0c-1.1825 0-2.1569-1.0857-2.1569-2.419 0-1.3332.9554-2.4189 2.1569-2.4189 1.2108 0 2.1757 1.0952 2.1568 2.419 0 1.3332-.946 2.4189-2.1568 2.4189Z",
    "youtube": "M23.498 6.186a3.016 3.016 0 0 0-2.122-2.136C19.505 3.545 12 3.545 12 3.545s-7.505 0-9.377.505A3.017 3.017 0 0 0 .502 6.186C0 8.07 0 12 0 12s0 3.93.502 5.814a3.016 3.016 0 0 0 2.122 2.136c1.871.505 9.376.505 9.376.505s7.505 0 9.377-.505a3.015 3.015 0 0 0 2.122-2.136C24 15.93 24 12 24 12s0-3.93-.502-5.814zM9.545 15.568V8.432L15.818 12l-6.273 3.568z",
    "x": "M18.901 1.153h3.68l-8.04 9.19L24 22.846h-7.406l-5.8-7.584-6.638 7.584H.474l8.6-9.83L0 1.154h7.594l5.243 6.932ZM17.61 20.644h2.039L6.486 3.24H4.298Z",
    "github": "M12 .297c-6.63 0-12 5.373-12 12 0 5.303 3.438 9.8 8.205 11.385.6.113.82-.258.82-.577 0-.285-.01-1.04-.015-2.04-3.338.724-4.042-1.61-4.042-1.61C4.422 18.07 3.633 17.7 3.633 17.7c-1.087-.744.084-.729.084-.729 1.205.084 1.838 1.236 1.838 1.236 1.07 1.835 2.809 1.305 3.495.998.108-.776.417-1.305.76-1.605-2.665-.3-5.466-1.332-5.466-5.93 0-1.31.465-2.38 1.235-3.22-.135-.303-.54-1.523.105-3.176 0 0 1.005-.322 3.3 1.23.96-.267 1.98-.399 3-.405 1.02.006 2.04.138 3 .405 2.28-1.552 3.285-1.23 3.285-1.23.645 1.653.24 2.873.12 3.176.765.84 1.23 1.91 1.23 3.22 0 4.61-2.805 5.625-5.475 5.92.42.36.81 1.096.81 2.22 0 1.606-.015 2.896-.015 3.286 0 .315.21.69.825.57C20.565 22.092 24 17.592 24 12.297c0-6.627-5.373-12-12-12",
}


def social_links():
    links = []
    for label, url in {**COMMUNITY, "GitHub": GITHUB + "limdex"}.items():
        links.append(f'<a href="{url}" aria-label="{label}" title="{label}">'
                     f'<svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20">'
                     f'<path d="{SOCIAL_PATHS[label.lower()]}"/></svg></a>')
    return '<span class="socials">' + "".join(links) + '</span>'


def page(name, title, description, body, *, docs=False, parent=None):
    # The agreement digest includes the navigation and must match released installers.
    slug = str if name == "docs-terms" else product_slug
    page_title = title if "Limdex" in title else f"{title} · Limdex"
    links = {p["id"]: p["name"].removeprefix("Limdex ") for p in PRODUCTS}
    links["extensions"] = "Extensions"
    links["docs"] = "Guides"
    nav = []
    for key, label in links.items():
        current = ' aria-current="page"' if key == name else (
            ' aria-current="true"' if key == parent or (key == "docs" and docs) else "")
        nav.append(f'<a href="{slug(key)}.html"{current}>{escape(label)}</a>')
    setup = "".join(
        f'<a href="downloads.html#{slug(p["id"])}">{icon(p["id"])}<span>{escape(p["name"])}'
        f'<small>{("Chrome extension" if name == "docs-terms" else EXTENSION_LABEL) if p["id"] == "catalog" else "Windows setup"}</small></span>'
        f'{icon("arrow")}</a>' for p in PRODUCTS
    )
    active = ' aria-current="page"' if name == "downloads" else ""
    product_id = parent or name.removeprefix("docs-")
    destination = "downloads.html" + (f"#{slug(product_id)}" if product_id in REPOSITORIES else "")
    index = '<script src="search.js" defer></script>' if docs else ""
    # Retain the exact signed-off Windows agreement, including its navigation.
    external = f'<a href="{GITHUB}limdex">GitHub {icon("out")}</a>' if name == "docs-terms" else social_links()
    preview = ""
    if not docs:
        path = feature_path(name).removesuffix("index.html") if parent else ("" if name == "index" else product_slug(name))
        preview = f"""
<link rel="canonical" href="https://limdex.app/{escape(path)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Limdex">
<meta property="og:title" content="{escape(page_title)}">
<meta property="og:description" content="{escape(plain(description))}">
<meta property="og:url" content="https://limdex.app/{escape(path)}">
<meta property="og:image" content="https://limdex.app/assets/{SHARE_IMAGE}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Limdex – Tools for Roblox limiteds">
<meta name="twitter:card" content="summary_large_image">"""
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(page_title)}</title>
<meta name="description" content="{escape(plain(description))}">{preview}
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
{external}</nav>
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
        return '<img class="native-popup" src="assets/popup.webp" data-light-href="assets/popup-light.webp" data-theme-image="popup" width="320" height="348" alt="Chrome export preview with five matching IDs, Copy and Download">'
    if stem == "store-export":
        return '<img class="native-popup" src="assets/store-export.webp" data-light-href="assets/store-export-light.webp" data-theme-image="store-export" width="320" height="258" alt="Catalog settings with Drop Detection, match reuse and Connect to Limdex">'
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


# Five verified catalog matches. Percentages are shown to two decimal places.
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
        ("trade-inventory", "Protect copies", "Exclude a serial number and keep trading other copies."),
    ],
    "rolimons": [
        ("market-post", "Ad Poster", "Create and post ads on Rolimon’s and RoUtility."),
        ("market-alert", "Trade Alerts", "Find ads asking for items you own or offering items you want."),
        ("market-deals", "Adurite Deals", "Get an alert when a listing meets your price limit."),
        ("market-discord", "Discord Sender", "Schedule messages and files for a channel."),
    ],
    "catalog": [
        ("catalog-filters", "Custom Filters", "Rolimon’s Custom Filters with 300 minimum sellers and 100,000 minimum owners. Five limiteds match."),
        ("catalog-trades", "Copy IDs for Trades", "Paste the IDs into Only include or Excluded items."),

    ],
}


if CONNECTED_BROWSERS:
    WALKS["catalog"].append(("catalog-market", "Send to Market",
                             "Review the list in Adurite Deals on Windows."))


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


def waves(*, banner=True):
    # One field of fine curves, reused for the pointer reveal.
    paths = "".join(f'<path d="M-120 {430+i*13} C430 {990-i*8} 850 {-180+i*7} 1650 {170+i*20} S2030 {460-i*6} 2330 {350+i*13}"/>' for i in range(36))
    return f"""<div class="wave-field{' wave-banner' if banner else ''}" aria-hidden="true">
      <svg viewBox="0 0 2000 960" preserveAspectRatio="none"><g id="waves">{paths}</g></svg>
      <svg viewBox="0 0 2000 960" preserveAspectRatio="none" class="wave-light"><use href="#waves"/></svg>
    </div>"""


def home():
    jumps, scenes, final = [], [], []
    aliases = (("trades-inventory", "review"), ("ad-poster", "market-wanted"), ("popup",))
    for number, p in enumerate(PRODUCTS):
        key = p["id"]
        short = escape(p["name"].removeprefix("Limdex "))
        platform = EXTENSION_LABEL if key == "catalog" else "Windows"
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
            <div class="actions"><a class="button" href="downloads.html#{product_slug(key)}">Get {short}</a>
            <a class="text" id="pick-{key}" href="{product_slug(key)}.html">Explore {short} {icon("arrow")}</a>{extras}</div>
          </div></section>""")
        final.append(f"""<a href="downloads.html#{product_slug(key)}">{icon(key)}
          <span>Get {short}<small>{platform}</small></span>{icon("arrow")}</a>""")
    legacy = '<noscript><p><a id="by-value" href="trades.html#by-value">Value comparison</a> <a id="by-rap" href="trades.html#by-rap">Recent average price comparison</a></p></noscript>'
    return page("index", "Roblox Trading Tools", "Generate and send trades in bulk, post trade ads automatically, or add filters to Rolimon’s.", f"""
    {waves(banner=False)}<div class="wrap flight" id="tools">
      <div class="flight-index"><h1>Roblox trading tools</h1><p>Free and open source.</p>
        <nav aria-label="Explore products">{"".join(jumps)}</nav>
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
        "trade-alerts": ("Example value limit", [("Wanted value", "8,000"), ("50% extra", "4,000"), ("Total limit", "12,000")]),
        "adurite-deals": ("Example price limit", [("Rate", "$3 per 1,000 value"), ("Value", "12,000"), ("Maximum price", "$36")]),
    }
    example_title, example_rows = examples[slug]
    values = "".join(f'<div><dt>{escape(label)}</dt><dd>{escape(value)}</dd></div>' for label, value in example_rows)
    calculation = f'<section class="feature-example" id="amount"><h2>{escape(example_title)}</h2><dl>{values}</dl></section>'
    alerts = slug == "trade-alerts"
    poster = slug == "ad-poster"
    return page(slug, f'{f["title"]} · {product}', f["description"], f"""
    {waves()}<div class="wrap feature-page{' feature-alerts' if alerts else ''}">
    <div class="feature-lead">
      <div class="intro">
        <h1>{escape(f["title"])}</h1><p>{inline(f["description"])}</p>
        <p class="product-name"><a href="{product_slug(key)}.html">{icon(key)} {escape(product)}</a> <span>Windows</span></p>
        <div class="actions">
          <a class="button" href="downloads.html#{product_slug(key)}">Get {escape(short)}</a>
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


def chrome_button():
    return (f'<a class="button chrome-install" href="{CHROME_STORE}">'
            '<img src="assets/chrome.svg" width="23" height="23" alt="">Add to Chrome</a>')


def store_buttons():
    if not FIREFOX_VERSION:
        return chrome_button()
    return (f'<div class="store-buttons">{chrome_button()}'
            f'<a class="button firefox-install" href="{FIREFOX_STORE}">'
            '<img src="assets/firefox.webp" width="25" height="25" alt="">Add to Firefox</a></div>')


def connection_link():
    if not CONNECTED_BROWSERS:
        return ""
    return f' · <a href="docs-catalog.html#part-3">Connect to Market ({CONNECTED_BROWSERS})</a>'


def store_versions():
    chrome = f"Desktop Chrome · v{CATALOG['version']}"
    return chrome + (f" · Firefox v{FIREFOX_VERSION}" if FIREFOX_VERSION else "")


def install_guide():
    return f"""<details class="install-guide" id="setup-adurite">
      <summary>How to install {icon("down")}</summary>
      <div class="steps">
        <ol>
          <li>Right-click <strong>adurite-helper.zip</strong> and choose <strong>Extract all</strong>. Keep the folder.</li>
          <li>Copy this address into a new Chrome tab.
          {command("chrome://extensions")}</li>
          <li>Turn on <strong>Developer mode</strong>. Click <strong>Load unpacked</strong> and pick the extracted folder.
          <img src="assets/chrome-extensions.webp" alt="Developer mode is at the top right. Load unpacked is below on the left."
            width="1640" height="228" loading="lazy"></li>
          <li>Open a new Market alert in the same Chrome profile. Check the seller and price before buying.</li>
        </ol>
        <p><a href="docs.html#market-connections">Check connection</a> · <a href="docs-rolimons.html#part-5">Helper guide</a> · <a href="docs-terms.html#part-1">Terms</a></p>
        {zip_check()}
      </div>
    </details>"""


GUIDE_VIDEOS = ("roblox-verification", "catalog-import", "adurite-helper", "credential-sync", "sync-privacy")
CREDENTIAL_SETUP_DOWNLOAD = "downloads/credential-sync-setup.zip"


def guide_action(path, stem, videos):
    label = "Watch guide" if stem in videos else "Read guide"
    return f'<a class="text" href="{path}#{stem if stem != "adurite-helper" else "adurite-helper-guide"}">{label}</a>'


def extension_choices(helper, *, heading="h3", videos=None, credential_setup=False):
    hub = heading == "h2"
    actions = guide_action("docs-adurite.html", "adurite-helper", videos or {})
    if hub:
        actions += '<a class="text" href="docs-adurite.html#adurite-troubleshooting">Troubleshoot</a>'

    def target(name):
        return f' tabindex="-1" data-fragment-focus aria-labelledby="{name}-heading"' if hub else ""
    disclosure = ' data-guide="setup-adurite"' if not hub else ""
    action = (f'<a class="button zip-install"{disclosure} download href="downloads/adurite-helper.zip" '
              f'aria-label="Download ZIP for Adurite Helper">{icon("download")} Download ZIP</a>'
              if helper is not None else '')
    credential_download = (f'<a class="button" download href="{CREDENTIAL_SETUP_DOWNLOAD}">Download Credential Sync Setup</a>'
                           if credential_setup and not hub else '')
    return f"""<section id="adurite-helper" class="extension-choice"{target("adurite-helper")}>
      {icon("alert")}
      <div><{heading} id="adurite-helper-heading">Adurite Helper</{heading}>
        <p>Find the listing from a Market alert in Chrome.</p></div>
      <div class="extension-actions">{action}{actions}</div>
      {install_guide() if helper is not None and not hub else ""}
    </section>
    <section id="credential-sync" class="extension-choice" tabindex="-1" data-fragment-focus aria-labelledby="credential-sync-heading">
      {icon("lock")}
      <div><{heading} id="credential-sync-heading">Credential Sync</{heading}>
        <p>Use your Chrome sign-ins in Market and Trades on Windows.</p></div>
      <div class="extension-actions">{credential_download}
        <a class="text" href="docs-credential-sync.html#credential-sync-setup">Credential Sync Setup</a>
        {'<a class="text" href="docs-credential-sync.html#credential-sync-removal">Stop &amp; clear video</a>' if 'sync-privacy' in (videos or {}) else ''}
        {'<a class="text" href="docs-credential-sync.html#credential-sync-repair">Troubleshoot</a>' if hub else ''}
      </div>
    </section>"""


def extensions(helper=None, videos=None):
    return page("extensions", "Browser extensions",
                "Filter Roblox limiteds, export item IDs or highlight listings from Market alerts.", f"""
    {waves()}<div class="wrap extension-hub">
      <h1>Browser extensions</h1>
      <section class="catalog-spotlight" id="catalog" tabindex="-1" data-fragment-focus aria-labelledby="companion">
        <div>
          <h2 id="companion">Limdex Catalog</h2>
          <p>Filter limiteds on Rolimon’s and export item IDs for Market or Trades.</p>
          <div class="actions">{store_buttons()}<a class="text" href="catalog.html">Explore Catalog {icon("arrow")}</a></div>
        </div>
        {walkthrough(WALKS["catalog"][0], primary=True)}
      </section>
      <section id="extras" aria-label="Optional extensions">
        {extension_choices(helper, heading="h2", videos=videos)}
      </section>
    </div>""")


def product(p, videos=None):
    key, name = p["id"], p["name"]
    routes = {f["label"]: feature_path(slug) for slug, f in FEATURES.items() if f["product"] == key}
    routes.update({"Review": "docs-trade-bot.html#part-2", "Send": "docs-trade-bot.html#part-4",
                   "Discord Sender": "docs-rolimons.html#part-7",
                   "Copy IDs for Trades": "docs-trade-bot.html#catalog-ids", "Send to Market": "docs-catalog.html#part-3",
                   "Deals & profiles": "docs-catalog.html#part-7",
                   "Drop Detection": "docs-catalog.html#drop-detection"})
    features = ""
    routes.update({"Custom Filters": "docs-catalog.html#part-2", "Saved setups": "docs-catalog.html#part-5"})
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
    platform = PLATFORM if key == "catalog" else "64-bit Windows"
    intro = f'''<div class="intro"><h1><span class="product-label">{escape(name)}<span>{platform}</span></span>{escape(p["headline"])}</h1>
    <p>{inline(p["summary"])}</p>
    <div class="actions"><a class="button" href="downloads.html#{product_slug(key)}">Get {escape(name.removeprefix("Limdex "))}</a>
    <a class="text" href="docs-{key}.html{guide_target}" aria-label="{escape(name)} guide">Guide {icon("arrow")}</a></div></div>'''
    lead, *rest = WALKS[key]
    links = "".join(f'<a href="#{stem}">{title}</a>' for stem, title, _ in rest)
    if key == "rolimons":
        links += '<a href="extensions.html#catalog">Optional extensions</a>'
    chapters = ""
    extension_links = {
        "market-deals": ("adurite-helper", "Explore Adurite Helper"),
        "trade-custom": ("catalog", "Find item IDs with Catalog"),
    }
    for entry in rest:
        stem, title, description = entry
        aliases = ""
        if stem == "trade-down":
            aliases = '<span id="by-value" class="legacy-anchor"></span><span id="by-rap" class="legacy-anchor"></span>'
        if stem in extension_links:
            target, label = extension_links[stem]
            description += f' <a class="text chapter-extension" href="extensions.html#{target}">{label} {icon("arrow")}</a>'
        chapters += f"""<section class="chapter" id="{stem}">{aliases}
          <div><h2>{title}</h2><p>{description}</p></div>{walkthrough(entry)}</section>"""
    if key == "catalog":
        import_guide = guide_action("docs-catalog.html", "catalog-import", videos or {})
        chapters += (f'<section class="chapter" id="catalog-results"><div id="popup"><h2>Try the filters</h2>'
                     f'{import_guide}</div><div class="scene-window">{catalog_preview()}</div></section>')
    body = f"""<section class="chapter opening" id="{anchor}">
      <div>{intro}<nav aria-label="Walkthroughs" class="walk-links">{links}</nav></div>
      {walkthrough(lead, primary=True)}</section>
      {chapters}<dl class="product-features">{features}</dl>"""
    return page(key, name, p["headline"] + ". " + p["summary"], f'{waves()}<div class="wrap product">{body}</div>')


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


def zip_check(name="adurite-helper.zip", digest=None):
    digest = digest or RELEASES["limdex-market"]["helper_sha256"]
    checksum = command(rf"(Get-FileHash -Algorithm SHA256 .\{name}).Hash")
    return f"""<details class="zip-check"><summary>Verify the ZIP {icon("down")}</summary>
      <p>Run this in PowerShell in your download folder before extracting the ZIP.</p>
      {checksum}
      <p>Check all 64 characters against this SHA-256. Stop if any differ.</p>
      <code class="digest">{digest}</code></details>"""


def optional_extensions(helper, videos=None, *, credential_setup=False):
    return f"""<details class="helpers" open>
    <summary id="extensions-heading"><span id="extensions">Optional browser extensions
      <small>Limdex Catalog · Adurite Helper · Credential Sync</small></span>{icon("down")}</summary>
    <section class="extension-choice catalog-helper">
      {icon("catalog")}
      <div><h3>Limdex Catalog</h3><p>Filter limiteds on Rolimon’s and copy item IDs for Trades.{connection_link()}</p></div>
      <a class="text" href="#catalog" data-catalog-link>Get Catalog {icon("arrow")}</a>
    </section>
    {extension_choices(helper, videos=videos, credential_setup=credential_setup)}
    </details>"""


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


def local_installers(folder):
    """Only an explicit private preview build includes desktop installers."""
    manifest = json.loads((folder / "installers.json").read_text(encoding="utf8"))
    for app in ("market", "trades"):
        for arch in ("x64", "x86"):
            key = f"{app}-{arch}"
            item = manifest[key]
            if (item["filename"] != f"limdex-{key}-setup.exe"
                    or not re.fullmatch(r"[0-9a-f]{40}", item["commit"])
                    or not re.fullmatch(r"\d+\.\d+\.\d+", item["version"])
                    or not re.fullmatch(r"[0-9a-f]{64}", item["sha256"])):
                raise ValueError(f"Invalid preview installer metadata for {key}")
        if any(manifest[app+"-x64"][k] != manifest[app+"-x86"][k] for k in ("version", "commit")):
            raise ValueError(f"Mixed preview revisions for {app}")
    if len(manifest) != 4:
        raise ValueError("Expected exactly four preview installers")
    return manifest


def preview_actions(app, installers):
    x64, x86 = (installers[f"{app}-{arch}"] for arch in ("x64", "x86"))
    paths = [f'downloads/{i["filename"]}' for i in (x64, x86)]
    action = f"""<a class="button" download data-package="{app}" href="{paths[0]}"
        data-local-x86="{paths[1]}">{icon("download")} Download for Windows</a>
        <noscript class="package-links"><a download href="{paths[0]}">Windows x64</a>
        <a download href="{paths[1]}">Windows x86</a></noscript>"""
    checks = command(*(f'(Get-FileHash -Algorithm SHA256 .\\{i["filename"]}).Hash' for i in (x64, x86)))
    verify = f"""<details><summary>Verify this installer {icon('down')}</summary>
        <p>Run in PowerShell from the download folder. Open Setup only if the SHA-256 matches.</p>
        {checks}<code class="digest" data-x86="{x86['sha256']}">{x64['sha256']}</code>
        <noscript>Windows x86<code class="digest">{x86['sha256']}</code></noscript></details>"""
    return action, verify


def downloads(helper=None, catalog_setup=None, videos=None, *, credential_setup=False, installers=None):
    tabs, rows = [], []
    for p in PRODUCTS:
        r = RELEASES[p["repo"]]
        key, name = p["id"], escape(p["name"])
        short = name.removeprefix("Limdex ")
        is_catalog = key == "catalog"
        tabs.append(f'<a id="get-{key}" role="tab" aria-controls="{key}" href="#{product_slug(key)}">{icon(key)}{short}</a>')
        source = f'{GITHUB}{p["repo"]}/tree/{r["commit"]}'
        build_steps = ""
        if is_catalog:
            rows.append(f"""<section id="catalog" class="release" aria-labelledby="get-catalog" data-revision="{r['commit']}">
            <div class="catalog-choices">
              <div class="edition">
                <div><h2>{name}</h2>
                  <p>Filter limiteds on Rolimon’s and export matching item IDs.</p></div>
                {store_buttons()}
              </div>
              <p class="install-meta">{store_versions()}
                · <a href="docs-catalog.html">Guide</a>
                · <a href="#catalog-setup">Catalog Setup</a>
                · <a href="catalog-privacy.html">Privacy</a>
                · <a href="docs-terms.html#part-1">Terms (13+)</a></p>
            </div>
            <section id="catalog-setup" class="extension-choice catalog-setup" tabindex="-1" data-fragment-focus aria-labelledby="catalog-setup-heading">
              {icon("download")}
              <div><h3 id="catalog-setup-heading">Catalog Setup for Windows</h3><p>Optional helper for exports to Market and Trades.</p></div>
              <div class="extension-actions">
                {'<a class="button" download href="downloads/catalog-setup.zip">Download Catalog Setup</a>' if catalog_setup else ''}
                <a class="text" href="docs-catalog.html#part-3">Setup guide</a>
              </div>
            </section>
            </section>""")
            continue
        setup = f"docs-install.html?product={key}"
        selector = f"""<fieldset class="architecture" aria-label="Windows app version">
            <label><input type="radio" name="{key}-architecture" value="x64" checked>64-bit</label>
            <label><input type="radio" name="{key}-architecture" value="x86">32-bit</label>
          </fieldset>"""
        requirements = (f"Build published v{r['version']} from source" if installers
                        else "Windows requirements and build steps")
        zip_check = ("Check the ZIP against its .sha256 file." if installers
                     else "Verify it below before extracting.")
        build_steps = (
            '<p class="build-context">Build on 64-bit Windows with Git and 64-bit Python 3.12. Builds are unsigned.</p>'
            '<p>Open PowerShell in an empty folder and run this script.</p>'
            '<div class="build-script">'
            + command(windows_build(p["repo"], "x64"), windows_build(p["repo"], "x86"), scrollable=True)
            + '</div><p>Open the <code>build\\release</code> folder printed in PowerShell. '
            f'{zip_check} <a href="docs-source.html#part-4">Build guide</a></p>')
        instructions = ('To run the app, install WebView2 Evergreen and '
                        '<span data-x86="Microsoft Visual C++ v14 x86">Microsoft Visual C++ v14 x64</span>'
                        '<noscript> for 64-bit builds or Microsoft Visual C++ v14 x86 for 32-bit builds</noscript>. '
                        f'Extract the whole ZIP into <code>{r["folder"]}\\dist</code>. '
                        f'Open <code>{r["executable"]}</code> with <code>_internal</code> beside it. '
                        'The ZIP includes Python.')
        availability = "Source build"
        action = f'<a class="button" href="#build-{key}" data-build><span data-build-label>Show Windows build steps</span> {icon("arrow")}</a>'
        action += f'<a class="button build-close" href="#{product_slug(key)}">Hide Windows build steps {icon("arrow")}</a>'
        variant = f' data-x86="{r["filename_x86"]}.sha256"'
        other = f'<noscript> or <code translate="no">{r["filename_x86"]}.sha256</code> for x86</noscript>'
        check = f'<p data-zip-check>For local builds, compare all 64 characters with <code translate="no"{variant}>{r["filename"]}.sha256</code>{other} from the same build.</p>'
        label = "Verify this ZIP"
        checksum = '(Get-FileHash -Algorithm SHA256 .\\{}).Hash'
        verify = command(checksum.format(r["filename"]), checksum.format(r["filename_x86"]))
        verify_block = f"""<details><summary>{label} {icon('down')}</summary>
        <p>Before extracting, run this in PowerShell from the ZIP folder.</p>
        {verify}
        {check}<p>Stop if the checksum differs. After extraction, match the commit in <code>BUILD.json</code> to this revision.</p>
        <code class="digest">{r['commit']}</code></details>"""
        version, revision = r["version"], r.get("windows_commit", r["commit"])
        installer_check = ""
        if installers:
            app = product_slug(key)
            item = installers[app + "-x64"]
            version, revision = item["version"], item["commit"]
            action, installer_check = preview_actions(app, installers)
            availability = "Unsigned preview"
        windows_revision = f' data-windows-revision="{revision}"'
        rows.append(f"""<section id="{key}" class="release" aria-labelledby="get-{key}" data-revision="{r['commit']}"{windows_revision}>
        <div class="release-overview" id="{product_slug(key)}">
          <div>{selector}
          <div class="actions">{action}<a class="text" href="{setup}">Installation help</a></div>
          <p class="package-meta" data-release-info>v{version} · {availability}</p></div>
        </div>
        {installer_check}
        <div id="build-{key}" class="build-panel" role="region" aria-labelledby="build-heading-{key}">
          <h3 id="build-heading-{key}" data-build-heading data-requirements tabindex="-1">{requirements}</h3>
          {build_steps}<p>{instructions}</p>
          {verify_block}
          <div class="release-links"><a class="text" href="#{product_slug(key)}">Back to downloads</a>
          <a class="text" href="{source}" aria-label="Source for {name} {r['version']}">Source code {icon('out')}</a></div>
        </div>
        </section>""")
    return page("downloads", "Download Limdex", "Get Trades and Market for Windows or install Limdex Catalog.", f"""
    {waves()}<div class="wrap downloads" id="access">
    <div class="download-heading"><h1>Download Limdex</h1>
    <a class="text" href="#extensions" data-extensions-link>Extensions {icon("down")}</a></div>
    <p class="phone-handoff download-handoff">Open this page on your computer for setup.</p>
    <div class="download-tabs" role="tablist" aria-label="Choose a product">{''.join(tabs)}</div>
    {''.join(rows)}{optional_extensions(helper, videos, credential_setup=credential_setup)}</div>""")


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
              or href in POLICY_LINKS or href in NOTICES or href in (CHROME_STORE, FIREFOX_STORE)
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
            case "title" | "install_products" | "anchor" | "updated" | "version" | "video":
                continue
            case "paragraphs":
                out.extend(f"<p>{inline(x)}</p>" for x in values)
            case "illustrated_steps":
                out.append('<ol class="illustrated-steps">')
                for step in values:
                    width, height = step.get("size", (1120, 350))
                    credit = f'<small>{escape(step["credit"])}</small>' if "credit" in step else ""
                    out.append(f'<li><h3>{escape(step["title"])}</h3><p>{inline(step["text"])}</p>'
                               f'<img src="assets/{escape(step["image"])}.webp" width="{int(width)}" height="{int(height)}" '
                               f'loading="lazy" alt="{escape(step["alt"])}">{credit}</li>')
                out.append("</ol>")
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
            case "checksum":
                out.append(zip_check())
            case _:
                raise ValueError(key)
    return "".join(out)


def document(guide):
    if guide["id"] == "catalog-privacy":
        return "catalog-privacy.html"
    return "docs" + ("" if guide["id"] == "start" else "-" + guide["id"]) + ".html"


def guide_video(stem, metadata, title):
    path = f"guides/{stem}"
    disclosure = f'<p>{escape(metadata["disclosure"])}</p>' if metadata.get("disclosure") else ""
    return f"""<figure class="guide-video">
        <video controls playsinline preload="none" poster="{path}.jpg" aria-label="{title}">
          <source src="{path}.mp4" type="video/mp4">
          <track kind="captions" label="English" srclang="en" src="{path}.vtt">
        </video>
        <figcaption>Last updated {escape(metadata['updated'])} · {escape(metadata['version'])}
          <a href="{path}.txt">Read transcript</a>{disclosure}
        </figcaption></figure>"""


def docs(helper=None, videos=None, *, credential_setup_sha256=None):
    videos = videos or {}
    guides = deepcopy(GUIDES)
    catalog = next(guide for guide in guides if guide["id"] == "catalog")
    install = catalog["sections"][0]
    compatibility, reuse = catalog["sections"][5:7]
    if FIREFOX_VERSION:
        install["title"] = "Install Catalog in your browser"
        install["steps"].insert(1, f"For Firefox, open [Limdex Catalog on Firefox Add-ons]({FIREFOX_STORE}) and choose `Add to Firefox`.")
        install["steps"][0] = "For Chrome, " + install["steps"][0].replace("Open ", "open ", 1)
    status = store_versions() + ("." if FIREFOX_VERSION else ". Firefox availability remains unverified.")
    compatibility["paragraphs"].insert(0, status)
    availability = (f"Available with Catalog 1.4 for {CONNECTED_BROWSERS}."
                    if CONNECTED_BROWSERS else "Coming in Catalog 1.4.")
    reuse["paragraphs"].insert(0, availability)
    adurite = next(guide for guide in guides if guide["id"] == "adurite")
    if helper is None:
        adurite["sections"][0]["steps"][0] = (
            "Use the [Adurite Helper source build instructions](docs-source.html#part-6) to prepare and extract the ZIP."
        )
    else:
        adurite["sections"][0]["checksum"] = True
    credential = next(guide for guide in guides if guide["id"] == "credential-sync")
    if credential_setup_sha256:
        credential["sections"][0]["steps"][0] = (
            "Get [Credential Sync Setup 1.6.0 from Downloads](downloads.html#credential-sync). "
            "In File Explorer, choose Extract All, then open `Limdex Setup.exe` from the extracted folder."
        )
    if "credential-sync" in videos:
        credential["sections"][0]["paragraphs"].append(
            "[Watch Credential Sync guide](docs-credential-sync.html#credential-sync-guide)."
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
            anchor = section.get("anchor", f"part-{num}")
            explicit_target = ' data-fragment-focus' if "anchor" in section else ""
            updated = (f'<p class="guide-updated">Last updated {escape(section["updated"])} · {escape(section["version"])}</p>'
                       if "updated" in section else "")
            stem = section.get("video")
            player = guide_video(stem, videos[stem], title) if stem in videos else ""
            content = render(section)
            if guide["id"] == "credential-sync" and anchor == "credential-sync-setup" and credential_setup_sha256:
                content += zip_check(Path(CREDENTIAL_SETUP_DOWNLOAD).name, credential_setup_sha256)
            toc.append(f'<a href="#{anchor}">{title}</a>')
            sections.append(f"""<section><h2 id="{anchor}" tabindex="-1"{explicit_target}>
                <a href="#{anchor}">{title} {icon('link')}</a></h2>{updated}{player}{content}</section>""")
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
                elif key == "illustrated_steps":
                    for step in value:
                        words.extend((step["title"], plain(step["text"])))
                elif key not in {"title", "shot", "anchor", "updated", "version", "video", "checksum"}:
                    words.extend(plain(x) for x in (value if isinstance(value, list) else [value]))
            index.append([document(guide) + "#" + anchor, guide["title"], section["title"], " ".join(words)])
        following = lookup[guide["next"]]
        lead = f'<p class="lead">{inline(guide["intro"])}</p>' if guide.get("show_intro", True) else ""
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
        <h1>{escape(guide['title'])}</h1>{effective}{lead}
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
    if name not in {"manrope.woff2", "OFL.txt", "mark.svg", "chrome.svg", "palette.css", SHARE_IMAGE} and not re.fullmatch(r"[a-z0-9-]+\.(?:webp|webm)", name):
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


def reviewed_videos(folder):
    if folder is None:
        return {}
    manifest = json.loads((folder / "site-videos.json").read_text(encoding="utf8"))
    for stem, entry in manifest.items():
        if (stem not in GUIDE_VIDEOS or not isinstance(entry.get("version"), str)
                or not entry["version"].strip() or not isinstance(entry.get("updated"), str)
                or not entry["updated"].strip()):
            raise ValueError("Invalid reviewed guide metadata")
        for ext in ("mp4", "vtt", "txt", "jpg"):
            path = folder / f"{stem}.{ext}"
            if not path.is_file() or not path.stat().st_size:
                raise ValueError(f"Incomplete reviewed guide: {stem}")
    return manifest


def video_sources(guides_dir):
    """Keep the bundled film with its own metadata when extra recordings are supplied."""
    sources = {}
    for folder in (guides_dir, ROOT / "media"):
        for stem, entry in reviewed_videos(folder).items():
            sources[stem] = (folder, entry)
    return sources


def build(adurite_zip=None, guides_dir=None, catalog_setup_zip=None, catalog_setup_sha256=None, *,
          credential_setup_zip=None, credential_setup_sha256=None, windows_preview_dir=None):
    validate_content()
    installers = local_installers(windows_preview_dir) if windows_preview_dir is not None else None
    helper = None
    if adurite_zip is not None:
        if adurite_zip.name != "adurite-helper.zip":
            raise ValueError("Select the reviewed Adurite Helper ZIP")
        record = RELEASES["limdex-market"]
        helper = verified_extension(adurite_zip, "Adurite Helper", record["helper_commit"], record["helper_sha256"])
    video_files = video_sources(guides_dir)
    videos = {stem: entry for stem, (_, entry) in video_files.items()}
    catalog_setup = None
    if catalog_setup_sha256 and catalog_setup_zip is None:
        raise ValueError("Supply the reviewed Catalog Setup ZIP with its checksum")
    if catalog_setup_zip is not None:
        catalog_setup = catalog_setup_zip.read_bytes()
        if not catalog_setup_sha256 or hashlib.sha256(catalog_setup).hexdigest() != catalog_setup_sha256.lower():
            raise ValueError("Catalog Setup ZIP checksum differs from the reviewed artifact")
    credential_setup = None
    if credential_setup_zip is not None or credential_setup_sha256 is not None:
        if credential_setup_zip is None or not credential_setup_sha256:
            raise ValueError("Supply the reviewed Credential Sync Setup ZIP with its checksum")
        credential_setup = credential_setup_zip.read_bytes()
        credential_setup_sha256 = credential_setup_sha256.lower()
        if hashlib.sha256(credential_setup).hexdigest() != credential_setup_sha256:
            raise ValueError("Credential Sync Setup ZIP checksum differs from the reviewed artifact")
        with ZipFile(BytesIO(credential_setup)) as archive:
            if not any(not entry.is_dir() for entry in archive.infolist()):
                raise ValueError("Credential Sync Setup ZIP is empty")
    include_credential_setup = credential_setup is not None
    files = {"index.html": home(), "downloads.html": downloads(helper, catalog_setup, videos,
                                                                 credential_setup=include_credential_setup, installers=installers),
             "_headers": HEADERS, **docs(helper, videos, credential_setup_sha256=credential_setup_sha256)}
    files["extensions.html"] = extensions(helper, videos)
    notice = ROOT.parent / "docs" / "attribution.md"
    files["ATTRIBUTION.txt"] = attribution_text(notice.read_text(encoding="utf8"))
    for slug in FEATURES:
        files[feature_path(slug)] = feature_page(slug)
    for product_info in PRODUCTS:
        key = product_info["id"]
        files[product_slug(key) + ".html"] = product(product_info, videos)
    # Old bookmarks and the frozen agreement also work in an offline ZIP.
    for old, current in FEATURE_FOLDERS.items():
        files[old + ".html"] = files[current + ".html"]
    files["_redirects"] = "".join(
        f"/{old}{suffix} /{current} 301\n"
        for old, current in FEATURE_FOLDERS.items() for suffix in ("", ".html", "/")
    )
    # Inline the font for direct file opening without a cross-origin font fetch.
    font = b64encode(asset_path("manrope.woff2").read_bytes()).decode("ascii")
    css = (ROOT / "style.css").read_text(encoding="utf8")
    files["style.css"] = css.replace("assets/manrope.woff2", "data:font/woff2;base64," + font)
    for name in ("theme.js", "main.js"):
        files[name] = (ROOT / name).read_text(encoding="utf8")
    sources = "\n".join(files.values())
    assets = set(re.findall(r'(?:href|src|srcset)="(?:\.\./\.\./)?assets/([a-z0-9.-]+)"', sources)) | {"OFL.txt", SHARE_IMAGE}
    # Stage before replacing generated output. Never follow a redirected dist folder.
    if OUTPUT.is_symlink() or OUTPUT.is_junction():
        raise ValueError("Refusing to replace linked output")
    with TemporaryDirectory(dir=OUTPUT.parent) as temp:
        stage = Path(temp) / "site"
        (stage / "assets").mkdir(parents=True)
        if helper is not None or catalog_setup is not None or include_credential_setup or installers:
            (stage / "downloads").mkdir()
        for item in (installers or {}).values():
            target = stage / "downloads" / item["filename"]
            copy_static(windows_preview_dir / item["filename"], target)
            if hashlib.sha256(target.read_bytes()).hexdigest() != item["sha256"]:
                raise ValueError(f"Preview installer checksum mismatch for {target.name}")
        if helper is not None:
            (stage / "downloads/adurite-helper.zip").write_bytes(helper)
        if catalog_setup is not None:
            (stage / "downloads/catalog-setup.zip").write_bytes(catalog_setup)
        if include_credential_setup:
            (stage / CREDENTIAL_SETUP_DOWNLOAD).write_bytes(credential_setup)
        if videos:
            (stage / "guides").mkdir()
            for stem, (source, _) in video_files.items():
                for ext in ("mp4", "vtt", "txt", "jpg"):
                    name = f"{stem}.{ext}"
                    copy_static(source / name, stage / "guides" / name)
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
    parser.add_argument("--adurite-zip", type=Path, help="Include the reviewed Adurite Helper package")
    parser.add_argument("--guides-dir", type=Path, help="Reviewed videos and site-videos.json")
    parser.add_argument("--catalog-setup-zip", type=Path, help="Reviewed Catalog Setup package")
    parser.add_argument("--catalog-setup-sha256", help="Recorded SHA-256 of the reviewed Catalog Setup package")
    parser.add_argument("--credential-setup-zip", type=Path, help="Reviewed Credential Sync Setup package")
    parser.add_argument("--credential-setup-sha256", help="Recorded SHA-256 of the reviewed Credential Sync Setup package")
    parser.add_argument("--windows-preview-dir", type=Path, help="Private local setup EXEs and installers.json")
    args = parser.parse_args()
    build(args.adurite_zip, args.guides_dir, args.catalog_setup_zip, args.catalog_setup_sha256,
          credential_setup_zip=args.credential_setup_zip, credential_setup_sha256=args.credential_setup_sha256,
          windows_preview_dir=args.windows_preview_dir)
