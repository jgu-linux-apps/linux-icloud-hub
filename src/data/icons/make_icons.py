"""Generates the app and tray icons (light & dark) as SVG.

Glyph: a cloud with an orbit ring and four service dots ("one ring to rule them all").
Light: pastel Aurora tile, white cloud.  Dark: navy tile + gradient rim + gradient glyph.
Run from this folder:  python3 make_icons.py
"""
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
APP = "io.github.jaro.LinuxIcloudHub"
CLOUD = "M70 118c-20 0-36-15-36-34s15-33 34-34c6-22 26-37 49-37 25 0 46 17 51 41 19 2 34 17 34 36 0 20-16 36-37 36z"
RX, RY, CX, CY, ROT = 104, 38, 128, 146, -16


def _ring_point(deg):
    """Point on the ring ellipse (y grows downwards, so 0..180 deg is the front/lower half)."""
    t, r = math.radians(deg), math.radians(ROT)
    x, y = RX * math.cos(t), RY * math.sin(t)
    return CX + x * math.cos(r) - y * math.sin(r), CY + x * math.sin(r) + y * math.cos(r)


DOTS = [_ring_point(a) for a in (165, 115, 62, 18)]
DOT_COLORS = ["#22d3ee", "#f0388f", "#34d399", "#f5a524"]


def glyph(dark):
    if dark:
        cloud = '<path d="%s" fill="url(#cg)"/>' % CLOUD
        ring_stroke = "url(#rg)"
        dot_stroke = "#0b0e1c"
    else:
        cloud = '<path d="%s" fill="#ffffff"/>' % CLOUD
        ring_stroke = "#ffffff"
        dot_stroke = "#ffffff"
    dots = "".join('<circle cx="%.1f" cy="%.1f" r="13" fill="%s" stroke="%s" stroke-width="5"/>' % (x, y, c, dot_stroke)
                   for (x, y), c in zip(DOTS, DOT_COLORS))
    # back half of the ring, cloud, front half of the ring -> the ring goes "around" the cloud
    return f'''
<g transform="rotate(-16 128 146)">
  <path d="M24 146 A104 38 0 0 1 232 146" fill="none" stroke="{ring_stroke}" stroke-width="9" opacity=".5"/>
</g>
<g transform="translate(128 128) scale(.84) translate(-126 -66)" filter="url(#ds)">{cloud}</g>
<g transform="rotate(-16 128 146)">
  <path d="M24 146 A104 38 0 0 0 232 146" fill="none" stroke="{ring_stroke}" stroke-width="9" stroke-linecap="round"/>
</g>
{dots}'''


def app_icon(dark, badge=False):
    if dark:
        bg = '<stop offset="0" stop-color="#1b2250"/><stop offset="1" stop-color="#0b0e1c"/>'
        rim = ('<rect x="10" y="10" width="236" height="236" rx="54" fill="none" stroke="url(#rim)" stroke-width="5"/>')
        shine = ".08"
    else:
        bg = ('<stop offset="0" stop-color="#7c5cff"/><stop offset=".6" stop-color="#4f8dff"/>'
              '<stop offset="1" stop-color="#22b8e6"/>')
        rim = ""
        shine = ".28"
    dot = ('<circle cx="212" cy="44" r="28" fill="#f0388f" stroke="%s" stroke-width="8"/>' %
           ("#0b0e1c" if dark else "#ffffff")) if badge else ""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256">
<defs>
<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">{bg}</linearGradient>
<linearGradient id="rim" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#a855f7"/><stop offset="1" stop-color="#22d3ee"/></linearGradient>
<linearGradient id="cg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#c4a8ff"/><stop offset="1" stop-color="#5fe3f5"/></linearGradient>
<linearGradient id="rg" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#a855f7"/><stop offset="1" stop-color="#22d3ee"/></linearGradient>
<linearGradient id="sh" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="{shine}"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
<filter id="ds" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="5" stdDeviation="6" flood-color="#000830" flood-opacity=".35"/></filter>
</defs>
<rect x="8" y="8" width="240" height="240" rx="56" fill="url(#bg)"/>
<rect x="8" y="8" width="240" height="120" rx="56" fill="url(#sh)"/>
{rim}
{glyph(dark)}
{dot}
</svg>
'''


def tray_icon(dark, badge=False):
    """GNOME's top bar is dark in both light and dark mode, so the tray glyph is always light:
    a white cloud with an Aurora gradient ring, bold enough for 16-24 px. `dark` is kept for the file names."""
    dot = '<circle cx="25.5" cy="7" r="5.5" fill="#f0388f" stroke="#1d1d1d" stroke-width="1.5"/>' if badge else ""
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">
<defs><linearGradient id="r" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#c084fc"/><stop offset="1" stop-color="#22d3ee"/></linearGradient></defs>
<path d="M9.5 22.5c-2.8 0-5-2.1-5-4.7s2-4.5 4.6-4.6c.9-3 3.6-5.1 6.8-5.1 3.4 0 6.3 2.3 7 5.6 2.6.3 4.6 2.3 4.6 4.9 0 2.7-2.2 4.9-5 4.9z"
      fill="#ffffff"/>
<ellipse cx="16" cy="19.5" rx="14.2" ry="4.8" fill="none" stroke="url(#r)" stroke-width="2.6" transform="rotate(-16 16 19.5)"/>
{dot}
</svg>
'''


def main():
    os.chdir(HERE)
    open(APP + ".svg", "w").write(app_icon(False))
    open(APP + "-dark.svg", "w").write(app_icon(True))
    for b in (False, True):
        open("linux-icloud-hub-panel%s.svg" % ("-badge" if b else ""), "w").write(tray_icon(True, b))


if __name__ == "__main__":
    main()
