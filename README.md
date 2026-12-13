# Trading Ecosystem

Personal desktop tools for Roblox limited-item workflows: trade generation
and review, owned-copy exclusions, preparation/sending, posting, alerts,
marketplace monitoring and catalog filtering.

## Projects

| Project | Purpose | Stack |
|---|---|---|
| [Trade Bot Ecosystem](https://github.com/limdexapp/trade-bot-ecosystem) | Generate, review, stage, prepare and send trade proposals | Python, Flask, pywebview, JavaScript |
| [Rolimons App](https://github.com/limdexapp/rolimons-app) | Posting, alerts, deals and Discord scheduling | Python, Flask, pywebview, JavaScript |
| [Catalog Extension](https://github.com/limdexapp/rolimons-extension) | Custom catalog filters and staged exports | Chrome Manifest V3, JavaScript, Python native host |

## Screenshots

![Trade review using example data](docs/screenshots/trade-review.png)

![Ad poster using example data](docs/screenshots/ad-poster.png)

These are actual UI renders with simulated examples, not live trading
results. See the component galleries for more views and capture provenance.

## Background

The project began as separate personal automation tools to reduce manual
trade inspection and repeated sending. Retained records predate the current
publication repositories. Per-copy protection, an explicit review workflow,
and practical performance/reliability problems shaped the desktop apps.

[Development history](docs/development-history.md)
· [Architecture](docs/architecture.md)
· [Setup](docs/setup.md)
· [Roadmap](docs/roadmap.md)
· [Attribution](docs/attribution.md)

[Validation results](docs/validation.md)

## Status

Development snapshots, private while provenance and live-run validation remain
incomplete. No external software adoption or successful-trade metric is
claimed. Authentication-dependent and long-running workflows still require
real-run validation. Mobile, remote operation and a Rust rewrite are plans,
not completed features.

Each component retains its existing license. This overview does not relicense
third-party code, provider imagery or component assets.
