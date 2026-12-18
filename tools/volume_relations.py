#!/usr/bin/env python3
"""Relations between CHARM/SARM regions and the areas of other atlases, measured as overlap of their fitted label
volumes in NMT v2 sym (PDC_Relation V). Writes atlases/CHARM_volume_relations.csv and SARM_volume_relations.csv;
tools/make_atlas_papers.py --stated-only puts them in the CHARM and SARM documents.

    python tools/volume_relations.py . --charm <fit>/CHARM_SARM_in_NMTv2sym.nii.gz \\
        --pht00 <fit>/PHT00_labels_in_NMTv2sym_left.nii.gz \\
        --m132 <fit>/M132_labels_in_NMTv2sym_left.nii.gz --m132-lut <fit>/M132_labels.txt \\
        --fv91 <fit>/FV91_final_in_NMTv2sym_left.nii.gz --fv91-lut <fit>/FV91_itksnap.txt

Sources: every CoCoMac site of PHT00 (its Calabrese et al. 2015 labels, atlases/PHT00_label_names.csv where the
names differ; a parent area is the union of its subdivisions), of the M132 map (MERetal14) and of FV91, except the
areas in atlases/volume_skip.csv. Targets: the CHARM and SARM regions of every level of their key tables (a region
is the union of its level-6 regions), left hemisphere.

For a source area A and a region R: a = share of A's voxels inside R, r = share of R's voxels inside A.
  I   a >= 70% and r >= 70%
  S   a >= 50%: A lies (mostly) in R; R L A from the atlas side. Only the deepest such region is written: the
      hierarchy relations of JTSetal21/HGJetal21 lead from there to the larger regions.
  L   r >= 50% and a < 50%: R lies (mostly) in A; R S A. Only the largest such regions are written (none whose
      parent qualifies too).
Smaller overlaps are not written. The percentages are in each relation's Comments.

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
from atlas_names import (NO_COUNTERPART, SITE2CIVM, civm_lookup, itksnap_labels, m132_names,  # noqa: E402
                         m132_norm, norm, volume_skip)
from make_atlas_papers import key_table  # noqa: E402

FIT = "the label-driven fits to NMT v2 sym (output_final, Dec 2026)"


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
    ap.add_argument("--min-inside", type=float, default=0.5)
    ap.add_argument("--min-identical", type=float, default=0.7)
    a = ap.parse_args()
    root, atl = a.root, os.path.join(a.root, "atlases")
    site_list = lambda tid: [s["BrainSite"] for s in json.load(open(os.path.join(root, "papers", f"{tid}.json"),  # noqa: E731
                                                                     encoding="utf-8"))["BrainMap"]["BrainSites"]]

    # sources: site -> (volume key, label values)
    vols = {"PHT00": load(a.pht00, keep_left=True), "M132": load(a.m132), "FV91": load(a.fv91)}
    src = {}
    i2a = {int(k): v for k, v in json.load(open(os.path.join(atl, "CBCetal15", "index2acr.json"))).items()}
    a2i, look, skip = {v: k for k, v in i2a.items()}, civm_lookup(i2a), volume_skip("PHT00")
    for st in site_list("PHT00"):
        if st in NO_COUNTERPART:
            continue
        tail = st.split("-", 1)[1]
        labs = SITE2CIVM.get(st) or ([look[norm(tail)]] if look.get(norm(tail)) else [])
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
    f_idx = {v[:-5]: k for k, v in itksnap_labels(a.fv91_lut).items() if v.endswith("_FV91")}
    for st in site_list("FV91"):
        n = st.split("-", 1)[1]
        if n in f_idx and n not in fskip:
            src[st] = ("FV91", [f_idx[n]])

    # targets
    Q = load(a.charm)
    out = {}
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
            inside = [ab for ab, (fa, fr) in hit.items() if fa >= a.min_inside]
            if inside:                                             # the deepest region holding most of the area
                ab = max(inside, key=lambda x: (regs[x]["last"], -rsize[x]))
                fa, fr = hit[ab]
                code = "I" if fa >= a.min_identical and fr >= a.min_identical else "L"   # from the atlas side
                rows.append((ab, code, st, fa, fr))
            for ab, (fa, fr) in hit.items():                       # regions lying (mostly) in the area
                par = regs[ab]["parent"]
                if fr >= a.min_inside and fa < a.min_inside and not (par in hit and hit[par][1] >= a.min_inside
                                                                     and hit[par][0] < a.min_inside):
                    rows.append((ab, "S", st, fa, fr))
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


if __name__ == "__main__":
    main()
