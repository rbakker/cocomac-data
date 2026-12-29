# CoCoMac data

CoCoMac (Collations of Connectivity data on the Macaque brain) as one JSON document per publication: the tract-tracing
injections, labelled sites and brain maps that the CoCoMac curators entered from the literature, and the relations
between the brain maps of different publications. These files are the master copy. The relational database
(`cocomac-db`) is compiled from them.

```
papers/          one document per publication: papers/<TextID>.json
vocabulary/      tables shared by all papers: acronyms, tracers, codebook, site classes and types
schema/          paper.schema.json, the JSON Schema of a paper (generated), and the table definitions of cocomac-db
tools/           the tools that change the papers, and the compiler
atlases/         the tables those tools read: brain maps of atlases and the relations stated in their publications,
                 curated relations, the relations inferred from registering atlases to NMT v2 sym, corrections;
                 the atlases fitted to NMT v2 sym, each with its anchor pairs, qc.json and README: CBCetal15/ (PHT00
                 as the Calabrese et al. 2015 labels), M132/, FV91/; PHT00ctx/ its label
                 volumes at levels 5 and 6
edits/           curated one-off changes that no table-driven tool makes, each with its reason
sources/         the three tables from core-nets.org (Kennedy lab) that tools/import_corenets.py reads
figures/         screenshots of figures documenting curated injection coordinates
```

## History

The first commit holds the papers as converted from CoCoMac's MySQL database (snapshot of 22 October 2014, with the
curators' corrections); that conversion is not part of this repository. Every later change to the papers is made
by a tool in `tools/` (reading its input from `atlases/` or `edits/`) or in the editor, and committed on its own, so
`git log papers/` is the full record of what changed since 2014 and why.

| commit | tool | what |
|---|---|---|
| clean-up | `cleanup.py` | encoding, line ends, empty strings, code case and variants, MS Access's -1, duplicated site names ([CLEANUP.md](CLEANUP.md)) |
| placeholders | `remove_placeholders.py` | the data-entry placeholders `$`, `$_`, `$_$` removed; 29 papers marked "incomplete" |
| tracers | `apply_tracers.py` | 55 tracer names → 40 tracers with direction and class |
| M132 | `import_m132.py` | Markov et al. 2014 (`MERetal14`) with the M132 brain map, 91 areas |
| core-nets | `import_corenets.py` | the Kennedy lab's injections: MERetal14 and Froudist-Walsh et al. 2021 (`FBDetal21`) |
| CHARM, SARM | `make_atlas_papers.py` | Jung et al. 2021 (`JTSetal21`) and Hartig et al. 2021 (`HGJetal21`) with their hierarchies; `CHARM` and `SARM` hold the relations inferred by curators |
| SL12 | `make_sl12.py` | Saleem & Logothetis 2012 with the correspondences it states |
| stated relations | `apply_stated_relations.py` | the relations Markov et al. 2014 and 2011 state for the M132 map |
| SA03 | `make_sa03.py` | Suzuki & Amaral 2003 |
| bibliography | `apply_bibliography.py` | DOIs, PMIDs, ISBNs and corrected details (`edits/bibliography_2026-12.csv`) |
| corrections | `correct_relations.py` | relations corrected by a curator (`atlases/relation_corrections_2026-12.csv`) |
| SP06 | `make_sp06.py` | Schmahmann & Pandya 2006, *Fiber Pathways of the Brain*: 33 isotope cases with terminations and the fibre pathway of each, and the sources of its areas |
| PHT00 hierarchy | `add_pht00_hierarchy.py` | Paxinos et al.: undivided remainders and subdivisions inside their parent |
| spaces | `rename_spaced_acronyms.py` | no spaces in site names and acronyms |
| one-off edits | `apply_edits.py` | `edits/*.json`, each with its description |
| PHT00ctx | `make_pht00ctx.py` | Paxinos et al. 2000 cortex grouped like CHARM level 5, as a brain map of its own (`PHT00ctx`) |
| volume relations | `volume_relations.py`, `make_atlas_papers.py --stated-only` | CHARM/SARM regions related to PHT00, M132 and FV91 areas by the overlap of the fitted label volumes (PDC_Relation V) |

## PHT00ctx: Paxinos cortex in two levels

`papers/PHT00ctx.json` is a cortex-only hierarchical parcellation made from Paxinos et al. 2000, for use like CHARM
level 5 and 6. Level 5: the 83 sites of the map `PHT00ctx`, groups of Paxinos areas, each named after the CHARM-5
region it corresponds to (`PHT00ctx-area_46d`), though it keeps Paxinos's borders. Level 6: the Paxinos areas
themselves; every PHT00 site whose labels lie in one group is inside it (156 relations, PDC P), so relation chains reach
level 5 as they reach CHARM-5. PHT00-46, PHT00-5 and PHT00-EL span two groups and reach none. The grouping is
`atlases/PHT00_hierarchy.csv`; `atlases/PHT00ctx_key_table.csv` lists each label of the fitted volume with its
group; `atlases/PHT00ctx/` holds the label volumes of both levels in NMT v2 sym, both hemispheres (right = left + 2000,
as in CHARM), made from the PHT00 fit by `tools/pht00ctx_volumes.py`; they fall under the licence of that fit (`atlases/CBCetal15/README.md`). Subcortex, cerebellum, white matter and ventricles are not in it.

## Relations derived from the atlas volumes

The `CHARM` and `SARM` documents hold relations that no publication states, each marked by its `PDC_Relation`:
P for the anchor pairs of the registrations and the curated name relations, and **V** for relations measured as the
overlap of fitted label volumes in NMT v2 sym (`atlases/*_volume_relations.csv`, written by
`tools/volume_relations.py` from the atlas fits below and the CHARM + SARM volume). The sources are the
PHT00, M132 and FV91 areas and the PHT00ctx groups; the targets the CHARM/SARM regions of levels 4 to 6. For an area A
and a region R: identical when each holds at least 70% of the other (60% when their names match, as PHT00-46d and
area_46d), A inside R when R holds at least 70% of A (only the deepest such region; the hierarchy relations lead from
there upwards), R inside A when A holds at least 70% of R (only the largest such regions). No overlap relations. Within
one parcellation an area cannot lie in R and also contain a region outside R: then only the more plausible relation is
kept, identity first, else the larger share; the others are listed in `atlases/volume_relation_conflicts.csv`. The
shares are in the Comments. A query can include or leave out V relations as a whole.

Curation decisions behind these and the coverage counts are tables in `atlases/`: `volume_skip.csv` (areas whose
fitted volume is not used, with the reason), `PHT00_label_names.csv` (PHT00 sites named differently in the label
volume), `PHT00_hierarchy.csv` (the PHT00 labels grouped like CHARM; level N ~ CHARM level 5), `PHT00_sites_level5.csv`
(every PHT00 site with its level-5 group, `tools/pht00_level5.py`) and `CHARM_level5.csv` (the 92 level-5 regions; 88
have voxels in the fitted volume, the hippocampal formation is SARM's there, `tools/charm_level5.py`).

## Atlas fits to NMT v2 sym

Three atlases are fitted to NMT v2 sym by `tools/fit_label_volume.py`, which matches the atlas's labels to the NMT
cortex (and, for a whole hemisphere, brain) and pulls named areas onto CHARM and SARM regions (anchor pairs):

| folder | atlas | source | route |
|---|---|---|---|
| `atlases/CBCetal15` | PHT00 as the Calabrese et al. 2015 labels | their label volume and b0 MRI | whole hemisphere, affine from the MRI |
| `atlases/M132` | M132 (MERetal14) | its label volume (Scalable Brain Atlas) | cortex only, affine from the masks |
| `atlases/FV91` | FV91 | its Yerkes19 version | cortex only, through the Yerkes19 warp |

Each folder holds the fitted left hemisphere (`*_labels_in_NMTv2sym_left.nii.gz`, the atlas's own label values), its
ITK-SNAP table, the anchor pairs, `qc.json` (the settings of the run, which rerun it, and its quality) and a README
with the terms of use: free to use and redistribute, citing the sources listed there.
The source volumes, NMT v2 and the Yerkes19 warp come from their publishers and are not in this repository.
`tools/charm_sarm_volume.py` writes CHARM and SARM of an NMT v2 folder (sym or asym) as one volume (SARM + 1000), for
the left hemisphere or both (right = left + 2000), with its ITK-SNAP table; `volume_relations.py` uses it.

## Names, not numbers

Everything a person reads or writes refers to text identifiers: a paper by its `TextID` (`BP89`), a brain site by
its name (`BP89-25`, map code and acronym), an acronym and a tracer by their key in the vocabulary, a relation by
its two sites and the paper it is entered in, an injection by its paper and its `Case` (`BP89-TAA-D46#2`). The numeric `"ID"` fields exist for the
relational tables only: the 2014 objects and vocabulary rows keep their database IDs; anything added since has none
in the files, and `compile.py` numbers it for each build. Never cite them; new objects may get different numbers in
the next build. Nothing writes IDs into the files, so pull requests that each add objects don't conflict over them.

An injection's `Case` is its name within the paper: as the paper names it (`Case 3`, `M131LH`), or by default
`tracer-site#n` (site without its map's prefix, n counting repeats). It only has to be unique within the paper; the same
`Case` in two papers means nothing. `tools/name_injections.py` gives every injection without a `Case` the next free
default name (in file order), and `compile.py` does the same in memory; names are never reused or renumbered.

An injection that was published before (the same animal and tracer deposit, perhaps reanalysed) has `SameAs`: the
`<paper>-<Case>` of its first report, with the evidence in its `Comments`. Each report keeps its own data. `compile.py`
checks that the target exists, is in an earlier paper and has no `SameAs` itself. So far this holds for 39 FBDetal21
injections, first reported in MERetal14.

## Compiling

```
pip install jsonschema                                   # for validation while compiling
python tools/compile.py . --out build/cocomac-db
```

`compile.py` validates every document against the schema, resolves every name, checks that no ID is used twice, no
`Case` twice in a paper and every `SameAs`, and writes the relational package (`datapackage.json` and one CSV per table) to `--out`. It
never changes the papers or the vocabularies (`--no-write-ids` is accepted and has no effect). Compiled from the first commit (with `--legacy`), the package reproduces the 2014 tables cell for cell, apart from two later
design changes: authors as plain lists of names, and DOI and ISBN columns.

## A paper document

The tree follows the publication: bibliographic data and authors, its brain map with
sites, the inter-map relations it states, and its methods with injections and results.

```
Publication                    Literature
├─ Authors[]                   "LastName, Initials" in order → Literature_Authors + Literature_LinkTable
├─ JournalArticle | Book | BookChapter
├─ BrainMap                    BrainMaps
│  ├─ Delineation, UnspecificAdoption, Methods[]
│  └─ BrainSites[]             BrainMaps_BrainSites        Acronym → vocabulary/acronyms (Key)
├─ InterMapRelations[]         InterMapRelations           BrainSite_A, BrainSite_B → brain sites
└─ Methods[]                   Methods                     TracerSubstance → vocabulary/tracers (Abbreviation)
   ├─ Animals ─ Details[]
   ├─ RadioactiveTracers[]
   └─ Injections[]             Injections                  BrainSite → brain sites
      ├─ AffectedSites[], Laminae[]
      ├─ Coordinates[]         new: Injections_Coordinates (position in NMT v2, who placed it, from which figure)
      └─ Results[]             LabelledSites_Descriptions
         └─ LabelledSites[]    LabelledSites_Data          BrainSite → brain sites
            ├─ Laminae[], Sublaminae[], QD_Lamina_Percent[], QD_Site_Nbr, QD_Site_Percent
            └─ Pathway         new: LabelledSites_Data_Pathways (the fiber bundle)
```

- References are by **name**, not number: `"BrainSite": "PHT00-46d"`. Authors are a plain list,
  `"Authors": ["Barbas, H", "Pandya, DN"]`; the compiler builds the author tables from the lists.
  A brain site is defined in the `BrainMap` of exactly one paper, and can be used by all.
- Field names are CoCoMac's column names, so the tables and the documents read alike.
- A field that is absent is NULL. `"ID"` is the row's ID in cocomac-db; leave it out for new
  entries (and for new vocabulary rows). An injection is named by its `Case` (see above).
- `Position` (authors) and `BrainSite_A_text` / `BrainSite_B_text` (relations) appear only where
  they differ from the default, which is the list order and the site's own name.

## Connectivity on cocomac.org

`tools/export_connectivity.py` (run by `tools/build_site.sh`) publishes, in `build/connectivity/`, what the
connectivity services of cocomac.org need, by name: every inter-map relation as entered (both codes), the
atlases offered for grouping (CHARM and SARM levels 5 and 6 from the key tables, M132, PHT00, FV91, RM), and
the injections with their labelled sites. The website follows the relations through chains itself (QRT,
`src/lib/qrt.js` in rbakker/cocomac), so its rules are options there.

## Figures

An injection placed by hand (Injections > Coordinates) can carry a screenshot of the figure it
was read from. The image is a file, not inline JSON, stored once as PNG under the paper the
figure comes from:

- `figures/<TextID>/case-<label>_injection.png`, with the injection's `Case` in that paper (as that
  paper names it: "Case 25" -> `case-25`; `-2`, `-3` ... for a different image under the same name)
- `figures/<TextID>/<first 12 hex of its sha256>.png` otherwise

The coordinate records `figure` (e.g. "Fig. 5P-Q"), `figure_source` (the TextID, when not the
injection's own paper), `figure_page` and `figure_file`. `compile.py` refuses a missing file and
lists files no coordinate refers to. Add one with `tools/place_injection.py --figure-file`, or in
the editor: open the coordinate and paste (Ctrl+V) or drop the screenshot on its figure field.
The naming rule is in `tools/figures.py` and, the same, in the editor.

## The editor

The paper editor lives in the website repository ([rbakker/cocomac](https://github.com/rbakker/cocomac),
`public/editor/`) and runs at <https://cocomac.org/editor/>. It is driven by `schema/paper.schema.json`:
a new field or code in the schema appears in the editor without changing it.

- **View**: <https://cocomac.org/editor/?paper=BP89> reads the files that `.github/workflows/pages.yml`
  publishes from `main` (<https://rbakker.github.io/cocomac-data/>, built by `tools/build_site.sh`). The
  status line shows the commit it read. Save downloads the file.
- **Edit**: in Chrome or Edge, click **Open folder** and choose your clone of this repository. Save writes
  `papers/<TextID>.json` (and a vocabulary file if you added an author or acronym) into the clone;
  commit and open a pull request from there. A paper saved without changes is byte-identical, so the
  diff shows only real changes. `.github/workflows/check.yml` compiles every pull request.

The editor reads the brain site list from `build/cocomac-db/brainsites.json` (written by `compile.py`);
in a clone without a build it collects the sites from all papers when it starts.

## For other editors

The schema is meant to drive a form editor:

| in the schema | the editor shows |
|---|---|
| `oneOf: [{const, title}, …]` | a select box with labels (the CoCoMac codebook) |
| `"x-vocabulary": "brainsites"` | a searchable box over `build/cocomac-db/brainsites.json` (8,398 sites with full name, map and class), too many for a plain select |
| `"x-vocabulary": "acronyms"` / `"tracers"` | a searchable box over `vocabulary/acronyms.json` (by `Key`) / `tracers.json` (by `Abbreviation`) |
| `"x-format": "lines"` (Authors) | a text box, one entry per line |
| `"x-vocabulary-suggest": "tracers"` | a text field with suggestions from `vocabulary/tracers.json` |
| `"ID"`, `"x-table"` | hidden |
| `"required"` | the few fields a new entry must have |

Useful filters for the site boxes: in `InterMapRelations`, `BrainSite_A` is usually in the
paper's own map; for injections and labelled sites, the paper's own map and the maps it
relates to come first.

A new brain site, author or acronym is added where it belongs: a site in the paper's
`BrainMap`, an author or acronym in its vocabulary file. The editor should offer "new …"
next to the search box.

## Changing the schema

`schema/paper.schema.json` is generated: edit `tools/spec.py` (structure) or
`tools/gen_schema.py` (required fields, new fields), then

```
python tools/gen_schema.py schema/cocomac-db.datapackage.json schema/paper.schema.json papers
```

With the `papers` folder, a code the CoCoMac codebook doesn't define is offered only while
some paper still uses it.
