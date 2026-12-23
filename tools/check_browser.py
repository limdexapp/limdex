"""Check a local site build in disposable, offline Chromium contexts.

Install Playwright and its Chromium build first. To include accessibility checks,
supply a locally reviewed axe-core script with --axe. No server is required.
"""
import argparse
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlparse
from playwright.sync_api import sync_playwright

DIST = Path(__file__).resolve().parents[1] / "site" / "dist"
CATALOG = json.loads((DIST.parent / "releases.json").read_text(encoding="utf8"))["limdex-catalog"]
CONNECTED = any(version and tuple(map(int, version.split("."))) >= (1, 4, 0)
                for version in (CATALOG["version"], CATALOG["firefox_version"]))
TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]


def accessibility(page, script, scope=None):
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
    return page.evaluate("""async ([tags, scope]) => {
        const audit = await axe.run(scope ? document.querySelector(scope) : document, {runOnly:{type:'tag',values:tags}});
        return audit.violations.map(rule => [rule.id, rule.nodes.map(node => node.target)]);
    }""", [TAGS, scope])


def ready_image(page, image):
    """Load before decoding; lazy offscreen captures otherwise may never start."""
    image.evaluate('node => { node.loading = "eager"; }')
    page.wait_for_function('node => node.complete && node.naturalWidth > 0',
                           arg=image.element_handle(), timeout=6000)
    image.evaluate('node => node.decode()')


def check_examples(page):
    """The viewer opens the exact themed file and restores focus."""
    shots = page.locator(".shot:visible")
    for i in range(shots.count()):
        shot = shots.nth(i)
        shot.scroll_into_view_if_needed(timeout=6000)
        assert shot.get_attribute("aria-label") and shot.get_attribute("data-description")
        assert shot.locator(".shot-meta").count() == 0
        assert shot.evaluate("node => getComputedStyle(node).cursor") == "zoom-in"
        shot.focus()
        page.keyboard.press("Tab")
        page.keyboard.press("Shift+Tab")
        assert shot.evaluate("node => node === document.activeElement")
        preview = shot.locator("img")
        ready_image(page, preview)
        source = preview.evaluate("image => image.currentSrc")
        assert source == shot.evaluate("node => node.href")
        shot.click()
        viewer = page.locator("#viewer")
        assert viewer.get_attribute("aria-label") == shot.get_attribute("data-title")
        assert viewer.locator("#view-label").inner_text() == shot.get_attribute("data-title")
        image = viewer.locator("img")
        ready_image(page, image)
        assert image.evaluate("image => image.currentSrc") == source
        assert image.evaluate("image => image.naturalWidth > 0 && image.naturalHeight > 0")
        if page.viewport_size["width"] <= 700 and image.evaluate("image => image.naturalWidth") > 700:
            assert page.locator(".canvas").evaluate("node => node.scrollWidth > node.clientWidth")
        page.keyboard.press("Escape")
        assert not viewer.is_visible()
        assert shot.evaluate("node => node === document.activeElement")


def viewer_responsiveness(browser):
    """Show the pan cue only for scrollable images and start on useful content."""
    for width, height in ((1366, 768), (390, 844)):
        page = browser.new_page(offline=True, reduced_motion="reduce", viewport={"width": width, "height": height})
        for path, stem in (("docs-trade-bot.html", "review"), ("market/ad-poster/index.html", "ad-poster")):
            page.goto((DIST / path).as_uri())
            page.locator(".shot." + stem).click()
            ready_image(page, page.locator("#viewer img"))
            assert page.locator(".viewer-cue").is_visible() == (width <= 700)
            page.keyboard.press("Escape")
        page.close()
    for theme in ("light", "dark"):
        for width, height in ((320, 844), (390, 844), (1366, 768)):
            page = browser.new_page(offline=True, reduced_motion="reduce", color_scheme=theme, viewport={"width": width, "height": height})
            page.goto((DIST / "docs-rolimons.html").as_uri() + "#part-2")
            shot = page.locator('.shot.market-wanted')
            ready_image(page, shot.locator('img'))
            source = shot.locator('img').evaluate('image => image.currentSrc')
            shot.press("Enter")
            image = page.locator('#viewer img')
            ready_image(page, image)
            assert image.evaluate('image => image.currentSrc') == source
            assert image.evaluate('image => image.naturalWidth === 1264 && image.naturalHeight === 821')
            canvas = page.locator('.canvas')
            if width <= 700:
                page.wait_for_function("""() => {
                  const canvas = document.querySelector('.canvas');
                  return canvas.scrollLeft >= 625 && canvas.scrollLeft <= 635 && canvas.scrollTop >= 75;
                }""")
                initial = canvas.evaluate('node => node.scrollLeft')
                assert canvas.evaluate('node => node.scrollLeft + node.clientWidth') >= 900
                canvas.evaluate('node => node.scrollBy(-150, 0)')
                assert canvas.evaluate('node => node.scrollLeft') < initial
                canvas.evaluate('node => node.scrollBy(300, 0)')
                assert canvas.evaluate('node => node.scrollLeft') > initial
            else:
                assert canvas.evaluate('node => node.scrollWidth <= node.clientWidth + 1')
            page.keyboard.press('Escape')
            assert shot.evaluate('node => node === document.activeElement')
            page.close()


def viewer_enlargement(browser):
    """Keep useful fit, native-size detail and full pan access at every source."""
    cases = (("docs-trade-bot.html#part-2", ".shot.review"),
             ("docs-trade-bot.html#part-3", ".shot.trades-inventory"),
             ("docs-rolimons.html#part-2", ".shot.market-wanted"),
             ("market/trade-alerts/index.html", ".shot.market-wanted"),
             ("market/ad-poster/index.html", ".shot.ad-poster"))
    for theme in ("light", "dark"):
        for width, height, scale in ((1366, 768, 1), (1024, 768, 1), (768, 900, 1),
                                      (844, 390, 1), (390, 844, 1), (320, 844, 1),
                                      (683, 384, 2)):
            page = browser.new_page(offline=True, reduced_motion="reduce", color_scheme=theme,
                                    viewport={"width":width, "height":height}, device_scale_factor=scale)
            for route, selector in cases:
                path, _, fragment = route.partition('#')
                page.goto((DIST / path).as_uri() + ('#' + fragment if fragment else ''))
                shot = page.locator(selector)
                preview = shot.locator('img')
                ready_image(page, preview)
                inline = preview.bounding_box()['width']
                source = preview.evaluate('node => node.currentSrc')
                shot.click()
                image = page.locator('#viewer img')
                ready_image(page, image)
                page.wait_for_function('() => document.querySelector(".canvas img")?.complete && document.querySelector(".canvas img").naturalWidth > 0')
                page.wait_for_timeout(30)
                info = page.locator('.canvas').evaluate("""canvas => {
                  const image = canvas.querySelector('img');
                  return {natural:image.naturalWidth, painted:image.getBoundingClientRect().width,
                    cw:canvas.clientWidth, sw:canvas.scrollWidth, ch:canvas.clientHeight, sh:canvas.scrollHeight,
                    fit:image.classList.contains('viewer-fit')};
                }""")
                assert image.evaluate('node => node.currentSrc') == source
                assert info['painted'] <= info['natural'] + 1, (route, width, info)
                if info['fit']:
                    assert info['painted'] + 1 >= min(info['natural'], inline * 1.20), (route, width, inline, info)
                    assert info['sw'] <= info['cw'] + 2 and info['sh'] <= info['ch'] + 2, (route, width, info)
                    assert page.locator('.viewer-cue').is_hidden()
                else:
                    assert abs(info['painted'] - info['natural']) < 1, (route, width, info)
                    assert page.locator('.viewer-cue').is_visible()
                    canvas = page.locator('.canvas')
                    canvas.evaluate('node => node.scrollTo(0, 0)')
                    canvas.focus()
                    if info['sw'] > info['cw'] + 2:
                        page.keyboard.press('ArrowRight')
                        page.wait_for_function('() => document.querySelector(".canvas").scrollLeft > 0')
                    if info['sh'] > info['ch'] + 2:
                        page.keyboard.press('ArrowDown')
                        page.wait_for_function('() => document.querySelector(".canvas").scrollTop > 0')
                    page.wait_for_timeout(250)
                    assert canvas.evaluate("""node => {
                      node.scrollTo(node.scrollWidth, node.scrollHeight);
                      return node.scrollLeft + node.clientWidth >= node.scrollWidth - 2 &&
                             node.scrollTop + node.clientHeight >= node.scrollHeight - 2;
                    }""")
                    canvas.evaluate('node => node.scrollTo(0, 0)')
                    assert canvas.evaluate('node => node.scrollLeft === 0 && node.scrollTop === 0')
                assert page.locator('#close').is_visible()
                page.keyboard.press('Escape')
                assert page.locator('#viewer').is_hidden()
                assert shot.evaluate('node => node === document.activeElement')
                shot.click()
                page.locator('#close').click()
                assert shot.evaluate('node => node === document.activeElement')
            page.close()
        page = browser.new_page(offline=True, reduced_motion="reduce", color_scheme=theme, viewport={"width":1366, "height":768})
        for path, stem in (("docs-trade-bot.html", "review"), ("market/ad-poster/index.html", "ad-poster")):
            page.goto((DIST / path).as_uri())
            shot = page.locator(".shot." + stem)
            shot.click()
            page.wait_for_function('() => document.querySelector(".canvas img")?.naturalWidth > 0 && document.querySelector(".canvas img").classList.contains("viewer-fit")')
            assert page.locator('.viewer-cue').is_hidden()
            page.set_viewport_size({"width":683, "height":384})
            page.wait_for_function('() => !document.querySelector(".canvas img").classList.contains("viewer-fit")')
            assert page.locator('.viewer-cue').is_visible() and page.locator('#close').is_visible()
            page.set_viewport_size({"width":1920, "height":1200})
            page.wait_for_function('() => document.querySelector(".canvas img").classList.contains("viewer-fit")')
            assert page.locator('.viewer-cue').is_hidden()
            page.keyboard.press('Escape')
            assert shot.evaluate('node => node === document.activeElement')
            page.set_viewport_size({"width":1366, "height":768})
        page.close()
    nojs = browser.new_page(offline=True, reduced_motion="reduce", java_script_enabled=False, viewport={"width":1366, "height":768})
    for route, selector in cases:
        path, _, fragment = route.partition('#')
        nojs.goto((DIST / path).as_uri() + ('#' + fragment if fragment else ''))
        shot = nojs.locator(selector)
        assert shot.get_attribute('href').endswith('.webp')
        shot.click()
        assert nojs.url.endswith('.webp'), route
    nojs.close()


def trades_inventory_viewer(browser):
    for theme in ("light", "dark"):
        for width, height in ((320, 844), (390, 844), (1366, 768)):
            page = browser.new_page(offline=True, color_scheme=theme, viewport={"width": width, "height": height})
            page.goto((DIST / "docs-trade-bot.html").as_uri() + "#part-3")
            shot = page.locator('.shot.trades-inventory')
            ready_image(page, shot.locator('img'))
            source = shot.locator('img').evaluate('image => image.currentSrc')
            shot.press("Enter")
            image = page.locator('#viewer img')
            ready_image(page, image)
            assert image.evaluate('image => image.currentSrc') == source
            assert image.evaluate('image => image.naturalWidth === 1424 && image.naturalHeight === 861')
            canvas = page.locator('.canvas')
            page.wait_for_function("""() => {
              const canvas = document.querySelector('.canvas');
              return canvas.scrollLeft === 0 && canvas.scrollTop === 0;
            }""")
            if width <= 700:
                canvas.evaluate('node => node.scrollBy(300, 0)')
                assert canvas.evaluate('node => node.scrollLeft') > 0
                canvas.evaluate('node => node.scrollBy(-300, 0)')
                assert canvas.evaluate('node => node.scrollLeft') == 0
                overview = page.locator('.viewer-map')
                overview.wait_for(state='visible')
                assert source in overview.evaluate('node => node.style.backgroundImage')
                bounds = overview.bounding_box()
                assert abs(bounds['width'] * 861 / 1424 - bounds['height']) < 1
                overview.click(position={'x': bounds['width'] - 8, 'y': bounds['height'] - 8})
                page.wait_for_function('''() => {
                  const canvas = document.querySelector('.canvas');
                  const map = document.querySelector('.viewer-map').getBoundingClientRect();
                  const frame = document.querySelector('.viewer-map span').getBoundingClientRect();
                  return canvas.scrollLeft + canvas.clientWidth >= 1423 &&
                    canvas.scrollTop + canvas.clientHeight >= 860 &&
                    Math.abs(map.right - frame.right) < 1 && Math.abs(map.bottom - frame.bottom) < 1;
                }''')
            else:
                assert page.locator('.viewer-map').is_hidden()
            page.keyboard.press('Escape')
            assert shot.evaluate('node => node === document.activeElement')
            page.close()


def preview_history(browser):
    for width in (390, 1366):
        page = browser.new_page(offline=True, viewport={"width":width, "height":844})
        page.goto((DIST / "index.html").as_uri())
        for key in ("rolimons", "catalog"):
            page.locator(f'.jump[href="#show-{key}"]').click()
            assert page.url.endswith("#show-" + key)
            page.wait_for_function("key => document.querySelector('.jump[aria-current]')?.hash === '#show-'+key", arg=key, timeout=3000)
        page.go_back()
        page.wait_for_url("**#show-rolimons")
        page.go_forward()
        page.wait_for_url("**#show-catalog")
        page.locator("#pick-catalog").click()
        assert page.url.endswith("catalog.html")
        page.go_back()
        page.wait_for_url("**#show-catalog")
        page.close()


def primary_workflow_search(browser):
    """Common task names lead to the actionable guides."""
    page = browser.new_page(offline=True, viewport={"width": 390, "height": 844})
    page.goto((DIST / "docs.html").as_uri())
    for query, target in (("mass send", "docs-trade-bot.html#part-4"),
                          ("bulk send", "docs-trade-bot.html#part-4"),
                          ("trade sender", "docs-trade-bot.html#part-4"),
                          ("auto post", "docs-rolimons.html#part-1"),
                          ("auto poster", "docs-rolimons.html#part-1"),
                          ("custom filters", "docs-catalog.html#part-2"),
                          ("upmark", "docs-catalog.html#part-2"),
                          ("paste ids", "docs-trade-bot.html#part-1"),
                          ("stage", "docs-catalog.html#part-3")):
        page.locator('input[type="search"]').fill(query)
        assert page.locator('#results a').first.get_attribute('href').endswith(target), query
    page.close()

SLUG = {"rolimons": "market", "trade-bot": "trades", "catalog": "catalog"}


def product_bookmarks(browser):
    """New and previously shared links open the same panel, even without JS."""
    for scripting in (True, False):
        page = browser.new_page(offline=True, java_script_enabled=scripting)
        for key in ("trade-bot", "rolimons"):
            for fragment in (key, SLUG[key]):
                page.goto((DIST / "downloads.html").as_uri() + "?arch=x86#" + fragment)
                panel = page.locator(".release:visible")
                assert panel.count() == 1 and panel.get_attribute("id") == key, page.url
                if scripting:
                    assert panel.locator('input[value="x86"]').is_checked()
                page.locator("#get-catalog").click()
                page.locator("#get-" + key).click()
                assert urlparse(page.url).fragment == SLUG[key]
                assert panel.get_attribute("id") == key
        page.close()


def mobile_home(browser):
    for width in (320, 390, 1366):
        for scripting in (True, False):
            page = browser.new_page(offline=True, java_script_enabled=scripting, viewport={"width":width,"height":844})
            base = (DIST / "index.html").as_uri()
            for key, screen in (("trade-bot", "review"), ("rolimons", "ad-poster"), ("catalog", "popup")):
                for prefix in ("pick", "show"):
                    page.goto(base + "#" + prefix + "-" + key)
                    assert page.locator("#" + prefix + "-" + key).is_visible()
                    assert page.locator("#show-" + key).is_visible()
                assert page.locator("#pick-" + key).get_attribute("href") == SLUG[key] + ".html"
                assert page.locator("#show-" + key + " .button").get_attribute("href") == "downloads.html#" + SLUG[key]
            page.goto(base + "#catalog-results")
            assert page.locator("#catalog-results").is_visible()
            if not scripting:
                assert page.locator(".scene:visible").count() == 3
                for choice in page.locator(".jump").all(): assert choice.get_attribute("href").startswith("#show-")
                for fragment in ("by-value", "by-rap"):
                    assert page.locator("#" + fragment).get_attribute("href") == "trades.html#" + fragment
            else:
                for fragment in ("by-value", "by-rap"):
                    page.goto(base + "#" + fragment); page.wait_for_url("**/trades.html#" + fragment)
            page.close()


def mobile_preview_target_size(browser, axe):
    """A selected preview must not leave a selector obscured by the mobile header."""
    if not axe:
        return
    for theme in ("light", "dark"):
        page = browser.new_page(offline=True, color_scheme=theme, viewport={"width": 320, "height": 900})
        page.goto((DIST / "index.html").as_uri() + "#show-trade-bot")
        issues = accessibility(page, axe)
        assert not issues, (theme, issues)
        page.close()


def downloads_history(browser):
    """Check URL, native radios and all architecture-dependent content on traversal."""
    class QuietHandler(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(DIST)))
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        def check(page, product, target):
            page.wait_for_function("""([product, target]) => {
                const tab = document.getElementById('get-' + product);
                return tab?.getAttribute('aria-selected') === 'true' &&
                  [...document.querySelectorAll('.architecture input')].every(input => input.checked === (input.value === target));
            }""", arg=[product, target], timeout=6000)
            # Native form restoration can occur after the history event.
            page.wait_for_timeout(100)
            assert page.locator('[role="tab"][aria-selected="true"]').get_attribute("aria-controls") == product
            assert page.evaluate("""target => {
              return [...document.querySelectorAll('.architecture input')].every(input => input.checked === (input.value === target)) &&
                [...document.querySelectorAll('[data-x86]')].every(node => node.textContent === (target === 'x86' ? node.dataset.x86 : node.dataset.x64)) &&
                [...document.querySelectorAll('[data-x86-only]')].every(node => node.hidden === (target !== 'x86')) &&
                [...document.querySelectorAll('a[data-original]')].every(link => {
                  const expected = new URL(link.dataset.original, location.href);
                  if (target === 'x86') expected.searchParams.set('arch', 'x86');
                  return link.href === expected.href;
                }) && [...document.querySelectorAll('[data-package]')].every(link =>
                  link.pathname.endsWith(target === 'x86' ? '-x86' : '-x64'));
            }""", target), (page.url, product, target)

        for protocol in ("file", "http"):
            base = ((DIST / "downloads.html").as_uri() if protocol == "file" else
                    f"http://127.0.0.1:{server.server_port}/downloads.html")
            for scripting in (False, True):
                page = browser.new_page(java_script_enabled=scripting, viewport={"width": 390, "height": 844})
                for fragment in ("extensions", "credential-sync", "adurite-helper"):
                    page.goto(base + "#" + fragment)
                    page.wait_for_function('() => document.querySelector("details.helpers").open', timeout=6000)
                    assert page.locator("#" + fragment).is_visible()
                page.goto(base)
                shortcut = page.locator('[data-extensions-link]')
                shortcut.focus()
                shortcut.press("Enter")
                page.wait_for_function('() => document.querySelector("details.helpers").open', timeout=6000)
                example = ((DIST / "trades/downgrade-finder/index.html").as_uri() if protocol == "file" else
                           f"http://127.0.0.1:{server.server_port}/trades/downgrade-finder/index.html")
                page.goto(example + "#amount")
                assert page.locator("#amount").is_visible()
                for theme in ("light", "dark"):
                    page.emulate_media(color_scheme=theme)
                    for width, height in ((320, 900), (390, 844), (768, 900), (1024, 900), (1366, 768), (1440, 900)):
                        page.set_viewport_size({"width": width, "height": height})
                        for path in ("index.html", "catalog.html"):
                            url = ((DIST / path).as_uri() if protocol == "file" else
                                   f"http://127.0.0.1:{server.server_port}/{path}")
                            page.goto(url + "#catalog-results")
                            figure = page.locator("#catalog-results")
                            if path == "index.html":
                                ready_image(page, figure.locator("img"))
                            else:
                                assert figure.locator(".matches li").count() == 5
                            assert figure.locator("figcaption").count() == 0
                            page.wait_for_timeout(100)
                            bounds = figure.bounding_box()
                            header = page.locator("header")
                            sticky = header.evaluate("node => getComputedStyle(node).position === 'sticky'")
                            header_bottom = header.bounding_box()["y"] + header.bounding_box()["height"] if sticky else 0
                            assert header_bottom - 1 <= bounds["y"] < height, (protocol, scripting, theme, width, path, bounds)
                page.set_viewport_size({"width": 390, "height": 844})
                product_fragments = {
                    "trade-bot.html": ("review", "owned-copies", "prepared-matches", "by-value", "by-rap"),
                    "rolimons.html": ("ad-poster", "deals", "scraper", "trade-alerts"),
                    "catalog.html": ("filters", "popup", "drop-settings", "catalog-results"),
                }
                for path, fragments in product_fragments.items():
                    product_url = ((DIST / path).as_uri() if protocol == "file" else
                                   f"http://127.0.0.1:{server.server_port}/{path}")
                    for fragment in fragments:
                        page.goto(product_url + "#" + fragment)
                        assert page.locator("#" + fragment).is_visible(), (protocol, scripting, path, fragment)
                page.close()
            for product in ("trade-bot", "rolimons", "catalog"):
                for arch in ("x64", "x86"):
                    page = browser.new_page(viewport={"width": 1366, "height": 900})
                    suffix = ("?arch=x86" if arch == "x86" else "") + "#" + product
                    page.goto(base + suffix)
                    # Enter uses the same destination as a native modified click.
                    shortcut = page.locator('[data-extensions-link]')
                    with page.context.expect_page() as popup_info:
                        shortcut.click(modifiers=["Control"])
                    popup = popup_info.value
                    popup.wait_for_load_state()
                    check(popup, product, arch if product != "catalog" else "x64")
                    assert parse_qs(urlparse(popup.url).query).get("product") == [product]
                    popup.close()
                    shortcut.focus()
                    shortcut.press("Enter")
                    check(page, product, arch)
                    assert urlparse(page.url).fragment == "extensions"
                    assert parse_qs(urlparse(page.url).query).get("product") == [product]
                    if product == "catalog":
                        assert "arch" not in parse_qs(urlparse(page.url).query)
                    page.reload()
                    check(page, product, arch)
                    page.go_back()
                    check(page, product, arch)
                    page.go_forward()
                    check(page, product, arch)
                    for selector in ('#get-catalog', '[data-catalog-link]'):
                        assert "arch" not in parse_qs(urlparse(page.locator(selector).get_attribute("href")).query), selector
                    if product == "catalog":
                        page.locator('#get-rolimons').click()
                        check(page, "rolimons", arch)
                    page.close()
            for fragment, product in (("extensions", "trade-bot"), ("credential-sync", "trade-bot"), ("adurite-helper", "rolimons")):
                page = browser.new_page()
                page.goto(base + "#" + fragment)
                check(page, product, "x64")
                page.close()
            cases = (
                ("", "trade-bot", "x64", "rolimons", "x86"),
                ("?arch=x86", "trade-bot", "x86", "rolimons", "x64"),
                ("#trade-bot", "trade-bot", "x64", "rolimons", "x86"),
                ("?arch=x86#get-rolimons", "rolimons", "x86", "catalog", "x86"),
            )
            for suffix, initial_product, initial_arch, next_product, next_arch in cases:
                page = browser.new_page(offline=False, viewport={"width": 1366, "height": 900})
                page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(("file:", f"http://127.0.0.1:{server.server_port}/")) else route.abort())
                page.goto(base + suffix)
                check(page, initial_product, initial_arch)
                page.locator("#get-" + next_product).click()
                if next_product != "catalog" and next_arch != initial_arch:
                    page.locator("#" + next_product).get_by_role("radio", name=("32-bit" if next_arch == "x86" else "64-bit")).check()
                check(page, next_product, next_arch)
                page.go_back()
                check(page, initial_product, initial_arch)
                page.go_forward()
                check(page, next_product, next_arch)
                page.close()
    finally:
        server.shutdown()
        server.server_close()



def downloads_helper_history(browser):
    """Each history entry restores its own helper, product and architecture state."""
    for width in (390, 1366):
        for theme in ("light", "dark"):
            for arch in ("x64", "x86"):
                for initial_open in (False, True):
                    page = browser.new_page(offline=True, color_scheme=theme, viewport={"width": width, "height": 844})
                    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith("file:") else route.abort())
                    page.goto((DIST / "downloads.html").as_uri() + ("?arch=x86" if arch == "x86" else "") + "#rolimons")
                    helpers = page.locator("details.helpers")
                    summary = helpers.locator("summary").first
                    if not initial_open:
                        summary.click()
                    def check(product, opened, build=False):
                        page.wait_for_function("""([product, opened, arch, build]) =>
                          document.querySelector('details.helpers').open === opened &&
                          document.querySelector('#get-' + product).getAttribute('aria-selected') === 'true' &&
                          [...document.querySelectorAll('.architecture input')].every(i => i.checked === (i.value === arch)) &&
                          (!build || !document.querySelector('#build-' + product).hidden)
                        """, arg=[product, opened, arch, build])
                        page.wait_for_timeout(100)
                        assert helpers.evaluate("node => node.open") == opened, page.url
                    check("rolimons", initial_open)
                    # The shortcut opens the helper; Back recovers the prior state.
                    page.locator('[data-extensions-link]').click()
                    check("rolimons", True)
                    page.locator('[data-catalog-link]').click()
                    check("catalog", True)
                    page.reload(); check("catalog", True)
                    page.go_back(); check("rolimons", True)
                    page.go_back(); check("rolimons", initial_open)
                    page.go_forward(); check("rolimons", True)
                    page.go_forward(); check("catalog", True)
                    # Catalog hides the Windows helpers. Collapse them on Market first.
                    assert helpers.is_hidden()
                    page.locator('#get-rolimons').click(); check("rolimons", True)
                    summary.click(); check("rolimons", False)
                    page.locator('#get-catalog').click(); check("catalog", False)
                    page.reload(); check("catalog", False)
                    page.locator('#get-rolimons').click(); check("rolimons", False)
                    page.locator('#rolimons [data-build]').click(); check("rolimons", False, True)
                    page.locator('#rolimons [data-build]').click(); check("rolimons", False)
                    page.go_back(); check("rolimons", False, True)
                    page.go_back(); check("rolimons", False)
                    page.go_back(); check("catalog", False)
                    page.go_forward(); check("rolimons", False)
                    page.go_forward(); check("rolimons", False, True)
                    page.go_forward(); check("rolimons", False)
                    page.reload(); check("rolimons", False)
                    # A direct helper fragment may also be explicitly closed and reloaded.
                    page.goto((DIST / "downloads.html").as_uri() + "?product=rolimons" + ("&arch=x86" if arch == "x86" else "") + "#extensions")
                    check("rolimons", True)
                    summary.click(); check("rolimons", False)
                    page.reload(); check("rolimons", False)
                    page.close()

def downloads_shortcut_focus(browser):
    """Keep keyboard focus visible and in reading order after both shortcuts."""
    for width, height in ((390, 844), (1366, 768)):
        for product in ("trade-bot", "rolimons", "catalog"):
            for arch in ("x64", "x86"):
                page = browser.new_page(offline=True, viewport={"width": width, "height": height})
                suffix = ("?arch=x86" if arch == "x86" else "") + "#" + product
                page.goto((DIST / "downloads.html").as_uri() + suffix)
                shortcut = page.locator('[data-extensions-link]')
                shortcut.focus()
                shortcut.press("Enter")
                page.go_back()
                page.wait_for_function('() => document.activeElement.matches("[data-extensions-link]")')
                page.keyboard.press('Tab')
                assert page.locator('#get-' + product).evaluate('node => node === document.activeElement')
                page.go_forward()
                page.wait_for_function('() => document.activeElement.id === "extensions-heading"')
                summary = page.locator('#extensions-heading')
                assert summary.evaluate('node => node === document.activeElement')
                assert page.locator('[role="tab"][aria-selected="true"]').get_attribute('aria-controls') == product
                assert parse_qs(urlparse(page.url).query).get('product') == [product]
                def visible_focus():
                    return page.evaluate("""() => {
                      const box = document.activeElement.getBoundingClientRect();
                      const header = document.querySelector('header').getBoundingClientRect();
                      return box.top >= header.bottom - 1 && box.bottom <= innerHeight + 1;
                    }""")
                assert visible_focus(), (width, product, arch, 'summary')
                page.keyboard.press('Tab')
                if product == "catalog":
                    assert page.locator('[data-catalog-link]').is_hidden()
                    assert page.locator('#adurite-helper a').first.evaluate('node => node === document.activeElement')
                    page.close()
                    continue
                if CONNECTED:
                    assert page.locator('.catalog-helper a').first.evaluate('node => node === document.activeElement')
                    page.keyboard.press('Tab')
                assert page.locator('[data-catalog-link]').evaluate('node => node === document.activeElement')
                page.keyboard.press('Enter')
                tab = page.locator('#get-catalog')
                assert tab.evaluate('node => node === document.activeElement')
                assert tab.get_attribute('aria-selected') == 'true'
                assert urlparse(page.url).fragment == 'catalog'
                assert 'arch' not in parse_qs(urlparse(page.url).query)
                assert visible_focus(), (width, product, arch, 'catalog tab')
                page.go_back()
                page.wait_for_function('() => document.activeElement.matches("[data-catalog-link]")')
                assert visible_focus(), (width, product, arch, 'back to catalog shortcut')
                page.keyboard.press('Tab')
                assert page.locator('#adurite-helper a').first.evaluate('node => node === document.activeElement')
                page.go_forward()
                page.wait_for_function('() => document.activeElement.id === "get-catalog"')
                assert visible_focus(), (width, product, arch, 'forward to catalog tab')
                page.keyboard.press('Tab')
                assert page.locator('#catalog a[href^="https://chromewebstore.google.com/"]').evaluate('node => node === document.activeElement')
                page.locator('#get-rolimons').click()
                assert page.locator('#rolimons input[value="' + arch + '"]').is_checked()
                page.go_back()
                assert page.locator('#get-catalog').get_attribute('aria-selected') == 'true'
                page.go_back()
                assert page.locator('#get-' + product).get_attribute('aria-selected') == 'true'
                assert urlparse(page.url).fragment == 'extensions'
                page.go_forward()
                assert page.locator('#get-catalog').get_attribute('aria-selected') == 'true'
                page.close()
        for initially_open in (False, True):
            page = browser.new_page(offline=True, viewport={"width": width, "height": height})
            page.goto((DIST / "downloads.html").as_uri() + "?arch=x86#rolimons")
            helpers = page.locator("details.helpers")
            if not initially_open: helpers.locator("summary").first.click()
            page.locator("[data-extensions-link]").click()
            page.go_back(); page.wait_for_timeout(100)
            assert (helpers.get_attribute("open") is not None) == initially_open
            assert parse_qs(urlparse(page.url).query).get("arch") == ["x86"]
            page.go_forward(); page.wait_for_function('() => document.activeElement.id === "extensions-heading"')
            assert helpers.get_attribute("open") is not None
            page.close()
        page = browser.new_page(offline=True, viewport={"width": width, "height": height})
        page.goto((DIST / "downloads.html").as_uri() + "#trade-bot")
        page.locator('#get-rolimons').click()
        page.go_back()
        page.wait_for_timeout(100)
        assert not page.evaluate("""() => document.activeElement.matches('[data-extensions-link], [data-catalog-link], #extensions-heading, #get-catalog')""")
        page.goto((DIST / "downloads.html").as_uri() + "#extensions")
        page.wait_for_timeout(100)
        assert not page.evaluate("""() => document.activeElement.matches('[data-extensions-link], [data-catalog-link], #extensions-heading, #get-catalog')""")
        page.close()


def search_and_architecture(browser):
    page = browser.new_page(offline=True, viewport={"width": 390, "height": 844})
    page.goto((DIST / "docs.html").as_uri())
    search = page.get_by_role('searchbox')
    for query, expected in (("discord", ("docs-rolimons.html#part-6", "docs-trade-bot.html#part-7")),
                            ("stage", ("docs-catalog.html#part-3", "docs-catalog.html#part-4")),
                            ("ads", ("docs-rolimons.html#part-1",))):
        search.fill(query)
        hrefs = page.locator('#results a').evaluate_all('nodes => nodes.map(node => node.getAttribute("href"))')
        assert all(item in hrefs for item in expected), (query, hrefs)
        if query == "discord":
            assert 'docs-rolimons.html#part-1' not in hrefs
            assert len(hrefs) < 21
            snippets = page.locator('#results .search-snippet').all_inner_texts()
            assert snippets and all(len(text) <= 104 for text in snippets)
            assert any('discord' in text.lower() for text in snippets)
    for query in ('older install', 'previous settings', 'old settings'):
        search.fill(query)
        assert page.locator('#results a').first.get_attribute('href') == 'docs-troubleshooting.html#part-1'
    for query in ('system type', 'ARM'):
        search.fill(query)
        assert page.locator('#results a').first.get_attribute('href') == 'docs-install.html#part-1'
        page.locator('#results a').first.click()
        assert page.locator('#part-1').locator('..').get_by_text('Windows on ARM is also unverified.', exact=False).is_visible()
        page.goto((DIST / "docs.html").as_uri())
        search = page.get_by_role('searchbox')
    page.goto((DIST / "docs-troubleshooting.html").as_uri())
    page.evaluate('window.testSameDocument = true')
    search = page.get_by_role('searchbox')
    search.fill('no-such-result-12345')
    page.locator('#results a').first.click()
    assert search.input_value() == '' and page.locator('#results').is_hidden()
    assert page.evaluate('() => window.testSameDocument && document.activeElement === document.querySelector("article h1")')
    page.goto((DIST / "docs.html").as_uri())
    search = page.get_by_role('searchbox')
    search.fill('settings')
    assert page.locator('#results .search-snippet').count() > 0
    assert page.evaluate("""() => [...document.querySelectorAll('#results a:has(.search-snippet)')].every(link => {
      const url = new URL(link.href), key = url.pathname.split('/').pop() + url.hash;
      const row = window.guideIndex.find(item => item[0] === key);
      const text = link.querySelector('.search-snippet').textContent.replace(/^\u2026|\u2026$/g, '');
      const at = row?.[3].indexOf(text) ?? -1;
      return at >= 0 && (!at || /[\\s.!?;:]/.test(row[3][at - 1])) &&
        (at + text.length === row[3].length || /[\\s.!?;:]/.test(row[3][at + text.length]));
    })""")
    for ignored in ('a', 'how do I', '...'):
        search.fill(ignored)
        assert 'Enter a topic' in page.locator('#count').inner_text()
        assert page.locator('#results a').inner_text() == 'Browse troubleshooting'
    search.fill('ad')
    hrefs = page.locator('#results a').evaluate_all('nodes => nodes.map(node => node.getAttribute("href"))')
    assert 'docs-rolimons.html#part-1' in hrefs and 'docs-install.html#part-1' not in hrefs
    search.fill('no-such-result-12345')
    assert 'No matches' in page.locator('#count').inner_text()
    search.fill('')
    assert page.locator('#results').is_hidden()
    for name in ('downloads.html#trade-bot', 'docs-install.html', 'docs-source.html'):
        path, _, fragment = name.partition('#')
        page.goto((DIST / path).as_uri() + ('#' + fragment if fragment else ''))
        group = page.locator('.architecture:visible').first
        group.locator('input[value="x86"]').check()
        left = group.locator('label').nth(0).bounding_box()
        right = group.locator('label').nth(1).bounding_box()
        assert abs(left['y'] - right['y']) < 2, name
        if path == 'downloads.html':
            assert not group.locator('[data-x86-only]').count()
        else:
            note = group.locator('[data-x86-only]').bounding_box()
            assert note['y'] >= left['y'] + left['height'] - 1, name
    page.close()


def downloads_build_steps(browser):
    """Retain build steps and focus through bookmarks and history."""
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *args): pass

    def verify(page, key, arch, opened):
        assert page.locator('#get-' + key).get_attribute('aria-selected') == 'true', page.url
        panel = page.locator('#' + key)
        assert panel.locator('input[value="' + arch + '"]').is_checked(), page.url
        details = panel.locator('.build-panel')
        assert details.is_visible() == opened, page.url
        link = panel.locator('[data-build]')
        if link.count():
            assert link.get_attribute('aria-expanded') == str(opened).lower()
            assert link.get_attribute('aria-controls') == details.get_attribute('id')
            if panel.locator('[data-package]').count():
                expected = 'Hide build steps' if opened else 'Build from source'
            else:
                expected = 'Hide Windows build steps' if opened else 'Show Windows build steps'
            assert expected in link.inner_text(), (page.url, expected, link.inner_text())
        if opened:
            command = panel.locator('.build-script code').first.text_content()
            assert '--arch ' + arch in command, (page.url, command)
            if key == 'rolimons':
                assert ('build_curl_x86.py' in command) == (arch == 'x86')
        assert urlparse(page.url).fragment in (('build-' + key,) if opened else (key, SLUG[key])), page.url
        assert parse_qs(urlparse(page.url).query).get('arch') == (['x86'] if arch == 'x86' else None)

    def focused_visible(page, locator):
        page.wait_for_function('element => element === document.activeElement', arg=locator.element_handle())
        assert locator.evaluate('''node => {
          const box = node.getBoundingClientRect(), header = document.querySelector('header').getBoundingClientRect();
          return box.top >= header.bottom - 1 && box.bottom <= innerHeight + 1;
        }'''), (page.url, locator.bounding_box())

    def run(browser, base, width):
        for key in ('trade-bot', 'rolimons'):
            for arch in ('x64', 'x86'):
                page = browser.new_page(viewport={'width': width, 'height': 844}, offline=base.startswith('file:'))
                page.route('**/*', lambda route: route.continue_() if route.request.url.startswith(('file:', 'http://127.0.0.1:')) else route.abort())
                page.goto(base + ('?arch=x86' if arch == 'x86' else '') + '#' + key)
                panel = page.locator('#' + key)
                link, summary = panel.locator('[data-build]'), panel.locator('[data-build-heading]')
                verify(page, key, arch, False)
                assert urlparse(link.get_attribute('href')).fragment == 'build-' + key
                link.focus(); page.keyboard.press('Enter')
                verify(page, key, arch, True); focused_visible(page, summary)
                page.keyboard.press('Tab')
                assert panel.locator('.build-script pre').evaluate('node => node === document.activeElement')
                page.reload(); verify(page, key, arch, True); focused_visible(page, summary)
                other = 'x64' if arch == 'x86' else 'x86'
                panel.locator('input[value="' + other + '"]').check()
                verify(page, key, other, True)
                page.reload(); verify(page, key, other, True); focused_visible(page, summary)
                panel.locator('input[value="' + arch + '"]').check()
                verify(page, key, arch, True)
                page.go_back(); verify(page, key, arch, False); focused_visible(page, link)
                page.go_forward(); verify(page, key, arch, True); focused_visible(page, summary)
                link.click(); verify(page, key, arch, False); focused_visible(page, link)
                page.go_back(); verify(page, key, arch, True); focused_visible(page, summary)
                page.go_forward(); verify(page, key, arch, False); focused_visible(page, link)
                page.reload(); verify(page, key, arch, False); focused_visible(page, link)
                page.go_back(); verify(page, key, arch, True); focused_visible(page, summary)
                for next_product in (('rolimons' if key == 'trade-bot' else 'trade-bot'), 'catalog'):
                    page.locator('#get-' + next_product).click()
                    assert page.locator('#get-' + next_product).get_attribute('aria-selected') == 'true'
                    assert not panel.locator('.build-panel').is_visible()
                    page.go_back(); verify(page, key, arch, True); focused_visible(page, summary)
                    page.go_forward(); focused_visible(page, page.locator('#get-' + next_product))
                    page.go_back(); verify(page, key, arch, True); focused_visible(page, summary)
                bookmark = page.url
                page.go_back(); verify(page, key, arch, False)
                with page.context.expect_page() as popup_event:
                    page.locator('#' + key + ' [data-build]').click(modifiers=['Control'])
                popup = popup_event.value
                popup.wait_for_load_state()
                verify(popup, key, arch, True)
                popup.close()
                page.close()
                fresh = browser.new_page(viewport={'width': width, 'height': 844}, offline=base.startswith('file:'))
                fresh.goto(bookmark); verify(fresh, key, arch, True)
                focused_visible(fresh, fresh.locator('#' + key + ' [data-build-heading]'))
                fresh.close()
                nojs = browser.new_page(viewport={'width': width, 'height': 844}, java_script_enabled=False, offline=base.startswith('file:'))
                nojs.goto(bookmark)
                assert nojs.locator('#' + key + ' .build-panel').is_visible()
                assert nojs.locator('#' + key + ' .build-close').is_visible()
                assert nojs.locator('#' + key + ' [data-build]').get_attribute('href') == '#build-' + key
                nojs.close()
        print('Passed', base.split(':',1)[0], width, flush=True)

    def hosted_bookmark(browser, base):
        html = (DIST / 'downloads.html').read_text(encoding='utf8')
        html = html.replace('href="#build-rolimons" data-build',
                            'href="/windows/test-x64" data-package="market"></a><a href="#build-rolimons" data-build')
        page = browser.new_page(viewport={'width': 390, 'height': 844})
        page.route('**/downloads.html*', lambda route: route.fulfill(status=200, content_type='text/html', body=html))
        page.goto(base + '?arch=x86#build-rolimons')
        verify(page, 'rolimons', 'x86', True)
        focused_visible(page, page.locator('#rolimons [data-build-heading]'))
        assert page.locator('#rolimons [data-package]').count() == 1
        assert page.locator('#rolimons [data-package]').get_attribute('href').startswith('/windows/')
        page.close()
        print('Passed hosted bookmark', flush=True)
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=str(DIST)))
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        for base in ((DIST / 'downloads.html').as_uri(), f'http://127.0.0.1:{server.server_port}/downloads.html'):
            for width in (320, 390, 1366):
                run(browser, base, width)
        hosted_bookmark(browser, f'http://127.0.0.1:{server.server_port}/downloads.html')
    finally:
        server.shutdown()
        server.server_close()


def install_build_routes(browser):
    for product in ('trade-bot', 'rolimons'):
        other = 'rolimons' if product == 'trade-bot' else 'trade-bot'
        for arch in ('x64', 'x86'):
            page = browser.new_page(offline=True, viewport={"width":390,"height":844})
            page.goto((DIST / "downloads.html").as_uri() + ('?arch=x86' if arch == 'x86' else '') + '#' + product)
            setup = page.locator('#' + product + ' .actions .text')
            assert setup.inner_text().strip() == 'Installation help'
            setup.click()
            page.wait_for_url("**/docs-install.html?*", wait_until="load")
            params = parse_qs(urlparse(page.url).query)
            assert params.get('product') == [product]
            assert params.get('arch') == (['x86'] if arch == 'x86' else None)
            assert page.locator('[data-install-product="' + product + '"]:visible').count() == (3 if product == 'trade-bot' else 5)
            launch = page.locator('#part-3').locator('..')
            assert ('Keep stopped' in launch.inner_text()) == (product == 'rolimons')
            assert launch.locator('a[href="docs-troubleshooting.html#part-1"]').is_visible()
            assert page.locator('[data-install-product="' + other + '"]:visible').count() == 0
            link = page.locator('a[data-install-product="' + product + '"]')
            assert urlparse(link.get_attribute('href')).fragment == 'build-' + product
            link.click()
            page.wait_for_function('key => document.getElementById("get-" + key)?.getAttribute("aria-selected") === "true"', arg=product)
            code = page.locator('#' + product + ' .build-script code').first
            assert 'git clone --no-checkout' in code.text_content() and '--arch ' + arch in code.text_content()
            assert page.locator('#' + product + ' .build-context').is_visible()
            page.reload()
            assert page.locator('#' + product + ' .build-panel').is_visible()
            assert '--arch ' + arch in code.text_content()
            page.close()
    for scripting in (True, False):
        page = browser.new_page(offline=True, java_script_enabled=scripting, viewport={"width":390,"height":844})
        page.goto((DIST / 'docs-install.html').as_uri())
        assert page.locator('a[data-install-product]:visible').count() == 2
        for product in ('trade-bot', 'rolimons'):
            assert page.locator('a[data-install-product="' + product + '"]').get_attribute('href').endswith('#build-' + product)
        page.goto((DIST / 'docs-source.html').as_uri() + '#part-4')
        assert page.locator('#part-4').locator('..').locator('a[href="docs-source.html#part-1"]').is_visible()
        page.close()


def connections_focus(browser):
    for width, height in ((390, 844), (1366, 768)):
        for source, selector in (("extensions.html", '.install-guide a[href="docs.html#market-connections"]'),
                                 ("downloads.html#rolimons", '.helpers a[href="docs.html#market-connections"]')):
            page = browser.new_page(offline=True, viewport={"width": width, "height": height})
            path, _, fragment = source.partition('#')
            page.goto((DIST / path).as_uri() + ('#' + fragment if fragment else ''))
            if path == "downloads.html":
                page.locator('[data-extensions-link]').click()
            if not page.locator("#setup-adurite").count():
                page.close()
                continue
            page.locator("#setup-adurite > summary").click()
            page.locator(selector).click()
            def check():
                page.wait_for_function("""() => {
                  const summary = document.querySelector('#market-connections').closest('details').querySelector('summary');
                  const r = summary.getBoundingClientRect(), h = document.querySelector('header').getBoundingClientRect();
                  return summary === document.activeElement && r.top >= h.bottom - 1 && r.bottom <= innerHeight + 1;
                }""")
                assert page.locator('#market-connections').locator('..').get_attribute('open') is not None
            check()
            page.go_back(); page.go_forward(); check()
            page.close()


def product_presentation(browser):
    for theme in ("light", "dark"):
        page = browser.new_page(color_scheme=theme, viewport={"width": 390, "height": 844})
        for product in ("trade-bot", "rolimons", "catalog"):
            page.goto((DIST / (SLUG[product] + ".html")).as_uri())
            assert page.locator(".product-features dt").count() == 4
            assert page.locator(".opening h1").is_visible()
            assert page.locator(".opening .button").bounding_box()["y"] < 500
            assert page.locator(".opening .button").get_attribute("href") == "downloads.html#" + SLUG[product]
            page.set_viewport_size({"width":1366,"height":900})
            assert page.locator(".opening .walk").bounding_box()["width"] >= 800
            page.set_viewport_size({"width":390,"height":844})
        for path in ("trades/upgrade-finder/index.html", "trades/downgrade-finder/index.html",
                     "market/ad-poster/index.html", "market/trade-alerts/index.html", "market/adurite-deals/index.html"):
            page.goto((DIST / path).as_uri() + "#amount")
            assert page.locator('.feature-lead #amount '+('.shot.ad-poster' if path.startswith('market/ad-poster/') else 'dl')).is_visible(), path
            assert page.locator('.related a[href$="' + ('trade-bot.html' if path.startswith('trades/') else 'rolimons.html') + '"]').count() == 0
            assert not page.evaluate('() => document.documentElement.scrollWidth > innerWidth'), path
        page.set_viewport_size({"width": 1366, "height": 768})
        page.goto((DIST / "trades/downgrade-finder/index.html").as_uri())
        assert page.locator('#amount').bounding_box()['width'] <= 420
        rows = page.locator("footer nav")
        assert rows.count() == 1
        for row in rows.all():
            tops = row.locator("a").evaluate_all("links => links.map(a => Math.round(a.getBoundingClientRect().top))")
            assert len(set(tops)) == 1
        assert page.locator("header .socials a:visible svg").count() == 4
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto((DIST / "index.html").as_uri() + "#catalog-results")
        figure = page.locator("#catalog-results")
        figure.scroll_into_view_if_needed()
        assert figure.bounding_box()["width"] >= 350
        assert figure.locator("img").get_attribute("data-theme-image") == "catalog-filters"
        assert figure.locator("figcaption").count() == 0
        page.goto((DIST / "docs-rolimons.html").as_uri() + "#part-2")
        shot = page.locator('#part-2').locator('..').locator('.shot.market-wanted')
        assert shot.is_visible()
        shot.click()
        image = page.locator('#viewer img')
        ready_image(page, image)
        expected = 'market-wanted-light.webp' if page.locator('html').get_attribute('data-theme') == 'light' else 'market-wanted.webp'
        assert image.get_attribute('src').endswith(expected)
        assert image.evaluate('image => image.naturalWidth === 1264 && image.naturalHeight === 821')
        page.locator('#close').click()
        for product in ("trade-bot", "rolimons", "catalog"):
            page.goto((DIST / (SLUG[product] + ".html")).as_uri())
            assert page.locator('.product .intro .actions a').count() == 2
            assert page.evaluate("""() => {
              const text = getComputedStyle(document.body).color;
              return getComputedStyle(document.querySelector('.product h1')).color === text &&
                [...document.querySelectorAll('.product-features dt a')].every(link => getComputedStyle(link).color === text);
            }"""), (theme, product)
        assert page.locator("#catalog-results .matches li").count() == 5
        assert page.locator(".opening .walk").bounding_box()["y"] < 600
        page.goto((DIST / "market/ad-poster/index.html").as_uri())
        assert page.evaluate("""() => getComputedStyle(document.querySelector('h1')).color === getComputedStyle(document.body).color""")
        page.goto((DIST / "trade-bot.html").as_uri() + "#by-value")
        assert page.locator("#by-value").is_visible()
        page.close()


def interactions(page, width):
    def visit(name):
        page.goto((DIST / (name + ".html")).as_uri())

    visit("index")
    for jump in page.locator(".jump").all():
        jump.click()
        assert page.url.endswith(jump.get_attribute("href"))
    page.locator('a[href="catalog.html#catalog-results"]').click()
    page.wait_for_url("**/catalog.html#catalog-results")
    page.locator("#catalog-results .threshold input").wait_for(state="visible")
    assert page.locator("#catalog-results figcaption").count() == 0
    assert page.locator("#matches-count").inner_text() == "3 of 5 match"
    page.locator(".threshold input").press("End")
    assert page.locator("#matches-count").inner_text() == "0 of 5 match"
    page.locator(".filter-list button").last.click()
    assert page.locator(".threshold input").get_attribute("min") == "-25"
    page.locator("#theme").click()
    check_examples(page)
    theme = page.locator("html").get_attribute("data-theme")
    page.reload()
    assert theme == page.locator("html").get_attribute("data-theme")
    check_examples(page)
    if width < 761:
        page.locator("#mobile").click()
        page.keyboard.press("Escape")
        assert page.locator("#mobile").get_attribute("aria-expanded") == "false"
    visit("downloads")
    page.locator('[data-extensions-link]').click()
    page.locator('[data-catalog-link]').click()
    assert page.get_by_role("tabpanel").get_attribute("id") == "catalog"
    assert page.locator("#catalog h2").evaluate("""h => {
        const top = h.getBoundingClientRect().top;
        return top >= document.querySelector("header").getBoundingClientRect().bottom && top < innerHeight;
    }""")
    page.locator('[data-extensions-link]').click()
    if page.locator("#setup-adurite").count():
        page.locator("#setup-adurite > summary").click()
        page.locator('.helpers a[href="docs.html#market-connections"]').click()
    else:
        page.goto((DIST / "docs.html").as_uri() + "#market-connections")
    assert page.url.endswith("docs.html#market-connections")
    page.locator("#market-connections").wait_for(state="attached")
    connection = page.locator("#market-connections").locator("..")
    page.wait_for_function('() => document.querySelector("#market-connections").closest("details").open')
    assert "not detected" in connection.inner_text()
    visit("downloads")
    page.locator("#get-trade-bot").press("Space")
    assert page.url.endswith("#trades")
    for key, target in [("End", "catalog"), ("ArrowRight", "trade-bot"), ("ArrowLeft", "catalog"),
                        ("Home", "trade-bot"), ("ArrowRight", "rolimons")]:
        page.locator('[role=tab][aria-selected=true]').press(key)
        assert page.url.endswith("#" + SLUG[target])
        assert page.locator('[role=tab]:focus').get_attribute("aria-controls") == target
        assert page.get_by_role("tabpanel").get_attribute("id") == target
    page.reload()
    page.locator("#rolimons .actions .text").click()
    assert page.url.endswith("docs-install.html?product=rolimons")
    page.go_back()
    assert page.get_by_role("tabpanel").get_attribute("id") == "rolimons"
    market = page.locator("#rolimons")
    market.get_by_role("radio", name="32-bit").check()
    assert page.url.endswith("?arch=x86#market")
    page.reload()
    assert market.get_by_role("radio", name="32-bit").is_checked()
    assert "WOW64" not in market.inner_text()
    assert "Visual C++ v14 x86" in market.locator(".build-panel").text_content()
    assert "rolimons-app-windows-x86.zip" in market.locator("details").last.locator(".command code").text_content()
    assert market.locator(".actions .text").get_attribute("href") == "docs-install.html?product=rolimons&arch=x86"
    market.locator("[data-build]").click()
    build = market.locator(".build-script")
    assert build.is_visible() and market.locator("[data-build-heading]:focus").count() == 1
    assert "--arch x86" in build.locator("code").text_content()
    assert "build_curl_x86.py" in build.locator("code").text_content()
    build.locator("pre").evaluate("node => node.scrollTop = 90")
    market.get_by_role("radio", name="64-bit").check()
    assert "--arch x64" in build.locator("code").text_content()
    assert "build_curl_x86.py" not in build.locator("code").text_content()
    assert build.locator("pre").evaluate("node => node.scrollTop") == 0
    market.get_by_role("radio", name="32-bit").check()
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
        if key == "catalog":
            panel.locator('a[href="docs-catalog.html"]').click()
            page.locator('article a[href="docs-shortcuts.html#part-3"]').first.click()
        else:
            assert not panel.locator('.shortcuts-link').count()
            page.goto((DIST / f"docs-{key}.html").as_uri())
            page.locator(f'article a[href="docs-shortcuts.html#part-{i}"]').first.click()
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
                               ("Adurite highlight", "rolimons.html#part-5"),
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
    for query in ("blank", "blank window"):
        search.fill(query)
        assert page.locator("#results a").first.get_attribute("href") == "docs-troubleshooting.html#part-1", query
    search.fill("no-such-result-12345")
    assert "No matches" in page.locator("#count").inner_text()
    assert page.locator("#results a").first.get_attribute("href") == "docs-troubleshooting.html"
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
    assert page.locator("#part-3").is_visible()
    visit("trade-bot")
    page.emulate_media(reduced_motion="reduce")
    check_examples(page)


def features(page, width):
    for product, folder, slugs in [
        ("rolimons", "market", ("adurite-deals", "trade-alerts", "ad-poster")),
        ("trade-bot", "trades", ("upgrade-finder", "downgrade-finder")),
    ]:
        for slug in slugs:
            path = f"{folder}/{slug}/index.html"
            page.goto((DIST / (SLUG[product] + ".html")).as_uri())
            page.locator(f'.product-features a[href="{path}"]').press("Enter")
            page.wait_for_url((DIST / path).as_uri())
            assert page.locator("#navigation [aria-current]").get_attribute("href") == f"../../{folder}.html"
            assert page.locator(".workflow").is_visible()
            assert page.locator(f'.product-name a[href="../../{folder}.html"]').is_visible()
            assert page.locator("#amount").is_visible()
            page.locator(".feature-lead .button").click()
            assert page.get_by_role("tabpanel").get_attribute("id") == product
            page.go_back()
            assert page.url.endswith(path)
    if width <= 760:
        page.locator("#mobile").click()
    page.locator(".products-menu summary").click()
    page.locator('#navigation a[href$="extensions.html"]').click()
    store = "https://chromewebstore.google.com/detail/limdex-catalog/bhdhbhoeibkjhcajcpanjknkigcnkhmd"
    assert page.locator("#catalog .chrome-install").get_attribute("href") == store
    page.locator('#catalog a[href="catalog.html"]').click()
    page.wait_for_url("**/catalog.html")
    page.locator('.opening a[href="downloads.html#catalog"]').click()
    page.wait_for_url("**/downloads.html#catalog")
    assert page.locator("#catalog .button").first.get_attribute("href") == store
    page.go_back()
    page.go_back()
    page.wait_for_url("**/extensions.html")
    if page.locator("#setup-adurite").count():
        page.locator("#setup-adurite > summary").click()
    page.locator('#adurite-helper a[href="docs-adurite.html#adurite-helper-guide"]').click()
    page.wait_for_url("**/docs-adurite.html#adurite-helper-guide")
    page.locator("#adurite-helper-guide").wait_for(state="visible")
    page.go_back()
    page.wait_for_url("**/extensions.html")
    assert not page.locator('#credential-sync a[download]').count()
    page.locator('#credential-sync a[href="docs-credential-sync.html#credential-sync-setup"]').click()
    page.wait_for_url("**/docs-credential-sync.html#credential-sync-setup")
    page.wait_for_function("() => document.activeElement.id === 'credential-sync-setup'")
    page.locator('article a[href="docs-privacy.html#part-2"]').click()
    page.wait_for_url("**/docs-privacy.html#part-2")
    page.locator('#part-2').wait_for(state="visible")
    page.goto((DIST / "downloads.html").as_uri() + "#credential-sync")
    page.wait_for_url("**/downloads.html#credential-sync")
    page.wait_for_function("() => document.activeElement.id === 'credential-sync'")


def viewer_pointer_target(browser):
    """The selected part of a screenshot stays in view when tapped on a phone."""
    for width in (320, 390):
        page = browser.new_page(offline=True, reduced_motion="reduce", has_touch=True, viewport={"width": width, "height": 844})
        page.goto((DIST / "index.html").as_uri())
        for stem in ("trades-inventory", "ad-poster", "review", "market-wanted"):
            route = {"review":"docs-trade-bot.html", "trades-inventory":"docs-trade-bot.html",
                     "market-wanted":"docs-rolimons.html", "ad-poster":"market/ad-poster/index.html"}[stem]
            page.goto((DIST / route).as_uri())
            preview = page.locator(".shot." + stem + " img")
            preview.evaluate("el => el.scrollIntoView({block:'center'})")
            ready_image(page, preview)
            bounds = preview.bounding_box()
            for fraction in (0.05, 0.5, 0.95):
                preview.tap(position={"x": bounds["width"] * fraction, "y": bounds["height"] * fraction})
                ready_image(page, page.locator("#viewer img"))
                page.wait_for_function("""f => {
                    const box = document.querySelector(".canvas");
                    const img = box.querySelector("img");
                    const x = img.clientWidth * f - box.scrollLeft;
                    const y = img.clientHeight * f - box.scrollTop;
                    return x >= 0 && x <= box.clientWidth && y >= 0 && y <= box.clientHeight;
                }""", arg=fraction)
                assert page.locator("#view-label").is_visible()
                assert page.locator("#close").bounding_box()["width"] >= 44
                assert page.locator("#viewer").evaluate("el => el.scrollWidth <= el.clientWidth")
                page.keyboard.press("Escape")
        page.close()


def guide_search_return(browser):
    for width in (390, 1366):
        page = browser.new_page(offline=True, viewport={"width": width, "height": 844})
        for route, query, href in (("docs.html", "settings", "docs-rolimons.html"),
                                   ("docs-troubleshooting.html", "blank", "docs-troubleshooting.html#part-1"),
                                   ("docs.html", "no-result-1234", "docs-troubleshooting.html")):
            page.goto((DIST / route).as_uri())
            field = page.locator(".search-box input")
            field.fill(query)
            link = page.locator(f'#results a[href*="{href}"]').first
            target = link.get_attribute("href")
            link.press("Enter")
            assert page.url.endswith(target)
            assert not field.input_value()
            for attempt in range(2):
                page.go_back()
                page.wait_for_function("href => document.activeElement?.getAttribute('href') === href", arg=target)
                assert field.input_value() == query and page.url.endswith(route)
                if attempt == 0:
                    page.go_forward()
                    assert page.url.endswith(target) and not field.input_value()
            page.keyboard.press("Escape")
            assert field.input_value() == "" and not page.evaluate("history.state?.limdexSearch")
        page.close()


def tour_and_setup(browser, axe):
    """Verify all entry points and motion preferences without a network."""
    for width in (320, 390, 1366):
        page = browser.new_page(offline=True, has_touch=True, viewport={"width":width, "height":844})
        page.set_default_timeout(5000)
        for key in ("trade-bot", "rolimons", "catalog"):
            page.goto((DIST / "index.html").as_uri())
            assert not page.locator("video, [aria-roledescription=carousel]").count()
            page.evaluate("scrollTo({top:document.body.scrollHeight, behavior:'instant'})")
            trigger = page.locator(".quick-setup button")
            assert 0 <= trigger.bounding_box()["y"] < 70
            trigger.press("Space")
            assert page.locator("#setup-panel a:focus").count() == 1
            if axe and key == "catalog":
                # On phones, only the header is interactive while this panel is open.
                if width <= 760:
                    assert page.locator("main").evaluate("el => el.inert")
                issues = accessibility(page, axe, "header")
                assert not issues, (width, issues)
            page.keyboard.press("Escape")
            assert trigger.evaluate("el => document.activeElement === el")
            assert not page.locator("main").evaluate("el => el.inert")
            if axe and key == "catalog":
                assert not accessibility(page, axe)
            trigger.tap()
            page.locator(f'#setup-panel a[href$="#{SLUG[key]}"]').tap()
            assert page.get_by_role("tabpanel").get_attribute("id") == key
            page.goto((DIST / (SLUG[key] + ".html")).as_uri())
            for walk in page.locator(".walk").all():
                print("Playback", width, key, walk.get_attribute("data-dark-src"), flush=True)
                walk.evaluate("el => el.scrollIntoView({block:'center'})")
                page.wait_for_function("el => el.matches('.playing') && el.querySelector('video').currentTime > 0", arg=walk.element_handle())
                assert walk.evaluate("""el => {
                    const v = el.querySelector('video');
                    return v.muted && v.loop && v.playsInline && !v.controls &&
                      v.currentSrc.endsWith(el.dataset[document.documentElement.dataset.theme+'Src']);
                }""")
            page.locator("#theme").click()
            page.wait_for_function("""() => document.querySelector('.walk.playing video')?.currentSrc.endsWith(document.documentElement.dataset.theme + '.webm')""")
            page.emulate_media(reduced_motion="reduce")
            page.wait_for_function("() => [...document.querySelectorAll('video')].every(v => v.paused)")
            assert not page.locator(".walk.playing").count()
            page.emulate_media(reduced_motion="no-preference")
        page.close()


def viewer_touch_close(browser):
    """A tap after a fling dismisses once. A touch that drags away must not activate Close."""
    page = browser.new_page(offline=True, reduced_motion="reduce", has_touch=True, is_mobile=True, viewport={"width": 390, "height": 844})
    page.goto((DIST / "index.html").as_uri())
    page.locator("#mobile").tap()
    page.touchscreen.tap(195, 540)
    assert page.locator("#mobile").get_attribute("aria-expanded") == "false"
    assert page.url.endswith("index.html")
    page.goto((DIST / "docs-trade-bot.html").as_uri())
    trigger = page.locator(".shot.trades-inventory")
    trigger.tap()
    ready_image(page, page.locator("#viewer img"))
    session = page.context.new_cdp_session(page)

    def swipe(x, y):
        for kind, points in (("touchStart", [{"x": x, "y": y}]),
                             ("touchMove", [{"x": x - 80, "y": y - 55}]), ("touchEnd", [])):
            session.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": points})

    close = page.locator("#close")
    box = close.bounding_box()
    swipe(box["x"] + 22, box["y"] + 22)
    assert close.is_visible()
    canvas = page.locator(".canvas")
    initial = canvas.evaluate("el => el.scrollLeft")
    page.mouse.move(230, 410)
    page.mouse.down()
    page.mouse.move(150, 350, steps=4)
    page.mouse.up()
    assert canvas.evaluate("el => el.scrollLeft") == initial + 80
    page.mouse.move(230, 410)
    assert canvas.evaluate("el => el.scrollLeft") == initial + 80
    initial += 80
    swipe(190, 420)
    page.wait_for_function("x => document.querySelector('.canvas').scrollLeft > x", arg=initial)
    close.tap()
    page.locator("#viewer").wait_for(state="hidden", timeout=2000)
    assert trigger.evaluate("el => el === document.activeElement")
    assert page.url.endswith("docs-trade-bot.html")
    session.detach()
    page.close()


def edge_regressions(browser):
    """Keep fragment content and the restored screenshot focus visible."""
    for scripting in (True, False):
        context = browser.new_context(offline=True, java_script_enabled=scripting,
                                      viewport={"width": 390, "height": 844})
        context.route("**/*", lambda route: route.continue_() if route.request.url.startswith("file:") else route.abort())
        page = context.new_page()
        for key in ("trade-bot", "rolimons"):
            page.goto((DIST / "downloads.html").as_uri() + "#" + key)
            target = page.locator("#" + key)
            assert target.is_visible()
            assert 0 <= target.bounding_box()["y"] < 844
        if not scripting:
            paragraphs = page.locator("#rolimons p")
            note = paragraphs.filter(has_text="Unmarked steps apply to both.").bounding_box()
            caveat = paragraphs.filter(has_text="Use the 32-bit app on 64-bit Windows.").bounding_box()
            assert caveat["y"] - (note["y"] + note["height"]) >= 8
        context.close()
    context = browser.new_context(offline=True, viewport={"width": 390, "height": 844})
    context.route("**/*", lambda route: route.continue_() if route.request.url.startswith("file:") else route.abort())
    page = context.new_page()
    page.goto((DIST / "market/trade-alerts/index.html").as_uri())
    shot = page.locator(".shot").first
    shot.click()
    page.set_viewport_size({"width": 1366, "height": 768})
    page.keyboard.press("Escape")
    page.wait_for_function("""() => {
        const shot = document.querySelector('.shot');
        return document.activeElement === shot && shot.getBoundingClientRect().top >= document.querySelector('header').getBoundingClientRect().bottom;
    }""")
    context.close()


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
        edge_regressions(browser)
        viewer_pointer_target(browser)
        viewer_touch_close(browser)
        tour_and_setup(browser, axe)
        guide_search_return(browser)
        viewer_responsiveness(browser)
        viewer_enlargement(browser)
        trades_inventory_viewer(browser)
        preview_history(browser)
        primary_workflow_search(browser)
        mobile_home(browser)
        product_bookmarks(browser)
        mobile_preview_target_size(browser, axe)
        downloads_history(browser)
        downloads_helper_history(browser)
        downloads_shortcut_focus(browser)
        downloads_build_steps(browser)
        search_and_architecture(browser)
        connections_focus(browser)
        install_build_routes(browser)
        product_presentation(browser)
        page = browser.new_page(offline=True, java_script_enabled=False)
        page.set_viewport_size({"width": 320, "height": 700})
        page.goto((DIST / "index.html").as_uri())
        assert page.locator("#by-value").get_attribute("href") == "trades.html#by-value"
        assert page.locator("#by-rap").get_attribute("href") == "trades.html#by-rap"
        assert page.locator(".scene:visible").count() == 3
        page.goto((DIST / "index.html").as_uri() + "#show-rolimons")
        page.locator('#show-rolimons a[href="market.html"]').click()
        assert page.url.endswith("market.html")
        page.locator('#navigation a[href="docs.html"]').click()
        assert page.locator("#guides").is_visible()
        page.goto((DIST / "downloads.html").as_uri())
        for key in ("catalog", "rolimons", "trade-bot"):
            page.locator("#get-" + key).click()
            assert page.locator("#" + key).is_visible()
            if key == "catalog":
                assert page.locator("#catalog .edition .button:visible").count() == 1 + bool(CATALOG["firefox_version"])
                assert page.locator(".helpers").is_hidden()
                assert page.locator("#catalog [download]").count() == 0
                assert page.locator('#catalog a[href="docs-catalog.html#part-3"]').is_visible() == CONNECTED
            else:
                assert page.locator("#" + key + " .actions .button:visible").count() == 1
        for key in ("rolimons", "trade-bot"):
            page.locator("#get-" + key).click()
            release = page.locator("#" + key)
            release.locator("[data-build]").click()
            assert release.locator(".build-close").is_visible()
            assert not release.locator("[data-build]").is_visible()
            assert release.locator(".build-script pre:visible").count() == 2
            x64, x86 = release.locator(".build-script pre").all_inner_texts()
            assert "--arch x64" in x64 and "build_curl_x86.py" not in x64
            assert x86.count("--arch x86") == 2
            assert ("tools/build_curl_x86.py" in x86) == (key == "rolimons")
            if key == "rolimons":
                assert x86.index("tools/build_curl_x86.py") < x86.index("pip install")
            assert "Visual C++ v14 x86" in release.inner_text()
            release.locator("summary").click()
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
            assert page.locator(".button").last.is_visible()
            if route.name == "index.html":
                assert page.locator(".workflow").is_visible()
        page.close()
        for theme in ("light", "dark"):
            for width in (320, 390, 768, 1024, 1366, 1440):
                page = browser.new_page(offline=True, service_workers="block", color_scheme=theme, reduced_motion="reduce",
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
                        page.evaluate("document.querySelectorAll('main details').forEach(d => d.open = true)")
                    tabs = page.locator("[role=tab]").all()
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
