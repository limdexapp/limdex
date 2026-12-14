# Limdex

Tools for Roblox limiteds traders. Choose a Windows app or use the Chrome extension on its own.

| Project | What you can do | Private release |
| --- | --- | --- |
| [Limdex Trades](https://github.com/limdexapp/trade-bot-ecosystem) | Review offers, protect a serial and prepare matches | [Windows x64 · v0.1.2](https://github.com/limdexapp/trade-bot-ecosystem/releases/tag/v0.1.2) |
| [Limdex Market](https://github.com/limdexapp/rolimons-app) | Plan ads, monitor listings and schedule messages | [Windows x64 · v0.1.0](https://github.com/limdexapp/rolimons-app/releases/tag/v0.1.0) |
| [Limdex Catalog](https://github.com/limdexapp/rolimons-extension) | Filter the catalog and export matching IDs | [Chrome · v1.2.2](https://github.com/limdexapp/rolimons-extension/releases/tag/v1.2.2) |

![Limdex Trades inventory showing one excluded copy and another eligible copy, using example data](docs/screenshots/inventory.png)

[Review example](docs/screenshots/trade-review.png) · [Market draft](docs/screenshots/ad-poster.png) · [Setup](docs/setup.md) · [Architecture](docs/architecture.md)

## Verify and install

Releases require repository access. Confirm the owner `limdexapp`, project and tag against the links above. In PowerShell, use `Get-FileHash -Algorithm SHA256` with the ZIP path and compare the entire result with the release record and [listed digests](site/releases.json). Stop if they differ. A fork can reuse the name or icon. A hash alone cannot establish who published a file.

Extract into a new private folder and retain the included layout. The older releases can look different from the current source examples. Desktop startup can contact providers. Keep accounts blank and optional helpers off while exploring. Catalog exports IDs. The separate Credential Sync extension bundled with Trades v0.1.2 and available in Trades source can copy browser sessions into unencrypted files.

## Build the site and guides

From this repository’s root with Python 3.12 and Node.js 22 or later for syntax checks, run the following in PowerShell.

```powershell
python -m unittest discover -s site
python site/build.py
Get-ChildItem site/dist/*.js | ForEach-Object { node --check $_.FullName }
```

Open `site/dist/index.html` or `site/dist/docs.html` directly. With all three sibling checkouts, run `python tools/sync_brand.py`. Each component README covers its own tests and packaging.

[Site maintenance](site/README.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT license](LICENSE) · [Attribution and third-party terms](docs/attribution.md)
