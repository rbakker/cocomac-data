#!/usr/bin/env python3
"""(Dec 2026: the Case objects it writes were turned into Case names, Comments and SameAs by
edits/2026-12-18_kennedy_cases.json; the schema no longer has them. The names are the tables' own
(MONKEY, e.g. M81LH; with the injected area where one hemisphere had more than one injection):
edits/2026-12-18_kennedy_case_names.json.)

Import the Kennedy lab's retrograde tracer data (core-nets.org) as two CoCoMac papers.

    pip install pandas xlrd openpyxl
    python tools/import_corenets.py . sources/corenets

MERetal14  Markov et al. 2014, Cereb Cortex 24:17-36: the M132 brain map (made by
           import_m132.py) and its 39 injections, from Cercor_2012-Table.xls (FLNe, neuron
           counts, known / newly found) and PNAS_2013.xls (distances). Only connections
           that exist are listed in these tables.
FBDetal21  Froudist-Walsh et al. 2021, Neuron 109:3500-3520: 50 injections, from
           Neuron_2021_Database.xlsx: supra- and infragranular neuron counts for all 91
           source areas, absent connections (0 neurons) included. 39 of its injections are
           those of MERetal14 (same animal, hemisphere and area): the Case of an injection
           links them.

Per injection: the injected M132 area, the hemisphere, a Case (animal, hemisphere, case
number in the source table, lab), tracer FB/DY (Fast Blue or Diamidino Yellow: the tables
don't say which). One result (retrograde, ipsilateral) with a labelled site per source area:
  Density              derived from FLN: 0 none, 1 FLN < 1e-4, 2 < 1e-2, 3 >= 1e-2
  QD_Site_Nbr          the number of labelled neurons
  QD_Site_Percent      FLN x 100 (FLN: the area's share of the neurons labelled outside the
                       injected area)
  QD_Lamina_Percent    (2021) the supragranular and infragranular share: SLN x 100 and the rest
                       (not for allocortical sources such as SUB and PIR, which have no such split)
  Comments             distance, and (2014) whether the connection was known before
"""
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import canon  # noqa: E402

import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from import_m132 import ALIASES   # noqa: E402

M132 = "MERetal14"
LAB = "Kennedy lab (Lyon)"
DENSITY_RULE = "Density derived from FLN: 0 no neurons, 1 FLN < 1e-4, 2 FLN < 1e-2, 3 FLN >= 1e-2."
AUTHORS_2014 = ["Markov, NT", "Ercsey-Ravasz, MM", "Ribeiro Gomes, AR", "Lamy, C", "Magrou, L", "Vezoli, J",
                "Misery, P", "Falchier, A", "Quilodran, R", "Gariel, MA", "Sallet, J", "Gamanut, R",
                "Huissoud, C", "Clavagnier, S", "Giroud, P", "Sappey-Marinier, D", "Barone, P", "Dehay, C",
                "Toroczkai, Z", "Knoblauch, K", "Van Essen, DC", "Kennedy, H"]
AUTHORS_2021 = ["Froudist-Walsh, S", "Bliss, DP", "Ding, X", "Rapan, L", "Niu, M", "Knoblauch, K", "Zilles, K",
                "Kennedy, H", "Palomero-Gallagher, N", "Wang, XJ"]


def site(name):
    name = str(name).strip()
    return f"{M132}-{ALIASES.get(name, name)}"


def case_of(monkey, number):
    m = str(monkey)
    hemi = {"LH": "L", "RH": "R"}.get(m[-2:], "?")
    return {"Animal": m[:-2] if hemi != "?" else m, "Hemisphere": hemi, "CaseNumber": int(number), "Lab": LAB}


def density(fln, n):
    if not n:
        return "0"
    return "1" if fln < 1e-4 else "2" if fln < 1e-2 else "3"


def fmt(x):
    return f"{x:.3g}"


def authors(root, names):
    """Authors are plain lists of "LastName, Initials" in the paper."""
    return list(names)


def method(injections, note):
    return [{"TracerSubstance": "FB/DY", "InjectionMethod": "P",
             "Comments": "Retrograde tracers Fast Blue and Diamidino Yellow; the core-nets tables don't say which "
                         "was used for which injection. " + note,
             "Injections": injections}]


def injection(target, monkey, number, labelled, extra=""):
    c = case_of(monkey, number)
    return {"BrainSite": site(target), "Hemisphere": c["Hemisphere"], "Case": c,
            "Results": [{"Hemisphere": "I", "Terminal_vs_Soma": "S",
                         "Comments": f"{DENSITY_RULE}{extra}", "LabelledSites": labelled}]}


def import_2014(src, root):
    t = pd.read_excel(os.path.join(src, "Cercor_2012-Table.xls"))
    dist = pd.read_excel(os.path.join(src, "PNAS_2013.xls"))
    t = t.merge(dist[["CASE", "SOURCE", "TARGET", "DISTANCE (mm)"]], on=["CASE", "SOURCE", "TARGET"], how="left")
    inj = []
    for (case, monkey, target), g in t.groupby(["CASE", "MONKEY", "TARGET"], sort=True):
        ls = []
        for _, r in g.iterrows():
            known = "known before this study" if r.STATUS == "Known" else "newly found (NFP)"
            refs = f" (refs {r.BIBLIOGRAPHY} of the paper)" if isinstance(r.BIBLIOGRAPHY, str) and r.BIBLIOGRAPHY.strip() else ""
            d = r["DISTANCE (mm)"]
            ls.append({"BrainSite": site(r.SOURCE), "Density": density(r.FLNe, r.NEURONS), "QuantitativeData": 1,
                       "Comments": f"FLNe {fmt(r.FLNe)}; {known}{refs}" + ("" if pd.isna(d) else f"; distance {d} mm"),
                       "QD_Site_Nbr": {"TotalNbr_Neurons": int(r.NEURONS)},
                       "QD_Site_Percent": {"Percentage": float(r.FLNe) * 100}})
        inj.append(injection(target, monkey, case, ls, " Only areas with labelled neurons are listed."))
    path = os.path.join(root, "papers", f"{M132}.json")
    d = json.load(open(path, encoding="utf-8"))
    d["Authors"] = authors(root, AUTHORS_2014)
    d["Comments"] = ("Entered from the core-nets.org tables Cercor_2012-Table.xls and PNAS_2013.xls. "
                     "Authors confirmed; volume and pages to check. The brain map is the M132 atlas "
                     "(Scalable Brain Atlas: MERetal14).")
    d["Methods"] = method(inj, "Cases as numbered in Cercor_2012-Table.xls.")
    write(path, d)
    return len(inj), sum(len(i["Results"][0]["LabelledSites"]) for i in inj)


def import_2021(src, root):
    t = pd.read_excel(os.path.join(src, "Neuron_2021_Database.xlsx"))
    inj = []
    for (case, monkey, target), g in t.groupby(["CASE", "MONKEY", "TARGET"], sort=True):
        g = g[g.SOURCE.astype(str) != str(target)]           # the injected area itself: no count
        total = g.TOTAL.sum()
        ls = []
        for _, r in g.iterrows():
            n = int(r.TOTAL)
            fln = n / total
            s = {"BrainSite": site(r.SOURCE), "Density": density(fln, n), "QuantitativeData": 1,
                 "Comments": f"FLN {fmt(fln)}" + ("" if pd.isna(r["DISTANCE_(mm)"]) else f"; distance {r['DISTANCE_(mm)']} mm"),
                 "QD_Site_Nbr": {"TotalNbr_Neurons": n},
                 "QD_Site_Percent": {"Percentage": fln * 100}}
            if n and not pd.isna(r.SUPRAGRANULAR_NEURONS):    # allocortical sources have no split
                sup = int(r.SUPRAGRANULAR_NEURONS)
                s["QD_Lamina_Percent"] = [{"Lamina": "supragranular", "Percentage": 100 * sup / n},
                                          {"Lamina": "infragranular", "Percentage": 100 * (n - sup) / n}]
            ls.append(s)
        inj.append(injection(target, monkey, case, ls,
                             " All 90 other M132 areas are listed, those without labelled neurons with density 0."))
    d = {"$schema": "../schema/paper.schema.json", "TextID": "FBDetal21",
         "Summary": "Froudist-Walsh, S et al. (2021)",
         "Title": "A dopamine gradient controls access to distributed working memory in the large-scale monkey cortex",
         "Year": 2021, "Journal_Chapter_Book": "J", "ConnectivityData": 1, "MappingData": 0,
         "Comments": ("Entered from the core-nets.org table Neuron_2021_Database.xlsx. Uses the M132 brain map of "
                      "MERetal14. 39 of the 50 injections were reported before in MERetal14 (same animal, hemisphere and area)."),
         "Authors": authors(root, AUTHORS_2021),
         "JournalArticle": {"PMID": 34536352, "Journal": "Neuron", "Volume": "109", "Number": "21",
                            "Pages": "3500-3520.e13"},
         "Methods": method(inj, "Cases as numbered in Neuron_2021_Database.xlsx.")}
    write(os.path.join(root, "papers", "FBDetal21.json"), d)
    return len(inj), sum(len(i["Results"][0]["LabelledSites"]) for i in inj)


def whole(o):
    """Whole numbers as integers, as the editor writes them (the compiler restores 100.0)."""
    if isinstance(o, dict):
        return {k: whole(v) for k, v in o.items()}
    if isinstance(o, list):
        return [whole(x) for x in o]
    return int(o) if isinstance(o, float) and o.is_integer() else o


def write(path, d):
    with open(path, "w", encoding="utf-8") as f:
        f.write(canon.text(d))


if __name__ == "__main__":
    root, src = sys.argv[1], sys.argv[2]
    print("MERetal14: %d injections, %d labelled sites" % import_2014(src, root))
    print("FBDetal21: %d injections, %d labelled sites" % import_2021(src, root))
