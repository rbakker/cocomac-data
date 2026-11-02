#!/usr/bin/env python3
"""Apply the reviewed tracer list (tools/tracers_proposal.py).

    python tools/apply_tracers.py .     # rewrites vocabulary/tracers.json and the methods; appends to CLEANUP.md

- vocabulary/tracers.json: one row per tracer: ID, Abbreviation (unique), FullName, Direction,
  Class. A merged tracer keeps the lowest old ID; new tracers get new IDs. The old
  Anterograde / Retrograde columns (cached result counts) are dropped.
- Methods.TracerSubstance: old abbreviation -> new one. "Ctb A" was two rows that differed only
  in their full name (Alexa Fluor 488 / 555): the methods using it get CTB and a comment.
  Methods entered as "[3H]-leucine" etc. get TAA, with the amino acid(s) as radioactive tracers.
- RadioactiveTracers.TracerSubstance: the 42 spellings -> 11 names.
"""
import collections
import glob
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import canon  # noqa: E402

sys.path.insert(0, os.path.dirname(__file__))
from tracers_proposal import RADIO, TRACERS   # noqa: E402

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
AMINO = {"3H labelled leucine": ["[3H]-leucine"], "3H labelled leucine ": ["[3H]-leucine"],
         "[3H]-leucine": ["[3H]-leucine"],
         "3H labelled leucine and 3H labelled proline": ["[3H]-leucine", "[3H]-proline"]}

vpath = os.path.join(ROOT, "vocabulary", "tracers.json")
voc = json.load(open(vpath, encoding="utf-8"))
old = voc["rows"]
old_to_new = {}
for new, (_, _, _, olds, _) in TRACERS.items():
    for o in olds:
        if not o.startswith("Ctb A:"):
            old_to_new[o] = new
rows, next_id = [], max(r["ID"] for r in old) + 1
for new, (name, direction, cls, olds, note) in TRACERS.items():
    ids = [r["ID"] for r in old if r["Abbreviation"] in olds
           or (r["Abbreviation"] == "Ctb A" and any(o.startswith("Ctb A:") and o[6:] in (r["FullName"] or "") for o in olds))]
    rid = min(ids) if ids else next_id
    if not ids:
        next_id += 1
    rows.append({"ID": rid, "Abbreviation": new, "FullName": name, "Direction": direction, "Class": cls})
rows.sort(key=lambda r: r["ID"])
radio_to = {o: new for new, olds in RADIO.items() for o in olds}

count = collections.Counter()
for f in sorted(glob.glob(os.path.join(ROOT, "papers", "*.json"))):
    text = open(f, encoding="utf-8").read()
    d = json.loads(text)
    for m in d.get("Methods", []):
        t = m.get("TracerSubstance")
        if t == "Ctb A":
            m["TracerSubstance"] = "CTB"
            m["Comments"] = ((m.get("Comments") or "") + "\n" if m.get("Comments") else "") + \
                "Tracer entered as 'Ctb A': cholera toxin B, Alexa Fluor 488 or 555 conjugate (check the paper)."
            count["Ctb A -> CTB"] += 1
        elif t in AMINO:
            m["TracerSubstance"] = "TAA"
            have = {radio_to.get(r.get("TracerSubstance"), r.get("TracerSubstance"))
                    for r in m.get("RadioactiveTracers", [])}
            for aa in AMINO[t]:
                if aa not in have:
                    m.setdefault("RadioactiveTracers", []).append({"TracerSubstance": aa})
                    count["radioactive tracer added"] += 1
            count[f"{t!r} -> TAA"] += 1
        elif t is not None and old_to_new.get(t, t) != t:
            count[f"{t} -> {old_to_new[t]}"] += 1
            m["TracerSubstance"] = old_to_new[t]
        for r in m.get("RadioactiveTracers", []):
            v = r.get("TracerSubstance")
            if v in radio_to and radio_to[v] != v:
                r["TracerSubstance"] = radio_to[v]; count["radioactive spelling"] += 1
    new = canon.text(d, ROOT)
    if new != text:
        with open(f, "w", encoding="utf-8") as fh:
            fh.write(new)
with open(vpath, "w", encoding="utf-8") as fh:
    json.dump({"table": voc["table"], "rows": rows}, fh, indent=1, ensure_ascii=False)
    fh.write("\n")

lines = ["", "## Tracers", "",
         f"`tools/apply_tracers.py`: the tracer vocabulary went from {len(old)} rows to {len(rows)} tracers, "
         "each with a Direction and a Class (the Anterograde / Retrograde columns were cached result counts "
         "and are gone). Merged: duplicate rows (DY, BDA, FR, LY, FE, NY, Ctb), WGA-HRP = HRP-WGA, RB = Rh, "
         "CTB = CB = Ctb. New: FB/DY (Fast Blue or Diamidino Yellow, not specified per injection). "
         "BB is unidentified (used only in OAO02).", "",
         "| change in the methods | times |", "|---|---|"] + [f"| {k} | {n} |" for k, n in count.most_common()]
with open(os.path.join(ROOT, "CLEANUP.md"), "a", encoding="utf-8") as fh:
    fh.write("\n".join(lines) + "\n")
print(f"{len(old)} -> {len(rows)} tracers;", dict(count))
