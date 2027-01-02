# Limdex

Tools for Roblox limiteds: send trades, auto-post trade ads, and filter the Rolimon’s catalog.

[limdex.app](https://limdex.app/) · [Downloads](https://limdex.app/downloads) · [Launch Video](https://youtu.be/u5gBYKgtpbg) · [Docs](https://limdex.app/docs) · [Discord](https://discord.gg/fBh9XFJJyP)

[![Website checks](https://github.com/limdexapp/limdex/actions/workflows/site.yml/badge.svg)](https://github.com/limdexapp/limdex/actions/workflows/site.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

![Limdex — Tools for Roblox limiteds](docs/screenshots/hero.png)

## Products

| Product | Purpose | Platform & Links |
| --- | --- | --- |
| [Limdex Trades](https://github.com/limdexapp/limdex-trades) | Generate, review, and send trades in bulk | Windows · [Download](https://limdex.app/downloads#trades) |
| [Limdex Market](https://github.com/limdexapp/limdex-market) | Auto-post trade ads, trade alerts, and Adurite deals (18+) | Windows · [Download](https://limdex.app/downloads#market) |
| [Limdex Catalog](https://github.com/limdexapp/limdex-catalog) | Filter the Rolimon’s catalog and export matching IDs | [Chrome](https://chromewebstore.google.com/detail/limdex-catalog/bhdhbhoeibkjhcajcpanjknkigcnkhmd) · [Firefox](https://addons.mozilla.org/firefox/addon/limdex-catalog/) |
| Adurite Helper | Highlight matching Adurite listings from Market alerts (18+) | [Chrome](https://chromewebstore.google.com/detail/cekgmmnjfapmjopggmpbcemlembcljjm) · [Firefox](https://addons.mozilla.org/firefox/addon/limdex-adurite-helper/) |
| Credential Sync | Optional local session sync for Trades and Market | Windows · [Download](https://limdex.app/downloads#credential-sync) |

## Install

Get Windows installers for Trades, Market, and Credential Sync from [limdex.app/downloads](https://limdex.app/downloads), or add Catalog and Adurite Helper directly from the Chrome Web Store or Firefox Add-ons. See the [Windows install guide](https://limdex.app/docs-install) and [setup notes](docs/setup.md) for verification and manual ZIP steps.

Limdex is for ages 13+ (13–17 require parent or guardian review of the [Terms of Use](https://limdex.app/docs-terms)). Adurite Deals and Adurite Helper require 18+.

## Build from source

With Python 3.12 and Node.js 22+ from this repository’s root:

```powershell
python -m unittest discover -s site
python -m unittest discover -s delivery
node --test delivery/test_*.mjs
python site/build.py
python tools/check_docs.py
```

Open `site/dist/index.html` to inspect the built site locally. Run `python tools/sync_brand.py` with sibling checkouts present to verify shared palette and icon assets. See [site maintenance](site/README.md) and [Windows download service](delivery/README.md) for deployment details.

[Setup](docs/setup.md) · [Architecture](docs/architecture.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT License](LICENSE)
