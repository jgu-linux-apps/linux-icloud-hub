# Linux iCloud Hub

**Version 0.5.3 (2026-12-29)**

Created by: JGu  
Supported by Claude

One hub for the iCloud and Apple apps of the **JGu Linux Apps** series on Ubuntu (GTK 4 + libadwaita).
It shows your day at a glance, puts one icon in the tray, searches across everything, and installs or
updates every app of the family straight from its latest GitHub release.

The interface is in Polish or English: like the system, or chosen in Preferences.

**Download:** [linux-icloud-hub_0.5.3_all.deb](https://github.com/jgu-linux-apps/linux-icloud-hub/releases/latest)
(latest release) · Ubuntu with GNOME

![Linux iCloud Hub](mockups/promo/linux-icloud-hub-in-the-making.png)

## Features

- **Today** dashboard, one tile per app:
  - Mail: unread count and the newest messages in the Inbox
  - Calendar: the next 7 days with busy-day dots and the upcoming events
  - Messages: the latest iMessage / SMS conversations from your iPhone
  - Calls: recent calls, with missed calls counted
  - Photos: your newest photos
  - Apple Music: what is playing, with previous / play-pause / next buttons
  - iCloud Notes: opens Linux iCloud Notes (the notes stay in iCloud, so the tile has no preview)
  - iCloud Drive: opens Linux iCloud Drive, which shows your files as a view-only folder (no preview: the hub
    never reads that folder, because opening a file there downloads it)
  - A click on a tile opens the app. A tile of an app that is not installed has an **Install** button that
    downloads the latest version from GitHub and installs it (you type the administrator password).
- **Apps and accounts**:
  - Every app of the family with its installed version, the latest version on GitHub and the release notes
  - **Install**, **Update**, **Update all** and **Open** buttons
  - The account status at a glance: app-specific password (Mail, Calendar), iCloud session (Photos)
    and an iPhone connected over Bluetooth (iMessage, Calls)
  - The hub itself is on the list too, so it updates itself the same way
  - Automatic check every 6 hours, plus a desktop notification when an update is available
  - **Check for updates** at any time: the button on the Today page, the window menu (Ctrl+U) or the tray menu
- **One tray icon** for the whole family:
  - A double-click on it (or **Quick panel** at the top of its menu) opens the **quick panel**: tiles in 3 rows (Mail, Calendar, Messages / Calls, Photos, Apple Music /
    Notes, Drive, Apps), each with the app icon and a preview. A click on a tile opens the app. GNOME places the
    panel in the middle of the screen (Wayland does not let apps place windows next to the tray).
  - A single click or a right-click opens the menu (GNOME's AppIndicator extension sends a click to the app
    only on a double-click)
  - Counters for unread mail, unread messages and missed calls
  - The next event, search, Check for updates and Quit in the tray menu
  - Closing the window keeps the hub in the tray
- **Search everything** (Ctrl+K in the window, or Ctrl+Alt+Space anywhere once you turn it on in Preferences):
  - Searches contacts, messages, mail, calendar events, recently played music and the apps themselves
  - Contact results have buttons to send a message, call or write an e-mail
- **Desktop widget** (optional): your mail and calendar on the desktop, under the windows. Turn it on in the tray
  menu (**Desktop widget**) or in Preferences.
  - Four views: **Mail and Calendar**, **Mail only**, **Calendar only** or **Today** (what is left of today, with
    the unread count), each in Small or Medium. Choose them with a right-click on the widget or in Preferences.
  - Clickable fields: a day shows that day's events in the widget (click it again to go back), a message opens in
    Mail, the pencil starts a new message, an event opens Calendar, the headers and the unread count open the app.
  - Drag it anywhere, also by a clickable field. It works with a touch screen too.
  - It keeps showing the last data, with their age, while the hub is closed. **Hide widget** is in its
    right-click menu.
- Aurora theme (default, the same look as Linux iCloud Mail) or System theme, each **light, dark or Auto**
  (Preferences → Mode). Auto follows the system (`color-scheme`; `gtk-theme` such as Yaru-dark only when
  `color-scheme` is left at default).
- **Polish or English**, chosen in Preferences → Language (default: like the system). Applied after a restart;
  the **Restart now** button does it for you.
- A light and a dark app icon. A tiny helper started at login keeps the dock / app grid icon in step with the
  system theme also while the hub is closed.
- Start at login (optional; the hub starts hidden in the tray).

## Changes

- **0.5.3** – Linux iCloud Drive is a real app of the hub: its tile on **Today**, in the quick panel, the tray menu,
  search and **Apps** opens it, or installs it when it is missing.
- **0.5.2** – The dark app icon has no coloured border any more.
- **0.5.1** – The tray icon reads on a light top bar too: on GNOME it is a symbolic icon that GNOME Shell paints in
  the text colour of the panel and of menus (light and dark mode); the unread dot uses the theme's error colour.
- **0.5.0** – The desktop widget has clickable fields: days, messages, events, the unread count and a pencil for a
  new message. New choice of what it shows: Mail and Calendar, Mail only, Calendar only or Today. The day strip is
  in the small size too. A click on the empty background no longer opens an app. Dragging works on touch screens.
- **0.4.1** – Linux iCloud Notes is a real app of the hub: its tile on **Today**, in the quick panel, the tray
  menu, search and **Apps** opens it, or installs it when it is missing. While an app has no release on GitHub
  yet, Install and the update check say "No release yet" instead of doing nothing. iCloud Drive stays
  *coming soon*.
- **0.4.0** – Desktop widget with Mail and Calendar (a GNOME Shell extension in the package, on/off from the tray
  and Preferences). Aurora light / dark chosen by hand (Preferences → Mode). App language Polish / English
  chosen by hand (Preferences → Language). English dates no longer depend on the system locale.

- **0.3.3** – Quick panel also from the first entry of the tray menu (GNOME's AppIndicator extension opens the
  menu on a single click, the panel opens on a double-click). The weather on **Other** is shown in the hub's
  language (it was always in the language of Weather Near You).
- **0.3.2** – More room under the date and a smaller updates button on **Today**. A click on "iPhone not
  connected" opens a small guide: pair the iPhone in four steps, or connect a paired iPhone with one click.
- **0.3.1** – Linux Backup TimeVault on the **Other** page (package `timevault`, repository
  `linux-backup-timevault`).
- **0.3.0** – New **Other** page: current weather from Weather Near You, and install / update / open for more apps
  of the series (Weather Near You, Linux SkyTrack, Linux Español Learning, Linux Aurora Wallpapers, Linux Screen
  Time Protector, Linux System Care Check), with a link to github.com/jgu-linux-apps for more.
- **0.2.2** – Aurora looks exactly like in Linux iCloud Mail (no coloured title bar); menus and Preferences are
  readable again. Dark mode also follows a dark `gtk-theme` when `color-scheme` is default. The app icon follows
  light/dark also while the hub is closed. New tray icon files, so GNOME does not keep showing the old dark icon.
- **0.2.1** – Quick panel with app tiles on a click on the tray icon. **Install** button right in the dashboard
  tiles. Apps are started with an activation token, so GNOME brings their window to the front.
- **0.2.0** – New name: **Linux iCloud Hub** (was *Linux iCloud All-in-One*). The package is now `linux-icloud-hub`
  and replaces `linux-icloud-all-in-one` on install. Settings, start at login and the search shortcut move over
  automatically.
- **0.1.2** – The tray icon is always light (white cloud, Aurora ring), because the GNOME top bar is dark in both
  light and dark mode.
- **0.1.1** – The Reminders tile is gone (Apple's new Reminders are not available over CalDAV, so it showed only
  Apple's placeholder items). Linux iCloud Notes added as *coming soon*. **Check for updates** button on the Today
  page, in the window menu and in the tray menu. The hub now updates itself from GitHub too.
- **0.1.0** – First version: Today dashboard, Apps and accounts, tray icon, search.

## Apps of the family

| App | Repository |
|-----|------------|
| Linux iCloud Mail | [linux-icloud-mail](https://github.com/jgu-linux-apps/linux-icloud-mail) |
| Linux iCloud Calendar (with Contacts) | [linux-icloud-calendar](https://github.com/jgu-linux-apps/linux-icloud-calendar) |
| Linux iCloud Photos | [linux-icloud-photos](https://github.com/jgu-linux-apps/linux-icloud-photos) |
| Linux iMessage | [linux-imessage](https://github.com/jgu-linux-apps/linux-imessage) |
| Linux iPhone Calls | [linux-iphone-call-app](https://github.com/jgu-linux-apps/linux-iphone-call-app) |
| Linux Apple Music Player | [linux-apple-music-player](https://github.com/jgu-linux-apps/linux-apple-music-player) |
| Linux iCloud Notes | [linux-icloud-notes](https://github.com/jgu-linux-apps/linux-icloud-notes) |
| Linux iCloud Drive | [linux-icloud-drive](https://github.com/jgu-linux-apps/linux-icloud-drive) |

## How it works

- **The hub never signs in to iCloud and never asks for your Apple ID password.** Each app keeps its own sign-in.
  The hub only reads what the apps already keep on your computer:
  - the Mail and iMessage databases, opened read-only
  - the Calendar, Calls and Apple Music caches
  - the newest Photos thumbnails
  - Apple Music's standard media-player interface (MPRIS), for the player controls
- **Install and update:**
  - The hub downloads the `.deb` only from the releases of `github.com/jgu-linux-apps`.
  - Before installing it checks the file: the package name must match, and when the release publishes
    `SHA256SUMS`, the checksum must match too.
  - It installs with `pkexec apt-get install`. You type the administrator password in the system dialog,
    and apt installs any missing dependencies.
- **Desktop widget:** a GNOME Shell extension (`linux-icloud-hub-widget@jgu`). It never goes online and never
  opens the mail database or the calendar. After each refresh the hub writes the newest messages of the Mail tile
  and the calendar events of the next days to `~/.cache/linux-icloud-hub/widget.json` (readable only by you), and the widget only reads that file.
  A click on a message asks Linux iCloud Mail to open it, the same way as its own notifications do.
  The tray switch turns the extension on or off through GNOME Shell, like the Extensions app does. After the
  first install GNOME Shell sees the extension only after you log out and back in.
- **Search shortcut:** Wayland does not let apps listen to keys globally, so Ctrl+Alt+Space is added as a
  custom shortcut in **GNOME Settings → Keyboard**, where you can see or change it. It is added only when you
  turn the option on, and removed when you turn it off.

## Install

1. Download `linux-icloud-hub_<version>_all.deb` from the
   [releases](https://github.com/jgu-linux-apps/linux-icloud-hub/releases).
2. Run `sudo apt install ./linux-icloud-hub_<version>_all.deb`.
3. Start **Linux iCloud Hub** from the app grid. Open **Apps** to install the rest of the family.

For the tray icon, Ubuntu's *AppIndicator* extension (installed by default on Ubuntu) must be on.

## Building

```
cd src
./build_deb.sh        # -> src/dist/linux-icloud-hub_<version>_all.deb
```

Isolated UI screenshots (own D-Bus session, memory capped): `src/tests/run_ui.sh OUT_DIR light|dark today|apps|search`.
Desktop widget: `node src/tests/test_widget_view.mjs`, and `src/tests/widget-nested/run.sh OUT_DIR EN.json PL.json`
(clicks, touch, dragging and screenshots in a separate headless GNOME Shell).

## License

Free of charge to use and to share **unmodified**. Modification is **not permitted** (see `LICENSE`).
This is not an open-source license.

Not affiliated with, endorsed by or sponsored by Apple Inc. "iCloud", "iMessage", "iPhone" and "Apple Music"
are trademarks of Apple Inc.
