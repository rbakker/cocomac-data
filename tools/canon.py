"""The canonical text of a paper document: keys in schema order (as the editor writes them),
whole numbers as integers, 2-space indent, UTF-8, final newline. Every tool that writes a
paper uses this, so a file saved unchanged by the editor stays byte-identical.

    python tools/canon.py .        # rewrite every paper in canonical form
"""
import glob
import json
import os
import sys

_schema = None


def schema(root="."):
    global _schema
    if _schema is None:
        _schema = json.load(open(os.path.join(root, "schema", "paper.schema.json"), encoding="utf-8"))
    return _schema


def _resolve(s, defs):
    return defs[s["$ref"].split("/")[-1]] if isinstance(s, dict) and "$ref" in s else s


def ordered(obj, s, defs):
    s = _resolve(s, defs)
    if isinstance(obj, list):
        return [ordered(x, s.get("items") if isinstance(s, dict) else None, defs) for x in obj]
    if isinstance(obj, float) and obj.is_integer():
        return int(obj)
    if not isinstance(obj, dict):
        return obj
    props = (s or {}).get("properties", {})
    out = {}
    for k in props:
        if k in obj and obj[k] is not None:
            out[k] = ordered(obj[k], props[k], defs)
    for k in obj:
        if k not in out and obj[k] is not None:
            out[k] = ordered(obj[k], None, defs)
    return out


def text(doc, root="."):
    sc = schema(root)
    d = ordered(doc, sc, sc["$defs"])
    return json.dumps({"$schema": "../schema/paper.schema.json", **d}, indent=2, ensure_ascii=False) + "\n"


def write(path, doc, root="."):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text(doc, root))


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    n = 0
    for p in sorted(glob.glob(os.path.join(root, "papers", "*.json"))):
        t = open(p, encoding="utf-8").read()
        new = text(json.loads(t), root)
        if new != t:
            open(p, "w", encoding="utf-8").write(new); n += 1
    print(f"{n} papers rewritten in canonical form")
