"""Product descriptions and optional tools must work in the static HTML."""
import unittest
from unittest.mock import patch

import build


class ProductPages(unittest.TestCase):
    def test_home_choices_link_to_software_and_setup(self):
        html = build.home()
        for product in build.PRODUCTS:
            key = product["id"]
            with self.subTest(key=key):
                group = html.split(f'id="show-{key}"', 1)[1].split("</section>", 1)[0]
                self.assertIn(f'id="pick-{key}" href="{build.product_slug(key)}.html"', group)
                self.assertIn(f'href="downloads.html#{build.product_slug(key)}"', group)
                self.assertIn(build.EXTENSION_LABEL if key == "catalog" else "Windows", group)
                self.assertIn(f'href="#show-{key}"', html)
                self.assertIn(f'Get {product["name"].split()[-1]}', group)
        self.assertNotIn("carousel", html)
        self.assertNotIn("<video", html)
        self.assertNotIn(".webm", html)

    def test_quick_setup_on_all_pages(self):
        for page in [build.home(), build.downloads(), *(v for k, v in build.docs().items() if k.endswith(".html")),
                     *(build.product(p) for p in build.PRODUCTS), *(build.feature_page(k) for k in build.FEATURES)]:
            panel = page.split('id="setup-panel"', 1)[1].split("</div>", 1)[0]
            self.assertEqual(panel.count("<a "), 3)
            for key in build.REPOSITORIES:
                slug = key if "<title>Terms of Use" in page else build.product_slug(key)
                self.assertIn(f'downloads.html#{slug}"', panel)
            self.assertIn("Chrome extension" if "<title>Terms of Use" in page else build.EXTENSION_LABEL, panel)
            self.assertIn("Windows setup", panel)

    def test_product_copy_has_no_code_labels_or_duplicate_captions(self):
        self.assertNotIn("Scroll to explore", build.home())
        for product in build.PRODUCTS:
            with self.subTest(product=product["id"]):
                features = build.product(product).split('class="product-features"', 1)[1].split("</dl>", 1)[0]
                self.assertNotIn("<code", features)
                for _, _, caption in build.WALKS[product["id"]]:
                    self.assertNotIn(caption, features)

    def test_primary_jobs_and_sending_routes(self):
        home = build.home()
        for product in build.PRODUCTS:
            self.assertIn(product["job"], home)
            page = build.product(product)
            for stem, title, description in build.WALKS[product["id"]]:
                self.assertIn(f'data-theme-image="{stem}"', page)
                self.assertIn(f'alt="{build.escape(description)}"', page)
        self.assertIn("trade-send-dark.webp", home)
        self.assertIn("market-post-dark.webp", home)
        market = build.product(next(p for p in build.PRODUCTS if p["id"] == "rolimons"))
        self.assertIn('href="market/ad-poster/index.html">Ad Poster', market)
        self.assertIn("Post trade ads automatically</h1>", market)
        self.assertIn("Choose Rolimon’s, RoUtility or both.", market)
        self.assertIn("Both sites are enabled by default.", market)
        self.assertIn("Create and post ads on Rolimon’s and RoUtility.", market)
        trades = build.product(next(p for p in build.PRODUCTS if p["id"] == "trade-bot"))
        self.assertIn("Send trades in bulk</h1>", trades)
        self.assertIn("Make offers and find owners.", trades)
        self.assertIn("Sending prepared offers skips confirmation.", trades)
        self.assertNotIn("Three offers staged", trades)
        self.assertIn("run cap limits how many offers go to matching owners", build.docs()["docs-trade-bot.html"])
        for key, fragment in (("trade-bot", ""), ("rolimons", "#part-1")):
            product = build.product(next(p for p in build.PRODUCTS if p["id"] == key))
            self.assertIn(f'href="docs-{key}.html{fragment}"', product)
            self.assertNotIn('class="icon download"', product.split('class="intro">', 1)[1].split('</div>', 1)[0])
        catalog_guide = build.docs()["docs-catalog.html"].split('id="part-6"', 1)[1].split('</section>', 1)[0]
        self.assertNotIn('GitHub companion', catalog_guide)
        self.assertLess(catalog_guide.index('Catalog includes'), catalog_guide.index('store-export.webp'))

    def test_catalog_feature_links_open_relevant_guide_sections(self):
        catalog = build.product(next(p for p in build.PRODUCTS if p["id"] == "catalog"))
        self.assertIn('href="docs-catalog.html#part-2">Custom Filters', catalog)
        if build.CONNECTED_BROWSERS:
            self.assertIn('href="docs-catalog.html#part-7">Deals &amp; profiles', catalog)
            self.assertIn('href="docs-catalog.html#part-3">Send to Market', catalog)
        else:
            self.assertIn('href="docs-catalog.html#part-5">Saved setups', catalog)
            self.assertNotIn("Send to Market", catalog)
        self.assertEqual(catalog.count('href="docs-trade-bot.html#catalog-ids"'), 1)
        self.assertIn("Install Catalog helper", build.docs()["docs-catalog.html"])

    def test_product_leads_are_short_and_name_the_product(self):
        for product in build.PRODUCTS:
            page = build.product(product)
            lead = page.split('class="intro">', 1)[1].split('</div>', 1)[0]
            self.assertIn('<h1><span class="product-label">' + product['name'], lead)
            self.assertIn(build.PLATFORM if product['id'] == 'catalog' else '64-bit Windows', lead)
            self.assertIn(product['headline'] + '</h1>', lead)
            self.assertLessEqual(len(product['summary'].split()), 10)
            self.assertEqual(lead.count('<p>'), 1)
            self.assertEqual(lead.count('<a '), 2)
            self.assertNotIn('product-name', lead)
        catalog = build.product(build.PRODUCTS[2])
        self.assertIn('Get Catalog', catalog)
        self.assertNotIn('Compare editions', catalog)
        self.assertNotIn('Screenshot &middot;', catalog)
        self.assertNotIn('class="screen-note"', build.home())

    def test_trade_totals_and_generated_review_name(self):
        product = build.product(next(p for p in build.PRODUCTS if p["id"] == "trade-bot"))
        upgrade = build.feature_page("upgrade-finder")
        downgrade = build.feature_page("downgrade-finder")
        offered_value, requested_value = 12000, 8000 + 4500
        offered_rap, requested_rap = 10280, 7205 + 3750
        self.assertIn(f"<dt>Offer</dt><dd>{8000:,} + {4500:,} = {requested_value:,}</dd>", upgrade)
        self.assertIn(f"<dt>Request</dt><dd>{offered_value:,} exceeds each offered item</dd>", upgrade)
        self.assertIn(f"{offered_value:,} \u2192 {requested_value:,}", downgrade)
        self.assertIn(f"{offered_rap:,} \u2192 {requested_rap:,}", downgrade)
        self.assertIn("DownPinstripe1", build.docs()["docs-trade-bot.html"])
        self.assertIn('class="shot review"', build.docs()["docs-trade-bot.html"])
        self.assertIn('trade-down-dark.webm', product)

    def test_market_drafts_and_static_thresholds(self):
        draft = build.feature_page("ad-poster")
        self.assertIn('class="shot ad-poster"', draft)
        self.assertIn('data-light-href="../../assets/ad-poster-light.webp"', draft)
        self.assertIn("Both sites are on by default. Disable either in Settings.", draft)
        self.assertIn("Every enabled list runs", draft)
        self.assertNotIn("Draft 1", draft)
        guide = build.docs()["docs-rolimons.html"]
        self.assertIn("24 minutes", guide)
        self.assertIn("15 minutes", guide)
        alerts = build.feature_page("trade-alerts")
        self.assertIn(f"<dt>Wanted value</dt><dd>{8000:,}</dd>", alerts)
        self.assertIn(f"<dt>50% extra</dt><dd>{8000 * 50 // 100:,}</dd>", alerts)
        self.assertIn(f"<dt>Total limit</dt><dd>{8000 + 8000 * 50 // 100:,}</dd>", alerts)
        deals = build.feature_page("adurite-deals")
        self.assertIn(f"<dt>Maximum price</dt><dd>${12000 * 3 // 1000}</dd>", deals)
        self.assertIn("$3 per 1,000", deals)

    def test_catalog_native_export_and_filter_outcome(self):
        product = build.product(next(p for p in build.PRODUCTS if p["id"] == "catalog"))
        evidence = product.split('id="catalog-results"', 1)[1].split('</section>', 1)[0]
        self.assertIn('class="catalog-preview"', evidence)
        self.assertNotIn("assets/popup", product)
        self.assertNotIn("Sample limiteds", product)
        self.assertIn('data-theme-image="catalog-filters"', product)
        self.assertIn("filters to Rolimon’s", product)
        self.assertNotIn("2,595", product)
        for label in ("Sellers", "Owners", "Total copies", "Hoarded", "Upmark"):
            self.assertIn(label.lower(), product.lower())
        self.assertIn('href="docs-trade-bot.html#catalog-ids"', product)
        self.assertEqual('href="docs-catalog.html#part-3"' in product, bool(build.CONNECTED_BROWSERS))
        self.assertIn("Copy IDs for Trades", product)
        self.assertEqual("Send to Market" in product, bool(build.CONNECTED_BROWSERS))
        self.assertEqual("Market on Windows" in product, bool(build.CONNECTED_BROWSERS))
        guide = build.docs()["docs-catalog.html"]
        for phrase in ("Min Sellers", "Min Owners", "56, then 8, then 5"):
            self.assertIn(phrase, guide)
        self.assertNotIn('<ol', evidence)
        home = build.home()
        self.assertIn('id="catalog-results"><img src="assets/catalog-filters-dark.webp"', home)
        self.assertNotIn("assets/popup", home)
        self.assertEqual(product.count('data-metrics="'), 5)
        self.assertIn('class="threshold"', product)
        self.assertNotIn("2,595 items &rarr; 5 matches", home)
        self.assertIn('href="catalog.html#catalog-results"', home)
        self.assertIn('id="pick-catalog" href="catalog.html"', home)

    def test_no_data_credit_or_obsolete_simulated_controls(self):
        pages = [build.home(), build.downloads(), build.extensions(),
                 *(build.product(product) for product in build.PRODUCTS),
                 *(build.feature_page(slug) for slug in build.FEATURES), *build.docs().values()]
        for html in pages:
            self.assertNotRegex(html, r"(?i)data from\s+Ro\w+")
            for obsolete in ('id="zoom"', 'class="swap"'):
                self.assertNotIn(obsolete, html)
            self.assertNotRegex(html, r'<(?:input|button)[^>]+id="(?:amount|by-value|by-rap)"')
        self.assertIn("RoUtility", build.docs()["docs-rolimons.html"])  # Functional service names remain available.

    def test_legacy_fragments_identify_static_content(self):
        home = build.home()
        self.assertIn('id="by-value" href="trades.html#by-value"', home)
        self.assertIn('id="by-rap" href="trades.html#by-rap"', home)
        self.assertIn('id="by-value"', build.product(build.PRODUCTS[0]))
        self.assertIn('id="by-rap"', build.product(build.PRODUCTS[0]))
        for slug in build.FEATURES:
            self.assertIn('id="amount"', build.feature_page(slug))
            self.assertNotIn('<details class="feature-example"', build.feature_page(slug))
        self.assertIn('id="public-only">Open <code translate="no">Item history</code> when the seller shares a copy ID (UAID)', build.feature_page("adurite-deals"))
        self.assertIn("location.replace", (build.ROOT / "main.js").read_text(encoding="utf8"))

    def test_product_fragments_lead_to_related_content(self):
        pages = {p["id"]: build.product(p) for p in build.PRODUCTS}
        self.assertIn('id="owned-copies" href="docs-trade-bot.html#part-3"', pages["trade-bot"])
        self.assertIn('id="prepared-matches" href="docs-trade-bot.html#part-4"', pages["trade-bot"])
        self.assertIn('id="scraper" href="market/adurite-deals/index.html"', pages["rolimons"])
        self.assertIn('id="deals"', pages["rolimons"])
        self.assertIn('id="trade-alerts"', pages["rolimons"])
        self.assertIn('href="market/trade-alerts/index.html"', pages["rolimons"])
        self.assertIn('id="popup"', pages["catalog"])
        self.assertIn('id="drop-settings"', pages["catalog"])
        self.assertIn('href="docs-catalog.html#drop-detection"', pages["catalog"])
        for slug in ("trade-alerts", "adurite-deals"):
            self.assertIn(f'docs-rolimons.html#part-{build.FEATURES[slug]["guide"]}', build.feature_page(slug))

    def test_app_features_are_visible_without_javascript(self):
        for product in build.PRODUCTS:
            html = build.product(product)
            for label, benefit in product["features"]:
                with self.subTest(product=product["id"], label=label):
                    self.assertIn(build.escape(label), html)
                    self.assertIn(build.inline(benefit).replace('<a href=', '<a id="owned-copies" href='), html) if label == "Review" else self.assertIn(build.inline(benefit), html)
            self.assertIn('class="product-features"', html)

    def test_discord_setup_links_work_without_scripts(self):
        pages = {p["id"]: build.product(p) for p in build.PRODUCTS}
        for key in ("rolimons", "trade-bot"):
            self.assertIn(f'href="docs-{key}.html#part-{4 if key == "trade-bot" else 1}"', pages[key])
            self.assertNotIn("Leave this off", pages[key])
        guide = build.docs()["docs-rolimons.html"]
        alerts, sender = guide.split('id="part-7"')
        self.assertIn("Channel assignments", alerts)
        self.assertIn("Setup name", sender)
        for label in ("Send once", "Interval", "Start sending", "Auto-stop"):
            self.assertIn(label, sender)
        self.assertNotIn("webhook", sender)
        self.assertNotIn("personal accounts", sender)

    def test_extensions_describe_availability_without_implying_downloads(self):
        html = build.extensions()
        self.assertIn('href="docs-adurite.html#adurite-helper-guide"', html)
        self.assertNotIn("Get Adurite Helper", html)
        self.assertIn(build.chrome_button(), html)
        spotlight = html.split('class="catalog-spotlight"', 1)[1].split("</section>", 1)[0]
        self.assertEqual(spotlight.count("<p>"), 1)
        self.assertEqual(spotlight.count("<a "), 2 + bool(build.FIREFOX_VERSION))
        self.assertIn('href="catalog.html"', spotlight)
        self.assertNotIn("No Windows app required", spotlight)
        downloads = build.downloads().split('class="catalog-choices"', 1)[1].split("</section>", 1)[0]
        self.assertIn('href="docs-catalog.html"', downloads)
        self.assertIn('href="catalog-privacy.html"', downloads)
        self.assertNotIn(" download href=", html)
        self.assertIn("export item IDs", html)
        self.assertNotIn("Compare editions", html)
        self.assertIn('href="#catalog-setup"', downloads)
        for product in build.PRODUCTS:
            page = build.product(product)
            self.assertNotIn("See the example", page)
            self.assertIn(f'href="docs-{product["id"]}.html', page)

    def test_desktop_extensions_are_optional(self):
        pages = {p["id"]: build.product(p) for p in build.PRODUCTS}
        for app in ("trade-bot", "rolimons"):
            self.assertIn(f'href="docs-{app}.html#part-{4 if app == "trade-bot" else 1}"', pages[app])
        self.assertIn('href="docs-adurite.html#adurite-helper-guide"', build.extensions())
        self.assertNotIn("Extension source", build.extensions())
        self.assertIn("Monitoring does not require Adurite Helper", build.docs()["docs-rolimons.html"])

    def test_market_native_draft_details_and_eligibility(self):
        market = build.product(next(p for p in build.PRODUCTS if p["id"] == "rolimons"))
        self.assertIn("market-post-dark.webm", market)
        self.assertIn("market-post-light.webm", market)
        self.assertIn("Start poster", build.docs()["docs-rolimons.html"])
        feature = build.feature_page("adurite-deals")
        self.assertNotIn("for adults only", feature)
        self.assertIn('href="../../docs-terms.html"', feature)
        home = build.home()
        self.assertNotIn("Open these setup instructions on your computer.", home)
        self.assertIn(build.EXTENSION_LABEL, home)
        self.assertNotIn("Stage needs", home)

    def test_product_content_is_escaped_and_links_are_restricted(self):
        product = build.PRODUCTS[0]
        with patch.dict(product, features=[("<label>", "A & B")]):
            self.assertIn("<dt>&lt;label&gt;</dt><dd>A &amp; B</dd>", build.product(product))
        with patch.dict(product, summary="[Unavailable](javascript:alert)"), self.assertRaises(ValueError):
            build.product(product)
