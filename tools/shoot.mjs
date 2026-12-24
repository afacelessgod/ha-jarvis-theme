// Screenshots of Home Assistant pages with headless Chrome — how the pictures in the README were made.
// It only opens pages (and, if asked, one more-info dialog): no action is called and nothing is switched.
//
//   node tools/shoot.mjs <outdir> <token-file> <path>[@phone|@desktop|@both][#more-info=<entity_id>] ...
//     e.g. node tools/shoot.mjs docs/images ~/.ha-token the-flat/home@both "the-flat/home@phone#more-info=climate.hvac"
//
//   HA_URL       Home Assistant's address (default http://127.0.0.1:8123)
//   CHROME       path to Chrome or Chromium (default: Google Chrome on macOS)
//   FORCE_THEME  a theme name to use in this browser only (default: none, so the page shows your default theme)
//   REFUSE       comma-separated words that must not be in a picture (your street, say): a page showing one
//                is not saved
//
// The token (a long-lived access token: your profile → Security) is read from a file and never printed; the page
// gets it as Home Assistant's own stored login. Phone: 393 x 852 at 3x, the whole page as one tall picture;
// desktop: 1440 x 900 at 2x. Each line it prints says what the page really used: the theme, the background colour
// and the fonts that loaded.
import { spawn } from "node:child_process";
import { mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const [out, tokenFile, ...targets] = process.argv.slice(2);
if (!out || !tokenFile || !targets.length) {
  console.error("usage: node tools/shoot.mjs <outdir> <token-file> <path>[@phone|@desktop|@both][#more-info=<entity>] ...");
  process.exit(2);
}
const HA = (process.env.HA_URL || "http://127.0.0.1:8123").replace(/\/$/, "");
const CHROME = process.env.CHROME || "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const REFUSE = (process.env.REFUSE || "").split(",").map((s) => s.trim()).filter(Boolean);
const PORT = 9446, PROFILE = join(tmpdir(), `ha-shoot-${process.pid}`);
const token = readFileSync(tokenFile, "utf8").trim();
mkdirSync(out, { recursive: true });

const chrome = spawn(CHROME, [
  "--headless=new", `--remote-debugging-port=${PORT}`, `--user-data-dir=${PROFILE}`, "--hide-scrollbars",
  "--disable-features=LocalNetworkAccessChecks,PrivateNetworkAccessSendPreflights", "--mute-audio", "about:blank"],
  { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const DEVICES = {
  phone: { width: 393, height: 852, deviceScaleFactor: 3, mobile: true,
           ua: "Mozilla/5.0 (iPhone; CPU iPhone OS 18_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Mobile/15E148 Safari/604.1" },
  desktop: { width: 1440, height: 900, deviceScaleFactor: 2, mobile: false,
             ua: "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36" },
};

// every text node, shadow roots included: Home Assistant's page is almost all shadow DOM
const DEEP_TEXT = `(() => { const out = []; const walk = (root) => { const w = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
  for (let n = w.currentNode; n; n = w.nextNode()) { if (n.nodeType === 3) out.push(n.nodeValue); else if (n.shadowRoot) walk(n.shadowRoot); } };
  walk(document.documentElement); return out.join(" "); })()`;

// what the page is really wearing
const FACTS = `document.fonts.ready.then(() => { const ha = document.querySelector("home-assistant");
  const css = getComputedStyle(ha || document.documentElement);
  return { theme: ha?.hass?.themes?.theme || "?",
           ground: css.getPropertyValue("--primary-background-color").trim(),
           fonts: [...new Set([...document.fonts].filter((f) => f.status === "loaded").map((f) => f.family.replace(/"/g, "") + (f.style === "italic" ? " italic" : "")))].join(", ") || "none" }; })`;

let failed = 0;
try {
  let page;
  for (let i = 0; i < 60 && !page; i++) {
    try { page = (await (await fetch(`http://127.0.0.1:${PORT}/json`)).json()).find((t) => t.type === "page"); }
    catch { await sleep(250); }
  }
  if (!page) throw new Error(`Chrome did not start (CHROME=${CHROME})`);
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((r) => ws.addEventListener("open", r, { once: true }));
  let n = 0;
  const pending = new Map();
  ws.addEventListener("message", (e) => { const m = JSON.parse(e.data); if (pending.has(m.id)) { pending.get(m.id)(m.result || m.error || {}); pending.delete(m.id); } });
  const call = (method, params = {}) => new Promise((r) => { n += 1; pending.set(n, r); ws.send(JSON.stringify({ id: n, method, params })); });
  const evaluate = async (expression) => (await call("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true })).result?.value;

  await call("Page.enable");
  const tokens = { hassUrl: HA, clientId: HA + "/", access_token: token, token_type: "Bearer", expires_in: 1800,
                   refresh_token: "", expires: Date.now() + 365 * 864e5 };
  const theme = process.env.FORCE_THEME
    ? `localStorage.setItem('selectedTheme', ${JSON.stringify(JSON.stringify({ theme: process.env.FORCE_THEME, dark: true }))});` : "";
  await call("Page.addScriptToEvaluateOnNewDocument", { source:
    `try{localStorage.setItem('hassTokens', ${JSON.stringify(JSON.stringify(tokens))});${theme}}catch(e){}` });

  for (const t of targets) {
    const [where, moreInfo] = t.split("#more-info=");
    const [path, which = "both"] = where.split("@");
    for (const dev of which === "both" ? ["phone", "desktop"] : [which]) {
      const d = DEVICES[dev];
      await call("Emulation.setDeviceMetricsOverride", { width: d.width, height: d.height, deviceScaleFactor: d.deviceScaleFactor, mobile: d.mobile });
      await call("Emulation.setUserAgentOverride", { userAgent: d.ua });
      await call("Page.navigate", { url: `${HA}/${path}` });
      await sleep(9000);                                                     // connect, load cards and fonts
      if (moreInfo) {
        await evaluate(`document.querySelector("home-assistant").dispatchEvent(new CustomEvent("hass-more-info",
          { detail: { entityId: ${JSON.stringify(moreInfo)} }, bubbles: true, composed: true }))`);
        await sleep(2500);
      }
      const facts = (await evaluate(FACTS)) || {};
      const text = (await evaluate(DEEP_TEXT)) || "";
      const leak = REFUSE.filter((p) => text.includes(p));
      const name = `${path.replace(/[/?#=&]+/g, "_")}${moreInfo ? "-" + moreInfo.replace(/\./g, "_") : ""}-${dev}`;
      if (leak.length) { console.log(name, "NOT SAVED: shows", leak); failed += 1; continue; }
      // the whole page on a phone: grow the viewport to the dashboard's scroll height (a dialog stays one screen)
      let tall = d.height;
      if (dev === "phone" && !moreInfo) {
        const h = await evaluate(`(() => { let m = document.documentElement.scrollHeight; const walk = (r) => r.querySelectorAll("*").forEach(e => {
            if (e.scrollHeight > e.clientHeight + 4 && getComputedStyle(e).overflowY.match(/auto|scroll/)) m = Math.max(m, e.scrollHeight + e.getBoundingClientRect().top);
            if (e.shadowRoot) walk(e.shadowRoot); }); walk(document); return Math.ceil(m); })()`);
        tall = Math.min(Math.max(h || d.height, d.height), 6000);
        if (tall > d.height) {
          await call("Emulation.setDeviceMetricsOverride", { width: d.width, height: tall, deviceScaleFactor: d.deviceScaleFactor, mobile: d.mobile });
          await sleep(2500);
        }
      }
      const shot = await call("Page.captureScreenshot", { format: "jpeg", quality: 88 });
      if (!shot.data) { console.log(name, "FAILED: no picture"); failed += 1; continue; }
      writeFileSync(`${out}/${name}.jpg`, Buffer.from(shot.data, "base64"));
      console.log(`${name}.jpg  ${d.width}x${tall}  theme=${facts.theme}  ground=${facts.ground}  fonts: ${facts.fonts}`);
    }
  }
  ws.close();
} finally {
  chrome.kill();
  await sleep(500);
  rmSync(PROFILE, { recursive: true, force: true, maxRetries: 10, retryDelay: 200 });
}
process.exit(failed ? 1 : 0);
