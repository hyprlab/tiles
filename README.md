<p align="center">
  <img src="assets/icon-512.png" width="120" alt="Tiles logo">
</p>

<h1 align="center">Tiles</h1>

<p align="center">
  A self-hosted dashboard for your services and bookmarks, and a drag-and-drop editor for them.
</p>

<p align="center">
  <a href="https://hyprlab.co">Website</a> ·
  <a href="docs/FEATURES.md">Features</a> ·
  <a href="docs/DOCUMENTATION.md">Documentation</a> ·
  <a href="https://github.com/hyprlab/tiles/releases">Releases</a> ·
  <a href="https://hub.docker.com/r/hyprlab/tiles">Docker Hub</a>
  <br>
  <img alt="License: AGPL-3.0" src="https://img.shields.io/badge/license-AGPL--3.0-blue">
</p>

<p align="center">
  <img src="assets/dashboard.png" width="900" alt="The Tiles dashboard, with services as cards">
</p>

---

Tiles edits the `services.yaml` and `bookmarks.yaml` that
[Homepage](https://gethomepage.dev) reads, in the browser on any device on your
LAN, and shows them as a dashboard of its own. Use it to edit the Homepage you
have, or on its own in Homepage's place. It runs in one container, behind a
sign-in you set up on first start. Tiles was called Homepage GUI until version 2
([coming from Homepage GUI](docs/DOCUMENTATION.md#coming-from-homepage-gui)).

## Features

- A dashboard of your services and bookmarks, each checked by `ping`,
  `siteMonitor` or `container`, with the count of what is down at the top.
  Peek: rest the pointer on one to see its address and every check with its answer.
- The server's CPU, memory and disk, the time and the weather on the dashboard,
  each of which can be turned off.
- Customize the dashboard while you look at it: a list, cards or tiles, 22
  colors or your own, transparency, blur, a picture behind it, fonts and your
  own CSS, starting from one of six looks.
- Homepage's theme, color, background and layout from `settings.yaml`, and your
  `custom.css`, are brought along.
- Finds the containers on your machines and the devices on your network, for you
  to drag into `services.yaml`, then follows those entries when they move, once
  you agree to each change or let them update automatically, and shows whether
  each is running. Nothing is added or removed by itself.
- Other machines run a small read-only connector, on Linux or TrueNAS SCALE.
- An editor laid out like your dashboard, with drag and drop for services and
  whole sections, and bookmarks edited with the same tools.
- Ping and Site monitor are switches in a service's panel, filled in for you.
  Widgets, `server`, `container` and any other keys a service has are kept, and
  edited as YAML.
- Icon search across Dashboard Icons, Material Design Icons, Font Awesome and
  200,000 more, or upload your own.
- Every write is validated, atomic and backed up first. Backups are kept for 14
  days and can be compared or restored from the app.
- One admin account, with optional Cloudflare Turnstile on the sign-in.

**[All features →](docs/FEATURES.md)**

## Installing

Tiles needs Docker with Docker Compose v2. Clone the repository and copy the
environment template:

```bash
git clone https://github.com/hyprlab/tiles.git
cd tiles
cp .env.example .env
```

In `.env`, set `HOST_CONFIG_DIR` to the folder that holds your Homepage
`services.yaml`. If you don't know the path, start it anyway: the setup wizard
asks Docker and prints the exact path and compose line to add.

```bash
docker compose up -d
```

Open `http://<host>:5005`. A setup wizard creates your account and finds your
`services.yaml`; without Homepage, it starts a new one.

The requirements, the other `.env` settings, the wizard and updating are in
[docs/INSTALLING.md](docs/INSTALLING.md). To run it from source, see
[Running from source](docs/DOCUMENTATION.md#running-from-source).

## Documentation

| | |
| --- | --- |
| [Features](docs/FEATURES.md) | The full feature list |
| [Documentation](docs/DOCUMENTATION.md) | Finding `services.yaml`, configuration, the sign-in, the dashboards, the connector, icons, backups, running from source |
| [Installing](docs/INSTALLING.md) | Requirements, installing, the setup wizard and updating |
| [Design](docs/DESIGN.md) | The interface: its rules, colors, stylesheets and modules |
| [Contributing](docs/CONTRIBUTING.md) · [Releasing](docs/RELEASING.md) | How to contribute, and how a release is made |
| [Credits](docs/CREDITS.md) | Who contributed what, and the third-party work bundled |
| [Changelog](CHANGELOG.md) | What changed in each release |

## Privacy

Tiles keeps its account, settings and backups on your server, beside your
Homepage config or in `DATA_DIR`, and sends no telemetry or analytics. It asks
other services only for what you use: Iconify and jsDelivr for icons,
Open-Meteo for the weather, Cloudflare when Turnstile is on, GitHub when you
check for updates, and an AI model only if you choose one.

## AI notice

Tiles is built by a human maintainer who uses generative AI as a development
tool. The maintainer decides what gets built, reviews the results, tests every
release and signs off on everything that ships. The app itself contains no AI
and makes no requests to AI services.

Bug reports and pull requests are welcome whether or not AI tools were
involved, and everything merged is reviewed by a person.

## Contributing

Tiles is maintained by Hyprlab with the help of the open source community. Bug
reports, feature requests, design feedback and code are all welcome, and a
clear bug report is often as useful as a patch. Everyone whose work is in the
app is named in [CREDITS.md](docs/CREDITS.md).
**[How to contribute →](docs/CONTRIBUTING.md)**

## Contact & support

- Website: [hyprlab.co](https://hyprlab.co)
- Issues: [github.com/hyprlab/tiles/issues](https://github.com/hyprlab/tiles/issues)
- Email: [hyprlab@proton.me](mailto:hyprlab@proton.me)
- [Buy me a coffee](https://buymeacoffee.com/hyprlab)

## License

Tiles is free software, licensed under the **GNU Affero General Public License
v3.0** ([AGPL-3.0](LICENSE)); the font and libraries it bundles are listed in
[docs/CREDITS.md](docs/CREDITS.md#third-party-work). Because it is served over
a network, AGPL section 13 asks that a modified version offer its source to its
users: point `SOURCE_URL` at your fork.

© 2026 Hyprlab
