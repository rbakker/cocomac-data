#!/usr/bin/env python3
"""An atlas's label volume into NMT v2 sym (left hemisphere) by matching labels, with anchor pairs to CHARM/SARM.
Used for PHT00 (Calabrese et al. 2015, CBCetal15: whole hemisphere, with its own MRI), M132 (Markov et al. 2014: its
label volume, cortex only) and FV91 (Felleman and Van Essen 1991: its Yerkes19 version, cortex only). The fits are in
atlases/CBCetal15, atlases/M132 and atlases/FV91, each with its anchor pairs and qc.json (the settings of the run).

    pip install antspyx nibabel numpy scipy        (and ffmpeg with libvpx-vp9 for the zips)
    python tools/fit_label_volume.py <source labels> <NMT_v2.0_sym folder> <out folder> --tag TAG \\
        --names <label names> --pairs <anchor pairs> [options]

  source   the atlas's label volume, by one of two routes:
           volume    its own label volume (PHT00: civm_rhesus_v1_labels.nii.gz, M132: MERetal14.nii.gz), placed
                     by an affine, then refined by SyN. --src-midline X keeps the source's left half (RAS x < X) when
                     it has both hemispheres.
           Yerkes19  an atlas drawn on the Yerkes19 surface (Donahue et al. 2016) as its 0.5 mm ribbon volume
                     (R.FV91.vol.nii.gz), with --init-warp YRK_to_NMTv2.0-sym_CompositeWarp.nii.gz: pushed through
                     that warp and mirrored to the left; the SyN refines from there (no affine).
           --names: an index2acr.json with acr2full.json, rgb2acr.json and acr2parent.json beside it (PHT00:
           civm_index2acr.json, next to the source; the hierarchy goes into the region table), a Scalable Brain Atlas table (atlases/M132_labels.json) or
           an ITK-SNAP table (Yerkes19's FV91_itksnap.txt; a suffix _TAG is dropped from the names). Labels named
           MEDIAL_WALL, UNK and the like are dropped.
  extent   cortex only (default): every label is cortex. Whole hemisphere: --cortex-labels lists the values that
           are cortex (PHT00: 77,84-239); the other labels are brain, and a brain channel is added. With --edges
           both edges of the ribbon are matched: the tissue inside the ribbon comes from NMT's segmentation
           (whole hemisphere: tissue without CSF; the source's LV label is CSF) or, cortex only, from the ribbon's
           shape on both sides (--target-inner ribbon; ribbon_inner.py, enclosed.py; --mask gives a brain mask on
           the source's grid instead; --contacts restores the outer edge where sulcal banks touch,
           sulcal_contacts.py).
  target   NMT v2 sym, left hemisphere: its cortical GM mask, its brain mask, and CHARM (cortex) and SARM
           (subcortex), each area at the deepest level that has it.
  anchors  --pairs: [CHARM] and [SARM] sections, lines SOURCE=TARGET with unions by +. --check-every N holds every
           N-th pair out and only scores it. An anchor is used only if its volume ratio NMT/source is within
           --max-ratio of the cortex's ratio (--ratio-ref).
  affine   (volume route) from the source's MRI against the NMT template (--src-mri, Mattes mutual information;
           the default when it is given), from the masks (tissue and cortex), or from the coded anchor maps.
  SyN      capped signed distance maps (--pull mm) of the brain or tissue (whole hemisphere), the cortex, the inner
           edge (--edges) and each anchor (together --anchor-weight); with --mri-weight also the source's MRI
           against the NMT template (Yerkes19 route: CC, radius 2 voxels; volume route: Mattes).

Outputs (out folder, all in NMT v2.0 sym): TAG_labels_in_NMTv2sym_left.nii.gz (the fitted left hemisphere, the
source's values), TAG_labels_in_NMTv2sym_both.nii.gz (mirrored, right = left + 2000), TAG_labels.txt (ITK-SNAP),
the transforms (TAG_to_nmt_*), anchors_*.nii.gz, anchors.json, qc.json (the settings; Dice and centre distance per
pair, anchors and held out; far_apart; cortex (and brain) Dice; for every source area the CHARM areas it lands on),
CHARM_SARM_in_NMTv2sym.nii.gz (charm_sarm_volume.py, level --compare-level), TAG_in_NMTv2sym.zip for
tractogram.observer with region tables (primary key acr + hemi), and with --save-channels channels_in_NMTv2sym.zip.
This script replaces register_m132_labels.py (M132, FV91) and register_civm_labels.py (PHT00). It fixes the ANTs seed
and samples every voxel in the affine, so runs repeat; the PHT00 fit of Dec 2026 ran without either.
"""
import argparse
import collections as C
import glob
import json
import os
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE]
from nmt_labels import (RIGHT, charm_sarm, colour, frames, itksnap, key_names, key_table, label_rows,  # noqa: E402
                        load_names, need, read_pairs, region_table, sided, world_x_less, write_zip)

ATLASES = os.path.join(HERE, "..", "atlases")
NOT_CORTEX = {"MedialWall", "MEDIAL_WALL", "MEDIAL.WALL", "UNK"}   # Yerkes19: medial wall (no cortex), unassigned
CSF_LABELS = {"LV"}                                                # whole hemisphere: the source's ventricles


def value_set(text):
    """'77,84-239' -> {77, 84, ..., 239}"""
    out = set()
    for part in text.split(","):
        lo, _, hi = part.strip().partition("-")
        out |= set(range(int(lo), int(hi or lo) + 1))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", help="the source label volume (civm_rhesus_v1_labels.nii.gz, MERetal14.nii.gz, "
                                   "R.FV91.vol.nii.gz, ...)")
    ap.add_argument("nmt_dir", help="the NMT_v2.0_sym folder")
    ap.add_argument("out_dir")
    ap.add_argument("--tag", required=True,
                    help="the source atlas's name (PHT00, M132, FV91): the prefix of the output files and the suffix "
                         "of its Yerkes19 label names")
    ap.add_argument("--names", required=True,
                    help="label names: an index2acr.json with its sibling tables (civm_index2acr.json), a Scalable Brain Atlas table "
                         "(atlases/M132_labels.json) or an ITK-SNAP table (FV91_itksnap.txt)")
    ap.add_argument("--pairs", required=True, help="the anchor pairs, e.g. atlases/M132/m132_anchor_pairs.txt")
    ap.add_argument("--cortex-labels",
                    help="whole hemisphere: the source values that are cortex, e.g. 77,84-239 (PHT00); without it "
                         "every label is cortex")
    ap.add_argument("--src-midline", type=float,
                    help="keep the source's half with RAS x below this (mm; PHT00: -0.075)")
    ap.add_argument("--mask", help="cortex only, with --edges: a brain mask on the grid of the source labels")
    ap.add_argument("--check-every", type=int, default=0, help="hold every N-th pair out of the fit (0: none)")
    ap.add_argument("--max-ratio", type=float, default=1.33)
    ap.add_argument("--ratio-ref", choices=["cortex", "compartment"], default="cortex",
                    help="whole hemisphere: the reference volume ratio for the size filter: the cortex's for all "
                         "pairs (default), or the cortex's for CHARM and the whole brain's for SARM")
    ap.add_argument("--res", type=float, default=0.5)
    ap.add_argument("--channel", choices=["distance", "smooth"], default="distance")
    ap.add_argument("--pull", type=float, default=2.0)
    ap.add_argument("--anchor-weight", type=float, default=3.0)
    ap.add_argument("--syn-step", type=float, default=0.2)
    ap.add_argument("--flow-sigma", type=float, default=3.0)
    ap.add_argument("--edges", action="store_true",
                    help="match both edges of the ribbon: tissue without CSF for the first channel (outer edge) and "
                         "an extra channel for the inner edge")
    ap.add_argument("--contacts", choices=["areas", "ridge", "none"], default="areas",
                    help="cortex only, with --edges: restore the outer edge where sulcal banks touch (closed sulci; "
                         "sulcal_contacts.py, on a 0.25 mm grid): 'areas' = a ridge in the distance to the white "
                         "matter with different areas on both sides within 0.75 mm (92%% correct, restores about a third "
                         "of the missing outer edge); 'ridge' = any such ridge (restores almost all, 77%% correct); "
                         "'none' = keep sulci closed")
    ap.add_argument("--enclosed", type=float, default=0.8,
                    help="cortex only, with --edges: keep only the inner fill that the ribbon encloses: at least this "
                         "share of 26 rays reaches cortex within 6 mm (enclosed.py); same rule on both sides. 0 = off")
    ap.add_argument("--target-inner", choices=["ribbon", "segmentation"],
                    help="with --edges, NMT's tissue inside the ribbon: from its segmentation (tissue without CSF; the "
                         "default for a whole hemisphere) or derived from its cortical mask like the source's (the "
                         "default for cortex only)")
    ap.add_argument("--affine", choices=["mri", "masks", "codes"],
                    help="volume route: what the affine is computed from: the source's MRI against the NMT template "
                         "(default with --src-mri), the tissue and cortex masks (default otherwise), or the coded maps")
    ap.add_argument("--init-warp",
                    help="Yerkes19 route: start from this source-to-NMT transform instead of an affine "
                         "(YRK_to_NMTv2.0-sym_CompositeWarp.nii.gz). The source is pushed through it first (and "
                         "mirrored to the left if it lands on the right); the SyN then refines from there")
    ap.add_argument("--src-mri", help="the source's MRI: PHT00 civm_rhesus_v1_b0.nii.gz (volume route: for the affine "
                                      "and, warped, for checking), Yerkes19 MacaqueYerkes19_T1w_0.5mm_brain.nii.gz")
    ap.add_argument("--mri-weight", type=float,
                    help="weight of an MRI channel in the SyN against the first channel's 1 (default: 1 on the "
                         "Yerkes19 route with --src-mri, otherwise 0 = none)")
    ap.add_argument("--seed", type=int, default=1, help="ANTs random seed (ANTS_RANDOM_SEED); the affine samples every "
                                                        "voxel, so runs repeat")
    ap.add_argument("--save-channels", action="store_true",
                    help="also write what drives the fit (parts, first channel, anchors; warped and not) in "
                         "channels_in_NMTv2sym.zip")
    ap.add_argument("--compare-level", type=int, default=6, help="CHARM/SARM level of the comparison volume")
    ap.add_argument("--seg", help="NMT segmentation (default: *_segmentation.nii*)")
    ap.add_argument("--cortex", help="NMT cortical GM mask (default: *GM_cortical_mask*)")
    ap.add_argument("--brainmask", help="NMT brain mask (default: *brainmask*)")
    ap.add_argument("--charm", help="CHARM in NMT (default: CHARM_in_*)")
    ap.add_argument("--sarm", help="SARM in NMT (default: SARM_in_*)")
    ap.add_argument("--charm-table", help="CHARM key table with all levels (default: in the NMT folder, else atlases/)")
    ap.add_argument("--sarm-table", help="SARM key table with all levels (default: in the NMT folder, else atlases/)")
    ap.add_argument("--pairs-only", action="store_true", help="resolve the pair names and stop (no images needed)")
    ap.add_argument("--maps-only", action="store_true", help="write the anchor maps, don't register")
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()

    brain = a.cortex_labels is not None                   # whole hemisphere (PHT00) or cortex only
    CORTEX = value_set(a.cortex_labels) if brain else None
    if a.init_warp and brain:
        sys.exit("--init-warp is for cortex-only atlases (the Yerkes19 route)")
    if a.mri_weight is None:
        a.mri_weight = 1.0 if a.init_warp and a.src_mri else 0.0
    if a.mri_weight > 0 and not a.src_mri:
        sys.exit("--mri-weight needs --src-mri")
    os.makedirs(a.out_dir, exist_ok=True)
    out = lambda f: os.path.join(a.out_dir, f)  # noqa: E731
    names, parents, fulls = load_names(a.names, a.tag)
    by_acr = {acr: idx for idx, (acr, _, _) in names.items()}
    tab_path = {"CHARM": need(a.nmt_dir, "CHARM_key_table*.csv", "CHARM key table", a.charm_table,
                              os.path.join(ATLASES, "CHARM_key_table.csv")),
                "SARM": need(a.nmt_dir, "SARM_key_table*.csv", "SARM key table", a.sarm_table,
                             os.path.join(ATLASES, "SARM_key_table.csv"))}
    tabs = {k: key_table(v) for k, v in tab_path.items()}
    pairs = read_pairs(a.pairs, a.check_every)
    bad = []
    for sec, cs, ts, _ in pairs:
        bad += [f"{a.tag} {c}" for c in cs if c not in by_acr]
        bad += [f"{sec} {t}" for t in ts if t not in tabs[sec] and "area_" + t not in tabs[sec]]
    print(f"{len(pairs)} pairs ({sum(p[3] for p in pairs)} held out for the check); unresolved names: {bad or 'none'}")
    if a.pairs_only:
        return
    if bad:
        sys.exit("fix the pair names first")

    os.environ["ANTS_RANDOM_SEED"] = str(a.seed)     # ANTs reads its seed from here
    import ants
    from scipy import ndimage as ndi

    # --- source
    src_full = ants.image_read(a.source)
    fix = ants.image_read(need(a.nmt_dir, "*_SS.nii.gz", "NMT template"))
    L = world_x_less(fix, 0.0)

    def half(img):                                   # the source's left half, with --src-midline
        return img if a.src_midline is None else img.new_image_like(img.numpy() * world_x_less(img, a.src_midline))
    src_full = half(src_full)
    drop = [i for i, (acr, _, _) in names.items() if acr in NOT_CORTEX]
    if drop:
        v = src_full.numpy()
        if np.isin(np.rint(v).astype(np.int32), drop).any():
            v[np.isin(np.rint(v).astype(np.int32), drop)] = 0
            src_full = src_full.new_image_like(v)
            print(f"not cortex, set to 0: {[names[i][0] for i in drop]}")
    t1_src = None
    if a.init_warp:
        if not np.array_equal(L[::-1], ~L):
            sys.exit("--init-warp needs the symmetric NMT grid (it mirrors the source to the left)")
        pre = ants.apply_transforms(fix, src_full, [a.init_warp], interpolator="genericLabel").numpy()
        flip = (pre[~L] > 0).sum() > (pre[L] > 0).sum()
        if flip:
            pre = pre[::-1]
        src_full = fix.new_image_like(pre.astype(np.float32))
        ants.image_write(src_full.clone("unsigned int"), out("source_after_init_warp_NMTv2sym.nii.gz"))
        print(f"source pushed through {os.path.basename(a.init_warp)}{', mirrored to the left' if flip else ''}")
        if a.src_mri:
            t1 = ants.apply_transforms(fix, ants.image_read(a.src_mri), [a.init_warp], interpolator="linear").numpy()
            t1_src = fix.new_image_like((t1[::-1] if flip else t1).astype(np.float32))
    src = ants.resample_image(src_full, (a.res,) * 3, use_voxels=False, interp_type=1)
    S = np.rint(src.numpy()).astype(np.int32)
    inner_src = contacts_src = None
    if not brain:
        mask_r = None
        if a.mask:
            mk = ants.image_read(a.mask)
            if mk.shape != src_full.shape or not np.allclose(mk.origin, src_full.origin) or \
                    not np.allclose(mk.spacing, src_full.spacing):
                sys.exit("the mask is not on the grid of the labels: use a label volume and brain mask on the same grid")
            mask_r = ants.resample_image_to_target(mk, src, interp_type="nearestNeighbor").numpy() > 0
        from ribbon_inner import inner_from_ribbon
        if a.edges and mask_r is None:
            inner_src = inner_from_ribbon(S > 0, tuple(src.spacing))[0]
            if a.enclosed > 0:
                from enclosed import enclosed_fill
                n0 = inner_src.sum()
                inner_src = enclosed_fill(S > 0, inner_src, tuple(src.spacing), a.enclosed)[0]
                print(f"{a.tag} inner fill: kept the enclosed {100 * inner_src.sum() / max(n0, 1):.0f}%")
        elif mask_r is not None:
            inner_src = mask_r & (S == 0)
        if a.edges and a.contacts != "none":
            from sulcal_contacts import sulcal_contacts
            fine = ants.resample_image(src_full, (0.25,) * 3, use_voxels=False, interp_type=1)
            Lf = np.rint(fine.numpy()).astype(np.int32)
            hit = sulcal_contacts(Lf, inner_from_ribbon(Lf > 0, (0.25,) * 3)[0], (0.25,) * 3, 0.5, 0.5,
                                  need_label_change=(a.contacts == "areas"), reach=3)[0]
            hit_r = ants.resample_image_to_target(fine.new_image_like(hit.astype(np.float32)), src, interp_type="linear")
            contacts_src = (hit_r.numpy() >= 0.5) & (S > 0)        # keeps about the volume found at 0.25 mm
            print(f"closed sulci: outer edge restored where banks touch ({a.contacts}): {hit.sum() * 0.25 ** 3:.0f} mm3 "
                  f"at 0.25 mm, {contacts_src.sum() * a.res ** 3:.0f} mm3 on the {a.res} mm grid")
    print(f"{a.tag}: {src_full.shape} at {tuple(round(s, 3) for s in src_full.spacing)} mm -> {src.shape} at {a.res} mm, "
          f"{len(np.unique(S)) - 1} labels ({'whole hemisphere' if brain else 'cortex only'})")

    # --- target
    rs = lambda p: ants.resample_image_to_target(ants.image_read(p), fix, interp_type="nearestNeighbor")  # noqa: E731
    Cx = (rs(need(a.nmt_dir, "*GM_cortical_mask*", "NMT cortex mask", a.cortex)).numpy() > 0) & L
    Br = (rs(need(a.nmt_dir, "*brainmask*", "NMT brain mask", a.brainmask)).numpy() > 0) & L
    raw = {"CHARM": frames(need(a.nmt_dir, "CHARM_in_*.nii*", "CHARM", a.charm), fix),
           "SARM": frames(need(a.nmt_dir, "SARM_in_*.nii*", "SARM", a.sarm), fix)}
    levels = {k: [f * L for f in v] for k, v in raw.items()}
    Tissue_t = Br
    target_inner = a.target_inner or ("segmentation" if brain else "ribbon")
    if a.edges and target_inner == "ribbon":
        from ribbon_inner import inner_from_ribbon
        inner_t = inner_from_ribbon(Cx, tuple(fix.spacing))[0]
        if a.enclosed > 0:
            from enclosed import enclosed_fill
            n0 = inner_t.sum()
            inner_t = enclosed_fill(Cx, inner_t, tuple(fix.spacing), a.enclosed)[0]
            print(f"NMT inner fill: kept the enclosed {100 * inner_t.sum() / max(n0, 1):.0f}%")
        Tissue_t = Cx | inner_t
        print("tissue inside the ribbon derived from the ribbon on both sides (envelope 4 mm, opening 0.45 mm)")
    elif a.edges:
        # NMT segmentation: the class with the lowest mean template intensity inside the brain is CSF
        Sg = rs(need(a.nmt_dir, "*_segmentation.nii*", "NMT segmentation", a.seg)).numpy().astype(np.int32)
        T1 = fix.numpy()
        info = {c: float(T1[(Sg == c) & Br].mean()) for c in sorted(set(np.unique(Sg[Br]).tolist()) - {0})}
        csf = min(info, key=info.get)
        print(f"NMT segmentation: mean template intensity per class {info} -> CSF = class {csf}")
        Tissue_t = Br & (Sg != csf)

    def target_area(sec, name):
        v = tabs[sec].get(name) or tabs[sec].get("area_" + name)
        for F in reversed(levels[sec]):
            if (F == v).any():
                return F == v
        return None

    # combined CHARM + SARM for comparison (both hemispheres; SARM + 1000, right + 2000)
    comb, citk, crows = charm_sarm(raw, L, a.compare_level, tab_path)
    ants.image_write(fix.new_image_like(comb.astype(np.float32)).clone("unsigned int"),
                     out("CHARM_SARM_in_NMTv2sym.nii.gz"))
    itksnap(citk, out("CHARM_SARM_labels.txt"))
    ch = raw["CHARM"][min(a.compare_level, len(raw["CHARM"])) - 1].astype(np.int32) * L
    cnames = key_names(tab_path["CHARM"])

    # --- coded maps: 0 outside, 1 brain (whole hemisphere) or tissue inside the ribbon (--edges), 2 cortex, 3.. anchors
    vs, vt = float(a.res ** 3), float(np.prod(fix.spacing))
    if brain:
        cort_s = np.isin(S, list(CORTEX))
        ratio = {"CHARM": Cx.sum() * vt / max(cort_s.sum() * vs, 1e-9),
                 "SARM": Br.sum() * vt / max((S > 0).sum() * vs, 1e-9)}
        print(f"volume ratio NMT/source: cortex {ratio['CHARM']:.2f}, brain {ratio['SARM']:.2f}; size filter relative "
              f"to {'the cortex for all pairs' if a.ratio_ref == 'cortex' else 'cortex (CHARM) and brain (SARM)'}")
        if a.ratio_ref == "cortex":
            ratio["SARM"] = ratio["CHARM"]
        src_map = np.where(S > 0, 1, 0).astype(np.uint16)
        src_map[cort_s] = 2
        tgt_map = np.where(Br, 1, 0).astype(np.uint16)
        tgt_map[Cx] = 2
        rows = [(1, "brain", "#808080"), (2, "cortex", "#b4b4b4")]
    else:
        r = Cx.sum() * vt / max((S > 0).sum() * vs, 1e-9)
        ratio = {"CHARM": r, "SARM": r}
        print(f"cortex volume ratio NMT/source: {r:.2f} ({r ** (1 / 3):.2f} per axis: taken up by the affine)")
        src_map = np.where(S > 0, 2, 0).astype(np.uint16)
        if inner_src is not None:
            src_map[inner_src] = 1
        tgt_map = np.where(Tissue_t, 1, 0).astype(np.uint16)
        tgt_map[Cx] = 2
        rows = [(1, "tissue inside the ribbon", "#808080"), (2, "cortex", "#b4b4b4")]
    report, used, checks = {}, [], []
    for sec, cs, ts, held in pairs:
        name = f"{'+'.join(cs)} = {sec} {'+'.join(ts)}"
        msrc = np.isin(S, [by_acr[c] for c in cs])
        area = np.zeros(L.shape, bool)
        for t in ts:
            got = target_area(sec, t)
            if got is not None:
                area |= got
        if not msrc.any() or not area.any():
            print(f"  {name}: no voxels on {a.tag if not msrc.any() else sec} side, skipped")
            continue
        v_s, v_t = float(msrc.sum() * vs), float(area.sum() * vt)
        rel = v_t / max(v_s, 1e-9) / ratio[sec]
        ok = 1 / a.max_ratio <= rel <= a.max_ratio
        report[name] = {"section": sec, "held_out": held, "source_mm3": round(v_s, 1), "NMT_mm3": round(v_t, 1),
                        "ratio_relative": round(rel, 2), "used": bool(ok and not held)}
        pair = (name, sec, cs, ts)
        if held:
            checks.append(pair)
            continue
        if not ok:
            continue
        code = len(rows) + 1
        report[name]["code"] = code
        src_map[msrc] = code
        tgt_map[area] = code
        used.append(pair)
        rows.append((code, name, colour(code - 3)))
    print(f"anchors used: {len(used)} ({sum(p[1] == 'SARM' for p in used)} SARM, {sum(p[1] == 'CHARM' for p in used)} "
          f"CHARM); held out: {len(checks)}; left out by size: "
          f"{[k for k, r in report.items() if not r['used'] and not r['held_out']]}")

    src_img = src.new_image_like(src_map.astype(np.float32))
    tgt_img = fix.new_image_like(tgt_map.astype(np.float32))
    ants.image_write(src_img.clone("unsigned int"), out(f"anchors_{a.tag}.nii.gz"))
    ants.image_write(tgt_img.clone("unsigned int"), out("anchors_NMTv2sym.nii.gz"))
    itksnap(rows, out("anchors.txt"))
    itksnap([(i, f"{acr}: {n}", c) for i, (acr, n, c) in sorted(names.items())], out(f"{a.tag}_labels.txt"))
    json.dump(report, open(out("anchors.json"), "w"), indent=2)
    if a.maps_only:
        print(f"wrote the anchor maps in {a.out_dir}")
        return

    # --- registration at --res mm
    r3 = (a.res,) * 3
    tgt_r = ants.resample_image(tgt_img, r3, use_voxels=False, interp_type=1)
    src_r = src_img
    T, Sm = np.rint(tgt_r.numpy()).astype(np.int32), np.rint(src_r.numpy()).astype(np.int32)
    sm = lambda im: ants.smooth_image(im, a.pull / 2, sigma_in_physical_coordinates=True)  # noqa: E731
    near = lambda m: ants.resample_image_to_target(fix.new_image_like(m.astype(np.float32)), tgt_r,  # noqa: E731
                                                   interp_type="nearestNeighbor").numpy() > 0.5
    rs_t = lambda im, interp="linear": ants.resample_image_to_target(im, tgt_r, interp_type=interp)  # noqa: E731
    prefix = out(f"{a.tag}_to_nmt_")
    for old in glob.glob(prefix + "*"):
        os.remove(old)
    cx_t = near(Cx)
    if brain:
        cx_s = cort_s                                     # S is on the same --res grid as src_r
        if a.edges:                                       # tissue without CSF (source: all labels but the ventricles)
            tis_t = near(Tissue_t)
            tis_s = (S > 0) & ~np.isin(S, [by_acr[c] for c in CSF_LABELS if c in by_acr])
        else:
            tis_t, tis_s = T > 0, Sm > 0
    else:
        cx_s = (S > 0) if contacts_src is None else (S > 0) & ~contacts_src   # (~False on a bool is -1: keep bool)
        tis_t = near(Tissue_t)
        tis_s = cx_s | (inner_src if inner_src is not None else False)
    has_inner = inner_src is not None
    mode = a.affine or ("mri" if a.src_mri and not a.init_warp else "masks")
    q = a.quick
    if a.init_warp:
        # the source already sits where --init-warp put it: the SyN starts from an explicit identity
        # (antspy would otherwise start from a centre-of-mass shift)
        tx = ants.create_ants_transform(transform_type="AffineTransform", dimension=3)
        affine = prefix + "identity.mat"
        ants.write_transform(tx, affine)
        same = cx_t.shape == cx_s.shape
        print("no affine: the SyN starts where --init-warp left the source"
              + (f" (cortex Dice after it {2 * (cx_t & cx_s).sum() / max(cx_t.sum() + cx_s.sum(), 1):.3f})"
                 if same else ""))
    else:
        metric = "meansquares"
        if mode == "mri":
            if not a.src_mri:
                sys.exit("--affine mri needs --src-mri")
            b0 = half(ants.image_read(a.src_mri))
            b0 = ants.resample_image_to_target(ants.resample_image(b0, r3, use_voxels=False, interp_type=0), src_r)
            mov = b0.new_image_like(b0.numpy() * (S > 0))                       # labelled tissue only
            fxd = rs_t(fix.new_image_like(fix.numpy() * Tissue_t))             # NMT, left hemisphere tissue
            metric = "mattes"
        elif mode == "masks" and brain:
            fxd = sm(rs_t(fix.new_image_like((Tissue_t.astype(np.float32) + Cx)), "nearestNeighbor"))
            mov = sm(src_r.new_image_like(((S > 0).astype(np.float32) + cort_s)))
        elif mode == "masks":
            fxd = sm(tgt_r.new_image_like((cx_t.astype(np.float32) + (tis_t if has_inner else 0))))
            mov = sm(src_r.new_image_like((cx_s.astype(np.float32) + (tis_s if has_inner else 0))))
        else:
            fxd, mov = sm(tgt_r), sm(src_r)
        print(f"affine from {mode} ({metric})")
        init = ants.affine_initializer(fxd, mov, search_factor=15, radian_fraction=0.2, use_principal_axis=False,
                                       local_search_iterations=10, txfn=prefix + "init.mat")
        aff = ants.registration(fxd, mov, "Affine", initial_transform=init, aff_metric=metric,
                                aff_iterations=(200, 100, 50) if q else (1000, 500, 250, 100),
                                aff_shrink_factors=(4, 2, 1) if q else (8, 4, 2, 1),
                                aff_smoothing_sigmas=(2, 1, 0) if q else (3, 2, 1, 0),
                                aff_random_sampling_rate=1.0,
                                outprefix=prefix + "affine_", verbose=False)
        affine = aff["fwdtransforms"][0]
        print("affine done")
    # how good is the starting point? (an affine that leaves the source too large forces the SyN to compress)
    ca = ants.apply_transforms(tgt_r, src_r.new_image_like(cx_s.astype(np.float32)), [affine],
                               interpolator="nearestNeighbor").numpy() > 0.5
    after_affine = {"cortex_dice": round(float(2 * (ca & cx_t).sum() / max(ca.sum() + cx_t.sum(), 1)), 3),
                    "cortex_volume_ratio_source_to_NMT": round(float(ca.sum() / max(cx_t.sum(), 1)), 3)}
    print(f"start of the SyN: {after_affine}")
    if abs(after_affine["cortex_volume_ratio_source_to_NMT"] - 1) > 0.1:
        print("WARNING: after the affine the source cortex differs more than 10% in volume from NMT's; the SyN will "
              "have to compress or stretch. Try another --seed, or --affine codes")

    def channel(img, inside):
        if a.channel == "smooth":
            return ants.smooth_image(img.new_image_like(inside.astype(np.float32)), a.pull / 2,
                                     sigma_in_physical_coordinates=True)
        sp = img.spacing
        d = ndi.distance_transform_edt(inside, sampling=sp) - ndi.distance_transform_edt(~inside, sampling=sp)
        return img.new_image_like((np.clip(d, -a.pull, a.pull) / a.pull).astype(np.float32))

    codes = [r[0] for r in rows[2:]]
    w = a.anchor_weight / max(len(codes), 1)
    if brain:
        f0, m0 = channel(tgt_r, tis_t), channel(src_r, tis_s)                 # brain (with --edges: no CSF)
        extras = [["meansquares", channel(tgt_r, cx_t), channel(src_r, cx_s), 1.0, 1]]
        what = "brain + cortex"
        if a.edges:
            extras.append(["meansquares", channel(tgt_r, tis_t & ~cx_t), channel(src_r, tis_s & ~cx_s), 1.0, 1])
            what = "tissue + cortex + inner edge"
    elif a.edges:
        f0, m0 = channel(tgt_r, tis_t), channel(src_r, tis_s)                 # outer edge (tissue, no CSF)
        extras = [["meansquares", channel(tgt_r, cx_t), channel(src_r, cx_s), 1.0, 1],
                  ["meansquares", channel(tgt_r, tis_t & ~cx_t), channel(src_r, tis_s & ~cx_s), 1.0, 1]]
        what = "tissue + cortex + inner edge"
    else:
        f0, m0 = channel(tgt_r, cx_t), channel(src_r, cx_s)                   # the whole cortex
        extras, what = [], "cortex"
    extras += [["meansquares", channel(tgt_r, T == c), channel(src_r, Sm == c), w, 1] for c in codes]
    if a.mri_weight > 0 and t1_src is not None:
        # Yerkes19 route: both images only inside NMT's (left) brain mask, widened by 1 mm: whatever the source T1
        # has outside the brain (skull, other hemisphere) plays no part
        Lr = ndi.binary_dilation(near(Br), iterations=max(1, int(round(1.0 / a.res))))

        def norm(img):
            v = ants.resample_image_to_target(img, tgt_r, interp_type="linear").numpy() * Lr
            hi = np.percentile(v[v > 0], 99) if (v > 0).any() else 1.0
            return tgt_r.new_image_like(np.clip(v / hi, 0, 1).astype(np.float32))
        extras.append(["CC", norm(fix), norm(t1_src), a.mri_weight, 2])
        what += f" + MRI (CC, weight {a.mri_weight})"
    elif a.mri_weight > 0:
        # volume route: NMT template (left hemisphere, brain) against the source MRI (labelled voxels), at --res
        b0 = half(ants.image_read(a.src_mri))
        b0_r = ants.resample_image_to_target(ants.resample_image(b0, r3, use_voxels=False, interp_type=0), src_r)
        b0_r = b0_r.new_image_like(b0_r.numpy() * (Sm > 0))
        nmt_r = ants.resample_image_to_target(fix.new_image_like(fix.numpy() * Br), tgt_r)
        extras.append(["mattes", nmt_r, b0_r, a.mri_weight, 32])
        what += f" + MRI (Mattes, weight {a.mri_weight})"
    print(f"SyN: {what} + {len(codes)} anchor channels ({a.channel}, pull {a.pull} mm, anchors together weight "
          f"{a.anchor_weight})")
    if a.save_channels:
        inner_t = (tis_t if (a.edges or brain) else near(Br)) & ~cx_t
        inner_s = tis_s & ~cx_s
        ants.image_write(tgt_r.new_image_like(np.where(cx_t, 2, np.where(inner_t, 1, 0)).astype(np.float32))
                         .clone("unsigned int"), out("parts_NMTv2sym.nii.gz"))
        ants.image_write(src_r.new_image_like(np.where(cx_s, 2, np.where(inner_s, 1, 0)).astype(np.float32))
                         .clone("unsigned int"), out(f"parts_{a.tag}.nii.gz"))
        ants.image_write(f0, out("dist_first_NMTv2sym.nii.gz"))
        ants.image_write(m0, out(f"dist_first_{a.tag}.nii.gz"))
    ants.registration(f0, m0, "SyNOnly", initial_transform=affine, syn_metric="meansquares",
                      multivariate_extras=extras or None, grad_step=a.syn_step, flow_sigma=a.flow_sigma, total_sigma=0,
                      reg_iterations=(40, 20, 0) if q else (100, 70, 30), outprefix=prefix + "syn_", verbose=False)
    warp, iwarp = prefix + "syn_1Warp.nii.gz", prefix + "syn_1InverseWarp.nii.gz"
    fwd, inv = [warp, affine], [affine, iwarp]
    W = np.rint(ants.apply_transforms(fix, src_full, fwd, interpolator="genericLabel").numpy()).astype(np.int32)
    W[~L] = 0
    ants.image_write(fix.new_image_like(W.astype(np.float32)).clone("unsigned int"),
                     out(f"{a.tag}_labels_in_NMTv2sym_left.nii.gz"))
    print("registration done")
    both = None
    if np.array_equal(L[::-1], ~L) or np.array_equal(L[::-1][1:], ~L[:-1]):      # NMT grid symmetric about x = 0
        both = W + np.where(W[::-1] > 0, W[::-1] + RIGHT, 0) * (W == 0)
        ants.image_write(fix.new_image_like(both.astype(np.float32)).clone("unsigned int"),
                         out(f"{a.tag}_labels_in_NMTv2sym_both.nii.gz"))
    if a.save_channels:
        for nm in ("parts", "anchors"):
            mv = ants.image_read(out(f"{nm}_{a.tag}.nii.gz"))
            wv = ants.apply_transforms(tgt_r if nm == "parts" else fix, mv, fwd, interpolator="genericLabel")
            ants.image_write(wv.clone("unsigned int"), out(f"{nm}_{a.tag}_in_NMTv2sym.nii.gz"))
    mri_out = None
    if a.src_mri and not a.init_warp:                  # volume route: the source MRI warped, for checking
        wb = ants.apply_transforms(fix, half(ants.image_read(a.src_mri)), fwd, interpolator="linear")
        mri_out = f"{a.tag}_mri_in_NMTv2sym.nii.gz"
        ants.image_write(wb.new_image_like(wb.numpy() * L), out(mri_out))
        print(f"wrote {mri_out} (left hemisphere)")

    # --- QC
    dice = lambda x, y: round(float(2 * (x & y).sum() / max(x.sum() + y.sum(), 1)), 3)  # noqa: E731
    per = {}
    for name, sec, cs, ts in used + checks:
        area = np.zeros(L.shape, bool)
        for t in ts:
            got = target_area(sec, t)
            if got is not None:
                area |= got
        wm = np.isin(W, [by_acr[c] for c in cs])
        dist = None
        if wm.any() and area.any():
            dist = round(float(np.linalg.norm(np.subtract(ndi.center_of_mass(wm), ndi.center_of_mass(area))
                                              * np.array(fix.spacing))), 1)
        per[name] = {"kind": "check" if (name, sec, cs, ts) in checks else "anchor", "dice": dice(wm, area),
                     "centroid_distance_mm": dist}
    # where every source area lands on CHARM (level --compare-level), for review of unpaired areas
    lands = {}
    for idx, (acr, _, _) in sorted(names.items(), key=lambda kv: kv[1][0]):
        m = W == idx
        if m.any():
            cnt = C.Counter(ch[m].tolist())
            lands[acr] = {(cnames.get(k, (str(k),))[0] if k else "-"): round(v / m.sum(), 2)
                          for k, v in cnt.most_common(3)}
    ck = [v["dice"] for v in per.values() if v["kind"] == "check"]
    qc = {"settings": vars(a), "after_affine": after_affine}
    if brain:
        qc["dice_brain_vs_NMT_brainmask"] = dice(W > 0, Br)
    qc.update({
        "dice_cortex_vs_NMT_cortex_mask": dice(np.isin(W, list(CORTEX)) if brain else W > 0, Cx),
        "median_dice_anchors": round(float(np.median([v["dice"] for v in per.values() if v["kind"] == "anchor"])), 3),
        "median_dice_held_out": round(float(np.median(ck)), 3) if ck else None,
        "far_apart": {k: v["centroid_distance_mm"] for k, v in per.items()
                      if v["centroid_distance_mm"] is not None and v["centroid_distance_mm"] > 2 * a.pull},
        "dice_per_pair": per, "lands_on_CHARM": lands, "areas_after_warp": int(len(np.unique(W)) - 1),
        "transforms": [os.path.basename(t) for t in fwd],
        "inverse_transforms": [os.path.basename(t) for t in inv],
        "inverse_whichtoinvert": [True, False],
        "note": ("the transforms start from source_after_init_warp_NMTv2sym.nii.gz (the source after --init-warp "
                 "and the mirroring)") if a.init_warp else None})
    json.dump(qc, open(out("qc.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in qc.items() if k not in ("settings", "dice_per_pair", "far_apart",
                                                               "lands_on_CHARM")}, indent=1))
    far = sorted(qc["far_apart"].items(), key=lambda kv: -kv[1])
    if far:
        print(f"pairs whose centres are more than 2 x --pull ({2 * a.pull:g} mm) apart after the fit (anchors cannot "
              f"reach them; often a definition difference):")
        for k, d in far:
            print(f"  {d:5.1f} mm  {per[k]['kind']:6s}  {k}")

    # --- zips
    from nifti_to_webm import export_to_webm
    lrows = label_rows(set(np.unique(W).tolist()) - {0}, names, parents, fulls)
    lab = f"{a.tag}_labels_in_NMTv2sym_both.nii.gz" if both is not None else f"{a.tag}_labels_in_NMTv2sym_left.nii.gz"
    t = a.tag.lower()
    with tempfile.TemporaryDirectory() as d:
        webm, nmt_nii = os.path.join(d, "NMT_v2.0_sym_SS.webm"), os.path.join(d, "nmt.nii.gz")
        ants.image_write(fix, nmt_nii)
        export_to_webm(nmt_nii, webm)
        base = [{"name": "nmt", "path": "NMT_v2.0_sym_SS.webm", "role": "anat", "title": "NMT v2 sym"},
                {"name": "nmt-sidecar", "path": "NMT_v2.0_sym_SS.webm.json", "role": "sidecar"}]
        bfiles = [(webm, "NMT_v2.0_sym_SS.webm"), (webm + ".json", "NMT_v2.0_sym_SS.webm.json")]
        if mri_out:
            mw = os.path.join(d, f"{a.tag}_mri_in_NMTv2sym.webm")
            export_to_webm(out(mri_out), mw)
            base += [{"name": "mri", "path": os.path.basename(mw), "role": "anat", "visible": False,
                      "title": f"{a.tag} source MRI, warped, left hemisphere"},
                     {"name": "mri-sidecar", "path": os.path.basename(mw) + ".json", "role": "sidecar"}]
            bfiles += [(mw, os.path.basename(mw)), (mw + ".json", os.path.basename(mw) + ".json")]
        arow = [(c, f"A{c}", n, "", col) for c, n, col in rows]
        write_zip(out(f"{a.tag}_in_NMTv2sym.zip"),
                  {"name": f"{t}-in-nmtv2sym", "title": f"{a.tag} in NMT v2 sym (label fit"
                            + (", from the Yerkes19 version)" if a.init_warp else ")"),
                   "space": "NMT_v2.0_sym",
                   "resources": base + [
                       {"name": t, "path": lab, "role": "label", "title": f"{a.tag} (warped)"},
                       region_table(f"{t}-regions", f"{a.tag} regions", t, sided(lrows, both is not None)),
                       {"name": "charm-sarm", "path": "CHARM_SARM_in_NMTv2sym.nii.gz", "role": "label",
                        "title": f"CHARM + SARM, level {a.compare_level}", "visible": False},
                       region_table("charm-sarm-regions", f"CHARM + SARM regions, level {a.compare_level}",
                                    "charm-sarm", sided(crows)),
                       {"name": "anchors", "path": "anchors_NMTv2sym.nii.gz", "role": "label",
                        "title": "anchors (target)", "visible": False},
                       region_table("anchor-regions", "anchors (target)", "anchors", sided(arow, False))],
                   "view": {"bounds": lab, "from": "left"}},
                  bfiles + [(out(lab), lab), (out("CHARM_SARM_in_NMTv2sym.nii.gz"), "CHARM_SARM_in_NMTv2sym.nii.gz"),
                            (out("anchors_NMTv2sym.nii.gz"), "anchors_NMTv2sym.nii.gz")])
        print(f"wrote {out(f'{a.tag}_in_NMTv2sym.zip')}")
        if a.save_channels:
            first = "tissue" if (a.edges or brain) else "cortex"
            prow = [(1, "inner", "tissue inside the ribbon", "", "#e0e0a0"), (2, "ctx", "cortical ribbon", "", "#d04040")]
            res, files = list(base), list(bfiles)
            for nm, path, title, rr in [("parts-nmt", "parts_NMTv2sym.nii.gz", "parts, NMT (target)", prow),
                                        ("parts-source", f"parts_{a.tag}_in_NMTv2sym.nii.gz", f"parts, {a.tag} warped",
                                         prow),
                                        ("anchors-nmt", "anchors_NMTv2sym.nii.gz", "anchors, NMT (target)", arow),
                                        ("anchors-source", f"anchors_{a.tag}_in_NMTv2sym.nii.gz",
                                         f"anchors, {a.tag} warped", arow)]:
                res += [{"name": nm, "path": path, "role": "label", "title": title},
                        region_table(nm + "-regions", title, nm, sided(rr, False))]
                files.append((out(path), path))
            res.append({"name": "dist-first", "path": "dist_first_NMTv2sym.nii.gz", "role": "anat", "visible": False,
                        "title": f"signed distance of the first channel ({first}, NMT), -1 outside .. 1 inside"})
            files.append((out("dist_first_NMTv2sym.nii.gz"), "dist_first_NMTv2sym.nii.gz"))
            write_zip(out("channels_in_NMTv2sym.zip"),
                      {"name": f"{t}-fit-channels", "title": f"What drives the {a.tag} fit: parts and anchors, NMT vs "
                       f"warped {a.tag}", "space": "NMT_v2.0_sym", "resources": res,
                       "view": {"bounds": "parts_NMTv2sym.nii.gz", "from": "left"}}, files)
            print(f"wrote {out('channels_in_NMTv2sym.zip')}")


if __name__ == "__main__":
    main()
