#!/usr/bin/env python3
"""Write papers/SP06.json: Schmahmann & Pandya (2006), Fiber Pathways of the Brain.

    python tools/make_sp06.py .

Reads, in atlases/:
  SP06_sites.csv         the book's brain map: the areas labelled on the template sections (Fig. 4-5) and the
                         structures named in the case descriptions (acronym, full name, site class)
  SP06_relations.csv     relations the book states between its areas and those of the maps it adopts
                         (so far the Fig. 4-3 legend: SP78, PS73, PS82)
  SP06_injections.csv    one row per case: injection site, affected site, template sections, page, figures, quote
  SP06_terminations.csv  one row per labelled site per case: target, termination pattern, the fibre pathway it
                         arrives by, template sections, page, note
The text describes termination patterns (columnar, first layer), not densities: Density X (present, strength not
stated), with the pattern in Comments. Results are grouped per case and paragraph (the 'group' column). Thalamic
and pontine terminations are named in the text but not drawn (the book says so), so their PDC_Site is H.
"""
import csv
import json
import os
import re
import sys
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def rows(root, name):
    return list(csv.DictReader(open(os.path.join(root, "atlases", name), encoding="utf-8")))

BUNDLES = [(r"\bslf (iii)\b|superior longitudinal fasciculus iii", "SLF III"), (r"\bslf (ii)\b", "SLF II"), (r"\bslf (i)\b", "SLF I"),
           (r"middle longitudinal|\bmdlf\b", "MdLF"), (r"inferior longitudinal|\bilf\b", "ILF"),
           (r"cingulum|cingulate fasciculus|\bcb\b", "CB"), (r"uncinate|\buf\b", "UF"), (r"extreme capsule|extreme and external|\bemc\b", "EmC"),
           (r"external capsule|\bec\b", "EC"), (r"arcuate fasciculus", "AF"), (r"fronto-occipital|\bfof\b", "FOF"),
           (r"muratoff|\bmb\b", "MB"), (r"striatal bundle|\bstb\b", "StB"), (r"dorsal occipital bundle|\bdob\b", "dOB"),
           (r"thalamic bundle|\bthb\b|ventral subcortical bundle|thalamic peduncle|external medullary lamina", "ThB"),
           (r"pontine bundle|\bpb\b", "PB"), (r"subcortical bundle|\bsb\b", "SB"), (r"sagittal stratum", "SS"),
           (r"internal capsule", "IC"), (r"local association", "local association fibers"),
           (r"neighborhood association", "neighborhood association fibers")]


def canon_pathway(text):
    """Standard bundle abbreviations in the order the text names them, e.g. 'ILF; CB'; None if none recognised."""
    t = text.lower()
    found = []
    for rx, name in BUNDLES:
        m = re.search(rx, t)
        if m and name not in [n for _, n in found]:
            found.append((m.start(), name))
    if ("ThB" in [n for _, n in found] or "PB" in [n for _, n in found]):
        found = [f for f in found if f[1] != "SB"]
    return "; ".join(n for _, n in sorted(found)) or None


GROUP_TITLE = {"local": "Local association fibers", "rostral": "Long association fibers, rostrally directed",
               "caudal": "Long association fibers, caudally directed", "ipl": "Association fibers to the inferior parietal lobule",
               "slf": "Long association fibers in SLF I", "slf_front": "Long association fibers in SLF I (frontal lobe)",
               "cb": "Fibers in the cingulum bundle",
               "sii": "Fibers to the second somatosensory area", "thal": "Thalamic terminations (thalamic bundle)",
               "pons": "Pontine terminations (pontine bundle)", "zi": "Zona incerta", "striatal": "Striatal fibers",
               "neighborhood": "Neighborhood association fibers", "caudal_med": "Long association fibers, caudally directed (medial)",
               "caudal_dorsal": "Long association fibers, caudally directed (dorsal bundle)",
               "caudal_ventral": "Long association fibers, caudally directed (ventral bundle)",
               "rostral_med": "Long association fibers, rostrally directed (medial)", "cb_ventral": "Fibers in the ventral cingulum bundle",
               "mdlf": "Fibers in the middle longitudinal fasciculus", "ilf": "Fibers in the inferior longitudinal fasciculus",
               "slf2": "Long association fibers in SLF II", "slf3": "Long association fibers in SLF III",
               "sfg": "Fibers in the white matter of the superior frontal gyrus", "emc": "Fibers in the extreme capsule",
               "af": "Long association fibers in the arcuate fasciculus", "uf": "Long association fibers in the uncinate fasciculus",
               "amyg": "Amygdala terminations", "bf": "Basal forebrain terminations", "ventral": "Fibers coursing ventrally",
               "mdlf_caudal": "Fibers in the middle longitudinal fasciculus, caudally directed",
               "mdlf_rostral": "Fibers in the middle longitudinal fasciculus, rostrally directed",
               "ilf_caudal": "Fibers in the inferior longitudinal fasciculus, caudally directed or ventral part",
               "ilf_dorsal": "Fibers in the inferior longitudinal fasciculus, dorsal or ascending part",
               "ilf_rostral": "Fibers in the inferior longitudinal fasciculus, rostrally directed",
               "ilf_ventral": "Fibers in the inferior longitudinal fasciculus, ventral segment",
               "dob": "Fibers in the dorsal occipital bundle", "dob_caudal": "Fibers in the dorsal occipital bundle, caudally directed",
               "fof": "Long association fibers in the fronto-occipital fasciculus",
               "slf3_rostral": "Long association fibers in SLF III, rostrally directed",
               "slf_rostral": "Long association fibers in SLF I, rostrally directed", "hyp": "Hypothalamic and bed nucleus terminations"}
SUBCORTICAL = {"thal", "pons", "zi", "amyg", "hyp"}


def main(root):
    sites = rows(root, "SP06_sites.csv")
    bm_sites = [OrderedDict([("BrainSite", "SP06-" + s["acronym"]), ("SiteClass", s["site_class"]),
                             ("SiteDef_Type", "A")]) for s in sites]
    rels = []
    for r in rows(root, "SP06_relations.csv"):
        rel = OrderedDict([("BrainSite_A", r["site_a"]), ("BrainSite_B", r["site_b"]), ("RelationCode", r["relation"])])
        if r["page"]:
            rel["Reference_Text"] = "p. " + r["page"]
        if r["figure"]:
            rel["Reference_Figures"] = r["figure"]
        rel["PDC_Relation"] = r["pdc"]
        rel["Citation"] = r["citation"]
        rels.append(rel)
    stype = {s["acronym"]: ("Nucl_SubCtx_3D" if s["site_class"] == "Nucl_SubCtx" else
                            "Area_AlloCtx_3D" if s["site_class"] == "Area_AlloCtx" else "Area_IsoCtx_3D") for s in sites}
    terms = rows(root, "SP06_terminations.csv")
    injections = []
    with_results = {t["case"] for t in terms}
    for inj in rows(root, "SP06_injections.csv"):
        case = inj["case"]
        if case not in with_results:  # listed in Table 3-1, results chapter not entered yet
            continue
        i = OrderedDict([("Case", case), ("BrainSite", "SP06-" + inj["site"]), ("PDC_Site", "C"), ("SiteType", stype[inj["site"]]),
                         ("Reference_Text", "p. " + inj["page"]), ("Reference_Figures", inj["figures"]),
                         ("Citation", '"' + inj["citation"] + '"'), ("Hemisphere", "?"), ("EC", "P"), ("PDC_EC", "C"),
                         ("AffectedNeighbours", 1 if inj["affected"] else 0),
                         ("MethodicalProblems", int(inj.get("problems") or 0)),
                         ("Comments", " ".join(x for x in (("Template sections " + inj["sections"] + ".") if inj["sections"]
                                                           else "Template sections not stated.", inj.get("note", "")) if x))])
        affected = [a for a in inj["affected"].split(";") if a]
        if affected:
            i["AffectedSites"] = [OrderedDict([("BrainSite", "SP06-" + a), ("PDC_Site", "C"),
                                               ("SiteType", stype[a]), ("EC", "P"), ("PDC_EC", "C")]) for a in affected]
        results = OrderedDict()
        for t in (t for t in terms if t["case"] == case):
            res = results.setdefault(t["group"], OrderedDict([
                ("Reference_Text", set()), ("Reference_Figures", inj["figures"].split(",")[0].strip()), ("Hemisphere", "I"),
                ("Terminal_vs_Soma", "T"), ("Comments", GROUP_TITLE.get(t["group"], t["group"])), ("LabelledSites", [])]))
            res["Reference_Text"].add(int(t["page"]))
            note = "; ".join(x for x in (t["pattern"] and "termination pattern: " + t["pattern"],
                                           t["sections"] and "template sections " + t["sections"], t["note"]) if x)
            ls = OrderedDict([("BrainSite", "SP06-" + t["target"]), ("PDC_Site", "H" if t["group"] in SUBCORTICAL else "C"),
                              ("SiteType", stype[t["target"]]), ("EC", "X"), ("PDC_EC", "H"), ("Density", t.get("density") or "X"),
                              ("PDC_Density", t.get("pdc_density") or "H"), ("QuantitativeData", 0)])
            if note:
                ls["Comments"] = note
            if t["pathway"]:
                std = canon_pathway(t["pathway"])
                ls["Pathway"] = OrderedDict([("Pathway", std or t["pathway"]), ("Reference_Text", "p. " + t["page"]),
                                             ("Reference_Figures", inj["figures"].split(",")[0].strip())])
                if std and std != t["pathway"]:
                    ls["Pathway"]["Comments"] = t["pathway"]
            res["LabelledSites"].append(ls)
        if results:
            out = []
            for r in results.values():
                r["Reference_Text"] = "p. " + ", ".join(str(p) for p in sorted(r["Reference_Text"]))
                out.append(r)
            i["Results"] = out
        injections.append(i)
    doc = OrderedDict([
        ("$schema", "../schema/paper.schema.json"), ("TextID", "SP06"),
        ("Summary", "Schmahmann, JD and Pandya, DN (2006)"), ("Title", "Fiber Pathways of the Brain"), ("Year", 2006),
        ("Journal_Chapter_Book", "B"), ("ConnectivityData", 1), ("MappingData", 1),
        ("Comments", "Book; 36 isotope (tritiated amino acid) cases on one template brain (Fig. 4-5, 23 coronal levels 20-165). "
                     "Entered from the text of the case descriptions: cortical, striatal, thalamic and pontine terminations with the "
                     "fiber pathway each arrives by. Density is X unless the text grades it: dense/heavy/intense and the like give 3, some/a few/light/small contingent give 1 (termination patterns are in the Comments). "
                     "All 33 cases described in chapters 6-12 are entered. Cases 34-36 (Table 3-1) were used only for the callosal analysis in chapter 22 and have no terminations entered."),
        ("Authors", ["Schmahmann, JD", "Pandya, DN"]),
        ("Book", OrderedDict([("ISBN", "978-0-19-510423-3"), ("Title_Book", "Fiber Pathways of the Brain"),
                              ("Publisher", "Oxford University Press"), ("Place", "New York")])),
        ("BrainMap", OrderedDict([("BrainMap", "SP06"), ("Delineation_BrainSites", 0), ("UnspecificAdoption_BrainSites", 1),
                                  ("Comments", "The areas labelled on the template sections (Fig. 4-5) and the structures named in "
                                               "the case descriptions. 'Architectonic areas are according to the authors referenced in "
                                               "chapter 3' (p. 51)."),
                                  ("BrainSites", bm_sites)])),
        ("InterMapRelations", rels),
        ("Methods", [OrderedDict([("Reference_Text", "chapter 3"), ("Reference_Figures", "Fig. 4-5"), ("TracerSubstance", "TAA"),
                                  ("BilateralUse_Tracer", 0), ("InjectionMethod", "?"),
                                  ("Comments", "Anterograde autoradiography: brains of 36 adult rhesus monkeys from earlier studies, prepared with radiolabeled "
                                              "isotopes (p. 41). Labelled fibers and terminations were charted by hand from dark-field microscopy onto "
                                              "the corresponding coronal sections of one Nissl-stained, celloidin-embedded template brain (pp. 47-48). "
                                              "Template sections 20-165 come from a series cut at 36-40 um with every 10th section processed (p. 49)."),
                                  ("Injections", injections)])]),
    ])
    path = os.path.join(root, "papers", "SP06.json")
    try:
        import canon
        canon.write(path, doc, root)
    except Exception:
        json.dump(doc, open(path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    n_ls = sum(len(r["LabelledSites"]) for i in injections for r in i.get("Results", []))
    print(f"wrote {path}: {len(bm_sites)} sites, {len(rels)} relations, {len(injections)} injections, {n_ls} labelled sites")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
