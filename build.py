#!/usr/bin/env python3
"""Build the Jarvis theme for Home Assistant from one list of colours.

    python3 build.py                    # write themes/jarvis.yaml and the font files in www/jarvis/
    python3 build.py --plan my-flat.svg # put your own floor plan (any line drawing) behind the dashboards
    python3 build.py --plan none        # no drawing, only the grain
    python3 build.py --check            # exit 1 if the files on disk are not what this script makes (CI runs this)
    python3 build.py --contrast         # print the contrast table that is in the README

The colours are my wall's and my phone remote's (both from my home server, jarvis-home): a warm near-black ground,
cream ink, and one lamp gold for anything that is on.

The theme is one file on purpose. Home Assistant's store copies only themes/<name>.yaml, so the drawing and the grain
travel inside it as data: addresses. Fonts can't live in a theme: www/jarvis/ holds them for whoever wants the exact
type, and without them the theme uses the system's own. The type is Newsreader (headings, in italic) and
Instrument Sans (everything else), both under the SIL Open Font License, shrunk to Latin-only woff2 files
(370 KB instead of 1.14 MB) with fonttools:
    pyftsubset X.ttf --unicodes=U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,
      U+0329,U+03BC,U+2000-206F,U+20AC,U+2122,U+2190-2199,U+2212,U+2215,U+2248,U+2264,U+2265,U+FEFF,U+FFFD
      --layout-features='*' --flavor=woff2

How Home Assistant reads a theme (I checked these in the frontend's source, 20260930.3, before relying on them):
  - a theme whose `modes` has only `dark` is always dark, even on a phone in light mode, and it starts from HA's own
    dark values, so anything not set here is still a sensible dark value;
  - nearly every colour in the new UI comes from two ramps, --ha-color-primary-05..95 and --ha-color-neutral-05..95.
    Replacing them with a gold ramp and a warm grey ramp re-tints the whole of HA at once. The older names
    (primary-color, card-background-color, state-*-color ...) are set as well, for cards that still read them;
  - card-mod reads its styles from the TOP level of a theme, so those sit outside `modes`. card-mod is optional:
    it only puts the headings in the serif; without it they stay in Instrument Sans and nothing breaks.

Only the Python standard library is needed.
"""
from __future__ import annotations

import argparse
import base64
import math
import os
import random
import re
import struct
import sys
import zlib
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
THEME_FILE = os.path.join(HERE, "themes", "jarvis.yaml")
WWW = os.path.join(HERE, "www", "jarvis")
DEFAULT_PLAN = os.path.join(HERE, "art", "plan.svg")
V = "1"   # cache-buster for the font files: bump it when one of them changes, or browsers keep the old one

# ── the colours ───────────────────────────────────────────────────────────────────────────────────────────────────
BG = "#14120f"          # the ground
INK = "#f0e7d8"         # the ink
DIM = "#8a7f6d"         # dim: icons and lines only (4.5:1 on the ground but a little under on a card)
SECOND = "#a39780"      # secondary text: DIM lifted until 13 px text reads on a phone (6.1:1 on a card)
DAYLIGHT = "#ffd9a0"    # a lit lamp: the live thing
LAMP = "#e2b86b"        # switches, sliders, selected things
OK = "#7fae86"
AMBER = "#d8a24a"
ALERT = "#e0654a"
COOL = "#9cc0dc"        # cooling
HEAT = "#e5a067"        # heating
OUTSIDE = "#8fb0cf"     # outside readings; used for "info"
SAGE = "#a9c47f"
HAIRLINE = "rgba(240, 231, 216, 0.14)"
PANEL = "rgba(30, 27, 21, 0.74)"
PANEL_SOLID = "#1b1913"  # PANEL over BG: menus, dialogs and the sidebar must not be see-through

# A gold ramp for --ha-color-primary-*: dark fills at the low end (a quiet button's background), LAMP at 40 (what HA
# calls "the primary colour"), DAYLIGHT at 60 (text on a gold fill), cream at the top.
GOLD = {"05": "#1c150a", "10": "#2a200f", "20": "#3f3016", "30": "#6a5226", "40": LAMP, "50": "#ecc887",
        "60": DAYLIGHT, "70": "#ffe3b8", "80": "#ffeccf", "90": "#fff4e4", "95": "#fffaf3"}
# A warm grey ramp for --ha-color-neutral-*, from the ground to the ink, through DIM at 60.
WARM = {"05": BG, "10": "#1e1b16", "20": "#2d2922", "30": "#3d382f", "40": "#575045", "50": "#6f675a",
        "60": DIM, "70": "#a89d89", "80": "#c7bca8", "90": "#e2d8c6", "95": INK}


def rgb(hex_: str) -> str:
    h = hex_.lstrip("#")
    return ", ".join(str(int(h[i:i + 2], 16)) for i in (0, 2, 4))


SANS = '"Instrument Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif'
SERIF = '"Newsreader", Georgia, "Times New Roman", serif'
DISPLAY = '"Jarvis Display", "Newsreader", Georgia, serif'   # the italic face under its own name (fonts.css)
MONO = 'ui-monospace, "SF Mono", Menlo, Consolas, monospace'


def background(plan: str | None) -> str:
    """The floor plan sized by height, over the grain. `plan` is the finished SVG (plan_svg), or None for no drawing.
    "fixed" must stand alone (not "fixed,"): HA looks for that word to pin the background while the page scrolls."""
    grain = f'url("data:image/png;base64,{base64.b64encode(grain_png()).decode()}")'
    if plan is None:
        return f"{grain} fixed repeat, {BG}"
    drawing = quote(plan.replace('"', "'"), safe=" ='/:,.()-;")   # readable in the file, and safe inside url("...")
    return (f'url("data:image/svg+xml,{drawing}") fixed no-repeat center center / auto min(156vh, 1704px), '
            f'{grain} repeat, {BG}')


def dark_mode(plan: str | None) -> list[tuple[str, list[tuple[str, str]]]]:
    return [
        ("HA's two ramps — nearly every colour in the new UI is drawn from these", [
            *((f"ha-color-primary-{k}", v) for k, v in GOLD.items()),
            *((f"ha-color-neutral-{k}", v) for k, v in WARM.items()),
            ("ha-color-text-primary", INK),
            ("ha-color-text-secondary", SECOND),
            ("ha-color-text-disabled", "#5f584b"),
            ("ha-color-text-link", DAYLIGHT),
            ("ha-color-focus", LAMP),
            ("ha-color-surface-default", PANEL_SOLID),
            ("ha-color-surface-low", BG),
            ("ha-color-form-background", "#2a2620"),
            ("ha-color-form-background-hover", "#332e27"),
        ]),
        ("Grounds and surfaces", [
            ("primary-background-color", BG),
            ("secondary-background-color", "#1e1b16"),
            ("clear-background-color", BG),
            ("card-background-color", PANEL_SOLID),
            ("rgb-card-background-color", rgb(PANEL_SOLID)),
            ("markdown-code-background-color", "#221f19"),
            ("divider-color", HAIRLINE),
            ("input-fill-color", "rgba(240, 231, 216, 0.06)"),
            ("input-disabled-fill-color", "rgba(240, 231, 216, 0.02)"),
            ("input-ink-color", INK),
            ("input-label-ink-color", SECOND),
            ("input-idle-line-color", "rgba(240, 231, 216, 0.35)"),
            ("input-hover-line-color", "rgba(240, 231, 216, 0.75)"),
            ("input-outlined-idle-border-color", "rgba(240, 231, 216, 0.25)"),
            ("input-outlined-hover-border-color", "rgba(240, 231, 216, 0.6)"),
            ("input-dropdown-icon-color", SECOND),
            ("chip-background-color", "rgba(240, 231, 216, 0.10)"),
            ("table-row-background-color", BG),
            ("table-row-alternative-background-color", "#1a1814"),
            ("data-table-background-color", PANEL_SOLID),
        ]),
        ("Ink", [
            ("primary-text-color", INK),
            ("rgb-primary-text-color", rgb(INK)),
            ("secondary-text-color", SECOND),
            ("rgb-secondary-text-color", rgb(SECOND)),
            ("disabled-text-color", "#5f584b"),
            ("text-primary-color", BG),             # text on a gold button is the ground, not white
            ("text-light-primary-color", BG),
            ("text-accent-color", BG),
            ("state-icon-color", SECOND),
            ("paper-item-icon-color", SECOND),
        ]),
        ("Gold = live", [
            ("primary-color", LAMP),
            ("rgb-primary-color", rgb(LAMP)),
            ("light-primary-color", "#ecc887"),
            ("dark-primary-color", "#c99b4c"),
            ("darker-primary-color", "#a47b36"),
            ("accent-color", DAYLIGHT),
            ("rgb-accent-color", rgb(DAYLIGHT)),
            ("slider-color", LAMP),
            ("slider-secondary-color", "#6a5226"),
            ("mdc-theme-primary", LAMP),
            ("mdc-theme-secondary", DAYLIGHT),
            ("switch-checked-color", LAMP),
            ("switch-checked-button-color", "#ffffff"),
            ("switch-checked-track-color", LAMP),
            ("switch-unchecked-button-color", "#ffffff"),
            ("switch-unchecked-track-color", "rgba(120, 120, 128, 0.32)"),
        ]),
        ("Status", [
            ("success-color", OK), ("rgb-success-color", rgb(OK)),
            ("warning-color", AMBER), ("rgb-warning-color", rgb(AMBER)),
            ("error-color", ALERT), ("rgb-error-color", rgb(ALERT)),
            ("info-color", OUTSIDE), ("rgb-info-color", rgb(OUTSIDE)),
            ("label-badge-red", ALERT), ("label-badge-green", OK), ("label-badge-yellow", AMBER),
            ("label-badge-blue", OUTSIDE),
        ]),
        ("Named colours in the same palette (state colours and cards' `color:` options use these)", [
            ("red-color", ALERT), ("deep-orange-color", "#e59a5c"), ("orange-color", HEAT), ("amber-color", AMBER),
            ("yellow-color", "#f2c46d"), ("green-color", OK), ("light-green-color", SAGE), ("lime-color", "#c3c983"),
            ("teal-color", "#86b3a8"), ("cyan-color", COOL), ("light-blue-color", COOL), ("blue-color", OUTSIDE),
            ("indigo-color", "#8e98c4"), ("purple-color", "#ab93c2"), ("pink-color", "#d68ea4"),
            ("blue-grey-color", "#8d9aa3"), ("grey-color", DIM),
            ("light-grey-color", "#c6bba9"), ("dark-grey-color", "#3d382f"), ("brown-color", "#a07d5c"),
        ]),
        ("What a thing looks like when it is on: gold for lights and the things you play", [
            ("state-active-color", LAMP),
            ("state-inactive-color", DIM),
            ("state-light-active-color", DAYLIGHT),
            ("state-switch-active-color", LAMP),
            ("state-input_boolean-active-color", LAMP),
            ("state-media_player-active-color", LAMP),
            ("state-fan-active-color", LAMP),
            ("state-script-active-color", LAMP),
            ("state-automation-active-color", LAMP),
            ("state-vacuum-active-color", LAMP),
            ("state-binary_sensor-active-color", LAMP),
            ("state-cover-active-color", LAMP),         # an open blind or door is "on" too (HA's own is purple)
            ("state-person-home-color", OK),
            ("state-device_tracker-home-color", OK),
            ("state-climate-cool-color", COOL),
            ("state-climate-heat-color", HEAT),
            ("state-climate-heat-cool-color", AMBER),
            ("state-climate-auto-color", OK),
            ("state-climate-dry-color", "#c9a06a"),
            ("state-climate-fan_only-color", "#86b3a8"),
            ("state-sun-above_horizon-color", DAYLIGHT),
            ("state-sun-below_horizon-color", "#8e98c4"),
            ("state-update-active-color", AMBER),
            ("state-sensor-battery-high-color", OK),
            ("state-sensor-battery-medium-color", AMBER),
            ("state-sensor-battery-low-color", ALERT),
        ]),
        ("Cards: glass — translucent, blurred, a hairline edge, 22 px corners", [
            ("ha-card-background", PANEL),
            ("ha-card-backdrop-filter", "blur(18px) saturate(140%)"),
            ("ha-card-border-color", HAIRLINE),
            ("ha-card-border-width", "0.5px"),
            ("ha-card-border-radius", "22px"),
            ("ha-card-box-shadow", "inset 0 1px 0 rgba(240, 231, 216, 0.05), 0 12px 32px rgba(0, 0, 0, 0.22)"),
            ("ha-card-header-color", INK),
            ("ha-card-header-font-family", DISPLAY),
            ("ha-card-header-font-size", "26px"),
            ("feature-border-radius", "14px"),
            ("ha-heading-card-title-font-size", "26px"),
            ("ha-heading-card-title-font-weight", "400"),
            ("ha-heading-card-title-line-height", "1.2"),
            ("ha-heading-card-subtitle-color", SECOND),
            ("ha-heading-card-subtitle-font-size", "12px"),
            ("ha-heading-card-subtitle-font-weight", "600"),
            ("ha-badge-size", "36px"),
        ]),
        ("Switches: iOS-sized (51 x 31), a gold track, a white knob", [
            ("ha-switch-width", "51px"),
            ("ha-switch-size", "31px"),
            ("ha-switch-thumb-size", "27px"),
            ("ha-switch-background-color", "rgba(120, 120, 128, 0.32)"),
            ("ha-switch-border-color", "transparent"),
            ("ha-switch-thumb-background-color", "#ffffff"),
            ("ha-switch-thumb-border-color", "transparent"),
            ("ha-switch-checked-background-color", LAMP),
            ("ha-switch-checked-border-color", LAMP),
            ("ha-switch-checked-thumb-background-color", "#ffffff"),
            ("ha-switch-checked-thumb-border-color", "transparent"),
            ("ha-switch-thumb-box-shadow", "0 3px 8px rgba(0, 0, 0, 0.18), 0 3px 1px rgba(0, 0, 0, 0.06)"),
        ]),
        ("Dialogs (more-info): the same glass, solid enough to read", [
            ("ha-dialog-surface-background", "rgba(27, 25, 19, 0.92)"),
            ("ha-dialog-surface-backdrop-filter", "blur(24px) saturate(150%)"),
            ("ha-dialog-border-radius", "28px"),
            ("mdc-dialog-scrim-color", "rgba(8, 7, 5, 0.6)"),
            ("ha-dialog-scrim-backdrop-filter", "blur(6px) brightness(70%)"),
        ]),
        ("The bar at the top and the sidebar", [
            ("app-header-background-color", "rgba(20, 18, 15, 0.72)"),
            ("app-header-backdrop-filter", "blur(20px) saturate(150%)"),
            ("app-header-text-color", INK),
            ("app-header-selection-bar-color", DAYLIGHT),
            ("app-header-border-bottom", "0.5px solid rgba(240, 231, 216, 0.08)"),
            ("app-theme-color", BG),                 # the phone's status bar
            ("sidebar-background-color", "#11100d"),
            ("sidebar-text-color", INK),
            ("sidebar-icon-color", "rgba(240, 231, 216, 0.56)"),
            ("sidebar-selected-text-color", DAYLIGHT),
            ("sidebar-selected-icon-color", DAYLIGHT),
        ]),
        ("Type: Instrument Sans for reading, Newsreader for headings (the italic face is 'Jarvis Display')", [
            ("ha-font-family-body", SANS),
            ("ha-font-family-longform", SANS),
            ("ha-font-family-heading", SERIF),
            ("ha-font-family-code", MONO),
            ("primary-font-family", SANS),
            ("paper-font-common-base_-_font-family", SANS),
            ("paper-font-common-code_-_font-family", MONO),
            ("mdc-typography-font-family", SANS),
            ("code-font-family", MONO),
        ]),
        ("Behind everything: a floor plan drawn faintly and turned a little, over a fine grain", [
            ("lovelace-background", background(plan)),
        ]),
    ]


# card-mod (top level: card-mod looks for these outside `modes`). Headings in the italic serif; the small subtitle
# headings as labels: capitals, tracked.
CARD_MOD = {
    "card-mod-theme": "Jarvis",
    "card-mod-card": (
        f"ha-card h2.heading {{ font-family: {DISPLAY}; letter-spacing: -0.01em; }}\n"
        "ha-card h3.heading { text-transform: uppercase; letter-spacing: 0.08em; }\n"),
    "card-mod-root": (
        f".main-title {{ font-family: {DISPLAY}; font-size: 28px; letter-spacing: -0.01em; }}\n"),
}


def q(v: str) -> str:
    """A YAML scalar, always quoted (theme values are strings; # and : must not surprise the parser)."""
    return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'


def theme_yaml(plan: str | None) -> str:
    out = ["# The Jarvis theme for Home Assistant. GENERATED by build.py: change build.py, not this file.",
           "# This one file is the whole theme: it goes in /config/themes/. The fonts are an optional extra (README).",
           "# Dark only: `modes` has no `light`. https://github.com/afacelessgod/ha-jarvis-theme",
           "Jarvis:"]
    for k, v in CARD_MOD.items():
        if "\n" in v:
            out.append(f"  {k}: |")
            out += [f"    {line}" for line in v.rstrip("\n").split("\n")]
        else:
            out.append(f"  {k}: {q(v)}")
    out.append("  modes:")
    out.append("    dark:")
    for title, pairs in dark_mode(plan):
        out.append(f"      # {title}")
        out += [f"      {k}: {q(v)}" for k, v in pairs]
    return "\n".join(out) + "\n"


def fonts_css() -> str:
    face = ('@font-face {{ font-family: "{fam}"; src: url("/local/jarvis/fonts/{file}.woff2?v={v}") format("woff2"); '
            'font-weight: {w}; font-style: {s}; font-stretch: {st}; font-display: swap; }}')
    return "\n".join([
        "/* The Jarvis theme's type (loaded by jarvis.js; the theme names these families). Generated by build.py. */",
        face.format(fam="Instrument Sans", file="InstrumentSans", v=V, w="400 700", s="normal", st="75% 100%"),
        face.format(fam="Newsreader", file="Newsreader", v=V, w="200 800", s="normal", st="normal"),
        face.format(fam="Newsreader", file="Newsreader-Italic", v=V, w="200 800", s="italic", st="normal"),
        "/* The italic under its own name, so a heading HA styles upright still shows the italic. */",
        face.format(fam="Jarvis Display", file="Newsreader-Italic", v=V, w="200 800", s="normal", st="normal"),
        "/* Home Assistant's page names Roboto for everything that doesn't ask for a font: the sidebar, the dialogs. */",
        "body { font-family: var(--ha-font-family-body, Roboto, Noto, sans-serif); }",
        "",
    ])


def fonts_js() -> str:
    """Loaded on every page (configuration.yaml: frontend: extra_module_url), so the sidebar, settings and dialogs
    get the fonts too. A dashboard resource only loads on some dashboards (the Overview didn't get it)."""
    return ("// The Jarvis theme's fonts on every Home Assistant page (configuration.yaml: frontend: extra_module_url).\n"
            "// Generated by build.py.\n"
            f'const href = "/local/jarvis/fonts.css?v={V}";\n'
            "if (!document.querySelector(`link[href=\"${href}\"]`)) {\n"
            '  const l = document.createElement("link");\n'
            '  l.rel = "stylesheet";\n'
            "  l.href = href;\n"
            "  document.head.appendChild(l);\n"
            "}\n")


def plan_svg(src: str) -> str:
    """A line drawing (one <svg> with a viewBox), turned -7 degrees about its centre, its lines at .085 opacity.
    The stroke colour is set here, so the drawing's own colours don't matter: draw it in anything."""
    m = re.search(r'viewBox="([^"]+)"', src)
    if not m:
        raise SystemExit("the plan SVG needs a viewBox")
    x, y, w, h = (float(n) for n in m.group(1).replace(",", " ").split())
    cx, cy = x + w / 2, y + h / 2
    a = math.radians(7)
    W, H = w * math.cos(a) + h * math.sin(a), w * math.sin(a) + h * math.cos(a)
    inner = src[src.index(">", src.index("<svg")) + 1:src.rindex("</svg>")]
    inner = re.sub(r">\s+<", "><", re.sub(r"<!--.*?-->", "", inner, flags=re.S)).strip()
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{cx - W / 2:.0f} {cy - H / 2:.0f} {W:.0f} {H:.0f}" '
            f'fill="none" stroke="#f0e6cc" stroke-linecap="round" stroke-linejoin="round">'
            f'<g opacity=".085" transform="rotate(-7 {cx:.1f} {cy:.1f})">{inner}</g></svg>')


def grain_png(strength: float = 0.04) -> bytes:
    """Light specks on a 96 px tile (seed 7, so it is the same every build), faint: a background layer has no
    opacity of its own, so the faintness is baked into the alpha."""
    rng = random.Random(7)
    n = 96
    px = bytearray()
    for _ in range(n * n):
        v = rng.random()
        a = int(min(255, max(0, (v - 0.5) * 2 * 255))) if v > 0.5 else 0
        px += bytes((240, round(a * strength)))
    raw = b"".join(b"\x00" + bytes(px[r * n * 2:(r + 1) * n * 2]) for r in range(n))
    chunk = lambda t, b: struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 4, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


# ── contrast (WCAG 2.x), so a colour change can't quietly make text unreadable ──────────────────────────────────────
def _channel(c: float) -> float:
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def luminance(hex_: str) -> float:
    r, g, b = (int(hex_.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _channel(r) + 0.7152 * _channel(g) + 0.0722 * _channel(b)


def contrast(fg: str, bg: str) -> float:
    a, b = sorted((luminance(fg), luminance(bg)), reverse=True)
    return (a + 0.05) / (b + 0.05)


# (what, foreground, background, the minimum it must reach). 4.5 = WCAG AA for body text; 3 = AA for icons, lines
# and large text. The card ground is PANEL_SOLID: the glass over the ground, before any wallpaper shows through.
PAIRS = [
    ("Text on the ground", INK, BG, 4.5),
    ("Text on a card", INK, PANEL_SOLID, 4.5),
    ("Secondary text on a card", SECOND, PANEL_SOLID, 4.5),
    ("Links and lit lamps on a card", DAYLIGHT, PANEL_SOLID, 4.5),
    ("Gold switches and sliders on a card", LAMP, PANEL_SOLID, 3.0),
    ("Text on a gold button", BG, LAMP, 4.5),
    ("Dim icons on a card", DIM, PANEL_SOLID, 3.0),
    ("Green (ok) on a card", OK, PANEL_SOLID, 3.0),
    ("Amber (warning) on a card", AMBER, PANEL_SOLID, 3.0),
    ("Red (error) on a card", ALERT, PANEL_SOLID, 3.0),
    ("Purple (named colour) on a card", "#ab93c2", PANEL_SOLID, 3.0),
    ("Pink (named colour) on a card", "#d68ea4", PANEL_SOLID, 3.0),
    ("Cooling on a card", COOL, PANEL_SOLID, 3.0),
    ("Heating on a card", HEAT, PANEL_SOLID, 3.0),
]


def contrast_table() -> str:
    rows = ["| Pair | Colours | Contrast | Needs |", "| --- | --- | ---: | ---: |"]
    for what, fg, bg, need in PAIRS:
        rows.append(f"| {what} | `{fg}` on `{bg}` | {contrast(fg, bg):.1f}:1 | {need:g}:1 |")
    return "\n".join(rows)


def read_plan(path: str | None) -> str | None:
    if path is None:
        return None
    with open(path, encoding="utf-8") as f:
        return plan_svg(f.read())


def outputs(plan_path: str | None) -> dict[str, bytes]:
    return {
        THEME_FILE: theme_yaml(read_plan(plan_path)).encode(),
        os.path.join(WWW, "fonts.css"): fonts_css().encode(),
        os.path.join(WWW, "jarvis.js"): fonts_js().encode(),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--plan", default=DEFAULT_PLAN, help="a line-drawing SVG for the background, or 'none'")
    ap.add_argument("--check", action="store_true", help="compare with the files on disk; write nothing")
    ap.add_argument("--contrast", action="store_true", help="print the contrast table and exit")
    args = ap.parse_args()

    if args.contrast:
        print(contrast_table())
        return 0
    plan = None if args.plan.lower() == "none" else args.plan
    files = outputs(plan)

    if args.check:
        stale = []
        for path, data in files.items():
            try:
                with open(path, "rb") as f:
                    same = f.read() == data
            except FileNotFoundError:
                same = False
            if not same:
                stale.append(os.path.relpath(path, HERE))
        print(f"checked {len(files)} generated files: {len(stale)} out of date")
        for p in stale:
            print(f"  {p} — run python3 build.py and commit it")
        return 1 if stale else 0

    os.makedirs(WWW, exist_ok=True)
    os.makedirs(os.path.dirname(THEME_FILE), exist_ok=True)
    for path, data in files.items():
        with open(path, "wb") as f:
            f.write(data)
        print(f"{os.path.relpath(path, HERE)}  {len(data):,} bytes")
    n = sum(len(p) for _, p in dark_mode(read_plan(plan)))
    print(f"theme: {n} variables in dark mode, {len(CARD_MOD)} card-mod keys")
    return 0


if __name__ == "__main__":
    sys.exit(main())
