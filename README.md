# Limdex

Tools for Roblox limiteds traders. Choose a Windows app or use the Chrome extension on its own.

| Project | What you can do | Platform |
| --- | --- | --- |
| [Limdex Trades](https://github.com/limdexapp/trade-bot-ecosystem) | Review offers, protect a serial and prepare matches | Windows x64 |
| [Limdex Market](https://github.com/limdexapp/rolimons-app) | Plan ads, monitor listings and schedule messages | Windows x64 |
| [Limdex Catalog](https://github.com/limdexapp/rolimons-extension) | Filter the catalog and export matching IDs | Chrome |

![Limdex Trades inventory showing one excluded copy and another eligible copy, using example data](docs/screenshots/inventory.png)

[Review example](docs/screenshots/trade-review.png) · [Market draft](docs/screenshots/ad-poster.png) · [Setup](docs/setup.md) · [Architecture](docs/architecture.md)

## Verify and install

Package downloads are currently unavailable. With access to the private repositories, [clone the project](docs/setup.md#source-checkouts) and follow its README to build a ZIP. Confirm the owner `limdexapp` and the repository against the table above. Record `git rev-parse HEAD` in the project folder.

Run `Get-FileHash -Algorithm SHA256` with the ZIP path in PowerShell. Compare all 64 characters with the matching `.zip.sha256` file. Stop if they differ. A hash alone cannot identify the publisher. The [archived checksums](site/releases.json) apply only to the older ZIPs listed there.

Extract into a new private folder. Check that `commit` in `BUILD.json` matches the revision you recorded. Desktop startup can contact providers. Keep accounts blank and optional helpers off while exploring. Catalog exports IDs. The separate Credential Sync extension bundled with Trades v0.1.2 and available in Trades source can copy browser sessions into unencrypted files.

## Build the site and guides

From this repository’s root with Python 3.12 and Node.js 22 or later for syntax checks, run the following in PowerShell.

```powershell
python -m unittest discover -s site
python site/build.py
Get-ChildItem site/dist/*.js | ForEach-Object { node --check $_.FullName }
```

Open `site/dist/index.html` or `site/dist/docs.html` directly. With all three sibling checkouts, run `python tools/sync_brand.py`. Each component README covers its own tests and packaging.

[Site maintenance](site/README.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT license](LICENSE) · [Attribution and third-party terms](docs/attribution.md)
