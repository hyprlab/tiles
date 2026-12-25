# Documentation

Configuring and running Tiles. Installing is in
[INSTALLING.md](INSTALLING.md).

## Finding your `services.yaml`

The wizard's **Connect to Homepage** step answers "which file am I editing?"
for you, so a new install doesn't hinge on getting a path right in `.env`
first. It looks in two places:

1. **Every folder mounted into the container.** Each one is walked for a
   `services.yaml`, and a match is ranked higher when Homepage's other config
   files (`settings.yaml`, `widgets.yaml`, `bookmarks.yaml`, ...) sit beside
   it. Mount your config directory anywhere you like; the scan finds it.
2. **Docker, if its socket is mounted.** The Engine API says which container
   is Homepage and which *host* directory it has bound to `/app/config`.
   Cross-referenced with the host directories bound into this container, that
   pins down the file exactly, and names your Homepage container for the
   **Restart Homepage** button at the same time.

Each candidate is listed with why it turned up, its path on the host, and
whether this container can write to it. Pick one, or type a path yourself. If
Homepage's config directory isn't shared with this container yet, the wizard
says so and prints the compose line to add:

```
Homepage's config lives at /srv/homepage/config on the host, but that folder
isn't mounted into this container yet.

  volumes:
    - /srv/homepage/config:/config
```

Put that path in `HOST_CONFIG_DIR`, run `docker compose up -d` again, and
press **Look again** in the wizard.

Your choice is saved in `DATA_DIR/settings.json` and takes precedence over
`SERVICES_PATH` and `HOMEPAGE_CONFIG_DIR`, so it survives container recreates
without an `.env` edit. To change it later, or if the file moves, press **Change**
beside it in Settings > Homepage, which reopens the same picker.

`bookmarks.yaml` is the one beside `services.yaml` unless you choose another:
press **Change** beside it in the same place. Homepage only reads the
`bookmarks.yaml` in its config folder, beside `services.yaml`, so choose another
only when that same file is mounted into this container somewhere else. Picking
the one beside `services.yaml` again lets it follow that file once more.

The scan only sees what's mounted into the container; it can't read the rest
of your host. That's the point of the Docker lookup: it can name a path the
container can't open, so you know what to mount.

## Configuration

These are set in `compose.yaml`'s `environment:` (container side) and `.env`
(host side). Verify the resolved config with `docker compose config`.

**Container environment variables**

| Variable | Default | What it does |
| --- | --- | --- |
| `HOMEPAGE_CONFIG_DIR` | `/config` | Directory (inside the container) holding `services.yaml` |
| `SERVICES_PATH` | `$HOMEPAGE_CONFIG_DIR/services.yaml` | Starting point for the file path; a file chosen in the app wins over it |
| `BOOKMARKS_PATH` | beside `services.yaml` | Where `bookmarks.yaml` is read and written, unless one is chosen in the app; otherwise it follows the `services.yaml` in use |
| `BACKUP_DIR` | beside `services.yaml` | Where backups are written; set it to pin them to one folder |
| `KEEP_BACKUPS` | `0` | The most backups to keep of each file (`0` is no limit) |
| `KEEP_BACKUP_DAYS` | `14` | Purge backups older than this many days (`0` keeps them forever) |
| `ICONS_DIR` | `/icons` | Where uploaded icons are stored (shared with Homepage) |
| `HOMEPAGE_CONTAINER` | `homepage` | Container restarted to load new icons (detected during setup) |
| `DOCKER_SOCK` | `/var/run/docker.sock` | Docker socket used for detection and the restart |
| `SOURCE_URL` | this repository | Source link shown in the app, and where it looks for releases if it's on GitHub; set it to your fork if you modify it |
| `PORT` | `5000` | Port Tiles listens on; `compose.yaml` sets it to `HOST_PORT` |
| `DATA_DIR` | `$HOMEPAGE_CONFIG_DIR/.tiles` | Holds the account database, session key, `settings.json`, and `dynamic.json` with what was found on your machines, and their icons |
| `SECRET_KEY` | generated in `DATA_DIR` | Session signing key |
| `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` | empty (off) | Cloudflare Turnstile on the sign-in; see [Turnstile](#cloudflare-turnstile) |
| `DATABASE_URL` | `sqlite:///$DATA_DIR/tiles.db` | Account database location |
| `ICON_CACHE_DIR` | `$DATA_DIR/icon-cache` | Disk cache for Iconify icons, search results and the dashboard-icons index |
| `ICON_CACHE_MAX` | `20000` | Cached icon bodies kept before the oldest are pruned (about 400 bytes each) |
| `CONNECTOR_IMAGE` | `hyprlab/tiles:latest` | The image named in the command for [the connector](#the-connector); set it if you run your own build |

**`.env` (host side, used by compose)**

| Variable | Example | What it does |
| --- | --- | --- |
| `HOST_CONFIG_DIR` | `/srv/homepage/config` | Host path mounted to `/config`; the wizard can tell you this one |
| `HOST_ICONS_DIR` | `/srv/homepage/icons` | Host path mounted to `/icons` |
| `HOST_PORT` | `5005` | Port Tiles listens on, on the host's network |
| `HOMEPAGE_CONTAINER` | `homepage` | Passed through for the restart |
| `IMAGE` | `hyprlab/tiles:2.0.0` | Pin an image tag |
| `TURNSTILE_SITE_KEY`, `TURNSTILE_SECRET_KEY` | `0x4AAA...` | Cloudflare Turnstile on the sign-in |
| `SECRET_KEY` | `a1b2c3...` | Pin the session signing key |

The container runs as `root` (`user: "0:0"`) so it can write a typically
root-owned `services.yaml`. Change `user:` if your config files are owned by a
different UID and GID.

## The sign-in

Tiles edits the file your dashboard runs on, so it has a sign-in. There
is one account, created by the setup wizard, and no registration page. Every
page and every `/api/*` route needs a session. Sign out from the button at
the foot of the sidebar.

### Your account

Click your name at the foot of the sidebar, or open Settings > Account, to
change your name, username, email or password. You can sign in with either
the username or the email. A new password signs you out in every other
browser; the one you changed it in stays signed in.

The account database and the session signing key sit in `DATA_DIR`, which
defaults to `.tiles/` inside the config directory you already mount, so
they survive container recreates with no extra volume. To keep them out of
your Homepage config, point `DATA_DIR` at a named volume:

```yaml
    environment:
      - DATA_DIR=/data
    volumes:
      - tiles-data:/data
```

### Cloudflare Turnstile

If Tiles is reachable from the internet, you can put a Turnstile challenge on
the sign-in. Create a widget under Cloudflare dashboard > Turnstile, then put
the pair in `.env`:

```env
TURNSTILE_SITE_KEY=0x4AAAAAAA...
TURNSTILE_SECRET_KEY=0x4AAAAAAA...
```

The challenge is verified against Cloudflare before the password is checked.
Leave either value empty and the challenge is skipped. If Cloudflare can't be
reached, the sign-in fails rather than letting people through.

### Forgot the password

There's no reset link. Delete the account database and the next start runs the
setup wizard again:

```bash
docker compose down
sudo rm /path/to/homepage/config/.tiles/tiles.db
docker compose up -d
```

Your `services.yaml`, backups and uploaded icons are untouched.

### The session

- The session cookie is `HttpOnly` and `SameSite=Lax`, signed with
  `SECRET_KEY`, so sign-ins survive restarts.
- Browsers share cookies between the ports of one address, so the sign-in
  cookies are named after `SECRET_KEY` (`tiles_session_` and a short hash).
  Other apps at `192.168.1.10:<port>`, or a second Tiles, don't sign this one
  out. A sign-in made by 2.21.2 or older, under other names, is moved to these.
- **Keep me signed in** issues a long-lived remember cookie; without it the
  session ends with the browser.
- Writes (`POST`, `PUT`, `PATCH`, `DELETE`) carry a per-session CSRF token: a
  hidden `_csrf` field in forms, or an `X-CSRF` header from the editor's API
  calls. To script against the API, read the token from the
  `<meta name="csrf">` tag on any page and send it in that header with the same
  cookie jar.
- `/api/health` answers without a session for container health checks, and
  reports nothing beyond `{"ok": true}` until you sign in.
- Beyond your LAN, put Tiles behind HTTPS: over plain HTTP the session cookie
  travels in the clear.

## Using the app

- **Services and Bookmarks** are the two files, at the top of the sidebar. Below
  them are the sections (or categories) of the one you're looking at.
- **Edit:** click a service. It opens in a panel beside the list, and changes
  show as you type.
- **Add:** the **Add** button puts one in the section you're looking at; the `+`
  by a section's name puts it there. As you type its name, matching app logos
  are offered.
- **Order:** each section is a column, and reads from the top down as it does on
  the dashboard. If your `settings.yaml` has a `layout`, Homepage takes the order
  and shape of the sections from there instead.
- **Move:** drag a service to a new place, or onto a section in the sidebar. The
  panel's **Section** field does the same, and so does **Move to** in the menu a right
  click on it opens.
- **Several at once:** `Ctrl/Cmd`+click services one after another, `Shift`+click to
  take all between, or press **Select several** in the bar (under `...` in a narrow
  window) and then click them. Drag one of them to move them all. The bar at the foot
  of the page has **Move to** and **Delete**; `Esc` ends it.
- **Between services and bookmarks:** drag a service onto **Bookmarks** in the sidebar,
  and it goes to the category named like its section, which is made if there is none.
  To choose the category, rest on **Bookmarks** until its categories are listed below,
  and drop it on one. The same goes for a bookmark dragged onto **Services**, for
  several selected together, and for **Move to**. Every setting goes along, including
  those the other kind has no use for, such as a site monitor, so it can go back as it
  was. A change in the panel that wasn't saved goes along too, and is saved with it.
  Three things stay where they are, and a message says so: a service without an
  address, which a bookmark needs; a service with a widget, since Homepage hides a
  widget's keys and passwords from the browser only for services; and a group inside
  a group, or anything else written in a way only its own file can have.
- **Sections:** type over a name to rename it, drag one by its heading or in the
  sidebar to put them in order, and use the `...` menu to sort or delete one.
- **A whole section between services and bookmarks:** drag it by its heading, or in the
  sidebar, onto **Bookmarks**, or choose **Move to Bookmarks** in its `...` menu. It
  becomes the last category there, or joins the one of the same name. Dragged by its
  heading, it can also rest on **Bookmarks** until the categories are listed, to be
  dropped into one of those. What can't be a bookmark stays, and so does the section
  then. A category goes to **Services** the same way.
- **Find:** press `/` and type part of a name, address or description.
- **Undo:** everything, deleting included, with the arrow at the top or
  `Ctrl/Cmd+Z`.
- **Saving:** what you change in the panel shows as you type, and is written when
  you press **Save** at the foot of the panel (or `Ctrl/Cmd+S`); **Discard** puts it
  back. Everything else saves itself a moment later: dragging, sorting, deleting,
  duplicating and undoing. Orange squares mark what isn't saved yet, and the bar says
  **Not saved** if the panel was left with changes in it. Click that to go back.
- **Service status chips:** three checks, each turned on or off by itself, and each
  explained when the pointer rests on it.
  - **Container state**, for an entry Tiles matched to a container: whether the
    dashboard shows if it is running. Only Tiles shows it, not Homepage. An entry
    matched to a device has no switch of its own: its **Ping** falls back on
    whether Tiles sees the device (below). Whether you are told about either is
    **Notifications**, beside **Follow it when it moves**. While Follow is on,
    Notifications is on and greyed out: Tiles tells you each time it changes the
    entry. Turn Follow off to change it. Follow is greyed out itself until
    **Update matched services automatically** is on in Settings > Notifications.
  - **Ping** shows its field filled in with an IP address when one is known: the
    address's own, or that of the device or machine Tiles found the service on. A
    host name works too, but pings whatever it stands for, often a proxy in front
    of the service. For an entry matched to a device, a ping that gets no answer, as
    some devices never give, falls back on whether Tiles sees the device on your
    network: the chip says **Online** or **Down** instead of the ping's own Down.
    Tiles knows the device by its MAC address, not its IP address, so that stays
    right when the router gives it a new address (see [Devices on your
    network](#devices-on-your-network) for how often it is checked). Homepage shows
    only the ping.
  - **Site monitor** shows its field filled in with the service's address, and asks
    it for a page, through any proxy in front of it. It is `siteMonitor` in the file.
    For an entry that isn't matched to anything Tiles found, the site monitor is how
    Tiles watches it, and **Notifications**, under **Not matched to anything Tiles
    found**, is whether you are told when it hasn't answered for days.

  Ping and the site monitor are Homepage's own checks: either field can be changed,
  and turning one off takes it out of the file.
- **Widgets and other settings:** at the foot of the panel, as YAML.
- **The whole file as YAML:** the `<>` button in the bar opens it in a panel on the
  right, as a save would write it. Type in it and press **Apply** (or
  `Ctrl/Cmd+Enter`): it becomes one edit, undone with Undo and saved a moment later
  like any other. YAML that can't be read says which line, and changes nothing;
  **Discard** puts back what the file has. Drag its left edge to make it wider; this
  browser keeps the width, and a double click on the edge puts it back.
- **Settings**, at the foot of the sidebar: which files are edited, restarting
  Homepage, backups, light or dark, the keyboard shortcuts, and checking for
  updates. GitHub is asked only when you press the button.

The dashboard has a section of its own, below.

If something else changes a file while you have it open, the page loads the new
version when you come back to it. If you change something before that, it asks whose
version to use. Yours is then behind Undo, or theirs in Backups.

## The dashboard

Open it at the top of the sidebar, or with **Dashboard Mode** at the top right;
**Edit Mode** beside it goes back to editing, as tiles or as a list, whichever
Settings > Appearance > **Edit mode layout** says. The address `/?view=dashboard` opens it
directly, and the app opens on it again if it was the last thing you looked at.
To have the app always open on one view, on every device, choose it at Settings >
Appearance > **Default view after login**: the dashboard, or the editor as tiles or as a list. A
link that names a view still opens that view.

- **Services or bookmarks:** the control in the bar, beside the two modes, switches
  between them, as does the key `B`. The dashboard opens on the one it showed last in this browser, and
  **Edit Mode** opens the file of the one you're looking at. With no bookmarks, or
  no services, the control isn't there.
- **Find:** press `/` and type. It looks through services and bookmarks alike. `Enter` opens the first match. With a search
  engine chosen in Settings > Dashboard, `Enter` searches the web when nothing
  matches.
- **Two addresses:** a service whose site monitor looks at another place than its own
  address, such as a domain where the address is an IP address, has two ways in. Point
  at it and it parts in two: its address on the left, the site monitor's on the right,
  one over the other where the service is narrow. On a phone, the first tap parts it and
  the next one chooses. With the keyboard, `Enter` opens the address, and `Tab` then
  `Enter` the site monitor's. A site monitor on another page of the same place, such as
  `/health`, changes nothing.
- **Edit:** point at a service or bookmark and click the pencil in its corner, or
  press `E` when it has the focus. The panel opens beside the dashboard, which shows
  the change as you make it, until you press **Save** in the panel. To add and arrange things, go to
  Services or Bookmarks. What is in a group inside a group has no pencil: it can only be
  edited in the file.
- **Full screen:** the button at the top right, under **More** on a phone, or `F`. After three seconds
  without the mouse or the keyboard, the bar and the pointer go away.
- **Service status:** a chip for each check a service has: the state of its
  container first, then Site monitor, with Ping always at the far right.
  Each is green or red by its own answer: a container says **Running** or
  **Container down**, a ping how fast or **Down**, or for a device that doesn't
  answer it, **Online** or **Down** by whether Tiles sees it,
  and a site monitor **Site up** or **Site down**. Settings > Dashboard > Service
  status turns **Site up** off, leaving a site monitor's chip only for when the site
  is down. With Peek turned off, resting the
  pointer on a chip says which check it is and what it answered. A service with any check down
  counts as down.
- **What is down:** the count is at the top. Press it to see only those, and again
  for everything.
- **Peek:** rest the pointer on a service or bookmark, or move to it with the
  keyboard, and a card beside it shows its address, then the container or device
  Tiles matched it to, a line each: **Container** and **Host**, or **Device** and
  **Network**, then **IP and port** when an IP address is known, and **Status**. Then each check with its answer, in the order of the
  chips: `siteMonitor`, `container` and `ping`. The card opens to the right, or to
  the left by the edge of the window, and under or over it on a phone. It stays
  while the pointer is on it, and its **Refresh status** button checks that service
  again at once: the container is asked of its machine, and a device is looked for
  on its network, which takes some seconds. Turn Peek off in Settings > Dashboard.
- **Refresh all:** the refresh button in the bar asks every check at once, and every
  machine for its containers and its network, rather than waiting for the next
  round (every 30 seconds for checks, every minute for containers).
- **Up to date:** come back to the dashboard from another tab, window or app and it
  asks again at once: every check, the files, the server's figures and every machine
  for its containers. Each check's answer shows as it comes in, so one that answers
  at once isn't held up by one that never does. Back within five seconds, what it
  had stands.
- **Sidebar:** it slides out of the way, and the button at the top left brings it
  back. To keep it, turn on Settings > Dashboard > **Always show the sidebar**.
  That choice is kept in your browser.
- **On a wall:** tick **Remember me** when you sign in there. The dashboard
  follows changes to the files by itself.

What stands at the top is chosen in Settings > Dashboard: the title, how many
services are down, the time, the server's CPU, memory and disk, and the weather.

### How it looks

The palette button at the top right opens **Customize** beside the dashboard.
Everything changes as you touch it, and is kept for everyone who opens this
dashboard. The sidebar, the windows and the editor keep the app's own look.

- **Start from** one of six looks, then change what you like. **Undo** in the
  message brings the last one back, and **Reset** returns to how Homepage's files
  say it should look.
- **Layout:** services as a list, as cards or as tiles; sections side by side; the
  size of everything; whether a service shows its response time, words, a dot or
  nothing.
- **Surfaces:** a card around each section, opacity, blur, shadows, corners and
  outlines. Transparency shows best over a background.
- **Colors:** one of Homepage's 22, or your own for the page, the text, the accent,
  the cards and the sections. The text turns light or dark to suit the page.
- **Background:** plain, a glow in the accent color, or a picture by its address or
  from your computer (8 MB at most, kept in `DATA_DIR`). A picture can be blurred,
  dimmed or drained of color, and blurred again behind the cards.
- **Your own CSS** applies to the dashboard alone. The parts carry Homepage's class
  names, such as `.service-card`, `.service-name` and `.services-group`, and a
  service's `id`.

### Homepage's files

What it takes from them, which it only reads:

| File | What is used |
| --- | --- |
| `services.yaml` | Everything the editor shows, groups inside groups, `target`, and the checks `ping`, `siteMonitor`, and `container` with `server` |
| `bookmarks.yaml` | All of it |
| `settings.yaml` | `title`, `target`, and from `layout` the order of the groups, `style: row`, `columns`, `header`, `icon` and `iconsOnly` |
| `settings.yaml`, for the looks | `theme`, `color`, `background` with its filters, `cardBlur`, `cardStyle`, `headerStyle`, `statusStyle`, `bookmarksStyle`, `font`, `fullWidth`, `useEqualHeights`, `maxGroupColumns`, `fiveColumns` |
| `custom.css` | All of it, on the dashboard only. Rules for parts this app doesn't have do nothing |
| `widgets.yaml` | `resources` (CPU, memory, disks), `datetime`, `search`, and the place in `openmeteo`, `openweathermap` or `weatherapi` |
| `docker.yaml` | Where the containers are, by `socket` or `host` |

What you choose in the app is kept there and wins over those files. A picture at
`/images/...` is inside Homepage's container, so upload it here instead. The weather comes from Open-Meteo, whichever service `widgets.yaml` names.

Not shown: the `widget` of a single service (Plex's streams, Pi-hole's counts and
so on), container statistics, Kubernetes and Proxmox, services found through
Docker labels, tabs, collapsing sections, and `custom.js`. Those settings stay in
your files untouched.

**Without Homepage:** nothing here needs it. Leave `HOST_CONFIG_DIR` at its
default, let the setup wizard start a new `services.yaml`, and add your services.
The dashboard is behind the same sign-in as the editor.

## Your machines and network

Tiles can ask Docker on each of your machines what is running, and look around
their networks for routers, access points, NAS, printers and the like. What it
finds is offered for `services.yaml`, and never put there by itself: you choose
what goes in, and in which section. An entry made from something found then
follows it when it moves, once you agree to each change or let it update
automatically, and the dashboard shows whether it is running. Once it is in
`services.yaml`, its notification is cleared.

### Connecting your machines

Settings > Machines lists the machines Tiles asks, with **Remove** beside each.
The machine Tiles is on is asked through the Docker socket that `compose.yaml`
already mounts: give the address its apps are opened at from your other computers
and press **Add this machine**. With `network_mode: host`, as `compose.yaml` runs it,
Tiles fills in the machine's own IP address; otherwise it can't tell that from inside
its container, and fills in the one in your browser. A name that leads to a proxy
won't open its apps by their ports: **Open its apps at**, under a machine added at a
name, changes it to the IP address. Every other machine runs [the connector](#the-connector): **Add a
machine** gives you the command, with a token made for that machine, and then asks
for its address. **Find devices** on a machine has it look around its network
too: see [Devices on your network](#devices-on-your-network).

### Adding what was found

The server button in the bar, in Edit Mode on services, opens **Found services**
on the right of your sections, where the panel a service is edited in opens too: the two take turns. The containers on your machines, and the devices
on their networks, that no entry is yet, under the machine they are on or the
network they were found on, such as `10.0.1.0/24`. The bell beside it opens [Notifications](#notifications), which has a
**Found services** button too.

Drag something from the panel into a section, where you want it among the entries
there, or onto a section's name in the sidebar to add it at the end. Or click it
and choose the section. The entry gets the name, address and icon that were found,
and a device its IP address as **Ping**, so Homepage shows whether it answers. It
is saved like any other edit and undone with **Undo**, and once it is saved it is
kept up to date with what was found (see [Keeping an entry up to
date](#keeping-an-entry-up-to-date)).

When what was found is a service you already have, click it or right-click it and
choose **Match to a service**. Every service is listed: those that are nothing found
yet, the most like it first, then those already matched, with a green check and what
they are matched to. The one you pick is that container or device from then
on, instead of what it was, as with [Match to a service](#notifications) in Notifications. No entry is added to
`services.yaml`, and **Remove match** in that service's panel takes it back. If the
service has [another address](#when-the-address-is-another), Tiles asks whether to
update it.

**Hidden** has the databases and other services that only serve the rest; drag
one into a section to add it all the same. **Ignore it**, on something you never
want, takes it out of the list and keeps it out of Notifications; it waits under
**Ignored**, where a click offers it again and a right-click can match it. Rest the pointer on anything to see
everything known about it.

In the panel beside the page, an entry that is a container or device says what
it is, the IP address and port it answers at (a container's machine with the port
it publishes), and how it is doing, with **Follow it when it moves** (see [Keeping an
entry up to date](#keeping-an-entry-up-to-date)), and
**Notifications**. With Notifications off, [Notifications](#notifications) says
nothing about that container or device, and what waits about it is taken away. It
stays on while Follow it when it moves is on, since Tiles tells you each time it
changes the entry; turning it off then offers to turn off both. **Change match…**
matches it to something else, and **Remove match** to nothing; both ask first. A match
that was removed isn't made again by itself, only by you. An entry that is nothing found has
**Match to…** there instead, once a machine is connected.

A service you are adding has **Match to…** too, before it is saved. Picking
something found fills in the name, address and icon you left empty, and shows
Follow it when it moves and Notifications to set beforehand. They take effect
when you save it; until then, **Remove match** takes the match back.

### Which entry is which

An entry in `services.yaml` is taken to be one of the containers by the
`container` it names, by its address (a published port on that container's
machine), or by its name, unless its address is plainly another machine's. It is
taken to be a device as described under [Devices on your
network](#devices-on-your-network). Once paired, they stay paired when either
moves, until you say otherwise. Two entries of the same name are told apart by their
addresses, so either can be moved in the file. When an entry isn't paired by itself, **Match
to…** lists everything found, each with what tells it from another of the same name (a device's IP and MAC address, a container's image and address), narrowed as you type; the one
you pick is that entry, kept up to date from then on. What is matched already has a green
check and the entry it is matched to: picking it moves the match, and that entry is left
unmatched. A match that changes is asked about first, with what each entry is matched to
now and would be, and **Cancel** leaves everything as it was. **Change match…** opens the same list for an entry that is matched; its choices
for Follow it when it moves and Notifications stay as they were. Which entry is which is kept in `DATA_DIR`, not in
`services.yaml`.

### When the address is another

When you match a service to something found, in any of these places, Tiles compares
the service's address and **Ping** with where that was found. If either is somewhere
else, the menu asks before anything is matched. It lists everything that would change,
as it is and as it would be; for a service you are still adding, that includes what
it left empty. Then choose:

- **Match and update the address** changes them in `services.yaml`. The path stays as
  it is, and for a device so does the port. **Undo** takes it back. A service with
  changes you haven't saved yet gets the new address with them, and waits for **Save**.
- **Match and leave the address** matches the service and keeps its address and ping.
  This is the one for a service behind a proxy, such as `https://plex.example.com`.
- **Cancel match** matches nothing and changes nothing, as closing the menu does. The
  arrow at the top goes back to the list, to pick another.

The name of the machine or device instead of its IP address, and another port the same
container publishes, count as the same address. When the match itself changes, from
something else or from another service, both are asked at once. An address with a Homepage variable in
it, such as `{{HOMEPAGE_VAR_NAS}}`, isn't compared.

### Keeping an entry up to date

When a container moves to another port, or a device to another address, an entry
with **Follow it when it moves** on follows it in `services.yaml` at once, and Notifications says so, with
**Put it back**. One that isn't waits in Notifications for you to update it or leave
it. **Update matched services automatically**, in Settings > Notifications, is off
until you turn it on: while it is off, no entry is changed by itself, every move
waits in Notifications for you, and **Follow it when it moves** is off and greyed
out in every service's panel. Turned on, each entry's own switch decides again. Only what the entry had from it changes: an address behind a proxy, such as
`https://plex.example.com`, stays as it is, and so does an icon you chose. A
device is followed by its address in numbers only, keeping the port and path the
entry has, and so is its **Ping**. A device entry with neither an address nor a
ping is given its IP address to ping.

### The connector

A small program for the machines Tiles isn't on. It runs from the same image as
Tiles, on Linux with Docker or Podman's Docker-compatible socket, TrueNAS SCALE
24.10 and later included:

```sh
docker rm -f tiles-connector 2>/dev/null
docker run -d --name tiles-connector --restart unless-stopped \
  --pull always --network host \
  -v /var/run/docker.sock:/var/run/docker.sock:ro \
  -e TILES_TOKEN=the-token-from-settings \
  -e TILES_CONNECTOR_PORT=5599 \
  -e TILES_DISCOVER=1 \
  hyprlab/tiles:latest python -m dynamic.connector
```

The first line takes away a connector that is there already, so the command can be
run again, with a new token, on a machine that has one. `--pull always` fetches the image even when the machine has an older one, which may
be from before the connector existed and would not start. Settings > Machines also gives this
as Compose YAML. On TrueNAS SCALE, paste that at Apps >
Discover Apps > **Install via YAML**.

It answers three questions and takes no commands: whether it is there, what
containers the machine has, and what one of them looks like (whether a port shows
a page, and its icon). With `TILES_DISCOVER=1` it answers two more: what devices
are on its network, and whether the devices that are your services still answer.
It only ever reads from Docker. Of each container it passes
on the name, the image, the state, the published ports and a short list of labels;
never the environment, the command line or any other label, since those can hold
passwords. Nothing is answered without the token, which only Tiles has.

| Variable | Default | What it does |
| --- | --- | --- |
| `TILES_TOKEN` | none | The token from Settings > Machines. The connector doesn't start without one |
| `TILES_CONNECTOR_PORT` | `5599` | The port it listens on. If something on the machine has that port, type another beside the address in Settings > Machines, and the command there is written with it |
| `TILES_DISCOVER` | off | `1` lets it look around its network for devices, when Tiles asks. The command in Settings has it unless you untick **Also find the devices on its network** |
| `DOCKER_SOCK` | `/var/run/docker.sock` | The Docker socket it reads |
| `TILES_CONNECTOR_TLS` | on | `0` has it speak plain HTTP, for a proxy in front of it with a certificate of its own. Give Settings > Machines that proxy's whole `https://` address |

`--network host` lets it reach each app the way your browser does, to find its
icon. Without it, publish the port (`-p 5599:5599`); apps published only to
`127.0.0.1` then can't be looked at. Update it when you update Tiles: the two say
which version they are, and Tiles tells you when they differ.

#### Encryption

The connector speaks HTTPS, with a certificate it makes from its token. Tiles has
the same token, so it knows which certificate to expect and talks to nothing
else: what the connector says, and the token itself, never cross the network in
the clear, and no other machine can pass itself off as that connector. A connector
showing another certificate is told nothing and shows as having a different token.
The certificate needs no domain name or authority, and stays the same when the
connector is started again with the same token.

A machine added before connectors spoke HTTPS is asked over HTTPS first, and as
before only if its connector is older; Settings > Machines then marks it **Not
encrypted**. Run the command from **Add a machine** on it and connect it again: the
same machine is kept, with its new token, over HTTPS. Typing a whole `http://`
address asks over plain HTTP, and a whole `https://` address is taken to be a proxy
whose certificate an authority vouches for.

### What is worked out for each container

- **Its name:** the label `tiles.name` or `homepage.name`, else the name of a known
  app (about 230 are recognized by their image), else the container's own name.
- **Its address:** the label `tiles.href` or `homepage.href`, else the host in a
  Traefik or Caddy label, else the machine's address and the published port that
  shows a page.
- **Its icon:** the label `tiles.icon` or `homepage.icon`, else the logo by its name
  in Dashboard Icons, else the icon its own page names. Adding an app to a section with
  the last of these copies that icon to your [uploads](#custom-icon-uploads), so
  `services.yaml` can name it; Homepage shows it after a restart. It stays there if you
  undo the addition, and is used again if you add the app again.
- **Whether it is hidden:** apps with no page, and those that only serve the others
  (databases, proxies, build tools), wait under **Hidden**. The label `tiles.hide`
  says otherwise, either way.

### Devices on your network

A machine with **Find devices** on looks around its network every ten minutes,
for what would otherwise be added to Homepage by hand: the router, access points,
switches, servers, NAS, printers and cameras, and, if you want them, phones,
computers, TVs and speakers. It looks the way a quiet tool does:

- It reads the machine's neighbor table (who it has spoken with lately) and its
  router, and asks over mDNS (Bonjour) and SSDP (UPnP) who is there. Devices answer
  with the services they offer, their names and their models.
- It knocks on a few ports on each device found: those an admin page is usually on
  (80, 443, 8080, 8443, 5000, 5001, 8006, 9090, 8123), RTSP (554) and SSH (22). It
  reads the title of a page that answers. Nothing else is sent, and no range of
  addresses is swept, so a device that has spoken with nobody may not be found.

From that, each device gets a name (what it calls itself, else its name in your
DNS), a logo when its maker is known, and its admin page. It is listed under the
network it was found on, such as `10.0.1.0/24`; a connector from before 2.8.0 doesn't
say which, and its devices are under "Your network". A device is either part
of the network (routers, access points, servers, NAS, printers, cameras) or
something people use (phones, computers, TVs, speakers). **Show**, in Found
services, lists one kind at a time: **Containers**,
**Network Infrastructure** or **End points**, or **All** of them. It shows once a
machine has **Find devices** on. A new end point is listed there but never put in
Notifications. The button beside the panel's title asks every machine now, and has those
with **Find devices** on look around their networks at once rather than within
ten minutes; it turns until they have answered. A device that is one of your machines isn't offered.

Between those looks, each device that is one of your services is checked every
minute, so what its Ping falls back on is current: Tiles takes the address the last look
found it at by its MAC address, and tries the ports that look found open on it,
or else port 80, where even a refused connection means something is there, and
then a ping. No other device and no other port is asked. A device that answered
in the last day and stops answering shows as offline at once. One that never
answers these checks, as some phones and smart-home devices don't, is judged by
the looks alone. The devices a connector found are checked by that connector; one
from before 2.12.0 can't be asked, and its devices are judged by the looks until it
is updated.

An entry is taken to be a device by what the two share, the strongest first:

- its address is the device's, by number or host name, at the port of the
  device's own page. An app at the same address on another port, such as ntopng
  on the router, is not the device;
- its name is what the device calls itself or its name in your DNS. What follows
  "on", "at" or "@" says where something runs, so "Portainer on Saginaw" is not
  Saginaw;
- with no address, a word of its name that no other entry and no other device
  has, such as "AirPort" in "AirPort Extreme";
- its icon names the device's maker or product.

A device not seen for a week is forgotten.

Looking around needs the machine's own network: a connector has it, with
`--network host`. Tiles has it with `network_mode: host`, as `compose.yaml` runs
it. An older compose file maps a port with `ports:` instead: remove that, and add
`network_mode: host` and `PORT=${HOST_PORT:-5005}`. Without it, **Find devices** on this machine says it can't see the network, and a
connector on a machine on that network finds the same devices.

### Notifications

The bell in the bar, with a dot on it while something waits for you. It opens a
panel on the right, in Dashboard Mode or Edit Mode, which takes turns there with
Found services, Customize and the panel a service is edited in. Nothing is taken
out of `services.yaml` without you:

| What happened | What it does | What you can do |
| --- | --- | --- |
| A container or device is found that isn't in `services.yaml` | Waits | Add it to a section, which opens it in the panel, match it to a service, or ignore it |
| An entry that follows what it is moved, with Update matched services automatically on | Changes the entry | Put it back |
| Any other entry moved, with its Notifications on | Waits | Update the entry or leave it |
| An entry's container is gone for 10 minutes, with its Notifications on | Marks it down on the dashboard | Remove the entry or keep it |
| An entry's container has been stopped for 7 days, with its Notifications on | Leaves it as it is | Remove the entry or keep it |
| An entry's device hasn't been seen for 24 hours, with its Notifications on | Leaves it as it is | Remove the entry or keep it |
| An entry's site monitor hasn't answered for 3 days, with its Notifications on | Leaves it as it is | Remove the entry or keep it |
| A machine stops answering | Shows its containers as they last were | Check its connector |

What was there the first time a machine was asked, or first looked around, is
where things start, not news: it is in Found services, not Notifications. A container
that is no entry and goes away is let go without a word. Something you keep isn't
asked about again until it has come back and gone again, and what sorts itself
out, such as a container that comes back, is cleared without you. So is something
found once it is in `services.yaml`, however it got there: put in a section, matched
to a service or added by hand. Changes made here to `services.yaml` are backed up
like any other save, and the page takes the new version.

The × on any notification dismisses it, and never changes `services.yaml`: one that
is still waiting is first left as it is, as **Keep it** or **Leave it** would, and
something found stays in Found services. **Clear all**, beside **Done**, takes away
everything that was seen to.

**Match to a service**, on something found, is for an entry that is already in
`services.yaml` but wasn't paired with it: pick the entry from the services that
are nothing found yet. The notification says what was found: its container, image
and address, or a device's addresses. Under each service is its section, address,
ping, container and site monitor, and those most like what was found come first:
the same container, the same address and port, the same host, a name in common, or
part of the container's name in the service's address. Typing narrows the list by
any of it. From then on the entry is that container or device, and follows it when
it moves, as one matched in its panel does. If its address is another, Tiles asks
[whether to update it](#when-the-address-is-another). Either way, the notification is
cleared once the entry is in `services.yaml`.

A notification about an entry that is still in `services.yaml` has **Go to tile**,
waiting or done. It scrolls to the tile and lights it for a moment, on the
dashboard or in Edit Mode, and Notifications stays open for the next one. One about
a machine has **Go to machine**, which opens Settings > Machines.

Settings > Notifications has the times in that table, and **Update matched services
automatically** (see [Keeping an entry up to date](#keeping-an-entry-up-to-date)). An entry that is no
container or device is watched only by its **Site monitor**: visited every five
minutes, and asked about once it hasn't answered for that long. On the dashboard
a site monitor that answers says **Site up**; how fast is in Peek. Two switches, both off until you turn them on, send each
new notification somewhere else too; turned off, each keeps what was filled in for
the next time.

- **Send notifications to another app:** posted to a web address, as JSON for
  Discord, Slack, Gotify or a webhook of your own, or as text for ntfy.
- **Email notifications:** through your own mail server. Give its name, port and
  security (STARTTLS, usually port 587, SSL/TLS, usually 465, or none), a user name
  and password if it asks for one, the address to send from and the addresses to
  send to. **Send a test email** sends one at once and says what went wrong if it
  didn't arrive. The password is kept in `DATA_DIR` with the other choices and is
  never sent back to the page.

## Punchdown

[Punchdown](https://github.com/hyprlab/punchdown) documents hardware and software. Connected to
Tiles, it matches its records to your services, or makes records of them, and keeps both up to
date when one changes.

1. In **Settings > Punchdown**, press **Make a connection link** and copy it. It is shown once:
   Tiles keeps only a hash of the token in it. A new link ends the one before it.
2. In Punchdown, paste it in **Settings > Tiles**. The rest is set there.

Punchdown asks Tiles for changes, so only Punchdown has to reach Tiles. If the address in the link
isn't one it can reach, correct it before you connect.

It is told each service's name, group, address, description and icon, and of the container or
device it is: its name, image, IP address and MAC address, and its machine's name and address. It
is never told a widget's settings, or anything in `bookmarks.yaml`.

With **Let Punchdown change services here** on, it can change a service's name, address,
description, icon and IP address, and take one out. A new IP address is written wherever the
service has the old one: `href`, `ping`, `siteMonitor` and its widgets' `url`. Each change is
backed up like any other, and refused if the service was changed in Tiles in the meantime. A
service in a group inside another group is read and never changed.

Someone who has the link can do the same, so keep it private. Over `http://` it can be read on the
network: use an `https://` address in the link if Tiles is behind a proxy that has one.

| Request | Does |
| --- | --- |
| `POST /api/connect/v1/hello` | Says which version this is and whether it may change services |
| `GET /api/connect/v1/services` | Every service. With the `ETag` of the last answer, a 304 when nothing changed |
| `POST /api/connect/v1/services/<id>` | Changes one: `{"changes": {...}, "was": {...}}` |
| `DELETE /api/connect/v1/services/<id>` | Takes one out |

Each request carries the token from the link: `Authorization: Bearer tiles_...`.

## Custom icon uploads

Homepage serves local icons from `/app/public/icons`, referenced as
`/icons/<file>`. For uploads to appear in Homepage, the same host folder must
be mounted into both containers. Add this volume to your Homepage
`compose.yaml` and recreate Homepage once:

```yaml
services:
  homepage:
    volumes:
      - /path/to/homepage/config:/app/config
      - /path/to/homepage/icons:/app/public/icons   # matches HOST_ICONS_DIR
```

The icon chooser takes PNG and SVG files, from its **Upload** button or dropped
anywhere on the results, and keeps them under **Your uploads**. A search of
**Everywhere** lists them first. Homepage only
reads `public/icons` at startup, so a new upload needs a Homepage restart. A tile
at the foot of the sidebar offers one for as long as there are icons waiting for
it, and goes away once Homepage has restarted, from here or any other way. You
can also restart it in Settings > Homepage.

The Docker socket mount does two jobs: it lets the app restart Homepage, and
it lets the setup wizard identify your Homepage container and its config
directory. Without it everything else still works, but you restart Homepage
yourself and the wizard can only search the folders you've mounted.

## Coming from Homepage GUI

Tiles is the same app under a new name, and your account, settings and backups
stay where they are: `.homepage-gui/` and `.homepage-gui-backups/` go on being
used wherever they exist. Only new installs get `.tiles/` and `.tiles-backups/`.

If you cloned the repository, the container has a new name too, so take the old
one away as you update, or it keeps the port:

```bash
git pull
docker compose pull && docker compose up -d --remove-orphans
```

If you wrote your own compose file, change the image to `hyprlab/tiles`. Nothing
else in it has to change.

## Backups

Before a round of changes is written, and before a restore, a timestamped copy goes
to a `.tiles-backups/` folder beside your `services.yaml` (Homepage ignores
dot-folders). Set `BACKUP_DIR` to pin them to one place; otherwise they follow
the file if you change it.

A round ends after a minute without a change, and one that goes on is backed up every
ten minutes. A file that something else wrote is always backed up before it is
replaced. Writing the file leaves out comments added by hand, except Homepage's own at
the top; the page says so when that happens.

Backups are kept for 14 days from when they were made, then purged by themselves, every
hour and whether or not anyone opens the app. `KEEP_BACKUP_DAYS` changes that, and
`KEEP_BACKUPS` can limit how many there are as well.

`services.yaml` and `bookmarks.yaml` backups share that folder but are named
`services-<timestamp>.yaml` and `bookmarks-<timestamp>.yaml`, so the two never
mix: Settings > Backups lists, compares, downloads and restores each file's own, and
`KEEP_BACKUPS`/`KEEP_BACKUP_DAYS` are enforced separately for each.

## How icons render

Icon previews and search use the Iconify API and jsDelivr, the same CDNs
Homepage uses, so the browser you edit from needs internet access for them.
Editing and saving work offline.

## Limitations

- Comments in `services.yaml` and `bookmarks.yaml`, other than the standard
  header, are not kept: the file is regenerated from the parsed structure.
  The previous version is always backed up first.
- Group-level settings (a section or category whose value is a mapping rather
  than a list of entries) are shown read-only and kept verbatim. So is a
  bookmark category with entries the editor can't read.

## Running from source

Build and run the image locally with `docker compose up -d --build`, or
`tools/redeploy.sh`, which also waits for the app to answer.

To run Flask directly:

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
HOMEPAGE_CONFIG_DIR=/path/to/homepage/config \
ICONS_DIR=/path/to/homepage/icons \
DATA_DIR=./devdata \
.venv/bin/python app.py            # http://localhost:5000
```

The first run opens the setup wizard. `DATA_DIR` keeps the development account
out of your real config directory; delete it to start over.

**Stack:** Flask, Flask-Login, SQLAlchemy, PyYAML and gunicorn on the server;
plain JavaScript modules in the browser, with SortableJS, js-yaml and
[Inter](https://rsms.me/inter/) bundled. There is no build step, and the only database
is a single-table SQLite file holding the admin account.
