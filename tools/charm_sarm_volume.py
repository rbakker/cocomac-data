#!/usr/bin/env python3
"""CHARM (cortex) and SARM (subcortex) of NMT v2 in one label volume, with an ITK-SNAP table and a
tractogram.observer region table.

    pip install antspyx nibabel numpy
    python tools/charm_sarm_volume.py <NMT_v2.0_sym or NMT_v2.0_asym folder> <out folder> \\
        [--hemi left|both] [--level 6]

Values: CHARM's index where CHARM has a label, else SARM's index + 1000; in the right hemisphere (RAS x >= 0)
the left value + 2000 (--hemi both, the default), or 0 (--hemi left). On NMT v2 sym the right hemisphere mirrors the
left; on NMT v2 asym both hemispheres are drawn separately and the split at x = 0 follows the template's midline.
CHARM and SARM come from the NMT folder (CHARM_in_*, SARM_in_*, on the grid of its *_SS template), their key
tables from the folder or atlases/. Writes CHARM_SARM_in_<space>[_left].nii.gz, CHARM_SARM_labels.txt (ITK-SNAP,
left values) and CHARM_SARM_regions.json (region table, both hemispheres with --hemi both).
fit_label_volume.py writes the same volume (level --compare-level, both hemispheres) next to each fit.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
from nmt_labels import charm_sarm, frames, itksnap, need, region_table, sided, world_x_less  # noqa: E402

ATLASES = os.path.join(HERE, "..", "atlases")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("nmt_dir", help="the NMT_v2.0_sym or NMT_v2.0_asym folder")
    ap.add_argument("out_dir")
    ap.add_argument("--hemi", choices=["left", "both"], default="both")
    ap.add_argument("--level", type=int, default=6, help="CHARM/SARM level, 1 (coarsest) to 6 (finest)")
    ap.add_argument("--space", help="name of the space in the file name (default: from the template, NMTv2sym or "
                                    "NMTv2asym)")
    ap.add_argument("--charm", help="CHARM in NMT (default: CHARM_in_*)")
    ap.add_argument("--sarm", help="SARM in NMT (default: SARM_in_*)")
    ap.add_argument("--charm-table", help="CHARM key table (default: in the NMT folder, else atlases/)")
    ap.add_argument("--sarm-table", help="SARM key table (default: in the NMT folder, else atlases/)")
    a = ap.parse_args()

    import ants
    tpl = need(a.nmt_dir, "*_SS.nii.gz", "NMT template")
    space = a.space or ("NMTv2asym" if "asym" in os.path.basename(tpl).lower() else "NMTv2sym")
    fix = ants.image_read(tpl)
    tab_path = {"CHARM": need(a.nmt_dir, "CHARM_key_table*.csv", "CHARM key table", a.charm_table,
                              os.path.join(ATLASES, "CHARM_key_table.csv")),
                "SARM": need(a.nmt_dir, "SARM_key_table*.csv", "SARM key table", a.sarm_table,
                             os.path.join(ATLASES, "SARM_key_table.csv"))}
    raw = {"CHARM": frames(need(a.nmt_dir, "CHARM_in_*.nii*", "CHARM", a.charm), fix),
           "SARM": frames(need(a.nmt_dir, "SARM_in_*.nii*", "SARM", a.sarm), fix)}
    L = world_x_less(fix, 0.0)
    comb, itk, crows = charm_sarm(raw, L, a.level, tab_path, a.hemi)
    os.makedirs(a.out_dir, exist_ok=True)
    vol = f"CHARM_SARM_in_{space}{'_left' if a.hemi == 'left' else ''}.nii.gz"
    ants.image_write(fix.new_image_like(comb.astype(np.float32)).clone("unsigned int"), os.path.join(a.out_dir, vol))
    itksnap(itk, os.path.join(a.out_dir, "CHARM_SARM_labels.txt"))
    json.dump(region_table("charm-sarm-regions", f"CHARM + SARM regions, level {a.level}", "charm-sarm",
                           sided(crows, a.hemi == "both")),
              open(os.path.join(a.out_dir, "CHARM_SARM_regions.json"), "w"), indent=1)
    print(f"{vol}: {len(itk)} labels (level {a.level}, {a.hemi}); CHARM_SARM_labels.txt, CHARM_SARM_regions.json")


if __name__ == "__main__":
    main()
