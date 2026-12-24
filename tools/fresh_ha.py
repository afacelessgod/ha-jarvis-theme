#!/usr/bin/env python3
"""Install the theme on a brand-new Home Assistant by following the README's steps, then check it really loaded.

    python3 -m venv /tmp/ha && /tmp/ha/bin/pip install homeassistant
    /tmp/ha/bin/python tools/fresh_ha.py --dir /tmp/fresh-ha [--one-file] [--demo] [--keep-running]

Run it with the Python that has Home Assistant installed (it uses that venv's `hass` and `aiohttp`). CI runs it on
every push. What it does, in order:
  1. lets Home Assistant write its own default configuration (`hass --script ensure_config`);
  2. follows the README: copies themes/jarvis.yaml, then the optional fonts in www/jarvis/ and their extra_module_url
     line. With --one-file it copies the way Home Assistant's store does: themes/jarvis/jarvis.yaml and nothing else;
  3. runs Home Assistant's own config check;
  4. starts Home Assistant and waits for it;
  5. checks every font file is served (not with --one-file), makes a throwaway owner account (a random password, saved only in
     <dir>/test-login.json, mode 600), and asks Home Assistant over its websocket whether the Jarvis theme loaded
     with every variable build.py wrote;
  6. makes Jarvis the default theme the way the README says (frontend.set_theme) and reads it back.
  7. with --demo: adds Home Assistant's demo devices and examples/demo_package.yaml, saves examples/dashboard.yaml
     as /the-flat and checks every entity it uses exists. --card-mod card-mod.js adds card-mod to it.
It prints how many checks passed and exits 1 if any failed. --keep-running leaves Home Assistant up at
http://127.0.0.1:8123 afterwards (for screenshots: tools/shoot.mjs).

On a Mac, Home Assistant's default set of integrations scans Bluetooth, and macOS stops a Python that does that
without permission; there the script swaps `default_config:` for the same list minus Bluetooth, USB and network
discovery. None of that touches the theme.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import build  # noqa: E402  (the theme's own builder: the expected variable count comes from it)

URL = "http://127.0.0.1:8123"
EXTRA = "  extra_module_url:\n    - /local/jarvis/jarvis.js?v=1\n"
# default_config's integrations (HA 2026.10) without the ones that touch Bluetooth, USB or the network on a Mac
MAC_SAFE = ["assist_pipeline", "conversation", "energy", "history", "logbook", "media_source", "mobile_app", "my",
            "sun", "webhook"]

checks: list[tuple[bool, str]] = []


def check(ok: bool, what: str) -> bool:
    checks.append((ok, what))
    print(("  ok    " if ok else "  FAIL  ") + what, flush=True)
    return ok


def get(path: str, token: str | None = None) -> tuple[int, bytes]:
    req = urllib.request.Request(URL + path, headers={"Authorization": f"Bearer {token}"} if token else {})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except (urllib.error.URLError, ConnectionError, TimeoutError):
        return 0, b""


def post(path: str, body: dict, token: str | None = None, form: bool = False) -> dict:
    import urllib.parse
    data = urllib.parse.urlencode(body).encode() if form else json.dumps(body).encode()
    headers = {"Content-Type": "application/x-www-form-urlencoded" if form else "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(URL + path, data=data, headers=headers), timeout=60) as r:
        return json.loads(r.read() or b"{}")


def readme_steps(config: str, demo: bool, one_file: bool) -> None:
    """The README's install steps, done literally."""
    themes = os.path.join(config, "themes", *(["jarvis"] if one_file else []))   # the store makes a folder per theme
    os.makedirs(themes, exist_ok=True)
    shutil.copy(os.path.join(ROOT, "themes", "jarvis.yaml"), os.path.join(themes, "jarvis.yaml"))
    if not one_file:
        shutil.copytree(os.path.join(ROOT, "www", "jarvis"), os.path.join(config, "www", "jarvis"), dirs_exist_ok=True)
    path = os.path.join(config, "configuration.yaml")
    text = open(path).read()
    anchor = "frontend:\n  themes: !include_dir_merge_named themes\n"
    check(anchor in text, "a new Home Assistant's configuration.yaml already loads the themes folder")
    if not one_file:
        text = text.replace(anchor, anchor + EXTRA)
    if sys.platform == "darwin":
        text = text.replace("default_config:\n", "".join(f"{d}:\n" for d in MAC_SAFE))
    if demo:   # Home Assistant's demo devices, plus the few things examples/dashboard.yaml needs on top of them
        text += "\ndemo:\n\nhomeassistant:\n  packages:\n    jarvis_demo: !include jarvis_demo.yaml\n"
        shutil.copy(os.path.join(ROOT, "examples", "demo_package.yaml"), os.path.join(config, "jarvis_demo.yaml"))
    open(path, "w").write(text)


async def websocket(token: str, messages: list[dict]) -> list[dict]:
    import aiohttp
    out = []
    async with aiohttp.ClientSession() as s, s.ws_connect(URL + "/api/websocket") as ws:
        await ws.receive_json()
        await ws.send_json({"type": "auth", "access_token": token})
        if (await ws.receive_json()).get("type") != "auth_ok":
            raise SystemExit("websocket auth failed")
        for i, m in enumerate(messages, 1):
            await ws.send_json(dict(m, id=i))
            while True:
                r = await ws.receive_json()
                if r.get("id") == i and r.get("type") == "result":
                    out.append(r)
                    break
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Install the theme on a fresh Home Assistant and check it loaded.")
    ap.add_argument("--dir", required=True, help="an empty folder to put the throwaway Home Assistant in")
    ap.add_argument("--one-file", action="store_true", help="install only themes/jarvis/jarvis.yaml, like the store")
    ap.add_argument("--demo", action="store_true", help="add Home Assistant's demo devices")
    ap.add_argument("--card-mod", metavar="FILE", help="with --demo: also add this card-mod.js (the serif headings)")
    ap.add_argument("--keep-running", action="store_true", help="leave Home Assistant running at the end")
    ap.add_argument("--wait", type=int, default=900, help="seconds to wait for the first start (default 900)")
    args = ap.parse_args()

    hass = os.path.join(os.path.dirname(sys.executable), "hass")
    config = os.path.join(os.path.abspath(args.dir), "config")
    if os.path.exists(os.path.join(config, "configuration.yaml")):
        raise SystemExit(f"{config} already has a configuration.yaml: give an empty folder")
    os.makedirs(config, exist_ok=True)
    version = subprocess.run([hass, "--version"], capture_output=True, text=True).stdout.strip()
    print(f"Home Assistant {version}, config in {config}")

    print("1. Home Assistant writes its own default configuration")
    subprocess.run([hass, "--script", "ensure_config", "--config", config], check=True, capture_output=True)
    check(os.path.exists(os.path.join(config, "configuration.yaml")), "configuration.yaml created")

    print("2. the README's steps")
    readme_steps(config, args.demo, args.one_file)
    files = [] if args.one_file else sorted(os.path.relpath(os.path.join(d, f), os.path.join(ROOT, "www"))
                   for d, _, fs in os.walk(os.path.join(ROOT, "www", "jarvis")) for f in fs)
    if args.one_file:
        check(not os.path.exists(os.path.join(config, "www")), "one file copied, no www folder")
    else:
        check(all(os.path.exists(os.path.join(config, "www", f)) for f in files), f"{len(files)} files copied to www/jarvis/")

    if args.card_mod:   # beside the config like any other file in www; step 7 names it as a dashboard resource
        os.makedirs(os.path.join(config, "www"), exist_ok=True)
        shutil.copy(args.card_mod, os.path.join(config, "www", "card-mod.js"))

    print("3. Home Assistant's config check")
    r = subprocess.run([hass, "--script", "check_config", "--config", config], capture_output=True, text=True)
    check(r.returncode == 0, "check_config passes" + ("" if r.returncode == 0 else ":\n" + r.stdout[-2000:]))

    print("4. start Home Assistant")
    ready = "/manifest.json" if args.one_file else "/local/jarvis/jarvis.js"
    log = open(os.path.join(args.dir, "hass.log"), "w")
    proc = subprocess.Popen([hass, "--config", config], stdout=log, stderr=subprocess.STDOUT,
                            start_new_session=True)
    try:
        t0 = time.monotonic()
        while time.monotonic() - t0 < args.wait:
            if proc.poll() is not None:
                break
            if get(ready)[0] == 200 and get("/api/onboarding")[0] == 200:
                break
            time.sleep(5)
        up = check(get(ready)[0] == 200, f"Home Assistant up and serving {ready} after {time.monotonic() - t0:.0f} s")
        if not up:
            print(open(os.path.join(args.dir, "hass.log")).read()[-3000:])
            return 1

        print("5. the files, an owner account, the theme")
        if files:
            served = sum(get(f"/local/{f}")[0] == 200 for f in files)
            check(served == len(files), f"{served} of {len(files)} files served under /local/jarvis/")
        password = secrets.token_urlsafe(18)
        auth = post("/api/onboarding/users", {"client_id": URL + "/", "name": "Demo", "username": "demo",
                                              "password": password, "language": "en"})
        tok = post("/auth/token", {"grant_type": "authorization_code", "code": auth["auth_code"],
                                   "client_id": URL + "/"}, form=True)
        access = tok["access_token"]
        for step in ("core_config", "analytics"):
            post(f"/api/onboarding/{step}", {}, access)
        post("/api/onboarding/integration", {"client_id": URL + "/", "redirect_uri": URL + "/?auth_callback=1"}, access)
        llat = asyncio.run(websocket(access, [{"type": "auth/long_lived_access_token", "client_name": "theme check",
                                               "lifespan": 30}]))[0]["result"]
        fd = os.open(os.path.join(args.dir, "test-login.json"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.write(fd, json.dumps({"username": "demo", "password": password, "token": llat}).encode())
        os.close(fd)
        check(True, "owner account made (login in test-login.json, mode 600)")

        themes = asyncio.run(websocket(llat, [{"type": "frontend/get_themes"}]))[0]["result"]
        jarvis = themes["themes"].get("Jarvis", {})
        want = sum(len(p) for _, p in build.dark_mode(build.read_plan(build.DEFAULT_PLAN)))
        have = len(jarvis.get("modes", {}).get("dark", {}))
        check(have == want, f"Home Assistant loaded the Jarvis theme: {have} of {want} dark-mode variables")
        check("/local/" not in json.dumps(jarvis), "nothing in the theme points at another file")
        check(all(k in jarvis for k in build.CARD_MOD), f"{len(build.CARD_MOD)} card-mod keys at the top level")

        print("6. Jarvis as everyone's default (frontend.set_theme)")
        asyncio.run(websocket(llat, [{"type": "call_service", "domain": "frontend", "service": "set_theme",
                                      "service_data": {"name": "Jarvis", "name_dark": "Jarvis"}}]))
        themes = asyncio.run(websocket(llat, [{"type": "frontend/get_themes"}]))[0]["result"]
        check(themes.get("default_theme") == themes.get("default_dark_theme") == "Jarvis",
              "the default theme reads back as Jarvis for light and dark devices")

        if args.demo:
            print("7. the example dashboard on the demo devices")
            import yaml   # Home Assistant's venv has PyYAML
            dash = yaml.safe_load(open(os.path.join(ROOT, "examples", "dashboard.yaml")))
            r = asyncio.run(websocket(llat, [
                {"type": "lovelace/dashboards/create", "url_path": "the-flat", "title": "The Flat",
                 "icon": "mdi:home-heart", "show_in_sidebar": True, "require_admin": False, "mode": "storage"},
                {"type": "lovelace/config/save", "url_path": "the-flat", "config": dash},
                {"type": "get_states"}]))
            check(r[1].get("success") is True, "examples/dashboard.yaml saved as /the-flat")
            if args.card_mod:
                asyncio.run(websocket(llat, [{"type": "lovelace/resources/create", "res_type": "module",
                                              "url": "/local/card-mod.js"}]))
            have = {s["entity_id"] for s in r[2]["result"]}
            used = set(re.findall(r"\b(?:entity|entity_id): ([a-z_]+\.[a-z0-9_]+)",
                                  open(os.path.join(ROOT, "examples", "dashboard.yaml")).read()))
            missing = sorted(used - have)
            check(not missing, f"{len(used) - len(missing)} of {len(used)} entities the dashboard uses exist"
                  + (f" (missing: {', '.join(missing)})" if missing else ""))
    finally:
        if not args.keep_running:
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=120)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)

    passed = sum(ok for ok, _ in checks)
    print(f"\n{passed} of {len(checks)} checks passed" + (f"; Home Assistant left running at {URL}" if args.keep_running else ""))
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
