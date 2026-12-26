"""Derive the tissue inside a cortical ribbon from the ribbon alone (no MRI, no tissue mask).

Tested on the Calabrese et al. PHT00 labels, whose white matter and deep structures are labelled: with the
defaults (envelope 4 mm, opening 0.45 mm, regrowth 1.2 mm), on a 0.3 or 0.45 mm grid, 85% of the ribbon's true
inner edge is found and 0.06% of its outer edge is wrongly called inner; the misses are mostly thin gyral white
matter cores. Smaller openings leak into sulci (12% of the outer edge called inner at 0.3 mm opening)."""
import numpy as np
from scipy import ndimage as ndi


def edt_close(m, r, sp):
    """morphological closing with a ball of radius r mm, via distance transforms"""
    dil = ndi.distance_transform_edt(~m, sampling=sp) <= r
    return ndi.distance_transform_edt(dil, sampling=sp) > r


def edt_open(m, r, sp):
    ero = ndi.distance_transform_edt(m, sampling=sp) > r
    return ndi.distance_transform_edt(~ero, sampling=sp) <= r


def inner_from_ribbon(C, sp, close_mm=4.0, open_mm=0.45, grow_mm=1.2, min_frac=0.0):
    """C: boolean ribbon. Returns (inner, envelope). inner = the thick non-cortex body enclosed by the ribbon:
    envelope = ribbon closed by close_mm and holes filled; within it the non-cortex voxels are opened by open_mm
    (removes sulcal sheets thinner than 2 x open_mm), the largest component is kept (open sulci of an in-vivo
    template survive the opening as separate components),
    then regrown by up to grow_mm inside the non-cortex region (thin gyral white matter cores)."""
    pad = int(np.ceil(close_mm / min(sp))) + 2
    Cp = np.pad(C, pad)
    E = ndi.binary_fill_holes(edt_close(Cp, close_mm, sp))[pad:-pad, pad:-pad, pad:-pad]
    N = E & ~C
    O = edt_open(N, open_mm, sp)
    lab, n = ndi.label(O)
    if n == 0:
        return O, E
    sizes = np.bincount(lab.ravel())[1:]
    # the white matter of a hemisphere is one connected body: keep the largest component. (Keeping every component
    # above min_frac of it let open sulci in, on in-vivo templates such as NMT; min_frac > 0 restores that.)
    keep = np.flatnonzero(sizes >= min_frac * sizes.max()) + 1 if min_frac > 0 else [int(np.argmax(sizes)) + 1]
    seed = np.isin(lab, keep)
    # geodesic growth inside N, at most grow_mm (one voxel layer per step)
    steps = max(1, int(round(grow_mm / min(sp))))
    st = ndi.generate_binary_structure(3, 1)
    inner = seed
    for _ in range(steps):
        inner = ndi.binary_dilation(inner, st) & N | inner
    return inner, E
