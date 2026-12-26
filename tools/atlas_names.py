"""Names shared by the tools that relate CoCoMac sites to atlas labels: the CHARM/SARM key tables, the PHT00 labels
of Calabrese et al. 2015 (CBCetal15), and the M132 labels."""
import json
import os
import re

from add_pht00_hierarchy import GROUPS, GROUP_LABELS
from import_m132 import ALIASES

# a region in a CHARM/SARM key table: "12: area_7a_(Opt/PG) (area_7a)"; names may contain brackets
KEY_RX = re.compile(r"(\d+): ([^,]*?) \(([^(),]+)\)(?=,|\s*$)")

ATLASES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "atlases")


def _rows(name):
    import csv
    return list(csv.DictReader(open(os.path.join(ATLASES, name), encoding="utf-8")))


# CoCoMac PHT00 sites whose CBCetal15 label name differs, and sites without a label (atlases/PHT00_label_names.csv,
# curated); name-matched sites need no entry
SITE2LABELS = {r["BrainSite"]: r["labels"].split("+") for r in _rows("PHT00_label_names.csv") if r["labels"]}
NO_COUNTERPART = {r["BrainSite"] for r in _rows("PHT00_label_names.csv") if not r["labels"]}
# a CoCoMac site for a parent area stands for all labels of its group; X(remainder) for the label X alone
for _p, _labs in GROUP_LABELS.items():
    SITE2LABELS[f"PHT00-{_p}"] = _labs
    SITE2LABELS[f"PHT00-{_p}(remainder)"] = [GROUPS[_p][1]]


def volume_skip(atlas):
    """areas of a fitted atlas (PHT00: CBCetal15 label names; FV91: area names) whose volume is not used for
    placing injections or for volume relations (atlases/volume_skip.csv, with the reasons)"""
    return {r["area"] for r in _rows("volume_skip.csv") if r["atlas"] == atlas}


def norm(s):
    """CBCetal15 label names compared without case, spaces and punctuation"""
    return re.sub(r"[^0-9a-z/]", "", s.lower())


def label_lookup(i2a):
    look = {}
    for a in i2a.values():
        look.setdefault(norm(a), a)
        m = re.match(r"(.+?)\((.+)\)(.*)$", a)            # 6DC(F2) -> 6DC, F2; MT(V5) -> MT
        if m:
            look.setdefault(norm(m.group(1) + m.group(3)), a)
            look.setdefault(norm(m.group(2) + m.group(3)), a)
    return look


# M132 (Markov et al. 2014, CoCoMac map MERetal14)
PREFIX = "MERetal14-"


def m132_norm(s):
    s = s.strip().lower()
    s = re.sub(r"^area\s+", "", s)
    return re.sub(r"[^0-9a-z]", "", s)


def fv91_values(path):
    """FV91 area -> label value, from either label file of the FV91 fit: the Yerkes19 FV91_itksnap.txt (all its atlases;
    the FV91 areas named "<area>_FV91") or FV91_labels.txt of the fit's output ("<area>: <name>")."""
    lab = itksnap_labels(path)
    if any(v.endswith("_FV91") for v in lab.values()):
        return {v[:-5]: k for k, v in lab.items() if v.endswith("_FV91")}
    return {v.split(":")[0].strip(): k for k, v in lab.items() if k and ":" in v}


def pht00_labels(atlases=ATLASES):
    """value -> acronym of the Calabrese et al. 2015 labels (PHT00), from atlases/CBCetal15/PHT00_labels.txt"""
    lab = itksnap_labels(os.path.join(atlases, "CBCetal15", "PHT00_labels.txt"))
    return {k: v.split(":")[0].strip() for k, v in lab.items() if k}


def itksnap_labels(path):
    """index -> name from an ITK-SNAP label description file."""
    out = {}
    for line in open(path, encoding="utf-8", errors="replace"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r'^(\d+)\s+.*?"(.*)"\s*$', line)
        if m:
            out[int(m.group(1))] = m.group(2)
    return out


def m132_names(labels_json=None):
    """acronym (CoCoMac spelling) -> full name, and normalized name -> acronym"""
    full, look = {}, {}
    if labels_json and os.path.exists(labels_json):
        for _, _, acr, name in json.load(open(labels_json, encoding="utf-8")):
            if acr.startswith("["):
                continue
            acr = ALIASES.get(acr, acr)
            full[acr] = name
            look.setdefault(m132_norm(acr), acr)
            look.setdefault(m132_norm(name), acr)
    for alias, acr in ALIASES.items():
        look.setdefault(m132_norm(alias), acr)
        look.setdefault(m132_norm(acr), acr)
    return full, look
