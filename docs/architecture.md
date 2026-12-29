# Limdex architecture

The two desktop applications are separate local processes. Limdex Trades owns
proposal generation, review and sending. Limdex Market owns posting, listing
alerts, marketplace monitoring and Discord scheduling. Each has its own
configuration and local runtime data.

Trades listens on `127.0.0.1:5000` and Market on `127.0.0.1:5100`. During
[Discord setup](setup.md#discord-alerts), one app at a time uses a temporary
callback on `127.0.0.1:51743`. It requests `webhook.incoming`, discards the
OAuth tokens and stores channel credentials and assignments in
`%LOCALAPPDATA%\Limdex\Discord\connections.dpapi`. Windows protects this
file for the current user. Other programs running as that user can read it.
The first shared connection supersedes the advanced bot settings. Older
tokens can remain in each app’s configuration.

Catalog for Chrome and Firefox filters the catalog and reuses matching IDs on
Deals (`Catalog Filters`) and player profiles (`Catalog Limiteds`). Using the
optional per-user **Catalog Setup** native-messaging connector, it can export
IDs and filter settings to both Market and Trades on Windows. Exporting runs
only when the user chooses **Export to Limdex**, and loading staged items is a
separate action inside the desktop app.

Adurite Helper and Credential Sync each use Chrome’s `alarms`
permission to send a local signal to Market at `127.0.0.1:5100` about once a
minute. The signal identifies the extension without including sessions,
browser history or item data. Market stores the time of each extension’s
last signal in memory. Each connection expires after 135 seconds without
a signal. The website never scans for extensions.

Adurite Helper uses a link fragment from a new
alert to locate a listing while connected. Credential Sync has its own
native host, per-service permissions and explicit controls. Detection alone
cannot verify a native host installation or enable sync.

Keep component folders as `Rolimons Ecosystem`, `Trade Bot Ecosystem` and
`Rolimons Extension` when using sibling/native-host discovery. The GitHub
repository slugs can differ from those local directory names.

Technical details and validation limits live in the component repositories.
