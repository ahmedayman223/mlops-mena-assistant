import csv
import json
import re
import sys
from pathlib import Path

cases = list(csv.reader(open("cases.tsv"), delimiter="\t"))
if len(sys.argv) == 1:
    from app import app

    client = app.test_client()

    def run(q):
        response = client.post("/api/chat", json={"question": q})
        assert response.status_code == 200
        return response.json

    import os

    target = "Flask-" + os.getenv("SEARCH_MODE", "lexical")
else:
    results = json.loads(Path(sys.argv[1]).read_text())

    def run(q):
        return results[q]

    target = "Browser"

rows = []
for q, expected, section, page in cases:
    reply = run(q)
    a = reply["answers"][0]
    source = (
        a["section"] + " / " + ",".join(map(str, a["pages"])) if a["pages"] else "—"
    )
    ar = bool(re.search("[ء-ي]", q))
    ok = ar == bool(re.search("[ء-ي]", a["text"])) and len(reply["answers"]) == 1
    if expected == "?":
        ok &= not a["pages"] and "hello@mlopsmena.com" in a["text"]
        expected = "Decline and refer to community"
    else:
        ok &= all(x in a["text"] for x in expected.split(";"))
        ok &= a["section"].split(".")[0] == section and a["pages"] == list(
            map(int, page.split(","))
        )
        expected += f" (§{section}, p. {page})"
    if not ok:
        print(q, a["id"], a["text"])
    rows.append([q, expected, a["text"], source, "Pass" if ok else "Fail"])
count = sum(r[-1] == "Pass" for r in rows)
print(target, count, len(rows))
with open(target + ".md", "w") as f:
    print(
        f"# {target} evaluation · {count}/{len(rows)}\n\nExpected phrases and source locations were set before execution. Each row checks language, the indicated answer fragments or refusal, and exact section number and PDF pages.\n",
        file=f,
    )
    print(
        "|Question|Expected|Actual|Source / PDF page|Result|\n|---|---|---|---|---|",
        file=f,
    )
    for row in rows:
        print("|" + "|".join(row) + "|", file=f)

if count != len(rows):
    raise SystemExit(1)
