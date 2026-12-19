# Website and guides

From the repository root, run `python site/build.py` with Python 3.12. It replaces generated `site/dist` on success. Keep hand-edited files outside that directory. Open `site/dist/index.html` or `site/dist/docs.html` directly. Search, example controls, images and fonts work from local files. Provider policies and GitHub links require network access. Private repositories require permission.

## Product and feature pages

The homepage, product overviews and guides all link to the same five interactive examples. The examples use a dated [RoUtility snapshot](https://routility.io/) of items with Very High demand. A static result remains readable when scripting is off.

| Page | File inside the site ZIP |
| --- | --- |
| Chrome extensions | `extensions.html` |
| Free Adurite scraper | `market/adurite-deals/index.html` |
| Trade Alerts | `market/trade-alerts/index.html` |
| Ad Poster | `market/ad-poster/index.html` |
| Upgrade finder | `trades/upgrade-finder/index.html` |
| Downgrade finder | `trades/downgrade-finder/index.html` |

Serve `index.html` as the directory index. Keep subdirectories intact. For example, the hosted scraper page uses `market/adurite-deals/`. A local copy uses the explicit filename. Links work beneath a hosting prefix.

## Policies and credits

The footer links to `docs-privacy-policy.html` and `docs-terms.html`. The Chrome Web Store and Firefox Add-ons notice lives at `catalog-privacy.html`. Edit all three dated entries in `guides.json`. Keep store actions hidden until the listing URLs are verified. Keep `docs-privacy.html` for local storage, permissions and removal instructions. Links to providers and the privacy address must match the destinations in `POLICY_LINKS` in `build.py`. Keep the policy dates, age guidance and data practices aligned with each release.

Update [artwork credits](../docs/attribution.md) in one place. The source ZIP includes the original notice. The static ZIP includes `ATTRIBUTION.txt` with local paths to the MIT and Manrope licenses. Check the links under **Terms of Use** after packaging.

## Edit content

- Use `features.json` for each feature’s slug, parent product, tab label, screenshot, guide section and example text. Keep the dated values in sync with the static results in `build.py` and the calculations in `main.js`. Check the slider boundaries and equality cases with `tools/check_browser.py`.
- Include the actual app controls in example screenshots. The presence of an extension in a Market screenshot shows an offline configuration. The website never detects a visitor’s extensions.

- Keep route IDs stable in `products.json` and `guides.json`. Each guide names its next guide. Append sections to preserve existing `#part-N` links.
- Update bindings and actions in `shortcuts.json` after checking each product’s key handlers. Each `shortcuts` section in `guides.json` selects a product by route ID. The guide, search index and Downloads panels share these entries. Separate simultaneous keys with `+` and alternatives with ` or `. Keep the context of each action explicit.
- Downloads uses the same product fragments as its incoming links. For Windows, keep `filename` for x64 and `filename_x86` for x86, along with each executable, folder and full Git revision in `releases.json`. Catalog’s downloadable size comes from the verified archive itself.
- Open `downloads.html?arch=x86#rolimons` for 32-bit Market. The target follows links between Downloads, Windows setup and the Windows build guide. The default is x64. In guide sections with `"architecture": true`, shared commands use `x64` and the builder generates matching x86 commands. `market_x86` inserts the Market-specific step before `finish_build`.
- Use plain text, backticks for interface labels and Markdown links to local pages, notices, approved policy destinations or the project’s GitHub repositories. A section can have paragraphs, steps, bullets, a note, PowerShell commands and a screenshot key. Search indexes the full guide text.
- Capture the pinned apps offline. Use real item IDs, names, values, RAP, demand and matching Roblox thumbnails. Leave serials blank, omit profiles and keep posting, alerts and sending off. Check source indicators, verify each thumbnail and record the capture hashes. In `images.json`, record each full image, focused detail and optional phone crop with pixel dimensions and a concise description. Each demo switches between captured states. The text and manual controls must also explain the change.
- Capture the same example in each app theme and use identical crops. Keep dark images as `name.webp`, `name-detail.webp` and, where needed, `name-phone.webp`. Add `-light` before the extension for each light version. Use Chrome’s light preference for Catalog’s popup. Capture only the extension controls and export from the offline catalog replay. Keep standalone item artwork, the host page and raw API responses outside the distribution. Mark captures and examples that use RoUtility item data with `data-item-snapshot`. The footer credits the source once per page. The enlarged view credits only images with item data. Update the snapshot date and attribution together. Keep store exports free of Stage. Use a rate calculation without inventing listings. Check both themes after opening the enlarged image.
- Keep each product’s full Git commit in `releases.json`. The optional Catalog download must match the recorded version, commit and SHA-256. To bundle it, add `--catalog-zip PATH` to `python site/build.py` or `python tools/package_site.py`. For Adurite Helper, run `python tools/package_adurite_helper.py` at the separate `helper_commit` in Market. Keep that revision and `helper_sha256` paired even when the desktop release advances. Supply `--adurite-zip PATH` separately. The site checks both package hashes independently. Credential Sync stays in the Trades source folder because its native host uses the desktop folder layout. The standard build always works without a ZIP. It offers source instructions and removes previous package files. Never add a Windows binary to the static site.
- Use `assets/mark.svg` and `assets/palette.css` for branding. With all checkouts side by side, run `python tools/sync_brand.py`. Repository slugs take priority over native integration folder names. The optional `--write` updates sibling copies. Add `--render` only to regenerate icons with Pillow and Playwright Chromium.

## Verify

Run `python -m unittest discover -s site`, build the site and run `node --check` on each generated script. Check light and dark themes, narrow layouts, keyboard navigation, reduced motion, copy commands, empty search and direct links. Confirm that examples make no external requests.

Include the root [MIT license](../LICENSE) and [attribution](../docs/attribution.md) alongside `site/` in source archives. The build copies it to `LICENSE.txt` and retains the [Manrope notice](assets/OFL.txt). From a clean Git checkout run `python tools/package_site.py` for site and source ZIPs with checksums.

For an offline browser regression pass, install Playwright and Chromium in a test environment. Run `python tools/check_browser.py`. Supply `--axe path/to/axe.min.js` with a reviewed local copy of axe-core for automated accessibility checks. These tests cover every page at five widths and both themes. Review the captured content and keyboard focus separately.

## Optional Windows delivery

The [download service](../delivery/README.md) can serve the same site from the root of a dedicated HTTPS domain. It enables the Windows button for matching revisions only. A standalone static build always keeps the Windows source instructions. Keep the protected review pages, storage and agreement database separate from all static files.

## Static hosting

Use the contents of the verified `limdex-site.zip` on a dedicated HTTPS origin. Keep the source archive, private records and Windows builds outside the web root. Paths work under a project prefix. Serve HTML, CSS, JavaScript, SVG, WebP and ZIP files with their correct MIME types. Keep automatic script injection, email address obfuscation and asset rewriting off. Test all policy pages and their email links with JavaScript disabled.

`_headers` sets a policy for hosts that support this file format. On other hosts, including GitHub Pages, the file alone cannot set HTTP headers. Configure equivalent response headers at the host or an HTTPS proxy. For a project subdirectory on a shared host, scope the `/*` rule to the project. Verify on the intended HTTPS domain before enabling long-lived HSTS. Never extend HSTS to unrelated subdomains.

Each HTML page also carries a restrictive Content Security Policy and sends no referrer. It allows only local scripts, styles and images, plus the embedded Manrope font. No inline scripts, inline styles or data connections are necessary. Blocking framing and MIME sniffing requires the HTTP headers. The page policy cannot protect against a compromised origin replacing the policy itself. Check package hashes against a separately trusted revision.

After hosting changes, inspect actual response headers on a page, a script and both extension ZIPs. Confirm the browser can load both themes, run search, open images, copy a checksum command and download the expected extension bytes. Confirm a page cannot be framed. Test direct file use separately. No deployment is required for local review.
