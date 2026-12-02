import json
import sys
from pathlib import Path

mode, filename = sys.argv[1:]
report = json.loads(Path(filename).read_text(encoding="utf-8"))
if mode == "backend":
    data = report["totals"]
    checks = [
        ("statements", data["covered_lines"], data["num_statements"], 74),
        ("branches", data["covered_branches"], data["num_branches"], 70),
    ]
elif mode == "frontend":
    data = report["total"]
    checks = [
        (name, data[name]["covered"], data[name]["total"], minimum)
        for name, minimum in (("statements", 77), ("branches", 66))
    ]
else:
    raise SystemExit(f"Unknown coverage mode: {mode}")

failed = False
for name, covered, total, minimum in checks:
    actual = 100 * covered / total if total else 0
    print(f"{mode} {name}: {actual:.2f}% (required {minimum}%)")
    failed |= not (0 < total and 0 <= covered <= total and 100 * covered >= minimum * total)
raise SystemExit(int(failed))
