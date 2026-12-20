// Test helper for the nested, isolated test shell ONLY (tools/widget-nested/run.sh).
// It lets the test script run JavaScript inside that shell and take screenshots.
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import St from 'gi://St';
import Clutter from 'gi://Clutter';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

Gio._promisify(Shell.Screenshot.prototype, 'screenshot');

const XML = `<node><interface name="org.jgu.WnyTest">
  <method name="Eval"><arg type="s" direction="in"/><arg type="s" direction="out"/></method>
  <method name="Screenshot"><arg type="s" direction="in"/><arg type="b" direction="out"/></method>
</interface></node>`;
const AsyncFunction = (async () => {}).constructor;

export default class TestHelper extends Extension {
    enable() {
        this._impl = Gio.DBusExportedObject.wrapJSObject(XML, this);
        this._impl.export(Gio.DBus.session, '/org/jgu/WnyTest');
        this._owner = Gio.bus_own_name(Gio.BusType.SESSION, 'org.jgu.WnyTest', 0, null, null, null);
    }

    disable() {
        this._impl?.unexport();
        if (this._owner)
            Gio.bus_unown_name(this._owner);
    }

    async EvalAsync([code], invocation) {
        try {
            const fn = new AsyncFunction('Main', 'global', 'St', 'Clutter', 'GLib', 'Gio', code);
            const value = await fn(Main, global, St, Clutter, GLib, Gio);
            invocation.return_value(new GLib.Variant('(s)', [JSON.stringify(value ?? null)]));
        } catch (e) {
            invocation.return_value(new GLib.Variant('(s)', [JSON.stringify({error: `${e}\n${e.stack}`})]));
        }
    }

    async ScreenshotAsync([path], invocation) {
        try {
            const stream = Gio.File.new_for_path(path).replace(null, false, Gio.FileCreateFlags.NONE, null);
            await new Shell.Screenshot().screenshot(false, stream);
            stream.close(null);
            invocation.return_value(new GLib.Variant('(b)', [true]));
        } catch (e) {
            logError(e);
            invocation.return_value(new GLib.Variant('(b)', [false]));
        }
    }
}
