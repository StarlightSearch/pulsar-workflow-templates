"""Write the triaged queue: a CSV of every ticket, a review list and a summary.

Usage: python3 write_triage.py <work dir> <out dir>

Reads sure.jsonl, recheck.jsonl and review.jsonl from <work dir>, plus
rechecked.jsonl: one line per recheck ticket you decided yourself,
{"id", "category", "priority", "route", "note"}. A recheck ticket missing
from rechecked.jsonl is moved to the review list. Writes triaged.csv,
review.md and output.json into <out dir> and prints problems, or "ok".
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

CATEGORIES = {"bug", "how_to", "feature_request", "billing", "account", "security", "other"}
PRIORITIES = {"low", "normal", "high", "urgent"}
ROUTES = {"tier_1", "tier_2", "engineering", "product", "security", "billing"}
PRIORITY_ORDER = {"urgent": 0, "high": 1, "normal": 2, "low": 3, "": 4}


def read_jsonl(path: Path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main():
    if len(sys.argv) != 3:
        print(__doc__.strip().splitlines()[2])
        sys.exit(2)
    work, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    problems = []
    rows, review = [], []

    for t in read_jsonl(work / "sure.jsonl"):
        a = t["answers"]
        rows.append({"id": t["id"], "subject": t["state"].get("subject", ""), "from": t["state"].get("from", ""),
                     "category": a["category"]["answer"], "priority": a["priority"]["answer"], "route": a["route"]["answer"],
                     "status": "triaged", "note": ""})

    mine = {r["id"]: r for r in read_jsonl(work / "rechecked.jsonl")}
    for t in read_jsonl(work / "recheck.jsonl"):
        r = mine.get(t["id"])
        if not r:
            review.append({**t, "why": "not rechecked"})
            continue
        bad = [f for f, allowed in (("category", CATEGORIES), ("priority", PRIORITIES), ("route", ROUTES)) if r.get(f) not in allowed]
        if bad:
            problems.append(f"{t['id']}: {', '.join(bad)} not in the allowed values")
            continue
        rows.append({"id": t["id"], "subject": t["state"].get("subject", ""), "from": t["state"].get("from", ""),
                     "category": r["category"], "priority": r["priority"], "route": r["route"],
                     "status": "checked", "note": str(r.get("note", ""))[:300]})

    for t in read_jsonl(work / "review.jsonl"):
        review.append({**t, "why": t.get("error") or "unclear"})

    for t in review:
        rows.append({"id": t["id"], "subject": t["state"].get("subject", ""), "from": t["state"].get("from", ""),
                     "category": "", "priority": "", "route": "", "status": "needs review", "note": t["why"]})

    rows.sort(key=lambda r: (r["status"] == "needs review", PRIORITY_ORDER.get(r["priority"], 4), r["id"]))
    with (out / "triaged.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "subject", "from", "category", "priority", "route", "status", "note"])
        w.writeheader()
        w.writerows(rows)

    lines = ["# Tickets for a person to look at", ""]
    if not review:
        lines.append("None: every ticket was triaged.")
    for t in review:
        guess = ", ".join(f"{k} {v['answer']} ({v['p']})" for k, v in t.get("answers", {}).items())
        lines.append(f"- **{t['id']}**: {t['state'].get('subject') or t['state'].get('body', '')[:80]}" + (f" (best guess: {guess})" if guess else ""))
    (out / "review.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    done = [r for r in rows if r["status"] != "needs review"]
    summary = {
        "tickets": len(rows),
        "triaged": sum(r["status"] == "triaged" for r in rows),
        "checked": sum(r["status"] == "checked" for r in rows),
        "needs_review": len(review),
        "by_route": dict(Counter(r["route"] for r in done)),
        "by_priority": dict(Counter(r["priority"] for r in done)),
        "urgent": [r["id"] for r in done if r["priority"] == "urgent"],
    }
    (out / "output.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    for p in problems:
        print(p)
    print("ok" if not problems else f"{len(problems)} problem(s): fix rechecked.jsonl and rerun")


if __name__ == "__main__":
    main()
