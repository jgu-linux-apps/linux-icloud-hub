"""Hub-specific CSS: tiles, app rows and the themed (Aurora) title bar."""

from gi.repository import Gdk, Gtk

BASE = """
.aio-tile { border-radius: 16px; padding: 14px 16px; background-color: alpha(currentColor, 0.045);
            border: 1px solid alpha(currentColor, 0.08); transition: box-shadow 150ms, background 150ms; }
.aio-tile:hover { background-color: alpha(currentColor, 0.07); }
.aio-tile.off { opacity: 0.45; }
.aio-tile-title { font-weight: 600; }
.aio-big { font-size: 30px; font-weight: 600; }
.aio-greet { font-size: 26px; font-weight: 600; }
.aio-upd { font-size: 0.85em; padding: 3px 12px; min-height: 0; border-radius: 999px; }
.aio-phone { font-size: 0.85em; padding: 1px 6px; min-height: 0; opacity: 0.75; }
.aio-phone:hover { opacity: 1; }
.aio-pop-title { font-weight: 600; font-size: 0.95em; }
.aio-pop-sub { font-size: 0.82em; opacity: 0.7; }
.aio-pop-step { font-size: 0.82em; }
.aio-step { font-size: 0.72em; font-weight: 700; min-width: 18px; min-height: 18px; border-radius: 999px;
    background-image: linear-gradient(135deg, #8b5cf6, #22b8e6); color: #ffffff; margin-top: 1px; }
.aio-pop-icon { color: #7c5cff; }
.aio-pop-btn { font-size: 0.82em; padding: 2px 10px; min-height: 26px; border-radius: 8px; }
.aio-dim { opacity: 0.62; }
.aio-small { font-size: 0.86em; }
.aio-line { padding: 3px 0; border-bottom: 1px solid alpha(currentColor, 0.07); }
.aio-soon { font-size: 0.72em; font-weight: 600; padding: 2px 8px; border-radius: 8px;
            border: 1px dashed alpha(currentColor, 0.5); opacity: 0.75; }
.aio-badge { background-color: #f0388f; color: white; border-radius: 9px; padding: 0 6px; font-size: 0.8em;
             font-weight: 700; min-width: 10px; }
.aio-bar { min-width: 4px; border-radius: 2px; }
.aio-thumb { border-radius: 8px; }
.aio-day { padding: 4px 0; border-radius: 8px; }
.aio-day.today { background-color: alpha(@accent_bg_color, 0.25); }
.aio-card { border-radius: 14px; padding: 12px 14px; background-color: alpha(currentColor, 0.045);
            border: 1px solid alpha(currentColor, 0.08); }
.aio-dot { min-width: 9px; min-height: 9px; border-radius: 5px; background-color: #34d399; }
.aio-dot.warn { background-color: #f5a524; }
.aio-dot.off { background-color: alpha(currentColor, 0.35); }
.aio-search-entry { font-size: 1.25em; padding: 6px 4px; }
.aio-result-head { font-size: 0.78em; font-weight: 700; opacity: 0.55; padding: 8px 12px 2px 12px; }
"""

AURORA = {
    False: """
.aio-tile:hover, .aio-card:hover { background-color: #ffffff;
    box-shadow: 0 0 0 1.5px alpha(#7c5cff, 0.55), 0 8px 22px alpha(#7c5cff, 0.25); }
.aio-greet-accent { color: #6d4dff; }
""",
    True: """
.aio-tile:hover, .aio-card:hover { background-color: alpha(#ffffff, 0.06);
    box-shadow: 0 0 0 1px alpha(#22d3ee, 0.55), 0 0 20px alpha(#22d3ee, 0.28); }
.aio-greet-accent { color: #22d3ee; }
""",
}

_base_provider = None


def install_base():
    global _base_provider
    if _base_provider is not None:
        return
    _base_provider = Gtk.CssProvider()
    if hasattr(_base_provider, "load_from_string"):
        _base_provider.load_from_string(BASE)
    else:
        _base_provider.load_from_data(BASE, -1)
    Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), _base_provider,
                                              Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
