#!/usr/bin/env python3
"""Set bibliographic fields of papers from a reviewed table (DOIs, PMIDs, ISBNs, corrected pages, journal or type).

    python tools/apply_bibliography.py . edits/bibliography_2026-12.csv

Columns: TextID, field (e.g. JournalArticle.DOI, Book.ISBN, Journal_Chapter_Book), old, new, source.
'old' must match the current value (empty = none), as a check that the table fits the papers."""
import csv, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import canon

root, path = sys.argv[1], sys.argv[2]
rows = list(csv.DictReader(open(path, encoding="utf-8")))
by = {}
for r in rows:
    by.setdefault(r["TextID"], []).append(r)
for tid, rs in by.items():
    f = os.path.join(root, "papers", f"{tid}.json")
    doc = json.load(open(f, encoding="utf-8"))
    for r in rs:
        *parents, key = r["field"].split(".")
        obj = doc
        for p in parents:
            obj = obj.setdefault(p, {})
        cur = obj.get(key)
        if str(cur if cur is not None else "") != r["old"]:
            sys.exit(f"{tid} {r['field']}: is {cur!r}, table says {r['old']!r}")
        v = r["new"]
        obj[key] = int(v) if key == "PMID" and v.isdigit() else (v if v != "" else None)
        if obj[key] is None:
            del obj[key]
    canon.write(f, doc, root)
print(f"{len(rows)} fields set in {len(by)} papers")
