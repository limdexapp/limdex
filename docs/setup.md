# Set up one tool

[Download Windows setup](https://limdex.app/downloads) and [review the install overview](../README.md#install). Choose **Install**. Setup places the app in the matching folder below under `%LOCALAPPDATA%\Limdex` and adds a Start menu shortcut. Follow any Microsoft prompts for missing WebView2 Evergreen and Visual C++ v14 components. Restart and run setup again if requested. To reinstall, back up and move the existing product folder first.

## Manual ZIP

Select **Prefer a manual ZIP?** on the installer review page. Review the terms for the selected ZIP. If you agree, check the box and choose **Agree and download**. Keep **Verify this ZIP** open for the hash and source revision. If only a source build is offered, [clone the project](#source-checkouts) and build the package using its README.

Run `Get-FileHash -Algorithm SHA256` on the downloaded file and compare all 64 characters with the hash shown on the agreement page before extracting. Limdex builds are unsigned and Windows may show a warning. A matching hash alone cannot identify the publisher. The Windows ZIP contains loose files. Create the matching `dist` folder shown below and use **Extract All** to unpack directly into it. Keep your existing installation separate.

- Open `Trade Bot Ecosystem\dist\UnifiedApp.exe` for Windows trade review.
- Open `Rolimons Ecosystem\dist\RolimonsApp.exe` for Windows ads and alerts.
- Add Catalog from the [Chrome Web Store](https://chromewebstore.google.com/detail/limdex-catalog/bhdhbhoeibkjhcajcpanjknkigcnkhmd) or [Firefox Add-ons](https://addons.mozilla.org/firefox/addon/limdex-catalog/) and reload the catalog. Disable any old unpacked Catalog copy first. Copy and Download work without desktop apps.


Keep the desktop runtime folder `_internal` beside its executable. Startup can contact providers. Start with blank settings and keep services stopped. Check **Settings** before adding account details. Back up the installation’s `data` folder privately with the app closed.

## Source checkouts

Build Windows apps on x64 using a separate checkout per architecture. Choose `--arch x64` for a 64-bit build or `--arch x86` for a 32-bit build in both environment setup and release preparation. Market x86 has an additional curl build step in its README. Install WebView2 Evergreen and the matching Visual C++ v14 runtime even if another architecture is already installed.

With repository access, clone the components you need. The optional native helpers rely on these sibling names. Catalog from the Chrome Web Store does not need a sibling folder.

```powershell
git clone https://github.com/limdexapp/limdex-market.git "Rolimons Ecosystem"
git clone https://github.com/limdexapp/limdex-trades.git "Trade Bot Ecosystem"
git clone https://github.com/limdexapp/limdex-catalog.git "Rolimons Extension"
```

In the project folder, compare `git rev-parse HEAD` with the [listed revision](../site/releases.json). To build that revision from a newer checkout, run `git switch --detach COMMIT` with its full ID. Follow the component README for setup and tests. Use separate Python 3.12 environments.

## Discord alerts

1. In **Settings**, open **Discord notifications** in Market or **Discord** in Trades. If a channel is already connected, go to step 3.
2. Choose **Connect Discord**. Authorize a private channel where you can manage webhooks. This becomes the default for both apps under your Windows account.
3. Select **Send test alert** once and check the channel for the message.

Market’s **Add channel** lets you split alerts under **Channel assignments**. Starred choices follow the default. Trades has one channel picker for all updates. Pick a saved channel or **Connect another channel…** for Trades alone. Changes apply immediately. Discord Sender is separate.

**Manage → Disconnect** removes the channel from both apps on this PC. To revoke access, delete the webhook in Discord’s server integrations. See [where connections are stored](architecture.md).

## Optional helpers

Adurite Deals and Adurite Helper require age 18 or older. In Market, select the puzzle piece beside Settings or open **Settings → Extensions**. Choose **Set up** for any extension you want. Keep Chrome open and allow about a minute for **Connected**. If you see **Not detected**, check that the latest extension is enabled at `chrome://extensions`. Market checks for a [local signal](architecture.md) from each extension independently.

- [Catalog](https://github.com/limdexapp/limdex-catalog) for [Chrome](https://chromewebstore.google.com/detail/limdex-catalog/bhdhbhoeibkjhcajcpanjknkigcnkhmd) and [Firefox](https://addons.mozilla.org/firefox/addon/limdex-catalog/) exports IDs and filters to Market and Trades through the optional **Catalog Setup** connector. Choose **Export to Limdex** in Catalog, then choose **Import from Catalog** in **Adurite Deals → Catalog** (Market) or your Upgrade/Downgrade list (Trades).
- [Adurite Helper](https://github.com/limdexapp/limdex-market/tree/main/adurite-extension) on [Chrome](https://chromewebstore.google.com/detail/cekgmmnjfapmjopggmpbcemlembcljjm) and [Firefox](https://addons.mozilla.org/firefox/addon/limdex-adurite-helper/) highlights matching listings from new Market alerts while connected. For plain Adurite links, clear **Use Adurite Helper when connected** and save.
- [Credential Sync](https://limdex.app/downloads#credential-sync) is a standalone Windows package that starts with every service off. Detection never enables syncing or grants site access. Review the Windows host and file locations before opting in. See the [Credential Sync guide](https://limdex.app/docs-credential-sync) for DPAPI storage and setup details.

[Build the local guides](../site/README.md) for permissions, updates, troubleshooting and removal.
