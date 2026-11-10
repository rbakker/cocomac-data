#!/usr/bin/env python3
"""Create the Markov et al. 2014 paper with its M132 brain map (91 cortical areas).

    python tools/import_m132.py . atlases/M132_labels.json

Writes papers/<TEXTID>.json (bibliographic data + BrainMap; injections come in a later
step) and adds the acronyms M132 needs to vocabulary/acronyms.json. An existing acronym
is reused only when both acronym and full name match: CoCoMac's acronym map treated sites
sharing an acronym entry as identical, so a shared entry asserts more than a label.
The label table's index and colour belong to the label volume, not to CoCoMac; they stay in
the label table.
"""
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import canon  # noqa: E402

TEXTID = "MERetal14"     # as the Scalable Brain Atlas names the M132 atlas: first three initials + "etal" + year
ALLOCORTEX = {"ENTO", "PERI", "SUB", "PIR"}
# spreadsheet spellings (core-nets) -> M132 acronym
ALIASES = {"29/30": "29-30", "7a": "7A", "7b": "7B", "9/46d": "9-46d", "9/46v": "9-46v", "CORE": "Core",
           "Pro.St.": "ProSt", "TEa/ma": "TEam-a", "TEa/mp": "TEam-p", "TH/TF": "TH-TF", "INSULA": "INS"}


def main(root, labels_path):
    labels = [r for r in json.load(open(labels_path, encoding="utf-8")) if r[2] not in ("[?]", "CTX")]
    vpath = os.path.join(root, "vocabulary", "acronyms.json")
    voc = json.load(open(vpath, encoding="utf-8"))
    rows = voc["rows"]
    by_key = {r["Key"]: r for r in rows}
    reuse = {}
    for r in rows:
        reuse.setdefault(((r["Acronym"] or "").lower(), (r["FullName"] or "").strip().lower()), r["Key"])
    next_id = max(r["ID"] for r in rows) + 1
    added, reused, sites = 0, 0, []
    for index, colour, acr, full in labels:
        key = reuse.get((acr.lower(), full.lower()))
        if key:
            reused += 1
        else:
            key = f"{acr} - {full.upper()}"
            if key not in by_key:
                row = {"ID": next_id, "Key": key, "Summary": None, "Acronym": acr, "FullName": full,
                       "LegacyID": None, "BrainInfoID": None}
                rows.append(row); by_key[key] = row; next_id += 1; added += 1
        sites.append({"BrainSite": f"{TEXTID}-{acr}", "Acronym": key,
                      "SiteClass": "Area_AlloCtx" if acr in ALLOCORTEX else "Area_IsoCtx", "SiteDef_Type": "D"})
    with open(vpath, "w", encoding="utf-8") as f:
        json.dump(voc, f, indent=1, ensure_ascii=False)
        f.write("\n")

    doc = {
        "$schema": "../schema/paper.schema.json",
        "TextID": TEXTID,
        "Summary": "Markov, NT et al. (2014)",
        "Title": "A weighted and directed interareal connectivity matrix for macaque cerebral cortex",
        "Year": 2014,
        "Journal_Chapter_Book": "J",
        "ConnectivityData": 1,
        "MappingData": 1,
        "Comments": ("Entered from the core-nets.org tables (Cercor_2012-Table.xls, PNAS_2013.xls). "
                     "Volume and pages from memory: check."),
        "JournalArticle": {"Journal": "Cereb Cortex", "Volume": "24", "Number": "1", "Pages": "17-36"},
        "BrainMap": {
            "BrainMap": TEXTID,
            "Comments": "The M132 atlas: 91 cortical areas, delineated on one hemisphere and used for all "
                        "injections of the Kennedy lab (core-nets.org).",
            "BrainSites": sites,
        },
    }
    out = os.path.join(root, "papers", f"{TEXTID}.json")
    canon.write(out, doc, root)
    print(f"wrote {out}: {len(sites)} brain sites; acronyms reused {reused}, added {added}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
