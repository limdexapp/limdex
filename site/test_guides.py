"""Verify first-use instructions in the rendered pages and offline search."""
import unittest
from html import unescape

import build


class GuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = build.docs()

    def test_store_privacy_matches_review_reference(self):
        reference = (build.ROOT / "store-privacy-reference.md").read_text(encoding="utf-8")
        reference = reference.replace("https://limdex.app/docs-terms.html#part-1", "docs-terms.html#part-1")
        reference = reference.replace("https://limdex.app/docs-privacy.html#part-1", "docs-privacy.html#part-1")
        guide = next(item for item in build.GUIDES if item["id"] == "catalog-privacy")
        blocks = ["# " + guide["title"], "Effective " + guide["effective"], guide["intro"]]
        for section in guide["sections"]:
            blocks.append("## " + section["title"])
            blocks.extend(section["paragraphs"])
        self.assertEqual("\n\n".join(blocks), reference.strip())

    def test_drop_detection_example_and_controls(self):
        page = self.pages["docs-catalog.html"]
        self.assertIn("Three value bands set tolerances in Robux", page)
        self.assertIn("For a 4,500 item", page)
        self.assertIn("RAP of 3,750 and a 3,899 listing", page)
        self.assertIn("exempts items valued above 5,000", page)
        catalog = build.product(next(p for p in build.PRODUCTS if p["id"] == "catalog"))
        self.assertIn('id="drop-detection"', page)
        self.assertIn('href="docs-catalog.html#drop-detection"', catalog)

    def test_clone_commands_match_downloads(self):
        source = unescape(self.pages["docs-source.html"])
        for repo, folder in (("limdex-trades", "Trade Bot Ecosystem"),
                             ("limdex-market", "Rolimons Ecosystem"),
                             ("limdex-catalog", "Rolimons Extension")):
            with self.subTest(repo=repo):
                revision = build.RELEASES[repo]["commit"]
                self.assertRegex(revision, r"^[a-f0-9]{40}$")
                self.assertIn(f'git clone --no-checkout {build.GITHUB}{repo}.git "{folder}"', source)
                command = f"git switch --detach {revision}"
                self.assertIn(command, source)
                self.assertIn(command, self.pages["search.js"])

    def test_windows_build_uses_only_the_selected_app_and_target(self):
        for repo in ("limdex-market", "limdex-trades"):
            release = build.RELEASES[repo]
            for target in ("x86", "x64"):
                with self.subTest(repo=repo, target=target):
                    script = build.windows_build(repo, target)
                    self.assertIn("git switch --detach " + release["commit"], script)
                    self.assertEqual(script.count("--arch " + target), 2)
                    self.assertIn("--exe " + release["executable"], script)
                    self.assertEqual(script.count("git clone"), 1)
                    self.assertEqual(script.count("prepare_release.py"), 1)
                    self.assertEqual("build_curl_x86.py" in script,
                                     repo == "limdex-market" and target == "x86")
                    self.assertIn("finally", script)
                    self.assertIn("if ($LASTEXITCODE)", script)

    def test_static_setup_and_examples_are_described_accurately(self):
        start = self.pages["docs.html"]
        self.assertIn('href="docs-trade-bot.html#part-4">Send trades in bulk</a>', start)
        self.assertIn('href="docs-rolimons.html#part-1">post trade ads</a>', start)
        self.assertNotIn("reorder", start.split('id="part-2"', 1)[1].split('id="part-3"', 1)[0])
        install = self.pages["docs-install.html"]
        section = install.split('id="part-1"', 1)[1].split('id="part-2"', 1)[0]
        self.assertIn('href="downloads.html#build-trade-bot"', section)
        self.assertIn('href="downloads.html#build-rolimons"', section)
        self.assertNotIn("Agree and download", section)
        self.assertIn('Build from source:', section)

    def test_windows_review_needs_only_explicit_assent(self):
        install = self.pages["docs-install.html"]
        privacy = self.pages["docs-privacy.html"]
        self.assertNotIn("Agree and download", install)
        self.assertIn("15-minute cookie", privacy)
        for page in (install, privacy, self.pages["search.js"]):
            self.assertNotRegex(page, r"(?i)verify your email|email verification|hashed account ID")

    def test_compatibility_and_account_safety_are_explicit(self):
        install = self.pages["docs-install.html"]
        self.assertIn("Both x64 and x86 builds were tested on 64-bit Windows (AMD64)", install)
        self.assertIn("a 32-bit Windows installation remains unverified", install)
        catalog = self.pages["docs-catalog.html"]
        self.assertIn("Tested with Chromium 151", catalog)
        self.assertIn("Chrome 111 itself remains unverified", catalog)
        trades = self.pages["docs-trade-bot.html"]
        for warning in ["complete an age check", "Roblox Plus", "two free trades", "South Korea",
                        "30% fee", "50%", "Completed trades are final"]:
            self.assertIn(warning, trades)
        self.assertLess(trades.index("Never enter session cookies"), trades.index("Add Roblox ID"))
        self.assertIn("203313310-Trading-on-Roblox", trades)
        for page in (install, trades, self.pages["docs-privacy.html"]):
            self.assertIn("56300668614548-Third-Party-Programs-and-Your-Roblox-Account", page)
        self.assertNotIn("Get Credential Sync", build.extensions())

    def test_adurite_setup_and_helper_source_are_explicit(self):
        market = self.pages["docs-rolimons.html"]
        for part, next_part in ((3, 4), (5, 6)):
            section = market.split(f'id="part-{part}"', 1)[1].split(f'id="part-{next_part}"', 1)[0]
            self.assertIn("for adults only", section)
            self.assertIn('href="docs-terms.html#part-1"', section)
        helper = unescape(market.split('id="part-5"', 1)[1].split('id="part-6"', 1)[0])
        self.assertNotIn("includes the Helper ZIP", helper)
        self.assertIn('href="docs-adurite.html#adurite-helper-guide"', helper)
        standalone = self.pages["docs-adurite.html"]
        self.assertIn(build.ADURITE_CHROME_STORE, standalone)
        self.assertIn(build.ADURITE_FIREFOX_STORE, standalone)
        self.assertIn("Add to Chrome", standalone)
        self.assertIn("Add to Firefox", standalone)
        self.assertNotIn("downloads.html#adurite-helper", standalone)
        self.assertNotIn("git switch", standalone)
        self.assertNotIn("docs-source.html#part-6", standalone)
        source = self.pages["docs-source.html"]
        self.assertIn("git switch --detach " + build.RELEASES["limdex-market"]["helper_commit"], source)
        self.assertIn("python tools/package_adurite_helper.py", source)
        self.assertIn("Packaging failed", source)

    def test_catalog_setup_distinguishes_browser_editions_app_detection_and_repair(self):
        guide = self.pages["docs-catalog.html"]
        setup = guide.split('id="part-3"', 1)[1].split('id="part-4"', 1)[0]
        market = guide.split('id="part-4"', 1)[1].split('id="part-5"', 1)[0]
        repair = guide.split('id="catalog-repair"', 1)[1]
        for text in ("Catalog 1.4.1 is available on the Chrome Web Store and Firefox Add-ons", "Catalog Setup 1.0.0 for Windows x64",
                     "Market 0.2.6 and Trades 0.2.4", "older Catalog 1.3.1 install", "filtering, Copy and Download",
                     "Load Temporary Add-on", "Firefox removes the temporary add-on when it restarts"):
            self.assertIn(text, setup)
        for section in (setup, repair):
            self.assertIn("Choose app folder", section)
            self.assertIn("Check installation again", section)
        self.assertIn('href="docs-catalog.html#catalog-import">Catalog import walkthrough', setup)
        self.assertIn("For missing or changed helper files or browser entries, choose Repair installation", repair)
        self.assertNotIn("for adults only", setup)
        self.assertIn('href="docs-terms.html#part-1">for adults only', market)

    def test_store_local_testing_and_update_signing(self):
        editions = self.pages["docs-catalog.html"].split('id="part-6"', 1)[1]
        for text in (build.store_versions(), "Catalog 1.4 for Firefox requires Firefox 140",
                     "Deals, profiles and the Windows connection start off"):
            self.assertIn(text, editions)
        self.assertNotIn("Load unpacked", editions)
        self.assertNotIn("Developer mode", editions)
        updates = self.pages["docs-updates.html"]
        self.assertIn("signed release metadata identifying the source revision", updates)
        self.assertIn("locally built executable is unsigned", updates)
        self.assertIn("Chrome updates Catalog automatically", updates)

    def test_send_poster_and_blank_window_guidance(self):
        trades = self.pages["docs-trade-bot.html"].split('id="part-4"', 1)[1].split('id="part-5"', 1)[0]
        self.assertIn("early during preparation asks for confirmation", trades)
        self.assertIn("without another recap", trades)
        self.assertIn("cannot recall submitted offers", trades)
        poster = self.pages["docs-rolimons.html"].split('id="part-1"', 1)[1].split('id="part-2"', 1)[0]
        for text in ("every enabled list", "24 minutes", "15 minutes", "successful posts", "last 24 hours", "not a cutoff enforced by Market"):
            self.assertIn(text, poster)
        startup = self.pages["docs-troubleshooting.html"].split('id="part-1"', 1)[1].split('id="part-2"', 1)[0]
        self.assertIn("window is blank", startup)
        self.assertIn("WebView2 Evergreen", startup)
        self.assertIn("Visual C++ v14", startup)

    def test_provider_safeguards(self):
        market = self.pages["docs-rolimons.html"]
        credits = self.pages["docs.html"].split('id="part-4"')[1]
        self.assertNotRegex(credits, r"Data from\s+Ro\w+")
        self.assertIn('href="https://routility.io/terms"', market)
        self.assertIn("prohibit real-money trade ads", market)
        self.assertIn("permission to automate posting", market)
        self.assertIn("Retry RoUtility", self.pages["docs-troubleshooting.html"])

    def test_catalog_store_consent_and_retention(self):
        guide = self.pages["docs-catalog.html"]
        install = guide.split('id="part-2"')[0]
        editions = guide.split('id="part-6"')[1]
        notice = self.pages["catalog-privacy.html"]
        for feature in ("1.3.1", "1.4.0", "1.4.1", "website content and website activity", "nativeMessaging", "Send to Market", "Disconnect Market"):
            self.assertIn(feature, notice)
        self.assertIn("matching IDs directly", install)
        for page in (install, editions, notice, self.pages["search.js"]):
            self.assertNotIn("Turn off filtering", page)
            self.assertNotIn("Enable filtering", page)
        for page in (editions, notice):
            self.assertIn("reload any open catalog tabs", page)
            self.assertIn("incognito windows", page)
        self.assertIn("reload open Rolimon’s tabs", editions)
        self.assertIn("reload all open catalog tabs, Deals and player profiles", notice)
        self.assertIn('href="catalog-privacy.html#part-3"', editions)
        self.assertIn('href="docs-catalog.html#part-6"', self.pages["docs-troubleshooting.html"])
        for text in ("1.3.1 and 1.4.0, filtering stays off", "1.4.1 filters items automatically",
                     "explicitly turned filtering off", "If you never made a choice", "leaves saved data in place",
                     "item IDs, names and acronyms", "from that tab for local search",
                     "Only the IDs you select are saved as Drop Detection exclusions",
                     "Drop Detection thresholds and exception lists", "page can see the filtering results",
                     "site storage for the Drop Detection switch", "Prerelease builds", "clear site data"):
            self.assertIn(text, notice)

    def test_settings_example_matches_current_popup(self):
        export = build.IMAGES["store-export"]
        self.assertEqual(export["full"], [320, 258])
        self.assertIn("Connect to Limdex", export["caption"])
        guide = self.pages["docs-catalog.html"]
        self.assertIn('src="assets/store-export.webp" data-light-href="assets/store-export-light.webp"', guide)

    def test_catalog_guide_uses_each_export_once(self):
        guide = self.pages["docs-catalog.html"]
        self.assertEqual(guide.count('src="assets/popup.webp"'), 1)
        self.assertEqual(guide.count('src="assets/store-export.webp"'), 1)
        self.assertNotIn("Try the filter and export example", guide)
        self.assertIn('href="#part-2">Add custom filters and export IDs', guide)
        self.assertIn("Specific item IDs override them", guide)

    def test_market_wanted_capture_matches_guide_section(self):
        guide = self.pages["docs-rolimons.html"]
        ad = guide.split('id="part-1"', 1)[1].split('</section>', 1)[0]
        alerts = guide.split('id="part-2"', 1)[1].split('</section>', 1)[0]
        self.assertNotIn('class="shot ad-poster"', ad)
        self.assertIn('class="shot market-wanted"', alerts)
        self.assertIn('assets/market-wanted-light.webp', alerts)
        self.assertIn('Max extra value', alerts)
        self.assertIn('Alerts stopped.', alerts)

    def test_review_and_send_have_distinct_captures(self):
        guide = self.pages["docs-trade-bot.html"]
        review = guide.split('id="part-2"', 1)[1].split('id="part-3"', 1)[0]
        inventory = guide.split('id="part-3"', 1)[1].split('id="part-4"', 1)[0]
        self.assertIn('class="shot review"', review)
        self.assertNotIn('class="shot trades-inventory"', inventory)
        sending = guide.split('id="part-4"', 1)[1].split('id="part-5"', 1)[0]
        self.assertIn('class="shot trades-inventory"', sending)
        self.assertIn('assets/trades-inventory-light.webp', sending)
        self.assertIn('Three offers staged for bulk sending. None sent.', sending)
        self.assertNotIn('In the example, the X', inventory)

    def test_catalog_build_commands_match_their_edition(self):
        source = self.pages["docs-source.html"].split('id="part-3"', 1)[1].split('id="part-4"', 1)[0]
        self.assertIn("Package Limdex Catalog", source)
        self.assertNotIn("package_extension.py", source)
        stores = source.split('class="command-label">Chrome and Firefox store test builds')[1]
        self.assertIn('python tools/package_stores.py</code>', stores)
        self.assertIn('python tools/package_stores.py --from-source', stores)

    def test_first_launch_filters_only_the_market_step(self):
        section = self.pages["docs-install.html"].split('id="part-3"', 1)[1].split('</section>', 1)[0]
        self.assertIn('<li data-install-product="rolimons">In Market, choose', section)
        self.assertIn('Keep stopped', section)
        self.assertIn('Seeing settings from an older install?', section.split('data-install-product="rolimons"', 1)[0])
        self.assertIn('shows old settings', self.pages["docs-troubleshooting.html"])

    def test_install_checksums_are_labeled(self):
        section = self.pages["docs-install.html"].split('id="part-1"', 1)[1].split('id="part-2"', 1)[0]
        self.assertLess(section.index('class="command-label">Trades'), section.index('trade-bot-ecosystem-windows-x64.zip'))
        self.assertLess(section.index('class="command-label">Market'), section.index('rolimons-app-windows-x64.zip'))

    def test_discord_setup_matches_each_apps_controls(self):
        market = self.pages["docs-rolimons.html"]
        trades = self.pages["docs-trade-bot.html"]
        for page in (market, trades):
            self.assertIn("Connect Discord", page)
            self.assertIn("Send test alert", page)
            self.assertNotIn("Discord Bot Token", page)
            self.assertNotIn("Bot Alert Channel ID", page)
        self.assertIn("Channel assignments", market)
        self.assertIn("Connect another channel…", trades)
        self.assertNotIn("Channel assignments", trades)
        self.assertIn("Disconnect", self.pages["docs-privacy.html"])
        self.assertIn("A Discord alert is missing", self.pages["search.js"])
