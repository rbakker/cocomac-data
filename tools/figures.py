"""Figure files of curated injection coordinates (figures/ in the cocomac-papers folder).

A figure is stored once, as PNG, under the paper it comes from:
  figures/<TextID>/case-<label>_injection.png    with the injection's Case ("Case 25" -> case-25);
                                                 -2, -3 ... when that name holds a different image
  figures/<TextID>/<first 12 hex of sha256>.png  otherwise
The same rule is implemented in the editor (rbakker/cocomac, public/editor/index.html, figureName).
"""
import hashlib
import io
import os
import re


def slug(label):
    s = re.sub(r"^\s*case\s*", "", str(label), flags=re.I)
    return re.sub(r"[^A-Za-z0-9.]+", "-", s).strip("-.") or "x"


def as_png(data):
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return data
    from PIL import Image
    out = io.BytesIO()
    Image.open(io.BytesIO(data)).save(out, "PNG")
    return out.getvalue()


def name(root, source, label, data):
    """The file name (relative to figures/) for PNG bytes `data`."""
    if not label:
        return f"{source}/{hashlib.sha256(data).hexdigest()[:12]}.png"
    base = f"{source}/case-{slug(label)}_injection"
    for k in range(1, 100):
        cand = base + ("" if k == 1 else f"-{k}") + ".png"
        p = os.path.join(root, "figures", cand)
        if not os.path.exists(p) or open(p, "rb").read() == data:
            return cand
    raise RuntimeError(f"too many figures named {base}")


def store(root, source, label, path):
    """Copy an image file into figures/ (as PNG); returns its name relative to figures/."""
    data = as_png(open(path, "rb").read())
    n = name(root, source, label, data)
    dest = os.path.join(root, "figures", n)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "wb") as f:
        f.write(data)
    return n
