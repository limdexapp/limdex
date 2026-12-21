# Limdex

Compare trades, draft ads or filter Roblox limiteds. Limdex is for ages 13+. If you’re 13–17, a parent or legal guardian must review and accept the [terms](https://limdex.app/docs-terms.html) with you before use. You can also [read them offline](#build-the-site-and-guides) in `site/dist/docs-terms.html`. Adurite is for adults 18+.

| Project | What you can do | Platform |
| --- | --- | --- |
| [Limdex Trades](https://github.com/limdexapp/limdex-trades) | Find upgrades and downgrades, compare offers and choose which copies to keep | Windows x64 and x86 |
| [Limdex Market](https://github.com/limdexapp/limdex-market) | Draft ads, get trade alerts and track Adurite prices (18+) | Windows x64 and x86 |
| [Limdex Catalog](https://github.com/limdexapp/limdex-catalog) | Filter the catalog and export matching IDs without a desktop app | Desktop Chrome companion, separate Chrome and Firefox store builds |

![Example downgrade in Trades. Offer Pinstripe Fedora at 12,000 for Silverthorn Antlers and Verdant Crown at 12,500 combined. The other trader gives 500 more in this example.](docs/screenshots/proposal.png)

[Data from RoUtility](https://routility.io/) · December 19, 2026 UTC. The items had Very High demand at capture time. These are offline comparisons. No trades or ads were sent.

[Protect a copy](docs/screenshots/inventory.png) · [Review examples](docs/screenshots/trade-review.png) · [Market draft](docs/screenshots/ad-poster.png) · [Setup](docs/setup.md) · [Architecture](docs/architecture.md)

## Verify and install

[Visit Limdex](https://limdex.app/) · [Download for Windows or Chrome](https://limdex.app/downloads) · [Windows guide](https://limdex.app/docs-install)

For Trades or Market, choose **Download for Windows**. Use x64 on 64-bit Intel or AMD Windows, or x86 for the 32-bit app. Both were tested on 64-bit Windows. Review the terms and notices for your package. If you accept, choose **Agree and download**.

Run `Get-FileHash -Algorithm SHA256` with the downloaded file path in PowerShell. Compare all 64 characters with **Verify this installer** on the agreement page. Stop if the hash differs. Limdex builds are unsigned and Windows may show a warning. A matching hash alone cannot identify the publisher.

Open the verified installer and choose **Install**. Setup checks WebView2 Evergreen and the matching Visual C++ v14 runtime. Follow any Microsoft prompts. Find the app in Start or under `%LOCALAPPDATA%\Limdex`. Setup preserves existing folders. For a [manual ZIP or source build](docs/setup.md), follow the separate extraction instructions.

For Chrome, download the Catalog companion or [build Catalog](https://github.com/limdexapp/limdex-catalog#build-and-test). Compare a downloaded extension with its [recorded digest](site/releases.json). Desktop startup can contact providers. Keep accounts blank and optional services stopped while exploring. Never share cookies, API keys or verification codes. [Connect Discord](docs/setup.md#discord-alerts) once for both apps.

## Optional Chrome extensions

Both Windows apps work without extensions. In Market, select the puzzle piece beside Settings to [check connections and set up each extension](docs/setup.md#optional-helpers). Only the GitHub companion connects Catalog to Market. The standalone Chrome and Firefox store builds work on the catalog page only. Use one edition at a time. Check the site for availability.

- [Catalog](https://github.com/limdexapp/limdex-catalog) exports IDs. Its optional Windows helper stages shortlists for Adurite Deals.
- [Adurite Helper](https://github.com/limdexapp/limdex-market/tree/eccc84d444ec2092656880f79ccb383cf54495c7/adurite-extension) (18+) can highlight a matching listing from a new Market alert while connected.
- [Credential Sync](https://github.com/limdexapp/limdex-trades/tree/main/extension) starts off. Version 1.2.2 with apps 0.2.2 or later protects stored sessions. Older copies may be unencrypted.

## Build the site and guides

From this repository’s root with Python 3.12 and Node.js 22 or later for syntax checks, run the following in PowerShell.

```powershell
python -m unittest discover -s site
python site/build.py
Get-ChildItem site/dist/*.js | ForEach-Object { node --check $_.FullName }
```

Open `site/dist/index.html` for the products, `site/dist/extensions.html` for optional Chrome tools or `site/dist/docs.html` for the guides. The [feature pages](site/README.md#product-and-feature-pages) include price and trade examples you can adjust offline. With all three sibling checkouts, run `python tools/sync_brand.py`. Each component README covers its own tests and packaging.

[Windows download service](delivery/README.md) · [Site maintenance](site/README.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT license](LICENSE) · [Attribution and third-party terms](docs/attribution.md)
