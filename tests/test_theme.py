"""Checks that run without Home Assistant (python3 -m unittest). tools/fresh_ha.py is the one that needs it.

The theme is a long list of strings, so most mistakes are quiet ones: a colour change that makes text hard to read,
a typo in a variable name, a file the theme points at that isn't there, a generated file nobody rebuilt.
"""
from __future__ import annotations

import base64
import os
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from urllib.parse import unquote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import build  # noqa: E402

PLAN = build.read_plan(build.DEFAULT_PLAN)


def read(*parts: str) -> str:
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


try:
    import yaml
except ImportError:  # CI installs it; locally: pip install pyyaml
    yaml = None


class Contrast(unittest.TestCase):
    def test_every_pair_reads(self):
        for what, fg, bg, need in build.PAIRS:
            with self.subTest(what):
                self.assertGreaterEqual(round(build.contrast(fg, bg), 2), need, f"{what}: {fg} on {bg}")

    def test_contrast_maths(self):
        # WCAG's own end points: black on white is 21:1, a colour on itself is 1:1
        self.assertAlmostEqual(build.contrast("#000000", "#ffffff"), 21.0, places=2)
        self.assertAlmostEqual(build.contrast("#e2b86b", "#e2b86b"), 1.0, places=6)

    def test_readme_table_is_current(self):
        readme = read("README.md")
        self.assertIn(build.contrast_table(), readme, "README's contrast table is stale: python3 build.py --contrast")


class Ramps(unittest.TestCase):
    def test_ramps_run_dark_to_light(self):
        for name, ramp in (("gold", build.GOLD), ("warm", build.WARM)):
            lum = [build.luminance(ramp[k]) for k in sorted(ramp)]
            with self.subTest(name):
                self.assertEqual(lum, sorted(lum), f"the {name} ramp must get lighter from 05 to 95")
                self.assertEqual(sorted(ramp), ["05", "10", "20", "30", "40", "50", "60", "70", "80", "90", "95"])


class Variables(unittest.TestCase):
    def setUp(self):
        self.pairs = [kv for _, group in build.dark_mode(PLAN) for kv in group]

    def test_names_are_css_custom_property_names(self):
        for k, _ in self.pairs:
            self.assertRegex(k, r"^[a-z0-9][a-z0-9_-]*$", k)

    def test_no_name_twice(self):
        names = [k for k, _ in self.pairs]
        self.assertEqual(len(names), len(set(names)), sorted({n for n in names if names.count(n) > 1}))

    def test_values_are_plain_strings(self):
        for k, v in self.pairs:
            self.assertIsInstance(v, str, k)
            self.assertTrue(v.strip(), k)
            self.assertNotIn("\n", v, k)

    def test_background_is_pinned(self):
        # Home Assistant looks for the word "fixed" in lovelace-background to keep it still while the page scrolls
        for plan in (PLAN, None):
            bg = dict(p for _, g in build.dark_mode(plan) for p in g)["lovelace-background"]
            self.assertIn("fixed", bg.split(" "))
            self.assertEqual("image/svg+xml" in bg, plan is not None)

    def test_the_drawing_and_the_grain_travel_inside_the_theme(self):
        # Home Assistant's store copies themes/jarvis.yaml and nothing else, so the file must not point at others
        theme = read("themes", "jarvis.yaml")
        self.assertNotIn("/local/", theme)
        self.assertNotIn("http", re.sub(r"http://www\.w3\.org/2000/svg|https://github\.com/afacelessgod/ha-jarvis-theme", "", theme))
        bg = dict(p for _, g in build.dark_mode(PLAN) for p in g)["lovelace-background"]
        svg = unquote(re.search(r'url\("data:image/svg\+xml,([^"]+)"\)', bg).group(1))
        self.assertEqual(svg, PLAN.replace('"', "'"))
        self.assertEqual(ET.fromstring(svg).tag, "{http://www.w3.org/2000/svg}svg")
        png = base64.b64decode(re.search(r'url\("data:image/png;base64,([^"]+)"\)', bg).group(1))
        self.assertEqual(png, build.grain_png())

    def test_the_file_stays_small(self):
        # it is sent to every browser with every theme list
        self.assertLess(os.path.getsize(os.path.join(ROOT, "themes", "jarvis.yaml")), 24_000)


class Files(unittest.TestCase):
    def test_generated_files_are_current(self):
        stale = []
        for path, data in build.outputs(build.DEFAULT_PLAN).items():
            with open(path, "rb") as f:
                if f.read() != data:
                    stale.append(os.path.relpath(path, ROOT))
        self.assertEqual(stale, [], "run python3 build.py and commit the result")

    def test_every_local_url_has_its_file(self):
        text = "".join(read(p) for p in ("www/jarvis/fonts.css", "www/jarvis/jarvis.js"))
        urls = set(re.findall(r"/local/(jarvis/[^\"')?\s]+)", text))
        # fonts.css and the three fonts (jarvis.js itself is named in configuration.yaml)
        self.assertEqual(len(urls), 4, sorted(urls))
        for u in sorted(urls):
            self.assertTrue(os.path.isfile(os.path.join(ROOT, "www", u)), f"/local/{u} has no file in www/")

    def test_the_sidebar_and_the_dialogs_get_the_font_too(self):
        # they inherit it from Home Assistant's <body>, which names Roboto itself; no theme variable reaches that
        self.assertRegex(read("www", "jarvis", "fonts.css"), r"(?m)^body \{ font-family: var\(--ha-font-family-body")

    def test_fonts_have_their_licences(self):
        fonts = os.path.join(ROOT, "www", "jarvis", "fonts")
        for name in ("Newsreader", "InstrumentSans"):
            self.assertTrue(os.path.isfile(os.path.join(fonts, f"OFL-{name}.txt")), name)

    def test_grain_is_a_png(self):
        png = build.grain_png()
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(png, build.grain_png(), "the grain must be the same on every build")


class Plan(unittest.TestCase):
    def test_turns_any_line_drawing(self):
        svg = build.plan_svg('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 50"><path d="M0 0L100 50"/></svg>')
        self.assertIn('rotate(-7 50.0 25.0)', svg)
        self.assertIn('<path d="M0 0L100 50"/>', svg)

    def test_needs_a_viewbox(self):
        with self.assertRaises(SystemExit):
            build.plan_svg('<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0"/></svg>')

    def test_no_plan_leaves_only_the_grain(self):
        theme = build.outputs(None)[build.THEME_FILE].decode()
        self.assertNotIn("image/svg+xml", theme)
        self.assertIn("image/png", theme)

    def test_notes_in_the_drawing_stay_out_of_the_theme(self):
        self.assertIn("<!--", read("art", "plan.svg"))
        self.assertNotIn("<!--", PLAN)


@unittest.skipIf(yaml is None, "PyYAML not installed")
class Yaml(unittest.TestCase):
    def test_theme_loads_as_home_assistant_reads_it(self):
        doc = yaml.safe_load(read("themes", "jarvis.yaml"))
        self.assertEqual(list(doc), ["Jarvis"])
        theme = doc["Jarvis"]
        self.assertEqual(set(theme) - {"modes"}, set(build.CARD_MOD))
        self.assertEqual(list(theme["modes"]), ["dark"], "dark only: no light mode")
        dark = theme["modes"]["dark"]
        expected = dict(p for _, g in build.dark_mode(PLAN) for p in g)
        self.assertEqual(dark, expected)
        self.assertTrue(all(isinstance(v, str) for v in dark.values()))

    def test_example_dashboard_and_package_load(self):
        dash = yaml.safe_load(read("examples", "dashboard.yaml"))
        self.assertEqual(dash["views"][0]["type"], "sections")
        pkg = yaml.safe_load(read("examples", "demo_package.yaml"))
        self.assertEqual({s["name"] for s in pkg["scene"]}, {"Evening", "Sunset", "Bright", "Lights off"})


if __name__ == "__main__":
    unittest.main()
