"""Product descriptions and optional tools must work in the static HTML."""
import re
import unittest
from unittest.mock import patch

import build


class ProductPages(unittest.TestCase):
    def test_app_features_are_visible_without_javascript(self):
        labels = {
            "trade-bot": ("Downgrade", "Upgrade", "Review", "Send"),
            "rolimons": ("Ad Poster", "Trade Alerts", "Adurite Deals", "Discord Sender"),
            "catalog": ("Custom Filters", "Drop Detection", "Deals", "Catalog Limiteds"),
        }
        for product in build.PRODUCTS:
            html = build.product(product)
            for label in labels[product["id"]]:
                with self.subTest(label=label):
                    if label in {"Upgrade", "Downgrade", "Ad Poster", "Trade Alerts", "Adurite Deals"}:
                        self.assertRegex(html, f'<dt><a href="[^"]+/index.html">{re.escape(label)} <svg.*?</svg></a></dt><dd>[^<]+</dd>')
                    elif label == "Discord Sender":
                        self.assertIn('<dt><a href="docs-rolimons.html#part-7">Discord Sender ', html)
                        self.assertIn("once or on a schedule", html)
                    else:
                        self.assertRegex(html, f"<dt>{re.escape(label)}</dt><dd>[^<]+</dd>")

    def test_discord_setup_links_work_without_scripts(self):
        pages = {p["id"]: build.product(p) for p in build.PRODUCTS}
        for key, part in (("rolimons", 6), ("trade-bot", 7)):
            href = f'href="docs-{key}.html#part-{part}"'
            self.assertIn(href + ">Discord alerts</a>", build.home())
            self.assertIn(href, pages[key])
            self.assertNotIn("Leave this off", pages[key])
        guide = build.docs()["docs-rolimons.html"]
        alerts, sender = guide.split('id="part-7"')
        self.assertIn("Channel assignments", alerts)
        self.assertIn("Setup name", sender)
        for label in ("Send once", "Interval", "Start sending", "Auto-stop"):
            self.assertIn(label, sender)
        self.assertNotIn("webhook", sender)
        self.assertNotIn("personal accounts", sender)

    def test_desktop_extensions_are_optional(self):
        pages = {p["id"]: build.product(p) for p in build.PRODUCTS}
        for app, helper in [("trade-bot", "credential-sync"), ("rolimons", "adurite-helper")]:
            self.assertIn(f'href="extensions.html#{helper}"', pages[app])
            self.assertIn(f'href="downloads.html#{helper}"', build.extensions())
            self.assertIn("optional", pages[app].lower())
        self.assertIn("free listing scraper", pages["rolimons"].lower())
        self.assertIn("No extension required", pages["rolimons"])

    def test_product_content_is_escaped_and_links_are_restricted(self):
        product = build.PRODUCTS[0]
        with patch.dict(product, features=[("<label>", "A & B")]):
            self.assertIn("<dt>&lt;label&gt;</dt><dd>A &amp; B</dd>", build.product(product))
        with patch.dict(product, summary="[Unavailable](javascript:alert)"), self.assertRaises(ValueError):
            build.product(product)
