#!/usr/bin/env python3
"""The CHARM level-5 regions, with whether the fitted volume has them (atlases/CHARM_level5.csv).

    python tools/charm_level5.py . <...>/CHARM_SARM_in_NMTv2sym.nii.gz

The key table has 92 level-5 regions. Four of them, the hippocampal formation (CA fields, dentate gyrus,
subiculum/prosubiculum, presubiculum/parasubiculum), have no voxels in CHARM_SARM_in_NMTv2sym: there the
hippocampal formation is labelled by SARM (HGJetal21-HF). Counts of covered regions use the 88 that are in the
volume; a query by relations can still reach the other four (they are sites of JTSetal21).
"""
import csv
import os
import sys

import nibabel as nib
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_atlas_papers import key_table  # noqa: E402


def main():
    root, vol = sys.argv[1], sys.argv[2]
    regs = key_table(os.path.join(root, "atlases", "CHARM_key_table.csv"))
    v = np.asarray(nib.load(vol).dataobj).astype(np.int32)
    present = set(np.unique(v[(v > 0) & (v < 1000)]).tolist())
    l5 = {ab: r for ab, r in regs.items() if r["level"] <= 5 <= r["last"]}
    out = os.path.join(root, "atlases", "CHARM_level5.csv")
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["BrainSite", "name", "level4", "level6_regions", "in_volume", "note"])
        for ab, r in sorted(l5.items(), key=lambda kv: min(kv[1]["leaves"])):
            inv = bool(r["leaves"] & present)
            par = ab
            while par and regs[par]["last"] >= 5:
                par = regs[par]["parent"]
            w.writerow([f"JTSetal21-{ab}", r["name"], f"JTSetal21-{par}" if par else "",
                        len(r["leaves"]), "yes" if inv else "no",
                        "" if inv else "no voxels in CHARM_SARM_in_NMTv2sym: the hippocampal formation is SARM's there (HGJetal21-HF)"])
    print(f"{out}: {len(l5)} level-5 regions, {sum(1 for r in l5.values() if r['leaves'] & present)} in the volume")


if __name__ == "__main__":
    main()
