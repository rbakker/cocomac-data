#!/usr/bin/env python3
"""One-off cleanup of the migrated papers: legacy quirks of the MS Access / MySQL years.

    python tools/cleanup.py .            # rewrites papers/*.json, writes CLEANUP.md

Each rule is counted and reported; nothing else is touched. Rules:
  mojibake     double-encoded UTF-8 ("KÃ¶tter") decoded back ("Kötter")
  crlf         Windows line ends (CR LF, lone CR) -> LF
  empty        "" -> absent (NULL); the database kept both, without meaning
  code-case    a code in lower case -> upper case, where the upper case is a valid code
  code-variant spelling variants of SiteClass / SiteType -> the defined value; "null" -> absent
  access-true  BilateralUse_Tracer -1 (how MS Access stores "true") -> 1
  site-text    BrainSite_A_text / BrainSite_B_text (as-entered copies of the site name in
               inter-map relations) dropped where they differ from the name only in case
Left alone, listed in the report: the "$" / "$_" / "$_$" placeholders, and codes with no
valid upper-case form (e.g. EC "nu").
"""
import collections
import glob
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import canon  # noqa: E402
import re

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
schema = json.load(open(os.path.join(ROOT, "schema", "paper.schema.json"), encoding="utf-8"))
defs = schema["$defs"]

VARIANTS = {"Area_isoCtx": "Area_IsoCtx", "Area_isoCtx_2D": "Area_IsoCtx_2D", "Area_isoCtx_3D": "Area_IsoCtx_3D",
            "Nucleus_SubCtx_3D": "Nucl_SubCtx_3D"}
MOJIBAKE = re.compile("[ÃÂâ][\u0080-¿‘-›Œ-Ÿˆ˜]")


def demojibake(s):
    if not MOJIBAKE.search(s):
        return s
    for enc in ("cp1252", "latin-1"):
        try:
            t = s.encode(enc).decode("utf-8")
            if not MOJIBAKE.search(t):
                return t
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    # mixed text: repair run by run
    return re.sub("(?:[Â-ô][\u0080-¿‘-›Œ-Ÿˆ˜]+)+",
                  lambda m: _try(m.group(0)), s)


def _try(chunk):
    for enc in ("cp1252", "latin-1"):
        try:
            return chunk.encode(enc).decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass
    return chunk


def resolve(s):
    return defs[s["$ref"].split("/")[-1]] if "$ref" in s else s


def codes_of(ps):
    """The codes defined in the codebook for a field (not the "(not defined …)" ones)."""
    if "oneOf" not in ps:
        return None
    return {o["const"] for o in ps["oneOf"] if "const" in o and "not defined" not in o.get("title", "")
            and "(not in " not in o.get("title", "") and "MS Access" not in o.get("title", "")}


count = collections.Counter()
examples = {}
left = collections.Counter()


def note(rule, where, before, after):
    count[rule] += 1
    examples.setdefault(rule, f"`{where}`: {before!r} → {after!r}")


def clean(obj, s, where):
    s = resolve(s)
    for k in list(obj.keys()):
        if k == "$schema":
            continue
        ps = resolve(s["properties"][k])
        v, p = obj[k], f"{where}/{k}"
        if isinstance(v, dict):
            clean(v, ps, p)
            continue
        if isinstance(v, list):
            for i, x in enumerate(v):
                if isinstance(x, dict):
                    clean(x, ps["items"], f"{p}[{i}]")
                elif isinstance(x, str):           # a list of plain values, e.g. Authors (names, since Nov 2026)
                    t = demojibake(x).replace("\r\n", "\n").replace("\r", "\n")
                    if t != x:
                        note("mojibake", f"{p}[{i}]", x[:60], t[:60]); v[i] = t
            continue
        if k == "BilateralUse_Tracer" and v == -1:
            obj[k] = 1; note("access-true", p, v, 1); continue
        if not isinstance(v, str):
            continue
        if k in ("BrainSite_A_text", "BrainSite_B_text"):
            ref = obj.get(k[:-5])
            if ref is not None and v.lower() == ref.lower():
                del obj[k]; note("site-text", p, v, ref); continue
        t = demojibake(v)
        if t != v:
            note("mojibake", p, v[:60], t[:60]); v = t
        t = v.replace("\r\n", "\n").replace("\r", "\n")
        if t != v:
            count["crlf"] += 1; examples.setdefault("crlf", f"`{p}`"); v = t
        if v == "":
            note("empty", p, "", None); del obj[k]; continue
        valid = codes_of(ps)
        if valid is not None and v not in valid:
            if v.upper() in valid:
                note("code-case", p, v, v.upper()); v = v.upper()
            elif v in VARIANTS and VARIANTS[v] in valid:
                note("code-variant", p, v, VARIANTS[v]); v = VARIANTS[v]
            elif v == "null":
                note("code-variant", p, v, None); del obj[k]; continue
            else:
                left[(k, v)] += 1
        if v == "":
            note("empty", p, "", None); del obj[k]; continue
        obj[k] = v


files = sorted(glob.glob(os.path.join(ROOT, "papers", "*.json")))
changed = 0
for f in files:
    text = open(f, encoding="utf-8").read()
    d = json.loads(text)
    clean(d, schema, os.path.basename(f))
    new = canon.text(d, ROOT)
    if new != text:
        changed += 1
        with open(f, "w", encoding="utf-8") as fh:
            fh.write(new)

lines = ["# Cleanup of the migrated papers", "",
         f"`tools/cleanup.py`, run once on the 459 papers migrated from CoCoMac 2014 (snapshot 2014-10-22). "
         f"{changed} files changed. The 2014 export (cocomac-db) is unchanged and stays the archive.", "",
         "| rule | changes | example |", "|---|---|---|"]
for rule in ("mojibake", "crlf", "empty", "code-case", "code-variant", "access-true", "site-text"):
    lines.append(f"| {rule} | {count[rule]} | {examples.get(rule, '')} |")
KNOWN = {"-": "CoCoMac's 'not applicable' (no density / extent to qualify)",
         "S": "PDC_Relation S: relation generated by the SORT algorithm (see the ORT code)"}
lines += ["", "## Not in the codebook, left as they are", "", "| field | value | times | note |", "|---|---|---|---|"]
for (k, v), n in sorted(left.items(), key=lambda x: -x[1]):
    lines.append(f"| {k} | `{v}` | {n} | {KNOWN.get(v, '') if (v != 'S' or k == 'PDC_Relation') else ''} |")
with open(os.path.join(ROOT, "CLEANUP.md"), "w", encoding="utf-8") as fh:
    fh.write("\n".join(lines) + "\n")
print("\n".join(lines))
