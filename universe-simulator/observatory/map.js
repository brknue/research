// Living map (rule OBS-MAP-01): the settlement drawn to scale, people moving along their paths, daylight and rain.
// Observer view of model state: nothing here is sent to the world, and the world cannot see what is drawn.
// All world text is inserted with textContent. Uses el(), svg(), get(), fmt(), plink() from app.js.
"use strict";

const LivingMap = (() => {
  const HOUSE_COLOURS = ["#1f77b4", "#d62728", "#2ca02c", "#9467bd", "#e377c2", "#8c564b", "#17becf", "#bcbd22"];
  const SURFACE = { paved: "#a9a196", dirt: "#9a7448", gravel: "#8d8d86" };
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let st = null;            // view state while the map is open

  // Daylight 0..1 from outdoor illuminance on a log scale (0.001 lx night floor .. ~3000 lx overcast day).
  const daylight = lux => Math.max(0, Math.min(1, (Math.log10(Math.max(lux, 0.001)) + 3) / 6.5));
  const mix = (a, b, f) => {
    const p = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
    const [x, y] = [p(a), p(b)];
    return "#" + x.map((v, i) => Math.round(v + (y[i] - v) * f).toString(16).padStart(2, "0")).join("");
  };

  function open(container) {
    if (st && st.container === container && container.contains(st.svgEl)) { poll(); return; }  // keep zoom and selection
    close();
    st = { container, snap: null, prev: null, tSnap: 0, sel: null, timer: null, raf: null, view: null, nodes: {},
           drag: null, households: {} };
    const svgEl = svg("svg", { class: "lmap", role: "img", tabindex: "0",
      "aria-label": "Living map of the settlement, to scale. People are coloured circles with their initial; select a person in the list beside the map for details." });
    const hud = el("div", { class: "lmap-hud", "aria-live": "off" });
    const zoomIn = el("button", { type: "button", title: "Zoom in", "aria-label": "Zoom in" }, "+");
    const zoomOut = el("button", { type: "button", title: "Zoom out", "aria-label": "Zoom out" }, "−");
    const fit = el("button", { type: "button", title: "Show the whole settlement" }, "Fit");
    const tools = el("div", { class: "lmap-tools" }, zoomIn, zoomOut, fit);
    const list = el("ul", { class: "lmap-list", "aria-label": "People" });
    const detail = el("section", { class: "lmap-detail", "aria-live": "polite", "aria-label": "Selected person" },
      el("p", { class: "muted" }, "Select someone on the map or in the list to see what they are doing, how they feel and why."));
    const legend = el("p", { class: "lmap-legend muted" },
      "To scale, in metres. Buildings are filled squares, open places are pale areas. Path width is the true width; ",
      "dashed paths have steps. A faded person is asleep; a red ring means they feel unwell; a line joins people talking. ",
      "Positions on a path are drawn on a straight line between the two places.", label("model state"));
    const wrap = el("div", { class: "lmap-wrap" }, el("div", { class: "lmap-stage" }, svgEl, hud, tools),
      el("aside", { class: "lmap-side" }, el("h2", {}, "People"), list, detail));
    container.replaceChildren(el("h1", {}, "Living map"), wrap, legend);
    Object.assign(st, { svgEl, hud, list, detail });

    zoomIn.addEventListener("click", () => zoom(0.7));
    zoomOut.addEventListener("click", () => zoom(1 / 0.7));
    fit.addEventListener("click", () => { st.view = null; layout(); });
    svgEl.addEventListener("wheel", e => { e.preventDefault(); zoom(e.deltaY < 0 ? 0.85 : 1 / 0.85, e); }, { passive: false });
    svgEl.addEventListener("pointerdown", e => {
      if (e.target.closest(".lm-person")) return;
      st.drag = { x: e.clientX, y: e.clientY, v: { ...st.view } }; svgEl.setPointerCapture(e.pointerId);
    });
    svgEl.addEventListener("pointermove", e => {
      if (!st.drag) return;
      const k = mpp();
      st.view.x = st.drag.v.x - (e.clientX - st.drag.x) * k; st.view.y = st.drag.v.y - (e.clientY - st.drag.y) * k;
      applyView();
    });
    svgEl.addEventListener("pointerup", () => { st.drag = null; });
    svgEl.addEventListener("keydown", e => {
      const k = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
      if (k) { e.preventDefault(); st.view.x += k[0] * st.view.w * 0.1; st.view.y += k[1] * st.view.h * 0.1; applyView(); }
      if (e.key === "+" || e.key === "=") zoom(0.7);
      if (e.key === "-") zoom(1 / 0.7);
    });
    poll();
    st.timer = setInterval(poll, 500);
    if (!reduceMotion) st.raf = requestAnimationFrame(frame);
  }

  function close() {
    if (!st) return;
    clearInterval(st.timer);
    if (st.raf) cancelAnimationFrame(st.raf);
    st = null;
  }

  // Map coordinates: x east, y north (metres) -> SVG x right, y down.
  const X = x => x, Y = y => -y;

  async function poll() {
    if (!st) return;
    let m;
    try { m = await get("map"); } catch (e) { if (st) st.hud.textContent = "Map unavailable: " + e.message; return; }
    if (!st) return;
    st.prev = st.snap ? currentPositions() : null;
    st.snap = m;
    st.tSnap = performance.now();
    m.households.forEach((h, i) => { st.households[h] = HOUSE_COLOURS[i % HOUSE_COLOURS.length]; });
    if (!st.nodes.ground) build(m);
    update(m);
    if (reduceMotion) placePeople(1);
  }

  function bounds(m) {
    const xs = m.places.flatMap(p => [p.x - p.half, p.x + p.half]), ys = m.places.flatMap(p => [p.y - p.half, p.y + p.half]);
    const pad = 30;
    return { x: Math.min(...xs) - pad, y: -Math.max(...ys) - pad, w: Math.max(...xs) - Math.min(...xs) + 2 * pad,
             h: Math.max(...ys) - Math.min(...ys) + 2 * pad };
  }

  // Fit the settlement and widen the view to the frame's shape, so the whole frame is used.
  function layout() {
    if (!st || !st.snap) return;
    const b = bounds(st.snap), r = st.svgEl.getBoundingClientRect();
    const aspect = r.width > 0 && r.height > 0 ? r.width / r.height : 1.6;
    if (b.w / b.h < aspect) { const w = b.h * aspect; b.x -= (w - b.w) / 2; b.w = w; }
    else { const h = b.w / aspect; b.y -= (h - b.h) / 2; b.h = h; }
    st.view = b;
    applyView();
  }

  function applyView() {
    const v = st.view;
    st.svgEl.setAttribute("viewBox", `${v.x} ${v.y} ${v.w} ${v.h}`);
    scaleMarks();
  }

  function zoom(f, e) {
    const v = st.view;
    let cx = v.x + v.w / 2, cy = v.y + v.h / 2;
    if (e) {
      const r = st.svgEl.getBoundingClientRect();
      cx = v.x + (e.clientX - r.left) / r.width * v.w; cy = v.y + (e.clientY - r.top) / r.height * v.h;
    }
    const w = Math.max(20, Math.min(bounds(st.snap).w * 3, v.w * f)), h = w * v.h / v.w;
    st.view = { x: cx - (cx - v.x) * w / v.w, y: cy - (cy - v.y) * h / v.h, w, h };
    applyView();
  }

  // Metres per screen pixel, so people and labels keep a readable size at any zoom.
  const mpp = () => {
    if (!st.view) return 1;
    const r = st.svgEl.getBoundingClientRect();
    return Math.max(st.view.w / Math.max(1, r.width), st.view.h / Math.max(1, r.height));
  };

  function build(m) {
    const g = svg("g", {});
    const ground = svg("rect", { x: -5000, y: -5000, width: 10000, height: 10000 });
    const paths = svg("g", {}), placesG = svg("g", {}), talk = svg("g", {}), ppl = svg("g", {}), labels = svg("g", {});
    const rain = svg("g", { class: "lm-rain" });
    const P = Object.fromEntries(m.places.map(p => [p.id, p]));
    for (const e of m.edges) {
      const a = P[e.a], b = P[e.b];
      const line = svg("line", { x1: X(a.x), y1: Y(a.y), x2: X(b.x), y2: Y(b.y), stroke: SURFACE[e.surface] || "#999",
        "stroke-width": e.width_m, "stroke-linecap": "round" });
      if (e.steps > 0) line.setAttribute("stroke-dasharray", `${e.width_m * 1.2} ${e.width_m * 0.6}`);
      if (!e.open) { line.setAttribute("stroke", "#c0392b"); line.setAttribute("stroke-dasharray", "4 4"); }
      line.appendChild(svg("title", {}, `${e.id}: ${e.length_m} m, slope ${e.slope_pct} %, ${e.steps} steps, ${e.surface}${e.open ? "" : ", closed"}`));
      paths.appendChild(line);
    }
    const placeNodes = {};
    for (const p of m.places) {
      const r = svg("rect", { x: X(p.x) - p.half, y: Y(p.y) - p.half, width: 2 * p.half, height: 2 * p.half,
        rx: p.indoor ? 0.5 : p.half * 0.3, class: p.indoor ? "lm-building" : "lm-open" });
      r.appendChild(svg("title", {}, p.label));
      placesG.appendChild(r);
      const t = svg("text", { class: "lm-label", x: X(p.x), y: Y(p.y) - p.half }, p.label);
      labels.appendChild(t);
      placeNodes[p.id] = { rect: r, text: t, p };
    }
    // Rain streaks, drawn in a fixed grid over the whole settlement and shown only when it is raining.
    const b = bounds(m);
    for (let i = 0; i < 140; i++) {
      const x = b.x + ((i * 97) % 100) / 100 * b.w, y = b.y + ((i * 61) % 100) / 100 * b.h;
      rain.appendChild(svg("line", { x1: x, y1: y, x2: x - 4, y2: y + 12 }));
    }
    g.append(ground, paths, placesG, labels, talk, ppl, rain);
    st.svgEl.appendChild(g);
    Object.assign(st.nodes, { ground, paths, placesG, talk, ppl, labels, rain, placeNodes, people: {} });
    for (const q of m.people) {
      const c = svg("circle", { r: 1, fill: st.households[q.household], class: "lm-dot" });
      const ring = svg("circle", { r: 1, class: "lm-ring" });
      const t = svg("text", { class: "lm-initial" }, q.name[0]);
      const z = svg("text", { class: "lm-z" }, "z");
      const title = svg("title", {}, q.name);
      const grp = svg("g", { class: "lm-person", "data-id": q.id }, ring, c, t, z, title);
      grp.addEventListener("click", () => select(q.id));
      ppl.appendChild(grp);
      st.nodes.people[q.id] = { grp, c, ring, t, z, title };
      const btn = el("button", { type: "button", class: "lmap-who", "aria-pressed": "false" },
        el("span", { class: "lm-swatch", "aria-hidden": "true" }), el("span", { class: "lm-name" }, q.name), el("span", { class: "lm-doing muted" }, ""));
      btn.querySelector(".lm-swatch").style.background = st.households[q.household];
      btn.addEventListener("click", () => select(q.id));
      st.list.appendChild(el("li", {}, btn));
      st.nodes.people[q.id].btn = btn;
    }
    layout();
  }

  function scaleMarks() {
    if (!st || !st.nodes.ground) return;
    const k = mpp();
    for (const n of Object.values(st.nodes.people)) {
      n.c.setAttribute("r", 7 * k); n.ring.setAttribute("r", 10 * k);
      n.t.setAttribute("font-size", 9 * k); n.z.setAttribute("font-size", 10 * k);
    }
    for (const n of Object.values(st.nodes.placeNodes)) n.text.setAttribute("font-size", 11 * k);
    st.nodes.rain.setAttribute("stroke-width", 1 * k);
  }

  function update(m) {
    const day = daylight(m.light.outdoor_lux);
    st.nodes.ground.setAttribute("fill", mix("#18213a", "#dfe8cf", day));
    for (const n of Object.values(st.nodes.placeNodes)) {
      const lit = n.p.indoor && day < 0.35 && (m.places.find(p => p.id === n.p.id) || {}).lux > 5;
      n.rect.classList.toggle("lm-lit", !!lit);
      n.text.setAttribute("fill", day < 0.35 ? "#e8e8e8" : "#1b1b1b");
    }
    st.nodes.rain.classList.toggle("on", m.weather.rain_mm > 0.5 && m.weather.wet);
    const wx = m.weather.wet ? `rain ${fmt(m.weather.rain_mm, 1)} mm today` : "dry";
    st.hud.replaceChildren(el("strong", {}, m.time), " · ",
      m.light.sun_elevation_deg > 0 ? `sun ${fmt(m.light.sun_elevation_deg, 0)}° up` : "sun below the horizon", " · ",
      `${fmt(m.light.outdoor_lux, m.light.outdoor_lux < 10 ? 3 : 0)} lx outdoors · ${fmt(m.temperature_c, 1)} °C · ${wx}`);
    st.nodes.talk.replaceChildren();
    const byId = Object.fromEntries(m.people.map(q => [q.id, q]));
    for (const q of m.people) {
      const n = st.nodes.people[q.id];
      n.grp.classList.toggle("asleep", q.asleep);
      n.grp.classList.toggle("unwell", q.felt.unwell > 0.3);
      n.grp.classList.toggle("selected", st.sel === q.id);
      n.z.style.display = q.asleep ? "" : "none";
      n.title.textContent = `${q.name}: ${q.activity_words}`;
      n.btn.querySelector(".lm-doing").textContent = q.walking ? `walking to ${placeLabel(q.walking.destination)}` : q.activity_words;
      n.btn.setAttribute("aria-pressed", String(st.sel === q.id));
      for (const o of q.talking_with) if (o > q.id && byId[o]) {
        st.nodes.talk.appendChild(svg("line", { class: "lm-talk", "data-a": q.id, "data-b": o }));
      }
    }
    if (st.sel !== null) showDetail(byId[st.sel]);
    scaleMarks();
  }

  const placeLabel = id => { const p = st.snap.places.find(x => x.id === id); return p ? p.label : id; };

  function currentPositions() {
    const out = {};
    for (const [id, n] of Object.entries(st.nodes.people || {})) out[id] = { x: Number(n.grp.dataset.x), y: Number(n.grp.dataset.y) };
    return out;
  }

  // Glide from the previous drawn position to the new one over one poll interval.
  function placePeople(f) {
    const m = st.snap;
    for (const q of m.people) {
      const n = st.nodes.people[q.id];
      const a = st.prev && st.prev[q.id] && !isNaN(st.prev[q.id].x) ? st.prev[q.id] : { x: q.x, y: q.y };
      const x = a.x + (q.x - a.x) * f, y = a.y + (q.y - a.y) * f;
      n.grp.dataset.x = x; n.grp.dataset.y = y;
      n.grp.setAttribute("transform", `translate(${X(x)} ${Y(y)})`);
      n.z.setAttribute("x", 6 * mpp()); n.z.setAttribute("y", -6 * mpp());
    }
    for (const l of st.nodes.talk.children) {
      const A = st.nodes.people[l.dataset.a].grp.dataset, B = st.nodes.people[l.dataset.b].grp.dataset;
      l.setAttribute("x1", X(+A.x)); l.setAttribute("y1", Y(+A.y)); l.setAttribute("x2", X(+B.x)); l.setAttribute("y2", Y(+B.y));
      l.setAttribute("stroke-width", 2 * mpp());
    }
  }

  function frame() {
    if (!st) return;
    if (st.snap) placePeople(Math.min(1, (performance.now() - st.tSnap) / 500));
    st.raf = requestAnimationFrame(frame);
  }

  function select(id) {
    st.sel = id;
    const q = st.snap.people.find(p => p.id === id);
    update(st.snap);
    showDetail(q);
  }

  function bar(name, v) {
    const pct = Math.round(Math.max(0, Math.min(1, v)) * 100);
    const meter = el("meter", { min: "0", max: "1", value: String(v), "aria-label": `${name} ${pct} percent` });
    return el("div", { class: "lm-bar" }, el("span", {}, name), meter, el("span", { class: "muted" }, `${pct}%`));
  }

  function showDetail(q) {
    if (!q) return;
    const kids = [el("h3", {}, q.name, " ", el("span", { class: "muted" }, `(${q.role})`))];
    if (q.walking) {
      kids.push(el("p", {}, `Walking to ${placeLabel(q.walking.destination)} for “${q.walking.purpose.replaceAll("_", " ")}”, `,
        `${Math.round(q.walking.progress * 100)}% along the path ${q.walking.edge}.`));
    } else {
      kids.push(el("p", {}, `${q.activity_words[0].toUpperCase()}${q.activity_words.slice(1)} at ${placeLabel(q.place)}.`,
        q.talking_with.length ? ` Talking with ${q.talking_with.map(pname).join(", ")}.` : ""));
    }
    if (q.mobility !== "walk") kids.push(el("p", { class: "muted" }, `Gets around by ${q.mobility.replaceAll("_", " ")}.`));
    kids.push(el("h4", {}, "What they feel ", label("their own sense")),
      bar("Unwell", q.felt.unwell), bar("Pain", q.felt.pain / 10), bar("Tired", q.felt.fatigue),
      bar("Hungry", q.felt.hunger), bar("Thirsty", q.felt.thirst));
    const d = q.last_decision;
    if (d) {
      const chosen = d.options.find(o => o.action === d.chosen);
      const others = d.options.filter(o => o.action !== d.chosen).slice(0, 3);
      kids.push(el("h4", {}, "Their last decision"),
        el("p", {}, `${d.time}, ${d.situation}: chose `, el("strong", {}, d.chosen.replaceAll("_", " ")),
          chosen ? ` (score ${fmt(chosen.utility, 2)})` : "", others.length ? " over " : "",
          others.map((o, i) => [i ? ", " : "", `${o.action.replaceAll("_", " ")} (${fmt(o.utility, 2)})`])),
        el("p", { class: "muted" }, "Choices are probabilistic: the highest score is the most likely, not certain."));
    }
    kids.push(el("p", {}, el("a", { href: `#/person/${q.id}` }, "Full record and every reason"), " · ",
      el("a", { href: `#/perspective/${q.id}` }, "What can they perceive?")));
    st.detail.replaceChildren(...kids);
  }

  window.addEventListener("resize", () => { if (st) layout(); });
  return { open, close };
})();
