#!/usr/bin/env python3
"""The inputs of the connectivity services of cocomac.org, by name (run by tools/build_site.sh).

The website follows the inter-map relations through chains itself (QRT, the quick version of ORT, in
rbakker/cocomac src/lib/qrt.js), so that its rules (chain length, SORT, pruning) are options there,
not decisions taken here. This script only publishes what it needs, into <out> (default build/connectivity):

  relations.json     [[BrainSite_A, RelationCode, Corrected_RelationCode or null, BrainSite_B, paper, PDC_Relation], ...]:
                     every inter-map relation, as entered
  atlases.json       the maps offered for grouping, as lists of their sites, keyed CHARM-5, CHARM-6, M132, PHT00ctx-5,
                     PHT00ctx-6, FV91, RM (cortical) and SARM-5, SARM-6, PHT00sub, RM (subcortical): CHARM and SARM levels 5
                     and 6 (from the key tables in atlases/), PHT00ctx levels 5 (the map PHT00ctx) and 6 (the PHT00 sites
                     inside its groups), M132, FV91, RM; PHT00sub, the PHT00 sites outside the PHT00ctx groups (subcortex).
                     CHARM-5 lists the regions without voxels in the fitted volume ("not_in_volume", from
                     atlases/CHARM_level5.csv)
  connectivity.json  injections by ID and their labelled sites (see export_connectivity)
  bibliography.json  each paper's reference, keyed by TextID, for citation lists (see bibliography)
  hierarchy.json     CHARM and SARM: the sites of each level 1-6 and each site's parent; PHT00ctx levels 5 and 6

    python tools/export_connectivity.py . [out]
"""
import csv
import glob
import json
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from spec import injection_id, name_injections  # noqa: E402


def load_papers(root):
    docs = []
    for f in sorted(glob.glob(os.path.join(root, "papers", "*.json"))):
        d = json.load(open(f, encoding="utf-8"))
        name_injections(d)                 # as compile.py: unnamed injections get their default Case
        docs.append(d)
    return docs


def atlas_levels(root, table, prefix):
    """CHARM / SARM: the sites of each level, from the key table of the atlas release."""
    levels = defaultdict(list)
    path = os.path.join(root, "atlases", table)
    if not os.path.exists(path):
        return levels
    for row in csv.DictReader(open(path, encoding="utf-8")):
        for col, v in row.items():
            m = re.match(r"Level (\d+)", col or "")
            a = re.search(r"\(([^)]*)\)\s*$", v or "")
            if m and a:
                site = f"{prefix}-{a.group(1)}"
                if site not in levels[int(m.group(1))]:
                    levels[int(m.group(1))].append(site)
    return levels


def hierarchy(root, docs):
    """{CHARM: {levels: {"1": [sites], ..., "6": [...]}, parent: {site: parent site}, level: {site: first level}}, SARM: ...,
    PHT00ctx: levels 5 (the map PHT00ctx) and 6 (the PHT00 sites inside its groups)}
    from the key tables: a row is a region's path from level 1 to 6; a region that is not subdivided
    further repeats at the deeper levels (so it is a site of each of them)."""
    known = {s["BrainSite"] for d in docs for s in (d.get("BrainMap") or {}).get("BrainSites") or []}
    out = {}
    for name, table, prefix in [("CHARM", "CHARM_key_table.csv", "JTSetal21"), ("SARM", "SARM_key_table.csv", "HGJetal21")]:
        path = os.path.join(root, "atlases", table)
        if not os.path.exists(path):
            continue
        levels, parent, first = defaultdict(list), {}, {}
        for row in csv.DictReader(open(path, encoding="utf-8")):
            path_sites = []
            for col, v in row.items():
                m, a = re.match(r"Level (\d+)", col or ""), re.search(r"\(([^)]*)\)\s*$", v or "")
                if m and a:
                    path_sites.append((int(m.group(1)), f"{prefix}-{a.group(1)}"))
            for i, (n, site) in enumerate(path_sites):
                if site not in known:
                    continue
                if site not in levels[n]:
                    levels[n].append(site)
                first[site] = min(first.get(site, n), n)
                up = next((s for _, s in reversed(path_sites[:i]) if s != site and s in known), None)
                if up and site not in parent:
                    parent[site] = up
        out[name] = {"levels": {str(n): v for n, v in sorted(levels.items())}, "parent": parent, "level": first}
    # PHT00ctx: two levels in two maps; level 5 the sites of the map PHT00ctx, level 6 the PHT00 sites inside them
    # (its InterMapRelations 'PHT00-x S PHT00ctx-group'); a PHT00 site that spans two groups has no parent
    ctx = pht00ctx(docs, known)
    if ctx:
        l5, parent = ctx
        l6 = [s for g in l5 for s in parent if parent[s] == g]
        out["PHT00ctx"] = {"levels": {"5": l5, "6": l6}, "parent": parent, "level": {**{s: 5 for s in l5}, **{s: 6 for s in l6}}}
    return out


def pht00ctx(docs, known):
    """PHT00ctx: (its level-5 sites, {level-6 site: its group}). Level 6 are the finest PHT00 areas in a group: a
    PHT00 area with a part in a group (PHT00-10, with 10d, 10m, 10v and 10(remainder)) is left out, so the regions
    of level 6 do not overlap; it still lies inside its group (its own relation), so it counts at level 5."""
    ctx = next((d for d in docs if d["TextID"] == "PHT00ctx"), None)
    if not ctx:
        return None
    l5 = [s["BrainSite"] for s in (ctx.get("BrainMap") or {}).get("BrainSites") or []]
    grouped = {r["BrainSite_A"]: r["BrainSite_B"] for r in ctx.get("InterMapRelations") or []
               if r.get("RelationCode") == "S" and r["BrainSite_B"] in l5 and r["BrainSite_A"] in known}
    # PHT00's own hierarchy (a part S its area, both in PHT00): an area with a grouped part is not finest
    has_part = {r["BrainSite_B"] for d in docs for r in d.get("InterMapRelations") or []
                if r.get("RelationCode") == "S" and r["BrainSite_A"] in grouped and r["BrainSite_B"] in grouped
                and r["BrainSite_A"].split("-", 1)[0] == r["BrainSite_B"].split("-", 1)[0] == "PHT00"}
    return l5, {s: g for s, g in grouped.items() if s not in has_part}


def atlases(root, docs):
    sites_of = {d["TextID"]: [s["BrainSite"] for s in (d.get("BrainMap") or {}).get("BrainSites") or []] for d in docs}
    known = {s for v in sites_of.values() for s in v}
    charm = atlas_levels(root, "CHARM_key_table.csv", "JTSetal21")
    sarm = atlas_levels(root, "SARM_key_table.csv", "HGJetal21")
    def entry(label, sites):
        missing = [s for s in sites if s not in known]
        if missing:
            print(f"warning: {label}: {len(missing)} sites not in any brain map, e.g. {missing[:3]}", file=sys.stderr)
        return {"label": label, "sites": [s for s in sites if s in known]}
    def csv_rows(name):
        path = os.path.join(root, "atlases", name)
        return list(csv.DictReader(open(path, encoding="utf-8"))) if os.path.exists(path) else []
    ctx = pht00ctx(docs, known)
    # PHT00sub, PHT00 for the subcortex: its sites that do not overlap the PHT00ctx groups: not in a group, without a part in one
    # (PHT00's own 'part S area' relations, at any depth: EL = ELC + ELR, ENT, 46, 5 span groups), and not isocortex
    grouped = {r["BrainSite_A"] for d in docs if d["TextID"] == "PHT00ctx" for r in d.get("InterMapRelations") or [] if r.get("RelationCode") == "S"}
    site_class = {s["BrainSite"]: s.get("SiteClass") for d in docs for s in (d.get("BrainMap") or {}).get("BrainSites") or []}
    parts = defaultdict(set)
    for d in docs:
        for r in d.get("InterMapRelations") or []:
            a, b = r["BrainSite_A"], r["BrainSite_B"]
            if r.get("RelationCode") == "S" and a.startswith("PHT00-") and b.startswith("PHT00-"):
                parts[b].add(a)
            elif r.get("RelationCode") == "L" and a.startswith("PHT00-") and b.startswith("PHT00-"):
                parts[a].add(b)

    # a group above level 5 in PHT00_sites_level5.csv spans level-5 groups (PHT00-EL: P4_ERh = mid_ERh + rostral_ERh)
    spans = {r["BrainSite"] for r in csv_rows("PHT00_sites_level5.csv") if r.get("group_level") and int(r["group_level"]) < 5}
    # PHT00-ENT, the entorhinal cortex as a whole: its parts (EC, ECL, EI, ELc, ELr, EOr, ER) are all in the ERh
    # groups, but PHT00 has no 'part S ENT' relations and the table no row for it; drop it by name until it has
    ACROSS_GROUPS = {"PHT00-ENT"}

    def overlaps(s, seen=()):
        return (s in grouped or s in spans or s in ACROSS_GROUPS
                or any(p not in seen and overlaps(p, seen + (s,)) for p in parts.get(s, ())))
    pht00_rest = [s for s in sites_of.get("PHT00", []) if not overlaps(s) and site_class.get(s) != "Area_IsoCtx"]
    pht00ctx_6 = [s for g in ctx[0] for s in ctx[1] if ctx[1][s] == g] if ctx else []
    charm5 = entry("CHARM level 5 (Jung et al. 2021)", charm[5])
    charm5["not_in_volume"] = [r["BrainSite"] for r in csv_rows("CHARM_level5.csv") if r.get("in_volume") == "no"]
    # the cortex of Paxinos et al. 2000 is PHT00ctx (levels 5 and 6); PHT00 itself is listed for the subcortex only
    return {
        "cortical": {
            "CHARM-5": charm5,
            "CHARM-6": entry("CHARM level 6 (Jung et al. 2021)", charm[6]),
            "M132": entry("M132 (Markov et al. 2014)", sites_of.get("MERetal14", [])),
            "PHT00ctx-5": entry("PHT00ctx level 5 (Paxinos et al. 2000 cortex, grouped like CHARM level 5)", sites_of.get("PHT00ctx", [])),
            "PHT00ctx-6": entry("PHT00ctx level 6 (the Paxinos et al. 2000 areas in those groups)", pht00ctx_6),
            "FV91": entry("Felleman & Van Essen 1991", sites_of.get("FV91", [])),
            "RM": entry("Regional map (Kötter & Wanke 2005)", sites_of.get("RM", [])),
        },
        "subcortical": {
            "SARM-5": entry("SARM level 5 (Hartig et al. 2021)", sarm[5]),
            "SARM-6": entry("SARM level 6 (Hartig et al. 2021)", sarm[6]),
            "PHT00sub": entry("PHT00 subcortex: amygdala, striatum, claustrum and other nuclei (Paxinos et al. 2000)", pht00_rest),
            "RM": entry("Regional map (Kötter & Wanke 2005)", sites_of.get("RM", [])),
        },
    }


def laminae(ls):
    """The laminar pattern(s) of a labelled site, or None."""
    pats = [l["Laminae"] for l in ls.get("Laminae") or [] if l.get("Laminae")]
    return ", ".join(pats) or None


def export_connectivity(docs):
    """Injections by ID and their labelled sites: everything a connectivity query needs, by name.
    labels: [injection ID, T|S, hemisphere of the label (I|C|?), labelled site, Density, EC, Laminae]
    Laminae: the laminar pattern(s) of the label (e.g. "333X22"; several joined by ", "), or null"""
    injections, labels = {}, []
    for d in docs:
        for m in d.get("Methods") or []:
            for i in m.get("Injections") or []:
                iid = injection_id(d["TextID"], i["Case"])
                injections[iid] = {
                    "Paper": d["TextID"], "Year": d.get("Year"), "Case": i["Case"], "BrainSite": i.get("BrainSite"),
                    "Tracer": m.get("TracerSubstance"), "EC": i.get("EC"), "Hemisphere": i.get("Hemisphere"),
                    "AffectedNeighbours": i.get("AffectedNeighbours"),
                    "Affected": [[a.get("BrainSite"), a.get("EC")] for a in i.get("AffectedSites") or []],
                    "SameAs": i.get("SameAs"),
                }
                for r in i.get("Results") or []:
                    for ls in r.get("LabelledSites") or []:
                        labels.append([iid, r.get("Terminal_vs_Soma"), r.get("Hemisphere"), ls.get("BrainSite"),
                                       ls.get("Density"), ls.get("EC"), laminae(ls)])
    return {"injections": injections, "labels": labels}


def relations_of(docs):
    return [[r.get("BrainSite_A"), r.get("RelationCode"), r.get("Corrected_RelationCode"), r.get("BrainSite_B"),
             d["TextID"], r.get("PDC_Relation")] for d in docs for r in d.get("InterMapRelations") or []]


def bibliography(docs):
    """{TextID: {type: article|incollection|book, authors: ["Last, FM", ...], year, title, and when known
    journal, volume, number, pages, doi, pmid, editors, booktitle, publisher, address, isbn}}"""
    out = {}
    for d in docs:
        kind = {"J": "article", "C": "incollection", "B": "book"}.get(d.get("Journal_Chapter_Book"), "misc")
        e = {"type": kind, "authors": d.get("Authors") or [], "year": d.get("Year"), "title": d.get("Title")}
        ja, ch, bk = d.get("JournalArticle") or {}, d.get("BookChapter") or {}, d.get("Book") or {}
        for k, v in [("journal", ja.get("Journal")), ("volume", ja.get("Volume")), ("number", ja.get("Number")),
                     ("pages", ja.get("Pages") or ch.get("Pages")), ("pmid", ja.get("PMID")),
                     ("doi", ja.get("DOI") or ch.get("DOI") or bk.get("DOI")), ("editors", ch.get("Editors")),
                     ("booktitle", bk.get("Title_Book")), ("publisher", ch.get("Publisher") or bk.get("Publisher")),
                     ("address", bk.get("Place")), ("isbn", ch.get("ISBN") or bk.get("ISBN"))]:
            if v not in (None, ""):
                e[k] = str(v) if k != "pmid" else v
        out[d["TextID"]] = e
    return out


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(root, "build", "connectivity")
    os.makedirs(out, exist_ok=True)
    docs = load_papers(root)
    dump = lambda name, obj: json.dump(obj, open(os.path.join(out, name), "w", encoding="utf-8"),
                                       ensure_ascii=False, separators=(",", ":"))
    rels = relations_of(docs)
    dump("relations.json", rels)
    dump("atlases.json", atlases(root, docs))
    conn = export_connectivity(docs)
    dump("connectivity.json", conn)
    dump("bibliography.json", bibliography(docs))
    dump("hierarchy.json", hierarchy(root, docs))
    print(f"connectivity: {len(rels)} relations, {len(conn['injections'])} injections, {len(conn['labels'])} labelled sites")


if __name__ == "__main__":
    main()
