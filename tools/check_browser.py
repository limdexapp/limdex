"""Check a local site build in disposable, offline Chromium contexts.

Install Playwright and its Chromium build first. To include accessibility checks,
supply a locally reviewed axe-core script with --axe. No server is required.
"""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright

DIST = Path(__file__).resolve().parents[1] / "site" / "dist"
TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]


def accessibility(page, script):
    # axe's stylesheet XHR is blocked by file: isolation. Supply identical
    # constructable sheets for the audit only. Keep the original CSP enforced.
    styles = [(DIST / name).read_text(encoding="utf8") for name in ("assets/palette.css", "style.css")]
    page.evaluate("""styles => {
        document.adoptedStyleSheets = styles.map(text => {
            const sheet = new CSSStyleSheet();
            sheet.replaceSync(text);
            return sheet;
        });
        document.querySelectorAll('link[rel=stylesheet]').forEach(link => link.remove());
    }""", styles)
    page.evaluate("() => {" + script + "\n}")
    return page.evaluate("""async tags => {
        const audit = await axe.run(document, {runOnly:{type:'tag',values:tags}});
        return audit.violations.map(rule => [rule.id, rule.nodes.map(node => node.target)]);
    }""", TAGS)


def check_examples(page):
    """Verify preview, fallback link and both zoom levels, including hidden tabs."""
    suffix = "-light" if page.locator("html").get_attribute("data-theme") == "light" else ""
    captures = page.locator(".shot").evaluate_all("""async shots => {
        const viewer = document.querySelector("#viewer");
        const zoom = document.querySelector("#zoom");
        const results = [];
        for (const shot of shots) {
            const img = shot.querySelector("img");
            img.loading = "eager";
            await img.decode();
            const preview = img.currentSrc;
            if (img.naturalWidth !== +img.getAttribute("width") ||
                img.naturalHeight !== +img.getAttribute("height")) throw Error(preview);
            shot.click();
            const enlarged = viewer.querySelector("img");
            await enlarged.decode();
            if (!viewer.open || enlarged.currentSrc !== preview) throw Error(preview);
            zoom.click();
            if (enlarged.currentSrc !== preview || enlarged.width !== img.naturalWidth ||
                enlarged.height !== img.naturalHeight) throw Error(preview);
            zoom.click();
            const closed = new Promise(resolve => viewer.addEventListener("close", resolve, {once: true}));
            document.querySelector("#close").click();
            await closed;
            if (viewer.open || viewer.querySelector("img")) throw Error(preview);
            results.push([shot.classList[1], preview, shot.href]);
        }
        return results;
    }""")
    for stem, preview, full in captures:
        assert preview == full and full.endswith(f"/assets/{stem}{suffix}.webp"), (preview, full)


def interactions(page, width):
    def visit(name):
        page.goto((DIST / (name + ".html")).as_uri())

    visit("index")
    for key in ("trade-bot", "rolimons", "catalog"):
        tab = page.locator("#pick-" + key)
        tab.click()
        preview = page.get_by_role("tabpanel")
        assert preview.get_attribute("id") == "show-" + key
        assert preview.locator(".selected-job").text_content() == tab.locator("small").text_content()
        assert preview.locator(".selected-job").is_visible() == (width <= 900)
        assert preview.locator(".selection span").evaluate("""label => {
            const range = document.createRange();
            range.selectNodeContents(label);
            return range.getClientRects().length === 1 &&
                label.getBoundingClientRect().right <= innerWidth &&
                document.documentElement.scrollWidth <= innerWidth;
        }"""), (key, width)
    page.locator("#pick-catalog").press("Home")
    page.locator("#pick-trade-bot").press("End")
    assert page.locator(".bar .button").get_attribute("href") == "downloads.html#catalog"
    page.locator("#show-catalog .button").click()
    assert page.url.endswith("catalog.html")
    assert page.locator(".bar .button").get_attribute("href") == "downloads.html#catalog"
    page.go_back()
    assert page.locator("#pick-catalog").get_attribute("aria-selected") == "true"
    page.locator("#theme").click()
    check_examples(page)
    theme = page.locator("html").get_attribute("data-theme")
    page.reload()
    assert theme == page.locator("html").get_attribute("data-theme")
    check_examples(page)
    page.locator("#show-catalog .shot").click()
    enlarged = page.locator("#viewer img")
    enlarged.evaluate("image => image.decode()")
    suffix = "-light" if theme == "light" else ""
    assert enlarged.get_attribute("src").endswith(f"/assets/filters{suffix}.webp")
    page.keyboard.press("Escape")
    page.locator("#theme").click()
    check_examples(page)
    if width < 761:
        page.locator("#mobile").click()
        page.keyboard.press("Escape")
        assert page.locator("#mobile").get_attribute("aria-expanded") == "false"
    visit("downloads")
    page.locator('.download-heading a[href="#extensions"]').click()
    page.locator('.helper a[href="#catalog"]').click()
    assert page.get_by_role("tabpanel").get_attribute("id") == "catalog"
    assert page.locator("#catalog h2").evaluate("""h => {
        const top = h.getBoundingClientRect().top;
        return top >= document.querySelector("header").getBoundingClientRect().bottom && top < innerHeight;
    }""")
    page.locator('.helpers a[href="docs.html#part-3"]').click()
    assert page.url.endswith("docs.html#part-3")
    assert "Not detected" in page.locator("#part-3").locator("..").inner_text()
    visit("downloads")
    page.locator("#get-trade-bot").press("Space")
    assert page.url.endswith("#trade-bot")
    for key, target in [("End", "catalog"), ("ArrowRight", "trade-bot"), ("ArrowLeft", "catalog"),
                        ("Home", "trade-bot"), ("ArrowRight", "rolimons")]:
        page.locator('[role=tab][aria-selected=true]').press(key)
        assert page.url.endswith("#" + target)
        assert page.locator('[role=tab]:focus').get_attribute("aria-controls") == target
        assert page.get_by_role("tabpanel").get_attribute("id") == target
    page.reload()
    page.locator("#rolimons .actions .text").click()
    assert page.url.endswith("docs-install.html")
    page.go_back()
    assert page.get_by_role("tabpanel").get_attribute("id") == "rolimons"
    market = page.locator("#rolimons")
    market.get_by_role("radio", name="32-bit (x86)").check()
    assert page.url.endswith("?arch=x86#rolimons")
    page.reload()
    assert market.get_by_role("radio", name="32-bit (x86)").is_checked()
    assert "WOW64" not in market.inner_text()
    assert "Visual C++ v14 x86" in market.locator("details").first.text_content()
    assert "rolimons-app-windows-x86.zip" in market.locator("details").last.locator(".command code").text_content()
    assert market.locator(".actions .text").get_attribute("href") == "docs-install.html?arch=x86"
    market.locator(".actions .button").click()
    build = market.locator(".build-script")
    assert build.is_visible() and market.locator("summary:focus").count() == 1
    assert "--arch x86" in build.locator("code").text_content()
    assert "build_curl_x86.py" in build.locator("code").text_content()
    build.locator("pre").evaluate("node => node.scrollTop = 90")
    market.get_by_role("radio", name="64-bit (x64)").check()
    assert "--arch x64" in build.locator("code").text_content()
    assert "build_curl_x86.py" not in build.locator("code").text_content()
    assert build.locator("pre").evaluate("node => node.scrollTop") == 0
    market.get_by_role("radio", name="32-bit (x86)").check()
    market.get_by_role("link", name="Build guide", exact=True).click()
    page.wait_for_url((DIST / "docs-source.html").as_uri() + "?arch=x86#part-4")
    page.locator("[data-x86-only] .command").wait_for(state="visible")
    assert page.locator("code[data-x86]").count() == 3
    assert all("--arch x86" in text for text in page.locator("code[data-x86]").all_text_contents())
    field = page.get_by_role("searchbox")
    for query in ("build", "curl_cffi", "wow64", "32bit", "32-bit"):
        field.fill(query)
        assert page.locator("#results a").first.get_attribute("href") == "docs-source.html?arch=x86#part-4", query
    for query in ("64bit", "x64"):
        field.fill(query)
        assert page.locator("#results a").first.get_attribute("href") == "docs-source.html#part-4", query
    field.press("Escape")
    page.get_by_role("radio", name="64-bit (x64)").check()
    assert not page.locator("[data-x86-only] .command").is_visible()
    assert all("--arch x64" in text for text in page.locator("code[data-x86]").all_text_contents())
    visit("downloads")
    page.locator("#theme").click()
    check_examples(page)
    page.locator("#theme").click()
    for i, key in enumerate(("trade-bot", "rolimons", "catalog"), 1):
        page.goto((DIST / "downloads.html").as_uri() + "#" + key)
        panel = page.get_by_role("tabpanel")
        assert panel.get_attribute("id") == key
        panel.locator("summary").nth(1).click()
        assert panel.locator(".shortcuts kbd").first.is_visible()
        panel.locator("details").nth(1).locator("a").click()
        assert page.url.endswith(f"docs-shortcuts.html#part-{i}")
    visit("docs")
    search = page.get_by_role("searchbox")
    page.keyboard.press("Control+k")
    assert search.evaluate("input => input === document.activeElement")
    for query in ("curl_cffi", "wow64", "32bit"):
        search.fill(query)
        assert page.locator("#results a").first.get_attribute("href") == "docs-source.html?arch=x86#part-4", query
    for query in ("extensions", "puzzle", "not detected"):
        search.fill(query)
        assert page.locator("#results a").first.get_attribute("href") == "docs.html#part-3", query
    for query, destination in [("cookie importer", "privacy.html#part-2"),
                               ("Adurite sniper", "rolimons.html#part-5"),
                               ("upgrade finder", "trade-bot.html#part-1"),
                               ("downgrade finder", "trade-bot.html#part-1"),
                               ("free scraper", "rolimons.html#part-3")]:
        search.fill(query)
        assert page.locator("#results a").first.get_attribute("href") == "docs-" + destination, query
    search.fill("x32")
    search.press("ArrowDown")
    assert page.locator("#results a:focus").get_attribute("href") == "docs-source.html?arch=x86#part-4"
    page.keyboard.press("ArrowUp")
    assert search.evaluate("input => input === document.activeElement")
    search.fill("no-such-result-12345")
    assert "No matches" in page.locator("#count").inner_text()
    for query, target in [("Catalog privacy", "catalog-privacy.html#part-1"),
                          ("Firefox editions", "docs-catalog.html#part-6"),
                          ("Discord", "docs-rolimons.html#part-6"),
                          ("Discord Sender", "docs-rolimons.html#part-7"),
                          ("Connect Discord", "docs-rolimons.html#part-6"),
                          ("Trades Discord", "docs-trade-bot.html#part-7"),
                          ("support", "docs-troubleshooting.html#part-8")]:
        search.fill(query)
        assert page.locator("#results a").first.get_attribute("href") == target, query
    for query, target in [("privacy", "privacy-policy.html#part-1"),
                          ("terms of use", "terms.html#part-1"), ("privacy contact", "privacy-policy.html#part-5"), ("windows", "install.html#part-1"),
                          ("keybinds", "shortcuts.html#part-1"), ("key bindings", "shortcuts.html#part-1"),
                          ("keyboard shortcuts", "shortcuts.html#part-1"), ("Alt+ArrowUp", "shortcuts.html#part-1"),
                          ("Ctrl+D", "shortcuts.html#part-1"), ("Market Ctrl+D", "shortcuts.html#part-2"),
                          ("Ctrl+drag", "shortcuts.html#part-2"), ("F2", "shortcuts.html#part-2"),
                          ("Catalog shortcuts", "shortcuts.html#part-3"),
                          ("how to export", "catalog.html#part-2"), ("serial", "trade-bot.html#part-3")]:
        search.fill(query)
        assert page.locator("#results a").first.get_attribute("href") == "docs-" + target
    search.press("Enter")
    page.wait_for_url("**/docs-trade-bot.html#part-3")
    page.locator(".shot.owned-copies").click()
    page.locator("#viewer img").evaluate("image => image.decode()")
    page.keyboard.press("Escape")
    assert not page.locator("#viewer").is_visible()
    visit("rolimons")
    assert page.evaluate("""async () => {
        const [first, second] = document.querySelectorAll(".shot");
        const viewer = document.querySelector("#viewer");
        const closed = new Promise(resolve => viewer.addEventListener("close", resolve, {once: true}));
        first.click();
        viewer.close();
        second.click();
        await closed;
        const image = viewer.querySelector("img");
        if (!image || !viewer.open || image.src !== second.href) return false;
        await image.decode();
        viewer.close();
        return true;
    }"""), "Quickly reopening the viewer lost the second screenshot"
    visit("trade-bot")
    page.emulate_media(reduced_motion="reduce")
    serial = page.locator("#owned-copies")
    assert serial.locator("button").count() == 0
    selected = serial.locator(".shot.owned-copies")
    assert "excluded" in selected.get_attribute("aria-label")
    assert not selected.inner_text().strip()


def features(page, width):
    for product, folder, slugs in [
        ("rolimons", "market", ("adurite-deals", "trade-alerts", "ad-poster")),
        ("trade-bot", "trades", ("upgrade-finder", "downgrade-finder")),
    ]:
        for slug in slugs:
            path = f"{folder}/{slug}/index.html"
            page.goto((DIST / (product + ".html")).as_uri())
            page.locator(f'.product-features a[href="{path}"]').press("Enter")
            page.wait_for_url((DIST / path).as_uri())
            assert page.locator("#navigation [aria-current]").get_attribute("href") == f"../../{product}.html"
            if slug == "ad-poster":
                drafts = page.locator(".rotation li")
                before = drafts.all_text_contents()
                page.locator(".swap").press("Enter")
                assert drafts.all_text_contents() == before[::-1]
            else:
                slider = page.locator("#amount")
                status = page.locator("output")
                messages = {
                    "adurite-deals": ("$0.12", "$120.00", "3", "Maximum price $36.00"),
                    "trade-alerts": ("exceeds your limit", "fits your limit", "55", "Up to 4,400 in extras"),
                    "upgrade-finder": ("get 1,000", "give 1,000", "4000", "equal value"),
                    "downgrade-finder": ("give 1,000", "get 1,000", "4000", "equal value"),
                }
                low, high, edge, text = messages[slug]
                slider.press("Home")
                assert low in status.inner_text()
                slider.press("End")
                assert high in status.inner_text()
                if slug == "adurite-deals":
                    assert slider.input_value() == "10" and "Maximum price $120.00" in status.inner_text()
                slider.fill(edge)
                assert text in status.inner_text()
                if slug == "adurite-deals":
                    public = page.get_by_role("checkbox", name="Public UAID only")
                    assert not public.is_checked() and "Any UAID" in status.inner_text()
                    public.press("Space")
                    assert "Public UAID required" in status.inner_text()
                    slider.fill("2.8")
                    assert "Maximum price $33.60" in status.inner_text()
                    public.uncheck()
                    assert "Any UAID" in status.inner_text()
                    slider.fill("2.7")
                    assert "Maximum price $32.40" in status.inner_text()
                if slug == "trade-alerts":
                    assert "exceeds your limit" in status.inner_text()
                    slider.press("ArrowRight")
                    assert "fits your limit" in status.inner_text()
            page.locator(".shot").click()
            page.locator("#viewer img").evaluate("image => image.decode()")
            assert page.locator("#view-label").inner_text() == "Product screenshot"
            assert page.locator("#viewer img").get_attribute("alt")
            page.keyboard.press("Escape")
            check_examples(page)
            for _ in range(2):
                page.locator("#theme").click()
                check_examples(page)
            page.locator(".feature-lead .button").click()
            assert page.get_by_role("tabpanel").get_attribute("id") == product
            page.go_back()
            assert page.url.endswith(path)
    if width <= 760:
        page.locator("#mobile").click()
    page.locator('#navigation a[href$="extensions.html"]').click()
    check_examples(page)
    for section in ("catalog", "adurite-helper", "credential-sync"):
        page.locator(f"#{section} .button").click()
        page.wait_for_url("**/downloads.html#" + section)
        page.locator("#" + section).wait_for(state="visible")
        if section == "catalog":
            assert page.get_by_role("tabpanel").get_attribute("id") == section
        page.go_back()
        page.wait_for_url("**/extensions.html")
        check_examples(page)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--axe", type=Path, help="Local path to axe.min.js")
    args = parser.parse_args()
    axe = args.axe.read_text(encoding="utf8") if args.axe else None
    pages = sorted(DIST.rglob("*.html"))
    if not pages:
        raise SystemExit("Run python site/build.py first")
    errors = []
    checked = 0
    cancelled = set()

    def failed(request):
        # Chromium can cancel an image load when a new theme or navigation
        # supersedes it. Verify every such image separately below.
        if (request.resource_type == "image" and request.failure == "net::ERR_ABORTED"
                and request.url.startswith("file:") and request.url.endswith(".webp")):
            cancelled.add(request.url)
        else:
            errors.append((request.url, request.failure))

    with sync_playwright() as runner:
        browser = runner.chromium.launch()
        page = browser.new_page(offline=True, java_script_enabled=False)
        page.set_viewport_size({"width": 320, "height": 700})
        page.goto((DIST / "index.html").as_uri())
        page.locator("#pick-rolimons").click()
        assert page.url.endswith("rolimons.html")
        page.locator("#navigation a").last.click()
        assert page.locator("#guides").is_visible()
        page.goto((DIST / "downloads.html").as_uri())
        for key in ("catalog", "rolimons", "trade-bot"):
            page.locator("#get-" + key).click()
            assert page.locator("#" + key).is_visible()
            assert page.locator("#" + key + " .button").is_visible()
        for key in ("rolimons", "trade-bot"):
            page.locator("#get-" + key).click()
            release = page.locator("#" + key)
            release.locator("summary").first.click()
            x64, x86 = release.locator(".build-script pre").all_inner_texts()
            assert "--arch x64" in x64 and "build_curl_x86.py" not in x64
            assert x86.count("--arch x86") == 2
            assert ("tools/build_curl_x86.py" in x86) == (key == "rolimons")
            if key == "rolimons":
                assert x86.index("tools/build_curl_x86.py") < x86.index("pip install")
            assert "Visual C++ v14 x86" in release.inner_text()
            release.locator("summary").last.click()
            assert "-x86.zip.sha256" in release.inner_text()
            assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
        page.goto((DIST / "catalog-privacy.html").as_uri())
        assert page.get_by_role("heading", name="Limdex Catalog privacy notice").is_visible()
        for address in ("privacy", "support"):
            assert page.locator(f'article a[href="mailto:{address}@limdex.app"]').is_visible()
        page.locator('article a[href="docs-terms.html#part-1"]').click()
        assert page.url.endswith("docs-terms.html#part-1")
        for route in [*sorted(DIST.glob("*/*/index.html")), DIST / "extensions.html"]:
            page.goto(route.as_uri())
            assert page.locator(".shot").first.is_visible()
            assert page.locator(".button").last.is_visible()
            if route.name == "index.html":
                assert page.locator("output, .rotation ol").is_visible()
                assert not page.locator("#amount, .swap").is_visible()
                if route.parent.name != "ad-poster":
                    expected = {
                        "upgrade-finder": ("12,500", "give 500"),
                        "downgrade-finder": ("12,500", "get 500"),
                        "trade-alerts": ("Up to 4,000", "exceeds your limit"),
                        "adurite-deals": ("$36.00", "Any UAID"),
                    }
                    result = page.locator("output").inner_text()
                    assert all(part in result for part in expected[route.parent.name]), result
        page.close()
        for theme in ("light", "dark"):
            for width in (320, 390, 768, 1024, 1440):
                page = browser.new_page(offline=True, service_workers="block", color_scheme=theme,
                                        viewport={"width": width, "height": 900})
                page.set_default_timeout(6000)
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
                page.on("request", lambda r: errors.append(r.url) if not r.url.startswith("file:") else None)
                page.on("requestfailed", failed)
                for path in pages:
                    page.goto(path.as_uri())
                    page.evaluate("document.fonts.ready")
                    check_examples(page)
                    page.evaluate("""async () => {
                        for (const image of document.images) image.loading = "eager";
                        await Promise.all([...document.images].map(image => image.decode()));
                    }""")
                    if path.name == "downloads.html":
                        page.evaluate("document.querySelectorAll('details').forEach(d => d.open = true)")
                    tabs = page.locator(".download-tabs [role=tab]").all()
                    for tab in tabs or [None]:
                        if tab:
                            tab.click()
                        state = (path.relative_to(DIST).as_posix(), theme, width, tab.inner_text() if tab else "")
                        if page.evaluate("document.documentElement.scrollWidth > innerWidth"):
                            errors.append((*state, "horizontal overflow"))
                        if axe:
                            for issue in accessibility(page, axe):
                                errors.append((*state, issue))
                    checked += 1
                interactions(page, width)
                features(page, width)
                page.close()
                print(f"{checked} page checks complete", flush=True)
        # Decode every screenshot, even if no test selected it.
        assets = [file.as_uri() for file in (DIST / "assets").glob("*.webp")]
        page = browser.new_page(offline=True)
        page.goto((DIST / "index.html").as_uri())
        decoded = page.evaluate("""urls => Promise.all(urls.map(async url => {
            const img = new Image();
            img.src = url;
            await img.decode();
            return img.src;
        }))""", assets)
        assert cancelled <= set(decoded), cancelled.difference(decoded)
        print(f"{len(decoded)} images decoded, including {len(cancelled)} cancelled candidates")
        browser.close()
    if errors:
        raise SystemExit(errors)
    print("Offline browser checks passed", "with axe-core" if axe else "without axe-core")


if __name__ == "__main__":
    main()
