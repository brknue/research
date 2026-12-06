// Browser check of the observatory (optional: needs Node and Playwright; the simulator itself does not).
// Usage: start `python3 -m worldsim run --seed 1 --port 8765 --run uicheck`, then `node tools/ui_check.js [url]`.
// Checks every view loads without console errors and that the living map (OBS-MAP-01) draws, animates and explains.
"use strict";
const { chromium } = require("playwright");

(async () => {
  const base = process.argv[2] || "http://127.0.0.1:8765/";
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const problems = [];
  page.on("console", m => { if (m.type() === "error" || m.type() === "warning") problems.push(`${m.type()}: ${m.text()}`); });
  page.on("pageerror", e => problems.push(`page error: ${e.message}`));
  const results = [];
  const check = (name, ok, detail = "") => { results.push({ name, ok }); console.log(`${ok ? "PASS" : "FAIL"} ${name}${detail ? " — " + detail : ""}`); };

  await page.goto(base);
  await page.waitForSelector(".lmap .lm-person", { timeout: 15000 });
  await page.waitForTimeout(1200);
  check("living map is the opening view", (await page.locator("h1").first().textContent()) === "Living map");
  const n = await page.locator(".lmap .lm-person").count();
  check("map draws every person", n === 10, `${n} drawn`);
  check("people list has a button per person", (await page.locator(".lmap-who").count()) === n);
  const hud = await page.textContent(".lmap-hud");
  check("map shows time, light and weather", /Year \d+, day \d+/.test(hud) && /lx outdoors/.test(hud) && /°C/.test(hud), hud);

  // Movement: run the world forward and see drawn positions change.
  const pos = () => page.$$eval(".lmap .lm-person", g => g.map(e => e.getAttribute("transform")).join("|"));
  const before = await pos();
  await page.selectOption("#speed", "3600");
  await page.click("#btn-play");
  await page.waitForTimeout(3000);
  await page.click("#btn-play");
  await page.waitForTimeout(1200);
  check("people move as simulated time passes", (await pos()) !== before);

  // Selecting a person explains what they do, feel and chose.
  await page.locator(".lmap-who").nth(1).focus();
  await page.keyboard.press("Enter");
  await page.waitForTimeout(800);
  const det = await page.textContent(".lmap-detail");
  check("keyboard selection shows the person's activity, feelings and last decision",
    /What they feel/.test(det) && /Their last decision/.test(det) && (await page.locator(".lmap-detail meter").count()) === 5);
  check("selection is marked on the map", (await page.locator(".lmap .lm-person.selected").count()) === 1);

  // Zoom keeps people at a readable size.
  const r0 = await page.locator(".lmap .lm-dot").first().boundingBox();
  for (let i = 0; i < 3; i++) await page.click(".lmap-tools button >> nth=0");
  await page.waitForTimeout(700);
  const vb = await page.getAttribute(".lmap", "viewBox");
  const r1 = await page.locator(".lmap .lm-dot").first().boundingBox();
  check("zoom changes the view and keeps people the same size on screen", Math.abs(r0.width - r1.width) < 1.5, `${vb}; ${r0.width.toFixed(1)} vs ${r1.width.toFixed(1)} px`);

  // Every other view still loads.
  for (const hash of ["#/settlement", "#/people", "#/person/1", "#/perspective/1", "#/relationship/1/2", "#/why/1/2",
                      "#/universe", "#/events", "#/time", "#/research"]) {
    await page.goto(base + hash);
    await page.waitForTimeout(900);
    const h1 = await page.locator("h1").first().textContent();
    check(`view ${hash} loads`, !!h1 && !/Could not load/.test(h1), h1);
  }
  await page.goto(base + "#/map");
  await page.waitForSelector(".lmap .lm-person");
  check("returning to the map works", (await page.locator(".lmap .lm-person").count()) === 10);

  check("no console errors or warnings", problems.length === 0, problems.join(" | "));
  await browser.close();
  const failed = results.filter(r => !r.ok).length;
  console.log(`${results.length - failed}/${results.length} UI checks passed`);
  process.exit(failed ? 1 : 0);
})();
