#!/usr/bin/env python3
"""Write schema/paper.schema.json: the JSON Schema of one CoCoMac publication document.

    python tools/gen_schema.py schema/cocomac-db.datapackage.json schema/paper.schema.json papers

With the papers folder, a value the codebook doesn't define is offered only while some
paper still uses it, so cleaned-up legacy values (lower case codes, -1) disappear.

Generated from spec.py (the nesting) and the cocomac-db package (column types,
descriptions and categories), so it can't drift from the data.

Conventions an editor can rely on:
  - coded fields are "oneOf": [{"const": value, "title": label}, ...]: a labelled select
  - "x-vocabulary": "<name>" on a string field: its value is a key in that vocabulary
    (brainsites, acronyms, tracers); "x-vocabulary-suggest" for tracers: a suggestion
    list, other values allowed
  - "x-multiline": true on a long text field (quotes, comments): a text area
  - "ID" is the row's ID in cocomac-db; leave it out for new entries
  - "x-table" names the relational table an object is compiled into
"""
import json
import re
import sys

from spec import PAPER, Node, with_extra_columns

REQUIRED = {
    "Literature": ["TextID", "Title"],
    "BrainMaps": ["BrainMap"],
    "BrainMaps_BrainSites": ["BrainSite"],
    "InterMapRelations": ["BrainSite_A", "BrainSite_B", "RelationCode"],
    "Injections": ["BrainSite"],
    "Injections_AffectedSites": ["BrainSite"],
    "LabelledSites_Data": ["BrainSite"],
}
SUGGEST = {}
VOCAB_FIELDS = {("Methods", "TracerSubstance"): "tracers"}     # plain columns whose value is a vocabulary key
TYPES = {"integer": "integer", "number": "number", "string": "string"}
# yes/no columns that also hold -1: MS Access, where CoCoMac began, stores "true" as -1
ACCESS_TRUE = {"BilateralUse_Tracer"}

AUTHOR_LIST = {
    "type": "array", "title": "Authors",
    "description": "in the order of the publication, each as 'LastName, Initials', e.g. 'Kennedy, H'",
    "x-format": "lines",
    "items": {"type": "string", "pattern": "^[^,]+, [^,]+$"},
}

NEW_DEFS = {
    "Case": {
        "type": "object", "title": "Case",
        "description": "The animal and hemisphere this injection was made in, as the lab names them; "
                       "the same injection reported by two papers has the same case",
        "x-table": "Injections_Cases",
        "additionalProperties": False,
        "required": ["Animal"],
        "properties": {
            "ID": {"type": "integer", "description": "row ID (leave out for new entries)"},
            "Animal": {"type": "string", "description": "the lab's name for the animal, e.g. M81"},
            "Hemisphere": {"type": "string", "oneOf": [{"const": "L", "title": "Left"}, {"const": "R", "title": "Right"},
                                                       {"const": "?", "title": "Unknown"}]},
            "CaseNumber": {"type": "integer", "description": "the case number in the source table"},
            "Label": {"type": "string",
                      "description": "how the paper names the case or injection, e.g. 'Case 25', 'M131LH', "
                                     "'BB135'; also names its figure files (figures/<paper>/case-<label>_injection.png)"},
            "Lab": {"type": "string", "description": "e.g. Kennedy (Lyon)"},
            "Comments": {"type": "string", "x-multiline": True},
        },
    },
    "Coordinates": {
        "type": "object", "title": "Injection coordinate",
        "description": "Where the injection is, in a template space, as placed by a curator",
        "x-table": "Injections_Coordinates",
        "additionalProperties": False,
        "required": ["x", "y", "z", "space"],
        "properties": {
            "ID": {"type": "integer", "description": "row ID (leave out for new entries)"},
            "x": {"type": "number", "description": "mm, RAS"},
            "y": {"type": "number", "description": "mm, RAS"},
            "z": {"type": "number", "description": "mm, RAS"},
            "space": {"type": "string", "default": "NMT_v2.0_sym",
                      "oneOf": [{"const": "NMT_v2.0_sym", "title": "NMT v2.0, symmetric"},
                                {"const": "NMT_v2.0_asym", "title": "NMT v2.0, asymmetric"}]},
            "hemisphere_placed": {"type": "string", "description": "the side the point was placed on",
                                  "oneOf": [{"const": "L", "title": "Left"}, {"const": "R", "title": "Right"}]},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "figure": {"type": "string", "description": "the figure the position was read from, e.g. 'Fig. 3B'"},
            "figure_source": {"type": "string", "pattern": "^[A-Za-z0-9_]+$",
                              "description": "TextID of the paper the figure is from, if not this one"},
            "figure_page": {"type": "string", "description": "page or panel, e.g. 'p. 24, panels P-Q'"},
            "figure_file": {"type": "string", "x-format": "image",
                            "pattern": "^[A-Za-z0-9_]+/[A-Za-z0-9_.-]+\\.(png|webp|jpg)$",
                            "description": "the screenshot, in figures/: <source paper>/case-<label>_injection.png "
                                           "when the case has a Label, else <source paper>/<sha256, 12>.png"},
            "placed_by": {"type": "string"},
            "date": {"type": "string", "format": "date"},
            "Comments": {"type": "string", "x-multiline": True},
        },
    },
    "Pathway": {
        "type": "object", "title": "Fiber pathway",
        "description": "The white-matter route by which the projection reaches this site",
        "x-table": "LabelledSites_Data_Pathways",
        "additionalProperties": False,
        "required": ["Pathway"],
        "properties": {
            "ID": {"type": "integer", "description": "row ID (leave out for new entries)"},
            "Pathway": {"type": "string", "description": "e.g. SLF II, uncinate fascicle, extreme capsule"},
            "Reference_Text": {"type": "string"},
            "Reference_Figures": {"type": "string"},
            "Citation": {"type": "string", "x-multiline": True},
            "Comments": {"type": "string", "x-multiline": True},
        },
    },
}


USED = None      # (table, column) -> values used in the papers; None: keep every category


def collect_used(papers_dir):
    import collections, glob, os
    used = collections.defaultdict(set)

    def walk(node, obj):
        for k, v in obj.items():
            if not isinstance(v, (dict, list)):
                used[(node.table, k)].add(v)
        for key, (child, card) in node.children.items():
            if isinstance(child, Node) and key in obj:
                for o in (obj[key] if card == "many" else [obj[key]]):
                    walk(child, o)
    for p in glob.glob(os.path.join(papers_dir, "*.json")):
        walk(PAPER, json.load(open(p, encoding="utf-8")))
    return used


def keep(table, col, value, lab):
    """Codebook values always; values the codebook doesn't define only while a paper uses them."""
    if USED is None or not ("not defined" in lab or "(not in " in lab or "MS Access" in lab):
        return True
    return value in USED.get((table, col), set())


def label(name):
    return re.sub(r"_+", " ", name).strip()


def field_schema(f, nullable=True, table=None):
    t = TYPES.get(f["type"], "string")
    s = {"type": [t, "null"] if nullable else t, "title": label(f["name"])}
    if f.get("description"):
        s["description"] = f["description"]
    m = re.match(r"(?:var)?char\((\d+)\)", f.get("mysqlType", ""))
    if "text" in f.get("mysqlType", "") or (m and int(m.group(1)) >= 255):
        s["x-multiline"] = True
    if f.get("mysqlType") == "tinyint(1)" and "categories" not in f:
        s.pop("type")
        s["oneOf"] = [{"const": 0, "title": "0: no"}, {"const": 1, "title": "1: yes"}] + \
                     ([{"const": -1, "title": "-1: yes (as stored by MS Access)"}]
                      if f["name"] in ACCESS_TRUE and keep(table, f["name"], -1, "MS Access") else []) + \
                     ([{"type": "null", "title": "(empty)"}] if nullable else [])
        return s
    if "categories" in f:
        opts = []
        for c in f["categories"]:
            v, lab = (c["value"], c.get("label", c["value"])) if isinstance(c, dict) else (c, c)
            if t == "integer":
                v = int(v)
            if not keep(table, f["name"], v, str(lab)):
                continue
            opts.append({"const": v, "title": f"{v}: {lab}" if lab != v else str(v)})
        if nullable:
            opts.append({"type": "null", "title": "(empty)"})
        s["oneOf"] = opts
        s.pop("type")
    return s


def def_name(node):
    return node.table


def build(node, fields_of, defs):
    fields = {f["name"]: f for f in fields_of[node.table]}
    props = {"ID": {"type": "integer", "title": "ID", "description": "row ID in cocomac-db (leave out for new entries)"}}
    for name, f in fields.items():
        if name == "ID" or name == node.parent:
            continue
        if name in node.refs:
            key, vocab = node.refs[name]
            props[key] = {"type": "string", "title": label(key), "x-vocabulary": vocab,
                          "description": f"a {vocab[:-1] if vocab.endswith('s') else vocab} key"}
            continue
        if name in node.text:
            key, ref = node.text[name]
            props[key] = {"type": ["string", "null"], "title": label(key),
                          "description": f"{ref} as written in the source, where it differs from the site's name"}
            continue
        if name == node.position:
            props[name] = {"type": "integer", "title": label(name),
                           "description": "only where it differs from the order of the list"}
            continue
        if (node.table, name) in VOCAB_FIELDS:
            vocab = VOCAB_FIELDS[(node.table, name)]
            props[name] = {"type": "string", "title": label(name), "x-vocabulary": vocab,
                           "description": "an abbreviation from vocabulary/tracers.json"}
            continue
        s = field_schema(f, table=node.table)
        if (node.table, name) in SUGGEST:
            s["x-vocabulary-suggest"] = SUGGEST[(node.table, name)]
        props[name] = s
    for key, (child, card) in node.children.items():
        if card == "list":
            props[key] = AUTHOR_LIST
            continue
        if isinstance(child, Node):
            build(child, fields_of, defs)
            ref = {"$ref": f"#/$defs/{def_name(child)}"}
        else:
            defs[key] = NEW_DEFS[key]
            ref = {"$ref": f"#/$defs/{key}"}
        props[key] = {"type": "array", "items": ref} if card == "many" else ref
    d = {"type": "object", "title": node.title, "x-table": node.table, "additionalProperties": False,
         "properties": props}
    if node.description:
        d["description"] = node.description
    if node.table in REQUIRED:
        d["required"] = REQUIRED[node.table]
    defs[def_name(node)] = d


def main():
    global USED
    pkg = json.load(open(sys.argv[1], encoding="utf-8"))
    if len(sys.argv) > 3:            # papers folder: drop legacy values no paper uses any more
        USED = collect_used(sys.argv[3])
    fields_of = {r["title"]: with_extra_columns(r["title"], r["schema"]["fields"]) for r in pkg["resources"]}
    defs = {}
    build(PAPER, fields_of, defs)
    root = dict(defs[def_name(PAPER)])
    root["properties"] = {"$schema": {"type": "string"}, **root["properties"]}
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://tractogram.observer/schema/cocomac-paper-v1.json",
        "title": "CoCoMac publication",
        "description": ("One publication in CoCoMac: its bibliographic data, the brain map it "
                        "defines, the relations it states between brain maps, and its tracer "
                        "injections with their results. Generated by tools/gen_schema.py."),
        **{k: v for k, v in root.items() if k not in ("title",)},
        "$defs": {k: v for k, v in defs.items() if k != def_name(PAPER)},
    }
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(schema, f, indent=2, ensure_ascii=False)
    print(f"wrote {sys.argv[2]}: {len(schema['$defs']) + 1} object types")


if __name__ == "__main__":
    main()
