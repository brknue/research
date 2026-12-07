// Universe in 3D (rules OBS-COSMOS-01, OBS-GALAXY-01, OBS-GLOBE-01): an illustrative galaxy built from
// published Milky Way structure, then the origins region, the home star system and the planet, drawn from model
// state with a small perspective renderer on a 2D canvas (no external code or images). Observer view only: nothing
// here is sent to the world. Uses el(), get(), fmt() and label() from app.js.
//
// Performance (OBS-COSMOS-01): a frame is drawn only when something changed (camera, data, hover, animation); stars
// are cached sprites drawn with drawImage; point clouds are batched one path per colour; the globe image is cached
// and recomputed only when the camera or the star direction changes, at reduced resolution while dragging.
"use strict";

const Cosmos = (() => {
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const G = 4.30091e-3;            // pc (km/s)^2 / Msun
  const KMS_PC_MYR = 1.0227122;    // 1 km/s in pc / Myr
  const TAU = 2 * Math.PI;
  let st = null;

  const LEVELS = [["galaxy", "Galaxy (illustrative)"], ["region", "Region of stars"], ["system", "Star system"], ["planet", "Planet"]];
  const SPEEDS = {
    galaxy: [["0", "Still"], ["spin", "Turn the camera slowly"]],
    region: [["0", "Still (as at the origins time)"], ["1", "Preview: 1 million years per second"], ["10", "Preview: 10 million years per second"]],
    system: [["follow", "Follow the world clock"], ["10", "Preview: 10 days per second"], ["365", "Preview: 1 year per second"]],
    planet: [["follow", "Follow the world clock"], ["0.25", "Preview: 6 hours per second"], ["1", "Preview: 1 day per second"]],
  };

  // ------------------------------------------------------------ small helpers
  function mulberry32(a) {
    return () => { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  }
  function gauss(r) { let u = 0; while (!u) u = r(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(TAU * r()); }
  function expo(r, scale) { let u = 0; while (!u) u = r(); return -scale * Math.log(u) * (r() < 0.5 ? -1 : 1); }
  function rgb(hex) { const n = parseInt(hex.slice(1), 16); return [n >> 16 & 255, n >> 8 & 255, n & 255]; }
  function rgba(hex, a) { const [r, g, b] = rgb(hex); return `rgba(${r},${g},${b},${a})`; }

  // Cached glow sprites: one small canvas per colour, drawn scaled with drawImage (much cheaper than a gradient per star).
  const sprites = new Map();
  // Small sprites for small draws: scaling a large image down costs more than drawing a small one.
  function sprite(colour, core, px) {
    const n = px == null || px > 24 ? 64 : px > 10 ? 24 : 10, h = n / 2;
    const key = colour + (core ? "c" : "") + n;
    let s = sprites.get(key);
    if (s) return s;
    s = document.createElement("canvas"); s.width = s.height = n;
    const c = s.getContext("2d"), g = c.createRadialGradient(h, h, 0, h, h, h);
    if (core) { g.addColorStop(0, "#ffffff"); g.addColorStop(0.08, colour); g.addColorStop(0.22, rgba(colour, 0.35)); }
    else { g.addColorStop(0, colour); g.addColorStop(0.35, rgba(colour, 0.35)); }
    g.addColorStop(1, rgba(colour, 0));
    c.fillStyle = g; c.fillRect(0, 0, n, n);
    sprites.set(key, s);
    return s;
  }

  // Soft glows go into a quarter-resolution layer that is scaled up once: they are blurry anyway, and blending
  // large translucent images at full resolution is most of the cost of a frame.
  function lowLayer() {
    let L = st.low;
    const w = Math.max(1, Math.ceil(st.w / 4)), h = Math.max(1, Math.ceil(st.h / 4));
    if (!L || L.canvas.width !== w || L.canvas.height !== h) {
      const cv = document.createElement("canvas"); cv.width = w; cv.height = h;
      L = st.low = { canvas: cv, ctx: cv.getContext("2d") };
    }
    L.ctx.setTransform(1, 0, 0, 1, 0, 0); L.ctx.clearRect(0, 0, w, h);
    L.ctx.setTransform(0.25, 0, 0, 0.25, 0, 0); L.ctx.globalCompositeOperation = "lighter";
    return L.ctx;
  }
  function flushLow() {
    const c = st.ctx; c.globalCompositeOperation = "lighter"; c.imageSmoothingEnabled = true;
    c.drawImage(st.low.canvas, 0, 0, st.low.canvas.width * 4, st.low.canvas.height * 4);
    c.globalCompositeOperation = "source-over";
  }

  // ------------------------------------------------------------ camera and projection
  function rot(p, c) {
    const [x, y, z] = p;
    const cy = Math.cos(c.yaw), sy = Math.sin(c.yaw), cp = Math.cos(c.pitch), sp = Math.sin(c.pitch);
    const x1 = cy * x + sy * z, z1 = -sy * x + cy * z;
    return [x1, cp * y - sp * z1, sp * y + cp * z1];
  }
  function project(p) {
    const c = st.cam, [x, y, z] = rot(p, c);
    const d = c.dist + z;
    if (d <= c.dist * 0.05) return null;
    const s = st.f / d;
    return { x: st.w / 2 + x * s, y: st.h / 2 - y * s, s, depth: d };
  }
  // Numbers for the inner loops (point clouds), computed once per drawn frame.
  function viewMatrix() {
    const c = st.cam;
    return { cy: Math.cos(c.yaw), sy: Math.sin(c.yaw), cp: Math.cos(c.pitch), sp: Math.sin(c.pitch), dist: c.dist, f: st.f, w2: st.w / 2, h2: st.h / 2, near: c.dist * 0.05 };
  }
  // Draw a point cloud (Float32Array x,y,z,...) as one path of squares: one fill per colour.
  function drawCloud(V, pts, colour, alpha, size, scale) {
    const c = st.ctx, n = pts.length;
    c.fillStyle = colour; c.globalAlpha = alpha; c.beginPath();
    const W = st.w, H = st.h;
    for (let i = 0; i < n; i += 3) {
      const x = pts[i] * scale, y = pts[i + 1] * scale, z = pts[i + 2] * scale;
      const x1 = V.cy * x + V.sy * z, z1 = -V.sy * x + V.cy * z;
      const d = V.dist + V.sp * y + V.cp * z1;
      if (d <= V.near) continue;
      const s = V.f / d, px = V.w2 + x1 * s, py = V.h2 - (V.cp * y - V.sp * z1) * s;
      if (px < -2 || py < -2 || px > W + 2 || py > H + 2) continue;
      c.rect(px, py, size, size);
    }
    c.fill(); c.globalAlpha = 1;
  }

  // ------------------------------------------------------------ lifecycle
  function open(container) {
    if (st && st.container === container && container.contains(st.canvas)) { fetchData(); return; }
    close();
    const canvas = el("canvas", { class: "cosmos", tabindex: "0", role: "img", "aria-label": "3D view" });
    const levels = el("div", { class: "cosmos-levels", role: "group", "aria-label": "Scale" },
      LEVELS.map(([k, t]) => el("button", { type: "button", "data-level": k, "aria-pressed": "false" }, t)));
    const speed = el("select", { "aria-label": "Animation" });
    const reset = el("button", { type: "button" }, "Reset view");
    const info = el("section", { class: "cosmos-info", "aria-live": "polite" });
    const caveat = el("p", { class: "muted cosmos-caveat" });
    container.replaceChildren(
      el("h1", {}, "Universe in 3D"),
      el("div", { class: "cosmos-bar" }, levels, el("label", {}, "Motion ", speed), reset,
        el("a", { href: "#/universe" }, "All numbers")),
      el("div", { class: "cosmos-wrap" }, el("div", { class: "cosmos-stage" }, canvas,
        el("p", { class: "cosmos-hint" }, "Drag to turn · wheel or + − to zoom · arrow keys turn · click a marked object")), info),
      caveat);
    st = { container, canvas, ctx: canvas.getContext("2d"), info, caveat, speed, data: null, level: "region",
           cam: null, raf: null, timer: null, simT: 0, lastFrame: performance.now(), hover: null, drag: null,
           bodies: null, sel: null, dirty: true, drawTimes: [], frames: 0, globe: null, tex: null, galaxy: null };
    // Handlers ignore events that arrive after the view was closed (st is then null).
    const on = (target, type, fn, opts) => target.addEventListener(type, e => { if (st && st.canvas === canvas) fn(e); }, opts);
    const touch = () => { if (st) st.dirty = true; };
    levels.querySelectorAll("button").forEach(b => on(b, "click", () => setLevel(b.dataset.level)));
    on(speed, "change", () => { st.simT = 0; resetBodies(); touch(); });
    on(reset, "click", () => { resetCam(); touch(); });
    on(canvas, "pointerdown", e => { st.drag = { x: e.clientX, y: e.clientY, yaw: st.cam.yaw, pitch: st.cam.pitch, moved: false }; canvas.setPointerCapture(e.pointerId); });
    on(canvas, "pointermove", e => {
      const r = canvas.getBoundingClientRect();
      st.mouse = { x: e.clientX - r.left, y: e.clientY - r.top };
      touch();
      if (!st.drag) return;
      const dx = e.clientX - st.drag.x, dy = e.clientY - st.drag.y;
      if (Math.abs(dx) + Math.abs(dy) > 3) st.drag.moved = true;
      st.cam.yaw = st.drag.yaw + dx * 0.008;
      st.cam.pitch = Math.max(-1.5, Math.min(1.5, st.drag.pitch + dy * 0.008));
    });
    on(canvas, "pointerup", () => { if (st.drag && !st.drag.moved) pick(); st.drag = null; touch(); });
    on(canvas, "pointerleave", () => { st.mouse = null; touch(); });
    on(canvas, "wheel", e => { e.preventDefault(); zoom(e.deltaY < 0 ? 0.85 : 1 / 0.85); }, { passive: false });
    on(canvas, "keydown", e => {
      const k = { ArrowLeft: [-0.12, 0], ArrowRight: [0.12, 0], ArrowUp: [0, -0.12], ArrowDown: [0, 0.12] }[e.key];
      if (k) { e.preventDefault(); st.cam.yaw += k[0]; st.cam.pitch = Math.max(-1.5, Math.min(1.5, st.cam.pitch + k[1])); touch(); }
      if (e.key === "+" || e.key === "=") zoom(0.8);
      if (e.key === "-") zoom(1.25);
    });
    window.addEventListener("resize", size);
    fetchData().then(() => { if (st && st.data) setLevel(st.data.region ? "region" : "system"); });
    st.timer = setInterval(() => { if (st && (st.speed.value === "follow" || (st.data && st.data.region_status === "computing"))) fetchData(); }, 1000);
    st.raf = requestAnimationFrame(frame);
  }

  function close() {
    if (!st) return;
    cancelAnimationFrame(st.raf);
    clearInterval(st.timer);
    window.removeEventListener("resize", size);
    st = null;
  }

  async function fetchData() {
    if (!st) return;
    let d;
    try { d = await get("cosmos"); } catch (e) { if (st) st.info.replaceChildren(el("p", {}, "Could not load: " + e.message)); return; }
    if (!st) return;
    const hadRegion = st.data && st.data.region;
    const old = st.data;
    st.data = d;
    if (!hadRegion && d.region && st.level === "region") { resetBodies(); resetCam(); }
    if (st.level !== "region" && st.level !== "galaxy" && st.speed.value === "follow") resetBodies();
    // Redraw only if what is drawn changed (the world clock moves the planets and the star direction).
    if (!old || old.t !== d.t || !!old.region !== !!d.region) st.dirty = true;
    describe();
  }

  function setLevel(level) {
    st.level = level;
    st.container.querySelectorAll(".cosmos-levels button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.level === level)));
    st.speed.replaceChildren(...SPEEDS[level].map(([v, t]) => el("option", { value: v }, t)));
    if (reduceMotion && (level === "region" || level === "galaxy")) st.speed.value = "0";
    st.simT = 0; st.sel = null; st.hover = null;
    size(); resetBodies(); resetCam(); describe();
    st.dirty = true;
  }

  function size() {
    if (!st) return;
    const r = st.canvas.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    st.canvas.width = Math.max(1, Math.round(r.width * dpr)); st.canvas.height = Math.max(1, Math.round(r.height * dpr));
    st.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    st.w = r.width; st.h = r.height; st.f = Math.min(st.w, st.h) * 0.9;
    st.globe = null; st.dirty = true;
  }

  function sceneRadius() {
    const d = st.data;
    if (st.level === "galaxy") return 14;
    if (st.level === "region") return d.region ? d.region.radius_pc * 2.2 : 10;
    if (st.level === "system") return d.system.planets.find(p => p.home).a_au * 2.6;
    return 2.2;
  }
  function resetCam() {
    if (!st || !st.data) return;
    let yaw = 0.6, pitch = 0.45;
    if (st.level === "planet") {
      // Start with the star 45 degrees to the right of the line of sight, so day, night and the terminator all show.
      const v = toScene(sunVector(st.data.planet, 0));
      yaw = Math.atan2(v[2], v[0]) + Math.PI / 4;
    }
    if (st.level === "galaxy") pitch = 0.62;
    st.cam = { yaw, pitch, dist: sceneRadius() * 2.4, base: sceneRadius() * 2.4 };
    st.dirty = true;
  }
  function zoom(f) {
    const max = { galaxy: 14, system: 60 }[st.level] || 6;
    st.cam.dist = Math.max(st.cam.base * (st.level === "planet" ? 0.45 : 0.02), Math.min(st.cam.base * max, st.cam.dist * f));
    st.dirty = true;
  }

  // ------------------------------------------------------------ bodies (copies the animation can move)
  function resetBodies() {
    if (!st || !st.data) return;
    const d = st.data;
    if (st.level === "region" && d.region) {
      st.bodies = d.region.stars.map(s => ({ ...s, p: s.pos.slice(), v: s.vel.slice() }));
    } else if (st.level === "system") {
      st.bodies = d.system.planets.map(p => {
        // Mean anomaly now: from the simulated position for the home planet; an arbitrary start for the others.
        const varpi = p.home ? p.lon_perihelion_rad : (p.id * 2.39996) % TAU;
        let M0;
        if (p.home) {
          const nu = p.lon_now_rad - varpi;
          const E = 2 * Math.atan2(Math.sqrt(1 - p.e) * Math.sin(nu / 2), Math.sqrt(1 + p.e) * Math.cos(nu / 2));
          M0 = E - p.e * Math.sin(E);
        } else M0 = (p.id * 1.618) % TAU;
        return { ...p, varpi, M0 };
      });
    } else if (st.level === "galaxy") {
      st.bodies = galaxyModel().objects;
    }
    st.dirty = true;
  }

  function kepler(M, e) {
    let E = M;
    for (let i = 0; i < 12; i++) E -= (E - e * Math.sin(E) - M) / (1 - e * Math.cos(E));
    return E;
  }
  function orbitPoint(b, M) {
    const E = kepler(M, b.e);
    const nu = 2 * Math.atan2(Math.sqrt(1 + b.e) * Math.sin(E / 2), Math.sqrt(1 - b.e) * Math.cos(E / 2));
    const r = b.a_au * (1 - b.e * Math.cos(E)), th = nu + b.varpi;
    return [r * Math.cos(th), 0, -r * Math.sin(th)];
  }

  // ------------------------------------------------------------ frame (drawn only when needed)
  function frame(now) {
    if (!st) return;
    const dt = Math.min(0.1, (now - st.lastFrame) / 1000);
    st.lastFrame = now;
    if (st.data && st.cam) {
      const moving = advance(dt);
      if (st.dirty || moving) {
        st.dirty = false;
        const t0 = performance.now();
        draw();
        st.drawTimes.push(performance.now() - t0);
        if (st.drawTimes.length > 120) st.drawTimes.shift();
        st.frames++;
      }
    }
    st.raf = requestAnimationFrame(frame);
  }

  function draw() {
    const c = st.ctx;
    c.globalCompositeOperation = "source-over";
    const bg = c.createRadialGradient(st.w / 2, st.h / 2, 10, st.w / 2, st.h / 2, Math.max(st.w, st.h) * 0.7);
    bg.addColorStop(0, st.level === "galaxy" ? "#05060d" : "#080b18"); bg.addColorStop(1, "#010208");
    c.fillStyle = bg; c.fillRect(0, 0, st.w, st.h);
    drawBackdrop(st.level === "galaxy" ? "deep" : "sky");
    if (st.level === "galaxy") drawGalaxy();
    else if (st.level === "region") drawRegion();
    else if (st.level === "system") drawSystem();
    else drawPlanet();
  }

  function advance(dt) {
    const v = st.speed.value;
    if (st.level === "galaxy") {
      if (v !== "spin" || reduceMotion) return false;
      st.cam.yaw += dt * 0.08;
      return true;
    }
    if (v === "follow" || v === "0" || reduceMotion) return false;
    const rate = Number(v);
    st.simT += dt * rate;
    if (st.level === "region" && st.data.region) {
      // Leapfrog in the Plummer potential (ASTRO-KIN-01); a preview of the model's motion, not part of the world.
      const R = st.data.region, a2 = R.plummer_a_pc ** 2, gm = G * R.mass_msun;
      const h = dt * rate * KMS_PC_MYR, n = Math.max(1, Math.ceil(h / 0.05)), hs = h / n;
      for (const b of st.bodies) for (let k = 0; k < n; k++) {
        let [x, y, z] = b.p, q = -gm * Math.pow(x * x + y * y + z * z + a2, -1.5);
        b.v[0] += 0.5 * hs * q * x; b.v[1] += 0.5 * hs * q * y; b.v[2] += 0.5 * hs * q * z;
        b.p[0] += hs * b.v[0]; b.p[1] += hs * b.v[1]; b.p[2] += hs * b.v[2];
        [x, y, z] = b.p; q = -gm * Math.pow(x * x + y * y + z * z + a2, -1.5);
        b.v[0] += 0.5 * hs * q * x; b.v[1] += 0.5 * hs * q * y; b.v[2] += 0.5 * hs * q * z;
      }
    }
    return true;
  }

  function glow(x, y, r, colour, alpha) {
    const c = st.ctx; c.globalAlpha = alpha; c.drawImage(sprite(colour, false, 2 * r), x - r, y - r, 2 * r, 2 * r); c.globalAlpha = 1;
  }
  function ring3d(radius, plane, colour, width, dash) {
    const c = st.ctx; c.strokeStyle = colour; c.lineWidth = width; c.setLineDash(dash || []);
    c.beginPath();
    for (let i = 0; i <= 96; i++) {
      const t = i / 96 * TAU;
      const p = plane === "xz" ? [radius * Math.cos(t), 0, radius * Math.sin(t)] : plane === "xy" ? [radius * Math.cos(t), radius * Math.sin(t), 0] : [0, radius * Math.cos(t), radius * Math.sin(t)];
      const q = project(p); if (!q) continue;
      i ? c.lineTo(q.x, q.y) : c.moveTo(q.x, q.y);
    }
    c.stroke(); c.setLineDash([]);
  }
  function text(s, x, y, colour, align) {
    const c = st.ctx; c.font = "12px system-ui, sans-serif"; c.textAlign = align || "left";
    c.lineWidth = 3; c.strokeStyle = "rgba(0,0,0,.8)"; c.strokeText(s, x, y); c.fillStyle = colour || "#e8ecf8"; c.fillText(s, x, y);
  }

  // ------------------------------------------------------------ backdrop (illustrative, OBS-GALAXY-01)
  // Directions only: it turns with the camera but never moves closer. "sky" is the view from inside a disk galaxy
  // (a band of stars and glow); "deep" is the view from outside (sparse foreground stars and distant galaxies).
  let BACK = null;
  function backdrop() {
    if (BACK) return BACK;
    const r = mulberry32(911), n = 2600;
    const bandN = [0.28, 0.93, 0.24], nl = Math.hypot(...bandN), bn = bandN.map(x => x / nl);
    const e1 = [bn[1], -bn[0], 0], l1 = Math.hypot(...e1), a = e1.map(x => x / l1);
    const b = [bn[1] * a[2] - bn[2] * a[1], bn[2] * a[0] - bn[0] * a[2], bn[0] * a[1] - bn[1] * a[0]];
    const inBand = (spread) => { const ph = r() * TAU, lat = gauss(r) * spread, cl = Math.cos(lat), sl = Math.sin(lat);
      return [0, 1, 2].map(k => cl * (Math.cos(ph) * a[k] + Math.sin(ph) * b[k]) + sl * bn[k]); };
    const uniform = () => { const z = 2 * r() - 1, ph = r() * TAU, q = Math.sqrt(1 - z * z); return [q * Math.cos(ph), z, q * Math.sin(ph)]; };
    const groups = { bright: [], mid: [], faint: [], warm: [] };
    for (let i = 0; i < n; i++) {
      const dir = i < 1500 ? uniform() : inBand(0.13);
      const m = r();
      (m < 0.03 ? groups.bright : m < 0.2 ? groups.mid : m < 0.35 ? groups.warm : groups.faint).push(...dir);
    }
    const glowDirs = []; for (let i = 0; i < 260; i++) glowDirs.push(inBand(0.07));
    const deepStars = []; for (let i = 0; i < 500; i++) deepStars.push(...uniform());
    const gals = []; for (let i = 0; i < 70; i++) gals.push({ dir: uniform(), size: 2 + 7 * r() ** 3, ang: r() * Math.PI, flat: 0.25 + 0.75 * r(), col: r() < 0.6 ? "#ffe3c0" : "#c8d6ff", a: 0.35 + 0.5 * r() });
    BACK = { groups: Object.fromEntries(Object.entries(groups).map(([k, v]) => [k, new Float32Array(v)])), glowDirs, deepStars: new Float32Array(deepStars), gals };
    return BACK;
  }
  function dirToScreen(V, x, y, z) {
    const x1 = V.cy * x + V.sy * z, z1 = -V.sy * x + V.cy * z, d = V.sp * y + V.cp * z1;
    if (d < 0.05) return null;
    return [V.w2 + x1 / d * V.f, V.h2 - (V.cp * y - V.sp * z1) / d * V.f];
  }
  function drawDirs(V, dirs, colour, alpha, sz) {
    const c = st.ctx; c.fillStyle = colour; c.globalAlpha = alpha; c.beginPath();
    for (let i = 0; i < dirs.length; i += 3) { const q = dirToScreen(V, dirs[i], dirs[i + 1], dirs[i + 2]); if (q) c.rect(q[0], q[1], sz, sz); }
    c.fill(); c.globalAlpha = 1;
  }
  function drawBackdrop(kind) {
    const c = st.ctx, B = backdrop(), V = viewMatrix();
    c.globalCompositeOperation = "lighter";
    if (kind === "sky") {
      const lc = lowLayer(), rad = st.f * 0.09, spr = sprite("#7d8fc0", false, rad / 2);
      lc.globalAlpha = 0.07;
      for (const d of B.glowDirs) { const q = dirToScreen(V, ...d); if (q) lc.drawImage(spr, q[0] - rad, q[1] - rad, 2 * rad, 2 * rad); }
      flushLow();
      c.globalCompositeOperation = "lighter";
      drawDirs(V, B.groups.faint, "#c9d4f0", 0.45, 1);
      drawDirs(V, B.groups.warm, "#ffd9b0", 0.6, 1);
      drawDirs(V, B.groups.mid, "#eef2ff", 0.8, 1.4);
      drawDirs(V, B.groups.bright, "#ffffff", 1, 2);
    } else {
      drawDirs(V, B.deepStars, "#dfe6ff", 0.5, 1);
      for (const g of B.gals) {
        const q = dirToScreen(V, ...g.dir); if (!q) continue;
        c.save(); c.translate(q[0], q[1]); c.rotate(g.ang); c.scale(1, g.flat); c.globalAlpha = g.a;
        c.drawImage(sprite(g.col, true), -g.size, -g.size, 2 * g.size, 2 * g.size); c.restore();
      }
    }
    c.globalCompositeOperation = "source-over";
  }

  // ------------------------------------------------------------ galaxy (illustrative, OBS-GALAXY-01)
  // Built once from the published structural values the server sends (kpc). A sample of points, not real stars.
  function galaxyModel() {
    if (st.galaxy) return st.galaxy;
    const P = st.data.galaxy, D = P.design, r = mulberry32(20161);
    const bar = P.bar.angle_deg * Math.PI / 180, sunAng = Math.PI;      // the Sun on the -x axis
    const barAxis = sunAng + bar;                                       // bar major axis at angle_deg to the Sun line
    const pitch = D.arm_pitch_deg * Math.PI / 180, Rbar = P.bar.half_length_kpc, Rmax = D.disk_truncation_kpc;
    const out = { old: [], young: [], thick: [], bulge: [], halo: [], hii: [], glow: [], objects: [] };
    const push = (arr, x, y, z) => arr.push(x, y, z);
    const diskR = (Rd) => { for (;;) { const R = -Rd * Math.log(r() * r() + 1e-12); if (R < Rmax) return R; } };
    const armPoint = (spread) => {
      const k = Math.floor(r() * D.spiral_arms), R = Rbar * 0.8 + diskR(P.thin_disk.scale_length_kpc) * 0.9;
      const th = barAxis + k * TAU / D.spiral_arms + Math.log(R / (Rbar * 0.8)) / Math.tan(pitch) + gauss(r) * spread;
      return [R * Math.cos(th), R * Math.sin(th)];
    };
    const nThin = 9000, nThick = Math.round(nThin * P.thick_disk.mass_msun / P.thin_disk.mass_msun);
    for (let i = 0; i < nThin; i++) {
      const young = r() < 0.4;                                          // share of points tracing the arms (design)
      let x, y;
      if (young) [x, y] = armPoint(0.22); else { const R = diskR(P.thin_disk.scale_length_kpc), th = r() * TAU; x = R * Math.cos(th); y = R * Math.sin(th); }
      const z = expo(r, P.thin_disk.scale_height_kpc * (young ? 0.4 : 1));
      push(young ? out.young : out.old, x, z, y);
      if (!young && i % 7 === 0) out.glow.push([x, z, y, "#ffd9a8"]);
    }
    for (let i = 0; i < 260; i++) { const [x, y] = armPoint(0.12); push(out.hii, x, expo(r, 0.05), y); }
    for (let i = 0; i < nThick; i++) { const R = diskR(P.thick_disk.scale_length_kpc), th = r() * TAU; push(out.thick, R * Math.cos(th), expo(r, P.thick_disk.scale_height_kpc), R * Math.sin(th)); }
    const cb = Math.cos(barAxis), sb = Math.sin(barAxis), [bx, by, bz] = P.bulge_scales_kpc;
    for (let i = 0; i < 2400; i++) {
      const longBar = i % 3 === 0;
      const u = longBar ? (2 * r() - 1) * P.bar.half_length_kpc : expo(r, bx);
      const v = longBar ? gauss(r) * D.long_bar_width_kpc : expo(r, by), z = expo(r, bz);
      const x = u * cb - v * sb, y = u * sb + v * cb;
      push(out.bulge, x, z, y);
      if (i % 10 === 0) out.glow.push([x, z, y, "#ffcf8a"]);
    }
    // Stellar halo: a broken power law in density; radii drawn by inverting the tabulated enclosed number.
    const H = P.halo, rs = [], cum = []; let acc = 0;
    for (let i = 0; i <= 400; i++) {
      const rr = 0.5 * Math.pow(250 / 0.5, i / 400); rs.push(rr);
      const rho = rr < H.break_kpc ? Math.pow(rr, H.alpha_in) : Math.pow(H.break_kpc, H.alpha_in) * Math.pow(rr / H.break_kpc, H.alpha_out);
      acc += rho * rr * rr * rr; cum.push(acc);                          // dN = rho r^2 dr, dr = r dln r
    }
    const haloR = (lo, hi) => { for (;;) { const t = r() * acc; let k = cum.findIndex(v => v >= t); const R = rs[Math.max(0, k)]; if (R >= lo && R <= hi) return R; } };
    const iso = R => { const z = 2 * r() - 1, ph = r() * TAU, q = Math.sqrt(1 - z * z); return [R * q * Math.cos(ph), R * z, R * q * Math.sin(ph)]; };
    for (let i = 0; i < 700; i++) push(out.halo, ...iso(haloR(1, 120)));
    for (let i = 0; i < P.globular_clusters; i++) out.objects.push({ kind: "globular", p: iso(haloR(0.5, 120)) });
    for (let i = 0; i < D.open_clusters; i++) { const R = diskR(P.thin_disk.scale_length_kpc), th = r() * TAU; out.objects.push({ kind: "open", p: [R * Math.cos(th), expo(r, 0.08), R * Math.sin(th)] }); }
    for (let i = 0; i < D.dwarf_satellites; i++) {
      const R = 40 * Math.pow(250 / 40, r()), p = iso(R), size = 0.8 + 2.5 * r(), pts = [];
      for (let k = 0; k < 120; k++) pts.push(p[0] + gauss(r) * size, p[1] + gauss(r) * size * 0.7, p[2] + gauss(r) * size);
      out.objects.push({ kind: "dwarf", p, size, pts: new Float32Array(pts) });
    }
    out.objects.push({ kind: "sun", p: [P.r0_kpc * Math.cos(sunAng), P.z0_kpc, P.r0_kpc * Math.sin(sunAng)] });
    st.galaxy = { ...Object.fromEntries(["old", "young", "thick", "bulge", "halo", "hii"].map(k => [k, new Float32Array(out[k])])),
                  glow: out.glow, objects: out.objects, counts: { points: (out.old.length + out.young.length + out.thick.length + out.bulge.length + out.halo.length) / 3 } };
    return st.galaxy;
  }

  function drawGalaxy() {
    const g = galaxyModel(), P = st.data.galaxy, c = st.ctx, V = viewMatrix();
    c.globalCompositeOperation = "lighter";
    // Unresolved light: large faint sprites under the points, in the low-resolution layer.
    const lc = lowLayer();
    lc.globalAlpha = 0.04;
    for (const [x, y, z, col] of g.glow) {
      const q = project([x, y, z]); if (!q) continue;
      const rad = 1.1 * q.s; if (rad < 1) continue;
      lc.drawImage(sprite(col, false, rad / 2), q.x - rad, q.y - rad, 2 * rad, 2 * rad);
    }
    for (const o of st.bodies || []) if (o.kind === "dwarf") { const q = project(o.p); if (q) { const rad = Math.max(4, o.size * q.s * 1.5); lc.globalAlpha = 0.35; lc.drawImage(sprite("#c8d4ff", false, rad / 2), q.x - rad, q.y - rad, 2 * rad, 2 * rad); } }
    flushLow();
    c.globalCompositeOperation = "lighter";
    const ps = Math.max(1, Math.min(2.2, 26 / st.cam.dist));
    drawCloud(V, g.halo, "#ffe8c8", 0.45, 1, 1);
    drawCloud(V, g.thick, "#ffd39a", 0.35, ps, 1);
    drawCloud(V, g.old, "#ffe2b0", 0.5, ps, 1);
    drawCloud(V, g.bulge, "#ffcf8a", 0.32, ps, 1);
    drawCloud(V, g.young, "#a9c4ff", 0.75, ps, 1);
    const hs = sprite("#ff6fa8", false, 12);
    for (let i = 0; i < g.hii.length; i += 3) { const q = project([g.hii[i], g.hii[i + 1], g.hii[i + 2]]); if (!q) continue; const rad = Math.max(1.5, 0.18 * q.s); c.globalAlpha = 0.5; c.drawImage(hs, q.x - rad, q.y - rad, 2 * rad, 2 * rad); }
    c.globalAlpha = 1;
    const drawn = [];
    for (const o of st.bodies || []) {
      if (o.kind === "dwarf") drawCloud(V, o.pts, "#d8e0ff", 0.5, 1, 1);
      const q = project(o.p); if (!q) continue;
      drawn.push([q, o]);
      if (o.kind === "globular") { c.globalAlpha = 0.9; c.drawImage(sprite("#fff0d0", true, 8), q.x - 4, q.y - 4, 8, 8); }
      else if (o.kind === "open") { c.globalAlpha = 0.7; c.drawImage(sprite("#cfe0ff", true, 6), q.x - 3, q.y - 3, 6, 6); }
    }
    c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
    const sun = drawn.find(([, o]) => o.kind === "sun");
    if (sun) { const [q] = sun; c.strokeStyle = "#ffd400"; c.lineWidth = 2; c.beginPath(); c.arc(q.x, q.y, 8, 0, TAU); c.stroke(); text("Sun's distance from the centre (8.2 kpc)", q.x + 12, q.y - 8, "#ffe680"); }
    st.screen = drawn;
    const names = { globular: "globular cluster", open: "open cluster", dwarf: "dwarf satellite galaxy", sun: "the Sun's distance from the centre: click to go to the region" };
    hoverLabel(drawn, o => names[o.kind] + " (illustrative position)");
    scaleBar(5, "kpc");
    text(`Illustrative galaxy from published Milky Way structure · ${g.counts.points.toLocaleString()} points stand for about ${fmt((P.thin_disk.mass_msun + P.thick_disk.mass_msun) / 1e10, 1)} × 10¹⁰ solar masses of disk stars · ${P.globular_clusters} globular clusters`, 12, st.h - 12, "#b8c2dc");
  }

  // ------------------------------------------------------------ region
  function drawRegion() {
    const d = st.data, c = st.ctx;
    if (!d.region) {
      text(d.region_status === "computing" ? "Rebuilding this run's origins region…" : (d.region_note || d.region_error || "No region"), st.w / 2, st.h / 2, "#e8ecf8", "center");
      return;
    }
    const R = d.region, V = viewMatrix();
    const gasFrac = R.gas_msun / R.mass_msun, gasAlpha = 0.12 + 0.5 * gasFrac;
    const cq = project([0, 0, 0]);
    const drawn = [];
    for (const b of st.bodies) { const q = project(b.p); if (q) drawn.push([q, b]); }
    drawn.sort((u, v) => v[0].depth - u[0].depth);
    st.screen = drawn;
    // Gas and the halos of bright stars: soft light in the low-resolution layer.
    const lc = lowLayer();
    if (cq && gasFrac > 0.001) { const rad = R.radius_pc * 1.6 * cq.s; lc.globalAlpha = Math.min(0.5, 0.1 + gasFrac); lc.drawImage(sprite("#6d5a9c", false, rad / 2), cq.x - rad, cq.y - rad, 2 * rad, 2 * rad); }
    lc.globalAlpha = 0.2;
    for (const [q, b] of drawn) {
      if (!b.alive || b.lum_lsun <= 0.5) continue;
      const r = Math.max(0.8, Math.min(9, (1.2 + 1.3 * Math.log10(1 + b.lum_lsun * 20)) * Math.sqrt(q.s * 0.12))), h = r * 3.5;
      lc.drawImage(sprite(b.colour, false, h / 2), q.x - h, q.y - h, 2 * h, 2 * h);
    }
    flushLow();
    c.globalCompositeOperation = "lighter";
    if (!st.unres || st.unres.src !== R.unresolved.sample) st.unres = { src: R.unresolved.sample, pts: new Float32Array(R.unresolved.sample.flat()) };
    drawCloud(V, st.unres.pts, "#ffa070", 0.35, 1.2, 1);
    c.globalCompositeOperation = "source-over";
    for (const pl of ["xz", "xy", "yz"]) ring3d(R.radius_pc, pl, `rgba(120,150,255,${gasAlpha.toFixed(3)})`, 1, [3, 4]);
    // Small stars: one path per colour (one fill each). Larger stars: sprites in depth order with normal blending,
    // so a dense core does not add up to a white blot.
    const small = new Map();
    for (const [q, b] of drawn) {
      if (!b.alive) continue;
      const r = Math.max(0.8, Math.min(9, (1.2 + 1.3 * Math.log10(1 + b.lum_lsun * 20)) * Math.sqrt(q.s * 0.12)));
      if (r * 1.6 < 3) { let a = small.get(b.colour); if (!a) small.set(b.colour, a = []); a.push(q.x, q.y, r * 1.2); }
    }
    for (const [col, a] of small) { c.fillStyle = col; c.beginPath(); for (let i = 0; i < a.length; i += 3) c.rect(a[i] - a[i + 2] / 2, a[i + 1] - a[i + 2] / 2, a[i + 2], a[i + 2]); c.fill(); }
    for (const [q, b] of drawn) {
      if (b.alive) {
        const r = Math.max(0.8, Math.min(9, (1.2 + 1.3 * Math.log10(1 + b.lum_lsun * 20)) * Math.sqrt(q.s * 0.12)));
        const rad = r * 1.6;
        if (rad < 3) continue;
        c.globalAlpha = 0.95; c.drawImage(sprite(b.colour, true, 2 * rad), q.x - rad, q.y - rad, 2 * rad, 2 * rad);
        c.globalAlpha = 1;
      } else {
        const col = { white_dwarf: "#cfe3ff", neutron_star: "#7ff3ff" }[b.remnant];
        if (col) { c.fillStyle = col; c.fillRect(q.x - 1, q.y - 1, 2, 2); }
      }
    }
    c.globalCompositeOperation = "source-over";
    for (const [q, b] of drawn) {
      if (!b.alive && b.remnant === "black_hole") { c.fillStyle = "#000"; c.strokeStyle = "#c08cff"; c.lineWidth = 1; c.beginPath(); c.arc(q.x, q.y, 2.5, 0, TAU); c.fill(); c.stroke(); }
      else if (!b.alive && !{ white_dwarf: 1, neutron_star: 1 }[b.remnant]) { c.fillStyle = "#999"; c.fillRect(q.x - 1, q.y - 1, 2, 2); }
      if (b.home) {
        c.strokeStyle = "#ffd400"; c.lineWidth = 2; c.beginPath(); c.arc(q.x, q.y, 9, 0, TAU); c.stroke();
        text("Home star", q.x + 12, q.y - 8, "#ffe680");
      }
    }
    if (st.sel) { const q = project(st.sel.p); if (q) { c.strokeStyle = "#fff"; c.lineWidth = 1.5; c.beginPath(); c.arc(q.x, q.y, 7, 0, TAU); c.stroke(); } }
    hoverLabel(drawn, b => `${b.alive ? b.class + " star" : (b.remnant || "remnant").replace("_", " ")}, ${fmt(b.m, 2)} M☉`);
    scaleBar(R.radius_pc, "pc");
    text(`${fmt(R.t_myr, 0)} million years after the region began · ${R.stars.length.toLocaleString()} individual stars and remnants` +
      ` · ${R.unresolved.count.toLocaleString()} unresolved low-mass stars (faint dots: a sample)`, 12, st.h - 12, "#b8c2dc");
  }

  function hoverLabel(drawn, fn) {
    if (!st.mouse) { st.hover = null; return; }
    let best = null, bd = 64;
    for (const [q, b] of drawn) { const dd = (q.x - st.mouse.x) ** 2 + (q.y - st.mouse.y) ** 2; if (dd < bd) { bd = dd; best = [q, b]; } }
    st.hover = best ? best[1] : null;
    if (best) text(fn(best[1]), best[0].x + 10, best[0].y + 16, "#ffffff");
  }

  function scaleBar(len, unit) {
    const a = project([0, 0, 0]), b = project([len, 0, 0]);
    if (!a || !b) return;
    const px = Math.hypot(b.x - a.x, b.y - a.y);
    if (px < 4) return;
    let L = len, P = px;
    while (P > 160) { L /= 2; P /= 2; }
    while (P < 50) { L *= 2; P *= 2; }
    const c = st.ctx, x = st.w - P - 20, y = 24;
    c.strokeStyle = "#cfd8ee"; c.lineWidth = 2; c.beginPath(); c.moveTo(x, y); c.lineTo(x + P, y); c.stroke();
    text(`${fmt(L, L < 1 ? 3 : 1)} ${unit} (at the centre)`, x + P, y + 16, "#cfd8ee", "right");
  }

  // ------------------------------------------------------------ star system
  // Planet look by class (illustrative): colours are not modelled; sizes are ranked by the mass-radius relation.
  function planetLook(b) {
    if (b.home) return { base: "#3f7fc0", band: null, rim: "#7fb8ff" };
    if (b.world_class === "jovian") return { base: "#d6b48a", band: "#a77a4f", rim: null };
    if (b.world_class === "neptunian") return { base: "#86b8d8", band: "#6a9cc0", rim: "#a8d4f0" };
    if (b.state === "liquid_water") return { base: "#4a86c5", band: null, rim: "#8cc0ff" };
    if (b.state === "sterile") return { base: "#8a7f76", band: null, rim: null };
    return { base: (b.s_rel || 1) > 1.5 ? "#c39a70" : (b.s_rel || 1) < 0.3 ? "#dfe8f0" : "#a99a88", band: null, rim: null };
  }
  function drawBall(q, r, light, look) {
    const c = st.ctx;
    c.save(); c.beginPath(); c.arc(q.x, q.y, r, 0, TAU); c.clip();
    c.fillStyle = look.base; c.fillRect(q.x - r, q.y - r, 2 * r, 2 * r);
    if (look.band && r > 3) {
      c.strokeStyle = look.band; c.globalAlpha = 0.55;
      for (let k = -3; k <= 3; k++) { c.lineWidth = r * (0.08 + 0.05 * ((k * 7 + 3) % 3)); const yy = q.y + k * r * 0.28; c.beginPath(); c.moveTo(q.x - r, yy); c.lineTo(q.x + r, yy); c.stroke(); }
      c.globalAlpha = 1;
    }
    // Day and night: the lit hemisphere faces the star; light = unit vector toward the star in view space.
    const ox = q.x + light[0] * r * 0.75, oy = q.y - light[1] * r * 0.75;
    const sh = c.createRadialGradient(ox, oy, r * 0.1, ox, oy, r * 2.1);
    sh.addColorStop(0, "rgba(0,0,0,0)"); sh.addColorStop(0.45, "rgba(0,0,0,0.15)"); sh.addColorStop(0.62, "rgba(0,0,0,0.88)"); sh.addColorStop(1, "rgba(0,0,0,0.95)");
    c.fillStyle = sh; c.fillRect(q.x - r, q.y - r, 2 * r, 2 * r);
    if (light[2] > 0) { c.fillStyle = `rgba(0,0,0,${(0.75 * light[2]).toFixed(3)})`; c.fillRect(q.x - r, q.y - r, 2 * r, 2 * r); }
    c.restore();
    if (look.rim && r > 3) { c.strokeStyle = rgba(look.rim, 0.5); c.lineWidth = 1; c.beginPath(); c.arc(q.x, q.y, r + 0.5, 0, TAU); c.stroke(); }
  }
  function drawSystem() {
    const d = st.data.system, c = st.ctx;
    // Bands: where the climate model is calibrated, and the habitable-zone flux limits it uses.
    band(d.hz_band_au, "rgba(80,200,120,.10)");
    band(d.calibration_band_au, "rgba(80,220,140,.22)");
    const sq = project([0, 0, 0]);
    const days = st.speed.value === "follow" ? 0 : st.simT;
    const items = [];
    for (const b of st.bodies) {
      const n = TAU / b.year_days;
      c.strokeStyle = b.home ? "rgba(120,200,255,.8)" : "rgba(180,180,200,.35)"; c.lineWidth = b.home ? 1.6 : 1;
      c.beginPath();
      for (let i = 0; i <= 120; i++) { const q = project(orbitPoint(b, i / 120 * TAU)); if (!q) continue; i ? c.lineTo(q.x, q.y) : c.moveTo(q.x, q.y); }
      c.stroke();
      const pos = b.home && days === 0 ? [b.r_now_au * Math.cos(b.lon_now_rad), 0, -b.r_now_au * Math.sin(b.lon_now_rad)] : orbitPoint(b, b.M0 + n * days);
      const q = project(pos); if (q) items.push([q, b, pos]);
    }
    // Star and planets in depth order, so a planet in front of the star covers it.
    if (sq) items.push([sq, null, [0, 0, 0]]);
    items.sort((u, v) => v[0].depth - u[0].depth);
    const drawn = [];
    for (const [q, b, pos] of items) {
      if (!b) {
        c.globalCompositeOperation = "lighter";
        glow(sq.x, sq.y, 70, d.star.colour, 0.55); glow(sq.x, sq.y, 22, "#ffffff", 0.7);
        c.globalCompositeOperation = "source-over";
        c.fillStyle = d.star.colour; c.beginPath(); c.arc(sq.x, sq.y, 7, 0, TAU); c.fill();
        continue;
      }
      drawn.push([q, b]);
      // Enlarged sizes (OBS-COSMOS-01): radius from ASTRO-MR-01 where the mass is known, Earth-size otherwise.
      const r = Math.max(2.5, Math.min(14, 3.2 * Math.pow(b.radius_rearth || 1, 0.6)));
      const L = rot([-pos[0], -pos[1], -pos[2]], st.cam), ll = Math.hypot(...L) || 1;
      drawBall(q, r, [L[0] / ll, L[1] / ll, L[2] / ll], planetLook(b));
      if (b.home) { c.strokeStyle = "#ffd400"; c.lineWidth = 2; c.beginPath(); c.arc(q.x, q.y, r + 5, 0, TAU); c.stroke(); text("Home planet", q.x + 12, q.y - 8, "#ffe680"); }
    }
    st.screen = drawn;
    hoverLabel(drawn, b => `${b.home ? "Home planet" : (b.world_class ? b.world_class + " planet" : b.rocky ? "rocky planet" : "giant planet")}, a = ${fmt(b.a_au, 3)} AU, ${fmt(b.mass_mearth || 1, 2)} Earth masses` + (b.radius_rearth ? `, about ${fmt(b.radius_rearth, 2)} Earth radii` : ""));
    const home = st.bodies.find(b => b.home);
    scaleBar(home.a_au, "AU");
    text(`${d.star.class} star, ${fmt(d.star.mass_msun, 3)} M☉, ${fmt(d.star.lum_lsun, 3)} L☉ · green: climate model calibrated (dark) and habitable-zone limits (pale) · planets enlarged` +
      (days ? ` · preview +${fmt(days, 0)} days` : " · positions as in the world now"), 12, st.h - 12, "#b8c2dc");
  }
  function band(b, colour) {
    const c = st.ctx; c.fillStyle = colour; c.beginPath();
    for (const [r, dir] of [[b[1], 1], [b[0], -1]]) {
      for (let i = 0; i <= 96; i++) {
        const t = (dir > 0 ? i : 96 - i) / 96 * TAU, q = project([r * Math.cos(t), 0, r * Math.sin(t)]);
        if (!q) continue;
        (i === 0) ? c.moveTo(q.x, q.y) : c.lineTo(q.x, q.y);
      }
    }
    c.fill("evenodd");
  }

  // ------------------------------------------------------------ planet surface (OBS-GLOBE-01)
  // Texture rows are equal in sin(latitude), so every texel covers the same area and a plain quantile is an area
  // fraction. Terrain is illustrative value noise from the world seed; ice follows the climate model's annual-mean
  // temperature by latitude (CLIM-EBM1-01) with a lapse rate on high ground; cloud amount is today's weather.
  const TW = 512, TH = 256, LAND_FRACTION = 0.32, LAPSE_C_PER_KM = 6.5, MAX_LAND_KM = 4.5;
  function makeNoise(seed) {
    const r = mulberry32(seed), p = new Uint8Array(512), v = new Float32Array(256);
    for (let i = 0; i < 256; i++) { p[i] = i; v[i] = r(); }
    for (let i = 255; i > 0; i--) { const j = Math.floor(r() * (i + 1)); const t = p[i]; p[i] = p[j]; p[j] = t; }
    for (let i = 0; i < 256; i++) p[i + 256] = p[i];
    const fade = t => t * t * (3 - 2 * t);
    return (x, y, z) => {
      const xi = Math.floor(x), yi = Math.floor(y), zi = Math.floor(z);
      const xf = x - xi, yf = y - yi, zf = z - zi, X = xi & 255, Y = yi & 255, Z = zi & 255;
      const u = fade(xf), w = fade(yf), t = fade(zf);
      const a = p[X] + Y, b = p[X + 1] + Y;
      const v000 = v[p[p[a] + Z]], v100 = v[p[p[b] + Z]], v010 = v[p[p[a + 1] + Z]], v110 = v[p[p[b + 1] + Z]];
      const v001 = v[p[p[a] + Z + 1]], v101 = v[p[p[b] + Z + 1]], v011 = v[p[p[a + 1] + Z + 1]], v111 = v[p[p[b + 1] + Z + 1]];
      const x00 = v000 + u * (v100 - v000), x10 = v010 + u * (v110 - v010), x01 = v001 + u * (v101 - v001), x11 = v011 + u * (v111 - v011);
      const y0 = x00 + w * (x10 - x00), y1 = x01 + w * (x11 - x01);
      return y0 + t * (y1 - y0);
    };
  }
  function fbm(nz, x, y, z, oct) { let s = 0, a = 0.5, f = 1, n = 0; for (let o = 0; o < oct; o++) { s += a * nz(x * f, y * f, z * f); n += a; a *= 0.5; f *= 2.03; } return s / n; }
  function quantile(arr, q) { const s = Float32Array.from(arr).sort(); return s[Math.min(s.length - 1, Math.floor(q * s.length))]; }
  function zonalTemp(g, sinlat) {
    const prof = g.climate.profile_c, n = prof.length;
    return prof[Math.min(n - 1, Math.floor(Math.abs(sinlat) * n))];
  }

  function buildTerrain(g) {
    const t0 = performance.now();
    const hN = makeNoise(g.terrain_seed), wN = makeNoise(g.terrain_seed ^ 0x2545f491), mN = makeNoise(g.terrain_seed ^ 0x6a09e667), cN = makeNoise(g.terrain_seed ^ 0x3c6ef372);
    const n = TW * TH, h = new Float32Array(n), moist = new Float32Array(n), cloud = new Float32Array(n);
    const sinT = new Float32Array(TH), lonC = new Float32Array(TW), lonS = new Float32Array(TW);
    for (let j = 0; j < TH; j++) sinT[j] = 1 - (j + 0.5) / TH * 2;
    for (let i = 0; i < TW; i++) { const lon = (i + 0.5) / TW * TAU - Math.PI; lonC[i] = Math.cos(lon); lonS[i] = Math.sin(lon); }
    const lat = g.site_latitude_deg * Math.PI / 180, site = [Math.cos(lat), 0, Math.sin(lat)];
    for (let j = 0; j < TH; j++) {
      const s = sinT[j], cl = Math.sqrt(1 - s * s);
      for (let i = 0; i < TW; i++) {
        const x = cl * lonC[i], y = cl * lonS[i], z = s, k = j * TW + i;
        const wx = fbm(wN, x * 1.7 + 11, y * 1.7, z * 1.7, 3) - 0.5, wy = fbm(wN, x * 1.7, y * 1.7 + 23, z * 1.7, 3) - 0.5;
        h[k] = fbm(hN, x * 1.9 + wx * 1.2, y * 1.9 + wy * 1.2, z * 1.9, 7);
        moist[k] = fbm(mN, x * 2.5, y * 2.5, z * 2.5, 4);
        // Clouds: stretched along longitude, as winds would smear them (illustrative).
        cloud[k] = fbm(cN, x * 3.2, y * 3.2, z * 7.5, 5);
      }
    }
    let sea = quantile(h, 1 - LAND_FRACTION);
    // The settlement is on land by design: raise the terrain around it if the noise put it under water.
    const ks = Math.min(TH - 1, Math.floor((1 - site[2]) / 2 * TH)) * TW + TW / 2;
    const need = sea + 0.03 - h[ks];
    if (need > 0) {
      for (let j = 0; j < TH; j++) { const s = sinT[j], cl = Math.sqrt(1 - s * s);
        for (let i = 0; i < TW; i++) { const dx = cl * lonC[i] - site[0], dy = cl * lonS[i] - site[1], dz = s - site[2], d2 = dx * dx + dy * dy + dz * dz;
          if (d2 < 0.12) h[j * TW + i] += need * Math.exp(-d2 / 0.006); } }
      sea = quantile(h, 1 - LAND_FRACTION);
      if (h[ks] <= sea) h[ks] = sea + 0.01;
    }
    let hmax = -1, hmin = 2; for (let k = 0; k < n; k++) { if (h[k] > hmax) hmax = h[k]; if (h[k] < hmin) hmin = h[k]; }
    const col = new Uint8Array(n * 3), ocean = new Uint8Array(n), elev = new Float32Array(n);
    let land = 0, oceanIceMin = 1;
    const C = { deep: rgb("#0a2547"), shallow: rgb("#1c5d8c"), coast: rgb("#2f86ad"), ice: rgb("#eef3f8"), seaice: rgb("#dfe8f0"), desert: rgb("#d3b07a"),
                savanna: rgb("#a99a52"), tropic: rgb("#2c6a2a"), temperate: rgb("#3e7a38"), steppe: rgb("#8f9a5a"), boreal: rgb("#3d5c3c"), tundra: rgb("#8c8670"), rock: rgb("#7a7065") };
    const mix = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
    for (let j = 0; j < TH; j++) {
      const s = sinT[j], tz = zonalTemp(g, s);
      for (let i = 0; i < TW; i++) {
        const k = j * TW + i; let c3;
        if (h[k] <= sea) {
          ocean[k] = 1;
          const depth = (sea - h[k]) / (sea - hmin);
          if (tz < g.climate.ice_threshold_c) { c3 = C.seaice; oceanIceMin = Math.min(oceanIceMin, Math.abs(s)); }
          else c3 = depth < 0.04 ? mix(C.coast, C.shallow, depth / 0.04) : mix(C.shallow, C.deep, Math.min(1, (depth - 0.04) / 0.4));
        } else {
          land++;
          const e = (h[k] - sea) / (hmax - sea) * MAX_LAND_KM; elev[k] = e;
          const T = tz - LAPSE_C_PER_KM * e, m = moist[k];
          if (T < g.climate.ice_threshold_c) c3 = C.ice;
          else if (T > 22) c3 = m < 0.42 ? C.desert : m < 0.5 ? C.savanna : C.tropic;
          else if (T > 6) c3 = m < 0.38 ? C.steppe : C.temperate;
          else if (T > -3) c3 = m < 0.45 ? C.tundra : C.boreal;
          else c3 = C.tundra;
          if (e > 2.6 && T >= g.climate.ice_threshold_c) c3 = mix(c3, C.rock, Math.min(1, (e - 2.6) / 1.2));
          const v = 0.88 + 0.24 * (m - 0.5); c3 = [c3[0] * v, c3[1] * v, c3[2] * v];
        }
        col[k * 3] = c3[0]; col[k * 3 + 1] = c3[1]; col[k * 3 + 2] = c3[2];
      }
    }
    // Relief: slopes of the land surface (per texel, east and north) tilt the normal used for lighting.
    const gx = new Float32Array(n), gy = new Float32Array(n);
    for (let j = 1; j < TH - 1; j++) for (let i = 0; i < TW; i++) {
      const k = j * TW + i; if (ocean[k]) continue;
      gx[k] = (elev[j * TW + (i + 1) % TW] - elev[j * TW + (i + TW - 1) % TW]) * 0.18;
      gy[k] = (elev[(j - 1) * TW + i] - elev[(j + 1) * TW + i]) * 0.18;
    }
    const tex = { seed: g.terrain_seed, profile: g.climate.profile_c.join(), col, ocean, gx, gy, cloudNoise: cloud, cloudA: null, cloudFrac: null,
                  landFraction: land / n, siteLand: !ocean[ks], oceanIceMin, buildMs: 0, version: (st.tex ? st.tex.version : 0) + 1 };
    setClouds(tex, g.cloud_fraction);
    tex.buildMs = performance.now() - t0;
    return tex;
  }
  function setClouds(tex, frac) {
    if (tex.cloudFrac === frac) return;
    const n = TW * TH, a = new Uint8Array(n);
    if (frac > 0.002) {
      const thr = quantile(tex.cloudNoise, 1 - frac);
      for (let k = 0; k < n; k++) { const v = (tex.cloudNoise[k] - thr) / 0.1; a[k] = v <= 0 ? 0 : v >= 1 ? 235 : 235 * v; }
    }
    let covered = 0; for (let k = 0; k < n; k++) if (a[k] > 0) covered++;
    tex.cloudA = a; tex.cloudFrac = frac; tex.cloudCover = covered / n; tex.version++;
  }

  function renderGlobe(N, sun) {
    const g = st.globe, tex = st.tex, img = g.img, px = new Uint32Array(img.data.buffer);
    const cy = Math.cos(st.cam.yaw), sy = Math.sin(st.cam.yaw), cp = Math.cos(st.cam.pitch), sp = Math.sin(st.cam.pitch);
    const Vp = [sy * cp, cy * cp, -sp];                         // toward the viewer, planet frame
    let hx = sun[0] + Vp[0], hy = sun[1] + Vp[1], hz = sun[2] + Vp[2]; const hl = Math.hypot(hx, hy, hz) || 1; hx /= hl; hy /= hl; hz /= hl;
    const col = tex.col, oc = tex.ocean, gx = tex.gx, gy = tex.gy, ca = tex.cloudA;
    for (let j = 0; j < N; j++) {
      const v = 1 - (j + 0.5) / N * 2;
      for (let i = 0; i < N; i++) {
        const u = (i + 0.5) / N * 2 - 1, rr = u * u + v * v, o = j * N + i;
        if (rr > 1) { px[o] = 0; continue; }
        const w = -Math.sqrt(1 - rr);
        const y1 = cp * v + sp * w, z1 = -sp * v + cp * w;
        const n0 = cy * u - sy * z1, n1 = -(sy * u + cy * z1), n2 = y1;  // planet frame: x, y, z = spin axis
        const lg = n0 * sun[0] + n1 * sun[1] + n2 * sun[2];
        const day = lg < -0.06 ? 0 : lg > 0.06 ? 1 : (lg + 0.06) / 0.12;   // soft terminator (twilight band)
        const tj = Math.min(TH - 1, ((1 - n2) * 0.5 * TH) | 0), ti = Math.min(TW - 1, ((Math.atan2(n1, n0) + Math.PI) / TAU * TW) | 0);
        const k = tj * TW + ti;
        let l = lg;
        if (!oc[k]) {
          const cl = Math.sqrt(Math.max(1e-6, 1 - n2 * n2)), ex = -n1 / cl, ey = n0 / cl, nx = -n2 * n0 / cl, ny = -n2 * n1 / cl;
          let m0 = n0 - gx[k] * ex - gy[k] * nx, m1 = n1 - gx[k] * ey - gy[k] * ny, m2 = n2 - gy[k] * cl;
          const ml = Math.sqrt(m0 * m0 + m1 * m1 + m2 * m2); l = (m0 * sun[0] + m1 * sun[1] + m2 * sun[2]) / ml;
        }
        const lit = 0.035 + 1.05 * Math.max(0, l) * day;
        let r = col[k * 3] * lit, gg = col[k * 3 + 1] * lit, b = col[k * 3 + 2] * lit;
        if (oc[k] && day > 0) {
          const nh = n0 * hx + n1 * hy + n2 * hz;
          if (nh > 0.9) { const sp2 = Math.pow(nh, 80) * 210 * day; r += sp2; gg += sp2; b += sp2 * 0.95; }
        }
        const cv = ca[k];
        if (cv) { const a = cv / 255, cl2 = 255 * (0.03 + Math.max(0, lg) * day); r = r * (1 - a) + cl2 * a; gg = gg * (1 - a) + cl2 * a; b = b * (1 - a) + cl2 * 1.02 * a; }
        // Atmosphere: blue haze toward the limb on the day side.
        const rim = Math.pow(1 + w, 3) * (0.15 + 0.85 * day);
        r += 40 * rim; gg += 90 * rim; b += 190 * rim;
        px[o] = (255 << 24) | (Math.min(255, b) << 16) | (Math.min(255, gg) << 8) | Math.min(255, r);
      }
    }
    g.ctx.putImageData(img, 0, 0);
  }

  function drawPlanet() {
    const g = st.data.planet, c = st.ctx;
    const extraH = st.speed.value === "follow" ? 0 : st.simT * 360;   // preview: the planet keeps turning
    const lat = g.site_latitude_deg * Math.PI / 180;
    const sun = sunVector(g, extraH);
    st.sun = sun;
    const center = project([0, 0, 0]);
    if (!center) return;
    if (!st.tex || st.tex.seed !== g.terrain_seed || st.tex.profile !== g.climate.profile_c.join()) st.tex = buildTerrain(g);
    setClouds(st.tex, g.cloud_fraction);
    const R = st.f / st.cam.dist;                    // projected radius of a unit sphere (approximately)
    // Cached globe image: recomputed only when the camera, the star direction, the size or the texture changed.
    const quality = st.drag ? 0.5 : 1;
    const N = Math.max(64, Math.min(440, Math.round(R * 2 * quality)));
    const key = [st.cam.yaw, st.cam.pitch, N, sun[0].toFixed(5), sun[1].toFixed(5), sun[2].toFixed(5), st.tex.version].join();
    if (!st.globe || st.globe.N !== N) {
      const cv = document.createElement("canvas"); cv.width = cv.height = N;
      const gc = cv.getContext("2d");
      st.globe = { N, canvas: cv, ctx: gc, img: gc.createImageData(N, N), key: null, renders: st.globe ? st.globe.renders : 0 };
    }
    if (st.globe.key !== key) { renderGlobe(N, sun); st.globe.key = key; st.globe.renders++; }
    const s1 = project(toScene(sun.map(x => x * 1.9))), sunBehind = rot(toScene(sun), st.cam)[2] > 0;
    const drawSun = () => { if (s1) { c.globalCompositeOperation = "lighter"; glow(s1.x, s1.y, 40, "#fff3c4", 0.9); c.globalCompositeOperation = "source-over"; text(sunBehind ? "toward the star (behind)" : "toward the star", s1.x + 14, s1.y + 4, "#fff3c4"); } };
    if (sunBehind) drawSun();
    // Thin outer atmosphere glow on the lit side.
    const ag = c.createRadialGradient(center.x, center.y, R * 0.98, center.x, center.y, R * 1.07);
    ag.addColorStop(0, "rgba(110,160,255,0.35)"); ag.addColorStop(1, "rgba(110,160,255,0)");
    c.fillStyle = ag; c.beginPath(); c.arc(center.x, center.y, R * 1.07, 0, TAU); c.fill();
    c.imageSmoothingEnabled = true;
    c.drawImage(st.globe.canvas, center.x - R, center.y - R, 2 * R, 2 * R);
    if (!sunBehind) drawSun();
    // Spin axis, settlement.
    const ax0 = project(toScene([0, 0, -1.35])), ax1 = project(toScene([0, 0, 1.35]));
    if (ax0 && ax1) { c.strokeStyle = "rgba(230,230,255,.6)"; c.lineWidth = 1.5; c.setLineDash([5, 4]); c.beginPath(); c.moveTo(ax0.x, ax0.y); c.lineTo(ax1.x, ax1.y); c.stroke(); c.setLineDash([]); text("spin axis (north)", ax1.x + 6, ax1.y, "#dfe6ff"); }
    const site = [Math.cos(lat), 0, Math.sin(lat)], sq = project(toScene(site));
    const facing = rot(toScene(site), st.cam)[2] < 0;
    if (sq && facing) { c.fillStyle = "#ffd400"; c.strokeStyle = "#000"; c.lineWidth = 1.5; c.beginPath(); c.arc(sq.x, sq.y, 5, 0, TAU); c.fill(); c.stroke(); text("Riverbend", sq.x + 8, sq.y - 6, "#ffe680"); }
    text(`Star ${g.sun_elevation_deg > 0 ? fmt(g.sun_elevation_deg, 1) + "° above" : fmt(-g.sun_elevation_deg, 1) + "° below"} the settlement's horizon · tilt ${fmt(g.obliquity_deg, 1)}° · ` +
      `cloud ${fmt(g.cloud_fraction * 100, 0)}% · terrain illustrative` + (extraH ? ` · preview +${fmt(st.simT * 24, 0)} h` : ""), 12, st.h - 12, "#b8c2dc");
  }

  // Planet-fixed frame: z = spin axis, the settlement at longitude 0. The star stands over longitude -H.
  function sunVector(g, extraH) {
    const dec = g.star_declination_deg * Math.PI / 180, H = (g.star_hour_angle_deg + (extraH || 0)) * Math.PI / 180;
    return [Math.cos(dec) * Math.cos(-H), Math.cos(dec) * Math.sin(-H), Math.sin(dec)];
  }
  function toScene(v) { return [v[0], v[2], -v[1]]; }   // scene y is up = spin axis

  // ------------------------------------------------------------ picking and description
  function pick() {
    if (st.level === "galaxy" && st.hover && st.hover.kind === "sun") { setLevel(st.data.region ? "region" : "system"); return; }
    if (st.level === "region" && st.hover) {
      st.sel = st.hover;
      if (st.sel.home) { setLevel("system"); return; }
    } else if (st.level === "system" && st.hover && st.hover.home) { setLevel("planet"); return; }
    st.dirty = true;
    describe();
  }

  function describe() {
    if (!st || !st.data) return;
    const d = st.data, kids = [];
    const ariaBits = [];
    let modelState = true;
    if (st.level === "galaxy") {
      const P = d.galaxy, orbitMyr = TAU * P.r0_kpc * 3.0857e16 / P.theta0_kms / 3.15576e13;
      modelState = false;
      kids.push(el("h2", {}, "Galaxy (illustrative)"),
        el("p", {}, `A barred spiral drawn from published Milky Way structure: a thin disk (scale length ${fmt(P.thin_disk.scale_length_kpc, 1)} kpc, height ${fmt(P.thin_disk.scale_height_kpc * 1000, 0)} pc), ` +
          `a thick disk (${fmt(P.thick_disk.scale_length_kpc, 1)} kpc, ${fmt(P.thick_disk.scale_height_kpc * 1000, 0)} pc), a bar ${fmt(P.bar.half_length_kpc, 1)} kpc long each way, a box-shaped bulge, ` +
          `a stellar halo and ${P.globular_clusters} globular clusters.`),
        el("p", {}, `The ringed point is the Sun's distance from the centre, ${fmt(P.r0_kpc, 1)} kpc; at ${fmt(P.theta0_kms, 0)} km/s an orbit there takes about ${fmt(orbitMyr, 0)} million years.`),
        el("p", {}, `The number of spiral arms (${P.design.spiral_arms}), their pitch, the open clusters, the dwarf satellites and the background galaxies are design choices, not measurements.`),
        el("p", {}, "The run's star-forming region has no modelled place in this galaxy. Click the ringed point to go to the region."));
      ariaBits.push("Illustrative spiral galaxy seen from outside, with the Sun's distance from the centre ringed in yellow.");
    } else if (st.level === "region") {
      if (!d.region) {
        kids.push(el("h2", {}, "Region of stars"), el("p", {}, d.region_status === "computing" ? "Rebuilding this run's origins region. This takes a few seconds to a minute; the world keeps running." : (d.region_note || d.region_error)));
      } else {
        const R = d.region, alive = R.stars.filter(s => s.alive).length;
        kids.push(el("h2", {}, "Region of stars"),
          el("p", {}, `${fmt(R.t_myr, 0)} million years after it began (origins seed ${R.seed}). ${alive.toLocaleString()} individual stars shine; `,
            `${(R.stars.length - alive).toLocaleString()} have ended as white dwarfs, neutron stars or black holes. ${fmt(R.gas_msun, 0)} of ${fmt(R.mass_msun, 0)} solar masses is still gas (dashed sphere, radius ${fmt(R.radius_pc, 1)} pc).`),
          el("p", {}, "Click the ringed home star to go to its system. The starry background is illustrative."));
        if (st.sel) {
          const s = st.sel;
          kids.push(el("h3", {}, `Star ${s.id}`), el("p", {}, s.alive ? `${s.class}-type, ${fmt(s.m, 3)} solar masses, ${fmt(s.lum_lsun, 3)} solar luminosities, ${fmt(s.age_gyr, 3)} billion years old, ${s.planets} planet${s.planets === 1 ? "" : "s"}.` :
            `Remnant: ${(s.remnant || "").replace("_", " ")} of a ${fmt(s.m, 2)} solar-mass star.`, ` ${fmt(Math.hypot(...s.pos), 2)} pc from the centre.`));
        }
        ariaBits.push(`3D region of ${R.stars.length} stars; the home star is ringed in yellow.`);
      }
    } else if (st.level === "system") {
      const S = d.system, home = S.planets.find(p => p.home);
      kids.push(el("h2", {}, "Star system"),
        el("p", {}, `${S.star.class}-type star, ${fmt(S.star.mass_msun, 3)} solar masses, ${fmt(S.star.age_gyr, 3)} billion years old, ${fmt(S.star.lum_lsun, 3)} solar luminosities.`),
        el("p", {}, `Home planet: ${fmt(home.a_au, 3)} AU from the star (now ${fmt(home.r_now_au, 3)} AU), a year of ${fmt(home.year_days, 1)} days` + (home.radius_rearth ? `, about ${fmt(home.radius_rearth, 2)} Earth radii.` : ".")),
        el("p", {}, `The dark green ring is where the climate model is calibrated (${fmt(S.calibration_band_au[0], 3)}–${fmt(S.calibration_band_au[1], 3)} AU); the pale ring spans the habitable-zone limits it uses.`),
        el("p", {}, `${S.planets.length - 1} other planet${S.planets.length === 2 ? "" : "s"} known from origins. Planets are enlarged; their sizes follow the mass–radius relation and their colours are illustrative.`),
        el("p", {}, "Click the home planet to see the globe."),
        d.region_note ? el("p", { class: "muted" }, d.region_note) : null);
      ariaBits.push(`Star system with ${S.planets.length} planets; the home planet is ringed in yellow.`);
    } else {
      const g = d.planet, cl = g.climate;
      kids.push(el("h2", {}, "Planet"),
        el("p", {}, `The settlement is at latitude ${fmt(g.site_latitude_deg, 1)}°. The star is ${g.sun_elevation_deg > 0 ? fmt(g.sun_elevation_deg, 1) + "° above" : fmt(-g.sun_elevation_deg, 1) + "° below"} its horizon.`),
        el("p", {}, `Axial tilt ${fmt(g.obliquity_deg, 1)}°; the star's declination today is ${fmt(g.star_declination_deg, 1)}°, which sets the season.`),
        el("p", {}, `Climate model: annual mean ${fmt(cl.mean_c, 1)} °C, ${fmt(cl.profile_c[0], 1)} °C at the equator and ${fmt(cl.profile_c[cl.profile_c.length - 1], 1)} °C at the poles. ` +
          (cl.ice_line_sinlat < 1 ? `Ice from latitude ${fmt(Math.asin(cl.ice_line_sinlat) * 180 / Math.PI, 0)}° toward the poles.` : "No permanent sea ice (the poles stay above the model's −10 °C ice threshold); ice shows only on high ground.")),
        el("p", {}, `Cloud today at the settlement: ${fmt(g.cloud_fraction * 100, 0)}%, used for the whole globe.`),
        g.mass_mearth ? el("p", {}, `Mass ${fmt(g.mass_mearth, 2)} Earth masses (from origins), radius about ${fmt(g.radius_rearth, 2)} Earth radii.`) : null,
        g.surface_gravity_ms2 ? el("p", {}, `Surface gravity about ${fmt(g.surface_gravity_ms2, 1)} m/s² (Earth: 9.8). The inhabitants' bodies do not depend on it yet.`) : null,
        g.tidal_lock ? el("p", {}, "Tides: the star would lock this planet's spin after " +
          [["short", "short"], ["earth_like", "middle"], ["long", "long"]].map(([k, n]) => `${lockText(g.tidal_lock[k].lock_time_yr)} (${n})`).join(", ") +
          " under three published sets of assumptions (Barnes 2017). " +
          (g.tidal_lock.short.locked ? "By now it would be locked under the short set, but not under the middle one. " : "It would not be locked by now under any of them. ") +
          "Planets locked under the middle set are not settled; the day length here is still an Earth-like design value.") : null,
        el("p", { class: "muted" }, "Continents, mountains and the cloud pattern are illustrative, generated from the world seed."));
      ariaBits.push(`Globe with the day side lit, illustrative continents, the spin axis and the settlement marked.`);
    }
    st.info.replaceChildren(...kids, el("p", {}, label(modelState ? "model state" : "illustrative")));
    const notes = st.level === "galaxy" ? [d.galaxy.note] : st.level === "region" ? (d.region ? d.region.caveats : []) : st.level === "system" ? [d.system.note] : [d.planet.note];
    st.caveat.textContent = notes.length ? "Limits: " + notes.join("; ") + "." : "";
    st.canvas.setAttribute("aria-label", ariaBits.join(" ") + " Use the description beside it for the same information.");
  }

  function lockText(yr) {
    if (yr === null || yr === undefined) return "never";
    return yr >= 1e9 ? `${fmt(yr / 1e9, 1)} billion years` : `${fmt(yr / 1e6, yr < 1e7 ? 1 : 0)} million years`;
  }

  // For the browser check (tools/ui_check.js): what is drawn, so it can be compared with the server's numbers.
  function debug() {
    if (!st) return null;
    const g = st.data && st.data.planet, lat = g ? g.site_latitude_deg * Math.PI / 180 : 0;
    const ts = st.drawTimes.slice().sort((a, b) => a - b);
    return { level: st.level, bodies: st.bodies ? st.bodies.length : 0, frames: st.frames,
             siteSunDot: st.sun ? Math.cos(lat) * st.sun[0] + Math.sin(lat) * st.sun[2] : null,
             drawMs: ts.length ? ts.reduce((a, b) => a + b, 0) / ts.length : null, drawMsP95: ts.length ? ts[Math.floor(ts.length * 0.95)] : null,
             galaxy: st.galaxy ? { points: st.galaxy.counts.points, objects: st.galaxy.objects.reduce((m, o) => (m[o.kind] = (m[o.kind] || 0) + 1, m), {}) } : null,
             terrain: st.tex ? { landFraction: st.tex.landFraction, siteLand: st.tex.siteLand, oceanIceMin: st.tex.oceanIceMin, cloudCover: st.tex.cloudCover, buildMs: st.tex.buildMs } : null,
             globeRenders: st.globe ? st.globe.renders : 0 };
  }

  function resetStats() { if (st) { st.drawTimes = []; st.frames = 0; } }

  // For the browser check: build the surface for given planet data without drawing it.
  function terrainStats(g) { const t = buildTerrain(g); return { landFraction: t.landFraction, siteLand: t.siteLand, oceanIceMin: t.oceanIceMin, cloudCover: t.cloudCover }; }

  return { open, close, debug, resetStats, terrainStats };
})();
