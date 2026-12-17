#!/usr/bin/env python3
"""Apply curated corrections (Corrected_RelationCode + Corrected_Why) to inter-map relations, keeping the original code.

    python tools/correct_relations.py . atlases/relation_corrections_2026-12.csv

CSV columns: paper (TextID of the paper the relation is entered in), site_A, site_B, from, to, why. Relations are
found by their text identity (paper and the two sites), not by their numeric ID; 'from' must match the relation's
current RelationCode (a safety check). Exactly one relation must match each row."""
import csv, glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import canon

root, path = sys.argv[1], sys.argv[2]
want = {}
for r in csv.DictReader(open(path, encoding="utf-8")):
    want.setdefault(r["paper"], {})[(r["site_A"], r["site_B"])] = r
done = 0
for paper, rows in want.items():
    f = os.path.join(root, "papers", f"{paper}.json")
    doc = json.load(open(f, encoding="utf-8"))
    for key, w in rows.items():
        hits = [r for r in doc.get("InterMapRelations", []) if (r["BrainSite_A"], r["BrainSite_B"]) == key]
        if len(hits) != 1:
            sys.exit(f"{paper}: {len(hits)} relations {key[0]} - {key[1]}")
        r = hits[0]
        if r["RelationCode"] != w["from"]:
            sys.exit(f"{paper}: {key[0]} {r['RelationCode']} {key[1]}, expected {w['from']}")
        r["Corrected_RelationCode"], r["Corrected_Why"] = w["to"], w["why"]
        done += 1
    canon.write(f, doc, root)
print(f"corrected {done} relations")
