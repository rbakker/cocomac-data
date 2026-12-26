"""Shared helpers for label volumes in NMT v2: finding the NMT files, the CHARM/SARM key tables, the combined
CHARM + SARM volume, label-name tables of the fitted atlases, anchor pairs, ITK-SNAP tables and
tractogram.observer packages. Used by fit_label_volume.py and charm_sarm_volume.py."""
import glob
import json
import os
import re
import sys
import tempfile
import zipfile

import numpy as np
import nibabel as nib

RIGHT = 2000          # label value offset of the right hemisphere (one row per region and side)
SARM_OFFSET = 1000    # SARM values in the combined CHARM + SARM volume
PALETTE = ["#e6194b", "#3cb44b", "#ffe119", "#4363d8", "#f58231", "#911eb4", "#46f0f0", "#f032e6",
           "#bcf60c", "#fabebe", "#008080", "#e6beff", "#9a6324", "#fffac8", "#800000", "#aaffc3",
           "#808000", "#ffd8b1", "#000075", "#469990"]
KEY_RX = re.compile(r"(\d+): ([^,]*?) \(([^(),]+)\)(?=,|\s*$)")   # names may contain brackets: area_7a_(Opt/PG)
# label spellings of the M132 and Yerkes19 tables -> CoCoMac spelling
ALIASES = {"29/30": "29-30", "7a": "7A", "7b": "7B", "9/46d": "9-46d", "9/46v": "9-46v", "CORE": "Core",
           "Pro.St.": "ProSt", "TEa/ma": "TEam-a", "TEa/mp": "TEam-p", "TH/TF": "TH-TF", "INSULA": "INS",
           # spellings in the M132_labels.txt of the T2-grid volume (make_m132_zip.py)
           "8I": "8l", "STPI": "STPi", "TEa-ma": "TEam-a", "TEa-mp": "TEam-p",
           # spellings of the Yerkes19 version (M132_itksnap.txt, after the _M132 suffix is dropped)
           "9_46d": "9-46d", "9_46v": "9-46v", "29_30": "29-30", "Ento": "ENTO", "Ins": "INS", "Peri": "PERI",
           "S2": "SII", "TEMPORAL-POLE": "POLE", "Sub": "SUB", "Opro": "OPRO", "Pir": "PIR", "Pro. St.": "ProSt",
           "TEa_m-a": "TEam-a", "TEa_m-p": "TEam-p"}


def colour(k):
    if k < len(PALETTE):
        return PALETTE[k]
    import colorsys
    r, g, b = colorsys.hsv_to_rgb((k * 0.618034) % 1, 0.75 if k % 2 else 0.55, 0.95 if k % 3 else 0.75)
    return "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))


def search(d, pattern):
    for dd in (d, os.path.dirname(os.path.abspath(d))):
        hits = glob.glob(os.path.join(dd, "**", pattern), recursive=True)
        if hits:
            return sorted(hits, key=lambda h: (len(os.path.basename(h)), h))
    return []


def need(d, pattern, what, given=None, fallback=None):
    """A file given as an option, else the first match of pattern in folder d (or the folder above it), else
    the fallback."""
    if given:
        return given
    hits = search(d, pattern) or ([fallback] if fallback and os.path.exists(fallback) else [])
    if not hits:
        sys.exit(f"no {what} ({pattern}) in {d} or the folder above it")
    print(f"{what}: {hits[0]}")
    return hits[0]


# --- CHARM and SARM key tables

def key_table(path):
    """abbreviation -> index, from a CHARM/SARM key table (first occurrence)."""
    out = {}
    for line in open(path, encoding="utf-8"):
        for m in KEY_RX.finditer(line.rstrip("\n")):
            out.setdefault(m.group(3), int(m.group(1)))
    return out


def key_names(path):
    """index -> (abbreviation, full name), from a CHARM/SARM key table."""
    out = {}
    for line in open(path, encoding="utf-8"):
        for m in KEY_RX.finditer(line.rstrip("\n")):
            out.setdefault(int(m.group(1)), (m.group(3), m.group(2).replace("_", " ")))
    return out


def key_hierarchy(path, level):
    """CHARM/SARM key table -> {abbreviation: (index, full name, parent abbreviation)} for levels 1..level;
    the index is the one used in the level-`level` volume (None for groups above it)."""
    nodes = {}
    for line in open(path, encoding="utf-8"):
        chain = [(int(m.group(1)), m.group(3), m.group(2).replace("_", " ")) for m in KEY_RX.finditer(line.rstrip("\n"))]
        if len(chain) < 2:
            continue
        chain = chain[:level]
        parent = ""
        for k, (idx, ab, full) in enumerate(chain):
            if k and ab == chain[k - 1][1]:
                continue                          # the same structure repeated at a deeper level
            nodes.setdefault(ab, [None, full, parent])
            parent = ab
        idx, ab, full = chain[-1]
        nodes[ab][0] = idx
    return nodes


def frames(path, like):
    """The levels of a CHARM/SARM volume (NMT's files hold all six as frames), resampled to the image `like`."""
    import ants
    img = nib.load(path)
    data = np.asanyarray(img.dataobj)
    if data.ndim == 5:
        data = data[:, :, :, 0, :]
    if data.ndim == 3:
        data = data[..., None]
    out = []
    with tempfile.TemporaryDirectory() as d:
        for k in range(data.shape[3]):
            p = os.path.join(d, f"f{k}.nii.gz")
            nib.save(nib.Nifti1Image(data[..., k].astype(np.int32), img.affine), p)
            out.append(ants.resample_image_to_target(ants.image_read(p), like, interp_type="nearestNeighbor").numpy())
    return out


def world_x_less(img, x0):
    """Boolean array: voxels of the ANTs image with RAS x < x0, without building all coordinates."""
    D = np.array(img.direction) * np.array(img.spacing)           # ITK: LPS, columns = axes
    o = np.array(img.origin)
    x = -o[0]                                                     # RAS x = -LPS x
    parts = []
    for ax, n in enumerate(img.shape):
        shape = [1, 1, 1]
        shape[ax] = n
        parts.append((-D[0, ax] * np.arange(n)).reshape(shape))
    return (x + parts[0] + parts[1] + parts[2]) < x0


def charm_sarm(raw, L, level, tab_path, hemi="both"):
    """The combined CHARM + SARM volume at `level`: CHARM's index where CHARM has a label, else SARM's index +
    SARM_OFFSET; the right hemisphere (not L) + RIGHT, or 0 with hemi="left". raw = {"CHARM": frames, "SARM":
    frames}. Returns (volume, ITK-SNAP rows (value, "SECTION abbreviation: full name", colour), region-table rows
    (value or None, acr, full name, parent, colour) for the left hemisphere, with the CHARM/SARM groups above)."""
    lv = {k: v[min(level, len(v)) - 1].astype(np.int32) for k, v in raw.items()}
    comb = np.where(lv["CHARM"] > 0, lv["CHARM"], np.where(lv["SARM"] > 0, lv["SARM"] + SARM_OFFSET, 0))
    comb = np.where(L, comb, np.where(comb > 0, comb + RIGHT, 0) if hemi == "both" else 0)
    present = {v - RIGHT if v >= RIGHT else v for v in set(np.unique(comb).tolist()) - {0}}
    names = {k: key_names(v) for k, v in tab_path.items()}
    itk = []
    for v in sorted(present):
        sec, idx = ("SARM", v - SARM_OFFSET) if v >= SARM_OFFSET else ("CHARM", v)
        ab, full = names[sec].get(idx, (str(idx), ""))
        itk.append((v, f"{sec} {ab}: {full}", colour(v)))
    crows = [(None, "CHARM", "CHARM (cortex)", "", None), (None, "SARM", "SARM (subcortex)", "", None)]
    for sec, off in (("CHARM", 0), ("SARM", SARM_OFFSET)):
        for ab, (idx, full, parent) in key_hierarchy(tab_path[sec], level).items():
            v = None if idx is None else idx + off
            if v is not None and v not in present:
                continue
            acr = ab if sec == "CHARM" else f"SARM:{ab}"       # CHARM and SARM share some acronyms (Pi, ...)
            par = (parent if sec == "CHARM" else f"SARM:{parent}") if parent else sec
            crows.append((v, acr, full, par, colour(v) if v is not None else None))
    used_groups, byr = set(), {r[1]: r for r in crows}         # keep only groups that lead to a present region
    for r in crows:
        if r[0] is not None:
            p = r[3]
            while p and p not in used_groups:
                used_groups.add(p)
                p = byr[p][3] if p in byr else ""
    crows = [r for r in crows if r[0] is not None or r[1] in used_groups]
    return comb, itk, crows


# --- names of the fitted atlases

def load_names(path, tag):
    """Label names of a source atlas -> (names {value: (acronym, full name, colour)}, parents {acronym: parent},
    full names {acronym: full name}, groups included). `path` is one of:
      - an index2acr.json (value -> acronym) with, beside it and with the same prefix, acr2full.json, rgb2acr.json
        and acr2parent.json (the hierarchy): the Calabrese et al. 2015 tables of PHT00 (civm_index2acr.json, ...);
      - a Scalable Brain Atlas table [[value, colour, acronym, name], ...] (atlases/M132_labels.json);
      - an ITK-SNAP table, "ACR: full name" per label; a suffix _TAG is dropped (Yerkes19 tables: --tag FV91).
    M132 and Yerkes19 spellings become CoCoMac's (ALIASES)."""
    names, parents, fulls = {}, {}, {}
    if path.endswith("index2acr.json"):
        d, pre = os.path.split(path)
        pre = pre[:-len("index2acr.json")]                    # civm_index2acr.json -> civm_acr2full.json, ...
        j = lambda f: json.load(open(os.path.join(d, pre + f), encoding="utf-8")) \
            if os.path.exists(os.path.join(d, pre + f)) else {}  # noqa: E731
        i2a = {int(k): v for k, v in j("index2acr.json").items()}
        fulls = j("acr2full.json")
        rgb = {v: "#" + k.lower() for k, v in j("rgb2acr.json").items()}
        parents = {k: ("" if p == k else p) for k, p in j("acr2parent.json").items()}   # its own parent: top level
        names = {i: (acr, fulls.get(acr, acr), rgb.get(acr, colour(i))) for i, acr in i2a.items()}
        print(f"names: {len(names)} labels from {path}" + ("" if parents else " (no acr2parent table beside it)"))
        return names, parents, fulls
    if path.lower().endswith(".txt"):
        for line in open(path, encoding="utf-8"):
            m = re.match(r'\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+\S+\s+\S+\s+\S+\s+"([^"]*)"', line)
            if m and int(m.group(1)) > 0:
                acr, _, name = m.group(5).partition(":")
                acr = acr.strip()
                if acr.endswith("_" + tag):
                    acr = acr[:-len(tag) - 1]
                names[int(m.group(1))] = (ALIASES.get(acr, acr), name.strip() or acr,
                                          "#%02x%02x%02x" % tuple(int(m.group(k)) for k in (2, 3, 4)))
    else:
        for idx, col, acr, name in json.load(open(path, encoding="utf-8")):
            if not acr.startswith("["):
                names[idx] = (ALIASES.get(acr, acr), name, "#" + col)
    if not names:
        sys.exit(f"--names {path}: no labels read")
    fulls = {acr: n for acr, n, _ in names.values()}
    print(f"names: {len(names)} labels from {path}")
    return names, parents, fulls


def label_rows(values, names, parents, fulls):
    """Region rows (value, acr, name, parent, colour) for the labels present, plus the groups above them in
    `parents` (groups have no value). Values without a name are left out."""
    rows, groups = [], set()
    for v in sorted(set(values) & set(names)):
        acr, full, col = names[v]
        p = parents.get(acr, "")
        rows.append((v, acr, full, p, col))
        while p and p not in groups:
            groups.add(p)
            p = parents.get(p, "")
    leaves = {r[1] for r in rows}
    rows += [(None, g, fulls.get(g, g), parents.get(g, ""), None) for g in sorted(groups - leaves)]
    return rows


def read_pairs(path, every):
    """[(section, source names, target names, held out?)] from an anchor-pair file: sections [CHARM] and [SARM],
    lines SOURCE=TARGET with unions by +, # comments."""
    out, sec = [], None
    for line in open(path, encoding="utf-8"):
        line = line.split("#")[0].strip()
        if not line:
            continue
        if line.startswith("["):
            sec = line.strip("[]").upper()
            continue
        a, b = (x.strip() for x in line.split("="))
        out.append([sec, a.split("+"), b.split("+"), False])
    if every:
        for k, p in enumerate(out):
            p[3] = (k % every) == every - 1
    return out


# --- output

def itksnap(rows, path):
    """ITK-SNAP label table from rows (value, "name", "#rrggbb")."""
    with open(path, "w", encoding="utf-8") as f:
        f.write("# ITK-SnAP Label Description File\n")
        f.write('    0     0    0    0        0  0  0    "Clear Label"\n')
        for idx, name, col in rows:
            r, g, b = (int(col[i:i + 2], 16) for i in (1, 3, 5))
            f.write(f'  {idx:3d}   {r:3d} {g:3d} {b:3d}        1  1  1    "{name}"\n')


def region_table(name, title, volume, rows, sided=True):
    """A tractogram.observer region table (graph-format.md, Geometry): rows of
    (index or None, acr, hemi, name, parent, colour); primary key (acr, hemi), parent a foreign key."""
    fields = [{"name": "index", "type": "integer", "description": "value in the label volume"},
              {"name": "acr", "type": "string", "constraints": {"required": True}},
              {"name": "hemi", "type": "string", "constraints": {"required": True, "enum": ["L", "R", "M"]}},
              {"name": "name", "type": "string"},
              {"name": "parent", "type": "string"},
              {"name": "color", "type": "string"}]
    key = ["acr", "hemi"] if sided else ["acr"]
    return {"name": name, "title": title, "type": "table",
            "data": [[f["name"] for f in fields]] + [list(r) for r in rows],
            "schema": {"fields": fields, "primaryKey": key,
                       "foreignKeys": [{"fields": ["parent", "hemi"], "reference": {"fields": ["acr", "hemi"]}}]},
            "geometry": {"region": {"volume": volume, "index": "index"}},
            "style": {"color_column": "color", "name_column": "name"}}


def sided(rows_left, right=True):
    """(index, acr, name, parent, colour) -> rows for L and, if right, R (index + RIGHT)."""
    out = [(i, ac, "L", nm, pa, co) for i, ac, nm, pa, co in rows_left]
    if right:
        out += [(None if i is None else i + RIGHT, ac, "R", nm, pa, co) for i, ac, nm, pa, co in rows_left]
    return out


def write_zip(path, manifest, files):
    """A tractogram.observer package: datapackage.json and the files [(path on disk, name in the zip)]."""
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("datapackage.json", json.dumps(manifest, indent=2) + "\n", compress_type=zipfile.ZIP_DEFLATED)
        for src, name in files:
            stored = name.endswith((".nii.gz", ".webm"))
            z.write(src, name, compress_type=zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED)
