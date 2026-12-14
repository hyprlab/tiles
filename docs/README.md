# Documentation

The README is the front door. Everything else lives here, and every file in
this directory is listed below; `tools/check-docs.py` fails if one is not.

| File | What is in it |
| --- | --- |
| [DOCUMENTATION.md](DOCUMENTATION.md) | Finding `services.yaml`, configuration, the sign-in, the dashboards, the connector, icons, backups, running from source |
| [FEATURES.md](FEATURES.md) | The full feature list |
| [INSTALLING.md](INSTALLING.md) | Requirements, installing, the setup wizard and updating |
| [DESIGN.md](DESIGN.md) | The interface: its rules, colors, stylesheets and modules |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Commits, prose style, code, credit, issue replies |
| [RELEASING.md](RELEASING.md) | SemVer, when releases happen, and the ship procedure |
| [SECURITY.md](SECURITY.md) | How to report a security problem privately |
| [CREDITS.md](CREDITS.md) | Who contributed what |

## Where a new piece of documentation goes

| What you have | Where it goes |
| --- | --- |
| A feature worth pitching | [FEATURES.md](FEATURES.md); the README's feature list only if it displaces a bullet already there |
| A requirement, an install step or updating | [INSTALLING.md](INSTALLING.md) |
| How to set something up or run it | [DOCUMENTATION.md](DOCUMENTATION.md) |
| A rule, color or part of the interface | [DESIGN.md](DESIGN.md) |
| A convention for anyone editing the repository | [CONTRIBUTING.md](CONTRIBUTING.md) |
| A change to how releases are made | [RELEASING.md](RELEASING.md) |
| Credit for somebody's work | `data/CONTRIBUTORS` for the name, [CREDITS.md](CREDITS.md) for the work |
| What changed in a release | [CHANGELOG.md](../CHANGELOG.md) |
| Artwork for the README or the docs | `assets/`, never `docs/`, which holds Markdown only |

A new `docs/*.md` must be added to the first table and linked from somewhere
it will be found.
