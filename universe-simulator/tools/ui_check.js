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
  // At night everyone may be asleep, so keep the world running (up to 15 real seconds) until someone moves.
  await page.click("#btn-play");
  let moved = false;
  for (let i = 0; i < 15 && !moved; i++) { await page.waitForTimeout(1000); moved = (await pos()) !== before; }
  await page.click("#btn-play");
  await page.waitForTimeout(1200);
  check("people move as simulated time passes", moved);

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

  // Universe in 3D (OBS-COSMOS-01): three scales drawn on a canvas, turning with the pointer.
  const canvasSig = () => page.$eval("canvas.cosmos", c => {
    const copy = document.createElement("canvas"); copy.width = c.width; copy.height = c.height;
    const cc = copy.getContext("2d", { willReadFrequently: true }); cc.drawImage(c, 0, 0);
    const d = cc.getImageData(0, 0, c.width, c.height).data; let h = 0, lit = 0;
    for (let i = 0; i < d.length; i += 4) { h = (h * 31 + d[i] + 7 * d[i + 1] + 13 * d[i + 2]) | 0; if (d[i] + d[i + 1] + d[i + 2] > 240) lit++; }
    return { h, lit }; });
  await page.goto(base + "#/cosmos");
  await page.waitForSelector("canvas.cosmos");
  const cz = await page.evaluate(() => get("cosmos"));
  if (cz.origins) {
    await page.waitForFunction(() => /individual stars shine/.test(document.querySelector(".cosmos-info").textContent), null, { timeout: 120000 });
    await page.waitForTimeout(500);
    const dbg = await page.evaluate(() => Cosmos.debug());
    check("region draws every star of the origins region", dbg.level === "region" && dbg.bodies === cz.region.stars.length, `${dbg.bodies} of ${cz.region.stars.length}`);
    const s0 = await canvasSig();
    check("region canvas shows stars", s0.lit > 50, `${s0.lit} bright pixels`);
    const box = await page.locator("canvas.cosmos").boundingBox();
    await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    await page.mouse.down(); await page.mouse.move(box.x + box.width / 2 + 120, box.y + box.height / 2 + 40, { steps: 6 }); await page.mouse.up();
    await page.mouse.move(box.x + 5, box.y + box.height - 5);
    await page.waitForTimeout(300);
    check("dragging turns the region", (await canvasSig()).h !== s0.h);
  } else {
    check("without origins the view says how to get a region", /--from-origins/.test(await page.textContent(".cosmos-info")));
  }
  await page.click(".cosmos-levels button[data-level=system]");
  await page.waitForTimeout(500);
  const sysTxt = await page.textContent(".cosmos-info");
  check("system level describes the star and the home planet's year", /Home planet:/.test(sysTxt) && sysTxt.includes(cz.system.planets[0].year_days.toFixed(1)), sysTxt.slice(0, 120));
  check("system level draws each planet", (await page.evaluate(() => Cosmos.debug().bodies)) === cz.system.planets.length);
  await page.click(".cosmos-levels button[data-level=planet]");
  await page.waitForTimeout(700);
  const pz = await page.evaluate(async () => ({ g: (await get("cosmos")).planet, d: Cosmos.debug() }));
  const drawnElev = Math.asin(pz.d.siteSunDot) * 180 / Math.PI;
  check("globe lights the settlement as the sky model does (star elevation)", Math.abs(drawnElev - pz.g.sun_elevation_deg) < 2,
        `drawn ${drawnElev.toFixed(2)}° vs model ${pz.g.sun_elevation_deg}°`);
  if (cz.origins) {   // ASTRO-GRAV-01, ASTRO-TIDE-01: the panel states the provenance's gravity and locking times
    const info = await page.textContent(".cosmos-info");
    const gtxt = pz.g.surface_gravity_ms2 ? pz.g.surface_gravity_ms2.toFixed(1) : null;
    check("planet panel gives the surface gravity and the three tidal locking times",
          gtxt !== null && info.includes(`about ${gtxt} m/s²`) && /under three published sets/.test(info) &&
          (info.match(/\((short|middle|long)\)/g) || []).length === 3, info.slice(info.indexOf("Surface"), info.indexOf("Surface") + 260));
  }
  const g0 = await canvasSig();
  await page.locator("canvas.cosmos").focus();
  for (let i = 0; i < 5; i++) await page.keyboard.press("ArrowLeft");
  await page.waitForTimeout(300);
  check("arrow keys turn the globe", (await canvasSig()).h !== g0.h);
  await page.screenshot({ path: process.env.UI_SHOT_DIR ? process.env.UI_SHOT_DIR + "/cosmos_planet.png" : "/dev/null" }).catch(() => {});

  // Globe surface (OBS-GLOBE-01): the settlement is on land, cloud cover is today's weather, and ice lies exactly
  // where the climate profile is below the ice threshold (also for a copy of the profile made 15 degrees colder).
  const tz = pz.d.terrain || (await page.evaluate(() => Cosmos.debug().terrain));
  check("globe puts the settlement on land, with about a third of the surface land", tz.siteLand && Math.abs(tz.landFraction - 0.32) < 0.01, `land ${tz.landFraction.toFixed(3)}`);
  check("globe cloud cover is the settlement's cloud fraction", Math.abs(tz.cloudCover - pz.g.cloud_fraction) < 0.01, `${tz.cloudCover.toFixed(3)} vs ${pz.g.cloud_fraction}`);
  const iceEdge = prof => { const i = prof.findIndex(t => t < pz.g.climate.ice_threshold_c); return i < 0 ? 1 : i / prof.length; };
  check("sea ice starts where the climate model's ice line is", Math.abs(tz.oceanIceMin - Math.min(1, pz.g.climate.ice_line_sinlat)) < 0.02,
        `drawn from sin(lat) ${tz.oceanIceMin.toFixed(3)}, model ${pz.g.climate.ice_line_sinlat}`);
  const seeds = await page.evaluate(g => [1, 2, 3, 4, 5, 6, 7, 8].map(k => Cosmos.terrainStats({ ...g, terrain_seed: k * 7919 }).siteLand), pz.g);
  check("for eight other terrain seeds the settlement is also on land", seeds.every(Boolean), seeds.join(","));
  const cold = { ...pz.g, climate: { ...pz.g.climate, profile_c: pz.g.climate.profile_c.map(t => t - 15) } };
  const tc = await page.evaluate(g => Cosmos.terrainStats(g), cold);
  check("a colder profile moves the drawn ice to its own threshold crossing", Math.abs(tc.oceanIceMin - iceEdge(cold.climate.profile_c)) < 0.02 && tc.oceanIceMin < tz.oceanIceMin,
        `drawn ${tc.oceanIceMin.toFixed(3)}, expected ${iceEdge(cold.climate.profile_c).toFixed(3)}`);

  // Galaxy (OBS-GALAXY-01): built from the published values the server sends.
  await page.click(".cosmos-levels button[data-level=galaxy]");
  await page.waitForTimeout(700);
  const gd = await page.evaluate(() => Cosmos.debug());
  check("galaxy draws the published number of globular clusters and a disk of points", gd.galaxy.objects.globular === cz.galaxy.globular_clusters && gd.galaxy.points > 10000,
        `${gd.galaxy.objects.globular} globular clusters, ${gd.galaxy.points} points`);
  check("galaxy is labelled illustrative", /illustrative/i.test(await page.textContent(".cosmos-info")));

  // Performance (OBS-COSMOS-01): a still view is not redrawn, and drawing while dragging stays fast at every level.
  for (const lv of ["galaxy", "region", "system", "planet"]) {
    if (lv === "region" && !cz.origins) continue;
    await page.click(`.cosmos-levels button[data-level=${lv}]`);
    if (lv !== "galaxy") await page.selectOption(".cosmos-bar select", lv === "region" ? "0" : "follow");
    await page.waitForTimeout(600);
    const bb = await page.locator("canvas.cosmos").boundingBox();
    await page.evaluate(() => Cosmos.resetStats());
    await page.mouse.move(bb.x + bb.width / 2, bb.y + bb.height / 2); await page.mouse.down();
    for (let i = 0; i < 40; i++) await page.mouse.move(bb.x + bb.width / 2 + 150 * Math.sin(i / 6), bb.y + bb.height / 2 + 40 * Math.cos(i / 7));
    await page.mouse.up(); await page.mouse.move(bb.x + 2, bb.y + bb.height - 2);
    const dd = await page.evaluate(() => Cosmos.debug());
    check(`${lv}: drawing while dragging averages under 12 ms a frame`, dd.drawMs !== null && dd.drawMs < 12, `${dd.drawMs && dd.drawMs.toFixed(1)} ms mean, ${dd.drawMsP95 && dd.drawMsP95.toFixed(1)} ms p95, ${dd.frames} frames`);
    await page.waitForTimeout(400);
    await page.evaluate(() => Cosmos.resetStats());
    await page.waitForTimeout(2000);
    const idle = (await page.evaluate(() => Cosmos.debug())).frames;
    check(`${lv}: a still view is not redrawn (at most the world clock's updates)`, idle <= 3, `${idle} frames drawn in 2 s`);
  }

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
