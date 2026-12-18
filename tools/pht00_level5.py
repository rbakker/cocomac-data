#!/usr/bin/env python3
"""Every CoCoMac PHT00 site with its group at level 5 of the PHT00 hierarchy (the PHT00 counterpart of CHARM-5).

    python tools/pht00_level5.py .        # writes atlases/PHT00_sites_level5.csv

atlases/PHT00_hierarchy.csv (curated, Dec 2026) groups the labels of the Paxinos et al. 2000 volume of
Calabrese et al. 2015 (CBCetal15) like CHARM: level N-1 ~ CHARM-4, level N ~ CHARM-5 (P5_<CHARM-5 region>), the
labels below. A CoCoMac site stands for one or more of those labels (by name, or as atlases/PHT00_label_names.csv
says; a parent area for all its subdivisions). Its level-5 group is the group that holds all its labels; a site whose
labels lie in several groups is larger than a level-5 group and gets its level-4 group if that holds them all, else none.
So a query can offer PHT00 in full (the sites) and PHT00-5 (these groups), as CHARM in full and CHARM-5.
"""
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from atlas_names import NO_COUNTERPART, SITE2CIVM, civm_lookup, norm  # noqa: E402


def main():
    root = sys.argv[1]
    atl = os.path.join(root, "atlases")
    H = list(csv.DictReader(open(os.path.join(atl, "PHT00_hierarchy.csv"), encoding="utf-8")))
    node = {r["acr"]: r for r in H if not r["index"]}
    leaf_group = {r["acr"]: r["parent"] for r in H if r["index"]}
    i2a = {int(k): v for k, v in json.load(open(os.path.join(atl, "CBCetal15", "index2acr.json"))).items()}
    look = civm_lookup(i2a)
    sites = [s["BrainSite"] for s in json.load(open(os.path.join(root, "papers", "PHT00.json"),
                                                     encoding="utf-8"))["BrainMap"]["BrainSites"]]
    rows, n = [], {"level 5": 0, "level 4": 0, "several": 0, "no label": 0, "not grouped": 0}
    for st in sites:
        if st in NO_COUNTERPART:
            labs = []
        else:
            tail = st.split("-", 1)[1]
            labs = SITE2CIVM.get(st) or ([look[norm(tail)]] if look.get(norm(tail)) else [])
        if not labs:
            n["no label"] += 1
            continue
        groups = {leaf_group.get(x) for x in labs}
        if None in groups:
            n["not grouped"] += 1
            continue
        if len(groups) == 1:
            g = groups.pop()
            lev, note = "5", ""
        else:
            ups = {node[g]["parent"] for g in groups}
            if len(ups) == 1 and "" not in ups:
                g, lev, note = ups.pop(), "4", "labels in " + " + ".join(sorted(groups))
            else:
                n["several"] += 1
                rows.append([st, "+".join(labs), "", "", "", "labels in " + " + ".join(sorted(groups))])
                continue
        n[f"level {lev}"] += 1
        rows.append([st, "+".join(labs), g, lev, node[g]["charm5"] if lev == "5" else "", note])
    out = os.path.join(atl, "PHT00_sites_level5.csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["BrainSite", "labels", "group", "group_level", "charm5", "note"])
        w.writerows(sorted(rows))
    print(f"{out}: {len(sites)} PHT00 sites: {n}")


if __name__ == "__main__":
    main()
