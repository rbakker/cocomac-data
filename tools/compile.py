#!/usr/bin/env python3
"""Compile papers/*.json + vocabulary/*.json into the relational cocomac-db package.

    python tools/compile.py . --out build/cocomac-db

Checks while compiling: every document against schema/paper.schema.json (if jsonschema
is installed), every name reference resolves, no ID is used twice, no Case is used by
two injections of a paper, and every SameAs names an injection of an earlier paper that has
no SameAs itself. Never changes the papers or the vocabularies.

Numeric IDs exist for the relational tables only. Objects and vocabulary rows that have
one (the 2014 database) keep it; the others get the next free ID of their table, in file
order, for this build only. Injections without a Case are named as
tools/name_injections.py would name them. Also writes <out>/brainsites.json, the site list
an editor uses for the BrainSite fields.
"""
import argparse
import csv
import glob
import json
import os
import sys

import canon
from spec import PAPER, VOCABULARIES, VOCABULARY_KEY, Node, injection_id, name_injections, with_extra_columns

NULL = "\\N"
NEW_TABLES = {
    "Coordinates": ("Injections_Coordinates", "ID_Injection",
                    ["ID", "ID_Injection", "x", "y", "z", "space", "hemisphere_placed", "confidence",
                     "figure", "figure_source", "figure_page", "figure_file", "placed_by", "date", "Comments"]),
    "Pathway": ("LabelledSites_Data_Pathways", "ID_LabelledSites_Data",
                ["ID", "ID_LabelledSites_Data", "Pathway", "Reference_Text", "Reference_Figures",
                 "Citation", "Comments"]),
}


def cell(v):
    if v is None:
        return NULL
    if isinstance(v, bool):
        return str(int(v))
    if isinstance(v, float):
        return repr(v)
    return str(v)


class Fail(Exception):
    pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", help="folder with papers/, vocabulary/, schema/")
    ap.add_argument("--template", help="the table definitions (default: schema/cocomac-db.datapackage.json)")
    ap.add_argument("--out", default="build/cocomac-db")
    ap.add_argument("--legacy", action="store_true",
                    help="accept tracer names that are not in the tracer vocabulary, as in the 2014 database "
                         "(for the round trip of freshly migrated papers)")
    ap.add_argument("--no-write-ids", action="store_true",
                    help="no effect (IDs are never written into the files); kept for old scripts")
    a = ap.parse_args()

    tmpl = json.load(open(a.template or os.path.join(a.root, "schema", "cocomac-db.datapackage.json"), encoding="utf-8"))
    res = {r["title"]: {**r, "schema": {**r["schema"], "fields": with_extra_columns(r["title"], r["schema"]["fields"])}}
           for r in tmpl["resources"]}
    cols = {t: [f["name"] for f in r["schema"]["fields"]] for t, r in res.items()}
    # number columns: a value written as 12 (as JavaScript does) means 12.0
    floats = {(t, f["name"]) for t, r in res.items() for f in r["schema"]["fields"] if f["type"] == "number"}
    tables = {t: [] for t in cols}
    for key, (t, _, c) in NEW_TABLES.items():
        tables[t], cols[t] = [], c

    # vocabularies
    keys = {}
    for vocab, table in VOCABULARIES.items():
        v = json.load(open(os.path.join(a.root, "vocabulary", f"{vocab}.json"), encoding="utf-8"))
        tables[table] = v["rows"]
        nid = max((r["ID"] for r in v["rows"] if r.get("ID") is not None), default=0)
        for r in v["rows"]:                  # a new row (e.g. an acronym added in the editor)
            if r.get("ID") is None:
                nid += 1
                r["ID"] = nid
        file_cols = list(dict.fromkeys(k for r in v["rows"] for k in r))
        if table in cols and file_cols != cols[table]:     # the vocabulary changed shape
            cols[table] = file_cols
            res[table] = {**res[table], "schema": {**res[table]["schema"], "fields": [
                {"name": k, "type": "integer" if k == "ID" else "string"} for k in file_cols]}}
        if vocab in VOCABULARY_KEY:
            keys[vocab] = {r[VOCABULARY_KEY[vocab]]: r["ID"] for r in v["rows"]}

    papers = sorted(glob.glob(os.path.join(a.root, "papers", "*.json")))
    docs = [(p, json.load(open(p, encoding="utf-8"))) for p in papers]
    validate(a.root, docs)
    unnamed = 0
    for p, d in docs:
        try:
            unnamed += len(name_injections(d))
        except ValueError as e:
            raise Fail(f"{os.path.basename(p)}: {e}")
    check_same_as(docs)
    check_figures(a.root, docs)

    # 1. IDs: keep given ones, check uniqueness, then give new objects the next free ID (this build only)
    used = {t: set() for t in tables}
    pending = []

    def walk(node, obj, where, doc):
        table = node.table if isinstance(node, Node) else NEW_TABLES[node][0]
        if "ID" in obj:
            if obj["ID"] in used[table]:
                raise Fail(f"{where}: ID {obj['ID']} used twice in {table}")
            used[table].add(obj["ID"])
        else:
            pending.append((table, obj, where, doc))
        if not isinstance(node, Node):
            return
        for key, (child, card) in node.children.items():
            sub = obj.get(key)
            if sub is None or card == "list":
                continue
            target = child if isinstance(child, Node) else key
            for i, o in enumerate(sub if card == "many" else [sub]):
                walk(target, o, f"{where}/{key}" + (f"[{i}]" if card == "many" else ""), doc)

    for p, d in docs:
        walk(PAPER, d, os.path.basename(p), p)
    # CoCoMac convention: a brain map has its publication's ID
    for table, obj, where, doc in pending:
        if table == "BrainMaps":
            paper = next(d for p, d in docs if p == doc)
            if "ID" in paper:
                obj["ID"] = paper["ID"]
    for table, obj, where, doc in pending:
        if table == "BrainMaps" and "ID" not in obj:
            continue
        if "ID" not in obj:
            obj["ID"] = max(used[table], default=0) + 1
        used[table].add(obj["ID"])
    for table, obj, where, doc in pending:          # brain maps of brand-new papers
        if table == "BrainMaps" and "ID" not in obj:
            obj["ID"] = next(d for p, d in docs if p == doc)["ID"]

    # 2. names of brain sites, from every paper's brain map
    keys["brainsites"] = {}
    for p, d in docs:
        for s in (d.get("BrainMap") or {}).get("BrainSites", []):
            if s["BrainSite"] in keys["brainsites"]:
                raise Fail(f"{os.path.basename(p)}: brain site {s['BrainSite']} is also defined elsewhere")
            keys["brainsites"][s["BrainSite"]] = s["ID"]

    # 3. rows
    def emit(node, obj, parent_id, index, where):
        if not isinstance(node, Node):
            t, pcol, c = NEW_TABLES[node]
            tables[t].append({**{k: obj.get(k) for k in c}, "ID": obj["ID"], pcol: parent_id})
            return
        row = {c: None for c in cols[node.table]}
        if node.parent:
            row[node.parent] = parent_id
        for c in cols[node.table]:
            if c in node.refs:
                key, vocab = node.refs[c]
                name = obj.get(key)
                if name is not None:
                    if name not in keys[vocab]:
                        raise Fail(f"{where}: {key} '{name}' is not in {vocab}")
                    row[c] = keys[vocab][name]
            elif c in node.text:
                key, ref_key = node.text[c]
                row[c] = obj.get(key, obj.get(ref_key))
            elif c == node.position:
                row[c] = obj.get(c, index + 1)
            elif c != node.parent:
                v = obj.get(c)
                if (node.table, c) in floats and isinstance(v, int) and not isinstance(v, bool):
                    v = float(v)
                row[c] = v
        tables[node.table].append(row)
        for key, (child, card) in node.children.items():
            sub = obj.get(key)
            if sub is None or card == "list":
                continue
            target = child if isinstance(child, Node) else key
            for i, o in enumerate(sub if card == "many" else [sub]):
                emit(target, o, obj["ID"], i, f"{where}/{key}" + (f"[{i}]" if card == "many" else ""))

    tracers = {r["Abbreviation"] for r in tables["Methods_TracerSubstances"]}
    for p, d in docs:
        for i, m in enumerate(d.get("Methods", [])):
            t = m.get("TracerSubstance")
            if t is not None and t not in tracers and not a.legacy:
                raise Fail(f"{os.path.basename(p)}/Methods[{i}]: tracer '{t}' is not in vocabulary/tracers.json")
    for p, d in docs:
        emit(PAPER, d, None, 0, os.path.basename(p))

    # authors: each paper has an ordered list of names; the two tables are built from them
    names = {}
    for p, d in docs:
        for i, au in enumerate(d.get("Authors", [])):
            last, _, ini = au.partition(",")
            if not ini.strip():
                raise Fail(f"{os.path.basename(p)}/Authors[{i}]: '{au}' is not 'LastName, Initials'")
            names.setdefault(au.strip(), (last.strip(), ini.strip()))
    author_id = {}
    for i, (name, (last, ini)) in enumerate(sorted(names.items(), key=lambda x: (x[1][0].upper(), x[1][1])), 1):
        author_id[name] = i
        tables["Literature_Authors"].append({"ID": i, "Key": f"{last.upper()}, {ini}", "Summary": f"{last}, {ini}",
                                             "LastName": last, "Initials_FirstName": ini})
    link = 0
    for p, d in sorted(docs, key=lambda x: x[1]["ID"]):
        for i, au in enumerate(d.get("Authors", [])):
            link += 1
            tables["Literature_LinkTable"].append({"ID": link, "ID_Literature": d["ID"],
                                                   "ID_Literature_Author": author_id[au.strip()], "Position": i + 1})

    # 4. write
    os.makedirs(os.path.join(a.out, "data"), exist_ok=True)
    out_res = []
    for t, r in res.items():
        if t not in tables:
            continue          # a view in the template
        write_csv(a.out, r["path"], cols[t], tables[t])
        out_res.append({**r, "rowCount": len(tables[t])})
    for key, (t, pcol, c) in NEW_TABLES.items():
        if tables[t]:
            path = f"data/{t}.csv"
            write_csv(a.out, path, c, tables[t])
            out_res.append({"name": t.lower(), "title": t, "type": "table", "path": path, "format": "csv",
                            "schema": {"fields": [{"name": x, "type": "number" if x in ("x", "y", "z", "confidence")
                                                   else "integer" if x.startswith("ID")
                                                   else "string"} for x in c],
                                       "missingValues": [NULL], "primaryKey": ["ID"]},
                            "rowCount": len(tables[t])})
    pkg = {**tmpl, "resources": out_res,
           "description": tmpl.get("description", "") + " Compiled from one JSON document per publication."}
    with open(os.path.join(a.out, "datapackage.json"), "w", encoding="utf-8") as f:
        json.dump(pkg, f, indent=2, ensure_ascii=False)
    # the site list for editors: every brain site with its name, map and class
    acr = {r["ID"]: r for r in tables["BrainMaps_BrainSiteAcronyms"]}
    maps = {r["ID"]: r["BrainMap"] for r in tables["BrainMaps"]}
    index = [{"BrainSite": r["BrainSite"], "map": maps.get(r["ID_BrainMap"]),
              "FullName": (acr.get(r["ID_BrainMaps_BrainSiteAcronym"]) or {}).get("FullName"),
              "SiteClass": r["SiteClass"]} for r in sorted(tables["BrainMaps_BrainSites"], key=lambda r: r["ID"])]
    with open(os.path.join(a.out, "brainsites.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, ensure_ascii=False, separators=(",", ":"))
    print(f"compiled {len(docs)} papers into {a.out}: {len(out_res)} tables, "
          f"{sum(len(v) for v in tables.values())} rows; {len(pending)} objects numbered for this build"
          + (f"; {unnamed} injections named in memory (tools/name_injections.py writes the names)" if unnamed else ""))


def check_same_as(docs):
    """SameAs: the ID (<paper>-<Case>, spaces as one _) of the same injection in an earlier paper, which has no SameAs itself."""
    inj = {}
    for p, d in docs:
        for m in d.get("Methods") or []:
            for i in m.get("Injections") or []:
                inj[injection_id(d["TextID"], i["Case"])] = (d, i)
    for p, d in docs:
        for m in d.get("Methods") or []:
            for i in m.get("Injections") or []:
                t = i.get("SameAs")
                if t is None:
                    continue
                where = f"{os.path.basename(p)}: injection {i['Case']!r}: SameAs {t!r}"
                if t not in inj:
                    raise Fail(f"{where} is not an injection ID (<paper>-<Case>, spaces as one _)")
                d0, i0 = inj[t]
                if d0 is d:
                    raise Fail(f"{where} is in the same paper")
                if i0.get("SameAs"):
                    raise Fail(f"{where} has a SameAs itself; point to {i0['SameAs']!r}")
                if (d0.get("Year") or 0) > (d.get("Year") or 9999):
                    raise Fail(f"{where} is in a later paper ({d0.get('Year')})")


def with_id_first(obj):
    """The same object with "$schema" and "ID" first, recursively (as the migration writes it)."""
    if isinstance(obj, list):
        return [with_id_first(x) for x in obj]
    if not isinstance(obj, dict):
        return obj
    head = {k: obj[k] for k in ("$schema", "ID") if k in obj}
    return {**head, **{k: with_id_first(v) for k, v in obj.items() if k not in head}}


def write_csv(out, path, columns, rows):
    full = os.path.join(out, path)
    if full.endswith(".gz"):
        raise Fail(f"{path}: gzipped paper tables are not expected")
    with open(full, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(columns)
        for r in sorted(rows, key=lambda r: r[columns[0]]):
            w.writerow([cell(r.get(c)) for c in columns])


def check_figures(root, docs):
    """Every figure_file must exist in figures/; files no coordinate refers to are reported."""
    used, missing = set(), []

    def walk(o, where):
        if isinstance(o, dict):
            if "figure_file" in o:
                used.add(o["figure_file"])
                if not os.path.exists(os.path.join(root, "figures", o["figure_file"])):
                    missing.append(f"{where}: figures/{o['figure_file']}")
            for v in o.values():
                walk(v, where)
        elif isinstance(o, list):
            for v in o:
                walk(v, where)
    for p, d in docs:
        walk(d, os.path.basename(p))
    if missing:
        raise Fail("figure files missing:\n  " + "\n  ".join(missing))
    on_disk = {os.path.relpath(f, os.path.join(root, "figures")).replace(os.sep, "/")
               for f in glob.glob(os.path.join(root, "figures", "*", "*")) if os.path.isfile(f)}
    unused = sorted(on_disk - used)
    if unused:
        print(f"figures not referenced by any coordinate ({len(unused)}): {', '.join(unused[:10])}"
              + (" ..." if len(unused) > 10 else ""), file=sys.stderr)


def validate(root, docs):
    try:
        import jsonschema
    except ImportError:
        print("jsonschema not installed: documents not validated", file=sys.stderr)
        return
    schema = json.load(open(os.path.join(root, "schema", "paper.schema.json"), encoding="utf-8"))
    v = jsonschema.Draft202012Validator(schema)
    errors = [f"{os.path.basename(p)}: /{'/'.join(map(str, e.absolute_path))}: {e.message[:200]}"
              for p, d in docs for e in v.iter_errors(d)]
    if errors:
        raise Fail("schema errors:\n  " + "\n  ".join(errors[:30]))


if __name__ == "__main__":
    try:
        main()
    except Fail as e:
        sys.exit(f"error: {e}")
