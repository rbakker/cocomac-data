#!/usr/bin/env python3
"""Create papers/SA03.json: Suzuki & Amaral (2003), Perirhinal and parahippocampal cortices of the macaque
monkey: cytoarchitectonic and chemoarchitectonic organization. J Comp Neurol 463:67-91, doi 10.1002/cne.10744.

    python tools/make_sa03.py .

Brain map: atlases/SA03_sites.csv (abbreviation, full name, site class). Relations: atlases/SA03_relations.csv
(SA03 site, code, target, PDC, stated_in, note): the hierarchy of Table 1 and the comparisons that the paper states
with its own tracing studies, Insausti/Amaral et al. 1987, Brodmann 1909, Saleem and Tanaka 1996, Van Hoesen and
Pandya 1975, Iwai and Yukie 1988, Wellman and Rockland 1997, Yukie 2000 and Blatt and Rosene 1998. Edit those files
and run this again. Adds the acronyms it needs to vocabulary/acronyms.json (reused only when acronym and full name
both match). The paper has no injections (atlasing only).
"""
import csv
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import canon  # noqa: E402

TID = "SA03"


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    atl = os.path.join(root, "atlases")
    vpath = os.path.join(root, "vocabulary", "acronyms.json")
    voc = json.load(open(vpath, encoding="utf-8"))
    rows = voc["rows"]
    by_key = {r["Key"]: r for r in rows}
    reuse = {}
    for r in rows:
        reuse.setdefault(((r["Acronym"] or "").lower(), (r["FullName"] or "").strip().lower()), r["Key"])
    next_id = max(r["ID"] for r in rows) + 1

    sites, added = [], 0
    for rec in csv.DictReader(open(os.path.join(atl, f"{TID}_sites.csv"), encoding="utf-8")):
        ab, full = rec[TID].strip(), " ".join(rec["full_name"].split())
        key = reuse.get((ab.lower(), full.lower()))
        if not key:
            key = f"{ab} - {full.upper()}"
            if key not in by_key:
                row = {"ID": next_id, "Key": key, "Summary": None, "Acronym": ab, "FullName": full,
                       "LegacyID": None, "BrainInfoID": None}
                rows.append(row)
                by_key[key] = row
                next_id += 1
                added += 1
        sites.append({"BrainSite": f"{TID}-{ab}", "Acronym": key, "SiteClass": rec["SiteClass"], "SiteDef_Type": "D"})

    known = {s["BrainSite"] for s in sites}
    for f in glob.glob(os.path.join(root, "papers", "*.json")):
        if os.path.basename(f) != f"{TID}.json":
            for s in ((json.load(open(f, encoding="utf-8")).get("BrainMap") or {}).get("BrainSites") or []):
                known.add(s["BrainSite"])
    rel = []
    for r in csv.DictReader(open(os.path.join(atl, f"{TID}_relations.csv"), encoding="utf-8")):
        a = f"{TID}-{r[TID]}"
        for x in (a, r["target"]):
            if x not in known:
                sys.exit(f"unknown site: {x}")
        rel.append({"BrainSite_A": a, "BrainSite_B": r["target"], "RelationCode": r["code"],
                    "Reference_Text": r["stated_in"], "Reference_Figures": "-", "PDC_Relation": r["PDC"],
                    "Citation": "-", "Comments": r["note"] or None})
    doc = {
        "TextID": TID, "Summary": "Suzuki, WA and Amaral, DG (2003)",
        "Title": ("Perirhinal and parahippocampal cortices of the macaque monkey: cytoarchitectonic and "
                  "chemoarchitectonic organization"),
        "Year": 2003, "Journal_Chapter_Book": "J", "ConnectivityData": 0, "MappingData": 1,
        "Authors": ["Suzuki, WA", "Amaral, DG"],
        "JournalArticle": {"Journal": "J. Comp. Neurol.", "Volume": "463", "Pages": "67-91",
                           "DOI": "10.1002/cne.10744"},
        "Comments": ("Atlasing paper of the Amaral group: Nissl, SMI-32, myelin, parvalbumin and AChE in Macaca "
                     "fascicularis; no injections (the tracing data are in SA90, SA94a,b, SSA96 and LSA02). "
                     "Entered Dec 2026 from the Results and Discussion. Area 36 now extends 2-3 mm more laterally "
                     "than in Insausti et al. 1987 and Saleem and Tanaka 1996 (L relations), which revises the "
                     "I relations to Insausti et al. 1987 stated in SA94b and SSA96."),
        "BrainMap": {"BrainMap": TID, "Comments": "Perirhinal (35, 36 with five subdivisions) and parahippocampal "
                     "(TH, TF with two subdivisions) cortices.", "BrainSites": sites},
        "InterMapRelations": rel,
    }
    canon.write(os.path.join(root, "papers", f"{TID}.json"), doc, root)
    with open(vpath, "w", encoding="utf-8") as f:
        json.dump(voc, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"{TID}: {len(sites)} sites ({added} new acronyms), {len(rel)} relations")


if __name__ == "__main__":
    main()
