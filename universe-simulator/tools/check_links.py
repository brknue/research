"""Check research <-> code <-> test links in both directions.

1. Every rule id written in the code has a register entry.
2. Every entry's code files exist and mention its id.
3. Every entry lists tests (unless deferred); each listed test exists and its
   docstring names the id.
4. Every test docstring 'Rules: ...' id has an entry, and that entry lists the test.
5. Every source an entry cites exists; DOIs verified by tools/verify_refs.py are 'ok'.
6. Required fields are present and claim_type/status use the allowed words.
Exit status 1 on any problem.  Usage: python3 tools/check_links.py
"""
import ast
import glob
import json
import os
import re
import sys
import tomllib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULE_RE = re.compile(r"\b([A-Z]{2,6}(?:-[A-Z0-9]{2,8})+-\d{2})\b")
REQUIRED = ("id", "domain", "claim_type", "status", "claim", "mechanism", "scale", "parameters", "sources",
            "evidence_quality", "population_context", "uncertainty", "validation", "code", "tests", "value_check")
CLAIM_TYPES = {"established", "simplified", "hypothesis", "design"}
STATUSES = {"researched", "implemented", "calibrated", "deferred"}


def test_index():
    """{'tests/f.py::Class::method': docstring}"""
    out = {}
    for path in glob.glob(os.path.join(ROOT, "tests", "test_*.py")):
        rel = os.path.relpath(path, ROOT).replace(os.sep, "/")  # register uses "/" on every OS
        with open(path, encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        for cls in tree.body:
            if isinstance(cls, ast.ClassDef):
                for fn in cls.body:
                    if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test"):
                        out[f"{rel}::{cls.name}::{fn.name}"] = ast.get_docstring(fn) or ""
    return out


def main():
    with open(os.path.join(ROOT, "research", "evidence.toml"), "rb") as fh:
        reg = tomllib.load(fh)
    entries = {e["id"]: e for e in reg["entry"]}
    sources = {s["id"]: s for s in reg["source"]}
    ver_path = os.path.join(ROOT, "research", "verification.json")
    ver = json.load(open(ver_path, encoding="utf-8"))["sources"] if os.path.exists(ver_path) else {}
    problems = []
    if len(entries) != len(reg["entry"]):
        problems.append("duplicate entry ids")
    code_ids = {}
    for pat in ("worldsim/**/*.py", "tools/*.py", "observatory/*.js"):
        for path in glob.glob(os.path.join(ROOT, pat), recursive=True):
            rel = os.path.relpath(path, ROOT).replace(os.sep, "/")  # register uses "/" on every OS
            if rel in ("tools/check_links.py",):
                continue
            for rid in set(RULE_RE.findall(open(path, encoding="utf-8").read())):
                code_ids.setdefault(rid, set()).add(rel)
    for rid, files in sorted(code_ids.items()):
        if rid not in entries:
            problems.append(f"code mentions {rid} ({', '.join(sorted(files))}) but the register has no entry")
    tests = test_index()
    test_rules = {}
    for tid, doc in tests.items():
        m = re.search(r"Rules:\s*([^.]*)\.", doc)
        ids = set(RULE_RE.findall(m.group(1))) if m else set()
        if not ids:
            problems.append(f"{tid} names no rule in its docstring ('Rules: X, Y.')")
        test_rules[tid] = ids
        for rid in ids:
            if rid not in entries:
                problems.append(f"{tid} names {rid}, which has no register entry")
            elif tid not in entries[rid]["tests"]:
                problems.append(f"{tid} names {rid} but the entry does not list this test")
    for rid, e in entries.items():
        for f in REQUIRED:
            if f not in e:
                problems.append(f"{rid}: missing field {f}")
        if e.get("claim_type") not in CLAIM_TYPES:
            problems.append(f"{rid}: claim_type must be one of {sorted(CLAIM_TYPES)}")
        if e.get("status") not in STATUSES:
            problems.append(f"{rid}: status must be one of {sorted(STATUSES)}")
        for f in e.get("code", []):
            p = os.path.join(ROOT, f)
            if not os.path.exists(p):
                problems.append(f"{rid}: code file {f} does not exist")
            elif rid not in open(p, encoding="utf-8").read():
                problems.append(f"{rid}: code file {f} does not mention the id")
        if not e.get("tests") and e.get("status") != "deferred":
            problems.append(f"{rid}: implemented rule with no test")
        for t in e.get("tests", []):
            if t not in tests:
                problems.append(f"{rid}: test {t} does not exist")
            elif rid not in test_rules.get(t, set()):
                problems.append(f"{rid}: test {t} does not name the rule in its docstring")
        for s in e.get("sources", []):
            if s not in sources:
                problems.append(f"{rid}: cites unknown source {s}")
        if e.get("claim_type") in ("established", "simplified") and not e.get("sources") and \
                e.get("domain") not in ("engineering",) and "physics" not in e.get("evidence_quality", "") and \
                e.get("evidence_quality") not in ("high", "high (physics)"):
            problems.append(f"{rid}: {e['claim_type']} claim without a source")
    for sid, s in sources.items():
        if s.get("doi"):
            st = ver.get(sid, {}).get("status")
            if st != "ok":
                problems.append(f"{sid}: DOI not verified (status {st}); run tools/verify_refs.py")
        elif "GAP" not in s.get("support_check", "") and sid not in ver:
            problems.append(f"{sid}: no DOI and no recorded gap")
    used = {s for e in entries.values() for s in e.get("sources", [])}
    for sid in sources:
        if sid not in used:
            problems.append(f"{sid}: source cited by no entry")
    summary = {"entries": len(entries), "sources": len(sources), "tests": len(tests),
               "rule_ids_in_code": len(code_ids), "dois_verified": sum(1 for v in ver.values() if v.get("status") == "ok"),
               "problems": len(problems)}
    for p in problems:
        print("PROBLEM:", p)
    print(json.dumps(summary))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
