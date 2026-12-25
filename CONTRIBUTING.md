# If you want to help

**A card that looks wrong** is the most useful thing you can tell me, because I only see my own dashboards. There is
[a form for it](https://github.com/afacelessgod/ha-jarvis-theme/issues/new/choose). A picture says more than a description.

**Changing something?** `themes/jarvis.yaml` and the files in `www/` are made by a program, so please change `build.py`
and let it write them. It needs nothing but Python:

```bash
python3 build.py            # writes the theme
python3 -m unittest         # measures the contrast and checks that nothing was forgotten
```

I don't plan a light version. [Frosted Glass](https://github.com/wessamlauf/homeassistant-frosted-glass-themes) and
[Origami](https://github.com/hazymorning/origami) have good ones.
