#!/usr/bin/env python3
"""Apply a curated edit: one file in edits/, with its reason, for changes that no table-driven tool makes.

    python tools/apply_edits.py . edits/2026-12-17_MCGR86_inferior_area_6.json

The file holds
  "description"   what and why (also the commit message)
  "remove_papers" TextIDs of papers to delete
  "add_papers"    {TextID: the whole paper document}
  "patches"       {TextID: [JSON Patch operations (RFC 6902: add, remove, replace) on that paper]}
  "acronyms"      vocabulary rows to add (each needs Key, Acronym, FullName)
Paths in a patch count list positions in the paper as it stands when the edit is applied, so an edit belongs to its
place in the history: apply the edits in the order of their file names."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import canon


def resolve(doc, path):
    parts = [p.replace("~1", "/").replace("~0", "~") for p in path.lstrip("/").split("/")]
    parent = doc
    for p in parts[:-1]:
        parent = parent[int(p)] if isinstance(parent, list) else parent[p]
    return parent, parts[-1]


def apply_patch(doc, ops):
    for op in ops:
        parent, key = resolve(doc, op["path"])
        if isinstance(parent, list):
            i = len(parent) if key == "-" else int(key)
            if op["op"] == "add":
                parent.insert(i, op["value"])
            elif op["op"] == "remove":
                del parent[i]
            elif op["op"] == "replace":
                parent[i] = op["value"]
            else:
                sys.exit(f"unsupported op {op['op']}")
        else:
            if op["op"] in ("add", "replace"):
                if op["op"] == "replace" and key not in parent:
                    sys.exit(f"replace: {op['path']} does not exist")
                parent[key] = op["value"]
            elif op["op"] == "remove":
                del parent[key]
            else:
                sys.exit(f"unsupported op {op['op']}")


def main():
    root, path = sys.argv[1], sys.argv[2]
    e = json.load(open(path, encoding="utf-8"))
    pdir = os.path.join(root, "papers")
    for tid in e.get("remove_papers", []):
        os.remove(os.path.join(pdir, f"{tid}.json"))
    for tid, doc in e.get("add_papers", {}).items():
        if os.path.exists(os.path.join(pdir, f"{tid}.json")):
            sys.exit(f"{tid} exists")
        canon.write(os.path.join(pdir, f"{tid}.json"), doc, root)
    for tid, ops in e.get("patches", {}).items():
        f = os.path.join(pdir, f"{tid}.json")
        doc = json.load(open(f, encoding="utf-8"))
        apply_patch(doc, ops)
        canon.write(f, doc, root)
    if e.get("acronyms"):
        vpath = os.path.join(root, "vocabulary", "acronyms.json")
        voc = json.load(open(vpath, encoding="utf-8"))
        keys = {r["Key"] for r in voc["rows"]}
        nid = max(r["ID"] for r in voc["rows"]) + 1
        for r in e["acronyms"]:
            if r["Key"] not in keys:
                voc["rows"].append({"ID": nid, "Key": r["Key"], "Summary": r.get("Summary"), "Acronym": r["Acronym"],
                                    "FullName": r["FullName"], "LegacyID": None, "BrainInfoID": None})
                nid += 1
        with open(vpath, "w", encoding="utf-8") as f:
            json.dump(voc, f, indent=1, ensure_ascii=False)
            f.write("\n")
    n = len(e.get("patches", {})) + len(e.get("add_papers", {})) + len(e.get("remove_papers", []))
    print(f"{os.path.basename(path)}: {n} papers changed")


if __name__ == "__main__":
    main()
