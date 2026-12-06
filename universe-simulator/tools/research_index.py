"""Write research/INDEX.md from research/evidence.toml and research/verification.json."""
import collections
import json
import os
import tomllib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

REQUESTED_DOMAINS = [
    ("Cosmology, gravity, stellar and planetary formation, stellar evolution, orbits, radiation, thermodynamics, geochemistry, climate",
     ["physics", "orbital mechanics", "stellar astrophysics", "star formation", "planets", "climate", "sky"],
     "cosmology (no expanding-universe model), geochemistry, atmospheric composition, gas cooling physics"),
    ("Water, atmosphere, soils, nutrient cycles, ecosystems, seasons, succession, environmental change",
     ["environment"], "nutrient cycles, ecosystems, succession, atmosphere chemistry: not researched yet"),
    ("Origins of life, inheritance, mutation, selection, drift, migration, reproduction, development, extinction, human evolution",
     ["origins of life"], "everything except the abiogenesis-rate hypothesis: not researched yet"),
    ("Anatomy, physiology, senses, pain, fatigue, sleep, nutrition, immunity, ageing, illness, injury, disability, assistive technology, accessibility",
     ["vision", "vision / perception", "hearing", "hearing / perception", "body", "illness", "chronic condition", "accessibility"],
     "nutrition physiology, immunity beyond one infection course, injury, rehabilitation, touch, smell"),
    ("Neuroscience and cognition: perception, attention, memory, motor learning, language, uncertainty, planning, limits of explanation",
     ["cognition"], "attention capture, motor learning, language, planning: design placeholders without sources"),
    ("Development, caregiving, play, attachment, friendship, attraction, love, emotions, cooperation, communication, individual variation",
     ["relationships"], "no sourced entry yet; relationship dimensions are design choices"),
    ("Cultural transmission, writing, tools, craft, technology, economics, institutions, power, inequality, conflict, peace",
     [], "not researched yet (lens making exists as a seeded craft only)"),
]


def main():
    reg = tomllib.load(open(os.path.join(ROOT, "research", "evidence.toml"), "rb"))
    ver = json.load(open(os.path.join(ROOT, "research", "verification.json"), encoding="utf-8"))
    srcs = {s["id"]: s for s in reg["source"]}
    by_dom = collections.defaultdict(list)
    for e in reg["entry"]:
        by_dom[e["domain"]].append(e)
    L = ["# Research index", "",
         f"Generated from `research/evidence.toml` (register {reg['register_version']}) by `tools/research_index.py`. "
         f"DOIs checked against Crossref on {ver['checked_at']} (`research/verification.json`).", "",
         "Read this first: **claim_type** separates an established observation, a simplified use of one, an uncertain "
         "hypothesis (selectable, off by default where it matters) and a design choice. **value_check** says whether the "
         "numbers in the code have been compared with the source text. Most have not yet; that is the main research gap.", "",
         "## Coverage of the requested research domains", "",
         "| Requested domain | Entries | Not yet covered |", "|---|---|---|"]
    for title, doms, gap in REQUESTED_DOMAINS:
        n = sum(len(by_dom.get(d, [])) for d in doms)
        L.append(f"| {title} | {n} | {gap} |")
    L += ["", "Engineering and security rules (clock, saves, sandbox) are listed under their own domains below.", "",
          "## Entries by domain", ""]
    for dom in sorted(by_dom):
        L += [f"### {dom}", "", "| ID | Type | Status | Claim | Sources | Value check | Tests |", "|---|---|---|---|---|---|---|"]
        for e in by_dom[dom]:
            tests = "<br>".join(f"`{t.split('::')[-1]}`" for t in e["tests"])
            L.append(f"| `{e['id']}` | {e['claim_type']} | {e['status']} | {e['claim']} | "
                     f"{', '.join(e['sources']) or '-'} | {e['value_check']} | {tests} |")
        L.append("")
    L += ["## Sources", "", "| ID | Citation | DOI | Crossref | What it is cited for | Support check |", "|---|---|---|---|---|---|"]
    for sid, s in srcs.items():
        v = ver["sources"].get(sid, {})
        doi = f"[{s['doi']}](https://doi.org/{s['doi']})" if s.get("doi") else "none"
        L.append(f"| `{sid}` | {s['citation']} | {doi} | {v.get('status', 'unchecked')} | {s['supports']} | {s['support_check']} |")
    gaps = [(e["id"], e["gaps"]) for e in reg["entry"] if e.get("gaps")] + \
           [(sid, s["support_check"]) for sid, s in srcs.items() if "GAP" in s["support_check"]]
    L += ["", "## Recorded gaps", ""] + [f"- `{i}`: {g}" for i, g in gaps]
    L += ["- All entries with value_check 'not yet': compare the numbers in code with the cited text.",
          "- Participatory research: no disabled person has reviewed the disability models; the cited first-person "
          "studies (Hammel 2008, Rosenberg 2012, Meyers 2002) inform which features exist, not their parameters.", ""]
    open(os.path.join(ROOT, "research", "INDEX.md"), "w", encoding="utf-8").write("\n".join(L))
    print("wrote research/INDEX.md:", len(reg["entry"]), "entries,", len(srcs), "sources,", len(gaps), "explicit gaps")


if __name__ == "__main__":
    main()
