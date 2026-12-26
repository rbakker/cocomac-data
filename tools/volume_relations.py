#!/usr/bin/env python3
"""Relations between CHARM/SARM regions and the areas of other atlases, measured as overlap of their fitted label
volumes in NMT v2 sym (PDC_Relation V). Writes atlases/CHARM_volume_relations.csv and SARM_volume_relations.csv;
tools/make_atlas_papers.py --stated-only puts them in the CHARM and SARM documents.

    python tools/charm_sarm_volume.py <NMT_v2.0_sym folder> <out>
    python tools/volume_relations.py . --charm <out>/CHARM_SARM_in_NMTv2sym.nii.gz \\
        --pht00 atlases/CBCetal15/PHT00_labels_in_NMTv2sym_left.nii.gz \\
        --m132 atlases/M132/M132_labels_in_NMTv2sym_left.nii.gz --m132-lut atlases/M132/M132_labels.txt \\
        --fv91 atlases/FV91/FV91_labels_in_NMTv2sym_left.nii.gz --fv91-lut atlases/FV91/FV91_labels.txt

Sources: every CoCoMac site of PHT00 (its Calabrese et al. 2015 labels, atlases/PHT00_label_names.csv where the
names differ; a parent area is the union of its subdivisions), of the M132 map (MERetal14) and of FV91, except the
areas in atlases/volume_skip.csv; and every PHT00ctx group (PHT00-5: the union of its labels, atlases/
PHT00ctx_key_table.csv; volume_skip.csv does not apply, the group is measured as it is). Targets: the CHARM and SARM regions of every level of their key tables (a region
is the union of its level-6 regions), left hemisphere.

For a source area A and a region R: a = share of A's voxels inside R, r = share of R's voxels inside A; t = --min-share
(70%), the same for every code.
  I   a >= t and r >= t; or, for an area and a region of the same name (map prefix, "area_", case and punctuation
      aside: PHT00-46d and area_46d), a and r >= --min-namesake (60%)
  L   a >= t: A lies in R (R L A from the atlas side). Only the deepest such region is written: the hierarchy
      relations of JTSetal21/HGJetal21 lead from there to the larger regions.
  S   r >= t and a < t: R lies in A (R S A). Only the largest such regions are written (none whose parent qualifies).
No overlap relations: a smaller share is not written. Nor relations to regions above --min-level (default 4; a region
that recurs on several levels counts at its deepest).
Within one parcellation an area cannot lie in R (or be R) and contain a region outside R. Then only the most plausible
is kept, identity first, else the larger share (a for "lies in", r for "contains"); the others are left out and listed
in atlases/volume_relation_conflicts.csv. The percentages are in each relation's Comments.

The overlap is evidence of a kind of its own: the fits were driven by anchor pairs chosen by name (the registration
relations, PDC P, in the same documents), so for those pairs it confirms the fit rather than the correspondence; for
all other pairs it is what the registration made of them. A pair that the document already relates (registration or
curated relation, or a curated '-') is not written again.
"""
import argparse
import csv
import json
import os
import sys

import nibabel as nib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from atlas_names import (NO_COUNTERPART, SITE2LABELS, label_lookup, fv91_values, itksnap_labels,  # noqa: E402
                         m132_names, m132_norm, norm, volume_skip)
from make_atlas_papers import key_table  # noqa: E402

FIT = "the label-driven fits to NMT v2 sym (output_final, Dec 2026)"


def namekey(name):
    """area_46d, 46d, Area 46D -> 46d: names compared for the namesake rule"""
    n = name.lower()
    n = n[5:] if n.startswith("area_") else n
    return "".join(ch for ch in n if ch.isalnum())


def load(path, keep_left=False):
    v = np.asarray(nib.load(path).dataobj).astype(np.int32)
    if keep_left:
        v[v >= 2000] = 0
    return v


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--charm", required=True)
    ap.add_argument("--pht00", required=True)
    ap.add_argument("--m132", required=True)
    ap.add_argument("--m132-lut", required=True)
    ap.add_argument("--fv91", required=True)
    ap.add_argument("--fv91-lut", required=True)
    ap.add_argument("--min-namesake", type=float, default=0.6,
                    help="an area and a region of the same name are identical from this share both ways (default 60%%)")
    ap.add_argument("--min-share", type=float, default=0.7,
                    help="the share of an area (lies in), of a region (contains) or of both (identical); default 70%%")
    ap.add_argument("--min-level", type=int, default=4,
                    help="relate only to regions that reach this level of the key table or deeper (default 4: not the "
                         "lobes and other top groups of levels 1-3)")
    a = ap.parse_args()
    root, atl = a.root, os.path.join(a.root, "atlases")
    site_list = lambda tid: [s["BrainSite"] for s in json.load(open(os.path.join(root, "papers", f"{tid}.json"),  # noqa: E731
                                                                     encoding="utf-8"))["BrainMap"]["BrainSites"]]

    # sources: site -> (volume key, label values)
    vols = {"PHT00": load(a.pht00, keep_left=True), "M132": load(a.m132), "FV91": load(a.fv91)}
    src = {}
    i2a = {int(k): v for k, v in json.load(open(os.path.join(atl, "CBCetal15", "index2acr.json"))).items()}
    a2i, look, skip = {v: k for k, v in i2a.items()}, label_lookup(i2a), volume_skip("PHT00")
    for st in site_list("PHT00"):
        if st in NO_COUNTERPART:
            continue
        tail = st.split("-", 1)[1]
        labs = SITE2LABELS.get(st) or ([look[norm(tail)]] if look.get(norm(tail)) else [])
        if labs and not set(labs) & skip and all(x in a2i for x in labs):
            src[st] = ("PHT00", [a2i[x] for x in labs])
    _, mlook = m132_names(os.path.join(atl, "M132_labels.json"))
    m_idx = {}
    for idx, name in itksnap_labels(a.m132_lut).items():
        acr = mlook.get(m132_norm(name)) or mlook.get(m132_norm(name.split(":")[0]))
        if acr and idx:
            m_idx[acr.lower()] = idx
    for st in site_list("MERetal14"):
        if st.split("-", 1)[1].lower() in m_idx:
            src[st] = ("M132", [m_idx[st.split("-", 1)[1].lower()]])
    fskip = volume_skip("FV91")
    f_idx = fv91_values(a.fv91_lut)
    for st in site_list("FV91"):
        n = st.split("-", 1)[1]
        if n in f_idx and n not in fskip:
            src[st] = ("FV91", [f_idx[n]])
    kt = os.path.join(atl, "PHT00ctx_key_table.csv")      # PHT00-5: each group is the union of its Paxinos labels
    if os.path.exists(kt):
        grp = {}
        for r in csv.DictReader(open(kt, encoding="utf-8")):
            grp.setdefault(r["level5"], []).append(int(r["label_index"]))
        for st, labs in grp.items():
            src[st] = ("PHT00", labs)

    # targets
    Q = load(a.charm)
    out, conflicts = {}, []
    for atlas, tid, off in (("CHARM", "JTSetal21", 0), ("SARM", "HGJetal21", 1000)):
        regs = key_table(os.path.join(atl, f"{atlas}_key_table.csv"))
        allc = np.bincount(Q.ravel())
        cnt = lambda c, ab: int(sum(c[x + off] for x in regs[ab]["leaves"] if x + off < len(c)))  # noqa: E731
        rsize = {ab: cnt(allc, ab) for ab in regs}
        rows = []
        for st, (key, labs) in sorted(src.items()):
            sm = np.isin(vols[key], labs)
            n = int(sm.sum())
            if not n:
                continue
            c = np.bincount(Q[sm], minlength=len(allc))
            hit = {}
            for ab in regs:
                if rsize[ab]:
                    both = cnt(c, ab)
                    if both:
                        hit[ab] = (both / n, both / rsize[ab])
            hit = {ab: x for ab, x in hit.items() if regs[ab]["last"] >= a.min_level}     # not the top levels
            t = a.min_share

            def under(x, top):                                     # x is top or lies within it
                while x:
                    if x == top:
                        return True
                    x = regs[x]["parent"]
                return False
            cand = []
            same = [ab for ab, (fa, fr) in hit.items()                # a namesake region: identical from a lower share
                    if namekey(ab) == namekey(st.split("-", 1)[1]) and fa >= a.min_namesake and fr >= a.min_namesake]
            inside = [ab for ab, (fa, fr) in hit.items() if fa >= t]
            if same:
                ab = same[0]
                fa, fr = hit[ab]
                cand.append((ab, "I", st, fa, fr))
            elif inside:                                           # the deepest region holding the area
                ab = max(inside, key=lambda x: (regs[x]["last"], -rsize[x]))
                fa, fr = hit[ab]
                cand.append((ab, "I" if fr >= t else "L", st, fa, fr))   # codes from the atlas side: R L A = A in R
            for ab, (fa, fr) in hit.items():                       # the largest regions lying in the area
                par = regs[ab]["parent"]
                if fr >= t and fa < t and not (par in hit and hit[par][1] >= t and hit[par][0] < t) \
                        and not (same and ab == same[0]):
                    cand.append((ab, "S", st, fa, fr))
            # within one parcellation: "A in R" (or A = R) excludes "A contains R'" for an R' outside R
            outer = [c for c in cand if c[1] in "IL"]
            if outer:
                o = outer[0]
                clash = [c for c in cand if c[1] == "S" and not under(c[0], o[0])]
                if clash:
                    best = max(clash, key=lambda c: c[4])
                    keep_outer = o[1] == "I" or o[3] >= best[4]       # identity first, else the larger share
                    lost = clash if keep_outer else [o]
                    for c in lost:
                        conflicts.append((atlas, st, c, o if not keep_outer else None,
                                          [k for k in ([o] if keep_outer else clash)]))
                    cand = [c for c in cand if c not in lost]
            rows += cand
        out[atlas] = rows
        path = os.path.join(atl, f"{atlas}_volume_relations.csv")
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow([atlas, "code", "target", "share_of_target_in_region", "share_of_region_in_target", "note"])
            for ab, code, st, fa, fr in sorted(rows, key=lambda r: (r[2], r[0])):
                w.writerow([ab, code, st, f"{fa:.2f}", f"{fr:.2f}",
                            f"Overlap in NMT v2 sym after {FIT}: {fa:.0%} of {st} lies in {atlas} {ab}, "
                            f"which is {fr:.0%} covered by it."])
        print(f"{path}: {len(rows)} relations "
              f"({', '.join(f'{c} {sum(1 for r in rows if r[1] == c)}' for c in 'ILS')}) from {len(src)} source areas")

    path = os.path.join(atl, "volume_relation_conflicts.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["atlas", "area", "left_out", "share_of_area_in_region", "share_of_region_in_area", "kept_instead"])
        word = {"I": "identical to", "L": "lies in", "S": "contains"}
        for atlas, st, c, _, kept in sorted(conflicts, key=lambda x: (x[1], x[2][0])):
            w.writerow([atlas, st, f"{word[c[1]]} {c[0]}", f"{c[3]:.2f}", f"{c[4]:.2f}",
                        "; ".join(f"{word[k[1]]} {k[0]} ({k[3]:.0%} of the area, {k[4]:.0%} of the region)" for k in kept)])
    print(f"{path}: {len(conflicts)} relations left out for a conflict")

if __name__ == "__main__":
    main()
