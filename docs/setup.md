# Set up one tool

[Clone the project](#source-checkouts) and build the package using its README, or use the packaged Catalog ZIP if available. [Verify the ZIP](../README.md#verify-and-install) first. Create the matching folder below and use **Extract All** to unpack the ZIP there. Keep your existing installation separate.

- Open `Trade Bot Ecosystem\dist\UnifiedApp.exe` for Windows trade review.
- Open `Rolimons Ecosystem\dist\RolimonsApp.exe` for Windows ads and alerts.
- For Catalog, open `chrome://extensions`, enable **Developer mode**, choose **Load unpacked** and select `Rolimons Extension` containing `manifest.json`. Reload the Rolimon’s catalog. Check the extension's ID preview, then choose **Copy** or **Download**.

Keep the desktop runtime folder `_internal` beside its executable. Startup can contact providers. Start with blank settings and keep services stopped. Check **Settings** before adding account details. Back up the installation’s `data` folder privately with the app closed.

## Source checkouts

Build Windows apps on x64 using a separate checkout per architecture. Choose `--arch x64` for a 64-bit build or `--arch x86` for a 32-bit build in both environment setup and release preparation. Market x86 has an additional curl build step in its README. Install WebView2 Evergreen and the matching Visual C++ v14 runtime even if another architecture is already installed.

With repository access, clone the components you need. The optional native helpers rely on these sibling names. For a flat ZIP from current source, create the corresponding product folder and extract Windows files under `dist` or Chrome files directly into `Rolimons Extension`.

```powershell
git clone https://github.com/limdexapp/limdex-market.git "Rolimons Ecosystem"
git clone https://github.com/limdexapp/limdex-trades.git "Trade Bot Ecosystem"
git clone https://github.com/limdexapp/limdex-catalog.git "Rolimons Extension"
```

Use each component README for setup and tests. Use separate Python 3.12 environments. Trades uses loopback port 5000 and Market uses 5100. Keep both local.

## Optional helpers

In Market, select the puzzle piece beside Settings or open **Settings → Extensions**. Choose **Set up** for any extension you want. Keep Chrome open and allow about a minute for **Connected**. If you see **Not detected**, check that the latest extension is enabled at `chrome://extensions`. Market checks for a [local signal](architecture.md) from each extension independently.

- [Catalog](https://github.com/limdexapp/limdex-catalog) adds **Adurite Deals → Catalog** while connected. Install its Windows host to stage IDs and filters. The tab stays available with staged items, saved filters or loaded Catalog targets.
- [Adurite Helper](https://github.com/limdexapp/limdex-market/tree/main/adurite-extension) works with new Market alerts while connected. For plain Adurite links, clear **Use Adurite Helper when connected** and save.
- [Credential Sync](https://github.com/limdexapp/limdex-trades/tree/main/extension) starts with every service off. Detection never enables syncing or grants site access. Review the Windows host and file locations before opting in. Session files are unencrypted.

[Build the local guides](../site/README.md) for permissions, updates, troubleshooting and removal.
