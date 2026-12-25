# Jarvis, a theme for Home Assistant

[![checks](https://github.com/afacelessgod/ha-jarvis-theme/actions/workflows/ci.yml/badge.svg)](https://github.com/afacelessgod/ha-jarvis-theme/actions/workflows/ci.yml)
![Home Assistant 2026.12.3](https://img.shields.io/badge/Home%20Assistant-2026.12.3-18bcf2)
![MIT](https://img.shields.io/badge/licence-MIT-e2b86b)

A dark, warm theme for Home Assistant: a near-black ground, cream text, one lamp gold for anything that is on,
glass cards, and a floor plan drawn faintly behind everything.

<img src="docs/images/loop.webp" width="100%" alt="One Home Assistant dashboard in two halves: on the left as it comes, on the right dark and warm with the Jarvis theme. The line between them glows and moves away until the whole page has the theme. Somebody presses Sunset and three lamps turn orange, red and pink, then opens the lantern on a phone and makes it violet, and the page behind the phone turns violet too.">

*Home Assistant's own demo house, once as it comes and once with the theme.*

<p>
  <img src="docs/images/phone.jpg" width="250" alt="The same dashboard on a phone">
  <img src="docs/images/more-info-phone.jpg" width="250" alt="The heating dialog on a phone">
  <img src="docs/images/one-file-phone.jpg" width="250" alt="The theme with only its one file installed, in the phone's own font">
</p>

*Home Assistant 2026.12.3 with [my dashboard's layout](examples/dashboard.yaml). The big picture and the first two phones
have the optional fonts and headings. The phone on the right has the one file and nothing else.*

It is dark only. If you want a light mode too, look at
[Frosted Glass](https://github.com/wessamlauf/homeassistant-frosted-glass-themes) or
[Origami](https://github.com/hazymorning/origami).

## Why I made it

My flat runs on one server I call Jarvis. It has a voice, a 4K wall display and a phone remote, and those share one
look. Home Assistant does the actual switching, and every time I opened it on my phone it looked like it belonged to
somebody else. So I took the colours from my wall and made them into a theme.

## What it changes

![A dashboard in the Jarvis theme, on Home Assistant's demo devices](docs/images/desktop.jpg)

- **Every colour in the new interface.** Home Assistant draws almost everything from two colour ramps; the theme
  swaps them for a gold one and a warm grey one, and sets the older names too, for cards that still read those.
  190 variables in all.
- **Glass cards**: see-through, blurred, a hairline edge, 22 px corners. Menus and dialogs stay solid enough to read.
- **Switches** the size of an iPhone's, with a gold track.
- **A floor plan behind the dashboards**, turned 7° and drawn at 8.5 % over a fine grain. This one is made up; put your
  own there instead.
- **Fonts on every page**, Settings included, if you want them: Instrument Sans for reading, Newsreader in italic for
  headings. Without them the theme uses your device's own font.
- **Dark only.** It stays dark on a phone that is set to light mode.

## Install

### From the Marketplace

Home Assistant's Marketplace was called HACS before 2026.11. The steps are the same.

1. Open it, then the three dots at the top right → **Custom repositories**. Paste
   `https://github.com/afacelessgod/ha-jarvis-theme`, choose **Theme**, and add it.
2. Open **Jarvis** in the list and press **Download**.
3. Pick it: your profile (bottom left) → **Theme** → **Jarvis**. If it isn't in the list yet, run the action
   `frontend.reload_themes` once in Developer tools → Actions.

To make it everyone's default, run this once in Developer tools → Actions:

```yaml
action: frontend.set_theme
data:
  name: Jarvis
  name_dark: Jarvis
```

### By hand

Copy [`themes/jarvis.yaml`](themes/jarvis.yaml) to `/config/themes/jarvis.yaml` and run `frontend.reload_themes`. That one
file is the whole theme, the floor plan included. A new Home Assistant already reads the `themes` folder; if yours
doesn't, add this to `configuration.yaml` and restart:

```yaml
frontend:
  themes: !include_dir_merge_named themes
```

### The fonts and the serif headings (optional)

A theme can't carry fonts, so these are two extra steps.

1. Copy the folder `www/jarvis/` to `/config/www/jarvis/` and add the last two lines here, then restart Home Assistant.
   The small script loads the fonts on every page; a dashboard resource would only load them on some.
   ```yaml
   frontend:
     themes: !include_dir_merge_named themes
     extra_module_url:
       - /local/jarvis/jarvis.js?v=1
   ```
2. Install [card-mod](https://github.com/thomasloven/lovelace-card-mod) from the Marketplace. Home Assistant's heading
   card has no font setting a theme can reach, so the italic headings need it. Nothing else does.

## Make it yours

- **Your own floor plan**: `python3 build.py --plan your-plan.svg`, then copy `themes/jarvis.yaml` by hand. Any line
  drawing with a `viewBox` works; its colours don't matter, because the script recolours, turns and fades it.
  `--plan none` leaves only the grain. Before you put a picture of it online: a floor plan of a real flat can lead people
  to its address, which is why the one here is made up.
- **Colours**: they are all at the top of [`build.py`](build.py). Change one, run `python3 build.py`, and
  `python3 -m unittest` tells you if any text became hard to read. Only Python's standard library is needed.

## The dashboard in the pictures

[`examples/dashboard.yaml`](examples/dashboard.yaml) is the layout of the dashboard I use every day. The rooms are in
order, and in each room the things I touch most come first (counted from my Home Assistant logbook): scenes, then lights,
sound, the screen, the air and the robot. Here it is wired to Home Assistant's demo devices so it runs anywhere.
Paste it into a new dashboard's raw configuration editor and swap in your own devices. It uses built-in cards only,
so an update can't break it.

## How I checked it

- **On a fresh Home Assistant, from these steps alone.** [`tools/fresh_ha.py`](tools/fresh_ha.py) lets Home Assistant
  write its own first configuration, installs the theme, runs Home Assistant's config check, starts it, and then asks
  it whether the theme really loaded. It does that twice: once with the one file only, the way the Marketplace copies
  it, and once with the fonts. On 2026.12.3 every check passes both times. GitHub runs the same script on every push and
  every Monday, so I find out when a Home Assistant release breaks something.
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
  picture it prints what the page really used: the theme, the ground colour and the fonts that loaded.

## What it doesn't do

- There is no light mode.
- Serif headings need card-mod (above).
- A brightness slider takes the bulb's own colour. That's Home Assistant, not the theme: a pink bulb gives a pink
  slider.
- I have tested it on Home Assistant 2026.12.3 and 2026.10. Home Assistant renames its variables now and then, so if
  something looks wrong after an update, please open an issue with a screenshot.

## How Home Assistant reads a theme

I checked these in the frontend's source before relying on them, and the notes are at the top of
[`build.py`](build.py): a theme whose `modes` has only `dark` is always dark; nearly every colour comes from the
`--ha-color-primary-*` and `--ha-color-neutral-*` ramps; and card-mod only reads its styles from the top level of a
theme, outside `modes`.

## Credits and licence

The fonts are [Newsreader](https://github.com/productiontype/Newsreader) by Production Type and
[Instrument Sans](https://github.com/Instrument/instrument-sans) by Instrument, both under the SIL Open Font License
1.1 (the licence files sit next to the fonts). Everything else is under the [MIT licence](LICENSE).

I build with AI tools. The look, the decisions and the months of living with it are mine.
