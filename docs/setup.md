# Set up one tool

[Clone the project](#source-checkouts) and build the package using its README, or use the packaged Catalog ZIP if available. [Verify the ZIP](../README.md#verify-and-install) first. Create the matching folder below and use **Extract All** to unpack the ZIP there. Keep your existing installation separate.

- Open `Trade Bot Ecosystem\dist\UnifiedApp.exe` for Windows trade review.
- Open `Rolimons Ecosystem\dist\RolimonsApp.exe` for Windows ads and alerts.
- For Catalog, open `chrome://extensions`, enable **Developer mode**, choose **Load unpacked** and select `Rolimons Extension` containing `manifest.json`. Reload the Rolimon’s catalog. Check the extension's ID preview, then choose **Copy** or **Download**.

Keep the desktop runtime folder `_internal` beside its executable. Startup can contact providers. Start with blank settings and keep services stopped. Check **Settings** before adding account details. Back up the installation’s `data` folder privately with the app closed.

## Source checkouts

Build Windows apps on x64 using a separate checkout per architecture. Choose `--arch x64` for a 64-bit build or `--arch x86` for a 32-bit build in both environment setup and release preparation. Market x86 has an additional curl build step in its README. The x86 runtime was tested on Windows 10 x64 with WOW64. Native 32-bit Windows remains unverified. Install WebView2 Evergreen and the matching Visual C++ v14 runtime even if another architecture is already installed.

With repository access, clone the components you need. The optional native helpers rely on these sibling names. For a flat ZIP from current source, create the corresponding product folder and extract Windows files under `dist` or Chrome files directly into `Rolimons Extension`.

```powershell
git clone https://github.com/limdexapp/limdex-market.git "Rolimons Ecosystem"
git clone https://github.com/limdexapp/limdex-trades.git "Trade Bot Ecosystem"
git clone https://github.com/limdexapp/limdex-catalog.git "Rolimons Extension"
```

Use each component README for setup and tests. Use separate Python 3.12 environments. Trades uses loopback port 5000 and Market uses 5100. Keep both local.

## Optional helpers

Catalog can stage IDs and filters for Market. Credential Sync is a separate extension in Trades source and the earlier v0.1.2 ZIP. It can copy sensitive browser sessions into local settings. Leave both helpers uninstalled for the first walkthrough.

[Build the local guides](../site/README.md) for permissions, updates, troubleshooting and removal.
