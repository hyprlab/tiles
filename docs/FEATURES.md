# Features

Everything Tiles does. The [README](../README.md) has the short version, and
[DOCUMENTATION.md](DOCUMENTATION.md) covers setting things up.

**Contents**

- [What it does](#what-it-does)
- [The dashboard](#the-dashboard)
- [Your machines and network](#your-machines-and-network)
- [The editor](#the-editor)

## What it does

Homepage's `services.yaml` and `bookmarks.yaml` are hand-edited YAML: lists of
sections or categories, each with entries that carry fields like `icon`,
`href`, `description` and, for services, `ping` and widgets. Tiles edits both
files in the browser, on any device on your LAN, and writes back to the same
files Homepage reads as you go, with the version before kept in a backup. Homepage
reloads them by itself, so changes appear at once.

Tiles also shows those files as a dashboard of its own, and can keep a second one
up to date by itself from what is running on your machines. It doesn't have everything
Homepage has: live widgets on a single service, such as Plex's streams, are the
main thing missing ([what is and isn't shown](DOCUMENTATION.md#homepages-files)).

## The dashboard

<p align="center">
  <img src="../assets/dashboard-glass.jpg" width="900" alt="Customizing the dashboard, with the Glass look">
</p>

- **Service status at a glance:** a chip for each check on a service: the state of
  the container or device Tiles found it to be, its `ping`, `siteMonitor` and
  `container`, each saying which it is: Running or Container down, Online or Device
  offline, how fast a ping answered or Down, Site up or Site down. The count of what is down is at
  the top; press it to see only those. Come back to the dashboard and it asks
  everything again at once, each answer showing as it comes in.
- **Peek:** rest the pointer on a service or bookmark and a card beside it shows its
  address and every check with its answer, the container or device it is, and its
  widget. It opens to the right, or to the left by the edge of the window, and can
  be turned off in Settings > Dashboard. Its refresh button checks the service again
  at once; the one in the bar checks everything.
- **Services and bookmarks, a page each:** a control in the bar switches between them,
  and finding looks through both.
- **The server and the day:** CPU, memory, disk, the time and the weather, each of
  which can be turned off.
- **Customize it while you look at it:** a list, cards or tiles, a card around each
  section, 22 colors or your own, transparency, blur, shadows, a picture behind it,
  fonts and your own CSS. Start from one of six looks.
- **Brings Homepage's looks along:** the theme, color, background, layout and more
  from `settings.yaml`, and your `custom.css`.
- **Two addresses:** a service whose site monitor is at another address, such as a
  domain beside an IP address, parts in two under the pointer, a half for each.
- **Edit from where you are:** point at a service and click the pencil. Adding and
  arranging is done in the editor.
- **Full screen,** with the sidebar out of the way.

## Your machines and network

- **Finds what you run:** every minute Tiles asks Docker on each of your machines
  what is running, with a name, an address and an icon worked out for each app.
- **And what is on your network:** routers, access points, NAS, printers and
  cameras, found by listening and knocking lightly, never by sweeping addresses,
  each under the network it was found on, such as `10.0.1.0/24`. Tiles runs on its
  machine's own network, so it finds that network's devices with no connector.
- **Any number of machines:** the one Tiles is on is asked directly. Each other one
  runs a small read-only connector, on Linux or TrueNAS SCALE.
- **You place everything:** what isn't in `services.yaml` is listed beside its
  groups, to drag where you want it. Nothing is added by itself.
- **Follows it when it moves:** an entry made from something found follows it to a
  new port or address, by itself once you turn that on, or when you agree to each
  change. The dashboard shows whether it is running.
- **Notifications for what is new:** what is found later, and what moves, stops,
  goes missing or whose site monitor stops answering, waits there for you. Nothing
  is removed without asking. Each can also go to another app (Discord, Slack,
  Gotify, ntfy or a webhook) or by email through your own mail server.
- **Kept in step with [Punchdown](https://github.com/hyprlab/punchdown):** connect
  the two with one link, and a service's name, address, icon or description changed
  in one is changed in the other.

[How it works, and the connector](DOCUMENTATION.md#your-machines-and-network).

## The editor

<p align="center">
  <img src="../assets/screenshot.png" width="900" alt="Editing a service">
</p>

- **Laid out like your dashboard:** each section a column, in the order Homepage
  shows it. Or as a list, in light or dark, on a computer or a phone.
- **Edit in place:** click a service and change it in a panel beside the list. Drag the
  panel's edge to make it wider; it stays that wide.
  Widgets, `server`, `container` and any other keys are kept, and edited as YAML.
- **Service status chips, filled in:** Container state, Ping and Site monitor are
  switches in the panel, each on or off by itself and explained on hover.
  Ping is filled in with an IP address when one is known, from the address or the
  device or machine the service was found on; Site monitor with its address.
- **Drag and drop** services within a section, between sections, or onto a section
  in the sidebar. Drag whole sections by their headings.
- **Several at once:** select services with `Ctrl`+click or `Shift`+click, then drag,
  move or delete them together.
- **Services to bookmarks and back:** drop one on **Bookmarks** or **Services** in the
  sidebar, and it goes to the other file with all its settings. Whole sections go
  the same way.
- **Save what you edit, the rest saves itself:** a service's changes wait for Save in
  its panel; dragging, deleting and undoing are written at once. **Save all** saves
  every service still waiting.
- **The whole file as YAML,** in a panel beside the page, to read or type in.
- **Bookmarks too,** with the same tools.
- **Icons:** search Dashboard Icons, Material Design Icons, Font Awesome and
  200,000 more at once, color the ones Homepage can recolor, or upload your own.
  Logos that match a service's name are offered as you type it, and a reminder
  restarts Homepage when it has to pick up an upload.
- **Safe writes:** validated, atomic, and backed up first. Backups are kept for 14
  days; compare or restore any of them from the app. A change made to the file
  elsewhere is never overwritten without asking.
- **Finds your config by itself:** setup scans every mounted folder for
  `services.yaml` and asks Docker where Homepage keeps its config.
- **Sign-in** with one admin account, by username or email, and optional Cloudflare
  Turnstile. Settings > Account changes the name, email and password.
