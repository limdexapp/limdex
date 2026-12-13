# Ecosystem architecture

The two desktop applications are separate local processes. Trade Bot owns
proposal generation, review and sending. Rolimons App owns posting, listing
alerts, marketplace monitoring and Discord scheduling. Each has its own
configuration and local runtime data.

The catalog extension filters items in the browser and stages exports to
Rolimons App through native messaging. Trade Bot's separate credential-sync
extension helps maintain local authentication configuration.

Keep component folders as `Rolimons Ecosystem`, `Trade Bot Ecosystem` and
`Rolimons Extension` when using sibling/native-host discovery. The GitHub
repository slugs can differ from those local directory names.

Technical details and validation limits live in the component repositories.
