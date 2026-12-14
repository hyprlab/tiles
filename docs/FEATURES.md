# Features

Everything Tiles does. The [README](../README.md) has the short version, and
[DOCUMENTATION.md](DOCUMENTATION.md) covers setting things up.

**Contents**

- [What it does](#what-it-does)
- [The dashboard](#the-dashboard)
- [The Dynamic Dashboard](#the-dynamic-dashboard)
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

- **Up or down at a glance:** services are checked by `ping`, `siteMonitor` or
  `container`. The count of what is down is at the top; press it to see only those.
- **The server and the day:** CPU, memory, disk, the time and the weather, each of
  which can be turned off.
- **Customize it while you look at it:** a list, cards or tiles, a card around each
  section, 22 colors or your own, transparency, blur, shadows, a picture behind it,
  fonts and your own CSS. Start from one of six looks.
- **Brings Homepage's looks along:** the theme, color, background, layout and more
  from `settings.yaml`, and your `custom.css`.
- **Edit from where you are:** point at a service and click the pencil. Adding and
  arranging is done in the editor.
- **Full screen,** with the sidebar out of the way.

## The Dynamic Dashboard

- **Fills itself:** every minute Tiles asks Docker on each of your machines what is
  running, and shows it with what is in your files, with a name, an address and an
  icon worked out for each app.
- **Any number of machines:** the one Tiles is on is asked directly. Each other one
  runs a small read-only connector, on Linux or TrueNAS SCALE.
- **Sorted for you:** by type or by machine, beside sections you fill yourself or
  import from Homepage. Looks and customizations are the dashboard's own.
- **An AI model, if you choose one:** off until you pick a model you run or a
  hosted one with your own API key. It is asked only about the apps nothing else
  could tell the type of
  ([what is sent](DOCUMENTATION.md#what-is-worked-out-for-each-app)).
- **Nothing goes without asking:** what is missing, stopped or no longer answering
  waits under Changes until you remove it or keep it.

[How it works, and the connector](DOCUMENTATION.md#the-dynamic-dashboard).

## The editor

<p align="center">
  <img src="../assets/screenshot.png" width="900" alt="Editing a service">
</p>

- **Laid out like your dashboard:** each section a column, in the order Homepage
  shows it. Or as a list, in light or dark, on a computer or a phone.
- **Edit in place:** click a service and change it in a panel beside the list.
  Widgets, `server`, `container` and any other keys are kept, and edited as YAML.
- **Drag and drop** services within a section, between sections, or onto a section
  in the sidebar. Drag whole sections by their headings.
- **Save what you edit, the rest saves itself:** a service's changes wait for Save in
  its panel; dragging, deleting and undoing are written at once.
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
- **Sign-in** with one admin account and optional Cloudflare Turnstile.
