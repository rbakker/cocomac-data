#!/usr/bin/env python3
"""Place an injection at a point in NMT v2 sym and record it in its paper (Injections > Coordinates).

    python tools/place_injection.py . atlases/M132 FBDetal21 --animal M131LH --area 10 \\
        --part anterior --mm 1 --figure "Markov et al. 2014, Fig. 5P-Q" --placed-by "R. Bakker"
    python tools/place_injection.py . atlases/M132 FBDetal21 --case "FB/DY-10#1" \\
        --xyz -2.1 31.5 6.8 --figure "..." --placed-by "..."

The injection is found by --case (its Case, the name within the paper), or for the Kennedy
lab papers by --animal (animal + hemisphere, e.g. M131LH, as their Comments give them) and --area
(the injected M132 area).

--part DIRECTION --mm D   from the figure: the injection lies in the part of its area within D mm
                          of the area's extreme in DIRECTION (anterior, posterior, dorsal, ventral,
                          medial, lateral). The point is the deepest point of the area (furthest
                          from its border, so mid-cortex) within that part, on the left side.
--xyz X Y Z               the point itself (mm, RAS, NMT v2 sym), e.g. read off in the viewer
The area comes from the fitted M132 labels in atlases/M132 (M132_labels_in_NMTv2sym_left.nii.gz, from the
final fit to NMT v2 sym) with their lookup table M132_labels.txt.

--figure-file stores a screenshot of the figure in figures/<source paper>/ (as PNG):
case-<Case>_injection.png, with the injection's Case in the figure's paper (via SameAs when the
figure is from the other report of the same injection), else <sha256, 12 hex>.png; see tools/figures.py.

The point is added to the injection's Coordinates (x, y, z, space, hemisphere_placed L,
confidence, figure, figure_source, figure_page, figure_file, placed_by, date, and how it was
derived in Comments), replacing an earlier
one by the same person from the same figure. workbench/analysis/make_fbd21_markers.py then draws the injection
there instead of at its area's deepest point.
"""
import argparse
import datetime
import json
import os
import sys

import re

import numpy as np
import nibabel as nib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import canon  # noqa: E402
from spec import injection_id  # noqa: E402
from atlas_names import itksnap_labels, m132_names, m132_norm as norm, PREFIX  # noqa: E402

AXIS = {"anterior": (1, 1), "posterior": (1, -1), "dorsal": (2, 1), "ventral": (2, -1),
        "lateral": (0, -1), "medial": (0, 1)}          # RAS; left hemisphere: lateral = -x


def area_voxels(fit_dir, acr, root):
    vol = os.path.join(fit_dir, "M132_labels_in_NMTv2sym_left.nii.gz")
    img = nib.load(vol if os.path.exists(vol) else os.path.join(fit_dir, "M132_labels_in_NMT.nii.gz"))
    _, look = m132_names(os.path.join(root, "atlases", "M132_labels.json"))
    idx = None
    for i, name in itksnap_labels(os.path.join(fit_dir, "M132_labels.txt")).items():
        a = look.get(norm(name)) or look.get(norm(name.split(":")[0]))
        if a == acr:
            idx = i
    if idx is None:
        sys.exit(f"area {acr} not in {fit_dir}/M132_labels.txt")
    lab = np.asanyarray(img.dataobj)
    ijk = np.argwhere(lab == idx)
    xyz = nib.affines.apply_affine(img.affine, ijk)
    keep = xyz[:, 0] < 0                                   # left hemisphere
    if not keep.any():
        sys.exit(f"area {acr}: no voxels in the left hemisphere")
    return img, lab == idx, ijk[keep], xyz[keep]


def deepest(img, mask, ijk, xyz, sel):
    from scipy import ndimage as ndi
    depth = ndi.distance_transform_edt(mask, sampling=img.header.get_zooms()[:3])
    d = depth[tuple(ijk[sel].T)]
    best = xyz[sel][d >= d.max() - 1e-6]
    pick = best[np.argmin(((best - best.mean(0)) ** 2).sum(1))]     # ties: nearest their mean
    return pick, float(d.max())


def animal_of(inj):
    """M131LH from the Kennedy lab comment 'animal M131, left hemisphere'"""
    m = re.search(r"animal (\S+), (left|right) hemisphere", inj.get("Comments") or "")
    return m and m.group(1) + m.group(2)[0].upper() + "H"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("fit_dir")
    ap.add_argument("paper", help="TextID, e.g. FBDetal21")
    ap.add_argument("--case", help="the injection's Case, e.g. 'FB/DY-10#1'")
    ap.add_argument("--animal", help="Kennedy lab papers: animal + hemisphere, e.g. M131LH (with --area)")
    ap.add_argument("--area")
    ap.add_argument("--part", choices=sorted(AXIS))
    ap.add_argument("--mm", type=float, default=1.0)
    ap.add_argument("--xyz", type=float, nargs=3)
    ap.add_argument("--figure", required=True, help="e.g. 'Fig. 5P-Q'")
    ap.add_argument("--figure-source", help="TextID of the paper the figure is from (default: this paper)")
    ap.add_argument("--figure-page", help="e.g. 'p. 24'")
    ap.add_argument("--figure-file", help="a screenshot of the figure: copied into figures/ (as PNG) and linked")
    ap.add_argument("--placed-by", required=True)
    ap.add_argument("--confidence", type=float, default=0.8)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if (a.part is None) == (a.xyz is None):
        sys.exit("give either --part (with --mm) or --xyz")
    if (a.case is None) == (a.animal is None):
        sys.exit("give either --case or --animal (with --area)")

    path = os.path.join(a.root, "papers", f"{a.paper}.json")
    doc = json.load(open(path, encoding="utf-8"))
    hits = []
    for m in doc.get("Methods", []):
        for inj in m.get("Injections", []):
            if (a.case is not None and inj.get("Case") == a.case) or \
               (a.animal is not None and animal_of(inj) == a.animal and inj["BrainSite"] == PREFIX + (a.area or "")):
                hits.append(inj)
    if len(hits) != 1:
        sys.exit(f"{len(hits)} injections match; give --case, or --animal and --area")
    inj = hits[0]
    acr = inj["BrainSite"][len(PREFIX):]

    if a.xyz:
        point, how = np.array(a.xyz), "point given"
    else:
        img, mask, ijk, xyz = area_voxels(a.fit_dir, acr, a.root)
        ax, sign = AXIS[a.part]
        v = xyz[:, ax] * sign
        sel = v >= v.max() - a.mm
        point, depth = deepest(img, mask, ijk, xyz, sel)
        how = (f"deepest point of M132 area {acr} (warped, {os.path.basename(os.path.abspath(a.fit_dir))}) "
               f"within {a.mm:g} mm of its {a.part} extreme ({int(sel.sum())} voxels; {depth:.2f} mm from "
               f"the area's border)")
    coord = {"x": round(float(point[0]), 2), "y": round(float(point[1]), 2), "z": round(float(point[2]), 2),
             "space": "NMT_v2.0_sym", "hemisphere_placed": "L", "confidence": a.confidence,
             "figure": a.figure, "placed_by": a.placed_by, "date": datetime.date.today().isoformat(),
             "Comments": how}
    if a.figure_source and a.figure_source != a.paper:
        coord["figure_source"] = a.figure_source
    if a.figure_page:
        coord["figure_page"] = a.figure_page
    if a.figure_file:
        import figures
        source = a.figure_source or a.paper
        label = inj.get("Case")
        if source != a.paper:          # the same injection as the figure's own paper names it (SameAs)
            label = None
            sp = os.path.join(a.root, "papers", f"{source}.json")
            if os.path.exists(sp):                # the injection of the figure's paper that this one is, or that is this one
                for m in json.load(open(sp, encoding="utf-8")).get("Methods", []):
                    for other in m.get("Injections", []):
                        if other.get("Case") and (inj.get("SameAs") == injection_id(source, other["Case"])
                                                  or other.get("SameAs") == injection_id(a.paper, inj.get("Case") or "")):
                            label = other["Case"]
        coord["figure_file"] = figures.name(a.root, source, label, figures.as_png(open(a.figure_file, "rb").read()))
        if not a.dry_run:
            figures.store(a.root, source, label, a.figure_file)
        print(f"figure: figures/{coord['figure_file']}")
    old = inj.get("Coordinates", [])
    keep = [c for c in old if not (c.get("placed_by") == a.placed_by and c.get("figure") == a.figure)]
    inj["Coordinates"] = keep + [coord]
    print(f"injection {injection_id(a.paper, inj.get('Case') or '?')} ({acr}): ({coord['x']}, {coord['y']}, {coord['z']}) — {how}"
          + (f"; replaces {len(old) - len(keep)} earlier" if len(old) > len(keep) else ""))
    if not a.dry_run:
        canon.write(path, doc, a.root)
        print(f"written to {path}")


if __name__ == "__main__":
    main()
