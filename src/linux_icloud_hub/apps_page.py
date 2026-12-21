"""The "Apps" page: accounts at a glance + install / update every app of the family from GitHub."""

import threading
import time

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, GLib, Gtk, Pango  # noqa: E402

from . import catalog, sources, system, updates  # noqa: E402
from .i18n import _  # noqa: E402
from .today import clear, label  # noqa: E402


class AppRow(Adw.ExpanderRow):
    def __init__(self, page, info):
        super().__init__()
        self.page = page
        self.info = info
        self.installed = None
        self.release = None
        self.no_release = False   # GitHub answered: this repo has no release yet
        self.busy = False
        self.icon = Gtk.Image(pixel_size=40)
        self.add_prefix(self.icon)
        self.set_title(info.name)
        self.set_subtitle(info.desc)
        box = Gtk.Box(spacing=10, valign=Gtk.Align.CENTER)
        self.ver_lb = Gtk.Label(xalign=1, justify=Gtk.Justification.RIGHT)
        self.ver_lb.add_css_class("aio-small")
        box.append(self.ver_lb)
        self.progress = Gtk.ProgressBar(valign=Gtk.Align.CENTER, visible=False)
        self.progress.set_size_request(90, -1)
        box.append(self.progress)
        self.spinner = Gtk.Spinner(visible=False)
        box.append(self.spinner)
        self.btn = Gtk.Button(valign=Gtk.Align.CENTER)
        self.btn.connect("clicked", self._on_button)
        box.append(self.btn)
        self.add_suffix(box)
        notes_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, margin_top=10, margin_bottom=12,
                            margin_start=14, margin_end=14)
        self.notes = Gtk.Label(xalign=0, wrap=True, selectable=True)
        self.notes.set_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.notes.add_css_class("aio-small")
        notes_box.append(self.notes)
        self.link = Gtk.LinkButton(label=_("Open the release on GitHub"), halign=Gtk.Align.START)
        notes_box.append(self.link)
        self.add_row(notes_box)
        if info.coming_soon:
            self.set_enable_expansion(False)
            self.add_css_class("aio-off-row")
            self.set_opacity(0.5)
            self.btn.set_visible(False)
            soon = label(_("coming soon").upper(), ("aio-soon",), ellipsize=False)
            soon.set_valign(Gtk.Align.CENTER)
            box.append(soon)
            self.ver_lb.set_text(_("in the works"))
        self.update_view()

    # ------------------------------------------------------------ state
    def set_state(self, installed, release, no_release=None):
        self.installed = installed
        self.release = release
        if no_release is not None:
            self.no_release = no_release
        self.update_view()

    def has_update(self):
        key = (self.installed, (self.release or {}).get("version"), bool((self.release or {}).get("deb")))
        if getattr(self, "_upd_key", None) != key:
            self._upd_key = key
            self._upd = bool(key[0] and key[1] and key[2] and updates.is_newer(key[1], key[0]))
        return self._upd

    def update_view(self):
        info = self.info
        theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
        if self.installed and info.icon and theme.has_icon(info.icon):
            self.icon.set_from_icon_name(info.icon)
        else:
            self.icon.set_from_icon_name(info.fallback_icon)
        if info.coming_soon:
            return
        rel = self.release
        inst = self.installed or "—"
        latest = (rel or {}).get("version") or "?"
        upd = self.has_update()
        mark = " " + (("<span foreground='#22d3ee'><b>%s</b></span>" % GLib.markup_escape_text(latest)) if upd
                      else GLib.markup_escape_text(latest))
        if self.no_release and not rel:
            mark = ": " + GLib.markup_escape_text(_("No release yet"))
        self.ver_lb.set_markup("%s <b>%s</b>\nGitHub%s%s" % (
            GLib.markup_escape_text(_("installed")), GLib.markup_escape_text(inst), mark,
            (" · " + rel["date"]) if rel and rel.get("date") else ""))
        for c in ("suggested-action",):
            self.btn.remove_css_class(c)
        self.btn.set_sensitive(not self.busy)
        if self.installed is None:
            self.btn.set_label(_("Install"))
            self.btn.add_css_class("suggested-action")
            self.btn.set_sensitive(not self.busy and bool(rel and rel.get("deb")))
            self.btn.set_tooltip_text(_("No release yet") if self.no_release and not rel else None)
        elif upd:
            self.btn.set_label(_("Update"))
            self.btn.add_css_class("suggested-action")
            self.btn.set_tooltip_text(None)
        else:
            self.btn.set_label(_("Open"))
            self.btn.set_tooltip_text(None)
        self.btn.set_visible(not (info.key == "hub" and self.installed is not None and not upd))
        notes = (rel or {}).get("notes") or (_("No release on GitHub yet.") if self.no_release
                                             else _("No release notes."))
        self.notes.set_text(notes[:3000])
        self.link.set_uri((rel or {}).get("url") or "https://github.com/%s/%s" % (updates.GITHUB_ORG, info.repo))

    # ------------------------------------------------------------ actions
    def _on_button(self, _btn):
        if self.installed is not None and not self.has_update():
            system.launch(self.info.desktop_id)
            return
        self.start_install()

    def start_install(self):
        if self.busy or not self.release:
            return
        self.busy = True
        self.progress.set_fraction(0)
        self.progress.set_visible(True)
        self.update_view()
        threading.Thread(target=self._install_thread, daemon=True).start()

    def _install_thread(self):
        def prog(f):
            GLib.idle_add(self.progress.set_fraction, f)
        try:
            path = updates.download(self.info.package, self.release, prog)
        except updates.UpdateError as e:
            GLib.idle_add(self._done, False, self.page.error_text(str(e)))
            return
        GLib.idle_add(self._installing)
        ok, msg = updates.install(path)
        if not ok and msg == "cancelled":
            msg = _("Installation cancelled.")
        GLib.idle_add(self._done, ok, msg)

    def _installing(self):
        self.progress.set_visible(False)
        self.spinner.set_visible(True)
        self.spinner.start()
        self.btn.set_label(_("Installing…"))
        return False

    def _done(self, ok, msg):
        self.busy = False
        self.progress.set_visible(False)
        self.spinner.stop()
        self.spinner.set_visible(False)
        self.installed = updates.installed_version(self.info.package)
        self.update_view()
        if ok and self.info.key == "hub":
            self.page.toast(_("%s %s installed. Restart the program to use the new version.")
                            % (self.info.name, self.installed or ""))
        elif ok:
            self.page.toast(_("%s %s installed") % (self.info.name, self.installed or ""))
        else:
            self.page.toast(_("%s: %s") % (self.info.name, msg or _("installation failed")))
        self.page.after_change()
        return False


class AppsPage(Gtk.ScrolledWindow):
    def __init__(self, app):
        super().__init__(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.app = app
        self.checking = False
        self.last_check = None
        clamp = Adw.Clamp(maximum_size=1040)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16, margin_top=22, margin_bottom=24,
                        margin_start=24, margin_end=24)
        clamp.set_child(outer)
        self.set_child(clamp)

        head = Gtk.Box(spacing=8)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        t = label(_("Apps and accounts"), ("title-2",))
        col.append(t)
        self.check_lb = label("", ("aio-dim", "aio-small"))
        col.append(self.check_lb)
        head.append(col)
        self.check_btn = Gtk.Button(label=_("Check now"), valign=Gtk.Align.CENTER)
        self.check_btn.connect("clicked", lambda *_: self.check(force=True))
        head.append(self.check_btn)
        self.all_btn = Gtk.Button(label=_("Update all"), valign=Gtk.Align.CENTER, sensitive=False)
        self.all_btn.add_css_class("suggested-action")
        self.all_btn.connect("clicked", self._update_all)
        head.append(self.all_btn)
        outer.append(head)

        self.cards = Gtk.Box(spacing=12, homogeneous=True)
        outer.append(self.cards)

        group = Adw.PreferencesGroup(title=_("iCloud and Apple apps of the JGu Linux Apps series"),
                                     description=_("Installed from the latest release on "
                                                   "github.com/jgu-linux-apps. You type the administrator "
                                                   "password in the system dialog."))
        self.rows = []
        for info in catalog.apps():
            r = AppRow(self, info)
            group.add(r)
            self.rows.append(r)
        outer.append(group)
        own = Adw.PreferencesGroup(title=_("This program"))
        r = AppRow(self, catalog.hub())
        own.add(r)
        self.rows.append(r)
        outer.append(own)
        self._notify = False

    # ------------------------------------------------------------ accounts
    def refresh_accounts(self):
        threading.Thread(target=self._accounts_thread, daemon=True).start()

    def _accounts_thread(self):
        cal = sources._json(sources.CAL_CACHE) or {}
        st = {"mail": sources.mail_account(), "cal": cal.get("user") if isinstance(cal, dict) else None,
              "photos": sources.photos_signed_in(), "iphone": system.iphone_connected()}
        GLib.idle_add(self._render_accounts, st)

    def _card(self, icon, title, ok, lines, app_key):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        card.add_css_class("aio-card")
        h = Gtk.Box(spacing=8)
        h.append(Gtk.Image(icon_name=icon, pixel_size=18))
        h.append(label(title, ("aio-tile-title",)))
        dot = Gtk.Box(hexpand=True, halign=Gtk.Align.END, valign=Gtk.Align.CENTER)
        dot.add_css_class("aio-dot")
        if ok is None:
            dot.add_css_class("off")
        elif not ok:
            dot.add_css_class("warn")
        h.append(dot)
        card.append(h)
        for ln in lines:
            card.append(label(ln, ("aio-dim", "aio-small")))
        info = catalog.by_key(app_key)
        if info and system.app_info(info.desktop_id):
            b = Gtk.Button(label=_("Open %s") % info.name.replace("Linux ", ""), halign=Gtk.Align.START)
            b.add_css_class("flat")
            b.add_css_class("aio-small")
            b.connect("clicked", lambda *_: system.launch(info.desktop_id))
            card.append(b)
        return card

    def _render_accounts(self, st):
        clear(self.cards)
        acct = st["mail"] or st["cal"]
        self.cards.append(self._card(
            "dialog-password-symbolic", _("App-specific password"), bool(acct),
            [acct or _("Not signed in"), _("Mail · Calendar · Contacts"),
             _("Stored by each app in the GNOME keyring")], "mail" if st["mail"] or not st["cal"] else "calendar"))
        self.cards.append(self._card(
            "security-high-symbolic", _("iCloud session (2FA)"), bool(st["photos"]),
            [_("Session saved") if st["photos"] else _("Not signed in"), _("Photos · Drive (soon)"),
             _("Apple ID + code from your iPhone")], "photos"))
        self.cards.append(self._card(
            "phone-symbolic", st["iphone"] or "iPhone", True if st["iphone"] else None,
            [_("Connected over Bluetooth") if st["iphone"] else _("Not connected"), _("iMessage · Calls"),
             _("MAP · PBAP · HFP")], "messages"))
        return False

    # ------------------------------------------------------------ versions
    def load_cached(self):
        for r in self.rows:
            if not r.info.coming_soon:
                r.set_state(updates.installed_version(r.info.package), updates.cached_release(r.info.package))
        self._sync_header()

    def check(self, force=False, notify=False):
        self._notify = self._notify or notify
        if self.checking:
            return
        self.checking = True
        self.check_btn.set_sensitive(False)
        self.check_lb.set_text(_("Checking GitHub…"))
        threading.Thread(target=self._check_thread, daemon=True).start()

    def _check_thread(self):
        res, err = {}, None
        for r in self.rows:
            if r.info.coming_soon:
                continue
            inst = updates.installed_version(r.info.package)
            try:
                rel = updates.fetch_latest(r.info.package)
                missing = rel is None
            except updates.UpdateError as e:
                rel, err, missing = updates.cached_release(r.info.package), str(e), None
            res[r.info.key] = (inst, rel, missing)
        GLib.idle_add(self._checked, res, err)

    def _checked(self, res, err):
        self.checking = False
        self.check_btn.set_sensitive(True)
        for r in self.rows:
            if r.info.key in res:
                r.set_state(*res[r.info.key])
        self.last_check = time.time()
        self.app.last_check_text = _("checked at %s") % time.strftime("%H:%M")
        if err:
            self.check_lb.set_text(_("Could not reach GitHub (%s). Showing the last known versions.")
                                   % self.error_text(err))
        else:
            self.check_lb.set_text(_("Checked at %s") % time.strftime("%H:%M"))
        self._sync_header()
        self.app.on_updates_checked()
        if self._notify:
            n = self.updates_count()
            self.toast(_("Could not reach GitHub.") if err else
                       (_("Updates available: %d") % n if n else _("All apps are up to date.")))
        self._notify = False
        return False

    def _sync_header(self):
        n = self.updates_count()
        self.all_btn.set_sensitive(n > 0)
        self.all_btn.set_label(_("Update all (%d)") % n if n else _("Update all"))

    def updates_count(self):
        return sum(1 for r in self.rows if r.has_update())

    def updates_list(self):
        return [(r.info, r.release.get("version")) for r in self.rows if r.has_update()]

    def _update_all(self, _btn):
        # one at a time: apt holds a lock, so parallel installs would fail
        pending = [r for r in self.rows if r.has_update()]

        def next_one():
            busy = any(r.busy for r in self.rows)
            if busy:
                return True
            if not pending:
                return False
            pending.pop(0).start_install()
            return True
        GLib.timeout_add(500, next_one)

    def after_change(self):
        self._sync_header()
        self.app.on_updates_checked()
        self.app.win.today.refresh()      # a freshly installed app gets its real tile

    def row(self, key):
        for r in self.rows:
            if r.info.key == key:
                return r
        return None

    def install_now(self, key):
        """Install from a dashboard tile; fetches the release first when it is not known yet."""
        r = self.row(key)
        if r is None or r.busy:
            return
        if r.release and r.release.get("deb"):
            r.start_install()
            return

        def failed(code, missing=None):
            if missing is not None:
                r.set_state(r.installed, None, missing)
            self.toast("%s: %s" % (r.info.name, self.error_text(code)))
            self.app.win.today.refresh()     # the tile's button leaves "Installing…"
            return False

        def fetch():
            try:
                rel = updates.fetch_latest(r.info.package)
            except updates.UpdateError as e:
                GLib.idle_add(failed, str(e))
                return
            if rel is None:
                GLib.idle_add(failed, "no_release", True)
            elif not rel.get("deb"):
                GLib.idle_add(lambda: (r.set_state(r.installed, rel, False), failed("no_deb"))[-1])
            else:
                GLib.idle_add(lambda: (r.set_state(r.installed, rel, False), r.start_install(), False)[-1])
        threading.Thread(target=fetch, daemon=True).start()

    def install_key(self, key):
        for r in self.rows:
            if r.info.key == key:
                r.set_expanded(True)

    # ------------------------------------------------------------ feedback
    def toast(self, text):
        self.app.toast(text)

    @staticmethod
    def error_text(code):
        return {"rate_limited": _("GitHub rate limit, try again later"),
                "checksum": _("checksum does not match, file rejected"),
                "not_package": _("the file is not the expected package"),
                "no_deb": _("the release has no .deb for this computer"),
                "no_release": _("No release yet"),
                "bad_url": _("unexpected download address")}.get(code, code)
