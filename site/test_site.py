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
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "h1":
            self.headings.append(tag)
        if tag == "img" and not {"alt", "height", "width"}.issubset(attrs):
            raise ValueError("Image needs a description and dimensions")
        if tag == "img" and attrs.get("src", "").endswith(".webp"):
            self.captures.append(attrs)
        for key in ("src", "href", "srcset", "data-light-href"):
            if key in attrs:
                self.links.append(urlsplit(attrs[key]))


def resolve(name, path):
    return posixpath.normpath(posixpath.join(posixpath.dirname(name), path)) if path else name


class SiteTests(unittest.TestCase):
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
            self.assertIn('docs.html#part-4">Credits</a>', page.html, name)
        section = self.pages["docs.html"].html.split('id="part-4"')[1].split("</section>")[0]
        for name in ("RoUtility", "Rolimon’s", "Roblox", "Manrope", *build.NOTICES):
            self.assertIn(name, section)
        self.assertEqual(self.pages["downloads.html"].html.count(">Terms (13+)</a>"), 3)

    def test_product_leads_and_companion_boundaries(self):
        for product, stem in [("trade-bot", "review"), ("rolimons", "ad-poster"), ("catalog", "filters")]:
            for name in ["index.html", "downloads.html", product + ".html"]:
                page = self.pages[name]
                self.assertIn(f'class="shot {stem}"', page.html)
                if name == product + ".html":
                    self.assertTrue(page.captures[0]["src"].startswith(f"assets/{stem}-"))
                if product == "rolimons":
                    for text in ["Pinstripe Fedora", "Silverthorn Antlers", "Verdant Crown", "Data from RoUtility"]:
                        self.assertIn(text, page.html)
        notice = self.pages["catalog-privacy.html"].html
        for text in ["Chrome Web Store", "Firefox Add-ons", "Limited Use", "clear site data",
                     "clipboard", "mailto:privacy@limdex.app", "mailto:support@limdex.app"]:
            self.assertIn(text, notice)
        guide = self.pages["docs-catalog.html"].html
        self.assertIn('class="shot store-export"', guide.split('id="part-3"')[0])
        self.assertIn('class="shot popup"', guide.split('id="part-3"')[1])
        for name in ["docs-catalog.html", "extensions.html", "docs-privacy-policy.html", "downloads.html"]:
            self.assertIn('href="catalog-privacy.html"', self.pages[name].html)
            self.assertNotRegex(self.pages[name].html, r'href="https://(?:chromewebstore|addons.mozilla)')
        self.assertIn("not listed yet", self.pages["downloads.html"].html)
        self.assertNotIn("queued trade", build.shortcut_list("trade-bot"))
        self.assertIn("Add trade", build.shortcut_list("trade-bot"))
        self.assertNotIn("overwrites", build.shortcut_list("catalog"))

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
            self.assertIn("&lt;job&gt;", build.home())
            self.assertIn("&lt;title&gt;", build.product(build.PRODUCTS[0]))
            self.assertIn("&lt;em&gt;Trades&lt;/em&gt;", build.downloads())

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
                                    link.geturl() in build.POLICY_LINKS, link.geturl())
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
            self.assertIn("downloads.html#" + key, [link.geturl() for link in self.pages[key + ".html"].links])
            row = self.pages["downloads.html"].html.split(f'<section id="{key}"', 1)[1].split("</section>", 1)[0]
            section = 3 if key == "catalog" else 4
            guide = "catalog" if key == "catalog" else "install"
            self.assertIn(f'href="docs-source.html#part-{section}"', row)
            self.assertIn(f'href="docs-{guide}.html"', row)
            self.assertIn(build.GITHUB + product["repo"] + "/tree/" + release["commit"], row)
            self.assertIn(release["version"], row)
            self.assertIn(release["filename"] + ".sha256", row)

    def test_retired_releases_are_not_download_targets(self):
        self.assertNotIn("download href=", self.pages["downloads.html"].html)
        for page in self.pages.values():
            for link in page.links:
                self.assertNotRegex(link.path, r"/releases/(tag|download)/")
                if link.scheme and link.geturl() not in build.POLICY_LINKS:
                    self.assertIn(link.path.split("/")[2], {"limdex", "limdex-market", "limdex-trades", "limdex-catalog"})

    def test_packaged_site_offers_only_the_verified_catalog_zip(self):
        record = build.RELEASES["limdex-catalog"]
        self.assertRegex(record["sha256"], r"^[a-f0-9]{64}$")
        fixture = extension_zip(record["commit"], record["version"], record["version"])
        digest = hashlib.sha256(fixture).hexdigest()
        with tempfile.TemporaryDirectory() as td, patch.dict(record, sha256=digest):
            folder = Path(td)
            package = folder / record["filename"]
            package.write_bytes(fixture)
            dist = folder / "site"
            with patch.object(build, "OUTPUT", dist):
                build.build(package)
                doc = Document(dist / "downloads.html")
                target = "downloads/" + package.name
                self.assertEqual([link.path for link in doc.links if link.path.endswith(".zip")], [target])
                self.assertIn(digest, doc.html)
                self.assertIn("docs-catalog.html", doc.html)
                self.assertEqual((dist / target).read_bytes(), fixture)
                package.write_bytes(b"tampered")
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    build.build(package)
                self.assertEqual((dist / target).read_bytes(), fixture)
                build.build()
                self.assertFalse((dist / target).exists())

    def test_desktop_update_controls_and_recovery(self):
        updates = self.pages["docs-updates.html"].html
        for text in ("Check for updates", "Build update", "Restart and update", "Limdex-recovery-"):
            self.assertIn(text, updates)
        self.assertIn("12 hours", self.pages["docs-privacy.html"].html)

    def test_optional_integrations_explain_folder_requirements(self):
        privacy = self.pages["docs-privacy.html"].html
        for text in ("separate from the Windows ZIPs", "both source and installed app folders", "leave sync off"):
            self.assertIn(text, privacy)
        self.assertIn("Requires Trades, Market and Catalog", self.pages["docs-source.html"].html)

    def test_reviewed_zip_digest_cannot_override_stale_extension_metadata(self):
        for repo, key, arg, filename in (
            ("limdex-market", "helper_sha256", "adurite_zip", "adurite-helper.zip"),
            ("limdex-catalog", "sha256", "catalog_zip", "rolimons-extension.zip"),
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

    def test_matching_embedded_versions_cannot_override_downloads(self):
        release = build.RELEASES["limdex-catalog"]
        package = extension_zip(release["commit"], "0.0.1", "0.0.1")
        with tempfile.TemporaryDirectory() as td, patch.dict(release, sha256=hashlib.sha256(package).hexdigest()):
            path = Path(td) / release["filename"]
            path.write_bytes(package)
            with self.assertRaisesRegex(ValueError, "version differs from Downloads"):
                build.catalog_package(path)

    def test_windows_downloads_require_the_configured_worker(self):
        page = self.pages["downloads.html"].html
        self.assertNotIn("/windows/", page)
        self.assertNotIn("data-package", page)
        for repo, key in (("limdex-market", "rolimons"), ("limdex-trades", "trade-bot")):
            row = page.split(f'<section id="{key}"', 1)[1].split("</section>", 1)[0]
            self.assertIn('data-revision="' + build.RELEASES[repo]["commit"] + '"', row)
            self.assertIn("data-requirements", row)
            self.assertIn("data-build", row)
            self.assertIn("data-zip-check", row)
            self.assertIn("Build for Windows", row)

    def test_windows_zip_cannot_be_bundled(self):
        for project in ("limdex-market", "limdex-trades"):
            with self.assertRaisesRegex(ValueError, "Catalog ZIP"):
                build.catalog_package(Path(build.RELEASES[project]["filename"]))

    def test_output_is_replaced_and_unreferenced_assets_are_omitted(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "dist"
            output.mkdir()
            (output / "obsolete.html").touch()
            with patch.object(build, "OUTPUT", output):
                build.build()
            self.assertFalse((output / "obsolete.html").exists())
            referenced = {resolve(name, link.path) for name, page in self.pages.items() for link in page.links}
            for asset in (output / "assets").iterdir():
                if asset.name != "OFL.txt":
                    self.assertIn("assets/" + asset.name, referenced)

    def test_guide_search_and_section_links_agree(self):
        script = (self.dist / "search.js").read_text(encoding="utf8")
        index = json.loads(script.partition("=")[2].strip().removesuffix(";"))
        anchors = {name + "#" + anchor for name, doc in self.pages.items()
                   if name.startswith("docs") or name == "catalog-privacy.html" for anchor in doc.ids if anchor.startswith("part-")}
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
        self.assertEqual(len(titles), len(self.pages))
        expected = {"index", "trade-bot", "rolimons", "catalog", "downloads", "docs",
                    "docs-install", "docs-trade-bot", "docs-rolimons", "docs-catalog", "docs-shortcuts",
                    "docs-privacy", "docs-terms", "docs-privacy-policy", "docs-updates", "docs-troubleshooting", "docs-architecture", "docs-source"}
        expected.update({"extensions", "catalog-privacy"})
        nested = {"market/adurite-deals/index.html", "market/ad-poster/index.html",
                  "market/trade-alerts/index.html", "trades/upgrade-finder/index.html",
                  "trades/downgrade-finder/index.html"}
        self.assertEqual(set(self.pages), {name + ".html" for name in expected} | nested)

    def test_downloads_keep_the_original_product_links_and_real_actions(self):
        html = self.pages["downloads.html"].html
        self.assertNotIn("beta", html.lower())
        self.assertIn('id="access"', html)
        self.assertEqual(html.count('role="tab"'), 3)
        for p in build.PRODUCTS:
            key = p["id"]
            self.assertIn(f'id="get-{key}" role="tab" aria-controls="{key}" href="#{key}"', html)
            section = html.split(f'<section id="{key}"', 1)[1].split("</section>", 1)[0]
            self.assertIn(f'aria-labelledby="get-{key}"', section)
            self.assertIn(f'class="shot {p["feature"]}"', section)
            self.assertEqual(section.count("<details>"), 3)
            self.assertNotIn("download href=", section)
            if key != "catalog":
                record = build.RELEASES[p["repo"]]
                for text in ["Visual C++ v14 x64", "WebView2 Evergreen", record["executable"], record["folder"]]:
                    self.assertIn(text, section)
                for text in ["64-bit (x64)", "32-bit (x86)", "Source build", "Visual C++ v14 x86",
                             record["filename_x86"] + ".sha256"]:
                    self.assertIn(text, section)
                self.assertIn("Get-FileHash -Algorithm SHA256 .\\" + record["filename_x86"], section)
            else:
                self.assertNotIn('type="radio"', section)

    def test_extensions_section_and_revisions(self):
        html = self.pages["downloads.html"].html
        self.assertIn("Optional Chrome extensions", html)
        for anchor in ("extensions", "credential-sync", "adurite-helper"):
            self.assertIn(anchor, self.pages["downloads.html"].ids)
        for repo, folder in [("limdex-trades", "extension"), ("limdex-market", "adurite-extension")]:
            revision = build.RELEASES[repo]["helper_commit" if repo == "limdex-market" else "commit"]
            self.assertIn(f'{build.GITHUB}{repo}/tree/{revision}/{folder}', html)
        self.assertIn("unencrypted", html)
        helpers = html.split('<section class="helpers"', 1)[1].split("</section>", 1)[0]
        self.assertEqual(re.findall(r"<h3>([^<]+)</h3>", helpers), ["Catalog", "Adurite Helper", "Credential Sync"])
        for path in ("docs.html#part-3", "#catalog", "docs-catalog.html#part-3",
                     "docs-privacy.html#part-2", "docs-rolimons.html#part-5"):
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
        for word in ("puzzle piece", "Connected", "Not detected", "Set up"):
            self.assertIn(word, start)
        self.assertIn(build.inline("`Settings` → `Extensions`"), start)
        market = self.pages["docs-rolimons.html"].html
        self.assertIn("Use Adurite Helper when connected", market)
        self.assertIn("regular homepage", market)
        self.assertIn("plain links", market)
        catalog = self.pages["docs-catalog.html"].html
        self.assertIn(build.inline("`Adurite Deals` → `Catalog`"), catalog)
        self.assertIn("after disconnection", catalog)
        self.assertIn("saved filters", catalog)
        self.assertIn("Market keeps your active targets", catalog)
        self.assertIn("exact exported IDs", catalog)
        privacy = self.pages["docs-privacy.html"].html
        for word in ("127.0.0.1:5100", "alarms", "grants no site access", "start off"):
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
                self.assertEqual((dist / target).read_bytes(), fixture)
                self.assertIn(f'/tree/{record["helper_commit"]}/adurite-extension', doc.html)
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
            self.assertIn(href, product)
            self.assertIn(href, self.pages[f"docs-{key}.html"].html)
            rows = build.shortcut_list(key)
            self.assertIn(rows, product)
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
        for release in build.RELEASES.values():
            self.assertIn(release["commit"], html)
            self.assertIn("Get-FileHash -Algorithm SHA256 .\\" + release["filename"], html)

    def test_only_the_initial_preview_on_the_home_product_extension_and_feature_pages_loads_eagerly(self):
        for name, page in self.pages.items():
            eager = name in {"index.html", "extensions.html", "trade-bot.html", "catalog.html", "rolimons.html"} or name.endswith("/index.html")
            if eager:
                self.assertEqual(page.captures[0]["fetchpriority"], "high")
                self.assertNotEqual(page.captures[0].get("loading"), "lazy")
            for image in page.captures[1:] if eager else page.captures:
                with self.subTest(page=name, image=image["src"]):
                    self.assertEqual(image.get("loading"), "lazy")

    def test_every_capture_has_a_static_alternative(self):
        combined = "".join(page.html.replace("../../assets/", "assets/") for page in self.pages.values())
        for stem, data in build.IMAGES.items():
            self.assertTrue(data["caption"])
            self.assertIn(f'href="assets/{stem}.webp"', combined)
            self.assertIn(f'data-light-href="assets/{stem}-light.webp"', combined)
            self.assertIn(f'src="assets/{stem}-detail.webp"', combined)
            self.assertIn(f'srcset="assets/{stem}-detail-light.webp"', combined)
            if "phone" in data:
                self.assertIn(f'srcset="assets/{stem}-phone.webp"', combined)
                self.assertIn(f'srcset="assets/{stem}-phone-light.webp"', combined)
        for key, (first, second, *_) in build.DEMOS.items():
            html = build.demo(key)
            self.assertIn(first + ".webp", html)
            self.assertIn(second + ".webp", html)
            self.assertIn("Play demo", html)

    def test_public_copy_example_and_setup_are_available_offline(self):
        page = self.pages["market/adurite-deals/index.html"].html
        self.assertIn("Adurite scraper", page.split('<div class="actions">')[0])
        for name in ["index.html", "rolimons.html", "market/ad-poster/index.html", "market/trade-alerts/index.html"]:
            self.assertIn("Adurite Deals", self.pages[name].html)
            self.assertNotIn("Adurite Deals (18+)", self.pages[name].html)
        self.assertIn('id="public-only" type="checkbox"', page)
        self.assertIn('min="0.01" max="10" step="0.01" value="3"', page)
        self.assertIn('<output for="amount public-only">', page)
        self.assertIn("Maximum price $36.00", page)
        self.assertIn("Any UAID", page)
        self.assertIn('href="../../docs-rolimons.html#part-6"', page)
        self.assertIn(build.inline("`Item history`"), page)
        self.assertNotIn("Market preview", page)
        guide = self.pages["docs-rolimons.html"].html
        for control in ("Public UAID only", "Item history"):
            self.assertIn(build.inline(f"`{control}`"), guide)
        self.assertIn('class="shot scraper"', guide)
        self.assertIn('class="shot deals"', self.pages["docs-catalog.html"].html)

    def test_screenshots_have_accessible_names_without_caption_rows(self):
        for key, image in build.IMAGES.items():
            html = build.still(key)
            self.assertIn('aria-label="Enlarge screenshot. ', html, key)
            self.assertIn(f'data-description="{build.escape(image["caption"])}"', html, key)
            self.assertEqual("data-item-snapshot" in html, key in build.ITEM_DATA, key)
            self.assertFalse(re.sub(r"<[^>]+>", "", html).strip(), key)

    def test_dated_item_credit_once_per_relevant_page(self):
        expected = {"index.html", "downloads.html", "rolimons.html", "trade-bot.html",
                    "docs-catalog.html", "docs-rolimons.html", "docs-trade-bot.html"}
        expected.update(build.feature_path(slug) for slug in build.FEATURES)
        for name, page in self.pages.items():
            body, footer = page.html.split("<footer>")
            self.assertNotIn(build.CREDIT, body, name)
            self.assertEqual(footer.count(build.CREDIT), int(name in expected), name)
        for key in ("review", "ad-poster"):
            for item in ("Pinstripe Fedora", "Silverthorn Antlers", "Verdant Crown"):
                self.assertIn(item, build.still(key))

    def test_feature_navigation_and_static_examples(self):
        for slug, feature in build.FEATURES.items():
            key = feature["product"]
            route = build.feature_path(slug)
            html = self.pages[route].html
            self.assertIn(f'href="../../{key}.html" aria-current="true"', html)
            self.assertIn(f'href="../../downloads.html#{key}"', html)
            self.assertIn(f'href="../../docs-{key}.html#part-{feature["guide"]}"', html)
            self.assertIn(f'class="shot {feature["image"]}"', html)
            self.assertIn('class="worked-example"', html)
            self.assertIn("<output" if slug != "ad-poster" else "<ol ", html)
            for page in ("index.html", f"{key}.html", f"docs-{key}.html"):
                self.assertIn(f'href="{route}"', self.pages[page].html)
        for k, v in [("product", "../x"), ("image", "missing"), ("guide", -1), ("label", "invalid")]:
            with patch.dict(build.FEATURES["trade-alerts"], {k: v}), self.assertRaises(ValueError):
                build.validate_content()
        with patch.dict(build.FEATURES, {"../outside": build.FEATURES["trade-alerts"]}), self.assertRaises(ValueError):
            build.validate_content()

    def test_extensions_are_discoverable_from_every_page(self):
        for name, doc in self.pages.items():
            self.assertIn("extensions.html", {resolve(name, link.path) for link in doc.links})
        page = self.pages["extensions.html"]
        for target in ("catalog", "adurite-helper", "credential-sync"):
            self.assertIn(target, page.ids)
            self.assertIn(f'href="downloads.html#{target}"', page.html)
        for path in ("docs-privacy.html#part-2", "docs-rolimons.html#part-5", "docs-catalog.html#part-1"):
            self.assertIn(f'href="{path}"', page.html)
        for warning in ("unencrypted", "optional", "never places an order"):
            self.assertIn(warning, page.html)

    def test_inline_text_escapes_markup_and_limits_destinations(self):
        self.assertEqual(build.inline("<b>&"), "&lt;b&gt;&amp;")
        for destination in ["javascript:alert", "//invalid.example", "../private.html",
                            build.GITHUB + "another-project", build.GITHUB + "limdex/../../unknown",
                            build.GITHUB + "limdex%2F..", build.GITHUB + "limdex/releases/tag/old"]:
            with self.assertRaises(ValueError):
                build.inline(f"[link]({destination})")


if __name__ == "__main__":
    unittest.main()
