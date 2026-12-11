"""Flatten an OrcaSlicer user preset through its system parents.

The OrcaSlicer command line cannot resolve a user preset's `inherits` chain
(it reports "Preset was not found in the loaded bundle"). This merges the
system parents from %APPDATA%\\OrcaSlicer\\system, overlays the user preset,
and drops `inherits`, which is how presets/cr10spro-pla/ was made.

    python tools/flatten_orca_preset.py machine  USER.json OUT.json
    python tools/flatten_orca_preset.py process  USER.json OUT.json
    python tools/flatten_orca_preset.py filament USER.json OUT.json

USER.json must be a preset OrcaSlicer itself wrote (from
%APPDATA%\\OrcaSlicer\\user\\default\\<type>\\, or exported from the GUI).
Never assemble one by hand. Afterwards, slice once and diff the G-code's
CONFIG_BLOCK against a GUI-sliced job from the same presets.
"""
import glob
import json
import os
import sys

SYS = os.path.expandvars(r"%APPDATA%\OrcaSlicer\system")


def index():
    idx = {}
    for fn in glob.glob(os.path.join(SYS, "**", "*.json"), recursive=True):
        try:
            d = json.load(open(fn, encoding="utf-8"))
        except Exception:
            continue
        if isinstance(d, dict) and "name" in d and "type" in d:
            idx.setdefault((d["type"], d["name"]), fn)
    return idx


def chain(idx, t, name):
    d = json.load(open(idx[(t, name)], encoding="utf-8"))
    base = chain(idx, t, d["inherits"]) if d.get("inherits") else {}
    base.update(d)
    return base


def main():
    t, src, dst = sys.argv[1:4]
    u = json.load(open(src, encoding="utf-8"))
    full = chain(index(), t, u["inherits"]) if u.get("inherits") else {}
    full.update(u)
    full.pop("inherits", None)
    full["from"] = "User"
    full["type"] = t
    full["name"] = u["name"]
    json.dump(full, open(dst, "w", encoding="utf-8"), indent=4)
    print(f"{dst}: {len(full)} keys")


if __name__ == "__main__":
    main()
