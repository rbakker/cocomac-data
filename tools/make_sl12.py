#!/usr/bin/env python3
"""Create papers/SL12.json: Saleem & Logothetis (2012), A combined MRI and histology atlas of the rhesus monkey
brain in stereotaxic coordinates, 2nd edition (digitised as the D99 atlas, Reveley et al. 2017).

    python tools/make_sl12.py .

Brain map: atlases/SL12_abbreviations.csv (abbreviation, full name). No 2nd-edition abbreviation list was at hand, so
it is the 1st-edition list (atlases/SL07_abbreviations_1st_edition.csv) with the changes stated in the 2nd edition's
chapter 2 (8A -> 8Ad/8Av, 10m -> 10mr/10mc, 45 -> 45a/45b, STGc -> RPB/CPB, MM added, PO -> V6/V6Ad/V6Av, the
DLPFC/VLPFC/CLPFC systems) and areas found in the D99 label table (PE, PEa, PEc, PEci, 46f); without
the landmarks that are no brain sites: sulci, ventricles, fibre tracts, the hippocampal fissure and cortical
layers (LANDMARKS). Two abbreviations stand for two structures each; the second gets a qualifier:
AHA (amygdalohippocampal area) and 'AHA(hypothalamus)', PL (lateral pulvinar) and 'PL(amygdala)'.
Relations: atlases/SL12_relations.csv (SL12 site, code, target site, PDC, where it is stated, note), curated from
chapter 2 and its Tables 2.1 and 2.2; edit that file and run this again. Adds the acronyms it needs to
vocabulary/acronyms.json (reused only when acronym and full name both match).
"""
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import canon  # noqa: E402

LANDMARKS = {
    # sulci and fissures
    "amts", "apos", "asl", "asu", "cas", "cis", "cs", "ios", "ips", "los", "ls", "lus", "mos", "ots", "pmts", "pos",
    "ps", "rs", "sas", "spcd", "sts", "hf",
    # ventricles
    "3v", "aq", "lv", "V",
    # fibre tracts, nerves, commissures
    "AC", "CC", "CP", "bsc", "can", "f", "fr", "ic", "IIIN", "Lme", "mcp", "mlf", "MTT", "oc", "ot", "scp", "Sm", "THI",
    # layers, and ml (medial lemniscus / molecular layer)
    "ml", "pm",
}
ALLO = {"CA1", "CA2", "CA3", "CA4", "DG", "Sub", "preS", "proS", "paraS", "HC", "EC", "ECL", "EI", "ELc", "ELr", "EO",
        "ER", "Pir", "PAC", "PAC2", "PAC3", "PACo", "PACs", "AON", "AONd", "AONl", "AONm", "TTv", "OT"}
CORTEX = {"1-2", "3a/b", "4", "4C", "5", "6DC", "6DR", "6Va", "6Vb", "7a", "7b", "7m", "7op", "7t", "8Ad", "8Av", "8Bd", "8Bm",
          "8Bs", "9d", "9m", "10mr", "10mc", "10o", "11l", "11m", "12l", "12m", "12o", "12r", "13a", "13b", "13l", "13m", "14c",
          "14r", "23a", "23b", "23c", "v23a", "v23b", "24a", "24a’", "24b", "24b’", "24c", "24c’", "25", "29", "30",
          "31", "32", "35", "36c", "36p", "36r", "44", "45a", "45b", "46d", "46v", "46f", "AI", "AIP", "AL", "CL", "CM", "DP", "F1",
          "F2", "F3", "F4", "F5", "F6", "F7", "FST", "G", "Ia", "Iai", "Ial", "Iam", "Iapl", "Iapm", "Id", "Ig", "IPa",
          "LIP", "LIPd", "LIPv", "LOP", "MIP", "ML", "MST", "MT", "PGa", "Pi", "PIP", "PE", "PEa", "PEc", "PEci", "PrCO", "PreSMA", "R",
          "Ri", "RM", "RT", "RTL", "RTM", "RTp", "SII", "SMA", "STGr", "RPB", "CPB", "MM", "TAa", "TEa", "TEad", "TEav", "TEm",
          "TEO", "TEpd", "TEpv", "TF", "TFO", "TGa", "TGd", "TGdd", "TGdg", "TGsts", "TGv", "TGvd", "TGvg", "TH",
          "TPO", "Tpt", "V1", "V2", "V3A", "V3d", "V3v", "V4", "V4t", "V4v", "VIP", "V6", "V6Ad", "V6Av"}
REGIONS = {"amy", "HC", "cb", "P", "SN", "NA", "LIP", "TGd", "TGv", "B", "AB", "L", "AON", "PAC", "Hi", "spt", "DLPFC", "VLPFC", "CLPFC"}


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

    sites, seen, added = [], set(), 0
    for rec in csv.reader(open(os.path.join(atl, "SL12_abbreviations.csv"), encoding="utf-8")):
        if not rec or not rec[0].strip():
            continue
        ab, full = rec[0].strip(), " ".join(rec[1].split())
        if ab in LANDMARKS:
            continue
        name = ab
        if ab in seen:
            if ab == "AHA":
                name = "AHA(hypothalamus)"
            elif ab == "PL":
                name = "PL(amygdala)"
            else:
                continue                                  # the same structure listed twice (v23a, v23b)
        seen.add(ab)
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
        cls = ("BrainRegion" if ab in REGIONS and ab not in CORTEX else "Area_AlloCtx" if ab in ALLO else
               "Area_IsoCtx" if ab in CORTEX else "Nucl_SubCtx")
        if ab == "LIP" or ab in ("TGd", "TGv"):
            cls = "Area_IsoCtx"
        sites.append({"BrainSite": f"SL12-{name}", "Acronym": key, "SiteClass": cls, "SiteDef_Type": "D"})

    names = {s["BrainSite"] for s in sites}
    rel = []
    for r in csv.DictReader(open(os.path.join(atl, "SL12_relations.csv"), encoding="utf-8")):
        a = f"SL12-{r['SL12']}"
        if a not in names:
            sys.exit(f"relation names an SL12 site that is not in the map: {a}")
        rel.append({"BrainSite_A": a, "BrainSite_B": r["target"], "RelationCode": r["code"],
                    "Reference_Text": r["stated_in"], "Reference_Figures": "-", "PDC_Relation": r["PDC"],
                    "Citation": "-", "Comments": r["note"] or None})
    doc = {
        "TextID": "SL12", "Summary": "Saleem, KS and Logothetis, NK (2012)",
        "Title": "A combined MRI and histology atlas of the rhesus monkey brain in stereotaxic coordinates",
        "Year": 2012, "Journal_Chapter_Book": "B", "ConnectivityData": 0, "MappingData": 1,
        "Authors": ["Saleem, KS", "Logothetis, NK"],
        "Book": {"Title_Book": "A combined MRI and histology atlas of the rhesus monkey brain in stereotaxic "
                               "coordinates (2nd edition)", "Publisher": "Academic Press", "Place": "San Diego"},
        "Comments": ("2nd edition, one animal (D99); digitised as the D99 atlas (Reveley et al. 2017). The brain map is "
                     "the 1st-edition (2007) abbreviation list with the changes stated in the 2nd edition's chapter 2 "
                     "and areas found in the D99 label table (PE, PEa, PEc, PEci, 46f); sulci, ventricles, fibre "
                     "tracts and layers left out. Relations from chapter 2 (sources and references), Tables 2.1 and "
                     "2.2 and Figs. 2.2-2.6; entered Dec 2026. The 1st edition is not entered separately: it differs "
                     "in 8A, 10m, 45, STGc and PO only."),
        "BrainMap": {"BrainMap": "SL12", "Comments": "1st-edition abbreviation list updated to the 2nd edition; "
                     "landmarks left out.", "BrainSites": sites},
        "InterMapRelations": rel,
    }
    canon.write(os.path.join(root, "papers", "SL12.json"), doc, root)
    with open(vpath, "w", encoding="utf-8") as f:
        json.dump(voc, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"SL12: {len(sites)} sites ({added} new acronyms), {len(rel)} relations")


if __name__ == "__main__":
    main()
