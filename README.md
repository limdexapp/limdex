# Trading Ecosystem

Review trades, protect individual copies, track deals and filter the Roblox limiteds catalog.

[Build the website and searchable guides](site/README.md) · [Setup](docs/setup.md) · [Architecture](docs/architecture.md)

| Project | What it does | Download |
|---|---|---|
| [Trade Bot Ecosystem](https://github.com/limdexapp/trade-bot-ecosystem) | Generate, review, prepare and send trade proposals; protect individual owned copies | [Windows](https://github.com/limdexapp/trade-bot-ecosystem/releases/latest) |
| [Rolimons App](https://github.com/limdexapp/rolimons-app) | Trade ads, listing alerts, marketplace deals and Discord scheduling | [Windows](https://github.com/limdexapp/rolimons-app/releases/latest) |
| [Catalog Extension](https://github.com/limdexapp/rolimons-extension) | Catalog filters, saved setups and staged exports | [Chrome](https://github.com/limdexapp/rolimons-extension/releases/latest) |

![Trade review](docs/screenshots/trade-review.png)

![Ad poster](docs/screenshots/ad-poster.png)

*Screenshots use example data.*

## Get started

The Windows downloads include the desktop runtime. Source builds use Python 3.12. Each project README has its
quick start and a packaging workflow. Keep these folder names when using
the optional native-host integrations:

```powershell
git clone https://github.com/limdexapp/trade-bot-ecosystem.git "Trade Bot Ecosystem"
git clone https://github.com/limdexapp/rolimons-app.git "Rolimons Ecosystem"
git clone https://github.com/limdexapp/rolimons-extension.git "Rolimons Extension"
```

The Catalog Extension exports item IDs and filters. The separate, optional Credential Sync extension in the Trade Bot package handles sensitive session data. You can leave it uninstalled.

[Attribution](docs/attribution.md) · [Security](SECURITY.md)

Development is in the [Trade Bot](https://github.com/limdexapp/trade-bot-ecosystem/commits/main/),
[Rolimons App](https://github.com/limdexapp/rolimons-app/commits/main/), and
[extension](https://github.com/limdexapp/rolimons-extension/commits/main/) commit histories.
Each component retains its own license.
