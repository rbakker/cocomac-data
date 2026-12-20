#!/usr/bin/env python3
"""PHT00ctx: the cortex of Paxinos et al. 2000 (PHT00) grouped like CHARM level 5, as a brain map of its own.

    python tools/make_pht00ctx.py .

Writes papers/PHT00ctx.json and atlases/PHT00ctx_key_table.csv, from the curated grouping in
atlases/PHT00_hierarchy.csv (level N, ~ CHARM level 5) and atlases/PHT00_sites_level5.csv (tools/pht00_level5.py).

Two levels: level 5 are the sites of the map PHT00ctx, one per group, named after the CHARM-5 region it corresponds
to (PHT00ctx-area_46d); level 6 are the Paxinos areas themselves, the cortical labels of the Calabrese et al. 2015
volume (CBCetal15) and the PHT00 sites that stand for them. Every PHT00 site whose labels lie in one group gets
"PHT00-x S PHT00ctx-group" (PDC P), so relation chains reach level 5 as they reach CHARM level 5. A PHT00 site that
spans two groups (PHT00-46, PHT00-5, PHT00-EL) relates to none, like a CHARM hit above level 5. Cortex only: the
subcortical, cerebellar, white-matter and ventricle labels are not in it.
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import canon  # noqa: E402

TID = "PHT00ctx"
REF = "PHT00ctx grouping (atlases/PHT00_hierarchy.csv, level N)"


def main():
    root = sys.argv[1]
    atl = os.path.join(root, "atlases")
    H = list(csv.DictReader(open(os.path.join(atl, "PHT00_hierarchy.csv"), encoding="utf-8")))
    groups = [r for r in H if r["level"] == "N"]
    leaves = [r for r in H if r["index"]]
    sites5 = [r for r in csv.DictReader(open(os.path.join(atl, "PHT00_sites_level5.csv"), encoding="utf-8"))
              if r["group_level"] == "5" and r["group"]]
    jts = json.load(open(os.path.join(root, "papers", "JTSetal21.json"), encoding="utf-8"))["BrainMap"]["BrainSites"]
    charm = {s["BrainSite"][len("JTSetal21-"):]: s for s in jts}

    name = lambda g: g["acr"][len("P5_"):]  # noqa: E731   P5_area_46d -> area_46d
    sites, gnum = [], {}
    for k, g in enumerate(sorted(groups, key=lambda g: name(g).lower()), 1):
        c = charm[g["charm5"]]          # same acronym (and full name) as the CHARM-5 region it corresponds to
        sites.append({"BrainSite": f"{TID}-{name(g)}", "Acronym": c["Acronym"], "SiteClass": c["SiteClass"],
                      "SiteDef_Type": "D"})
        gnum[g["acr"]] = k
    dice = {g["acr"]: g["dice_with_charm5"] for g in groups}
    rels = []
    for r in sorted(sites5, key=lambda r: r["BrainSite"].lower()):
        rels.append({"BrainSite_A": r["BrainSite"], "BrainSite_B": f"{TID}-{r['group'][len('P5_'):]}",
                     "RelationCode": "S", "Reference_Text": REF, "Reference_Figures": "-", "PDC_Relation": "P",
                     "Citation": "-",
                     "Comments": f"Its Calabrese et al. 2015 label(s) {r['labels'].replace('+', ', ')} lie in this group."})
    doc = {
        "TextID": TID,
        "Summary": "PHT00ctx: Paxinos et al. 2000 cortex grouped like CHARM level 5",
        "Title": "The cortex of Paxinos et al. 2000 grouped like CHARM level 5 (CoCoMac curation, Dec 2026)",
        "Year": 2026,
        "ConnectivityData": 0, "MappingData": 1,
        "Comments": ("Atlas-only document (Dec 2026), a cortex-only hierarchical parcellation in two levels. Level 5: "
                     f"the {len(sites)} sites of this map, groups of Paxinos areas, each named after the CHARM "
                     "level-5 region it corresponds to; they follow Paxinos's borders, not CHARM's (median Dice with "
                     "their CHARM region 0.52). Level 6: the Paxinos areas (PHT00 sites), each inside its group. "
                     "The grouping is atlases/PHT00_hierarchy.csv; atlases/PHT00ctx_key_table.csv lists the labels of "
                     "the fitted volume per group. Made by tools/make_pht00ctx.py."),
        "BrainMap": {"BrainMap": TID,
                     "Comments": "Paxinos et al. 2000 cortex at the level of CHARM 5; the sites below it are PHT00's.",
                     "BrainSites": sites},
        "InterMapRelations": rels,
    }
    canon.write(os.path.join(root, "papers", f"{TID}.json"), doc, root)

    site_of = {}
    for r in csv.DictReader(open(os.path.join(atl, "PHT00_sites_level5.csv"), encoding="utf-8")):
        if "+" not in r["labels"]:
            site_of.setdefault(r["labels"], []).append(r["BrainSite"])
    with open(os.path.join(atl, f"{TID}_key_table.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["label_index", "label", "label_name", "PHT00_sites", "level5_index", "level5", "level5_dice_with_charm5"])
        for r in sorted(leaves, key=lambda r: (gnum[r["parent"]], int(r["index"]))):
            w.writerow([r["index"], r["acr"], r["name"], " ".join(sorted(site_of.get(r["acr"], []))),
                        gnum[r["parent"]], f"{TID}-{r['parent'][len('P5_'):]}", dice[r["parent"]]])
    print(f"{TID}: {len(sites)} level-5 sites, {len(rels)} PHT00 sites inside them, {len(leaves)} labels in the key table")


if __name__ == "__main__":
    main()
