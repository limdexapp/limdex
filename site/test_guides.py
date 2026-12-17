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
