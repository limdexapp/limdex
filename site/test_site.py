"""Offline link and release checks. Run from the site folder."""
import hashlib
import posixpath
import json
import sys
import re
import tempfile
import unittest
from html.parser import HTMLParser
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
from zipfile import ZipFile

import build


def extension_zip(commit, version="1.0", manifest_version="1.0"):
    buf = BytesIO()
    with ZipFile(buf, "w") as archive:
        archive.writestr("BUILD.json", json.dumps({"commit": commit, "version": version}))
        archive.writestr("manifest.json", json.dumps({"version": manifest_version}))
    return buf.getvalue()


class Document(HTMLParser):
    def __init__(self, file):
        super().__init__()
        self.ids = []
        self.links = []
        self.headings = []
        self.captures = []
        self.html = file.read_text(encoding="utf8")
        self.feed(self.html)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "link" and attrs.get("rel") == "canonical":
            return  # Checked alongside the Open Graph address.
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "h1":
            self.headings.append(tag)
        if tag == "img" and not {"alt", "height", "width"}.issubset(attrs):
            raise ValueError("Image needs a description and dimensions")
        if tag == "img" and attrs.get("src", "").endswith(".webp"):
            self.captures.append(attrs)
        for key in ("src", "href", "srcset", "data-light-href", "data-dark-src", "data-light-src"):
            if key in attrs:
                self.links.append(urlsplit(attrs[key]))


def resolve(name, path):
    return posixpath.normpath(posixpath.join(posixpath.dirname(name), path)) if path else name


class SiteTests(unittest.TestCase):
    def test_local_setup_downloads_are_explicit_and_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            output = folder / "dist"
            manifest = {}
            for key in ("trades-x64", "trades-x86", "market-x64", "market-x86"):
                name = f"limdex-{key}-setup.exe"
                data = key.encode()
                (folder / name).write_bytes(data)
                manifest[key] = dict(filename=name, version="0.9.8", commit="a"*40,
                                     sha256=hashlib.sha256(data).hexdigest())
            record = folder / "installers.json"
            record.write_text(json.dumps(manifest))
            with patch.object(build, "OUTPUT", output):
                build.build(windows_preview_dir=folder)
                page = (output / "downloads.html").read_text(encoding="utf8")
                self.assertEqual(page.count("Verify this installer"), 2)
                self.assertEqual(page.count("v0.9.8"), 2)
                for key, item in manifest.items():
                    attribute = "href" if key.endswith("x64") else "data-local-x86"
                    self.assertIn(f'{attribute}="downloads/{item["filename"]}"', page)
                    self.assertIn(item["sha256"], page)
                    self.assertEqual((output/"downloads"/item["filename"]).read_bytes(), key.encode())
                (folder / manifest["market-x86"]["filename"]).write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                    build.build(windows_preview_dir=folder)
                self.assertEqual((output / "downloads.html").read_text(encoding="utf8"), page)
                manifest["market-x86"]["commit"] = "b"*40
                record.write_text(json.dumps(manifest))
                with self.assertRaisesRegex(ValueError, "Mixed preview"):
                    build.build(windows_preview_dir=folder)
                self.assertNotIn("data-local-x86", build.downloads())

    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.dist = Path(temp.name)
        with patch.object(build, "OUTPUT", cls.dist):
            build.build()
        cls.pages = {f.relative_to(cls.dist).as_posix(): Document(f) for f in cls.dist.rglob("*.html")}

    def test_zip_checksum_uses_lf_on_all_platforms(self):
        with patch.object(sys, "path", [str(build.ROOT.parent), *sys.path]):
            from tools import package_site
        with tempfile.TemporaryDirectory() as tmp, patch.object(package_site, "ARTIFACTS", Path(tmp)):
            package_site.package("site", {"index.html": b"fixture"}, "a" * 40)
            digest = hashlib.sha256((Path(tmp) / "site.zip").read_bytes()).hexdigest()
            self.assertEqual((Path(tmp) / "site.zip.sha256").read_bytes(), f"{digest}  site.zip\n".encode())
            with patch("time.time", return_value=2_000_000_000):
                package_site.package("site", {"index.html": b"fixture"}, "a" * 40)
            self.assertEqual(digest, hashlib.sha256((Path(tmp) / "site.zip").read_bytes()).hexdigest())

    def test_static_text_matches_git_blobs_after_windows_checkout(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "copy"
            for name in ("LICENSE", "OFL.txt", "mark.svg", "palette.css", "review.webp"):
                source = Path(tmp) / name
                for newline in (b"\n", b"\r\n"):
                    with self.subTest(name=name, newline=newline):
                        data = b"first " + newline + b"last  " + newline + newline
                        source.write_bytes(data)
                        build.copy_static(source, target)
                        expected = data if name.endswith(".webp") else b"first \nlast  \n\n"
                        self.assertEqual(target.read_bytes(), expected)

    def test_distribution_includes_license_notices(self):
        for source, destination in [
            (build.ROOT.parent / "LICENSE", "LICENSE.txt"),
            (build.ROOT / "assets/OFL.txt", "assets/OFL.txt"),
        ]:
            self.assertEqual((self.dist / destination).read_bytes(), source.read_bytes().replace(b"\r\n", b"\n"))

    def test_age_terms_and_privacy_are_reachable_everywhere(self):
        for name, page in self.pages.items():
            with self.subTest(page=name):
                footer = page.html.split("<footer>")[1].split("</footer>")[0]
                links = {resolve(name, href) for href in re.findall(r'href="([^"]+)"', footer)}
                self.assertTrue({"docs-privacy-policy.html", "docs-terms.html"} <= links)
                self.assertIn("13+", footer)
        for name in ["docs-privacy-policy.html", "docs-terms.html"]:
            html = self.pages[name].html
            for phrase in ["Limdex maintainer in North Carolina", "mailto:privacy@limdex.app",
                           "Effective ", "13–17", "parent or legal guardian", "under 13"]:
                self.assertIn(phrase, html)
        privacy = self.pages["docs-privacy-policy.html"].html
        for phrase in ["15-minute", "365 days", "30 additional days", "Do Not Track",
                       "access, correction or deletion", "docs-privacy.html#part-4"]:
            self.assertIn(phrase, privacy)
        terms = self.pages["docs-terms.html"].html
        for path in build.NOTICES:
            self.assertIn(f'href="{path}"', terms)
            self.assertTrue((self.dist / path).is_file())
        credits = (self.dist / "ATTRIBUTION.txt").read_text(encoding="utf8")
        self.assertIn("third-party artwork", credits)
        self.assertIn("assets/OFL.txt", credits)
        self.assertNotIn("../", credits)
        self.assertIn("under 18", terms)
        for name, page in self.pages.items():
            self.assertNotIn("18+", page.html, name)
            self.assertIn('docs.html#part-4">Licenses</a>', page.html, name)
        section = self.pages["docs.html"].html.split('id="part-4"')[1].split("</section>")[0]
        for name in ("Manrope", *build.NOTICES):
            self.assertIn(name, section)
        self.assertEqual(self.pages["downloads.html"].html.count(">Terms (13+)</a>"), 1)

    def test_product_leads_and_companion_boundaries(self):
        for product, stem in [("trade-bot", "trade-send"), ("rolimons", "market-post")]:
            html = self.pages[product + ".html"].html
            self.assertIn(f'data-theme-image="{stem}"', html)
            self.assertIn(f'data-light-href="assets/{stem}-light.webp"', html)
        catalog = self.pages["catalog.html"].html
        self.assertIn('data-theme-image="catalog-filters"', catalog)
        self.assertIn('id="catalog-results"', catalog)
        self.assertIn("Add filters to Rolimon’s", catalog)
        for asset in ("popup.webp", "popup-light.webp"):
            self.assertEqual((self.dist / "assets" / asset).read_bytes(), (build.ROOT / "assets" / asset).read_bytes())
        for name in ("docs-catalog.html", "docs-privacy-policy.html", "downloads.html"):
            self.assertIn('href="catalog-privacy.html"', self.pages[name].html)
        for name in ("docs-catalog.html", "extensions.html", "docs-privacy-policy.html", "downloads.html"):
            self.assertNotIn('href="https://addons.mozilla.org', self.pages[name].html)
        for name in ("docs-catalog.html", "extensions.html", "downloads.html"):
            self.assertIn(f'href="{build.CHROME_STORE}"', self.pages[name].html)
        downloads = self.pages["downloads.html"].html
        self.assertIn(build.store_versions(), downloads)
        self.assertNotIn("Build for Chrome", downloads)
        self.assertNotIn("Developer mode", downloads)

    def test_header_icons_and_wave_reveal(self):
        self.assertEqual(build.COMMUNITY["Discord"], "https://discord.gg/fBh9XFJJyP")
        for name, page in self.pages.items():
            header = page.html.split("<header>", 1)[1].split("</header>", 1)[0]
            if name == "docs-terms.html":
                self.assertNotIn("socials", header)
                continue
            for label, url in {**build.COMMUNITY, "GitHub": build.GITHUB + "limdex"}.items():
                self.assertIn(f'href="{url}" aria-label="{label}" title="{label}"><svg', header)
            if not name.startswith("docs") and name != "catalog-privacy.html":
                self.assertEqual(page.html.count('class="wave-light"'), 1)
                self.assertIn('<use href="#waves"/>', page.html)

    def test_share_cards_have_a_public_url_and_packaged_image(self):
        image = (self.dist / "assets" / build.SHARE_IMAGE).read_bytes()
        self.assertEqual(image[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual((int.from_bytes(image[16:20]), int.from_bytes(image[20:24])), (1200, 630))
        for name, page in self.pages.items():
            if name.startswith("docs") or name == "catalog-privacy.html":
                self.assertNotIn('property="og:', page.html)
                self.assertNotIn("discord.gg/", page.html.split("<main", 1)[1])
                continue
            path = build.product_slug(name.removesuffix("index.html").removesuffix(".html"))
            self.assertIn(f'rel="canonical" href="https://limdex.app/{path}"', page.html)
            self.assertIn(f'property="og:url" content="https://limdex.app/{path}"', page.html)
            self.assertIn(f'property="og:image" content="https://limdex.app/assets/{build.SHARE_IMAGE}"', page.html)
            self.assertIn('name="twitter:card" content="summary_large_image"', page.html)
            self.assertEqual(page.html.count('href="https://discord.gg/'), 1)
            self.assertIn(f'href="{build.COMMUNITY["Discord"]}" aria-label="Discord"', page.html)

    def test_policy_destinations_only_allow_exact_matches(self):
        for path in build.POLICY_LINKS | build.NOTICES:
            self.assertIn(f'href="{path}"', build.inline(f"[Label]({path})"))
        for path in ["mailto:someone@example.com", "mailto:privacy@limdex.app?bcc=elsewhere",
                     "https://adurite.com/terms-of-service/other", "https://www.cloudflare.com.evil.invalid/",
                     "../ATTRIBUTION.txt", "file:///LICENSE.txt", "javascript:alert"]:
            with self.subTest(path=path), self.assertRaises(ValueError):
                build.inline(f"[Label]({path})")

    def test_header_policy_and_direct_file_fallback(self):
        headers = (self.dist / "_headers").read_text(encoding="utf8")
        self.assertIn("Content-Security-Policy: " + build.CSP + "; frame-ancestors 'none'", headers)
        for directive in ["default-src 'none'", "connect-src 'none'", "script-src 'self'", "style-src 'self'",
                          "base-uri 'none'", "form-action 'none'", "worker-src 'none'"]:
            self.assertIn(directive, build.CSP)
        self.assertNotIn("unsafe-", headers)
        for header in ["X-Frame-Options: DENY", "X-Content-Type-Options: nosniff", "Referrer-Policy: no-referrer"]:
            self.assertIn(header, headers)
        for page in self.pages.values():
            self.assertIn(f'<meta http-equiv="Content-Security-Policy" content="{build.CSP}">', page.html)
            self.assertLess(page.html.index(build.CSP), page.html.index("<script"))
            self.assertNotRegex(page.html, r"\s(?:style|on\w+)=|<style\b|<script(?! src=)")

    def test_reject_invalid_routes_and_release_records_before_output(self):
        for record, key, value in [
            (build.GUIDES[0], "id", "../outside"),
            (build.PRODUCTS[0], "repo", "limdex-market"),
            (build.RELEASES["limdex-market"], "filename_x86", "different.zip"),
            (build.RELEASES["limdex-market"], "helper_commit", "../main"),
            (build.RELEASES["limdex-trades"], "commit", "../main"),
            (build.RELEASES["limdex-catalog"], "filename", "../archive.zip"),
        ]:
            with self.subTest(key=key), patch.dict(record, {key: value}), self.assertRaises(ValueError):
                build.validate_content()

    def test_product_text_is_escaped(self):
        with patch.dict(build.PRODUCTS[0], name="<em>Trades</em>", job='"<job>"', headline="<title>"):
            self.assertIn("&lt;em&gt;Trades&lt;/em&gt;", build.home())
            self.assertNotIn("<job>", build.home())
            self.assertIn("&lt;em&gt;Trades&lt;/em&gt;", build.product(build.PRODUCTS[0]))
            self.assertIn("&lt;em&gt;Trades&lt;/em&gt;", build.downloads())

    def test_screenshot_catalog_is_explicit(self):
        with self.assertRaisesRegex(ValueError, "Unknown screenshot"):
            build.still("unknown")
        store = build.still("store-export")
        self.assertIn('class="native-popup"', store)
        self.assertNotIn('class="shot', store)
        self.assertIn('data-light-href="assets/store-export-light.webp"', store)

    def test_catalog_popups_are_never_expandable(self):
        for name, page in self.pages.items():
            shots = re.findall(r'<a\b[^>]*class="[^"]*\bshot\b[^"]*"[^>]*>.*?</a>', page.html, re.S)
            for shot in shots:
                with self.subTest(page=name):
                    self.assertNotRegex(shot, r'assets/(?:popup|store-export)(?:-light)?\.webp')
        for stem in ("popup", "store-export"):
            markup = build.still(stem)
            self.assertIn('class="native-popup"', markup)
            self.assertIn(f'data-theme-image="{stem}"', markup)
            self.assertIn(f'data-light-href="assets/{stem}-light.webp"', markup)
            self.assertNotIn('<a ', markup)

    def test_styles_use_shared_palette_without_theme_drift(self):
        css = (build.ROOT / "style.css").read_text(encoding="utf8")
        palette = (build.ROOT / "assets/palette.css").read_text(encoding="utf8")
        for token in ("bg", "panel", "card", "border", "text", "muted", "accent", "selected", "action-primary"):
            self.assertRegex(palette, rf"--{token}\s*:")
            self.assertNotRegex(css, rf"--{token}\s*:")
        self.assertNotRegex(css, r"(?i)#[0-9a-f]{3,8}\b|\b(?:rgb|hsl)a?\(")
        self.assertNotIn("--blue", css)
        self.assertNotIn("--sky", css)
        self.assertIn('getPropertyValue("--bg")', (build.ROOT / "theme.js").read_text(encoding="utf8"))

    def test_reject_non_site_assets(self):
        for name in ["../products.json", "/etc/passwd", ".env", "notes.txt", "hidden.js"]:
            with self.assertRaisesRegex(ValueError, "Unexpected asset"):
                build.asset_path(name)

    def test_local_links_and_anchors(self):
        for name, page in self.pages.items():
            self.assertEqual(len(page.ids), len(set(page.ids)), name)
            self.assertEqual(len(page.headings), 1, name)
            for link in page.links:
                if link.scheme:
                    self.assertTrue(link.geturl().startswith(build.GITHUB) or
                                    link.geturl() in build.POLICY_LINKS or
                                    link.geturl() in build.COMMUNITY.values() or
                                    link.geturl() in (build.CHROME_STORE, build.FIREFOX_STORE), link.geturl())
                    continue
                file = resolve(name, link.path)
                self.assertFalse(file.startswith(("../", "/")), (name, file))
                self.assertTrue((self.dist / file).is_file(), (name, link))
                if link.fragment:
                    self.assertIn(link.fragment, self.pages[file].ids, (name, file))

    def test_every_page_is_reachable(self):
        seen = set()
        queue = ["index.html"]
        while queue:
            name = queue.pop()
            if name in seen:
                continue
            seen.add(name)
            queue.extend(resolve(name, link.path) for link in self.pages[name].links
                         if resolve(name, link.path) in self.pages)
        self.assertEqual(seen, set(self.pages))

    def test_product_and_release_pairing(self):
        self.assertEqual({p["repo"] for p in build.PRODUCTS}, set(build.RELEASES))
        for product in build.PRODUCTS:
            self.assertIn(product["id"] + ".html", self.pages)
            release = build.RELEASES[product["repo"]]
            self.assertRegex(release["commit"], r"^[a-f0-9]{40}$")
            self.assertRegex(release["version"], r"^\d+\.\d+\.\d+$")
            self.assertTrue(release["filename"].endswith(".zip"))
            key = product["id"]
            self.assertIn("downloads.html#" + build.product_slug(key), [link.geturl() for link in self.pages[build.product_slug(key) + ".html"].links])
            row = self.pages["downloads.html"].html.split(f'<section id="{key}"', 1)[1].split("</section>", 1)[0]
            section = 3 if key == "catalog" else 4
            guide = "catalog" if key == "catalog" else "install"
            if key != "catalog":
                self.assertIn(f'href="docs-source.html#part-{section}"', row)
            setup = f'docs-{guide}.html' + ('' if key == 'catalog' else f'?product={key}')
            self.assertIn(f'href="{setup}"', row)
            if key == "catalog":
                self.assertNotIn("Companion source", row)
                self.assertEqual(row.count(build.CHROME_STORE), 1)
                self.assertEqual("Connect to Market" in row, bool(build.CONNECTED_BROWSERS))
            else:
                self.assertIn(build.GITHUB + product["repo"] + "/tree/" + release["commit"], row)
            self.assertIn(release["version"], row)
            if key != "catalog":
                self.assertIn(release["filename"] + ".sha256", row)

    def test_retired_releases_are_not_download_targets(self):
        self.assertNotIn("download href=", self.pages["downloads.html"].html)
        for page in self.pages.values():
            for link in page.links:
                self.assertNotRegex(link.path, r"/releases/(tag|download)/")
                if link.hostname == "github.com" and link.geturl() not in build.POLICY_LINKS:
                    self.assertIn(link.path.split("/")[2], {"limdex", "limdex-market", "limdex-trades", "limdex-catalog"})

    def test_packaged_site_offers_only_the_verified_helper_zip(self):
        record = build.RELEASES["limdex-market"]
        fixture = extension_zip(record["helper_commit"])
        digest = hashlib.sha256(fixture).hexdigest()
        with tempfile.TemporaryDirectory() as td, patch.dict(record, helper_sha256=digest):
            folder = Path(td)
            package = folder / "adurite-helper.zip"
            package.write_bytes(fixture)
            dist = folder / "site"
            with patch.object(build, "OUTPUT", dist):
                build.build(adurite_zip=package)
                target = "downloads/" + package.name
                for page in ("downloads.html", "extensions.html"):
                    doc = Document(dist / page)
                    self.assertEqual([link.path for link in doc.links if link.path.endswith(".zip")], [target])
                    self.assertIn("Download ZIP", doc.html)
                    self.assertIn('href="docs-adurite.html#adurite-helper-guide"', doc.html)
                self.assertIn(digest, (dist / "docs-adurite.html").read_text(encoding="utf8"))
                for page in ("downloads.html", "extensions.html"):
                    doc = Document(dist / page)
                    self.assertIn(build.CHROME_STORE, doc.html)
                self.assertEqual((dist / target).read_bytes(), fixture)
                package.write_bytes(b"tampered")
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    build.build(adurite_zip=package)
                self.assertEqual((dist / target).read_bytes(), fixture)
                build.build()
                self.assertFalse((dist / target).exists())

    def test_desktop_update_controls_and_recovery(self):
        updates = self.pages["docs-updates.html"].html
        self.assertIn("manual update from 0.2.2", updates)
        self.assertIn("may miss version 0.2.3", updates)
        self.assertIn('href="downloads.html"', updates)
        for text in ("Check for updates", "Build update", "Restart and update", "Limdex-recovery-"):
            self.assertIn(text, updates)
        self.assertIn("12 hours", self.pages["docs-privacy.html"].html)

    def test_optional_integrations_explain_folder_requirements(self):
        privacy = self.pages["docs-privacy.html"].html
        for text in ('href="docs-credential-sync.html#credential-sync-setup"', "active sync are separate",
                     "On a fresh install, services and automatic sync start off"):
            self.assertIn(text, privacy)
        self.assertIn("Requires Trades, Market and Catalog", self.pages["docs-source.html"].html)

    def test_reviewed_zip_digest_cannot_override_stale_extension_metadata(self):
        for repo, key, arg, filename in (
            ("limdex-market", "helper_sha256", "adurite_zip", "adurite-helper.zip"),
        ):
            record = build.RELEASES[repo]
            for fixture, reason in (
                (extension_zip("0" * 40), "source revision"),
                (extension_zip(record.get("helper_commit", record["commit"]), "1.0", "1.1"), "version"),
                (b"invalid", "metadata"),
            ):
                with self.subTest(repo=repo, reason=reason), tempfile.TemporaryDirectory() as td:
                    archive = Path(td) / filename
                    archive.write_bytes(fixture)
                    dist = Path(td) / "dist"
                    with patch.dict(record, {key: hashlib.sha256(fixture).hexdigest()}), patch.object(build, "OUTPUT", dist):
                        with self.assertRaisesRegex(ValueError, reason):
                            build.build(**{arg: archive})
                    self.assertFalse(dist.exists())

    def test_manual_catalog_archives_cannot_be_published(self):
        for name in ("rolimons-extension.zip", build.RELEASES["limdex-catalog"]["filename"]):
            with self.assertRaisesRegex(ValueError, "Adurite Helper"):
                build.build(adurite_zip=Path(name))

    def test_windows_downloads_require_the_configured_worker(self):
        page = self.pages["downloads.html"].html
        self.assertNotIn("/windows/", page)
        self.assertNotIn("data-package", page)
        for repo, key in (("limdex-market", "rolimons"), ("limdex-trades", "trade-bot")):
            row = page.split(f'<section id="{key}"', 1)[1].split("</section>", 1)[0]
            self.assertIn('data-revision="' + build.RELEASES[repo]["commit"] + '"', row)
            self.assertIn("data-requirements", row)
            self.assertIn("data-build", row)
            release = build.RELEASES[repo]
            expected_revision = release.get("windows_commit", release["commit"])
            self.assertIn('data-windows-revision="' + expected_revision + '"', row)
            self.assertIn("data-zip-check", row)
            self.assertIn("Show Windows build steps", row)
            self.assertIn(f'href="#build-{key}" data-build', row)
            self.assertEqual(row.count(' data-build>'), 1)
            self.assertIn(f'id="build-{key}" class="build-panel"', row)
            self.assertIn('data-build-heading', row)
            self.assertIn('class="build-script"', row)
            self.assertNotIn(f'id="build-details-{key}"', row)

    def test_windows_zip_cannot_be_bundled(self):
        for project in ("limdex-market", "limdex-trades"):
            with self.assertRaisesRegex(ValueError, "Adurite Helper"):
                build.build(adurite_zip=Path(build.RELEASES[project]["filename"]))

    def test_output_is_replaced_and_unreferenced_assets_are_omitted(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "dist"
            output.mkdir()
            (output / "obsolete.html").touch()
            with patch.object(build, "OUTPUT", output):
                build.build()
            self.assertFalse((output / "obsolete.html").exists())
            referenced = {resolve(name, link.path) for name, page in self.pages.items() for link in page.links}
            referenced.update(urlsplit(url).path.lstrip("/") for page in self.pages.values()
                              for url in re.findall(r'property="og:image" content="([^"]+)"', page.html))
            for asset in (output / "assets").iterdir():
                if asset.name != "OFL.txt":
                    self.assertIn("assets/" + asset.name, referenced)

    def test_guide_search_and_section_links_agree(self):
        script = (self.dist / "search.js").read_text(encoding="utf8")
        index = json.loads(script.partition("=")[2].strip().removesuffix(";"))
        anchors = {name + "#" + anchor for name, doc in self.pages.items()
                   if name.startswith("docs") or name == "catalog-privacy.html"
                   for anchor in re.findall(r'<h2 id="([a-z0-9-]+)" tabindex="-1"', doc.html)}
        self.assertEqual(anchors, {row[0] for row in index})
        self.assertEqual(len(anchors), len(index))
        self.assertTrue(all(text and "](" not in text for _, _, _, text in index))

    def test_unique_titles_and_no_external_assets(self):
        titles = set()
        for page in self.pages.values():
            title, = re.findall(r"<title>(.*?)</title>", page.html)
            self.assertIn("Limdex", title)
            titles.add(title)
            self.assertNotRegex(page.html, r'(src|srcset)="(https?:)?//')
        self.assertEqual(len(titles), len(self.pages) - 2)
        expected = {"index", "trade-bot", "rolimons", "catalog", "downloads", "docs",
                    "docs-install", "docs-trade-bot", "docs-rolimons", "docs-catalog", "docs-shortcuts",
                    "docs-privacy", "docs-terms", "docs-adurite", "docs-privacy-policy", "docs-updates", "docs-troubleshooting", "docs-architecture", "docs-source"}
        expected.update({"extensions", "catalog-privacy", "trades", "market", "docs-credential-sync"})
        nested = {"market/adurite-deals/index.html", "market/ad-poster/index.html",
                  "market/trade-alerts/index.html", "trades/upgrade-finder/index.html",
                  "trades/downgrade-finder/index.html"}
        self.assertEqual(set(self.pages), {name + ".html" for name in expected} | nested)

    def test_product_urls_and_legacy_bookmarks(self):
        redirects = (self.dist / "_redirects").read_text().splitlines()
        for old, slug in (("trade-bot", "trades"), ("rolimons", "market")):
            current = self.pages[slug + ".html"]
            self.assertEqual(self.pages[old + ".html"].html, current.html)
            self.assertIn(f'rel="canonical" href="https://limdex.app/{slug}"', current.html)
            for suffix in ("", ".html", "/"):
                self.assertIn(f"/{old}{suffix} /{slug} 301", redirects)
            for page, doc in self.pages.items():
                if page != "docs-terms.html":
                    self.assertNotIn(old + ".html", [resolve(page, link.path) for link in doc.links if link.path])
                    self.assertNotIn(f'downloads.html#{old}"', doc.html)
            for anchor in (slug, old):
                self.assertIn(anchor, self.pages["downloads.html"].ids)

    def test_downloads_keep_the_original_product_links_and_real_actions(self):
        html = self.pages["downloads.html"].html
        self.assertNotIn("beta", html.lower())
        self.assertIn('id="access"', html)
        self.assertEqual(html.count('role="tab"'), 3)
        for p in build.PRODUCTS:
            key = p["id"]
            self.assertIn(f'id="get-{key}" role="tab" aria-controls="{key}" href="#{build.product_slug(key)}"', html)
            section = html.split(f'<section id="{key}"', 1)[1].split("</section>", 1)[0]
            self.assertIn(f'aria-labelledby="get-{key}"', section)
            self.assertNotIn('class="shot ', section)
            self.assertEqual(section.count("<details"), 0 if key == "catalog" else 1)
            self.assertNotIn("download href=", section)
            if key != "catalog":
                self.assertIn("64-bit Windows with Git and 64-bit Python 3.12", section)
                self.assertIn("Builds are unsigned", section)
                record = build.RELEASES[p["repo"]]
                for text in ["Visual C++ v14 x64", "WebView2 Evergreen", record["executable"], record["folder"]]:
                    self.assertIn(text, section)
                overview = section.split('class="build-panel"', 1)[0]
                self.assertIn('value="x64" checked>64-bit</label>', overview)
                self.assertIn('value="x86">32-bit</label>', overview)
                self.assertIn('>Installation help</a>', overview)
                for extra in ("<h2>", "data-x86-only", "Visual C++", "WebView2", "Verify this ZIP",
                              "Keyboard shortcuts", "Update or roll back", "Source code", "Terms (13+)"):
                    self.assertNotIn(extra, overview)
                for text in ["Source build", "Visual C++ v14 x86",
                             record["filename_x86"] + ".sha256"]:
                    self.assertIn(text, section)
                self.assertIn("Get-FileHash -Algorithm SHA256 .\\" + record["filename_x86"], section)
            else:
                self.assertNotIn('type="radio"', section)

    def test_extensions_section_and_revisions(self):
        html = self.pages["downloads.html"].html
        self.assertIn("Optional browser extensions", html)
        for anchor in ("extensions", "credential-sync", "adurite-helper"):
            self.assertIn(anchor, self.pages["downloads.html"].ids)
        self.assertNotIn("Extension source", html)
        self.assertIn('<details class="helpers" open>', html)
        self.assertIn("Windows current-user DPAPI", self.pages["docs-privacy.html"].html)
        helpers = html.split('<details class="helpers"', 1)[1].split("</details>", 1)[0]
        self.assertEqual(re.findall(r"<h3(?: [^>]*)?>([^<]+)</h3>", helpers), ["Limdex Catalog", "Adurite Helper", "Credential Sync"])
        self.assertEqual('href="docs-catalog.html#part-3"' in helpers, bool(build.CONNECTED_BROWSERS))
        for path in ("#catalog", "docs-credential-sync.html#credential-sync-setup", "docs-adurite.html#adurite-helper-guide"):
            self.assertIn(f'href="{path}"', helpers)
        for page in self.pages.values():
            self.assertNotRegex(page.html, r"(?i)wow64|native 32-bit windows|\]\(downloads\.html")

    def test_trades_first_launch_leads_to_inventory_setup(self):
        install = self.pages["docs-install.html"].html
        self.assertIn('href="docs-trade-bot.html#part-1"', install)
        start = self.pages["docs-trade-bot.html"].html.split('id="part-1"', 1)[1].split("</section>", 1)[0]
        actions = [start.index(build.inline(label)) for label in
                   ("`Add Roblox ID`", "`Save changes`", "`Refresh`")]
        self.assertEqual(actions, sorted(actions))
        self.assertIn('href="docs-trade-bot.html#part-1"', self.pages["docs-troubleshooting.html"].html)

    def test_market_connection_guide_and_offline_fallbacks(self):
        start = self.pages["docs.html"].html
        self.assertIn("puzzle piece", start)
        self.assertIn("Check Market connections", start)
        connections = start.split('id="part-3"', 1)[1].split('id="part-4"', 1)[0]
        for word in ("Detected", "Waiting for Chrome", "Ready", "puzzle piece"):
            self.assertIn(word, connections)
        self.assertNotIn(build.inline("`Settings` → `Extensions`"), connections)
        self.assertIn(build.inline("open `Extensions`"), connections)
        market = self.pages["docs-rolimons.html"].html
        self.assertIn("regular homepage", market)
        helper = self.pages["docs-adurite.html"].html
        self.assertIn("Highlight matching listings in deal alerts", helper)
        self.assertIn("plain links", helper)
        catalog = self.pages["docs-catalog.html"].html
        self.assertIn("Adurite Deals → Catalog → Catalog import", catalog)
        self.assertIn("This replaces the selected targets", catalog)
        self.assertIn("exact exported IDs", catalog)
        privacy = self.pages["docs-privacy.html"].html
        for word in ("127.0.0.1:5100", "alarms", "start off"):
            self.assertIn(word, privacy)
        for page in self.pages.values():
            self.assertNotIn("Use Adurite Helper links", page.html)
            self.assertNotIn(build.inline("`Adurite Deals` → `Extension`"), page.html)

    def test_adurite_helper_is_optional_and_verified_independently(self):
        record = build.RELEASES["limdex-market"]
        fixture = extension_zip(record["helper_commit"])
        digest = hashlib.sha256(fixture).hexdigest()
        with tempfile.TemporaryDirectory() as td, patch.dict(record, helper_sha256=digest, commit="f" * 40):
            archive = Path(td) / "adurite-helper.zip"
            target = "downloads/" + archive.name
            dist = Path(td) / "site"
            archive.write_bytes(fixture)
            with patch.object(build, "OUTPUT", dist):
                build.build(adurite_zip=archive)
                doc = Document(dist / "downloads.html")
                self.assertEqual([link.path for link in doc.links if link.path.endswith(".zip")], [target])
                self.assertIn(digest, doc.html)
                self.assertLess(doc.html.index(build.CHROME_STORE), doc.html.index(target))
                self.assertEqual((dist / target).read_bytes(), fixture)
                source = Document(dist / "docs-source.html").html
                self.assertIn(f'git switch --detach {record["helper_commit"]}', source)
                self.assertNotIn(f'/tree/{record["commit"]}/adurite-extension', doc.html)
                archive.write_bytes(b"corrupt")
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    build.build(adurite_zip=archive)
                self.assertEqual((dist / target).read_bytes(), fixture)
                build.build()
                self.assertFalse((dist / target).exists())

    def test_build_and_install_guides_cover_both_architectures(self):
        install = self.pages["docs-install.html"].html
        source = self.pages["docs-source.html"].html
        self.assertIn("node --test test/*.test.js", source)
        self.assertIn("tools/build_curl_x86.py", source)
        for arch in ("x86", "x64"):
            self.assertIn("tools/release_env.py --arch " + arch, source)
            for repo in ("limdex-trades", "limdex-market"):
                release = build.RELEASES[repo]
                self.assertIn(release["filename_x86" if arch == "x86" else "filename"], install)
                self.assertIn("tools/prepare_release.py --exe " + release["executable"] + " --arch " + arch, source)

    def test_shortcuts_in_search_downloads_and_workflows_match(self):
        self.assertEqual(set(build.SHORTCUTS), {p["id"] for p in build.PRODUCTS})
        script = (self.dist / "search.js").read_text(encoding="utf8")
        index = json.loads(script.partition("=")[2].strip().removesuffix(";"))
        guide = self.pages["docs-shortcuts.html"].html
        downloads = self.pages["downloads.html"].html
        for i, p in enumerate(build.PRODUCTS, 1):
            key = p["id"]
            href = f"docs-shortcuts.html#part-{i}"
            product = downloads.split(f'<section id="{key}"', 1)[1].split("</section>", 1)[0]
            self.assertNotIn(href, product)
            self.assertIn(href, self.pages[f"docs-{key}.html"].html)
            rows = build.shortcut_list(key)
            self.assertNotIn(rows, product)
            self.assertIn(rows, guide)
            target, = [row for row in index if row[0] == href]
            self.assertEqual(target[2], p["name"])
            for binding, action in build.SHORTCUTS[key]:
                self.assertIn(binding + " " + build.plain(action), target[3])
                self.assertIn(build.inline(action), rows)
        self.assertIn("Open an editable copy", dict(build.SHORTCUTS["trade-bot"])["Ctrl+D"])
        self.assertIn("immediately", dict(build.SHORTCUTS["rolimons"])["Ctrl+D"])
        self.assertNotIn("Ctrl+D", dict(build.SHORTCUTS["catalog"]))

    def test_release_digests_and_integrity_commands(self):
        html = self.pages["downloads.html"].html
        for repo, release in build.RELEASES.items():
            self.assertIn(release["commit"], html)
            if repo == "limdex-catalog":
                self.assertNotIn(release["filename"], html)
                self.assertIn(build.CHROME_STORE, html)
                continue
            self.assertIn("Get-FileHash -Algorithm SHA256 .\\" + release["filename"], html)

    def test_only_the_initial_preview_on_the_home_product_extension_and_feature_pages_loads_eagerly(self):
        for name, page in self.pages.items():
            for image in page.captures:
                with self.subTest(page=name, image=image["src"]):
                    self.assertTrue((self.dist / resolve(name, image["src"])).is_file())

    def test_every_capture_has_a_static_alternative(self):
        combined = "".join(page.html.replace("../../assets/", "assets/") for page in self.pages.values())
        for stem, data in build.IMAGES.items():
            self.assertTrue(data["caption"])
            self.assertIn(f'assets/{stem}.webp', combined)
            self.assertIn(f'assets/{stem}-light.webp', combined)
            self.assertTrue((self.dist / f"assets/{stem}.webp").is_file())
            self.assertTrue((self.dist / f"assets/{stem}-light.webp").is_file())
        home = self.pages["index.html"].html
        self.assertNotIn("<video", home)
        self.assertIn("media-src 'self'", build.CSP)
        for key, entries in build.WALKS.items():
            html = self.pages[key + ".html"].html
            self.assertEqual(html.count("<video muted loop playsinline"), len(entries))
            self.assertNotIn("<video controls", html)
            for stem, _, _ in entries:
                for theme in ("light", "dark"):
                    self.assertIn(f'data-{theme}-src="assets/{stem}-{theme}.webm"', html)
                    for suffix in ("webm", "webp"):
                        self.assertTrue((self.dist / f"assets/{stem}-{theme}.{suffix}").is_file())

    def test_public_copy_example_and_setup_are_available_offline(self):
        deals = self.pages["market/adurite-deals/index.html"].html
        alerts = self.pages["market/trade-alerts/index.html"].html
        self.assertIn("$3 per 1,000", deals)
        self.assertIn("$36", deals)
        self.assertIn("50% extra", alerts)
        self.assertIn("4,000", alerts)
        self.assertIn('href="../../docs-rolimons.html#part-6"', deals)
        guide = self.pages["docs-rolimons.html"].html
        for control in ("Public UAID only", "Item history"):
            self.assertIn(build.inline(f"`{control}`"), guide)

    def test_item_data_credit_is_separate_from_the_screenshot_link(self):
        for key, image in build.IMAGES.items():
            html = build.still(key)
            if key not in {"popup", "store-export"}:
                description = ("Send / Inventory \u00b7 " if key == "trades-inventory" else "") + image["caption"]
                self.assertIn(f'data-description="{build.escape(description)}"', html)
                self.assertIn(f'aria-label="Enlarge screenshot. {build.escape(description)}"', html)
                self.assertNotIn("shot-meta", html)
            else:
                self.assertIn('class="native-popup"', html)
            self.assertNotRegex(html, r"Data from\s+Ro\w+")
            self.assertIn(f'data-light-href="assets/{key}-light.webp"', html)

    def test_trade_alerts_image_description_preserves_context(self):
        html = build.feature_page("trade-alerts")
        self.assertIn("Trade Alerts \u00b7 Wanted \u00b7 50% extra allows 12,000 total. Alerts stopped.", html)
        self.assertNotIn(" ? ", html)

    def test_credit_stays_out_of_the_footer_and_image_viewer(self):
        for name, page in self.pages.items():
            self.assertNotRegex(page.html, r"Data from\s+Ro\w+", name)
            self.assertNotIn("19 Dec 2026", page.html, name)
            self.assertIn('docs.html#part-4">Licenses</a>', page.html, name)

    def test_feature_navigation_and_static_examples(self):
        for slug, feature in build.FEATURES.items():
            key = feature["product"]
            route = build.feature_path(slug)
            html = self.pages[route].html
            self.assertIn(f'href="../../{build.product_slug(key)}.html" aria-current="true"', html)
            self.assertIn(f'href="../../downloads.html#{build.product_slug(key)}">Get ', html)
            self.assertIn(f'href="../../docs-{key}.html#part-{feature["guide"]}"', html)
            self.assertIn(f'href="../../{build.product_slug(key)}.html"', html)
            self.assertIn('class="shot ad-poster"' if slug == "ad-poster" else 'class="feature-example"', html)
            self.assertIn('id="amount"', html)
        for k, v in [("product", "../x"), ("guide", -1), ("label", "invalid")]:
            with patch.dict(build.FEATURES["trade-alerts"], {k: v}), self.assertRaises(ValueError):
                build.validate_content()
        with patch.dict(build.FEATURES, {"../outside": build.FEATURES["trade-alerts"]}), self.assertRaises(ValueError):
            build.validate_content()

    def test_catalog_has_one_default_install_action(self):
        for packaged in (None, b"verified"):
            downloads = build.downloads(packaged)
            front = downloads.split('<section id="catalog"', 1)[1].split('</section>', 1)[0]
            self.assertEqual(front.count(build.CHROME_STORE), 1)
            self.assertNotIn("download href", front)
            self.assertIn('href="#catalog-setup"', front)
            hub = build.extensions(packaged)
            for page in (hub, downloads):
                self.assertNotIn("Catalog Companion", page)
                self.assertNotIn("rolimons-extension.zip", page)
                self.assertNotIn("setup-companion", page)
                self.assertEqual(page.count('id="setup-adurite"'), int(bool(packaged) and page is downloads))
                self.assertIn('href="docs-adurite.html#adurite-helper-guide"', page)
                self.assertNotIn("tampermonkey", page.lower())
                self.assertNotIn("Extension source", page)
        self.assertNotIn("tampermonkey", "".join(build.docs().values()).lower())
        self.assertNotIn("tampermonkey", (build.ROOT / "main.js").read_text(encoding="utf8").lower())

    def test_extensions_are_discoverable_from_every_page(self):
        for name, doc in self.pages.items():
            self.assertIn("extensions.html", {resolve(name, link.path) for link in doc.links})
        page = self.pages["extensions.html"]
        for target in ("catalog", "adurite-helper", "credential-sync"):
            self.assertIn(target, page.ids)
        self.assertIn('href="catalog.html"', page.html)
        self.assertNotIn("Extension source", page.html)
        for path in ("docs-credential-sync.html#credential-sync-setup", "docs-credential-sync.html#credential-sync-repair",
                     "docs-adurite.html#adurite-helper-guide"):
            self.assertIn(f'href="{path}"', page.html)
        self.assertIn("never places an order", self.pages["docs-adurite.html"].html)
        self.assertEqual(page.html.count("data-fragment-focus"), 3)

    def test_local_catalog_setup_and_reviewed_video_assets(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            manifest = {"catalog-import": {"updated": "December 22, 2026", "version": "Catalog 1.4.1"}}
            (root / "site-videos.json").write_text(json.dumps(manifest), encoding="utf8")
            for ext in ("mp4", "vtt", "txt", "jpg"):
                (root / f"catalog-import.{ext}").write_bytes(ext.encode())
            archive = root / "catalog-setup.zip"
            archive.write_bytes(b"reviewed setup")
            dist = root / "dist"
            with patch.object(build, "OUTPUT", dist):
                with self.assertRaisesRegex(ValueError, "Catalog Setup ZIP checksum"):
                    build.build(catalog_setup_zip=archive, catalog_setup_sha256="0" * 64)
                build.build(guides_dir=root, catalog_setup_zip=archive,
                            catalog_setup_sha256=hashlib.sha256(archive.read_bytes()).hexdigest())
                guide = (dist / "docs-catalog.html").read_text(encoding="utf8")
                self.assertIn('src="guides/catalog-import.vtt"', guide)
                self.assertIn('href="guides/catalog-import.txt"', guide)
                self.assertNotIn("autoplay", guide)
                self.assertEqual((dist / "downloads/catalog-setup.zip").read_bytes(), archive.read_bytes())
                (root / "catalog-import.vtt").unlink()
                with self.assertRaisesRegex(ValueError, "Incomplete reviewed guide"):
                    build.build(guides_dir=root)
                self.assertTrue((dist / "guides/catalog-import.vtt").is_file())

    def test_credential_setup_download_and_written_guides(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            archive = root / "reviewed-credential-setup.zip"
            with ZipFile(archive, "w") as package:
                package.writestr("README.txt", "Synthetic setup archive for site tests.")
            data = archive.read_bytes()
            digest = hashlib.sha256(data).hexdigest()
            dist = root / "site"
            with patch.object(build, "OUTPUT", dist):
                for stem in ("credential-sync", "sync-privacy", "roblox-verification"):
                    recording = {stem: {"updated": "December 22, 2026", "version": "Synthetic site fixture"}}
                    (root / "site-videos.json").write_text(json.dumps(recording), encoding="utf8")
                    with self.assertRaisesRegex(ValueError, "Invalid reviewed guide metadata"):
                        build.build(guides_dir=root)
                build.build(credential_setup_zip=archive, credential_setup_sha256=digest)
                download = dist / build.CREDENTIAL_SETUP_DOWNLOAD
                guide = dist / "docs-credential-sync.html"
                self.assertEqual(download.read_bytes(), data)
                self.assertIn(f'download href="{build.CREDENTIAL_SETUP_DOWNLOAD}"', Document(dist / "downloads.html").html)
                self.assertIn('href="downloads.html#credential-sync"', Document(guide).html)
                self.assertIn(f'<code class="digest">{digest}</code>', Document(guide).html)
                self.assertIn('Get-FileHash -Algorithm SHA256 .\\credential-sync-setup.zip', Document(guide).html)
                for page in ("downloads.html", "extensions.html"):
                    self.assertIn('href="docs-credential-sync.html#credential-sync-setup">Sync guide</a>',
                                  Document(dist / page).html)
                for target, steps in ((guide, ("sync-status", "sync-stop", "sync-options", "sync-selection", "sync-result")),
                                      (dist / "docs-trade-bot.html", ("roblox-security", "roblox-manual", "roblox-verify", "roblox-key-example", "roblox-trades"))):
                    html = Document(target).html
                    self.assertNotIn("<video controls", html)
                    for step in steps:
                        self.assertIn(f'src="assets/{step}.webp"', html)
                        self.assertTrue((dist / "assets" / f"{step}.webp").is_file())
                with self.assertRaisesRegex(ValueError, "with its checksum"):
                    build.build(credential_setup_zip=archive)
                with self.assertRaisesRegex(ValueError, "Credential Sync Setup ZIP checksum"):
                    build.build(credential_setup_zip=archive, credential_setup_sha256="0" * 64)
                self.assertEqual(download.read_bytes(), data)
                build.build()
                self.assertFalse(download.exists())
                self.assertFalse((dist / "guides/credential-sync.mp4").exists())
                self.assertNotIn("Watch Credential Sync guide", Document(guide).html)
                self.assertNotIn(digest, Document(guide).html)
                self.assertNotIn("Download Credential Sync Setup", Document(dist / "downloads.html").html)

    def test_inline_text_escapes_markup_and_limits_destinations(self):
        self.assertEqual(build.inline("<b>&"), "&lt;b&gt;&amp;")
        for destination in ["javascript:alert", "//invalid.example", "../private.html",
                            build.GITHUB + "another-project", build.GITHUB + "limdex/../../unknown",
                            build.GITHUB + "limdex%2F..", build.GITHUB + "limdex/releases/tag/old"]:
            with self.assertRaises(ValueError):
                build.inline(f"[link]({destination})")


if __name__ == "__main__":
    unittest.main()
