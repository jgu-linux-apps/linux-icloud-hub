"""Stands in for Mail, Calendar and the hub in the nested test shell: writes what it was asked to do to a log.
Usage: fake-app.py APP_ID LOGFILE [args]. Like Linux iCloud Mail, it takes app.open-message (su) over D-Bus."""
import sys

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib  # noqa: E402

APP_ID, LOG = sys.argv[1:3]
NAME = APP_ID.rsplit(".", 1)[-1]


def log(text):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write("%s %s\n" % (NAME, text))


def command_line(_app, cmd):
    log(" ".join(["start"] + cmd.get_arguments()[1:]))
    return 0


app = Gio.Application(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
app.connect("command-line", command_line)
action = Gio.SimpleAction.new("open-message", GLib.VariantType.new("(su)"))
action.connect("activate", lambda _a, v: log("open-message %s %d" % v.unpack()))
app.add_action(action)
app.hold()
app.run([sys.argv[0]] + sys.argv[3:])
