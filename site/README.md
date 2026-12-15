# Website and guides

From the repository root, run `python site/build.py` with Python 3.12. It replaces generated `site/dist` on success. Keep hand-edited files outside that directory. Open `site/dist/index.html` or `site/dist/docs.html` directly. Search, example controls, images and fonts work from local files. GitHub links require network access and any repository permissions that apply.

## Edit content

- Keep route IDs stable in `products.json` and `guides.json`. Each guide names its next guide. Append sections to preserve existing `#part-N` links.
- Update bindings and actions in `shortcuts.json` after checking each product’s key handlers. Each `shortcuts` section in `guides.json` selects a product by route ID. The guide, search index and Downloads panels share these entries. Separate simultaneous keys with `+` and alternatives with ` or `. Keep the context of each action explicit.
- Downloads uses the same product fragments as its incoming links. The build records Windows ZIP sizes in decimal MB from `reference_bytes` in `releases.json`. Refresh the reference size, executable and folder when the Windows build changes. The displayed Windows size is approximate. Catalog’s downloadable size comes from the verified archive itself.
- Use plain text, backticks for interface labels and Markdown links to local pages or the project’s GitHub repositories. A section can have paragraphs, steps, bullets, a note, PowerShell commands and a screenshot key. Search indexes the full guide text.
- Capture offline examples with each component’s `tools/capture_screenshots.py`. Check its PNG manifest. In `images.json`, record each full image, focused detail and optional phone crop with pixel dimensions and a concise description. Each demo switches between captured states. The text and manual controls must also explain the change.
- Capture the same example in each app theme and use identical crops. Keep dark images as `name.webp`, `name-detail.webp` and, where needed, `name-phone.webp`. Add `-light` before the extension for each light version. Use Chrome’s light preference for Catalog’s popup. The Custom Filters example uses a light or dark offline host with the extension’s controls. Check both themes after opening the enlarged image.
- Keep each product’s full Git commit in `releases.json`. The optional Catalog download must match the recorded version, commit and SHA-256. To bundle it, add `--catalog-zip PATH` to `python site/build.py` or `python tools/package_site.py`. The standard build always works without a ZIP. It offers source instructions and removes previous package files. Never add a Windows binary to the static site.
- Use `assets/mark.svg` and `assets/palette.css` for branding. With all checkouts side by side, run `python tools/sync_brand.py`. Repository slugs take priority over native integration folder names. The optional `--write` updates sibling copies. Add `--render` only to regenerate icons with Pillow and Playwright Chromium.

## Verify

Run `python -m unittest discover -s site`, build the site and run `node --check` on each generated script. Check light and dark themes, narrow layouts, keyboard navigation, reduced motion, copy commands, empty search and direct links. Confirm that examples make no external requests.

Include the root [MIT license](../LICENSE) alongside `site/` in source archives. The build copies it to `LICENSE.txt` and retains the [Manrope notice](assets/OFL.txt). From a clean Git checkout run `python tools/package_site.py` for site and source ZIPs with checksums.

For an offline browser regression pass, install Playwright and Chromium in a test environment. Run `python tools/check_browser.py`. Supply `--axe path/to/axe.min.js` with a reviewed local copy of axe-core for automated accessibility checks. These tests cover every page at five widths and both themes. Review the captured content and keyboard focus separately.
