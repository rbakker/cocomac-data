#!/usr/bin/env python3
"""Remove the "$" / "$_" / "$_$" placeholders: a data-entry form's "not filled in" marker,
sized to the field. A field holding one becomes absent (not entered). Each paper that had
them gets Status_DataEntry_TracingData = "incomplete: …", so the 29 papers form a review list.

    python tools/remove_placeholders.py .        # rewrites papers/*.json, appends to CLEANUP.md
"""
import collections
import glob
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import canon  # noqa: E402
import re

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
PLACEHOLDER = re.compile(r"^\$(_\$?)?$")
DATE = "2026-10-30"

per_paper = collections.Counter()
per_field = collections.Counter()


def strip(o, paper):
    if isinstance(o, dict):
        for k in list(o):
            v = o[k]
            if isinstance(v, str) and PLACEHOLDER.match(v):
                del o[k]; per_paper[paper] += 1; per_field[k] += 1
            else:
                strip(v, paper)
    elif isinstance(o, list):
        for x in o:
            strip(x, paper)


for f in sorted(glob.glob(os.path.join(ROOT, "papers", "*.json"))):
    text = open(f, encoding="utf-8").read()
    d = json.loads(text)
    strip(d, d["TextID"])
    if per_paper[d["TextID"]]:
        old = d.get("Status_DataEntry_TracingData")
        note = f"incomplete: {per_paper[d['TextID']]} placeholder values ($) removed {DATE}"
        d["Status_DataEntry_TracingData"] = note if old in (None, "?") else f"{old}; {note}"
        with open(f, "w", encoding="utf-8") as fh:
            fh.write(canon.text(d, ROOT))

lines = ["", "## Placeholders removed", "",
         f"`tools/remove_placeholders.py` ({DATE}): {sum(per_paper.values())} values `$`, `$_`, `$_$` "
         f"(a data-entry form's \"not filled in\" marker) removed from {len(per_paper)} papers; each has "
         "`Status_DataEntry_TracingData` = \"incomplete: …\".", "",
         "| paper | removed |", "|---|---|"]
lines += [f"| {p} | {n} |" for p, n in per_paper.most_common()]
lines += ["", "| field | removed |", "|---|---|"] + [f"| {k} | {n} |" for k, n in per_field.most_common()]
with open(os.path.join(ROOT, "CLEANUP.md"), "a", encoding="utf-8") as fh:
    fh.write("\n".join(lines) + "\n")
print(f"removed {sum(per_paper.values())} placeholders from {len(per_paper)} papers")
