#!/usr/bin/env python3
"""Replace spaces in brain-site names and vocabulary acronyms by underscores (Dec 2026), everywhere they are used.
FYP96's caudate sites take the form of their existing acronyms (CD_H, CD_T). Refuses if a new name already exists."""
import glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import canon
root = sys.argv[1]
vpath = os.path.join(root, "vocabulary", "acronyms.json")
voc = json.load(open(vpath, encoding="utf-8"))
keymap = {}
keys = {r["Key"] for r in voc["rows"]}
for r in voc["rows"]:
    a = r["Acronym"] or ""
    if " " in a:
        new = a.replace(" ", "_")
        full = r["Key"].split(" - ", 1)[1]
        nk = f"{new.upper()} - {full}"
        if nk in keys:
            sys.exit(f"key exists: {nk}")
        keymap[r["Key"]] = nk
        r["Acronym"], r["Key"] = new, nk
        if r.get("Summary"):
            r["Summary"] = r["Summary"].replace(a, new, 1)
P = {f: json.load(open(f, encoding="utf-8")) for f in sorted(glob.glob(os.path.join(root, "papers", "*.json")))}
sites = {s["BrainSite"] for p in P.values() for s in (p.get("BrainMap") or {}).get("BrainSites", [])}
SPECIAL = {"FYP96-Cd head": "FYP96-Cd_h", "FYP96-Cd tail": "FYP96-Cd_t"}
sitemap = {}
for s in sites:
    m, a = s.split("-", 1)
    if " " in a:
        new = SPECIAL.get(s, f"{m}-{a.replace(' ', '_')}")
        if new in sites:
            sys.exit(f"site exists: {new}")
        sitemap[s] = new
n = C = 0
def walk(o):
    global n
    if isinstance(o, dict):
        for k, v in o.items():
            if isinstance(v, str) and (v in sitemap or v in keymap):
                o[k] = sitemap.get(v) or keymap.get(v); n += 1
            else:
                walk(v)
    elif isinstance(o, list):
        for i, v in enumerate(o):
            if isinstance(v, str) and (v in sitemap or v in keymap):
                o[i] = sitemap.get(v) or keymap.get(v); n += 1
            else:
                walk(v)
for f, p in P.items():
    before = n
    walk(p)
    if n != before:
        canon.write(f, p, root)
with open(vpath, "w", encoding="utf-8") as fh:
    json.dump(voc, fh, indent=1, ensure_ascii=False); fh.write("\n")
print(f"{len(sitemap)} sites and {len(keymap)} vocabulary acronyms renamed; {n} references updated")
for a, b in sorted(sitemap.items()):
    print(f"  {a} -> {b}")
