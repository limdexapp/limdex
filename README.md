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

## Availability

The website and source code are available for offline review. Packaged Windows apps and browser extensions are still under review. Leave account connections, Credential Sync, posting, live provider requests and sending off. Never supply session cookies, API keys or two-factor secrets.

## Verify and install

On the Limdex site, choose your app on Downloads. If **Download for Windows** is available, review the terms and select **Agree and download** if you accept them. You can also [build from source](docs/setup.md#source-checkouts) on 64-bit Windows. Choose x64 for Intel or AMD Windows 64-bit, or x86 for the 32-bit app. The x86 builds were tested on 64-bit Windows. Install WebView2 Evergreen and the Visual C++ v14 runtime matching the app’s architecture.

For a Windows source build, [clone the project](docs/setup.md#source-checkouts) and follow its README to build the ZIP. For Chrome, use the Catalog ZIP if included with the site or [build Catalog](https://github.com/limdexapp/limdex-catalog#build-and-test). Confirm the owner `limdexapp` and the repository against the table above. Record `git rev-parse HEAD` in the project folder.

Run `Get-FileHash -Algorithm SHA256` with the ZIP path in PowerShell. For a downloaded Windows ZIP, compare the result with **Verify this ZIP** on its agreement page. These builds are unsigned. For the packaged Catalog or Adurite Helper extension, compare the result with its [recorded digest](site/releases.json). For a local build, use the matching `.zip.sha256` file. Stop if any of the 64 characters differ. A hash alone cannot identify the publisher.

Extract into a new private folder. Check that `commit` in `BUILD.json` matches the revision you recorded. Desktop startup can contact providers. Keep accounts blank and optional helpers off while exploring. For alerts, [connect Discord](docs/setup.md#discord-alerts) once for both apps.

## Optional Chrome extensions

Both Windows apps work without extensions. In Market, select the puzzle piece beside Settings to [check connections and set up each extension](docs/setup.md#optional-helpers). Only the GitHub companion connects Catalog to Market. The standalone Chrome and Firefox store builds work on the catalog page only. Use one edition at a time. Check the site for availability.

- [Catalog](https://github.com/limdexapp/limdex-catalog) exports IDs. Its optional Windows helper stages shortlists for Adurite Deals.
- [Adurite Helper](https://github.com/limdexapp/limdex-market/tree/eccc84d444ec2092656880f79ccb383cf54495c7/adurite-extension) (18+) can highlight a matching listing from a new Market alert while connected.
- [Credential Sync](https://github.com/limdexapp/limdex-trades/tree/main/extension) can copy selected browser sessions into unencrypted Trades and Market settings. Sync starts off.

## Build the site and guides

From this repository’s root with Python 3.12 and Node.js 22 or later for syntax checks, run the following in PowerShell.

```powershell
python -m unittest discover -s site
python site/build.py
Get-ChildItem site/dist/*.js | ForEach-Object { node --check $_.FullName }
```

Open `site/dist/index.html` for the products, `site/dist/extensions.html` for optional Chrome tools or `site/dist/docs.html` for the guides. The [feature pages](site/README.md#product-and-feature-pages) include price and trade examples you can adjust offline. With all three sibling checkouts, run `python tools/sync_brand.py`. Each component README covers its own tests and packaging.

[Windows download service](delivery/README.md) · [Site maintenance](site/README.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT license](LICENSE) · [Attribution and third-party terms](docs/attribution.md)
