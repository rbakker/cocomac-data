#!/usr/bin/env bash
# Assembles the static data site published on GitHub Pages, read by cocomac.org (the paper
# editor and the query services): schema, vocabularies, papers, figures and the compiled tables.
# Usage: tools/build_site.sh [out-dir]   (compiles into build/cocomac-db unless it is up to date)
set -euo pipefail
OUT="${1:-_site}"
if [ ! -f build/cocomac-db/brainsites.json ] || [ "${COMPILE:-1}" = 1 ]; then
  rm -rf build/cocomac-db
  python tools/compile.py . --out build/cocomac-db --no-write-ids
fi
rm -rf "$OUT"; mkdir -p "$OUT/build"
cp -r schema vocabulary papers figures "$OUT/"
cp -r build/cocomac-db "$OUT/build/"
# the atlas tables (key tables, curated, registration and volume relations, the PHT00 and CHARM level-5 lists),
# the fitted label volumes, their meshes and the NMT template (webm): the data packages for tractogram.observer that
# cocomac.org builds in the browser fetch them from here
mkdir -p "$OUT/atlases"
find atlases -type f \( -name "*.csv" -o -name "*.json" -o -name "*.txt" -o -name "*.nii.gz" -o -name "*.webm" -o -name "*.glb" \) | while read -r f; do
  mkdir -p "$OUT/$(dirname "$f")"; cp "$f" "$OUT/$f"
done
# static hosts have no directory listing: readers use papers/index.json
python - "$OUT" <<'PY'
import json, os, subprocess, sys
out = sys.argv[1]
names = sorted(n for n in os.listdir(os.path.join(out, "papers")) if n.endswith(".json"))
json.dump(names, open(os.path.join(out, "papers", "index.json"), "w"), indent=0)
sha = os.environ.get("GITHUB_SHA") or subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
date = subprocess.run(["git", "log", "-1", "--format=%cI", sha], capture_output=True, text=True).stdout.strip()
json.dump({"sha": sha, "date": date}, open(os.path.join(out, "build", "commit.json"), "w"))
# the list of papers with title, year and authors, for the paper list of the editor
cat = []
for n in names:
    d = json.load(open(os.path.join(out, "papers", n), encoding="utf-8"))
    au = d.get("Authors") or []
    cat.append({"TextID": d.get("TextID", n[:-5]), "Title": d.get("Title"), "Year": d.get("Year"),
                "Authors": au[0].split(",")[0] + (" et al." if len(au) > 2 else f" & {au[1].split(',')[0]}" if len(au) == 2 else "") if au else None})
json.dump(cat, open(os.path.join(out, "build", "catalog.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
# every injection by its ID (<paper>-<Case>, spaces as one _), for the editor's SameAs search box (unnamed ones named as compile.py does)
sys.path.insert(0, "tools")
from spec import injection_id, name_injections
inj = []
for n in names:
    d = json.load(open(os.path.join(out, "papers", n), encoding="utf-8"))
    name_injections(d)
    for m in d.get("Methods") or []:
        for i in m.get("Injections") or []:
            inj.append({"id": injection_id(d["TextID"], i["Case"]), "Paper": d["TextID"], "Case": i["Case"], "Year": d.get("Year"),
                        "BrainSite": i.get("BrainSite"), "Tracer": m.get("TracerSubstance"), "SameAs": i.get("SameAs")})
json.dump(inj, open(os.path.join(out, "build", "injections.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(f"{len(inj)} injections")
print(f"{len(names)} papers, commit {sha[:7]} ({date})")
PY
# inputs of the connectivity services of cocomac.org (relations, atlases, injections and labels, by name)
python tools/export_connectivity.py . "$OUT/build/connectivity"
cat > "$OUT/index.html" <<'HTML'
<!DOCTYPE html><meta charset="utf-8"><title>CoCoMac data</title>
<h1>CoCoMac data</h1>
<p>Files published from <a href="https://github.com/rbakker/cocomac-data">rbakker/cocomac-data</a>
(<a href="build/commit.json">commit</a>), read by <a href="https://cocomac.org/editor/">the paper editor</a>
and the services of <a href="https://cocomac.org/">cocomac.org</a>.</p>
<ul><li><a href="papers/index.json">papers/</a>: one JSON document per publication</li>
<li><a href="schema/paper.schema.json">schema/paper.schema.json</a></li>
<li>vocabulary/, figures/</li>
<li>atlases/: the atlas tables (key tables, curated, registration and volume relations, CHARM_level5.csv, PHT00_hierarchy.csv, PHT00_sites_level5.csv), the fitted label volumes in NMT v2 sym and the template</li>
<li><a href="build/catalog.json">build/catalog.json</a>: TextID, title, year and authors of every paper</li>
<li><a href="build/injections.json">build/injections.json</a>: every injection by its ID (&lt;paper&gt;-&lt;Case&gt;, spaces as one _), with site, tracer and SameAs</li>
<li>build/connectivity/: every inter-map relation (relations.json), the atlases offered for grouping (atlases.json), injections and labelled sites by name (connectivity.json); see tools/export_connectivity.py</li>
<li><a href="build/cocomac-db/datapackage.json">build/cocomac-db/</a>: the compiled relational tables (CSV) and brainsites.json</li></ul>
HTML
touch "$OUT/.nojekyll"
