"""Find the outer edge of the cortical ribbon where sulcal banks touch (closed sulci), from the labels alone.

Where two banks touch, the ribbon's distance to the white matter (the derived inner part) has a ridge: it rises
from one bank's white matter towards the contact and falls again into the other bank. On an open bank it rises
all the way to the pial surface, without a ridge inside the ribbon. A contact voxel is taken to be one where,
along at least one axis, the distance drops by at least `drop` voxels on both sides and the two neighbours on
that axis belong to different areas (banks of a sulcus usually carry different areas); it must also lie at least
`min_frac` x the typical ribbon thickness from the white matter."""
import numpy as np
from scipy import ndimage as ndi


def sulcal_contacts(labels, inner, sp, drop=0.5, min_frac=0.5, need_label_change=True, reach=1):
    C = labels > 0
    d = ndi.distance_transform_edt(~inner, sampling=sp)                 # mm to the white matter
    d[~C] = 0
    st = ndi.generate_binary_structure(3, 1)
    outer_edge = C & ndi.binary_dilation(~C & ~inner, st)              # free outer edge
    T = float(np.median(d[outer_edge])) if outer_edge.any() else float(np.median(d[C]))
    hit = np.zeros(C.shape, bool)
    for ax in range(3):
        step = sp[ax]
        dp, dm = np.roll(d, -1, ax), np.roll(d, 1, ax)
        lp, lm = np.roll(labels, -1, ax), np.roll(labels, 1, ax)
        ridge = (d - dp >= drop * step) & (d - dm >= drop * step - 1e-6) | \
                (d - dp >= drop * step - 1e-6) & (d - dm >= drop * step)
        # a ridge can also sit between two voxels: v and its + neighbour both high, both outer neighbours lower
        dpp = np.roll(d, -2, ax)
        pair = (np.abs(d - dp) < 0.5 * step) & (d - dm >= drop * step) & (dp - dpp >= drop * step)
        if need_label_change:
            # different areas on the two sides, looking up to `reach` voxels away along the axis (the area border
            # between touching banks need not sit exactly on the ridge)
            diff1 = np.zeros(C.shape, bool)
            for k1 in range(1, reach + 1):
                for k2 in range(1, reach + 1):
                    a_, b_ = np.roll(labels, -k1, ax), np.roll(labels, k2, ax)
                    diff1 |= (a_ != b_) & (a_ > 0) & (b_ > 0)
            diff2 = diff1 | np.roll(diff1, -1, ax)
        else:
            diff1, diff2 = (lp > 0) & (lm > 0), (lp > 0)
        hit |= ridge & diff1 | pair & diff2 | np.roll(pair & diff2, 1, ax)
    del lm
    hit &= C & (d >= min_frac * T)
    return hit, T
