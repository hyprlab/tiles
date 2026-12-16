# Installing

Tiles ships as a Docker image,
[`hyprlab/tiles`](https://hub.docker.com/r/hyprlab/tiles). Configuring it once
it runs is in [DOCUMENTATION.md](DOCUMENTATION.md), and running it from source
in [Running from source](DOCUMENTATION.md#running-from-source).

**Contents**

- [Requirements](#requirements)
- [Install with Docker Compose](#install-with-docker-compose)
- [The setup wizard](#the-setup-wizard)
- [Updating](#updating)

## Requirements

- Docker with Docker Compose v2, on Linux. `compose.yaml` runs Tiles on the host's
  network so it can find the devices on it; on Docker Desktop, map a port instead
  (the comment in `compose.yaml` shows how).
- To edit an existing Homepage, one on the same host. You don't need to know where
  its config directory is; the setup wizard works that out. Without Homepage, the
  wizard starts a new `services.yaml` for you.
- Internet access in the browser for icon search and previews. Editing and
  saving work offline.

## Install with Docker Compose

```bash
git clone https://github.com/hyprlab/tiles.git
cd tiles
cp .env.example .env
```

The repository's `compose.yaml` pulls `hyprlab/tiles:latest`. Point
`.env` at your host paths:

```ini
HOST_CONFIG_DIR=/path/to/homepage/config   # folder containing services.yaml
HOST_ICONS_DIR=/path/to/homepage/icons     # shared custom-icons folder
HOST_PORT=5005                             # Tiles listens here: http://<host>:5005
```

Only `HOST_CONFIG_DIR` has to be right, and a parent of your config directory
works as well as the directory itself. If you don't know the path, start it
anyway: the wizard asks Docker and prints the exact path and compose line to
add. `HOMEPAGE_CONTAINER` is detected during setup. Every other setting is in
[Configuration](DOCUMENTATION.md#configuration).

To use custom icon uploads, mount the same icons folder into Homepage too
([Custom icon uploads](DOCUMENTATION.md#custom-icon-uploads)).

```bash
docker compose up -d
```

## The setup wizard

Open `http://<host>:5005`. The first visit runs a setup wizard:

1. **Create your account:** username and password (8 characters or more). This
   is the only account.
2. **Find your dashboard:** the files it found, each with why it turned up, its
   path on the host, and whether it's writable. The likeliest one is selected.
3. **Ready:** confirms the files it will write to, so a bad mount shows up here
   rather than on your first change.

How the wizard finds the file is in
[Finding your `services.yaml`](DOCUMENTATION.md#finding-your-servicesyaml).

## Updating

```bash
docker compose pull && docker compose up -d
```

To pin a version, set `IMAGE=hyprlab/tiles:2.0.0` in `.env`. Existing
installs keep their settings; the wizard only runs when there's no account yet.

Since 2.8.0, the repository's `compose.yaml` runs Tiles on the host's network, so
it can find the devices on it. Tiles still listens on `HOST_PORT`. If you run the
repository's `compose.yaml`, `git pull` before updating to take that on. A compose
file of your own keeps working as it is; to take it on, remove its `ports:`, and
add `network_mode: host` and `PORT=${HOST_PORT:-5005}` under `environment:`. On the
host's network, a firewall on the host such as ufw applies to Tiles' port, as it
doesn't to a port Docker maps.

Coming from Homepage GUI, the container has a new name: see
[Coming from Homepage GUI](DOCUMENTATION.md#coming-from-homepage-gui).
