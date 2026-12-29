# Changelog

All notable changes to **Tiles** are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

The [releases on GitHub](https://github.com/hyprlab/tiles/releases) are shorter versions
of these sections.

## Unreleased

## [2.24.0] - 2026-12-29

### Changed
- Every panel on the right can be dragged wider by its left edge, as the YAML panel could. They share
  one width, which is remembered.

## [2.23.1] - 2026-12-29

### Changed
- Sign out asks first, just above your name in the sidebar.

## [2.23.0] - 2026-12-26

### Added
- A connection to Punchdown, which documents your hardware and software: it matches or imports
  your services and keeps names, addresses, descriptions and icons the same in both. Make the
  link in **Settings > Punchdown**, where you also choose whether it may change services here.

## [2.22.1] - 2026-12-23

### Security
- Updated the cryptography, requests and Flask packages in the image to versions without
  known vulnerabilities. Connectors from earlier versions keep working with this one.

## [2.22.0] - 2026-12-23

### Added
- A service added from **Found services** or Notifications keeps the icon shown there when it
  is the app's own favicon. Tiles copies it to your uploaded icons, and Homepage shows it after
  a restart.
- Searching every icon finds your uploads too, listed first.

### Fixed
- Updating from 2.21.2 or older no longer signs you out.

## [2.21.3] - 2026-12-23

### Fixed
- Tiles and another app at the same address on a different port no longer sign each other
  out. You sign in to Tiles once more after this update.

## [2.21.2] - 2026-12-23

### Changed
- The action in a message, such as **Undo**, looks like a button. The one that opens
  Notifications says **View**.

## [2.21.1] - 2026-12-23

### Security
- The setup wizard creates only one admin account. Requests sent to a new instance while its
  owner was finishing the wizard could each create another admin, which stayed after the setup.

## [2.21.0] - 2026-12-23

### Added
- Settings > Dashboard > **Service status** can hide **Site up**, so a site monitor's chip
  shows only when the site is down.

## [2.20.0] - 2026-12-22

### Changed
- **It isn't…** in the edit panel is now **Remove match**, and asks before it removes it.

## [2.19.0] - 2026-12-22

### Added
- **Match to…** lists everything found, with a green check on what is matched already and the
  service it is matched to. Picking one of those moves the match to this service. **Match to
  a service**, the other way round, lists every service the same way.
- Changing a match is asked about first, with what each service is matched to now and would
  be. If the address would change too, it is the same question.
- **Change match…** in the edit panel, on a service that is matched already.

### Changed
- Settings > Machines shows the IP address of the machine Tiles is on, and offers it as the
  address its apps are opened at instead of the name in the browser. If it was added at a
  name, **Open its apps at** changes it.

### Fixed
- When two services have the same name, moving one above the other no longer swaps which
  container or device each is matched to. The container was then missing from **Match to…**.
  Services swapped this way are put right by themselves.
- Services at the IP address of the machine Tiles is on are matched to its containers when
  that machine was added at a name, and the edit panel says their IP address and port.
- A service matched to a device stays matched when that device is connected as a machine.
- The port of a container behind a proxy is shown beside its IP address.

## [2.18.0] - 2026-12-22

### Added
- The edit panel says the IP address and port a matched container or device answers at,
  under its host or network. Peek on the dashboard says it too.

### Changed
- Matching a service by hand says what it is matched to: the container with its IP address
  and port, or the device with its IP address.

## [2.17.0] - 2026-12-22

### Added
- A service whose site monitor is at another address than its own, such as a domain beside
  an IP address, opens at either from the dashboard: point at it and it parts in two, its
  address on the left and the site monitor's on the right. On a phone, tap it first.

## [2.16.1] - 2026-12-19

### Fixed
- The name of a service or bookmark being added is a labeled field like the others in the
  panel. Once saved, it is the panel's title again.

## [2.16.0] - 2026-12-19

### Added
- Matching a service to something found at another address lists what would change, as it
  is and as it would be, and asks in the same menu whether to update the address, leave
  it or cancel the match.

### Fixed
- **Match to…** opens on the first click after typing the address of a service that has no
  name yet.
- The triangle of a menu no longer runs into its rounded corner.
- Two highlighted entries of a menu no longer touch.

## [2.15.0] - 2026-12-19

### Added
- Something in **Found services** can be matched to a service you already have, without
  adding it to a section first: click it or right-click it and choose **Match to a
  service**. Those most like it are listed first.

### Changed
- The menu of something in **Found services** opens beside the panel, not over the list.

### Fixed
- With many sections, the menu in **Found services** no longer cuts off **Ignore it**.
- The triangle of a menu or card points at the middle of what it belongs to. It was a few
  pixels off.

## [2.14.0] - 2026-12-19

### Added
- Several services or bookmarks can be selected and then moved or deleted together:
  Ctrl+click (Cmd on a Mac) one after another, Shift+click to take all between, or press
  **Select several** in the bar. Dragging one of them takes them all, and **Move to** in
  the bar that appears lists every place they can go.
- A service can be made a bookmark and a bookmark a service. Drag it onto **Bookmarks**
  or **Services** in the sidebar, or choose **Move to** in its menu. Every setting goes
  along, so it can go back as it was, and Undo puts both files back. A service with a
  widget or without an address stays, and Tiles says why.
- A whole section can be moved to the bookmarks, and a category to the services: drag it
  by its heading, or in the sidebar, onto **Bookmarks** or **Services**, or choose
  **Move to Bookmarks** in its `...` menu.
- **Services** and **Bookmarks** in the bar over the dashboard switch between the two, as
  does the key `B`. It opens on the one it showed last, **Edit Mode** opens the file
  being looked at, and finding still looks through both. The tiles come in as a gentle
  wave from the top left, unless the system asks for less motion. With only one of them to show,
  there is nothing to switch.
- Keys: `X` selects the one in focus, `Ctrl+A` all that are shown, and `M` lists where
  the one in focus or those selected can be moved.

### Changed
- Bookmarks are no longer below the services on the dashboard, but a page of their own
  there.
- On a phone, **Refresh all**, **Customize** and **Full screen** are under **More** in the
  dashboard's bar.

### Fixed
- The chosen mode in the dashboard's bar takes the color of the dashboard in dark looks,
  where it was a grey that went with none of them.
- In the list layout, what is dragged is a card that holds its icon and words. They
  spilled over the edge of one as wide and as low as the row.

## [2.13.1] - 2026-12-18

### Fixed
- The Ping and Site monitor switches in the edit panel are drawn like every other
  switch, without the border of a text field around them.

## [2.13.0] - 2026-12-18

### Changed
- The accent is a deeper blue (#0B5CFF) in the light theme and a lighter one (#3D7DFF)
  in the dark, in place of the one blue (#1982FF) in both.

## [2.12.0] - 2026-12-17

### Added
- Whether a device that is one of your services is on the network is checked every
  minute, at the address its MAC address was last found at, on a port it has open or by
  ping. A device that never answers those checks is still judged by the look around the
  network every ten minutes. Devices found by a connector need the connector updated.

### Changed
- The accent is now one blue (#1982FF) in both themes, in place of the light
  theme's slate and the dark theme's yellow.
- Device state no longer has a switch or a chip of its own: for a service matched to a
  device, Ping shows how fast the device answers, and when it gets no answer, as some
  devices never give, it says Online or Down by whether Tiles sees the device on the
  network. Container state is unchanged.

### Fixed
- The dot on the menu button, shown while the sidebar is away and Homepage waits to be
  restarted, is the same red as the one on Notifications instead of the accent.

## [2.11.1] - 2026-12-17

### Changed
- The dot on Notifications while something waits is red, the Hyprlab UI kit's color for
  what needs attention, in every view and theme, instead of the accent.

## [2.11.0] - 2026-12-17

### Added
- A service being added can be matched to something found before it is saved, from Match
  to… in its panel: what was left empty is filled in from it, and Follow it when it moves
  and Notifications can be set before saving.

### Fixed
- Something found that was put in a section and renamed before saving is now matched to
  its entry under the new name.

## [2.10.0] - 2026-12-17

### Added
- Update matched services automatically, in Settings > Notifications. While it is off,
  services.yaml is never changed by itself: each move of a matched container or device
  waits in Notifications to be updated or left, and Follow it when it moves is off and
  greyed out in every service's panel.

### Changed
- Tiles takes its look from the Hyprlab UI kit, shared with the other Hyprlab apps: a
  slate accent in the light theme and yellow in the dark in place of blue, a wider sidebar
  with the account in a card at its foot, field labels and fields as in the other apps,
  the settings window, dialogs and messages of the kit, and sign-in and setup pages to
  match. What isn't saved yet is marked in orange instead of yellow, so it never looks
  like the dark theme's accent. The dashboard's own looks are unchanged, though with no
  accent of its own chosen it now takes the new one.
- Cards with status chips have less room over and under what is in them: a chip's height
  and a pixel, instead of 5px more each way.
- Update matched services automatically is off at first, so entries that followed their
  container or device by themselves now ask first. Turn it on to have them follow again.

### Fixed
- Something found that is now in services.yaml, put in a section, matched to a service or
  added by hand, is cleared from Notifications instead of staying under Done as Placed. Those
  already there are cleared at the next look. One that went away says Gone, not Placed.

## [2.9.0] - 2026-12-17

### Added
- Go to tile, on a notification about an entry still in services.yaml: it scrolls to the
  tile and lights it for a moment, on the dashboard or in Edit Mode, and Notifications stays
  open. A notification about a machine has Go to machine, which opens Settings > Machines.
- Match to a service, on something found in Notifications: pick the entry it is from the
  services that are nothing found yet, and the entry follows it from then on. The notification
  says what was found (container, image, address), and the list each service's address, ping,
  container and site monitor, the likeliest first.
- A refresh button in Peek checks that service again at once: its ping, site monitor and
  container, and the container or device it is matched to. Another in the bar on the
  dashboard checks everything again, machines and networks included.
- Container state (or Device state), a switch in Service status chips for an entry matched to a
  container or device: whether the dashboard shows if it is running, or on the network.
- Notifications, a switch beside Follow it when it moves: whether Notifications tells you
  when the entry's container stops or goes missing, its device isn't seen, or either moves.
  Turning it off also takes away what waits about it. Turning on Follow it when it moves
  turns it on and greys it out, since Tiles tells you each time it changes the entry; it
  can be changed again once Follow is off. An entry that isn't matched to anything has it
  too once it has a site monitor: whether you are told when that hasn't answered for days.
- Notifications tells you when an entry's device hasn't been seen on the network for 24
  hours, as it does for a container that is gone. The hours are in Settings > Notifications.
- Resting the pointer on Container state, Ping, Site monitor, Follow it when it moves or
  Notifications in a service's panel says what each does.

### Changed
- Reworded tooltips in a service's panel (Follow it when it moves, Notifications, Ping,
  Site monitor and the state switches), the Save changes button, and a few hints in
  Settings and the setup page.
- Notifications shows each one as a card. Add to a group and Match to a service open their
  list beside the notification, which is lit while the list is open, with a field over it
  to find a section or a service. A notification about something found says only that it
  isn't in services.yaml; its buttons say what can be done. The field over a long list, as
  in Match in a service's panel, is a field of its own, with only the list scrolling.
- The dashboard asks everything again the moment it comes back into view from another tab,
  window or app, as Homepage does: every check, the files, the server's figures and the
  machines' containers. Each check's answer shows as it comes in, there and after Refresh
  all, instead of all of them waiting for the slowest.
- The dashboard shows a chip for each check a service has (its container's or device's
  state, Ping and Site monitor), each colored by its own answer, instead of one chip for
  the worst of them. Each says which it is: Running or Container down for a container,
  Online or Device offline for a device, how fast or Down for a ping, Site up or Site down for a site
  monitor.
  The ping's chip is always last, at the far right.
- A device's state says Online instead of On the network.
- The Service status heading in a service's panel is now Service status chips.
- The box in a service's panel for what Tiles found says it a line at a time: Container (or
  Device), Host (or Network) and Status. A container on a machine that doesn't answer says
  Not answering, here and in Peek, instead of No word. Peek says it the same way, in place
  of Found and State, and lists its checks in the order of the chips.
- A chip on the dashboard has no tooltip of its own while Peek is on, so the two don't
  cover each other; Peek says the same and more.
- The pencil on the dashboard is in the lower corner of what is pointed at, so its chips stay
  in view and can be pointed at too. On cards, the name and icon are centered in every card, chips
  or not.
- Peek lines up with the tiles: it covers the next column's tile exactly, or as many small
  tiles as it needs, with its top level with the tile pointed at and the tiles' corners and
  padding.
- On a dark dashboard, such as the Homepage look, Peek and the app's menus stand out from
  what is under them: a lighter surface and edge, and a deeper shadow.

## [2.8.0] - 2026-12-16

### Added
- Peek: rest the pointer on a service or bookmark on the dashboard, or move to it with the
  keyboard, and a card beside it shows everything about it: its address, its ping, site
  monitor and container with each answer, the container or device Tiles paired it with, and
  its widget. It opens to the right of the link, to the left by the edge of the window, and
  under or over it on a phone, with a small triangle pointing at the link. Turn it off in
  Settings > Dashboard > Peek.
- Service status in a service's panel: a switch for Ping and one for Site monitor. Turned on,
  Ping is filled in with an IP address when one is known (the address's own, or that of the
  device or machine Tiles found the service on) and Site monitor with the service's address.
  Either can be changed, a host name in Ping included, and turning one off takes it out of
  services.yaml when you save.
- Find devices works on the machine Tiles runs on, with no connector: `compose.yaml` runs
  Tiles on the host's network.

### Changed
- `compose.yaml` runs Tiles on the host's network (`network_mode: host`). It still listens
  on `HOST_PORT`, 5005 unless you changed it. If you run the repository's `compose.yaml`,
  `git pull` before updating to take this on; a compose file of your own keeps working as it
  is, and docs/INSTALLING.md says how to take it on. On the host's network, a firewall on
  the host such as ufw applies to Tiles' port. On Docker Desktop, map a port instead.
- Tiles no longer checks the address of every entry on your network by itself. Only an
  entry's site monitor is watched, every five minutes, and you are told once it hasn't
  answered for the days set in Settings > Notifications, whose switch for the old check is
  gone. To keep watching an entry that is no container or device, turn on its Site monitor.
- On the dashboard, a site monitor that answers says Running, as a container does; how fast
  it answered is in Peek. A ping still says how fast.
- A device found on the network says which network it is on, such as 10.0.1.0/24, instead
  of "your network": in Peek, the panel, Found services and Notifications. A connector from
  before 2.8.0 doesn't say, and its devices keep "your network" until it is updated.
- "Keep it up to date", in the panel of an entry that is a container or device, is now
  "Follow it when it moves". It works as before: when the container moves to another port
  or machine, or the device to another address, the entry follows in services.yaml.
- Customize calls the up-or-down choice Service status.
- Every choice that is on or off in Settings, Customize and the icon chooser is a switch
  instead of a checkbox.
- The dashboard's links no longer show the browser's own tooltip; Peek replaces it.
- The hint lines under Ping, under Peek's setting and under the old address check are gone.

### Fixed
- `PORT` sets the port Tiles listens on, as the documentation said. The image listened on
  5000 whatever it was set to.
- In a service's panel, the box saying what the entry is had no room between it and the
  name above it.

## [2.7.0] - 2026-12-16

### Added
- Settings > Account changes your name, username, email and password. Click your name at
  the foot of the sidebar to get there.
- Sign in with your email as well as your username, once it is set in Settings > Account.

### Changed
- A new password signs you out in every other browser. After this update, everyone signs
  in once more.

## [2.6.0] - 2026-12-15

### Added
- Settings > Backups can download any backup as a file.
- Choose which bookmarks.yaml is edited, as for services.yaml: Settings > Homepage has a
  Change button beside each file.
- Tiles finds what runs on your machines: every minute it asks Docker on each one, and works
  out a name, an address and an icon for each app, from its labels, from about 230 known
  apps, or from the logo library. The machine Tiles is on is asked directly.
- The connector, for machines Tiles isn't on: the same image, run with
  `python -m dynamic.connector`, on Linux and TrueNAS SCALE 24.10 or later. It only reads,
  passes on nothing that can hold a secret, and answers only with the token Settings >
  Machines makes for it. It speaks HTTPS with a certificate made from that token, which
  Tiles expects and accepts no other, so nothing it says crosses the network in the
  clear and no other machine can pass itself off as it.
- Tiles finds the devices on your network too: the router, access points, servers, NAS,
  printers and cameras, and if you want them, phones, computers, TVs and speakers, each with
  its name and admin page. Turn on Find devices for a machine in Settings > Machines.
- Settings > Machines lists the machines Tiles asks, and adds another with the command for
  its connector.
- Found services, from its button in the bar in Edit Mode: everything found that isn't in
  services.yaml yet, on the right of your sections, taking turns there with the panel a service
  is edited in, the same width and color. Drag something
  into a section to add it where you let go, or onto a section in the sidebar, or click it
  to choose one; nothing is added by itself, and it is saved and undone like any other edit.
  Resting the pointer on anything shows everything known about it. The list can show
  containers, network infrastructure, end points or all of them, and its refresh button
  looks again at once. In the panel, Match to… says by hand which container or device an
  entry is, listing each with its addresses or image so two of the same name can be told
  apart.
- An entry made from something found is kept up to date with it: a container on a new port
  or a device on a new address is followed in services.yaml, with a way to put it back. A
  device's entry pings its IP address, so Homepage shows whether it answers.
  Entries already in the file are matched to their containers and devices, and can be kept
  up to date the same way, from the panel.
- The dashboard shows whether each entry's container is running, or its device is on the
  network.
- Notifications, the bell in the bar, with a dot while something waits for you: what is
  found later waits there to be added to a group or ignored,
  with changes made or waiting to be agreed to. An entry whose container is gone or stopped
  for days, or that no longer answers, waits there until you remove it or keep it. Nothing
  is removed without that, and changes to the file are saved, backed up and undone like any
  other edit. It opens as a panel on the right, in either mode, and any notification can be
  dismissed without changing the file; Clear all takes away what was seen to.
- Settings > Notifications: how long to wait before asking, another app to send each one to
  (Discord, Slack, Gotify, ntfy or a webhook), and email through your own mail server
  (SMTP), with a button that sends a test email. Both are switched off until you turn them on.
- Settings > Appearance > Default view after login: the view the app shows after signing in, on every device.
  It is the dashboard, the editor as tiles or as a list, or, as before, wherever each browser
  left off.

### Changed
- The bar switches between two modes, Dashboard Mode and Edit Mode, instead of three
  views. Whether Edit Mode shows tiles or a list is chosen at Settings > Appearance >
  Edit mode layout. In a narrow window the two modes stay in the bar, and what has no room goes
  under More.
- As a list, every entry's description stays in sight, on up to two lines; with less room
  it moves under the name rather than going.
- Menus and the card shown by something found have a small triangle pointing at what they
  belong to.
- The whole file as YAML opens in a panel on the right instead of a window, and can be
  typed in: Apply makes it one edit, undone with Undo and saved like any other. Drag its
  left edge to make it wider.
- Found services, Notifications and the YAML panel slide in and out, as the panel a
  service is edited in does.

### Fixed
- Two parts of the page asking for the same icon in the same moment could leave one of them
  without it until a reload.
- The dashboard could turn all black, its text and cards gone, after the browser put the
  page's fields back as they were: Customize kept every color it showed as if it had been
  chosen. Its fields now count only while the panel is open, and a color you didn't pick
  is never kept.

## [2.5.0] - 2026-12-13

### Added
- Save all, beside Undo, saves every service and bookmark whose changes are waiting for Save,
  without opening each one again (Ctrl+Shift+S). It shows while one is waiting outside the
  panel that is open.

## [2.4.0] - 2026-12-11

### Added
- Customize has a slider for the space between services, with cards or tiles. The one that
  was called Space between is now Space between sections.

### Changed
- On the dashboard, a service's response time, or Up or Down, is a small chip, green when up
  and red when down. With cards, as in the Homepage look, it hangs from the top right corner
  of the card, as Homepage shows it.

## [2.3.0] - 2026-12-10

### Changed
- **What you change in a service's panel waits for Save.** It shows on the page as you
  type, and Save at the foot of the panel writes it, or Discard puts it back. Arranging,
  deleting, duplicating and undoing still save themselves. If you leave the panel with
  changes in it, they are kept and marked until you save or discard them.
- The icon chooser's search box is at the top of its sidebar, above the sources, instead of
  across the whole window.

## [2.2.1] - 2026-12-10

### Fixed
- **After an update, the page could stay empty** until the browser's stored copies were
  cleared, because it mixed scripts from the old version and the new one. Each script now
  has an address that changes with it. If the page still can't start, it says so and
  offers to reload.

## [2.2.0] - 2026-12-10

### Changed
- **Everything is saved by itself.** Any change, deleting and undoing included, is written a
  moment after you make it, in the editor and from the dashboard. The Save button is gone,
  and so is the list of unsaved changes. The bar says **Saved**, or **Not saved** if
  something is in the way, such as a missing name; click that to go there.
- **Backups are kept for 14 days, however many there are**, then purged by themselves, even
  if nobody opens the app. A round of changes shares one backup. If your compose file sets
  `KEEP_BACKUPS=40`, remove that line to lift the old limit.

### Fixed
- The pencil on the dashboard shows up in browsers that wrongly say there is no mouse.
- The backup of a file that hadn't changed for two weeks is kept. It was purged as soon as
  it was made.
- A look chosen in Customize just before leaving the page is kept. It was sometimes lost.

## [2.1.1] - 2026-12-10

### Fixed
- **Icons keep their own colors on the dashboard.** In looks without a backing behind the
  icons, such as Homepage, dark logos came out in other shades. One that couldn't be seen on
  the page, such as a black logo on a dark one, has a backing behind it instead.

## [2.1.0] - 2026-12-10

### Added
- **Edit from the dashboard.** Point at a service or bookmark and click the pencil in its
  corner, or press `E`. The panel opens beside the dashboard, which shows the change as you
  make it.

## [2.0.0] - 2026-12-10

### Added
- **A dashboard**, which can stand in for Homepage. It shows your services and bookmarks as
  links, what is up or down (`ping`, `siteMonitor`, `container`), and the time, the weather
  and how busy the server is. It takes its title, layout and widgets from your Homepage
  files. Widgets on a single service, such as Plex's counts, aren't shown.
- **Make the dashboard yours.** The palette button opens Customize beside it, where every
  change shows at once: a list, cards or tiles, a card around each section, 22 colors or
  your own, transparency, blur, shadows, corners, a glow or a picture behind it, fonts, and
  your own CSS. Start from one of six looks. Undo brings the last one back.
- The dashboard takes its looks from Homepage's `settings.yaml` (`theme`, `color`,
  `background`, `cardBlur`, `headerStyle` and more) and `custom.css` until you change them.
- The dashboard's title, and the count of what is down, can be turned off. Press the count
  to see only those.
- The dashboard goes full screen with a button or `F`, and the bar hides until you move the
  mouse. The sidebar slides away there; a button brings it back, or keep it with Settings >
  Dashboard > **Always show the sidebar**.
- **Edit your bookmarks too**, with the same tools as services: drag and drop, sorting,
  duplicating, the icon chooser and backups. By Marc Palkowitsch (@MarcFJPA). The app uses
  the `bookmarks.yaml` beside your `services.yaml`, and creates it on the first save if
  there isn't one. Set `BOOKMARKS_PATH` if yours is somewhere else.
- **Undo and redo** for everything, deleting a whole section included.
- **See what a save will change.** Click the count of unsaved changes for the exact lines,
  added and removed, against the file on disk. Discard them there too.
- **Find a service** by part of its name, address, description or ping. Press `/`.
- **A light theme.** The app follows your system until you choose one.
- **A list layout**, beside the tiles, with descriptions and addresses in columns.
- **Logos that match the name** are offered as you type it, for anything without an icon.
- **Compare a backup** with the file as it is now before restoring it.
- **A reminder to restart Homepage after uploading an icon**, at the foot of the sidebar. It
  restarts Homepage for you, and goes away once Homepage has restarted.
- Drop a service on a section in the sidebar to move it there.
- Drag a whole section by its heading to change the order, as tiles or as a list.
- Keyboard shortcuts for everything, listed under Settings > Shortcuts.
- **Check for updates** in Settings > About. GitHub is asked only when you press it. There
  is a button to report an issue there too.

### Changed
- **Homepage GUI is now called Tiles**, and its image is `hyprlab/tiles`. Your account,
  settings and backups stay where they are. If you cloned the repository, update once with
  `docker compose up -d --remove-orphans`, since the container's name changed too. The
  steps are in the [documentation](docs/DOCUMENTATION.md#coming-from-homepage-gui). Releases
  still go to `hyprlab/homepage-gui` as well.
- **A new interface.** Each section is a column, in the order your dashboard shows it, with
  up to four side by side. Click one to edit it in a panel beside the list, where changes show as you
  type. There is no Apply any more, only Save.
- Yellow squares mark what isn't saved yet, on each service, section and file.
- One Save writes both files if both have changes.
- Choosing the file, restarting Homepage, backups and About are together in Settings, at
  the foot of the sidebar.
- The release notes are on GitHub, linked from About, instead of inside the app.
- The whole app works on a phone, with sections and settings included.
- Logos that were too dark or too pale to see get a plate they show up on.
- Searching all icons shows app logos at once, while the rest load.

### Fixed
- **Saving keeps entries with a missing dash or the wrong indentation.** Two services
  under one dash, or a service's settings indented too little, lost everything after the
  first key when you saved. They now stay in the file as you wrote them, and the editor
  says they're there.
- **A change made to the file outside the app is no longer overwritten.** The page picks it
  up when you come back to it, and asks first if you have unsaved changes.
- Opening a group inside a section for editing can no longer damage it.
- If your session runs out, your unsaved changes stay on the page while you sign in again.
- Editing and saving work without internet access, as they were meant to.
- Looking for your `services.yaml` starts in the config folder, so a big folder mounted
  beside it can no longer use up the search.

## [1.3.1] - 2026-12-09

### Changed
- **New app icon**, in the header, on the sign-in and setup pages, in the About dialog,
  in the browser tab and on the iOS home screen. An iOS shortcut you already added keeps
  the old icon until you remove it and add it again.

## [1.3.0] - 2026-12-07

### Added
- **Duplicate a service.** The ⧉ button on a service card copies it, with all its
  settings, right below the original, named "(copy)", and opens the copy for editing.
  Cancel takes the copy back out.

## [1.2.0] - 2026-10-02

### Changed
- **The icon chooser lists its sources in a sidebar instead of tabs.** Each source says
  what it holds, and **My uploads** shows how many files you have.
- **Searching shows that it's working.** A spinner replaces the magnifier as you type,
  placeholder tiles hold the grid until results arrive, and each tile shimmers until its
  icon has loaded. Earlier results stay on screen, dimmed, while a new search runs.
- The result count matches the icons shown: results that can't be drawn are left out
  of it.
- Searches with no matches, failed searches and an empty uploads folder each say what
  happened and offer a next step, such as searching all sources or trying again.
- **Recolor results** tints the icons already on screen instead of searching again, and
  says why it's unavailable for Dashboard Icons, Font Awesome and uploads.
- The icon a service already uses is marked in the results.
- Arrow keys move through the sources and the results, Enter picks an icon, and the
  chooser remembers the last source you used.
- Files dropped anywhere on the chooser's results upload, whichever source is showing.

## [0.4.1] - 2026-09-15

Documentation only — the app is unchanged from 0.4.0 apart from its version string.

### Changed
- **The README's install walkthrough now matches how setup actually works.** It said to get
  `HOST_CONFIG_DIR` exactly right before the first start, which 0.4.0 made unnecessary:
  - `.env` now explains that only `HOST_CONFIG_DIR` really matters and that a *parent* of
    the config directory works, since the wizard searches every mount — and that
    `HOMEPAGE_CONTAINER` is detected for you.
  - The "don't know your config path?" note shows the message and compose snippet the
    wizard prints, and the loop to follow: start it, read the host path, paste it in,
    recreate, **Scan again**.
  - "Start it" walks through all four wizard steps instead of summarising them in a line.
  - The Docker socket section covers both of its jobs — restarting Homepage *and* finding
    it — and what you lose without it.
- Documented the two dialogs 0.4.0 added: the connection picker behind the path in the
  header, and **About** behind the version in the sidebar footer.
- Corrected the backups section: with no explicit `BACKUP_DIR`, backups sit beside
  whichever `services.yaml` is in use rather than always in `/config`.
- Noted that existing installs never see the wizard, and where to find the file picker.

## [0.4.0] - 2026-09-15

### Added
- **The setup wizard now finds your `services.yaml` for you.** A new *Connect to Homepage*
  step lists every candidate it can find, says why each one turned up, and lets you confirm
  the right one — so a fresh install no longer depends on guessing `HOST_CONFIG_DIR`
  correctly before the first start. It looks in two independent places:
  - **Every folder mounted into the container** is walked for a `services.yaml`, ranked by
    whether Homepage's other config files (`settings.yaml`, `widgets.yaml`, `bookmarks.yaml`,
    …) sit beside it. The config directory can be mounted anywhere.
  - **Docker**, when its socket is mounted: the Engine API says which container is Homepage
    and which *host* directory it has bound to `/app/config`. Matched against the host
    directories bound into this container, that identifies the file exactly, and shows its
    host path next to the container path.
  - If Homepage's config directory isn't shared with this container yet, the wizard names the
    host path and prints the compose line to add — the one thing the old flow couldn't tell
    you. The scan starts as the wizard opens, so the step is ready by the time you reach it.
- **An About dialog**, opened by clicking the version in the sidebar footer: what this is,
  links to the project website, the source repository and Homepage itself, the release notes
  on demand, and the copyright and licence.
- **A Homepage connection dialog**, opened by clicking the path in the header. Same picker,
  for changing the file later, after a move, or on an install that predates the wizard. It
  also detects and sets the Homepage container name used by **Restart Homepage**.
- Both are backed by new endpoints — `GET /api/connection`, `GET /api/connection/detect`
  and `POST /api/connection` — and the choice is stored in `DATA_DIR/settings.json`, so it
  survives container recreates and needs no `.env` edit.

### Changed
- The configured path is now resolved per request instead of being frozen at import, so
  switching files takes effect immediately, with no restart.
- Backups follow the file: with no explicit `BACKUP_DIR`, they're written to
  `.homepage-gui-backups` beside whichever `services.yaml` is in use (unchanged for the
  default layout).
- `SERVICES_PATH` and `HOMEPAGE_CONTAINER` are now defaults rather than the last word — a
  choice made in the app takes precedence.
- A missing `services.yaml` opens the connection dialog instead of leaving an empty canvas
  behind an error toast.

### Fixed
- An unwritable or not-yet-created backup directory no longer stops the app from reading a
  config file it can otherwise open.

## [0.3.0] - 2026-09-15

### Fixed
- **Icons no longer break once Iconify rate-limits you.** The editor pointed `<img src>`
  straight at `api.iconify.design`, one request per icon. A single search in the icon
  picker fired ~130 of them, which trips Cloudflare's rate limit (error 1015) for the
  whole source IP for several minutes. The 429s come back as `text/plain`, Chrome's
  Opaque Response Blocking refuses to hand those to an `<img>`, and every preview
  silently fell back to `?` — the icon chip after picking, and the service cards.
  - Colouring an MDI icon looked *specifically* broken, because adding `-#hex` produces
    a URL that has never been cached, so it always went to the network and always got
    a 429 — while the uncoloured icon still rendered from browser cache.

### Added
- **Disk-cached icon proxy.** Iconify icon bodies, search results and the dashboard-icons
  index are now fetched by the app, sanitized, and cached under `ICON_CACHE_DIR`
  (defaults to a folder in `DATA_DIR`). Icons are requested in batches — one upstream
  call per prefix instead of one per icon — so a picker search costs a handful of
  requests rather than ~130, and a warm cache costs none at all. If upstream does
  rate-limit, the app honours `Retry-After`, keeps serving what it has, and says so
  instead of blanking every preview.
- Configurable with `ICON_CACHE_DIR` and `ICON_CACHE_MAX` (default 20,000 icons, ~8 MB).

### Changed
- Iconify icons render as inline `<svg>` rather than as `<img>`. They paint with
  `currentColor`, so the editor's colour control now applies instantly with **no**
  network request, and an uncoloured icon follows the theme instead of being black
  on a dark background.

## [0.2.0] - 2026-08-12

### Added
- **Sign-in, with a first-boot setup wizard.** A fresh install steers every request to
  `/setup`, where a three-step wizard creates the admin account (name, username, password)
  and signs you straight in. From then on every page and every `/api/*` route requires a
  session, and a **Sign out** button sits in the top bar.
  - One account, no registration page — this is a single-operator tool. Passwords are
    stored as werkzeug hashes in a small SQLite database; usernames match
    case-insensitively at sign-in.
  - The wizard's last step confirms which `services.yaml` the editor will write to and
    whether it's writable, so a bad mount surfaces before your first save.
- **Cloudflare Turnstile on the login (optional).** Set `TURNSTILE_SITE_KEY` and
  `TURNSTILE_SECRET_KEY` and the challenge renders on the sign-in page and is verified
  server-side before any password check. Leave either empty to skip it entirely; if
  Cloudflare is unreachable the login fails closed.
- **CSRF protection.** Every `POST`/`PUT`/`PATCH`/`DELETE` needs the per-session token,
  sent as a hidden `_csrf` field or an `X-CSRF` header; the editor's own API calls attach
  it automatically.

### Changed
- **BREAKING:** the app is no longer open to everyone who can reach the port. Existing
  installs will land on the setup wizard the first time they're opened after upgrading.
- New `DATA_DIR` (default `$HOMEPAGE_CONFIG_DIR/.homepage-gui`) holds the account database
  and the session signing key, so both persist across recreates with no extra volume.
  `SECRET_KEY` may be set to pin the signing key; otherwise one is generated and stored
  there. `services.yaml`, backups and uploaded icons are untouched.
- Sessions survive restarts, **Keep me signed in** issues a remember cookie, and signed-in
  HTML is served `Cache-Control: no-store` so it can't be replayed after signing out.
- `/api/health` stays reachable without a session for container health checks, but reports
  only `{"ok": true}` until you sign in.
- Added `Flask-SQLAlchemy`, `Flask-Login` and `requests` to requirements.

## [0.1.3] - 2026-07-04

### Changed
- Project moved to the **Hyprlab** organisation. All GitHub, Docker Hub, and in-app
  **Source** references now point to `hyprlab/homepage-gui`, and every remaining
  mention of the old name has been replaced with Hyprlab.
- Version reset to `0.1.3` under the new home.

## [1.1.2] - 2026-06-23

### Fixed
- Section **item-count pills** no longer wrap their label into a vertical stack when the
  section header is tight on space. The pill now stays on a single line and keeps its
  width in the flex header.

### Changed
- Slightly increased the vertical padding on the count pill so it reads as a proper pill
  rather than a thin sliver.

## [1.1.1] - 2026-06-17

### Fixed
- Icon color is now **opt-in** in the chooser. A default color was previously baked into
  every MDI / Simple Icons / SVG selection, overriding Homepage's default icon gradient.
  Selections now omit color unless **Apply color** is ticked, so `services.yaml` entries
  carry no color suffix/parameter when none is chosen.

### Changed
- Replaced the chooser's "None" color toggle with a clearer **Apply color** checkbox
  (unchecked by default).

## [1.1.0] - 2026-06-17

### Added
- **In-app release notes** — click the version in the sidebar footer to read this changelog
  inside the app (served from the same `CHANGELOG.md`).
- Exhaustive, Docker-Compose-focused README and a demo screenshot.

### Changed
- Compose host-path variables renamed to `HOST_CONFIG_DIR` / `HOST_ICONS_DIR` for clarity
  (they no longer collide with the container's `HOMEPAGE_CONFIG_DIR`).

## [1.0.0] - 2026-06-17

Initial public release.

### Added
- **Drag-and-drop editor** for Homepage's `services.yaml`: reorder sections, reorder
  services within a section, and move services between sections (SortableJS).
- **Sidebar** with a section navigator/filter and draggable "Service" / "Section" blocks
  that can be dropped onto the canvas or clicked to append.
- **Service editor** for name, icon, URL (`href`), description and `ping`, plus an
  **Advanced (YAML)** area that preserves widgets, `server`/`container` and any other keys.
- **Icon chooser** with combined and per-source search:
  - **All sources** — one search across every source below, with origin badges.
  - **Dashboard Icons** (`name.svg`), **Material Design Icons** (`mdi-`),
    **Font Awesome** (`fas-`/`far-`/`fab-`), and **SVG / freesvgicons** (Iconify, stored
    as a direct URL).
  - **My Uploads** — upload custom **PNG/SVG** icons, referenced as `/icons/<file>`.
- **Color overrides** for icons that support them (`mdi-`/`si-`/`sh-` via `-#hex`, and
  Iconify SVG URLs via `?color=`).
- **Alphabetical sort** per section (A→Z / Z→A toggle).
- **Timestamped backups** on every save/restore, with **14-day auto-purge** (configurable)
  and a count cap; restore or preview backups from the UI.
- **YAML preview** before saving, atomic writes, and validation that the generated YAML
  re-parses before it touches your file.
- **One-click Homepage restart** (via the Docker socket) so newly-uploaded icons are served.
- Self-hosted **Inter** font, cache-busted static assets, and an in-app **Source** link
  (AGPL §13).

[Unreleased]: https://github.com/hyprlab/tiles/compare/v0.4.1...HEAD
[0.4.1]: https://github.com/hyprlab/tiles/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/hyprlab/tiles/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/hyprlab/tiles/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/hyprlab/tiles/compare/v0.1.3...v0.2.0
[0.1.3]: https://github.com/hyprlab/tiles/compare/v1.1.2...v0.1.3
[1.1.2]: https://github.com/hyprlab/tiles/compare/v1.1.1...v1.1.2
[1.1.1]: https://github.com/hyprlab/tiles/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/hyprlab/tiles/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/hyprlab/tiles/releases/tag/v1.0.0
