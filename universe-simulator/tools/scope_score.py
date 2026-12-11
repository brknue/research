"""Compute how complete the simulation is against docs/SCOPE.md (equal weights; scores 0, 0.5 or 1)."""
import pathlib
import re
import sys

ROW = re.compile(r"^\| (S\d\d) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|")


def score(path):
    rows = []
    for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
        m = ROW.match(line)
        if m:
            v = float(m.group(4).strip())
            if v not in (0.0, 0.5, 1.0):
                raise ValueError(f"{m.group(1)}: score must be 0, 0.5 or 1, not {v}")
            rows.append((m.group(1), m.group(2).strip(), m.group(3).strip(), v))
    ids = [r[0] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate item ids")
    return rows


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent.parent / "docs" / "SCOPE.md"
    rows = score(path)
    total = sum(r[3] for r in rows)
    areas = {}
    for _, area, _, v in rows:
        a = areas.setdefault(area, [0.0, 0])
        a[0] += v
        a[1] += 1
    for area, (s, n) in areas.items():
        print(f"{area:20s} {s:4.1f} / {n:2d}")
    print(f"total                {total:4.1f} / {len(rows)} = {100 * total / len(rows):.1f} %")


if __name__ == "__main__":
    main()
