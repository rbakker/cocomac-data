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
# static hosts have no directory listing: readers use papers/index.json
python - "$OUT" <<'PY'
import json, os, subprocess, sys
out = sys.argv[1]
names = sorted(n for n in os.listdir(os.path.join(out, "papers")) if n.endswith(".json"))
json.dump(names, open(os.path.join(out, "papers", "index.json"), "w"), indent=0)
sha = os.environ.get("GITHUB_SHA") or subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
date = subprocess.run(["git", "log", "-1", "--format=%cI", sha], capture_output=True, text=True).stdout.strip()
json.dump({"sha": sha, "date": date}, open(os.path.join(out, "build", "commit.json"), "w"))
print(f"{len(names)} papers, commit {sha[:7]} ({date})")
PY
cat > "$OUT/index.html" <<'HTML'
<!DOCTYPE html><meta charset="utf-8"><title>CoCoMac data</title>
<h1>CoCoMac data</h1>
<p>Files published from <a href="https://github.com/rbakker/cocomac-data">rbakker/cocomac-data</a>
(<a href="build/commit.json">commit</a>), read by <a href="https://cocomac.org/editor/">the paper editor</a>
and the services of <a href="https://cocomac.org/">cocomac.org</a>.</p>
<ul><li><a href="papers/index.json">papers/</a>: one JSON document per publication</li>
<li><a href="schema/paper.schema.json">schema/paper.schema.json</a></li>
<li>vocabulary/, figures/</li>
<li><a href="build/cocomac-db/datapackage.json">build/cocomac-db/</a>: the compiled relational tables (CSV) and brainsites.json</li></ul>
HTML
touch "$OUT/.nojekyll"
