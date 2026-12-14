# Website and guides

Run `python site/build.py` from the repository root with Python 3.12.
For a build from a source archive, include the root `LICENSE` alongside `site/`.
The build ships both `LICENSE.txt` and the font notice in `assets/OFL.txt`.
Open `site/dist/index.html` for the project site or `site/dist/docs.html` for the guides.
Both use relative links, local assets and browser-side search. No server, package manager or account is needed to browse. Download links require access to the private GitHub repositories.

## Editing

- Edit `products.json` for the three product pages. Use example data in every screenshot.
- Edit `guides.json` for the documentation. Keep each guide ID stable. The builder escapes plain text, renders backticks as code and indexes sections for search.
- Update `releases.json` only after checking the release tag, exact ZIP name and SHA-256 against the downloaded file. Review the visibility notice and preview labels before any public launch.
- Use `style.css` for both sites. The shared icon in `assets/mark.svg` identifies Limdex. Product symbols share the same palette.
- The apps, both Chrome popups and both sites share `assets/palette.css`. Each project ships its own local copy. With the three product repositories checked out alongside this one, run `python tools/sync_brand.py` from this repository’s root to check them. Use `--write` to copy changes and add `--render` after changing the SVG to regenerate the Windows and Chrome icons. Rendering uses Pillow and Playwright with Chromium installed.
- The original crown render illustrates a fictional item. Manrope ships under the [SIL Open Font License](assets/OFL.txt). Keep that notice with the site.

## Checks

Run `python -m unittest discover -s site` and `node --check site/main.js`.
Check navigation and keyboard focus on mobile and desktop, both themes, an empty search, a search result, and the copy-protection example. The demo only changes local checkbox state.
Build into a clean directory before distribution. The generated files stay outside version control.
