"""Check every DOI in research/evidence.toml against Crossref; write research/verification.json.

For each source with a DOI the script fetches the Crossref record and compares
the title and year with the citation text. It does NOT check that the paper
supports the claim; that is recorded per source as 'support_check'.

Network: needs api.crossref.org (the simulator itself never needs a network).
Usage:  python3 tools/verify_refs.py
"""
import json
import os
import re
import ssl
import sys
import time
import tomllib
import urllib.parse
import urllib.request
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = "worldsim-refcheck/0.1 (research register verification)"


def ctx():
    for ca in (os.environ.get("SSL_CERT_FILE"), "/root/.ccr/ca-bundle.crt"):
        if ca and os.path.exists(ca):
            return ssl.create_default_context(cafile=ca)
    return ssl.create_default_context()


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]+", " ", s).split()


def fetch(url, tries=5):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            return json.load(urllib.request.urlopen(req, context=ctx(), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code == 429:
                time.sleep(5 * (i + 1))
                continue
            raise
    raise RuntimeError("rate limited")


def main():
    reg = tomllib.load(open(os.path.join(ROOT, "research", "evidence.toml"), "rb"))
    out = {"checked_at": time.strftime("%Y-%m-%d"), "method": "Crossref /works/{doi}; title word overlap >= 0.6 and year +/- 1",
           "sources": {}}
    for s in reg["source"]:
        rec = {"doi": s.get("doi") or None}
        if not s.get("doi"):
            rec["status"] = "no_doi"
            # try a bibliographic search so a missing DOI can be filled in later by hand
            try:
                q = urllib.parse.quote(s["citation"][:200])
                r = fetch(f"https://api.crossref.org/works?rows=1&select=DOI,title,issued&query.bibliographic={q}")
                it = (r or {}).get("message", {}).get("items", [])
                if it:
                    rec["best_search_match"] = {"doi": it[0]["DOI"], "title": (it[0].get("title") or [""])[0],
                                                "year": it[0].get("issued", {}).get("date-parts", [[None]])[0][0]}
            except Exception as e:  # noqa: BLE001
                rec["search_error"] = str(e)[:200]
            out["sources"][s["id"]] = rec
            time.sleep(1.0)
            continue
        try:
            r = fetch("https://api.crossref.org/works/" + urllib.parse.quote(s["doi"]))
        except Exception as e:  # noqa: BLE001
            rec.update(status="error", error=str(e)[:200])
            out["sources"][s["id"]] = rec
            continue
        if r is None:
            rec["status"] = "doi_not_found"
        else:
            m = r["message"]
            title = (m.get("title") or [""])[0]
            year = (m.get("issued", {}).get("date-parts", [[None]])[0] or [None])[0]
            tw, cw = set(norm(title)), set(norm(s["citation"]))
            overlap = len(tw & cw) / max(1, len(tw))
            years_in_cit = [int(y) for y in re.findall(r"\((\d{4})\)", s["citation"])]
            year_ok = year is not None and any(abs(year - y) <= 1 for y in years_in_cit)
            rec.update(crossref_title=title, crossref_year=year, crossref_container=(m.get("container-title") or [""])[0],
                       first_author=((m.get("author") or [{}])[0]).get("family"), title_overlap=round(overlap, 2),
                       year_match=year_ok, status="ok" if overlap >= 0.6 and year_ok else "mismatch")
        out["sources"][s["id"]] = rec
        time.sleep(1.0)
    path = os.path.join(ROOT, "research", "verification.json")
    json.dump(out, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    bad = {k: v["status"] for k, v in out["sources"].items() if v["status"] not in ("ok", "no_doi")}
    print(json.dumps({"ok": sum(v["status"] == "ok" for v in out["sources"].values()),
                      "no_doi": sum(v["status"] == "no_doi" for v in out["sources"].values()), "problems": bad}, indent=1))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
