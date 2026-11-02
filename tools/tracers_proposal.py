#!/usr/bin/env python3
"""Draft of a cleaned tracer vocabulary, for review. Writes tracers_proposal.csv and
radioactive_proposal.csv, and counts what each proposed entry replaces.

    python tools/tracers_proposal.py .

Proposed vocabulary: one row per tracer, a unique Abbreviation, a FullName, the transport
Direction (retrograde / anterograde / bidirectional / unknown) and a Class. The old
Anterograde / Retrograde columns go: they were cached counts of results with labelled
terminals / somata, not properties of the tracer.
"""
import collections
import csv
import glob
import json
import os
import sys

R, A, B, U = "retrograde", "anterograde", "bidirectional", "unknown"
# new abbreviation: (full name, direction, class, [old abbreviations it replaces], note)
TRACERS = {
    "FB": ("Fast Blue", R, "fluorescent dye", ["FB"], ""),
    "DY": ("Diamidino Yellow", R, "fluorescent dye", ["DY"], ""),
    "FB/DY": ("Fast Blue or Diamidino Yellow (not specified per case)", R, "fluorescent dye", [],
              "new: for sources that used both without saying which per injection (Kennedy lab)"),
    "NY": ("Nuclear Yellow", R, "fluorescent dye", ["NY"], ""),
    "TB": ("True Blue", R, "fluorescent dye", ["TB"], ""),
    "FG": ("Fluoro-Gold", R, "fluorescent dye", ["FG"], ""),
    "EB": ("Evans Blue", R, "fluorescent dye", ["EB"], ""),
    "Bis": ("Bisbenzimide", R, "fluorescent dye", ["Bis", "BB"], "BB in OAO02 (O'Brien, Abel & Olavarria 2002) is bisbenzimide"),
    "PI": ("Propidium iodide", R, "fluorescent dye", ["PI"], ""),
    "322/60": ("Fluorescent dye 322/60 (same transport time as DY and FB; GLKR84)", R, "fluorescent dye", ["322/60"], ""),
    "RB": ("Rhodamine-labelled latex microspheres (red beads)", R, "latex microspheres", ["RB", "Rh"],
           "RB 'beads' and Rh 'microspheres' are the same product; merged"),
    "GB": ("Fluorescein-labelled latex microspheres (green beads)", R, "latex microspheres", ["GB"], ""),
    "LM": ("Latex microspheres (colour not specified)", R, "latex microspheres", ["LM"], ""),
    "CTB": ("Cholera toxin B subunit", R, "toxin", ["CB", "Ctb"], "CB and both Ctb rows merged"),
    "CTB-AF488": ("Cholera toxin B subunit, Alexa Fluor 488 conjugate", R, "toxin", ["Ctb green", "Ctb A:488"], ""),
    "CTB-AF555": ("Cholera toxin B subunit, Alexa Fluor 555 conjugate", R, "toxin", ["Ctb A:555"],
                  "the two 'Ctb A' rows differ only in their full name: which paper used which must be checked"),
    "CTB-AF594": ("Cholera toxin B subunit, Alexa Fluor 594 conjugate", R, "toxin", ["Ctb red"], ""),
    "CTB-gold": ("Gold-conjugated cholera toxin B subunit", R, "toxin", ["CTB-gold"], ""),
    "HRP": ("Horseradish peroxidase", B, "enzyme", ["HRP"], ""),
    "WGA-HRP": ("Horseradish peroxidase conjugated to wheat germ agglutinin", B, "lectin conjugate", ["WGA-HRP", "HRP-WGA"], ""),
    "WGA": ("Wheat germ agglutinin", B, "lectin", ["WGA"], ""),
    "[3H]-WGA": ("Tritiated wheat germ agglutinin", B, "lectin, radiolabelled", ["[3H]-WGA"], ""),
    "PHA-L": ("Phaseolus vulgaris leucoagglutinin", A, "lectin", ["PHA-L"], ""),
    "TAA": ("Tritiated amino acids (which ones: see the radioactive tracers of the method)", A, "radiolabelled amino acids",
            ["TAA", "3H labelled leucine", "3H labelled leucine ", "[3H]-leucine", "3H labelled leucine and 3H labelled proline"],
            "the specific amino acid belongs in the method's radioactive tracers"),
    "TAA-HRP": ("Tritiated amino acids mixed with horseradish peroxidase", B, "mixture", ["TAA-HRP"], ""),
    "BDA": ("Biotinylated dextran amine", B, "dextran", ["BDA"], "mostly anterograde (10 kDa); 3 kDa also retrograde"),
    "FR": ("Fluoro-Ruby (tetramethylrhodamine dextran amine)", B, "dextran", ["FR"], ""),
    "MR": ("Micro-Ruby (biotinylated tetramethylrhodamine dextran amine)", B, "dextran", ["MR"], ""),
    "TR-DA": ("Tetramethylrhodamine-labelled dextran amine", B, "dextran", ["TR-DA"], ""),
    "RD": ("Rhodamine-coupled dextran", B, "dextran", ["RD"], ""),
    "DR": ("Dextran Red", B, "dextran", ["DR"], ""),
    "FE": ("Fluoro-Emerald (fluorescein dextran amine)", B, "dextran", ["FE"], ""),
    "FD": ("Fluorescein dextran", B, "dextran", ["FD"], ""),
    "DG": ("Dextran green", B, "dextran", ["DG"], ""),
    "FS": ("Fluorescein", B, "fluorescent dye", ["FS"], ""),
    "LY": ("Lucifer Yellow", B, "fluorescent dye", ["LY"], ""),
    "Bio": ("Biocytin", B, "small molecule", ["Bio"], ""),
    "UTr": ("Unknown retrograde tracer", R, "unknown", ["UTr"], ""),
    "UTa": ("Unknown anterograde tracer", A, "unknown", ["UTa"], ""),
    "UT": ("Unknown tracer", U, "unknown", ["UT"], ""),
}

# radioactive tracer spellings -> one name each
RADIO = {
    "[3H]-leucine": ["[3H]-leucine", "[3H]-Leucin", "[3H]-Leucine", "3H-leucine", "{3H]-leucine", "H-Leucine",
                     "H3-Leucine", "H-leucine", "L-3,4,5,H Leucine", "3[H]-Leucin", "3H-Leucine", " [3H]-leucine",
                     "[3H]-leucin", "Leucine", "leucine"],
    "[3H]-proline": ["[3H]-proline", "[3H]-Prolin", "3H-Proline", "proline", "[3H]proline", "[2,3H]-proline",
                     "H-Proline", "3Hproline", "H3-proline", "L2,3,H Proline", "H-proline", "3[H]-Proline",
                     "H3-Proline", "Proline", "[2H]-proline"],
    "[3H]-lysine": ["[3H]-lysine", "3H-Lysine", "lysine"],
    "[3H]-arginine": ["[3H]-arginine"],
    "[3H]-phenylalanine": ["phenylalanine"],
    "[3H]-methionine": ["[3H]-methionine"],
    "[35S]-methionine": ["[35S]-methionine"],
    "[3H]-amino acids": ["[3H]-amino acids", "tritiated amino acid mixture"],
    "D-[3H]-aspartate": ["D-[3H]-aspartate"],
    "[3H]-leucine + [3H]-proline": ["H3-Leucine, H3-Proline"],
    "(not radioactive: WGA-HRP)": ["WGA-HRP"],
}


def main(root):
    docs = [json.load(open(p, encoding="utf-8")) for p in glob.glob(os.path.join(root, "papers", "*.json"))]
    old = json.load(open(os.path.join(root, "vocabulary", "tracers.json"), encoding="utf-8"))["rows"]
    used = collections.Counter(m.get("TracerSubstance") for d in docs for m in d.get("Methods", []))
    radio = collections.Counter(r.get("TracerSubstance") for d in docs for m in d.get("Methods", [])
                                for r in m.get("RadioactiveTracers", []))
    # "Ctb A" appears twice: tell them apart by full name
    replaced = {}
    for new, (_, _, _, olds, _) in TRACERS.items():
        for o in olds:
            replaced[o] = new
    with open(os.path.join(root, "tracers_proposal.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["Abbreviation", "FullName", "Direction", "Class", "replaces (old abbreviations, old IDs)",
                    "methods using it", "note"])
        for new, (name, direction, cls, olds, note) in TRACERS.items():
            ids = [str(r["ID"]) for r in old if r["Abbreviation"] in olds or
                   (r["Abbreviation"] == "Ctb A" and any(o.startswith("Ctb A:") and o[6:] in (r["FullName"] or "") for o in olds))]
            n = sum(used[o] for o in set(olds) if not o.startswith("Ctb A:")) + (used["Ctb A"] if any(o.startswith("Ctb A") for o in olds) else 0)
            w.writerow([new, name, direction, cls, "; ".join(o for o in olds) + (f"  (IDs {', '.join(ids)})" if ids else ""), n, note])
    missing = [r["Abbreviation"] for r in old if r["Abbreviation"] not in replaced and r["Abbreviation"] != "Ctb A"]
    unmapped = [k for k in used if k not in replaced and k != "Ctb A"]
    with open(os.path.join(root, "radioactive_proposal.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["TracerSubstance", "replaces", "uses"])
        for new, olds in RADIO.items():
            w.writerow([new, " | ".join(repr(o) for o in olds), sum(radio[o] for o in olds)])
    radio_unmapped = [k for k in radio if not any(k in v for v in RADIO.values())]
    print(f"{len(old)} old rows -> {len(TRACERS)} tracers; old abbreviations not covered: {missing}; "
          f"method values not covered: {unmapped}")
    print(f"{len(radio)} radioactive spellings -> {len(RADIO)}; not covered: {radio_unmapped}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
