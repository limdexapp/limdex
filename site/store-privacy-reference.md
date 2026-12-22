# Limdex Catalog privacy notice

Effective December 21, 2026

This notice covers Limdex Catalog 1.4.0 and 1.3.1 for Chrome and Firefox. The Limdex maintainer in North Carolina, USA, provides it free for people aged 13 and older.

## What the extension reads

Filtering is off by default. Open Limdex Catalog and choose `Allow filtering` to start or `Not now` to stay off. Until you allow filtering, the extension checks only that choice in local browser storage. It reads no catalog data or other settings. It has no access in private or incognito windows.

After you allow filtering, reload any open catalog tabs. The extension reads item IDs, statistics and filter settings on Rolimon’s catalog to show matches and hide excluded items. The popup uses the active tab’s numeric ID to request matching IDs for export. When you open Drop Detection settings, it also requests item IDs, names and acronyms from that tab for local search. Only the IDs you select are saved as Drop Detection exclusions.

In Catalog 1.4, you can also enable `Use matches on Deals and profiles` in Settings. This saves matching IDs in Rolimon’s site storage and compares them with listings and inventory shown on those pages. Reload the catalog and affected tabs after changing this option.

To stop, choose `Turn off filtering` in Settings (or `Turn off` in 1.3.1) and reload all open catalog tabs, Deals and player profiles. This leaves saved data in place.

## What stays on your device

The only required browser API permission is `storage`. Local extension storage holds your choices, popup theme, separator and custom separator text, plus Drop Detection thresholds and exception lists. The page can see the filtering results.

The extension uses Rolimon’s site storage for the Drop Detection switch, other filters, saved setups and excluded item IDs. Scripts on Rolimon’s can read and change this data and the page controls. Keep personal details out of setup names.

Copy writes the preview to your clipboard. Download saves it as a text file. These actions happen only when you choose them. Your operating system and other software may sync clipboard contents or files according to your settings.

Catalog 1.4 on Windows offers an optional local connection to Limdex Market. Firefox needs Market 0.2.5 or later. Chrome needs Market 0.2.4 or later. Choosing `Connect to Market` requests the `nativeMessaging` permission so your browser can start a local connector and check its version. This check sends no item IDs or filters. Firefox also requests optional consent for website content and website activity. These categories cover the IDs and filters you choose to send to the local app. Filtering, Copy and Download work without the connection.

Only `Send to Market` shares matching item IDs and filter settings with Market on this computer. These can include numeric limits, filter switches, hidden IDs and enabled Drop Detection rules and exclusions. Review them in Market before loading. Sending does not start monitoring or place orders. Version 1.3.1 has no desktop connection or filtering on Deals and profiles.

## Sharing and retention

The store editions send no catalog data to the maintainer or analytics services. They do not read your login cookies, require a Limdex account, sell data or use advertising trackers. Rolimon’s handles your visits and the requests its website makes under its [own policies](https://www.rolimons.com/termsandprivacy).

In the Catalog popup, open Settings and choose `Disconnect Market` to revoke the browser permissions, including optional data consent on Firefox. Remove the connector for your browser in Market under `Settings` → `Extensions` → `Catalog`. Previously sent data stays in Market until replaced or deleted. Remove Market’s saved data separately if needed.

Delete individual setups in `Configs`. Uninstall the extension to remove its local settings. Prerelease builds may have left copies of thresholds and exception lists in Rolimon’s site storage.

To remove those copies and the remaining site settings, close Rolimon’s tabs and clear site data for www.rolimons.com in your browser. This may sign you out and remove other site preferences. Delete saved exports and clear clipboard history separately if needed.

Limdex Catalog’s use of information received from Google APIs adheres to the [Chrome Web Store User Data Policy](https://developer.chrome.com/docs/webstore/program-policies/user-data-faq), including the [Limited Use requirements](https://developer.chrome.com/docs/webstore/program-policies/limited-use).

## Contact

Email [privacy@limdex.app](mailto:privacy@limdex.app) for questions or privacy requests. Please leave out passwords, cookies, account details, raw logs and private lists. Cloudflare Email Routing forwards support and privacy messages to Gmail. The maintainer reads and stores your address and message in Gmail and sends replies through Resend. The maintainer keeps correspondence as needed to respond, follow up and meet legal obligations. Providers may retain logs or copies under their own policies. The maintainer has no remote access to your settings or exports.

For installation help, email [support@limdex.app](mailto:support@limdex.app). If you’re 13–17, a parent or legal guardian must review and accept the [terms](https://limdex.app/docs-terms.html#part-1) with you before use. See [extension permissions](https://limdex.app/docs-privacy.html#part-1) for more detail.
