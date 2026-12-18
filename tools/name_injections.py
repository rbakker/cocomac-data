#!/usr/bin/env python3
"""Give every injection without a Case the default name tracer-site#n, unique within the paper.
The injection's ID is then <paper>-<Case>, spaces as one _ (spec.injection_id), e.g. BP89-TAA-D46#2. When the paper names its cases
('Case 3', 'M131LH'), enter those instead; this tool only fills the gaps.

    python tools/name_injections.py .            # all papers
    python tools/name_injections.py . BP89 MERetal14

The site is the injection's BrainSite without its map's prefix (BP89-25 -> 25); n is the first
number not yet used for that tracer and site in the paper, counted in file order. Existing names
are kept, so a name stays with its injection whatever is edited, deleted or added later.
compile.py names unnamed injections the same way (in memory), so a pull request that adds
injections compiles either way; running this tool puts the names in the file.
"""
import glob
import json
import os
import sys

import canon
from spec import name_injections


def main():
    root, ids = sys.argv[1], sys.argv[2:]
    files = [os.path.join(root, "papers", f"{t}.json") for t in ids] or sorted(glob.glob(os.path.join(root, "papers", "*.json")))
    total = changed = 0
    for f in files:
        doc = json.load(open(f, encoding="utf-8"))
        try:
            named = name_injections(doc)
        except ValueError as e:
            sys.exit(f"{os.path.basename(f)}: {e}")
        if named:
            canon.write(f, doc, root)
            total += len(named)
            changed += 1
    print(f"named {total} injections in {changed} paper(s)")


if __name__ == "__main__":
    main()
