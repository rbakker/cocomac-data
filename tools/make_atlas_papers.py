#!/usr/bin/env python3
"""Create four papers for the CHARM and SARM atlases:

  JTSetal21, HGJetal21  the publications (Jung et al. 2021, CHARM; Hartig et al. 2021, SARM): bibliographic
                        data, the brain map they delineate, and the relations they state themselves. For now that
                        is the hierarchy of the key table, every level (--hierarchy-from 1): each region S its parent, within
                        the map; plus the relations to other maps in atlases/<TextID>_stated_relations.csv
                        (curated by hand; JTSetal21: level 6 to the D99 areas of SL12). After editing that file,
                        --stated-only refreshes them, and the hierarchy, in the existing paper without the
                        registration inputs.
  CHARM, SARM           atlas-only documents with the relations that CoCoMac curators inferred, not stated in the
                        publications: for now those from the anchor pairs of the label-driven registrations to
                        NMT v2 sym (PHT00 and MERetal14/M132), plus atlases/<atlas>_curated_relations.csv
                        (CHARM: M132 areas placed by name and by their overlap with D99/CHARM in the final fit),
                        which replace a generated relation between the same two sites, and
                        atlases/<atlas>_volume_relations.csv (tools/volume_relations.py: the overlap of the fitted
                        label volumes, PDC_Relation V) for the pairs not related otherwise (--stated-only refreshes
                        them too). BrainSite_A is a site of JTSetal21 or HGJetal21.

    python tools/make_atlas_papers.py . --pht00-qc <PHT00 output_final>/qc.json --m132-qc <M132 output_final>/qc.json \
        --pht00-volume <...>/PHT00_labels_in_NMTv2sym_left.nii.gz --charm-volume <...>/CHARM_SARM_in_NMTv2sym.nii.gz

Adds the acronyms the maps need to vocabulary/acronyms.json (an existing acronym is reused only when acronym and
full name both match, as import_m132.py does).

Brain sites: every region of every level of the key tables (atlases/CHARM_key_table.csv, SARM_key_table.csv),
one site per abbreviation (an abbreviation that recurs on several levels is the same region).

Inferred relations: one set per anchor pair that the final fit used (the 'anchor' pairs of its qc.json), with
BrainSite_A in JTSetal21/HGJetal21 and BrainSite_B in PHT00 or MERetal14:
  one site on each side                       I
  one CHARM/SARM site, several sources        L  (A includes each B)
  several CHARM/SARM sites, one source        S  (A is part of B)
  several on both sides                       from the overlap of each part in NMT (--pht00-volume, --charm-volume):
                                              a pair overlapping by at least 20% of either part is related, I
                                              when each holds 70% of the other, S or L when one holds 70% of
                                              the other, else O
A union of CHARM/SARM regions that is exactly one region of another level becomes that region. PDC_Relation
is P: the pairs were chosen by name and established correspondence, and the registration then made them
overlap, so the overlap is no independent evidence. The Dice and centroid distance of the final fit are in
Comments. Pairs whose source has no site in CoCoMac (most of PHT00's subcortical structures were never
entered) are reported and left out.
"""
import argparse
import csv
import collections as C
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import canon  # noqa: E402
from atlas_names import KEY_RX, SITE2CIVM, civm_lookup, norm  # noqa: E402

ALLO = ("entorhinal", "piriform", "olfactory", "tenia", "taenia", "hippocamp", "subicul", "dentate",
        "cornu ammonis", "ca1", "ca2", "ca3", "induseum", "indusium")

PAPERS = {
    "JTSetal21": {"atlas": "CHARM",
        "Summary": "Jung, B et al. (2021) CHARM",
        "Title": "A comprehensive macaque fMRI pipeline and hierarchical atlas",
        "Year": 2021,
        "Authors": ["Jung, B", "Taylor, PA", "Seidlitz, J", "Sponheim, C", "Perkins, P", "Ungerleider, LG",
                    "Glen, D", "Messinger, A"],
        "JournalArticle": {"PMID": 33789138, "Journal": "NeuroImage", "Volume": "235", "Pages": "117997",
                           "DOI": "10.1016/j.neuroimage.2021.117997"},
        "Abstract": ("The Cortical Hierarchy Atlas of the Rhesus Macaque (CHARM), introduced with NMT v2 in "
                     "this paper: the cortex at six levels, from four lobes to the finest level, which follows the D99 "
                     "atlas."),
        "map": "The CHARM: cortical regions of all six levels, one site per abbreviation; a region that recurs on "
               "several levels is one site.",
    },
    "HGJetal21": {"atlas": "SARM",
        "Summary": "Hartig, R et al. (2021) SARM",
        "Title": "The Subcortical Atlas of the Rhesus Macaque (SARM) for neuroimaging",
        "Year": 2021,
        "Authors": ["Hartig, R", "Glen, D", "Jung, B", "Logothetis, NK", "Paxinos, G", "Garza-Villarreal, EA",
                    "Messinger, A", "Evrard, HC"],
        "JournalArticle": {"Journal": "NeuroImage", "Volume": "235", "Pages": "117996",
                           "DOI": "10.1016/j.neuroimage.2021.117996"},
        "Abstract": ("The Subcortical Atlas of the Rhesus Macaque (SARM), defined in NMT v2: "
                     "subcortical structures at six levels."),
        "map": "The SARM: subcortical structures of all six levels, one site per abbreviation; a structure that "
               "recurs on several levels is one site.",
    },
}
REG = {"PHT00": ("PHT00 (Paxinos et al. 2000) as the Calabrese et al. 2015 label volume (civm_rhesus_v1_labels), "
                 "workbench/atlasing/register_civm_labels.py, civm_pht00_anchor_pairs.txt"),
       "MERetal14": ("M132 (MERetal14) label volume, workbench/atlasing/register_m132_labels.py, m132_anchor_pairs.txt")}


def key_table(path):
    """abbreviation -> dict(name, level (first level it appears on), last (deepest level it appears on),
    parent abbreviation, leaves (level-6 indices))"""
    regs = {}
    for line in open(path, encoding="utf-8"):
        ch = [(int(m.group(1)), m.group(2), m.group(3)) for m in KEY_RX.finditer(line.rstrip("\n"))]
        if len(ch) != 6:
            continue
        for lev, (_, name, ab) in enumerate(ch, 1):
            r = regs.setdefault(ab, {"name": name.replace("_", " "), "level": lev, "parent": None, "leaves": set()})
            r["last"] = max(r.get("last", lev), lev)
            r["leaves"].add(ch[5][0])
            if lev > 1 and ch[lev - 2][2] != ab and r["parent"] is None:
                r["parent"] = ch[lev - 2][2]
    return regs


def stated_relations(root, tid, names):
    """Relations to other maps that the publication states, from atlases/<tid>_stated_relations.csv."""
    path = os.path.join(root, "atlases", f"{tid}_stated_relations.csv")
    if not os.path.exists(path):
        return []
    out = []
    for r in csv.DictReader(open(path, encoding="utf-8")):
        a = f"{tid}-{r[tid]}"
        if a not in names:
            sys.exit(f"{path}: {a} is not a site of {tid}")
        out.append({"BrainSite_A": a, "BrainSite_B": r["target"], "RelationCode": r["code"],
                    "Reference_Text": r["stated_in"], "Reference_Figures": "-", "PDC_Relation": r["PDC"],
                    "Citation": "-", "Comments": r["note"] or None})
    return out


CURATED_REF = "CoCoMac curators: names and overlap of the final M132 fit with D99/CHARM in NMT v2 sym"


def merge_curated(root, atlas, tid, rels):
    """Add atlases/<atlas>_curated_relations.csv (CHARM site, code, target, PDC, note) to the inferred relations.
    A curated pair replaces a generated relation of the same two sites; code '-' only removes it."""
    path = os.path.join(root, "atlases", f"{atlas}_curated_relations.csv")
    rels = [r for r in rels if r.get("Reference_Text") != CURATED_REF]
    if not os.path.exists(path):
        return merge_volume(root, atlas, tid, rels, set())
    cur, drop = [], set()
    for r in csv.DictReader(open(path, encoding="utf-8")):
        if r["code"] == "-":                       # drop the generated relation of this pair
            drop.add((f"{tid}-{r[atlas]}", r["target"]))
            continue
        cur.append({"BrainSite_A": f"{tid}-{r[atlas]}", "BrainSite_B": r["target"], "RelationCode": r["code"],
                    "Reference_Text": CURATED_REF, "Reference_Figures": "-", "PDC_Relation": r["PDC"],
                    "Citation": "-", "Comments": r["note"] or None})
    pairs = {(r["BrainSite_A"], r["BrainSite_B"]) for r in cur} | drop
    out = [r for r in rels if (r["BrainSite_A"], r["BrainSite_B"]) not in pairs] + cur
    return merge_volume(root, atlas, tid, out, drop)


VOLUME_REF = "Overlap of the fitted label volumes in NMT v2 sym (tools/volume_relations.py)"


def merge_volume(root, atlas, tid, rels, drop):
    """Add atlases/<atlas>_volume_relations.csv (PDC V) for the pairs the document does not relate yet
    (registration or curated relations, or a curated '-')."""
    rels = [r for r in rels if r.get("Reference_Text") != VOLUME_REF]
    path = os.path.join(root, "atlases", f"{atlas}_volume_relations.csv")
    if not os.path.exists(path):
        return rels
    have = {(r["BrainSite_A"], r["BrainSite_B"]) for r in rels} | drop
    for r in csv.DictReader(open(path, encoding="utf-8")):
        pair = (f"{tid}-{r[atlas]}", r["target"])
        if pair not in have:
            rels.append({"BrainSite_A": pair[0], "BrainSite_B": pair[1], "RelationCode": r["code"],
                         "Reference_Text": VOLUME_REF, "Reference_Figures": "-", "PDC_Relation": "V",
                         "Citation": "-", "Comments": r["note"]})
    return rels


def hierarchy(atlas, tid, regs, hfrom):
    """each region S its parent, for the parents that reach level hfrom or deeper (a region that recurs on several
    levels counts at its deepest: CHARM area_8A is on levels 3 to 5)"""
    out = []
    for ab, r in sorted(regs.items(), key=lambda kv: (kv[1]["level"], kv[0].lower())):
        par = r["parent"]
        if par and regs[par]["last"] >= hfrom:
            out.append({"BrainSite_A": f"{tid}-{ab}", "BrainSite_B": f"{tid}-{par}", "RelationCode": "S",
                        "Reference_Text": f"{atlas} hierarchy (key table of the atlas release)",
                        "Reference_Figures": "-", "PDC_Relation": "H", "Citation": "-",
                        "Comments": f"{atlas} level {r['level']} region within its level "
                                    f"{regs[par]['level']} parent."})
    return out


def pub_comments(atlas, hfrom, n_stated):
    return (f"Entered Dec 2026 with its brain map ({atlas}), the hierarchy it states "
            + ("(every level of its key table)" if hfrom <= 1 else f"from level {hfrom} down")
            + (f", and {n_stated} relations to other maps that it states" if n_stated else
               ". Relations to other maps stated in the paper: still to be entered")
            + f". Relations inferred by CoCoMac curators are in the separate document {atlas}.")


def refresh_stated(root, hfrom):
    for tid, meta in PAPERS.items():
        path = os.path.join(root, "papers", f"{tid}.json")
        doc = json.load(open(path, encoding="utf-8"))
        names = {x["BrainSite"] for x in doc["BrainMap"]["BrainSites"]}
        regs = key_table(os.path.join(root, "atlases", f"{meta['atlas']}_key_table.csv"))
        own = hierarchy(meta["atlas"], tid, regs, hfrom)
        missing = {x for r in own for x in (r["BrainSite_A"], r["BrainSite_B"])} - names
        if missing:
            sys.exit(f"{tid}: key table regions without a site: {sorted(missing)[:5]}")
        st = stated_relations(root, tid, names)
        doc["InterMapRelations"] = own + st
        doc["Comments"] = pub_comments(meta["atlas"], hfrom, len(st))
        canon.write(path, doc, root)
        print(f"{tid}: {len(own)} hierarchy relations, {len(st)} stated relations to other maps")
        ipath = os.path.join(root, "papers", f"{meta['atlas']}.json")
        inf = json.load(open(ipath, encoding="utf-8"))
        inf["InterMapRelations"] = merge_curated(root, meta["atlas"], tid, inf["InterMapRelations"])
        canon.write(ipath, inf, root)
        print(f"{meta['atlas']}: {len(inf['InterMapRelations'])} inferred relations")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--pht00-qc")
    ap.add_argument("--m132-qc")
    ap.add_argument("--stated-only", action="store_true",
                    help="only refresh the stated relations (atlases/<TextID>_stated_relations.csv) in the papers")
    ap.add_argument("--pht00-volume", help="PHT00_labels_in_NMTv2sym_left.nii.gz of the final fit")
    ap.add_argument("--charm-volume", help="CHARM_SARM_in_NMTv2sym.nii.gz (level 6) of the same output")
    ap.add_argument("--hierarchy-from", type=int, default=1,
                    help="state the hierarchy from this level down (each region S its parent)")
    ap.add_argument("--dry-run", action="store_true", help="report only; write nothing")
    a = ap.parse_args()
    root = a.root
    if a.stated_only:
        return refresh_stated(root, a.hierarchy_from)
    if bool(a.pht00_qc) != bool(a.m132_qc):
        ap.error("give both --pht00-qc and --m132-qc (a new fit), or neither (the relations kept in "
                 "atlases/CHARM_registration_relations.csv and SARM_registration_relations.csv)")
    atl = os.path.join(root, "atlases")

    # vocabulary
    vpath = os.path.join(root, "vocabulary", "acronyms.json")
    voc = json.load(open(vpath, encoding="utf-8"))
    rows = voc["rows"]
    by_key = {r["Key"]: r for r in rows}
    reuse = {}
    for r in rows:
        reuse.setdefault(((r["Acronym"] or "").lower(), (r["FullName"] or "").strip().lower()), r["Key"])
    next_id = max(r["ID"] for r in rows) + 1
    added = C.Counter()

    tables = {"CHARM": key_table(os.path.join(atl, "CHARM_key_table.csv")),
              "SARM": key_table(os.path.join(atl, "SARM_key_table.csv"))}
    pub_of = {meta["atlas"]: tid for tid, meta in PAPERS.items()}           # CHARM -> JTSetal21

    # source sites in CoCoMac
    i2a = {int(k): v for k, v in json.load(open(os.path.join(atl, "CBCetal15", "index2acr.json"))).items()}
    look = civm_lookup(i2a)
    pht = [s["BrainSite"] for s in json.load(open(os.path.join(root, "papers", "PHT00.json")))["BrainMap"]["BrainSites"]]
    civ2site = C.defaultdict(list)
    for st in pht:
        tail = st.split("-", 1)[1]
        for acr in (SITE2CIVM.get(st) or ([look[norm(tail)]] if look.get(norm(tail)) else [])):
            civ2site[acr].append(st)

    def pht_site(acr):
        c = civ2site.get(acr, [])
        for st in c:                                   # the site named like the label first
            if st.split("-", 1)[1].lower() == acr.lower():
                return st
        for st in c:
            if st.split("-", 1)[1].lower() == acr.split("(")[0].lower():
                return st
        return c[0] if c else None
    mer = {s["BrainSite"].split("-", 1)[1].lower(): s["BrainSite"]
           for s in json.load(open(os.path.join(root, "papers", "MERetal14.json")))["BrainMap"]["BrainSites"]}

    vol = None
    if a.pht00_volume and a.charm_volume:
        import nibabel as nib
        import numpy as np
        P = np.asanyarray(nib.load(a.pht00_volume).dataobj).astype(np.int32)
        Q = np.asanyarray(nib.load(a.charm_volume).dataobj).astype(np.int32)
        P[P >= 2000] = 0
        a2i = {v: k for k, v in i2a.items()}
        vol = (P, Q, a2i, np)

    def measured(tmap, regs, t, src_acrs):
        """(code, share of t in the sources' area, share of the sources' area in t), or None"""
        P, Q, a2i, np = vol
        off = 0 if tmap == "CHARM" else 1000
        tm = np.isin(Q, [x + off for x in regs[t]["leaves"]])
        sm = np.isin(P, [a2i[x] for x in src_acrs if x in a2i])
        both = (tm & sm).sum()
        if not tm.any() or not sm.any():
            return None
        ft, fs = both / tm.sum(), both / sm.sum()
        if max(ft, fs) < 0.2:
            return None
        return ("I" if ft >= 0.7 and fs >= 0.7 else "S" if ft >= 0.7 else "L" if fs >= 0.7 else "O"), ft, fs

    rel = {"CHARM": [], "SARM": []}
    skipped, seen = [], set()
    if not (a.pht00_qc and a.m132_qc):            # the relations of an earlier fit, as kept in atlases/
        for atlas, tid in (("CHARM", "JTSetal21"), ("SARM", "HGJetal21")):
            for r in csv.DictReader(open(os.path.join(atl, f"{atlas}_registration_relations.csv"), encoding="utf-8")):
                rel[atlas].append({"BrainSite_A": f"{tid}-{r[atlas]}", "BrainSite_B": r["target"],
                                   "RelationCode": r["code"], "Reference_Text": "-", "Reference_Figures": "-",
                                   "PDC_Relation": "P", "Citation": "-", "Comments": r["note"]})
    for src_map, qc_path in ((("PHT00", a.pht00_qc), ("MERetal14", a.m132_qc)) if a.pht00_qc and a.m132_qc else ()):
        qc = json.load(open(qc_path, encoding="utf-8"))
        for pair, d in qc["dice_per_pair"].items():
            if d.get("kind") != "anchor":
                continue
            left, right = pair.split(" = ")
            tmap, tnames = right.split(" ", 1)
            regs = tables[tmap]
            src_names = left.split("+")
            srcs = [pht_site(n) if src_map == "PHT00" else mer.get(n.lower()) for n in src_names]
            if None in srcs:
                skipped.append((src_map, pair, [n for n, s in zip(src_names, srcs) if s is None]))
                continue
            tg = tnames.split("+")
            missing = [t for t in tg if t not in regs]
            if missing:
                skipped.append((src_map, pair, missing))
                continue
            if len(tg) > 1:                            # a union that is one region of another level
                leaves = set().union(*(regs[t]["leaves"] for t in tg))
                whole = [ab for ab, r in regs.items() if r["leaves"] == leaves]
                if whole:
                    tg = [min(whole, key=lambda ab: regs[ab]["level"])]
            by_site = C.defaultdict(list)                    # a site may stand for several labels (46D, 46V)
            for n, st in zip(src_names, srcs):
                by_site[st].append(n)
            srcs = list(by_site)
            note = (f"Anchor pair of the label-driven registration of {REG[src_map]} to NMT v2 sym: '{pair}'. "
                    f"Final fit: Dice {d['dice']}, centroid distance {d['centroid_distance_mm']} mm.")
            pairs = []
            if len(tg) > 1 and len(srcs) > 1:
                if vol is None or src_map != "PHT00":
                    skipped.append((src_map, pair, "unions on both sides: give --pht00-volume and --charm-volume"))
                    continue
                for t in tg:
                    for st in srcs:
                        m = measured(tmap, regs, t, by_site[st])
                        if m:
                            pairs.append((t, st, m[0], f" This part: {m[1]:.0%} of {tmap} {t} lies in "
                                                       f"{st}, {m[2]:.0%} of {st} in {tmap} {t} (fitted volumes)."))
            else:
                code = ("I" if len(tg) == 1 and len(srcs) == 1 else "L" if len(tg) == 1 else "S")
                pairs = [(t, st, code, "") for t in tg for st in srcs]
            for t, st, code, extra in pairs:
                k = (f"{pub_of[tmap]}-{t}", st)
                if k in seen:
                    continue
                seen.add(k)
                rel[tmap].append({"BrainSite_A": f"{pub_of[tmap]}-{t}", "BrainSite_B": st, "RelationCode": code,
                                  "Reference_Text": "-", "Reference_Figures": "-", "PDC_Relation": "P",
                                  "Citation": "-", "Comments": note + extra})

    for tid, meta in PAPERS.items():
        atlas = meta["atlas"]
        regs = tables[atlas]
        sites = []
        for ab, r in sorted(regs.items(), key=lambda kv: (kv[1]["level"], kv[0].lower())):
            full = r["name"]
            key = reuse.get((ab.lower(), full.lower()))
            if not key:
                key = f"{ab} - {full.upper()}"
                if key not in by_key:
                    row = {"ID": next_id, "Key": key, "Summary": None, "Acronym": ab, "FullName": full,
                           "LegacyID": None, "BrainInfoID": None}
                    rows.append(row)
                    by_key[key] = row
                    next_id += 1
                    added[tid] += 1
            low = full.lower()
            cls = ("BrainRegion" if r["level"] <= 2 else "Area_AlloCtx" if any(w in low for w in ALLO) else
                   "Area_IsoCtx" if atlas == "CHARM" else "Nucl_SubCtx")
            sites.append({"BrainSite": f"{tid}-{ab}", "Acronym": key, "SiteClass": cls, "SiteDef_Type": "D"})
        # the hierarchy the paper states: from --hierarchy-from down, each region S its parent
        hier = hierarchy(atlas, tid, regs, a.hierarchy_from)
        stated = stated_relations(root, tid, {x["BrainSite"] for x in sites})
        pub = {
            "TextID": tid, "Summary": meta["Summary"], "Title": meta["Title"], "Abstract": meta["Abstract"],
            "Year": meta["Year"], "Journal_Chapter_Book": "J", "ConnectivityData": 0, "MappingData": 1,
            "Comments": pub_comments(atlas, a.hierarchy_from, len(stated)),
            "Authors": meta["Authors"], "JournalArticle": meta["JournalArticle"],
            "BrainMap": {"BrainMap": tid, "Comments": meta["map"], "BrainSites": sites},
            "InterMapRelations": hier + stated,
        }
        inferred = {
            "TextID": atlas,
            "Summary": f"{atlas} (inferred relations)",
            "Title": f"{atlas}: inter-map relations inferred by CoCoMac curators",
            "Year": 2026,
            "ConnectivityData": 0, "MappingData": 1,
            "Comments": (f"Atlas-only document (Dec 2026). It holds no brain map of its own: its relations link the "
                         f"sites of {tid} ({meta['Summary']}) to other maps, and none of them is stated in that "
                         f"publication. So far they come from the anchor pairs of label-driven registrations of "
                         f"other atlases to NMT v2 sym; each relation's Comments say which pair and how well it fit."),
            "InterMapRelations": merge_curated(root, atlas, tid, rel[atlas]),
        }
        for doc, name in ((pub, tid), (inferred, atlas)):
            out = os.path.join(root, "papers", f"{name}.json")
            if not a.dry_run:
                canon.write(out, doc, root)
        print(f"{tid}: {len(sites)} sites ({added[tid]} new acronyms), {len(hier)} hierarchy relations; "
              f"{atlas}: {len(rel[atlas])} inferred relations {dict(C.Counter(r['RelationCode'] for r in rel[atlas]))}")
    if not a.dry_run and a.pht00_qc and a.m132_qc:         # keep the fit's relations with the atlases
        for atlas in ("CHARM", "SARM"):
            tid = pub_of[atlas]
            with open(os.path.join(atl, f"{atlas}_registration_relations.csv"), "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f, quoting=csv.QUOTE_ALL, lineterminator="\n")
                w.writerow([atlas, "code", "target", "note"])
                for r in rel[atlas]:
                    w.writerow([r["BrainSite_A"][len(tid) + 1:], r["RelationCode"], r["BrainSite_B"], r["Comments"]])
    if not a.dry_run:
        with open(vpath, "w", encoding="utf-8") as f:
            json.dump(voc, f, indent=1, ensure_ascii=False)
            f.write("\n")
    print(f"left out {len(skipped)} anchor pairs (source or target not in CoCoMac):")
    for s in skipped:
        print("  ", s)


if __name__ == "__main__":
    main()
