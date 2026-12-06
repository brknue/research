// Observatory client. All text from the world is inserted with textContent (never as HTML).
"use strict";
const TOKEN = document.querySelector('meta[name="control-token"]').content;
const main = document.getElementById("main");
let status = null;
let people = {};

function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "text") e.textContent = v; else e.setAttribute(k, v);
  }
  for (const k of kids.flat(Infinity)) {
    if (k === null || k === undefined) continue;
    e.appendChild(typeof k === "string" || typeof k === "number" ? document.createTextNode(String(k)) : k);
  }
  return e;
}
function svg(tag, attrs, ...kids) {
  const e = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
  for (const k of kids.flat(Infinity)) if (k) e.appendChild(typeof k === "string" ? document.createTextNode(k) : k);
  return e;
}
const fmt = (x, d = 2) => (typeof x === "number" ? (Math.abs(x) >= 1000 ? Math.round(x).toLocaleString() : x.toFixed(d)) : (x === null || x === undefined ? "–" : String(x)));
function simTime(t) {
  const day = Math.floor(t / 1440), y = Math.floor(day / 365) + 1, d = (day % 365) + 1;
  const hh = String(Math.floor((t % 1440) / 60)).padStart(2, "0"), mm = String(t % 60).padStart(2, "0");
  return `Year ${y}, day ${d}, ${hh}:${mm}`;
}
const pname = id => (people[id] ? people[id] : `#${id}`);
const plink = id => el("a", { href: `#/person/${id}` }, pname(id));
const elink = id => el("a", { href: `#/event/${id}` }, `event ${id}`);
function table(headers, rows) {
  return el("div", { class: "scroll" }, el("table", {},
    el("thead", {}, el("tr", {}, headers.map(h => el("th", { scope: "col" }, h)))),
    el("tbody", {}, rows.map(r => el("tr", {}, r.map(c => el("td", {}, c)))))));
}
function kv(obj, keys) {
  return table(["Quantity", "Value"], (keys || Object.keys(obj)).map(k => [k.replaceAll("_", " "),
    typeof obj[k] === "object" && obj[k] !== null ? el("pre", {}, JSON.stringify(obj[k], null, 1)) : fmt(obj[k], 3)]));
}
const label = t => el("span", { class: "label" }, t);
const pre = o => el("pre", {}, JSON.stringify(o, null, 1));

async function get(cmd, args) {
  const q = new URLSearchParams(args || {}).toString();
  const r = await fetch(`/api/${cmd}${q ? "?" + q : ""}`);
  const j = await r.json();
  if (!j.ok) throw new Error(j.error || "request failed");
  return j.result;
}
async function control(cmd, args) {
  const r = await fetch("/api/control", { method: "POST", headers: { "Content-Type": "application/json", "X-Control-Token": TOKEN },
    body: JSON.stringify({ cmd, args: args || {} }) });
  const j = await r.json();
  if (!j.ok) throw new Error(j.error || "control failed");
  return j.result;
}

// ---------------------------------------------------------------- clock bar
async function refreshStatus() {
  try { status = await get("status"); } catch (e) { return; }
  const c = document.getElementById("clock");
  c.replaceChildren(
    el("span", {}, el("span", { class: "k" }, "Simulated "), el("strong", {}, status.sim_time)),
    el("span", { class: status.mode === "review" ? "mode-review" : "" }, status.mode === "review" ? `Reviewing recorded history (live world at ${status.live_time})` : "Live"),
    el("span", {}, el("span", { class: "k" }, "Elapsed "), `${fmt(status.elapsed_min / 1440, 2)} days`),
    el("span", {}, el("span", { class: "k" }, "Speed requested "), `${fmt(status.speed_requested, 0)}x`,
      el("span", { class: "k" }, " achieved "), status.paused ? "paused" : `${fmt(status.speed_achieved, 0)}x`),
    el("span", {}, el("span", { class: "k" }, "Seed "), String(status.seed), el("span", { class: "k" }, " branch "), status.branch),
    el("span", {}, el("span", { class: "k" }, "Checkpoints "), String(status.checkpoints.length)));
  document.getElementById("btn-play").textContent = status.paused ? "Resume" : "Pause";
}
document.getElementById("btn-play").addEventListener("click", async () => {
  try { await control(status && !status.paused ? "pause" : "resume"); } catch (e) { alert(e.message); }
  refreshStatus();
});
document.getElementById("btn-step1").addEventListener("click", async () => { await control("step", { minutes: 1 }); refreshStatus(); route(); });
document.getElementById("btn-step60").addEventListener("click", async () => { await control("step", { minutes: 60 }); refreshStatus(); route(); });
document.getElementById("speed").addEventListener("change", async e => { await control("set_speed", { speed: Number(e.target.value) }); refreshStatus(); });

// ---------------------------------------------------------------- views
async function viewSettlement() {
  const s = await get("settlement");
  const xs = s.places.map(p => p.x), ys = s.places.map(p => p.y);
  const minx = Math.min(...xs) - 40, maxx = Math.max(...xs) + 40, miny = Math.min(...ys) - 40, maxy = Math.max(...ys) + 40;
  const P = Object.fromEntries(s.places.map(p => [p.id, p]));
  const X = x => x - minx, Y = y => maxy - y;
  const map = svg("svg", { class: "map", viewBox: `0 0 ${maxx - minx} ${maxy - miny}`, role: "img",
    "aria-label": "Map of the settlement: places, paths (dashed paths have steps) and where people are" });
  for (const e of s.edges) {
    const a = P[e.a], b = P[e.b];
    map.appendChild(svg("line", { class: "edge" + (e.steps > 0 ? " steps" : ""), x1: X(a.x), y1: Y(a.y), x2: X(b.x), y2: Y(b.y) }));
  }
  for (const p of s.places) {
    map.appendChild(svg("circle", { class: "place", cx: X(p.x), cy: Y(p.y), r: 9 }));
    map.appendChild(svg("text", { x: X(p.x) + 12, y: Y(p.y) + 4 }, p.label));
    p.people.forEach((q, i) => map.appendChild(svg("circle", { class: "person", cx: X(p.x) - 6 + (i % 4) * 5, cy: Y(p.y) - 14 - Math.floor(i / 4) * 5, r: 2.4 })));
  }
  main.replaceChildren(el("h1", {}, "Settlement: Riverbend"),
    el("p", {}, "Map not to scale for labels; positions in metres. Dashed paths include steps.", label("model state")), map,
    el("h2", {}, "Places now"),
    table(["Place", "Indoor", "Light (lux)", "Noise (dB)", "People"], s.places.map(p => [p.label, p.indoor ? "yes" : "no", fmt(p.lux, 2), fmt(p.noise_db, 1),
      el("span", {}, p.people.map((q, i) => [i ? ", " : "", plink(q)]))])),
    el("h2", {}, "Paths"),
    table(["Path", "From", "To", "Length (m)", "Slope (%)", "Steps", "Surface", "Open"], s.edges.map(e => [e.id, e.a, e.b, e.length_m, e.slope_pct, e.steps, e.surface, e.open ? "yes" : "no"])),
    el("h2", {}, "Weather, water and food"),
    kv(s.env), kv({ market_food_kcal: s.market_food_kcal, well_low_threshold_l: s.well_low_threshold_l }),
    el("h2", {}, "Households"), table(["Household", "Members", "Water (L)", "Food (kcal)"], Object.values(s.households).map(h =>
      [h.id, el("span", {}, h.members.map((m, i) => [i ? ", " : "", plink(m)])), fmt(h.water_l, 1), fmt(h.food_kcal, 0)])),
    el("h2", {}, "Accessibility: route from each home"), el("p", { class: "muted" }, s.access_note),
    table(["Person", "Square", "Well", "River", "Hall", "Workshop", "Garden"], Object.entries(s.access_from_home).map(([n, row]) =>
      [n, ...["square", "well", "river", "hall", "workshop", "garden"].map(d => row[d] ? `${row[d].minutes} min${row[d].steps ? `, ${row[d].steps} steps` : ""}` : el("span", { class: "uncertain" }, "no usable route"))])),
    el("h2", {}, "Recent days"), table(["Day", "Rain (mm)", "Temp (C)", "Cloud", "Soil (mm)", "Well (L)"],
      s.weather_history.slice(-14).reverse().map(d => [d.day, d.rain_mm, d.temp_c, d.cloud, d.soil_mm, d.well_l])));
}

async function viewPeople() {
  const s = await get("settlement");
  main.replaceChildren(el("h1", {}, "People"),
    table(["Name", "Where", "Doing", "Pages"], s.people.map(p => [plink(p.id), p.place, p.activity || "–",
      el("span", {}, el("a", { href: `#/perspective/${p.id}` }, "what they can perceive now"))])));
}

function decisionsTable(decs) {
  return table(["Time", "Situation", "Chosen", "Options considered (utility)"], decs.slice().reverse().map(d => [simTime(d.t), d.situation, d.chosen,
    el("span", {}, d.options.map((o, i) => [i ? "; " : "", `${o.action} ${fmt(o.utility, 2)}`]))]));
}

async function viewPerson(id) {
  const p = await get("person", { id });
  const b = p.body_model_state;
  const rels = Object.entries(p.relationships);
  main.replaceChildren(
    el("h1", {}, `${p.name}`), el("p", {}, `${p.role}, ${p.life_stage}, age ${fmt(p.age_years, 1)}. At ${p.place}. `,
      el("a", { href: `#/perspective/${id}` }, "What can they perceive right now?")),
    el("h2", {}, "Now"), p.activity ? kv(p.activity) : el("p", {}, "Between activities."),
    p.paused_activity ? el("p", {}, `Paused activity: ${p.paused_activity.kind}, ${p.paused_activity.remaining} min left.`) : null,
    el("div", { class: "grid" },
      el("section", { class: "card" }, el("h2", {}, "What they feel", label("their experience")), kv(p.felt, ["unwell", "pain", "fatigue"])),
      el("section", { class: "card" }, el("h2", {}, "What others believe about them", label("others' beliefs")), pre(p.observed_by_others)),
      el("section", { class: "card" }, el("h2", {}, "Named explanation"), el("p", {}, p.diagnosis.note))),
    el("h2", {}, "Body", label("model state")),
    el("p", { class: "muted" }, b.condition_note || "No long-term condition recorded."),
    table(["Eye", "Refraction (D)", "Best acuity MAR (arcmin)", "Contrast factor", "Glare factor", "Pattern vision"],
      b.eyes.map((e, i) => [i ? "Left" : "Right", fmt(e.refraction_d, 2), fmt(e.base_mar_arcmin, 2), fmt(e.contrast_factor, 2), fmt(e.glare_factor, 2), e.functional ? "yes" : "no"])),
    kv({ hearing_loss_db_hl: b.ears.loss_db_hl, mobility: b.mobility.mode, walking_or_rolling_speed_m_s: b.mobility.speed_m_s,
      steps_unaided: b.mobility.steps_ok ? "yes" : "no", max_slope_pct: b.mobility.max_slope_pct, hand_dexterity: b.hand_dexterity,
      energy_deficit_kcal: b.energy_deficit_kcal, water_deficit_l: b.water_deficit_l, sleep_pressure: b.sleep_pressure,
      pain_0_10: b.pain_0_10, asleep: b.asleep ? "yes" : "no" }),
    b.conditions.length ? el("details", {}, el("summary", {}, "Conditions and their course (model state)"), pre(b.conditions)) : null,
    el("h2", {}, "Aids"), p.aids.glasses ? kv({ glasses: p.aids.glasses.id, powers_d: p.aids.glasses.powers.join(" / "), maker: pname(p.aids.glasses.maker),
      material: p.aids.glasses.material, scratch: p.aids.glasses.scratch, condition: p.aids.glasses.condition, worn_now: p.aids.worn ? "yes" : "no",
      habit_wear_outdoors: p.aids.habit_wear_outdoors }) : el("p", {}, "No glasses."),
    el("h2", {}, "Skills, preferences, goals"), pre({ skills: p.skills, preferences: p.preferences, goals: p.goals }),
    el("h2", {}, "Relationships", label("their own view")),
    table(["Person", "Familiarity", "Affection", "Resentment", "Gratitude", "Trust in promises", "Pages"], rels.map(([n, r]) =>
      [plink(r.id), fmt(r.familiarity), fmt(r.affection), fmt(r.resentment), fmt(r.gratitude), fmt(r.trust_promises_mean),
        el("span", {}, el("a", { href: `#/relationship/${id}/${r.id}` }, "history"), " · ", el("a", { href: `#/why/${id}/${r.id}` }, "missed greetings"))])),
    el("h2", {}, "Recent decisions", label("options and scores")), decisionsTable(p.decisions.slice(-15)),
    el("h2", {}, "Memories", label("their belief")),
    table(["Time", "Kind", "Source", "Confidence", "Content", "Event"], p.memories.slice().reverse().slice(0, 40).map(m =>
      [simTime(m.t), m.kind, m.source, fmt(m.confidence), JSON.stringify(m.content), m.event !== null ? elink(m.event) : "–"])),
    el("h2", {}, "Beliefs with history", label("their belief")),
    table(["Belief", "Versions (oldest first)"], Object.entries(p.beliefs).slice(-40).map(([k, v]) => [k,
      el("ol", {}, v.map(x => el("li", {}, `${simTime(x.t)}: ${JSON.stringify(x.value)} (conf ${fmt(x.confidence)}, ${x.source}${x.note ? ", " + x.note : ""})`)))])),
    el("h2", {}, "Recent events"), table(["Time", "Event", "Kind", "Summary"], p.recent_events.slice(0, 40).map(e =>
      [simTime(e.t), elink(e.id), e.kind, JSON.stringify(e.data).slice(0, 160)])));
}

async function viewPerspective(id) {
  const v = await get("perspective", { id });
  const blocks = v.others_here.map(o => {
    const f = o.model_probabilities.face, det = o.model_probabilities.detect;
    const ratio = f.detail_arcmin && f.mar_arcmin ? Math.max(0, Math.min(12, 4 * f.mar_arcmin / f.detail_arcmin)) : 0;
    const icon = svg("svg", { width: 90, height: 90, viewBox: "0 0 90 90", role: "img",
      "aria-label": `Model approximation of face blur for ${o.engine_truth_name}: blur ratio ${fmt(ratio, 2)}` },
      svg("defs", {}, svg("filter", { id: `b${o.engine_truth_id}` }, svg("feGaussianBlur", { stdDeviation: fmt(ratio, 2) }))),
      svg("g", { filter: `url(#b${o.engine_truth_id})` }, svg("circle", { cx: 45, cy: 45, r: 30, fill: "none", stroke: "currentColor", "stroke-width": 3 }),
        svg("circle", { cx: 35, cy: 40, r: 3, fill: "currentColor" }), svg("circle", { cx: 55, cy: 40, r: 3, fill: "currentColor" }),
        svg("path", { d: "M33 58 Q45 66 57 58", fill: "none", stroke: "currentColor", "stroke-width": 3 })));
    return el("section", { class: "card" },
      el("h3", {}, `${o.engine_truth_name}`, label("identity is model state")),
      el("div", { class: "row" }, icon, el("span", { class: "muted" }, "Model approximation, not what the person sees.")),
      kv({ distance_m: o.model_probabilities.dist_m, light_lux: o.model_probabilities.lux, glasses_worn: o.model_probabilities.lenses ? "yes" : "no",
        p_detect_someone: det.p, p_face_resolved: f.p, p_identify: o.model_probabilities.p_identify,
        mar_arcmin: f.mar_arcmin, defocus_d: f.defocus_d, pupil_mm: f.pupil_mm, face_detail_arcmin: f.detail_arcmin,
        p_voice_identified_if_they_speak: o.model_probabilities.voice.p_voice_id, noise_db: o.model_probabilities.noise_db }),
      el("p", {}, el("strong", {}, "Their current percept: "), o.their_current_percept ? `${o.their_current_percept.level}` +
        (o.their_current_percept.id_guess ? `, thinks it may be ${pname(o.their_current_percept.id_guess)} (confidence ${fmt(o.their_current_percept.id_conf)})` : "") : "nothing registered yet"));
  });
  main.replaceChildren(el("h1", {}, `${v.name}'s perspective`), el("p", {}, `${v.time} at ${v.place}. Light ${fmt(v.lux, 2)} lux, noise ${fmt(v.noise_db, 1)} dB. Glasses worn: ${v.glasses_worn ? "yes" : "no"}.`),
    el("p", {}, "Probabilities are computed without drawing random numbers, so opening this page does not change the world."),
    blocks.length ? el("div", { class: "grid" }, blocks) : el("p", {}, "No one else is here."),
    el("h2", {}, "What they feel"), kv(v.felt));
}

async function viewRelationship(a, b) {
  const r = await get("relationship", { a, b });
  const side = (x, y) => {
    const v = r[`view_of_${x}`];
    return el("section", { class: "card" }, el("h2", {}, `${pname(x)} about ${pname(y)}`, label("their own record")),
      v.now ? kv(v.now, ["familiarity", "affection", "resentment", "gratitude", "dependence", "commitment"]) : el("p", {}, "No record."),
      el("h3", {}, "What changed it"), table(["Time", "Field", "From", "To", "Why", "Event"], v.changes.slice().reverse().slice(0, 30).map(c =>
        [simTime(c.t), c.field, fmt(c.from), fmt(c.to), c.why, c.event !== null && c.event !== undefined ? elink(c.event) : "–"])),
      el("h3", {}, "Their memories involving the other"), table(["Time", "Kind", "Source", "Confidence", "Content"], v.memories.slice().reverse().map(m =>
        [simTime(m.t), m.kind, m.source, fmt(m.confidence), JSON.stringify(m.content)])),
      el("h3", {}, "Their beliefs about the other"), pre(v.beliefs));
  };
  main.replaceChildren(el("h1", {}, `${r.names[0]} and ${r.names[1]}`), el("div", { class: "grid" }, side(a, b), side(b, a)),
    el("h2", {}, "Shared encounters"), table(["Time", "Event", "Kind", "Detail"], r.shared_encounters.slice().reverse().map(e =>
      [simTime(e.t), elink(e.id), e.kind, JSON.stringify(e.data).slice(0, 200)])),
    el("h2", {}, "One-sided events", label("the other person was not told")), table(["Time", "Whose", "Event", "Kind"],
      r.one_sided_events.events.slice().reverse().map(e => [simTime(e.t), pname(e.actors[0]), elink(e.id), e.kind])));
}

async function viewWhy(a, b) {
  const w = await get("why", { a, b });
  main.replaceChildren(el("h1", {}, `Did ${pname(a)} walk past ${pname(b)}?`),
    el("p", {}, "Rows come from recorded events in the last two simulated days. Engine truth about who a figure really was is shown for you; the inhabitants did not have it."),
    table(["Time", "Whose record", "Kind", "What it says", "Event"], w.rows.map(r => {
      const d = r.event.data;
      let say = d.description || d.interpretation || d.choice || "";
      if (r.event.kind === "uncertain_figure_choice") say = `saw an unclear figure (confidence ${fmt(d.id_conf)}), chose: ${d.choice}; figure was really ${pname(d.engine_truth.figure_was)}`;
      if (r.event.kind === "missed_greeting_interpreted") say = `${pname(r.who)} estimated P(they saw me) = ${fmt(d.p_they_saw_me_est)}, P(ignored me) = ${fmt(d.p_snub)}: "${d.interpretation}"`;
      if (r.event.kind === "percept") say = `${d.description}; P(face resolved) ${fmt(d.terms.p_face)}, light ${fmt(d.terms.lux, 1)} lux, distance ${fmt(d.terms.dist_m, 1)} m, glasses ${d.terms.lenses ? "on" : "off"}`;
      return [simTime(r.event.t), pname(r.who), r.event.kind, say, elink(r.event.id)];
    })),
    el("h2", {}, "Did either learn what happened?"),
    w.learned.length ? table(["Time", "Explanation given", "Belief before", "after", "Event"], w.learned.map(e =>
      [simTime(e.t), e.data.explanation, fmt(e.data.p_snub_before), fmt(e.data.p_snub_after), elink(e.id)])) :
      el("p", {}, "No recorded conversation about it yet."));
}

async function viewEvent(id) {
  const v = await get("event", { id });
  const e = v.event;
  const link = c => el("li", {}, elink(c.event), ` (${c.link}${c.note ? ": " + c.note : ""})`, c.link === "inferred" ? el("span", { class: "uncertain" }, " attribution uncertain") : "");
  main.replaceChildren(el("h1", {}, `Event ${e.id}: ${e.kind}`), el("p", {}, v.time, e.place ? ` at ${e.place}` : "", v.engine_only ? label("model state only: no inhabitant knows this") : ""),
    el("p", {}, "People involved: ", el("span", {}, e.actors.map((a, i) => [i ? ", " : "", plink(a)]))),
    pre(e.data), el("h2", {}, "Direct causes"), e.causes.length ? el("ul", {}, e.causes.map(link)) : el("p", {}, "None recorded."),
    el("h2", {}, "Earlier conditions (upstream)"), table(["Time", "Event", "Kind"], v.upstream.map(u => [simTime(u.t), elink(u.id), u.kind])),
    el("h2", {}, "Recorded consequences (downstream)"), table(["Time", "Event", "Kind", "People"], v.downstream.map(u => [simTime(u.t), elink(u.id), u.kind,
      el("span", {}, u.actors.map((a, i) => [i ? ", " : "", plink(a)]))])));
}

async function viewEvents() {
  const params = new URLSearchParams(location.hash.split("?")[1] || "");
  const args = { limit: 200 };
  if (params.get("kind")) args.kind = params.get("kind");
  if (params.get("actor")) args.actor = params.get("actor");
  const evs = await get("events", args);
  const form = el("form", { class: "row", "aria-label": "Filter events" },
    el("label", { for: "f-kind" }, "Kind"), el("input", { id: "f-kind", name: "kind", value: params.get("kind") || "" }),
    el("label", { for: "f-actor" }, "Person id"), el("input", { id: "f-actor", name: "actor", inputmode: "numeric", value: params.get("actor") || "" }),
    el("button", { type: "submit" }, "Filter"));
  form.addEventListener("submit", ev => { ev.preventDefault(); const f = new FormData(form); location.hash = "#/events?" + new URLSearchParams([...f].filter(([k, v]) => v)).toString(); });
  main.replaceChildren(el("h1", {}, "Event history"), form, table(["Time", "Event", "Kind", "People", "Detail"], evs.map(e =>
    [simTime(e.t), elink(e.id), e.kind, el("span", {}, e.actors.map((a, i) => [i ? ", " : "", plink(a)])), JSON.stringify(e.data).slice(0, 140)])));
}

async function viewUniverse() {
  const u = await get("universe");
  main.replaceChildren(el("h1", {}, "Universe and planet"), el("p", {}, u.path.join("  >  ")),
    el("h2", {}, "Star", label("model state")), kv(u.star), el("h2", {}, "Planet"), kv(u.planet),
    el("h2", {}, "Settlement site now"), kv(u.site),
    el("p", {}, "Rules behind each number are listed under ", el("a", { href: "#/research" }, "Research and models"), "."));
}

async function viewTime() {
  const s = status || await get("status");
  const br = await get("branches");
  const save = el("form", { class: "row" }, el("label", { for: "cp" }, "Checkpoint name"), el("input", { id: "cp", required: "", pattern: "[A-Za-z0-9_\\-]{1,40}" }),
    el("button", { type: "submit" }, "Save now"));
  save.addEventListener("submit", async ev => { ev.preventDefault(); try { const r = await control("save", { name: save.querySelector("input").value }); alert(`Saved at ${simTime(r.t)}`); } catch (e) { alert(e.message); } route(); });
  const seek = el("form", { class: "row" }, el("label", { for: "sd" }, "Day"), el("input", { id: "sd", inputmode: "numeric", value: Math.floor(s.t / 1440) % 365 + 1 }),
    el("label", { for: "sh" }, "Hour"), el("input", { id: "sh", inputmode: "numeric", value: 8 }), el("button", { type: "submit" }, "Review recorded history at this time"));
  seek.addEventListener("submit", async ev => { ev.preventDefault();
    const y = Math.floor(s.live_t / 1440 / 365); const t = (y * 365 + Number(seek.querySelector("#sd").value) - 1) * 1440 + Number(seek.querySelector("#sh").value) * 60;
    try { await control("review_seek", { t }); } catch (e) { alert(e.message); } refreshStatus(); route(); });
  const exit = el("button", { type: "button" }, "Return to the live world"); exit.addEventListener("click", async () => { await control("review_exit"); refreshStatus(); route(); });
  const ivSel = el("select", { id: "iv" }, el("option", { value: "level" }, "Level the hall side entrance (remove its 2 steps)"),
    el("option", { value: "ill" }, "Ana catches a respiratory infection (controlled)"), el("option", { value: "noglasses" }, "Ana is not wearing her glasses"));
  const cpSel = el("select", { id: "fromcp" }, s.checkpoints.map(c => el("option", { value: c }, c)));
  const bform = el("form", { class: "row" }, el("label", { for: "bn" }, "New branch name"), el("input", { id: "bn", required: "", pattern: "[A-Za-z0-9_\\-]{1,40}" }),
    el("label", { for: "fromcp" }, "from checkpoint"), cpSel, el("label", { for: "iv" }, "change"), ivSel, el("button", { type: "submit" }, "Create branch"));
  bform.addEventListener("submit", async ev => { ev.preventDefault();
    const m = { level: { kind: "set_edge", edge: "hall_side_door", steps: 0 }, ill: { kind: "infect", person: 1 }, noglasses: { kind: "give_glasses_off", person: 1 } }[ivSel.value];
    try { await control("branch_create", { name: bform.querySelector("#bn").value, from_checkpoint: cpSel.value, interventions: [m] }); } catch (e) { alert(e.message); }
    refreshStatus(); route(); });
  main.replaceChildren(el("h1", {}, "Time, saves and branches"),
    el("p", {}, "Playback speed changes only how fast you watch. Every scheduled event is processed at every speed; if this computer cannot keep up, the achieved speed shown above is lower than requested."),
    kv({ mode: s.mode, simulated_time: s.sim_time, live_world_time: s.live_time, requested_speed: s.speed_requested, achieved_speed: s.speed_achieved,
      paused: s.paused ? "yes" : "no", events_recorded: s.events, pending_events: s.pending_events, keyframes: s.keyframes }),
    el("h2", {}, "Save"), save, el("p", {}, "Checkpoints on this branch: " + (s.checkpoints.join(", ") || "none")),
    el("div", { class: "row" }, s.checkpoints.map(c => { const b = el("button", { type: "button" }, `Restore ${c}`);
      b.addEventListener("click", async () => { if (confirm(`Restore checkpoint ${c}? Later history on this branch is discarded; other branches are kept.`)) { try { await control("restore", { name: c }); } catch (e) { alert(e.message); } refreshStatus(); route(); } }); return b; })),
    el("h2", {}, "Review recorded history"), seek, s.mode === "review" ? exit : null,
    el("h2", {}, "Branches"), table(["Branch", "Parent", "From", "Changes", ""], br.map(b => {
      const sw = el("button", { type: "button" }, "Switch"); sw.addEventListener("click", async () => { await control("branch_switch", { name: b.name }); refreshStatus(); route(); });
      return [b.name, b.parent || "–", b.from_checkpoint || simTime(b.from_t), JSON.stringify(b.interventions), b.name === s.branch ? "current" : sw]; })),
    bform, el("p", { class: "muted" }, "Assumptions active in this run:"), pre(s.assumptions));
}

let research = null;
async function viewResearch(rule) {
  if (!research) research = await (await fetch("/api/research")).json();
  const entries = research.entries || [];
  if (rule) {
    const e = entries.find(x => x.id === rule || (x.rules || []).includes(rule));
    main.replaceChildren(el("h1", {}, rule), e ? kv(e) : el("p", {}, "No entry found."), el("p", {}, el("a", { href: "#/research" }, "All entries")));
    return;
  }
  main.replaceChildren(el("h1", {}, "Research and models"), el("p", {}, "Each entry: claim type (established, hypothesis, design choice), status in code, rules and tests that use it."),
    table(["Id", "Domain", "Claim type", "Status", "Claim", "Rules"], entries.map(e => [el("a", { href: `#/research/${e.id}` }, e.id), e.domain, e.claim_type, e.status, e.claim, (e.rules || []).join(", ")])));
}

async function route() {
  main.classList.remove("wide");
  const h = location.hash.replace(/^#\//, "").split("?")[0].split("/");
  document.querySelectorAll(".tabs a").forEach(a => a.setAttribute("aria-current",
    (location.hash || "#/map").startsWith(a.getAttribute("href")) ? "page" : "false"));
  if (h[0] !== "map" && h[0] !== "" && typeof LivingMap !== "undefined") LivingMap.close();
  if (h[0] !== "cosmos" && typeof Cosmos !== "undefined") Cosmos.close();
  try {
    if (!Object.keys(people).length) { const s = await get("settlement"); s.people.forEach(p => people[p.id] = p.name); }
    switch (h[0]) {
      case "people": return await viewPeople();
      case "person": return await viewPerson(h[1]);
      case "perspective": return await viewPerspective(h[1]);
      case "relationship": return await viewRelationship(h[1], h[2]);
      case "why": return await viewWhy(h[1], h[2]);
      case "event": return await viewEvent(h[1]);
      case "events": return await viewEvents();
      case "universe": return await viewUniverse();
      case "cosmos": main.classList.add("wide"); return Cosmos.open(main);
      case "time": return await viewTime();
      case "research": return await viewResearch(h[1]);
      case "settlement": return await viewSettlement();
      default: main.classList.add("wide"); return LivingMap.open(main);
    }
  } catch (e) {
    main.replaceChildren(el("h1", {}, "Could not load this view"), el("p", {}, e.message));
  }
}
window.addEventListener("hashchange", () => { route(); main.focus(); });
refreshStatus().then(route);
setInterval(refreshStatus, 1000);
