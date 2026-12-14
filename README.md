# Limdex

Review trades, protect individual copies, track deals and filter the Roblox limiteds catalog.

[Build the website and searchable guides](site/README.md) · [Setup](docs/setup.md) · [Architecture](docs/architecture.md)

| Project | What it does | Download |
|---|---|---|
| [Limdex Trades](https://github.com/limdexapp/trade-bot-ecosystem) | Generate, review, prepare and send trade proposals; protect individual owned copies | [Windows](https://github.com/limdexapp/trade-bot-ecosystem/releases/latest) |
| [Limdex Market](https://github.com/limdexapp/rolimons-app) | Trade ads, listing alerts, marketplace deals and Discord scheduling | [Windows](https://github.com/limdexapp/rolimons-app/releases/latest) |
| [Limdex Catalog](https://github.com/limdexapp/rolimons-extension) | Catalog filters, saved setups and staged exports | [Chrome](https://github.com/limdexapp/rolimons-extension/releases/latest) |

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

Limdex Catalog exports item IDs and filters. The optional Credential Sync extension in the Limdex Trades package handles sensitive session data. You can leave it uninstalled.

[Attribution](docs/attribution.md) · [Security](SECURITY.md)

Development is in the [Limdex Trades](https://github.com/limdexapp/trade-bot-ecosystem/commits/main/),
[Limdex Market](https://github.com/limdexapp/rolimons-app/commits/main/), and
[Limdex Catalog](https://github.com/limdexapp/rolimons-extension/commits/main/) commit histories.

## License

The [MIT License](LICENSE) covers the original code and guides in this repository.
Each app and extension carries its own license. See [attribution](docs/attribution.md)
for the font, artwork and third-party materials.
