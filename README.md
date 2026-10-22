# Jarvis, a theme for Home Assistant

[![checks](https://github.com/afacelessgod/ha-jarvis-theme/actions/workflows/ci.yml/badge.svg)](https://github.com/afacelessgod/ha-jarvis-theme/actions/workflows/ci.yml)
![Home Assistant 2026.10](https://img.shields.io/badge/Home%20Assistant-2026.10-18bcf2)
![MIT](https://img.shields.io/badge/licence-MIT-e2b86b)

A dark, warm theme for Home Assistant: a near-black ground, cream text, one lamp gold for anything that is on,
glass cards, and a floor plan drawn faintly behind everything.

![My own Home Assistant in the Jarvis theme](docs/images/my-flat-desktop.jpg)

<p>
  <img src="docs/images/my-flat-phone.jpg" width="250" alt="My dashboard on my phone">
  <img src="docs/images/demo-phone.jpg" width="250" alt="The same layout on a fresh Home Assistant's demo devices">
  <img src="docs/images/demo-more-info-phone.jpg" width="250" alt="A more-info dialog in the theme">
</p>

*A fresh Home Assistant running its demo devices, with the layout in [`examples/dashboard.yaml`](examples/dashboard.yaml).*

## Why I made it

My flat runs on one home server I call Jarvis. It has a voice, a 4K wall display and a phone remote, and those share
one look. Home Assistant, which does the actual switching, looked like a different app every time I opened it on my
phone. So I took the colours and fonts from my wall and my remote and made them into one Home Assistant theme.

If something doesn't work on your setup, an issue with a
screenshot helps me a lot.

## What it changes

- **Every colour in the new interface.** Home Assistant draws almost everything from two colour ramps; the theme
  swaps them for a gold one and a warm grey one, and sets the older names too, for cards that still read those.
  190 variables in all.
- **Glass cards**: see-through, blurred, a hairline edge, 22 px corners. Menus and dialogs stay solid enough to read.
- **Switches** the size of an iPhone's, with a gold track.
- **Fonts on every page**, Settings included: Instrument Sans for reading, Newsreader in italic for headings.
- **A floor plan behind the dashboards**, turned 7° and drawn at 8.5 % over a fine grain. It is made up; you can put yours there instead.
- **Dark only.** It stays dark on a phone that is set to light mode.

## Install

About five minutes. Works the same on Home Assistant OS, Container and Core; I tested it on 2026.10.2.

1. Copy two things into your config folder (the one with `configuration.yaml`), with the File editor or Samba
   add-on, or `scp`:
   - `themes/jarvis.yaml` → `/config/themes/jarvis.yaml`
   - the folder `www/jarvis/` → `/config/www/jarvis/`
2. In `configuration.yaml`, add `extra_module_url` under `frontend:`. A new Home Assistant already has the first
   two lines:
   ```yaml
   frontend:
     themes: !include_dir_merge_named themes
     extra_module_url:
       - /local/jarvis/jarvis.js?v=1
   ```
   That small script loads the fonts on every page. A dashboard resource would only load them on some dashboards.
3. Restart Home Assistant once (Settings → System → power icon → Restart Home Assistant). Home Assistant only serves
   `/config/www` if the folder was there when it started, and it reads `extra_module_url` at start.
4. Pick it: your profile (bottom left) → Theme → Jarvis. To make it everyone's default, run this once in Developer
   tools → Actions:
   ```yaml
   action: frontend.set_theme
   data:
     name: Jarvis
     name_dark: Jarvis
   ```
5. Optional: [card-mod](https://github.com/thomasloven/lovelace-card-mod) puts the headings in the italic serif.
   Home Assistant's heading card has no font setting a theme can reach, so without card-mod they stay in
   Instrument Sans and nothing else changes.

To update, copy the files again and run the action `frontend.reload_themes`.

## Make it yours

- **Your own floor plan**: `python3 build.py --plan your-plan.svg`, then copy `www/jarvis/plan.svg` again. Any line
  drawing with a `viewBox` works; its colours don't matter, because the script recolours, turns and fades it.
  `--plan none` leaves only the grain.
- **Colours**: they are all at the top of [`build.py`](build.py). Change one, run `python3 build.py`, and
  `python3 -m unittest` tells you if any text became hard to read. Only Python's standard library is needed.

## The dashboard in the pictures

[`examples/dashboard.yaml`](examples/dashboard.yaml) is the layout of the dashboard I use every day. The rooms are in
order, and in each room the things I touch most come first (counted from my Home Assistant logbook): scenes, then lights,
sound, the screen, the air and the robot. Here it is wired to Home Assistant's demo devices so it runs anywhere.
Paste it into a new dashboard's raw configuration editor and swap in your own devices. It uses built-in cards only,
so an update can't break it.

![The example dashboard on a fresh Home Assistant's demo devices](docs/images/demo-desktop.jpg)

## How I checked it

- **On a fresh Home Assistant, from these steps alone.** [`tools/fresh_ha.py`](tools/fresh_ha.py) lets Home Assistant
  write its own first configuration, follows the install steps above, runs Home Assistant's config check, starts it,
  and then asks it whether the theme really loaded. On 2026.10.2 all its checks pass: 9 of 9 files served, 190 of
  190 variables loaded, the default theme reads back as Jarvis. CI runs the same script on every push.
- **Contrast**, measured with the WCAG formula (`python3 build.py --contrast`). A test fails if any pair drops below
  its minimum: 4.5:1 for text, 3:1 for icons and controls.

| Pair | Colours | Contrast | Needs |
| --- | --- | ---: | ---: |
| Text on the ground | `#f0e7d8` on `#14120f` | 15.2:1 | 4.5:1 |
| Text on a card | `#f0e7d8` on `#1b1913` | 14.3:1 | 4.5:1 |
| Secondary text on a card | `#a39780` on `#1b1913` | 6.1:1 | 4.5:1 |
| Links and lit lamps on a card | `#ffd9a0` on `#1b1913` | 13.1:1 | 4.5:1 |
| Gold switches and sliders on a card | `#e2b86b` on `#1b1913` | 9.5:1 | 3:1 |
| Text on a gold button | `#14120f` on `#e2b86b` | 10.1:1 | 4.5:1 |
| Dim icons on a card | `#8a7f6d` on `#1b1913` | 4.5:1 | 3:1 |
| Green (ok) on a card | `#7fae86` on `#1b1913` | 6.9:1 | 3:1 |
| Amber (warning) on a card | `#d8a24a` on `#1b1913` | 7.7:1 | 3:1 |
| Red (error) on a card | `#e0654a` on `#1b1913` | 5.1:1 | 3:1 |
| Purple (named colour) on a card | `#ab93c2` on `#1b1913` | 6.4:1 | 3:1 |
| Pink (named colour) on a card | `#d68ea4` on `#1b1913` | 6.9:1 | 3:1 |
| Cooling on a card | `#9cc0dc` on `#1b1913` | 9.2:1 | 3:1 |
| Heating on a card | `#e5a067` on `#1b1913` | 8.0:1 | 3:1 |

- **Size**: the three fonts are cut down to Latin letters, 370 KB instead of 1.14 MB.
- **The pictures** come from [`tools/shoot.mjs`](tools/shoot.mjs), headless Chrome on that fresh install. For each
  picture it prints what the page actually used: theme Jarvis, ground `#14120f`, Instrument Sans loaded.

## What it doesn't do

- There is no light mode.
- Serif headings need card-mod (above).
- A brightness slider takes the bulb's own colour. That's Home Assistant, not the theme: a pink bulb gives a pink
  slider.
- I haven't tried installing it through HACS yet.
- I have only tested it on Home Assistant 2026.10. Home Assistant renames its variables now and then, so if
  something looks wrong after an update, please open an issue.

## How Home Assistant reads a theme

I checked these in the frontend's source before relying on them, and the notes are at the top of
[`build.py`](build.py): a theme whose `modes` has only `dark` is always dark; nearly every colour comes from the
`--ha-color-primary-*` and `--ha-color-neutral-*` ramps; and card-mod only reads its styles from the top level of a
theme, outside `modes`.

## Credits and licence

The fonts are [Newsreader](https://github.com/productiontype/Newsreader) by Production Type and
[Instrument Sans](https://github.com/Instrument/instrument-sans) by Instrument, both under the SIL Open Font License
1.1 (the licence files sit next to the fonts). Everything else is mine, under the [MIT licence](LICENSE).
