# Report a security concern

Use the repository’s **Security** tab and **Report a vulnerability** if available. Otherwise send a brief, redacted summary to [support@limdex.app](mailto:support@limdex.app) and ask for a private follow-up. For privacy requests, use [privacy@limdex.app](mailto:privacy@limdex.app). Never include secrets in email, issues, discussions or pull requests.

Include the affected version or commit, platform, observed impact and steps using synthetic data. Remove account names, file paths, tokens, private URLs and metadata from images. Never attach settings, session files, raw logs, real trades or recipient lists. If access may have leaked, stop affected services, revoke sessions and rotate the exposed secrets at their providers. Deleting a file leaves earlier copies intact.

## Limdex data boundaries

The static guides use local files for images, search and examples. The site may save the theme in browser storage. External GitHub links leave the site when followed. For an offline review, open the generated pages with external requests blocked.

The static site runs without credentials or a backend. A static host still controls which scripts and files visitors receive. Use [the hosting checklist](site/README.md#static-hosting) to verify HTTPS, response headers and downloads. The Windows architecture selection uses a URL parameter. No form submits guide searches or local settings.

Application startup can contact providers. A dry run does not guarantee network isolation. Check each component’s security policy before using live data. Local settings, logs, backups and optional native helpers can expose sessions. Catalog stages IDs and filters. Standalone [Credential Sync Setup](https://limdex.app/downloads#credential-sync) and both desktop apps protect saved sessions with Windows current-user DPAPI. Older files and backups can be unencrypted. Software running under the same account can still read saved sessions.

The optional [Windows download service](delivery/README.md) requires a new agreement for each download. A temporary first-party cookie binds the form to the browser. Receipts omit browser identifiers. Report unexpected direct Windows links, receipt exposure, reused forms or mismatched package hashes privately. Exclude cookies, request values and acceptance records from reports. If delivery is compromised, switch it off and rotate the signing secret.

## Testing and releases

Use disposable copies with blank settings, mock responses and external traffic blocked from startup. Treat executable files from forks as independent builds. Check the owner and repository against the [project links](README.md). Verify downloaded Windows ZIPs against the full hash on the agreement page or local builds against their matching `.zip.sha256` file and compare the commit in `BUILD.json` with the source revision you built. A matching hash alone cannot identify a publisher.
