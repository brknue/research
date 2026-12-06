// Universe in 3D (rule OBS-COSMOS-01): the origins region, the home star system and the planet, drawn from model
// state with a small perspective renderer on a 2D canvas (no external code). Observer view only: nothing here is
// sent to the world. Uses el(), get(), fmt() and label() from app.js.
"use strict";

const Cosmos = (() => {
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const G = 4.30091e-3;            // pc (km/s)^2 / Msun
  const KMS_PC_MYR = 1.0227122;    // 1 km/s in pc / Myr
  let st = null;

  const LEVELS = [["region", "Region of stars"], ["system", "Star system"], ["planet", "Planet"]];
  const SPEEDS = {
    region: [["0", "Still (as at the origins time)"], ["1", "Preview: 1 million years per second"], ["10", "Preview: 10 million years per second"]],
    system: [["follow", "Follow the world clock"], ["10", "Preview: 10 days per second"], ["365", "Preview: 1 year per second"]],
    planet: [["follow", "Follow the world clock"], ["0.25", "Preview: 6 hours per second"], ["1", "Preview: 1 day per second"]],
  };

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
        el("p", { class: "cosmos-hint" }, "Drag to turn · wheel or + − to zoom · arrow keys turn · click a star")), info),
      caveat);
    st = { container, canvas, ctx: canvas.getContext("2d"), info, caveat, speed, data: null, level: "region",
           cam: null, raf: null, timer: null, simT: 0, lastFrame: performance.now(), hover: null, drag: null,
           bodies: null, sel: null, globe: null };
    levels.querySelectorAll("button").forEach(b => b.addEventListener("click", () => setLevel(b.dataset.level)));
    speed.addEventListener("change", () => { st.simT = 0; resetBodies(); });
    reset.addEventListener("click", () => { resetCam(); });
    canvas.addEventListener("pointerdown", e => { st.drag = { x: e.clientX, y: e.clientY, yaw: st.cam.yaw, pitch: st.cam.pitch, moved: false }; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener("pointermove", e => {
      const r = canvas.getBoundingClientRect();
      st.mouse = { x: e.clientX - r.left, y: e.clientY - r.top };
      if (!st.drag) return;
      const dx = e.clientX - st.drag.x, dy = e.clientY - st.drag.y;
      if (Math.abs(dx) + Math.abs(dy) > 3) st.drag.moved = true;
      st.cam.yaw = st.drag.yaw + dx * 0.008;
      st.cam.pitch = Math.max(-1.5, Math.min(1.5, st.drag.pitch + dy * 0.008));
    });
    canvas.addEventListener("pointerup", () => { if (st.drag && !st.drag.moved) pick(); st.drag = null; });
    canvas.addEventListener("pointerleave", () => { st.mouse = null; });
    canvas.addEventListener("wheel", e => { e.preventDefault(); zoom(e.deltaY < 0 ? 0.85 : 1 / 0.85); }, { passive: false });
    canvas.addEventListener("keydown", e => {
      const k = { ArrowLeft: [-0.12, 0], ArrowRight: [0.12, 0], ArrowUp: [0, -0.12], ArrowDown: [0, 0.12] }[e.key];
      if (k) { e.preventDefault(); st.cam.yaw += k[0]; st.cam.pitch = Math.max(-1.5, Math.min(1.5, st.cam.pitch + k[1])); }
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
    st.data = d;
    if (!hadRegion && d.region && st.level === "region") { resetBodies(); resetCam(); }
    if (st.level !== "region" && st.speed.value === "follow") resetBodies();
    describe();
  }

  function setLevel(level) {
    st.level = level;
    st.container.querySelectorAll(".cosmos-levels button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.level === level)));
    st.speed.replaceChildren(...SPEEDS[level].map(([v, t]) => el("option", { value: v }, t)));
    if (reduceMotion && level === "region") st.speed.value = "0";
    st.simT = 0; st.sel = null;
    size(); resetBodies(); resetCam(); describe();
  }

  function size() {
    if (!st) return;
    const r = st.canvas.getBoundingClientRect(), dpr = window.devicePixelRatio || 1;
    st.canvas.width = Math.max(1, Math.round(r.width * dpr)); st.canvas.height = Math.max(1, Math.round(r.height * dpr));
    st.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    st.w = r.width; st.h = r.height; st.f = Math.min(st.w, st.h) * 0.9;
    st.globe = null;
  }

  function sceneRadius() {
    const d = st.data;
    if (st.level === "region") return d.region ? d.region.radius_pc * 2.2 : 10;
    if (st.level === "system") {
      const home = d.system.planets.find(p => p.home);
      return home.a_au * 2.6;
    }
    return 2.2;
  }
  function resetCam() {
    if (!st || !st.data) return;
    let yaw = 0.6;
    if (st.level === "planet") {
      // Start with the star 45 degrees to the right of the line of sight, so day, night and the terminator all show.
      const v = toScene(sunVector(st.data.planet, 0));
      yaw = Math.atan2(v[2], v[0]) + Math.PI / 4;
    }
    st.cam = { yaw, pitch: 0.45, dist: sceneRadius() * 2.4, base: sceneRadius() * 2.4 };
  }
  function zoom(f) { st.cam.dist = Math.max(st.cam.base * 0.02, Math.min(st.cam.base * (st.level === "system" ? 60 : 6), st.cam.dist * f)); }

  // ------------------------------------------------------------ bodies (copies the animation can move)
  function resetBodies() {
    if (!st || !st.data) return;
    const d = st.data;
    if (st.level === "region" && d.region) {
      st.bodies = d.region.stars.map(s => ({ ...s, p: s.pos.slice(), v: s.vel.slice() }));
    } else if (st.level === "system") {
      st.bodies = d.system.planets.map((p, i) => {
        // Mean anomaly now: from the simulated position for the home planet; an arbitrary start for the others.
        const varpi = p.home ? p.lon_perihelion_rad : (p.id * 2.39996) % (2 * Math.PI);
        let M0;
        if (p.home) {
          const nu = p.lon_now_rad - varpi;
          const E = 2 * Math.atan2(Math.sqrt(1 - p.e) * Math.sin(nu / 2), Math.sqrt(1 + p.e) * Math.cos(nu / 2));
          M0 = E - p.e * Math.sin(E);
        } else M0 = (p.id * 1.618) % (2 * Math.PI);
        return { ...p, varpi, M0 };
      });
    }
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

  // ------------------------------------------------------------ frame
  function frame(now) {
    if (!st) return;
    const dt = Math.min(0.1, (now - st.lastFrame) / 1000);
    st.lastFrame = now;
    if (st.data && st.cam) {
      advance(dt);
      const c = st.ctx;
      c.clearRect(0, 0, st.w, st.h);
      const bg = c.createRadialGradient(st.w / 2, st.h / 2, 10, st.w / 2, st.h / 2, Math.max(st.w, st.h) * 0.7);
      bg.addColorStop(0, "#0b1022"); bg.addColorStop(1, "#02030a");
      c.fillStyle = bg; c.fillRect(0, 0, st.w, st.h);
      if (st.level === "region") drawRegion(); else if (st.level === "system") drawSystem(); else drawPlanet();
    }
    st.raf = requestAnimationFrame(frame);
  }

  function advance(dt) {
    const v = st.speed.value;
    if (v === "follow" || v === "0" || reduceMotion) return;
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
  }

  function glow(x, y, r, colour, alpha) {
    const c = st.ctx, g = c.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, colour); g.addColorStop(1, "rgba(0,0,0,0)");
    c.globalAlpha = alpha; c.fillStyle = g; c.beginPath(); c.arc(x, y, r, 0, 2 * Math.PI); c.fill(); c.globalAlpha = 1;
  }
  function ring3d(radius, plane, colour, width, dash) {
    const c = st.ctx; c.strokeStyle = colour; c.lineWidth = width; c.setLineDash(dash || []);
    c.beginPath();
    for (let i = 0; i <= 96; i++) {
      const t = i / 96 * 2 * Math.PI;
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

  // ------------------------------------------------------------ region
  function drawRegion() {
    const d = st.data, c = st.ctx;
    if (!d.region) {
      text(d.region_status === "computing" ? "Rebuilding this run's origins region…" : (d.region_note || d.region_error || "No region"), st.w / 2, st.h / 2, "#e8ecf8", "center");
      return;
    }
    const R = d.region;
    const gasAlpha = 0.12 + 0.5 * R.gas_msun / R.mass_msun;
    for (const pl of ["xz", "xy", "yz"]) ring3d(R.radius_pc, pl, `rgba(120,150,255,${gasAlpha.toFixed(3)})`, 1, [3, 4]);
    for (const p of R.unresolved.sample) {
      const q = project(p); if (!q) continue;
      c.fillStyle = "rgba(255,150,100,.28)"; c.fillRect(q.x, q.y, 1.2, 1.2);
    }
    const drawn = [];
    for (const b of st.bodies) { const q = project(b.p); if (q) drawn.push([q, b]); }
    drawn.sort((u, v) => v[0].depth - u[0].depth);
    st.screen = drawn;
    for (const [q, b] of drawn) {
      const k = q.s * 0.12;
      if (b.alive) {
        const r = Math.max(0.8, Math.min(9, (1.2 + 1.3 * Math.log10(1 + b.lum_lsun * 20)) * Math.sqrt(k)));
        if (b.lum_lsun > 0.5) glow(q.x, q.y, r * 4, b.colour, 0.35);
        c.fillStyle = b.colour; c.beginPath(); c.arc(q.x, q.y, r, 0, 2 * Math.PI); c.fill();
      } else {
        const col = { white_dwarf: "#cfe3ff", neutron_star: "#7ff3ff", black_hole: "#000" }[b.remnant] || "#999";
        c.fillStyle = col; c.strokeStyle = b.remnant === "black_hole" ? "#c08cff" : col;
        c.beginPath(); c.arc(q.x, q.y, b.remnant === "black_hole" ? 2.5 : 1.1, 0, 2 * Math.PI); c.fill();
        if (b.remnant === "black_hole") { c.lineWidth = 1; c.stroke(); }
      }
      if (b.home) {
        c.strokeStyle = "#ffd400"; c.lineWidth = 2; c.beginPath(); c.arc(q.x, q.y, 9, 0, 2 * Math.PI); c.stroke();
        text("Home star", q.x + 12, q.y - 8, "#ffe680");
      }
    }
    if (st.sel) { const q = project(st.sel.p); if (q) { c.strokeStyle = "#fff"; c.lineWidth = 1.5; c.beginPath(); c.arc(q.x, q.y, 7, 0, 2 * Math.PI); c.stroke(); } }
    hoverLabel(drawn, b => `${b.alive ? b.class + " star" : (b.remnant || "remnant").replace("_", " ")}, ${fmt(b.m, 2)} M☉`);
    scaleBar(R.radius_pc, "pc");
    text(`${fmt(R.t_myr, 0)} million years after the region began · ${R.stars.length.toLocaleString()} individual stars and remnants` +
      ` · ${R.unresolved.count.toLocaleString()} unresolved low-mass stars (faint dots: a sample)`, 12, st.h - 12, "#b8c2dc");
  }

  function hoverLabel(drawn, fn) {
    if (!st.mouse) return;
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
  function drawSystem() {
    const d = st.data.system, c = st.ctx;
    // Bands: where the climate model is calibrated, and the habitable-zone flux limits it uses.
    band(d.hz_band_au, "rgba(80,200,120,.10)");
    band(d.calibration_band_au, "rgba(80,220,140,.22)");
    const sq = project([0, 0, 0]);
    if (sq) { glow(sq.x, sq.y, 40, d.star.colour, 0.6); c.fillStyle = d.star.colour; c.beginPath(); c.arc(sq.x, sq.y, 7, 0, 2 * Math.PI); c.fill(); }
    const days = st.speed.value === "follow" ? 0 : st.simT;
    const drawn = [];
    for (const b of st.bodies) {
      const n = 2 * Math.PI / b.year_days;
      c.strokeStyle = b.home ? "rgba(120,200,255,.8)" : "rgba(180,180,200,.35)"; c.lineWidth = b.home ? 1.6 : 1;
      c.beginPath();
      for (let i = 0; i <= 120; i++) { const q = project(orbitPoint(b, i / 120 * 2 * Math.PI)); if (!q) continue; i ? c.lineTo(q.x, q.y) : c.moveTo(q.x, q.y); }
      c.stroke();
      const pos = b.home && days === 0 ? [b.r_now_au * Math.cos(b.lon_now_rad), 0, -b.r_now_au * Math.sin(b.lon_now_rad)] : orbitPoint(b, b.M0 + n * days);
      const q = project(pos); if (!q) continue;
      drawn.push([q, b]);
      const r = Math.max(2.5, Math.min(9, 2.5 * Math.cbrt(b.mass_mearth || 1)));
      c.fillStyle = b.home ? "#4fc3ff" : b.state === "liquid_water" ? "#3a9ad9" : b.rocky ? "#b9a48c" : "#e0c79a";
      c.beginPath(); c.arc(q.x, q.y, r, 0, 2 * Math.PI); c.fill();
      if (b.home) { c.strokeStyle = "#ffd400"; c.lineWidth = 2; c.beginPath(); c.arc(q.x, q.y, r + 5, 0, 2 * Math.PI); c.stroke(); text("Home planet", q.x + 12, q.y - 8, "#ffe680"); }
    }
    hoverLabel(drawn, b => `${b.home ? "Home planet" : (b.rocky ? "rocky planet" : "giant planet")}, a = ${fmt(b.a_au, 3)} AU, ${fmt(b.mass_mearth || 1, 2)} Earth masses`);
    const home = st.bodies.find(b => b.home);
    scaleBar(home.a_au, "AU");
    text(`${d.star.class} star, ${fmt(d.star.mass_msun, 3)} M☉, ${fmt(d.star.lum_lsun, 3)} L☉ · green: climate model calibrated (dark) and habitable-zone limits (pale)` +
      (days ? ` · preview +${fmt(days, 0)} days` : " · positions as in the world now"), 12, st.h - 12, "#b8c2dc");
  }
  function band(b, colour) {
    const c = st.ctx; c.fillStyle = colour; c.beginPath();
    for (const [r, dir] of [[b[1], 1], [b[0], -1]]) {
      for (let i = 0; i <= 96; i++) {
        const t = (dir > 0 ? i : 96 - i) / 96 * 2 * Math.PI, q = project([r * Math.cos(t), 0, r * Math.sin(t)]);
        if (!q) continue;
        (i === 0) ? c.moveTo(q.x, q.y) : c.lineTo(q.x, q.y);
      }
    }
    c.fill("evenodd");
  }

  // ------------------------------------------------------------ planet
  function drawPlanet() {
    const g = st.data.planet, c = st.ctx;
    const extraH = st.speed.value === "follow" ? 0 : st.simT * 360;   // preview: the planet keeps turning
    const lat = g.site_latitude_deg * Math.PI / 180;
    const sun = sunVector(g, extraH);
    st.sun = sun;
    const center = project([0, 0, 0]);
    if (!center) return;
    const R = st.f / st.cam.dist;                    // projected radius of a unit sphere (approximately)
    // Per-pixel shading into a small offscreen image.
    const N = Math.max(80, Math.min(420, Math.round(R * 2)));
    if (!st.globe || st.globe.width !== N) { st.globe = new OffscreenCanvasLike(N); }
    const img = st.globe.ctx.createImageData(N, N), px = img.data;
    const cy = Math.cos(st.cam.yaw), sy = Math.sin(st.cam.yaw), cp = Math.cos(st.cam.pitch), sp = Math.sin(st.cam.pitch);
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
      const u = (i + 0.5) / N * 2 - 1, v = 1 - (j + 0.5) / N * 2, rr = u * u + v * v;
      const o = (j * N + i) * 4;
      if (rr > 1) { px[o + 3] = 0; continue; }
      const w = -Math.sqrt(1 - rr);                 // facing the camera (camera looks along +z in view space)
      // view -> scene: inverse of pitch then yaw
      const y1 = cp * v + sp * w, z1 = -sp * v + cp * w;
      const x = cy * u - sy * z1, z = sy * u + cy * z1, y = y1;
      const n = [x, -z, y];                          // scene -> planet frame (inverse of toScene)
      const l = n[0] * sun[0] + n[1] * sun[1] + n[2] * sun[2];
      const day = Math.max(0, Math.min(1, (l + 0.06) / 0.12));      // soft terminator (twilight band)
      const latp = Math.asin(Math.max(-1, Math.min(1, n[2]))), lonp = Math.atan2(n[1], n[0]);
      const grid = (Math.abs(((latp * 180 / Math.PI) + 90) % 30 - 15) > 14.2 || Math.abs(((lonp * 180 / Math.PI) + 180) % 30 - 15) > 14.2) ? 1 : 0;
      const lam = 0.25 + 0.75 * Math.max(0, l);
      px[o] = (40 + 50 * lam * day + 14 * grid) | 0;
      px[o + 1] = (60 + 110 * lam * day + 14 * grid) | 0;
      px[o + 2] = (90 + 140 * lam * day + 18 * grid) | 0;
      px[o + 3] = 255;
    }
    st.globe.ctx.putImageData(img, 0, 0);
    const s1 = project(toScene(sun.map(x => x * 1.9))), sunBehind = rot(toScene(sun), st.cam)[2] > 0;
    const drawSun = () => { if (s1) { glow(s1.x, s1.y, 26, "#fff3c4", 0.8); text(sunBehind ? "toward the star (behind)" : "toward the star", s1.x + 14, s1.y + 4, "#fff3c4"); } };
    if (sunBehind) drawSun();
    glow(center.x, center.y, R * 1.25, "#5d86c8", 0.25);
    c.drawImage(st.globe.canvas, center.x - R, center.y - R, 2 * R, 2 * R);
    if (!sunBehind) drawSun();
    // Spin axis, star direction, settlement.
    const ax0 = project(toScene([0, 0, -1.35])), ax1 = project(toScene([0, 0, 1.35]));
    if (ax0 && ax1) { c.strokeStyle = "rgba(230,230,255,.7)"; c.lineWidth = 1.5; c.setLineDash([5, 4]); c.beginPath(); c.moveTo(ax0.x, ax0.y); c.lineTo(ax1.x, ax1.y); c.stroke(); c.setLineDash([]); text("spin axis (north)", ax1.x + 6, ax1.y, "#dfe6ff"); }
    const site = [Math.cos(lat), 0, Math.sin(lat)], sq = project(toScene(site));
    const facing = rot(toScene(site), st.cam)[2] < 0;
    if (sq && facing) { c.fillStyle = "#ffd400"; c.beginPath(); c.arc(sq.x, sq.y, 5, 0, 2 * Math.PI); c.fill(); text("Riverbend", sq.x + 8, sq.y - 6, "#ffe680"); }
    text(`Star ${g.sun_elevation_deg > 0 ? fmt(g.sun_elevation_deg, 1) + "° above" : fmt(-g.sun_elevation_deg, 1) + "° below"} the settlement's horizon · tilt ${fmt(g.obliquity_deg, 1)}° · ` +
      `star's declination ${fmt(g.star_declination_deg, 1)}°` + (extraH ? ` · preview +${fmt(st.simT * 24, 0)} h` : ""), 12, st.h - 12, "#b8c2dc");
  }

  // Planet-fixed frame: z = spin axis, the settlement at longitude 0. The star stands over longitude -H.
  function sunVector(g, extraH) {
    const dec = g.star_declination_deg * Math.PI / 180, H = (g.star_hour_angle_deg + (extraH || 0)) * Math.PI / 180;
    return [Math.cos(dec) * Math.cos(-H), Math.cos(dec) * Math.sin(-H), Math.sin(dec)];
  }
  function toScene(v) { return [v[0], v[2], -v[1]]; }   // scene y is up = spin axis

  function OffscreenCanvasLike(n) {
    const cv = document.createElement("canvas"); cv.width = n; cv.height = n;
    this.canvas = cv; this.ctx = cv.getContext("2d"); this.width = n;
  }

  // ------------------------------------------------------------ picking and description
  function pick() {
    if (st.level === "region" && st.hover) {
      st.sel = st.hover;
      if (st.sel.home) { setLevel("system"); return; }
    } else if (st.level === "system" && st.hover && st.hover.home) { setLevel("planet"); return; }
    describe();
  }

  function describe() {
    if (!st || !st.data) return;
    const d = st.data, kids = [];
    const ariaBits = [];
    if (st.level === "region") {
      if (!d.region) {
        kids.push(el("h2", {}, "Region of stars"), el("p", {}, d.region_status === "computing" ? "Rebuilding this run's origins region. This takes a few seconds to a minute; the world keeps running." : (d.region_note || d.region_error)));
      } else {
        const R = d.region, alive = R.stars.filter(s => s.alive).length;
        kids.push(el("h2", {}, "Region of stars"),
          el("p", {}, `${fmt(R.t_myr, 0)} million years after it began (origins seed ${R.seed}). ${alive.toLocaleString()} individual stars shine; `,
            `${(R.stars.length - alive).toLocaleString()} have ended as white dwarfs, neutron stars or black holes. ${fmt(R.gas_msun, 0)} of ${fmt(R.mass_msun, 0)} solar masses is still gas (dashed sphere, radius ${fmt(R.radius_pc, 1)} pc).`),
          el("p", {}, "Click the ringed home star to go to its system."));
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
        el("p", {}, `Home planet: ${fmt(home.a_au, 3)} AU from the star (now ${fmt(home.r_now_au, 3)} AU), a year of ${fmt(home.year_days, 1)} days.`),
        el("p", {}, `The dark green ring is where the climate model is calibrated (${fmt(S.calibration_band_au[0], 3)}–${fmt(S.calibration_band_au[1], 3)} AU); the pale ring spans the habitable-zone limits it uses.`),
        el("p", {}, `${S.planets.length - 1} other planet${S.planets.length === 2 ? "" : "s"} known from origins.`),
        el("p", {}, "Click the home planet to see the globe."),
        d.region_note ? el("p", { class: "muted" }, d.region_note) : null);
      ariaBits.push(`Star system with ${S.planets.length} planets; the home planet is ringed in yellow.`);
    } else {
      const g = d.planet;
      kids.push(el("h2", {}, "Planet"),
        el("p", {}, `The settlement is at latitude ${fmt(g.site_latitude_deg, 1)}°. The star is ${g.sun_elevation_deg > 0 ? fmt(g.sun_elevation_deg, 1) + "° above" : fmt(-g.sun_elevation_deg, 1) + "° below"} its horizon.`),
        el("p", {}, `Axial tilt ${fmt(g.obliquity_deg, 1)}°; the star's declination today is ${fmt(g.star_declination_deg, 1)}°, which sets the season.`),
        g.mass_mearth ? el("p", {}, `Mass ${fmt(g.mass_mearth, 2)} Earth masses (from origins).`) : null);
      ariaBits.push(`Globe with the day side lit, the spin axis and the settlement marked.`);
    }
    st.info.replaceChildren(...kids, el("p", {}, label("model state")));
    const notes = st.level === "region" ? (d.region ? d.region.caveats : []) : st.level === "system" ? [d.system.note] : [d.planet.note];
    st.caveat.textContent = notes.length ? "Limits: " + notes.join("; ") + "." : "";
    st.canvas.setAttribute("aria-label", ariaBits.join(" ") + " Use the description beside it for the same information.");
  }

  // For the browser check (tools/ui_check.js): what is drawn, so it can be compared with the server's numbers.
  function debug() {
    if (!st) return null;
    const g = st.data && st.data.planet, lat = g ? g.site_latitude_deg * Math.PI / 180 : 0;
    return { level: st.level, bodies: st.bodies ? st.bodies.length : 0,
             siteSunDot: st.sun ? Math.cos(lat) * st.sun[0] + Math.sin(lat) * st.sun[2] : null };
  }

  return { open, close, debug };
})();
