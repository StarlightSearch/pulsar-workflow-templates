"""Turn a ticket export (CSV, JSON or JSON Lines) into one line per ticket.

Usage: python3 prepare_tickets.py <export file> <items.jsonl out>

Columns are matched by common names (id/ticket_id/number, subject/title,
body/description/message, from/email/requester). Prints how many tickets
it wrote and which columns it used. Exits 1 with a message when the file
has no recognisable subject or body column.
"""
import csv
import json
import sys
from pathlib import Path

ID_KEYS = ["id", "ticket_id", "ticket", "number", "key", "ticket_number"]
SUBJECT_KEYS = ["subject", "title", "summary", "topic"]
BODY_KEYS = ["body", "description", "message", "text", "content", "details", "comment"]
FROM_KEYS = ["from", "email", "requester", "customer", "sender", "requester_email", "customer_email"]
MAX_BODY = 20000


def pick(row, keys):
    lower = {str(k).strip().lower(): k for k in row}
    for key in keys:
        if key in lower:
            return lower[key]
    return None


def load_rows(path: Path):
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    suffix = path.suffix.lower()
    if suffix == ".json":
        data = json.loads(text)
        if isinstance(data, dict):
            data = next((v for v in data.values() if isinstance(v, list)), [])
        return [r for r in data if isinstance(r, dict)]
    if suffix in (".jsonl", ".ndjson"):
        return [json.loads(line) for line in text.splitlines() if line.strip()]
    return list(csv.DictReader(text.splitlines()))


def main():
    if len(sys.argv) != 3:
        print(__doc__.strip().splitlines()[2])
        sys.exit(2)
    src, out = Path(sys.argv[1]), Path(sys.argv[2])
    rows = load_rows(src)
    if not rows:
        print(f"no tickets found in {src.name}")
        sys.exit(1)
    first = rows[0]
    id_key, subject_key, body_key, from_key = (pick(first, k) for k in (ID_KEYS, SUBJECT_KEYS, BODY_KEYS, FROM_KEYS))
    if not subject_key and not body_key:
        print(f"{src.name} has no subject or body column; columns are: {', '.join(map(str, first))}")
        sys.exit(1)
    out.parent.mkdir(parents=True, exist_ok=True)
    seen = set()
    written = 0
    with out.open("w", encoding="utf-8") as f:
        for n, row in enumerate(rows, start=1):
            subject = str(row.get(subject_key) or "").strip() if subject_key else ""
            body = str(row.get(body_key) or "").strip() if body_key else ""
            if not subject and not body:
                continue
            tid = str(row.get(id_key) or "").strip() if id_key else ""
            tid = tid or f"row-{n}"
            if tid in seen:
                tid = f"{tid}-{n}"
            seen.add(tid)
            state = {"subject": subject, "body": body[:MAX_BODY]}
            if from_key and row.get(from_key):
                state["from"] = str(row[from_key]).strip()
            f.write(json.dumps({"id": tid, "state": state}, ensure_ascii=False) + "\n")
            written += 1
    used = ", ".join(f"{label}={key}" for label, key in (("id", id_key), ("subject", subject_key), ("body", body_key), ("from", from_key)) if key)
    print(f"{written} tickets written to {out} ({used})")


if __name__ == "__main__":
    main()
