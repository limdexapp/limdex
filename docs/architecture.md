# Limdex architecture

The two desktop applications are separate local processes. Limdex Trades owns
proposal generation, review and sending. Limdex Market owns posting, listing
alerts, marketplace monitoring and Discord scheduling. Each has its own
configuration and local runtime data.

Limdex Catalog filters items in the browser and stages exports to
Limdex Market through native messaging. The separate Credential Sync
extension helps maintain local authentication configuration.

Keep component folders as `Rolimons Ecosystem`, `Trade Bot Ecosystem` and
`Rolimons Extension` when using sibling/native-host discovery. The GitHub
repository slugs can differ from those local directory names.

Technical details and validation limits live in the component repositories.
