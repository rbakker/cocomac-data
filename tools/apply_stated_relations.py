#!/usr/bin/env python3
"""Write the intermap relations that a publication states, curated in atlases/<TextID>_stated_relations.csv, into
papers/<TextID>.json.

    python tools/apply_stated_relations.py . MERetal14

The CSV has the columns <TextID> (the site's name in the paper's own map, without the prefix), code (I/S/L/O),
target (a CoCoMac site), PDC, stated_in and note. Every target and site must exist. The paper's InterMapRelations
are replaced by the CSV's rows, so the CSV must hold all of them (MERetal14 states none elsewhere).
For JTSetal21 and HGJetal21 use make_atlas_papers.py --stated-only, which keeps their hierarchy relations.
"""
import argparse
import csv
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import canon  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("textid")
    a = ap.parse_args()
    tid = a.textid
    path = os.path.join(a.root, "papers", f"{tid}.json")
    doc = json.load(open(path, encoding="utf-8"))
    sites = set()
    for f in glob.glob(os.path.join(a.root, "papers", "*.json")):
        for s in ((json.load(open(f, encoding="utf-8")).get("BrainMap") or {}).get("BrainSites") or []):
            sites.add(s["BrainSite"])
    rel, bad = [], []
    for r in csv.DictReader(open(os.path.join(a.root, "atlases", f"{tid}_stated_relations.csv"), encoding="utf-8")):
        site = f"{tid}-{r[tid]}"
        for x in (site, r["target"]):
            if x not in sites:
                bad.append(x)
        rel.append({"BrainSite_A": site, "BrainSite_B": r["target"], "RelationCode": r["code"],
                    "Reference_Text": r["stated_in"], "Reference_Figures": "-", "PDC_Relation": r["PDC"],
                    "Citation": "-", "Comments": r["note"] or None})
    if bad:
        sys.exit(f"unknown sites: {sorted(set(bad))}")
    old = len(doc.get("InterMapRelations") or [])
    doc["InterMapRelations"] = rel
    canon.write(path, doc, a.root)
    print(f"{tid}: {len(rel)} stated relations (was {old})")


if __name__ == "__main__":
    main()
