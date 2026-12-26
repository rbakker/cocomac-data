#!/usr/bin/env python3
"""PHT00ctx label volumes in NMT v2 sym, both hemispheres, cortex only:
  PHT00ctx_level6_in_NMTv2sym.nii.gz   the cortical Calabrese et al. 2015 labels (values = label index)
  PHT00ctx_level5_in_NMTv2sym.nii.gz   their level-5 groups (values = level5_index of atlases/PHT00ctx_key_table.csv)
from the left-hemisphere fit (atlases/CBCetal15/PHT00_labels_in_NMTv2sym_left.nii.gz), mirrored: NMT v2 sym is
symmetric. As in CHARM_SARM_in_NMTv2sym, a right-hemisphere voxel has the left value + 2000. The cortical labels and
their groups come from atlases/PHT00ctx_key_table.csv (tools/make_pht00ctx.py).

    python tools/pht00ctx_volumes.py [atlases/CBCetal15/PHT00_labels_in_NMTv2sym_left.nii.gz [atlases/PHT00ctx]]
"""
import csv
import os
import sys

import nibabel as nib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ATLASES = os.path.join(HERE, "..", "atlases")
KEY = os.path.join(ATLASES, "PHT00ctx_key_table.csv")


def main():
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ATLASES, "CBCetal15", "PHT00_labels_in_NMTv2sym_left.nii.gz")
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ATLASES, "PHT00ctx")
    img = nib.load(src)
    v = np.asarray(img.dataobj).astype(np.int32)
    rows = list(csv.DictReader(open(KEY, encoding="utf-8")))
    to5 = np.zeros(max(int(r["label_index"]) for r in rows) + 1 + 1000, np.int32)
    keep = np.zeros_like(to5, dtype=bool)
    for r in rows:
        to5[int(r["label_index"])] = int(r["level5_index"])
        keep[int(r["label_index"])] = True
    v[(v >= len(keep)) | ~keep[np.clip(v, 0, len(keep) - 1)]] = 0         # cortex only, left hemisphere
    right = v[::-1]                                                       # mirror into the right hemisphere
    l6 = np.where(v > 0, v, np.where(right > 0, right + 2000, 0))
    l5 = np.where(v > 0, to5[v], np.where(right > 0, to5[right] + 2000, 0))
    for name, data in (("level6", l6), ("level5", l5)):
        o = nib.Nifti1Image(data.astype(np.int16), img.affine, img.header)
        o.set_data_dtype(np.int16)
        p = os.path.join(out, f"PHT00ctx_{name}_in_NMTv2sym.nii.gz")
        nib.save(o, p)
        print(p, len(np.unique(data)) - 1, "labels")


if __name__ == "__main__":
    main()
