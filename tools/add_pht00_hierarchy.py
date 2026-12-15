#!/usr/bin/env python3
"""Add to PHT00.json the parts of the Paxinos hierarchy that the Calabrese et al. label volume needs (Dec 2026):
a site 'X(remainder)' for each label that is the part of area X not assigned to one of its subdivisions, the parent
sites that were missing (9/46, 23), and a relation 'child S parent' from each subdivision and remainder to its
parent. Idempotent: relations and sites already present are left alone.

    python tools/add_pht00_hierarchy.py .

The CHARM-5-like grouping of all PHT00 labels is atlases/PHT00_hierarchy.csv (level5 groups); this script only
handles the CoCoMac sites. GROUPS below is also used by make_injection_markers.py: a CoCoMac site for a parent
stands for all labels of its group."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import canon

# parent site -> (children sites, remainder label in the Calabrese volume, full name of the parent)
GROUPS = {
    "8A": (["8Ad", "8Av"], "8A", "area 8A"),
    "9/46": (["9/46d", "9/46v"], "9/46", "cortical area 9/46"),
    "10": (["10d", "10m", "10v"], "10", "area 10"),
    "11": (["11l", "11m"], "11", "area 11"),
    "13": (["13L", "13M", "13a"], "13", "area 13"),
    "47(12)": (["47(12L)", "47(12O)"], "47(12)", "prefrontal area 47/12"),
    "23": (["23a", "23b", "23c", "23d"], "23", "area 23"),
    "29a-c": (["29a"], "29a-c", "area 29a-c"),
    "POa": (["POaE", "POaI"], "POa", "parietal area POa"),
    "S2": (["S2E", "S2I"], "S2", "secondary somatosensory cortex"),
    "ProK": (["ProKL", "ProKM"], "ProK", "auditory prokoniocortex"),
    "ReI": (["ReIP"], "ReI", "retroinsular area"),
    "TF": (["TFL", "TFM", "TFO"], "TF", "temporal area TF"),
    "TH": (["THO"], "TH", "temporal area TH"),
    "TL": (["TLO", "TLR"], "TL", "temporal area TL"),
}
# labels of the Calabrese et al. volume for each group (parent site stands for all of them)
GROUP_LABELS = {
    "8A": ["8A", "8AD", "8AV"], "9/46": ["9/46", "9/46D", "9/46V"], "10": ["10", "10D", "10M", "10V"],
    "11": ["11", "11L", "11m"], "13": ["13", "13L", "13M", "13a"], "47(12)": ["47(12)", "47(12)L", "47(12)O"],
    "23": ["23", "23a", "23b", "23c", "23x"], "29a-c": ["29a-c", "29a"], "POa": ["POa", "POaE", "POaI"],
    "S2": ["S2", "S2E", "S2I"], "ProK": ["ProK", "ProKL", "ProKM"], "ReI": ["ReI", "ReIP", "ReIT"],
    "TF": ["TF", "TFL", "TFM", "TFO"], "TH": ["TH", "Tho"], "TL": ["TL", "TLO(36O)", "TLR(R36)"],
}
NOTE = ("[Dec 2026] Hierarchy of the Paxinos et al. areas as labelled in the Calabrese et al. volume: "
        "the subdivision or remainder lies within its parent area.")


def main():
    root = sys.argv[1]
    vpath = os.path.join(root, "vocabulary", "acronyms.json")
    voc = json.load(open(vpath, encoding="utf-8"))
    keys = {r["Key"] for r in voc["rows"]}
    nid = max(r["ID"] for r in voc["rows"]) + 1
    path = os.path.join(root, "papers", "PHT00.json")
    doc = json.load(open(path, encoding="utf-8"))
    sites = {s["BrainSite"]: s for s in doc["BrainMap"]["BrainSites"]}
    rels = {(r["BrainSite_A"], r["BrainSite_B"]) for r in doc["InterMapRelations"]}

    def key_for(acr, full):
        nonlocal nid
        k = f"{acr.upper()} - {full.upper()}"
        if k not in keys:
            voc["rows"].append({"ID": nid, "Key": k, "Summary": f"{acr} - {full}", "Acronym": acr, "FullName": full,
                                "LegacyID": None, "BrainInfoID": None})
            keys.add(k); nid += 1
        return k

    def add_site(acr, full):
        s = f"PHT00-{acr}"
        if s not in sites:
            sites[s] = {"BrainSite": s, "Acronym": key_for(acr, full), "SiteClass": "Area_IsoCtx", "SiteDef_Type": "D"}
            doc["BrainMap"]["BrainSites"].append(sites[s])
            return 1
        return 0

    def add_rel(child, parent):
        a, b = f"PHT00-{child}", f"PHT00-{parent}"
        if (a, b) in rels or (b, a) in rels:
            return 0
        doc["InterMapRelations"].append({"BrainSite_A": a, "BrainSite_B": b, "RelationCode": "S",
                                         "Reference_Text": "-", "Reference_Figures": "-", "PDC_Relation": "P",
                                         "Citation": "-", "Comments": NOTE})
        rels.add((a, b)); return 1

    ns = nr = 0
    for parent, (children, rem, full) in GROUPS.items():
        if f"PHT00-{parent}" not in sites:
            ns += add_site(parent, full)
        ns += add_site(f"{parent}(remainder)", f"{full}, part not assigned to a subdivision")
        for c in children:
            if f"PHT00-{c}" not in sites:
                print("missing child site", c); continue
            nr += add_rel(c, parent)
        nr += add_rel(f"{parent}(remainder)", parent)
    canon.write(path, doc, root)
    with open(vpath, "w", encoding="utf-8") as f:
        json.dump(voc, f, indent=1, ensure_ascii=False); f.write("\n")
    print(f"PHT00: {ns} sites and {nr} relations added")


if __name__ == "__main__":
    main()
