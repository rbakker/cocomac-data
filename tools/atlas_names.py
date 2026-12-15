"""Names shared by the tools that relate CoCoMac sites to atlas labels: the CHARM/SARM key tables, the PHT00 labels
of Calabrese et al. (CIVM), and the M132 labels."""
import json
import os
import re

from add_pht00_hierarchy import GROUPS, GROUP_LABELS
from import_m132 import ALIASES

# a region in a CHARM/SARM key table: "12: area_7a_(Opt/PG) (area_7a)"; names may contain brackets
KEY_RX = re.compile(r"(\d+): ([^,]*?) \(([^(),]+)\)(?=,|\s*$)")

# CoCoMac PHT00 sites whose CIVM label name differs (checked by full name, Dec 2026); name-matched sites need none
SITE2CIVM = {
    "PHT00-PF": ["PFCx"],                 # not Pf (parafascicular thalamic nucleus)
    "PHT00-PGm": ["PGM/31"],
    "PHT00-CE": ["CeL", "Cem"],
    "PHT00-F1": ["4"],
    "PHT00-36": ["TL", "TLR(R36)", "TLO(36O)"],
    "PHT00-5": ["PE", "PEa"],
    "PHT00-LIP": ["POaE", "POaI"],        # LIP external and internal parts = POa external and internal
    "PHT00-LIPe": ["POaE"],
    "PHT00-LIPi": ["POaI"],
    "PHT00-EOr": ["EOl"],                 # entorhinal cortex, olfactory part
    "PHT00-ST2": ["ST2g", "ST2s"],
    "PHT00-46": ["46D", "46V"],
    "PHT00-EL": ["ELC", "ELR"],
    "PHT00-VIP": ["DIP"],                 # Calabrese DIP (depth intraparietal) lies 82% on CHARM VIP after the fit
}
# a CoCoMac site for a parent area stands for all labels of its group; X(remainder) for the label X alone
for _p, _labs in GROUP_LABELS.items():
    SITE2CIVM[f"PHT00-{_p}"] = _labs
    SITE2CIVM[f"PHT00-{_p}(remainder)"] = [GROUPS[_p][1]]
NO_COUNTERPART = {"PHT00-PITd", "PHT00-6VV"}


def norm(s):
    """CIVM label names compared without case, spaces and punctuation"""
    return re.sub(r"[^0-9a-z/]", "", s.lower())


def civm_lookup(i2a):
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
