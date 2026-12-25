# Website and guides

From the repository root, run `python site/build.py` with Python 3.12. It replaces generated `site/dist` on success. Keep hand-edited files outside that directory. Open `site/dist/index.html` or `site/dist/docs.html` directly. Search, product information, images and fonts work from local files. Provider policies and GitHub links require network access. Private repositories require permission.

## Product and feature pages

For a private local Windows preview, add `--windows-preview-dir PATH` to the site build. The directory must contain `installers.json` and the Market and Trades setup EXEs for x64 and x86. The build checks each filename and SHA-256 and requires both architectures of each app to share a revision and version. Keep this output local. Ordinary site builds retain the published source links and hosted download routes.

Home renders direct product and setup links alongside five named app screens in `build.py`. Selecting a screen updates its fragment with `replaceState`, preserves focus, and restores the selection on reload. Without scripting, screen choices link to the relevant guide and all screen examples remain visible. Historical home fragments continue to lead to their product or comparison. Product pages use short feature notes and native proof. Downloads extensions use a native disclosure. The Downloads page reads versions and revisions from `releases.json`.

Use `/trades` and `/market` for product pages and `/downloads#trades` and `/downloads#market` for installers. The generated `_redirects` file sends old product URLs to the matching page. Keep that file at the root of the Cloudflare assets directory. Old HTML filenames remain in the ZIP for offline bookmarks and the versioned agreement. The download panels keep their original IDs for old links and the Windows delivery adapter.

| Page | File inside the site ZIP |
| --- | --- |
| Limdex Trades | `trades.html` |
| Limdex Market | `market.html` |
| Browser extensions | `extensions.html` |
| Free Adurite scraper | `market/adurite-deals/index.html` |
| Trade Alerts | `market/trade-alerts/index.html` |
| Ad Poster | `market/ad-poster/index.html` |
| Upgrade finder | `trades/upgrade-finder/index.html` |
| Downgrade finder | `trades/downgrade-finder/index.html` |

Serve `index.html` as the directory index. Keep subdirectories intact. For example, the hosted scraper page uses `market/adurite-deals/`. A local copy uses the explicit filename. Links work beneath a hosting prefix.

## Policies and licenses

The footer links to `docs-privacy-policy.html` and `docs-terms.html`. The Chrome Web Store and Firefox Add-ons notice lives at `catalog-privacy.html`. Edit all three dated entries in `guides.json`. Show store actions only for verified listing URLs. Keep `docs-privacy.html` for local storage, permissions and removal instructions. Links to providers and the privacy address must match the destinations in `POLICY_LINKS` in `build.py`. Keep the policy dates, age guidance and data practices aligned with each release.

Maintain the [license notice](../docs/attribution.md) in one place. The source ZIP includes the notice. The static ZIP includes `ATTRIBUTION.txt` with local paths to the MIT and Manrope licenses. Check the links under **Terms of Use** after packaging.

## Edit content

- Use `features.json` for each feature’s slug, parent product, label, guide section and workflow notes. Keep the software previews and feature calculations in `build.py` consistent with the verified item values and matching captures. Check the rendered examples with the site unit tests and `tools/check_browser.py`.
- Catalog guide filter counts are cumulative for the captured dataset, not live totals. Keep the three counts paired with the verified Catalog replay and popup.
- Include the actual app controls in example screenshots. The presence of an extension in a Market screenshot shows an offline configuration. The website never detects a visitor’s extensions.

- Keep route IDs stable in `products.json` and `guides.json`. Each guide names its next guide. Append sections to preserve existing `#part-N` links.
- Update bindings and actions in `shortcuts.json` after checking each product’s key handlers. Each `shortcuts` section in `guides.json` selects a product by route ID. The guide, search index and Downloads panels share these entries. Separate simultaneous keys with `+` and alternatives with ` or `. Keep the context of each action explicit.
- Downloads uses the same product fragments as its incoming links. For Windows, keep `filename` for x64 and `filename_x86` for x86, along with each executable, folder and full Git revision in `releases.json`. Catalog’s downloadable size comes from the verified archive itself.
- Open `downloads.html?arch=x86#rolimons` for 32-bit Market. The target follows links between Downloads, Windows setup and the Windows build guide. The default is x64. In guide sections with `"architecture": true`, shared commands use `x64` and the builder generates matching x86 commands. `market_x86` inserts the Market-specific step before `finish_build`.
- Product-specific Windows setup links retain their product and architecture. They lead to the complete build script in Downloads. The generic Install guide offers both scripts, including without scripting.
- With scripting, the build action toggles its disclosure, reports its expanded state and uses `#build-trade-bot` or `#build-rolimons` while open. Links preserve `?arch=x86`. Reload and history restore the matching disclosure. Closing it creates a closed history entry. Without scripting, a fragment opens the matching panel with both architecture commands. The close link returns to the product tab. A blocked clipboard selects the command and shows a manual copy hint on narrow or touch screens and a keyboard shortcut on desktop. Closing an optional extension link returns its URL to the active product.
- Optional-extension links use `?product=` with the helper fragment to retain the selected Downloads product. Back restores whether the extension disclosure was previously open; Catalog hides its redundant link to itself. Legacy helper fragments still work. Catalog URLs omit `arch`; same-tab navigation retains the Windows choice in browser history state when returning to a Windows product. A fresh Catalog bookmark defaults to x64.
- Use plain text, backticks for interface labels and Markdown links to local pages, notices, approved policy destinations or the project’s GitHub repositories. A section can have paragraphs, steps, bullets, a note, PowerShell commands and a screenshot key. Back restores the selected search result from the current browser history entry. Search text stays out of the URL. Search indexes each section and guide title. Guide introductions are not repeated in every result.
- Capture the pinned apps offline. Use real item IDs, names, values, RAP, demand and matching Roblox thumbnails. Leave serials blank, omit profiles and keep posting, alerts and sending off. Check source indicators, verify each thumbnail and record the capture hashes. Record each screenshot’s pixel dimensions and description in `images.json`.
- The Trades guide’s bulk sending capture is the lossless 1424 x 861 offline fixture pair. Source PNG SHA-256 dark `1a95f45d21de8cd73d9e17aa833d5bdb8c0e9d94c3f4eb80ced80aebb21421e0`, light `79abf158877ee09884c92b24f2cd2d534d2c9ee5bff77f6072dc7708b89f0c7f`. Three offers are staged; none were sent.
- The Ad Poster capture is the lossless 1264 x 821 offline fixture pair. Source PNG SHA-256 dark `813f098c4e19bdbf265f80fba5e6d04abc36e518481fc403e62b611940db0b0f`, light `d18d636f8897d4287c6fe3e9d68672ee52e10974151905630cb213da3563f722`. Two ads are in the Rolimon’s loop; posting is stopped.
- The Market Wanted guide capture is the lossless 1264 x 821 offline fixture pair: source PNG SHA-256 dark `17c3b1b3699538d12c21d1361620747df1dc491e031c5d36ef19d705ed143113`, light `d97aaff66c05392a2e84672a1fb906d9f718a5b8d1e721e94f3691d6415cea57`. Alerts were stopped.
- The Trades guide link opens the start of the workflow. Send jumps to bulk sending. Windows setup links identify the verification and installation step. The shared guide filters product-specific instructions when the product is known.
- The home page uses native scrolling and direct product anchors. Windows move with scroll on larger displays. Respect reduced motion. Keep setup accessible from the header, each section, the final links and the product lead.
- Each entry in WALKS in the builder uses paired light and dark WebM recordings and lossless WebP stills. Capture the actual app with verified public inputs and offline transports. Never contact recipients or use logged-in profiles. Only the most visible walkthrough plays. When replacing a clip, check the mobile cuts in main.js against both recordings. Each cut uses a time in seconds and an optional crop in source pixels. Keep the poster when motion is reduced, data saving is active, playback is blocked or scripts are unavailable. Desktop previews in the guides retain the native-size viewer.
- At 480px and below, selecting Review shows the native proposal card beneath the editor in place of its feature note. Both totals fit together. Only the editor opens the viewer.
- Screenshot links retain descriptive accessible names, a zoom cursor and keyboard access, and open the same themed image. Lead with the five additional Rolimon’s filters. The homepage playground uses five verified Catalog results. Apply one minimum to this fixed sample at a time. Hoarded uses available copies and Upmark uses listing price relative to assigned value for these valued items. Keep counts in the guide and show how to use matching IDs in Trades (paste) and Market (optional Windows connector). Keep native popups and detail images out of the viewer.
- Use the paired native captures in `assets/`. Keep app windows and extension popups at their native proportions. The Discord recording focuses on the composer. Catalog uses the original Rolimon’s catalog in both themes, with the Catalog popup matching the selected site theme. The viewer opens the same themed file. It fits the whole image when that is a useful enlargement and otherwise allows native-size panning. A tap opens on the chosen detail. Keyboard activation opens on the subject. The dialog title states the pictured status or example. Check a single tap on Close after a fast pan, plus drag cancellation and keyboard dismissal. Do not include standalone item artwork or raw data.
- Verify each public store listing before updating `limdex-catalog` in `releases.json`. Keep the Chrome version, filename, package hash and source revision together. Leave `firefox_version` null until the Firefox listing is public. Either browser can enable the 1.4 connection independently.
- Keep each product’s full Git commit in `releases.json`. Catalog uses the existing Chrome Web Store listing. Never include its review ZIP in the site. For Adurite Helper, run `python tools/package_adurite_helper.py` at the pinned Market revision. From the site checkout, run `python tools/prepare_helper.py ORIGINAL_ZIP build/optional/adurite-helper.zip` and use the resulting file with `--adurite-zip`. The preparation step verifies the original digest, revises the packaged setup notes and records the change in the build metadata. It preserves the extension code. Keep the original digest, helper commit and prepared digest together when reviewing updates.
- The standalone Credential Sync setup guide is at `docs-credential-sync.html#credential-sync-setup`. Pass the reviewed combined companion ZIP with `--credential-setup-zip` and its recorded digest with `--credential-setup-sha256` to the site build, hosted assembly or ZIP packager. The builder copies those exact bytes to `downloads/credential-sync-setup.zip`. Without the inputs, the guide stays available and the companion ZIP and its download action are omitted. Keep protected Windows desktop app packages outside the static site.
- The written guides at `docs-credential-sync.html#credential-sync-removal` and `docs-trade-bot.html#roblox-verification` use `illustrated_steps` in `guides.json`. Keep their WebP images, dimensions, alt text and source credits together. Use demo settings and replace sensitive values before blurring. Both guides ship without a video manifest.
- Use `assets/mark.svg` and `assets/palette.css` for branding. With all checkouts side by side, run `python tools/sync_brand.py`. Repository slugs take priority over native integration folder names. The optional `--write` updates sibling copies. Add `--render` only to regenerate icons with Pillow and Playwright Chromium.

## Verify

Run `python -m unittest discover -s site`, build the site and run `node --check` on each generated script. Check light and dark themes, narrow layouts, keyboard navigation, reduced motion, copy commands, empty search and direct links. Confirm that examples make no external requests.

Include the root [MIT license](../LICENSE) and [license notice](../docs/attribution.md) alongside `site/` in source archives. The build copies it to `LICENSE.txt` and retains the [Manrope notice](assets/OFL.txt). From a clean Git checkout run `python tools/package_site.py` for site and source ZIPs with checksums.

For an offline browser regression pass, install Playwright and Chromium in a test environment. Run `python tools/check_browser.py`. Supply `--axe path/to/axe.min.js` with a reviewed local copy of axe-core for automated accessibility checks. These tests cover every page at six widths and both themes. Review the captured content and keyboard focus separately.

## Optional Windows delivery

The [download service](../delivery/README.md) can serve the same site from the root of a dedicated HTTPS domain. It enables the Windows button for matching revisions only. A standalone static build always keeps the Windows source instructions. Keep the protected review pages, storage and agreement database separate from all static files.

## Static hosting

Use the contents of the verified `limdex-site.zip` on a dedicated HTTPS origin. Keep the source archive, private records and Windows builds outside the web root. Paths work under a project prefix. Serve HTML, CSS, JavaScript, SVG, WebP and ZIP files with their correct MIME types. Keep automatic script injection, email address obfuscation and asset rewriting off. Test all policy pages and their email links with JavaScript disabled.

`_headers` sets a policy for hosts that support this file format. On other hosts, including GitHub Pages, the file alone cannot set HTTP headers. Configure equivalent response headers at the host or an HTTPS proxy. For a project subdirectory on a shared host, scope the `/*` rule to the project. Verify on the intended HTTPS domain before enabling long-lived HSTS. Never extend HSTS to unrelated subdomains.

Each HTML page also carries a restrictive Content Security Policy and sends no referrer. It allows only local scripts, styles and images, plus the embedded Manrope font. No inline scripts, inline styles or data connections are necessary. Blocking framing and MIME sniffing requires the HTTP headers. The page policy cannot protect against a compromised origin replacing the policy itself. Check package hashes against a separately trusted revision.

After hosting changes, inspect actual response headers on a page, a script and both extension ZIPs. Confirm the browser can load both themes, run search, open images, copy a checksum command and download the expected extension bytes. Confirm a page cannot be framed. Test direct file use separately. No deployment is required for local review.

## Extension install controls

Catalog links to the published Chrome listing. Enable each browser’s install and connection guidance only after verifying its live store version. Only builds supplied with reviewed ZIPs show their download actions. Native disclosures work without JavaScript. With scripting enabled, each ZIP action also opens its own guide.

The Chrome icon is from [Google Chrome](https://www.google.com/chrome/static/images/chrome-logo-m100.svg). The extension controls are a cropped screenshot from a clean Chrome profile. They illustrate navigation and do not indicate endorsement.

## Store availability

Use the live Chrome listing to verify the Catalog version in releases.json. Set firefox_version to the verified public desktop Firefox version only after confirming the listing works without an account. Leave it null while unavailable. The builder shows each install independently and names the browsers with Catalog 1.4 support. Verify a signed install, consent, export and the optional Windows handoff before enabling the corresponding release. Keep the Chrome source revision and ZIP checksum aligned with the published package.
