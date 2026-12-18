"""The structure of a CoCoMac paper document: which table nests where.

One description serves the schema generator, the migration and the compiler.

A Node is one relational table seen as an object in the document:
  parent   the column holding the parent row's ID (dropped from the object;
           the compiler fills it in from the nesting)
  refs     ID columns replaced by a name reference:
           column -> (document key, vocabulary)
  text     columns that duplicate a reference as free text (InterMapRelations):
           column -> (document key, reference key); kept only where the text
           differs from the referenced name
  order    column the children are sorted by (default: ID)
  position column whose value is the 1-based array position; kept only where it
           differs from the actual position
  children document key -> (Node, "one" | "many")

Every object keeps its row's "ID" (optional for new data: the compiler assigns one).
"""
import re



class Node:
    def __init__(self, table, parent=None, refs=None, text=None, order=None, position=None,
                 children=None, title=None, description=None):
        self.table = table
        self.parent = parent
        self.refs = refs or {}
        self.text = text or {}
        self.order = order
        self.position = position
        self.children = children or {}
        self.title = title or table
        self.description = description


SITE = "brainsites"

PAPER = Node("Literature", title="Publication", children={
    "Authors": ("list:authors", "list"),       # ["LastName, Initials", ...] in order; compiled into
                                              # Literature_Authors + Literature_LinkTable
    "JournalArticle": (Node("Literature_JournalArticles", parent="ID_Literature", title="Journal article"), "one"),
    "Book": (Node("Literature_Books", parent="ID_Literature", title="Book"), "one"),
    "BookChapter": (Node("Literature_BookChapters", parent="ID_Literature", title="Book chapter"), "one"),
    "BrainMap": (Node("BrainMaps", parent="ID_Literature", title="Brain map",
                      description="The parcellation this publication defines or uses",
                      children={
        "Delineation": (Node("BrainMaps_Delineation", parent="ID_BrainMap", title="Delineation"), "one"),
        "UnspecificAdoption": (Node("BrainMaps_UnspecificAdoption", parent="ID_BrainMap",
                                    title="Unspecific adoption"), "one"),
        "Methods": (Node("BrainMaps_Methods", parent="ID_BrainMap", title="Delineation method"), "many"),
        "BrainSites": (Node("BrainMaps_BrainSites", parent="ID_BrainMap",
                            refs={"ID_BrainMaps_BrainSiteAcronym": ("Acronym", "acronyms")},
                            title="Brain site"), "many"),
    }), "one"),
    "InterMapRelations": (Node("InterMapRelations", parent="ID_Literature",
                               refs={"ID_BrainSite_A": ("BrainSite_A", SITE),
                                     "ID_BrainSite_B": ("BrainSite_B", SITE)},
                               text={"BrainSite_A": ("BrainSite_A_text", "BrainSite_A"),
                                     "BrainSite_B": ("BrainSite_B_text", "BrainSite_B")},
                               title="Inter-map relation",
                               description="A statement in this publication relating two brain sites"), "many"),
    "Methods": (Node("Methods", parent="ID_Literature", title="Method", children={
        "Animals": (Node("Methods_Animals", parent="ID_Method", title="Animals", children={
            "Details": (Node("Methods_Animals_Details", parent="ID_Methods_Animals", title="Animal group"), "many"),
        }), "one"),
        "RadioactiveTracers": (Node("Methods_RadioactiveTracers", parent="ID_Method",
                                    title="Radioactive tracer"), "many"),
        "Injections": (Node("Injections", parent="ID_Method", refs={"ID_BrainSite": ("BrainSite", SITE)},
                            title="Injection", children={
            "AffectedSites": (Node("Injections_AffectedSites", parent="ID_Injection",
                                   refs={"ID_AffectedSite": ("BrainSite", SITE)},
                                   title="Affected site"), "many"),
            "Laminae": (Node("Injections_Laminae", parent="ID_Injection", title="Injection laminae"), "many"),
            "Coordinates": ("new:coordinates", "many"),
            "Results": (Node("LabelledSites_Descriptions", parent="ID_Injection", title="Result",
                             description="A description of the label found after this injection", children={
                "LabelledSites": (Node("LabelledSites_Data", parent="ID_Description",
                                       refs={"ID_BrainSite": ("BrainSite", SITE)},
                                       title="Labelled site", children={
                    "Laminae": (Node("LabelledSites_Data_Laminae", parent="ID_LabelledSites_Data",
                                     title="Label laminae"), "many"),
                    "Sublaminae": (Node("LabelledSites_Data_Sublaminae", parent="ID_LabelledSites_Data",
                                        title="Label sublamina"), "many"),
                    "QD_Lamina_Percent": (Node("LabelledSites_Data_QD_Lamina_Percent",
                                               parent="ID_LabelledSites_Data",
                                               title="Percentage of label per lamina"), "many"),
                    "QD_Site_Nbr": (Node("LabelledSites_Data_QD_Site_Nbr", parent="ID_LabelledSites_Data",
                                         title="Number of labelled neurons"), "one"),
                    "QD_Site_Percent": (Node("LabelledSites_Data_QD_Site_Percent", parent="ID_LabelledSites_Data",
                                             title="Percentage of label"), "one"),
                    "Pathway": ("new:pathway", "one"),
                }), "many"),
            }), "many"),
        }), "many"),
    }), "many"),
})

# Tables shared by all papers: one file each in vocabulary/
VOCABULARIES = {
    "codebook": "Abbreviations",
    "codebook_contexts": "Abbreviations_Context",
    "acronyms": "BrainMaps_BrainSiteAcronyms",
    "tracers": "Methods_TracerSubstances",
    "siteclasses": "BrainMaps_BrainSites_SiteClasses",
    "sitetypes": "BrainMaps_BrainSites_SiteTypes",
}
# the key a reference to a vocabulary uses
VOCABULARY_KEY = {"acronyms": "Key", "tracers": "Abbreviation"}


def nodes(node=PAPER):
    """Every Node of the tree (not the new: fields)."""
    yield node
    for child, _ in node.children.values():
        if isinstance(child, Node):
            yield from nodes(child)


# Columns that cocomac-db does not have yet, added after the given column of its table (gen_schema.py and
# compile.py both apply them, so the schema and the compiled package agree). Dec 2026: persistent identifiers.
EXTRA_COLUMNS = {
    "Literature_JournalArticles": ("PMID", [
        {"name": "DOI", "type": "string", "description": "DOI, without the https://doi.org/ prefix"}]),
    "Literature_Books": ("ID", [
        {"name": "DOI", "type": "string", "description": "DOI, without the https://doi.org/ prefix"},
        {"name": "ISBN", "type": "string", "description": "ISBN-13 with hyphens, e.g. 978-3-318-05331-9"}]),
    "Literature_BookChapters": ("ID", [
        {"name": "DOI", "type": "string", "description": "DOI of the chapter (or of the book), without the https://doi.org/ prefix"},
        {"name": "ISBN", "type": "string", "description": "ISBN-13 of the book, with hyphens"}]),
    "Injections": ("ID", [
        {"name": "Case", "type": "string",
         "description": "the injection's name, unique within its paper: as the paper names it ('Case 3', 'M131LH'), "
                        "else tracer-site#n, e.g. FB-PGm#1 (tools/name_injections.py fills it in). Elsewhere the "
                        "injection's ID is <paper>-<Case>, spaces as one _ (BP89-Case_3); the same Case in two papers means nothing"},
        {"name": "SameAs", "type": "string",
         "description": "the ID (<paper>-<Case>, spaces as one _) of this same injection (same animal, same tracer deposit) in an earlier "
                        "publication, which has no SameAs itself; explain the evidence in Comments"}]),
}


def injection_id(paper, case):
    """An injection's ID, used in SameAs: <paper>-<Case>, the Case trimmed and each run of spaces as one _
    ('Case 3' and 'Case  3' in BP89 -> BP89-Case_3). The editor (rbakker/cocomac, src/editor/editor.js, injId)
    does the same."""
    return f"{paper}-{re.sub(r'\s+', '_', case.strip())}"


def injection_case_name(tracer, site, taken):
    """The next free name tracer-site#n (site without its map's prefix) that is not in taken."""
    acr = site.split("-", 1)[1] if site and "-" in site else (site or "?")
    prefix = f"{tracer or '?'}-{acr}#"
    n = 1
    while f"{prefix}{n}" in taken:
        n += 1
    return f"{prefix}{n}"


def name_injections(doc):
    """Give every injection of a paper without a Case the next free one, in file order.
    Names are never reused or renumbered, so a name stays with its injection.
    Returns the injections that got a name; raises ValueError on a name used twice."""
    injs = [i for m in doc.get("Methods") or [] for i in m.get("Injections") or []]
    taken, ids = set(), set()
    for i in injs:
        t = i.get("Case")
        if t is not None:
            if injection_id("", t) in ids:         # 'Case 3' and 'Case  3' are the same injection ID
                raise ValueError(f"Case {t!r} is used by two injections")
            taken.add(t); ids.add(injection_id("", t))
    named = []
    for m in doc.get("Methods") or []:
        for i in m.get("Injections") or []:
            if i.get("Case") is None:
                i["Case"] = injection_case_name(m.get("TracerSubstance"), i.get("BrainSite"), taken)
                taken.add(i["Case"])
                named.append(i)
    return named


def with_extra_columns(table, fields):
    """fields (dicts with a "name") with EXTRA_COLUMNS[table] inserted after their anchor column"""
    if table not in EXTRA_COLUMNS:
        return fields
    after, extra = EXTRA_COLUMNS[table]
    names = [f["name"] for f in fields]
    extra = [e for e in extra if e["name"] not in names]
    i = names.index(after) + 1 if after in names else len(fields)
    return fields[:i] + extra + fields[i:]
