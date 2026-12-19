"""Verify first-use instructions in the rendered pages and offline search."""
import unittest
from html import unescape

import build


class GuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = build.docs()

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

    def test_windows_review_needs_only_explicit_assent(self):
        install = self.pages["docs-install.html"]
        privacy = self.pages["docs-privacy.html"]
        self.assertIn("Agree and download", install)
        self.assertIn("15-minute cookie", privacy)
        for page in (install, privacy, self.pages["search.js"]):
            self.assertNotRegex(page, r"(?i)verify your email|email verification|hashed account ID")

    def test_compatibility_and_account_safety_are_explicit(self):
        install = self.pages["docs-install.html"]
        self.assertIn("Both x64 and x86 builds were tested on 64-bit Windows (AMD64)", install)
        self.assertIn("a 32-bit Windows installation remains unverified", install)
        catalog = self.pages["docs-catalog.html"]
        self.assertIn("Chromium 111.0.5563.33", catalog)
        self.assertIn("Google Chrome 111 remains unverified", catalog)
        trades = self.pages["docs-trade-bot.html"]
        for warning in ["complete an age check", "Roblox Plus", "two free trades", "South Korea",
                        "30% fee", "50%", "Completed trades are final"]:
            self.assertIn(warning, trades)
        self.assertLess(trades.index("Never enter session cookies"), trades.index("Add Roblox ID"))
        self.assertIn("203313310-Trading-on-Roblox", trades)
        for page in (install, trades, self.pages["docs-privacy.html"]):
            self.assertIn("56300668614548-Third-Party-Programs-and-Your-Roblox-Account", page)
        self.assertNotIn("Get Credential Sync", build.extensions())

    def test_provider_safeguards(self):
        market = self.pages["docs-rolimons.html"]
        for guide in (market, self.pages["docs-trade-bot.html"]):
            self.assertIn('href="https://routility.io/">Data from RoUtility</a>', guide)
            self.assertIn('datetime="2026-12-19"', guide)
        self.assertIn('href="https://routility.io/terms"', market)
        self.assertIn("prohibit real-money trade ads", market)
        self.assertIn("permission to automate posting", market)
        self.assertIn("Retry RoUtility", self.pages["docs-troubleshooting.html"])

    def test_catalog_store_consent_and_retention(self):
        guide = self.pages["docs-catalog.html"]
        companion = guide.split('id="part-2"')[0]
        editions = guide.split('id="part-6"')[1]
        notice = self.pages["catalog-privacy.html"]
        for label in ("Allow filtering", "Not now", "Turn off"):
            self.assertNotIn(label, companion)
            for page in (editions, notice, self.pages["search.js"]):
                self.assertIn(label, page)
        for page in (editions, notice):
            self.assertIn("reload any open catalog tabs", page)
            self.assertIn("reload all open catalog tabs", page)
            self.assertIn("incognito windows", page)
        self.assertIn('href="catalog-privacy.html#part-3"', editions)
        self.assertIn('href="docs-catalog.html#part-6"', self.pages["docs-troubleshooting.html"])
        for text in ("no catalog data or other settings", "leaves saved data in place",
                     "item IDs, names and acronyms", "from that tab for local search",
                     "Only the IDs you select are saved as Drop Detection exclusions",
                     "Drop Detection thresholds and exception lists", "page can see the filtering results",
                     "site storage for the Drop Detection switch", "Prerelease builds", "clear site data"):
            self.assertIn(text, notice)

    def test_store_export_example_shows_the_opt_out(self):
        export = build.IMAGES["store-export"]
        self.assertEqual(export["full"], [640, 780])
        self.assertEqual(export["detail"], [320, 390])
        self.assertIn("Turn off", export["caption"])
        guide = self.pages["docs-catalog.html"]
        self.assertIn('width="320" height="390" src="assets/store-export-detail.webp"', guide)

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
