"""Keep only the part of an inner fill that the cortical ribbon encloses.

A fill voxel counts as enclosed when most rays (26 directions) leaving it reach ribbon before leaving the
filled shape. Where the ribbon has no cortex (e.g. a medial temporal surface without labels, or the opening
toward the unlabelled subcortex), the fill is bounded only by the envelope closing; those voxels see the
background in several directions and are dropped."""
import numpy as np


def enclosed_fraction(ribbon, fill, sp, reach_mm=6.0):
    dirs = [(i, j, k) for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1) if (i, j, k) != (0, 0, 0)]
    hits = np.zeros(fill.shape, np.uint8)
    bg = ~(ribbon | fill)
    for d in dirs:
        step = float(np.linalg.norm(np.array(d) * np.array(sp)))
        n = int(np.ceil(reach_mm / step))
        undecided = fill.copy()
        hit = np.zeros(fill.shape, bool)
        for s in range(1, n + 1):
            sh = tuple(slice(max(0, -c * s), fill.shape[a] - max(0, c * s)) for a, c in enumerate(d))
            src = tuple(slice(max(0, c * s), fill.shape[a] - max(0, -c * s)) for a, c in enumerate(d))
            r = np.zeros(fill.shape, bool); b = np.ones(fill.shape, bool)
            r[sh] = ribbon[src]; b[sh] = bg[src]
            hit |= undecided & r
            undecided &= ~(r | b)
            if not undecided.any():
                break
        hits += hit
    return hits / len(dirs)


def enclosed_fill(ribbon, fill, sp, keep=0.8, reach_mm=6.0):
    f = enclosed_fraction(ribbon, fill, sp, reach_mm)
    return fill & (f >= keep), f
