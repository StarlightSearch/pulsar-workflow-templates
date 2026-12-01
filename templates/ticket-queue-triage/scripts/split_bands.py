"""Split the triage results into three lists by how sure each answer is.

Usage: python3 split_bands.py <items.jsonl> <decisions.jsonl | -> <out dir>

Writes sure.jsonl (every answer at 0.85 or above), recheck.jsonl (anything
between 0.5 and 0.85, or not calibrated) and review.jsonl (any answer below
0.5, or no answer) into <out dir>. Each line carries the ticket with its
answers. Prints the three counts.
"""
import json
import sys
from pathlib import Path

SURE, UNSURE = 0.85, 0.5


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def band(decision):
    if not decision or "error" in decision or not decision.get("answers"):
        return "review"
    ps = [a.get("p") for a in decision["answers"].values()]
    if any(not isinstance(p, (int, float)) or p != p for p in ps):
        return "review"
    if min(ps) < UNSURE:
        return "review"
    if decision.get("calibrated") and min(ps) >= SURE:
        return "sure"
    return "recheck"


def main():
    if len(sys.argv) != 4:
        print(__doc__.strip().splitlines()[2])
        sys.exit(2)
    items = read_jsonl(Path(sys.argv[1]))
    # "-" instead of a decisions file: a small queue, every ticket goes to recheck.
    everything = sys.argv[2] == "-"
    decisions = {} if everything else {d["id"]: d for d in read_jsonl(Path(sys.argv[2]))}
    out = Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    groups = {"sure": [], "recheck": [], "review": []}
    for item in items:
        d = decisions.get(item["id"])
        row = {
            "id": item["id"],
            "state": item["state"],
            "answers": {k: {"answer": v.get("answer"), "p": round(v.get("p", 0), 3)} for k, v in (d or {}).get("answers", {}).items()},
        }
        if d and "error" in d:
            row["error"] = d["error"]
        groups["recheck" if everything else band(d)].append(row)
    for name, rows in groups.items():
        with (out / f"{name}.jsonl").open("w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(f"sure {len(groups['sure'])}, recheck {len(groups['recheck'])}, review {len(groups['review'])}")


if __name__ == "__main__":
    main()
