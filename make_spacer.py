"""Build, check and (optionally) slice snap-in board-stack spacers.

Typical use (see README.md):

    python make_spacer.py --hole 3.2 --board 1.6 --gap 13/32in --count 4 --name SPACER02
    python make_spacer.py --hole 3.2 --board 1.6 --board2 0.8 --gap 10 --name MIXED01
    python make_spacer.py ... --slice                 # CR-10S Pro PLA G-code
    python make_spacer.py ... --slice --card H:       # also copy to the microSD card

Outputs go to jobs/<NAME>/. The geometry lives in snap-spacer.scad; this
script only passes inputs to it, reads back the derived dimensions that the
model echoes, and applies the printability checks.
"""
import argparse
import ctypes
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
SCAD = os.path.join(HERE, "snap-spacer.scad")
OPENSCAD = r"C:\Program Files\OpenSCAD\openscad.com"
ORCA = r"C:\Program Files\OrcaSlicer\orca-slicer.exe"
ORCA_DATADIR = os.path.expandvars(r"%APPDATA%\OrcaSlicer")
PRESETS = {"pla": os.path.join(HERE, "presets", "cr10spro-pla")}
STRAIN_LIMIT = {"pla": 0.020, "petg": 0.030}
LINE_W = 0.4            # nozzle / extrusion width the checks assume
BED = 300.0             # CR-10S Pro bed, mm


def length(text):
    """'10.32', '10.32mm', '13/32in', '13/32"', '0.063in' -> mm."""
    t = text.strip().lower().replace(" ", "")
    unit = 1.0
    for suf, k in (("mm", 1.0), ("in", 25.4), ('"', 25.4)):
        if t.endswith(suf):
            t, unit = t[: -len(suf)], k
            break
    return float(Fraction(t)) * unit


def run_openscad(out, defs):
    args = [OPENSCAD, "-o", out]
    for k, v in defs.items():
        args += ["-D", f"{k}={json.dumps(v) if isinstance(v, str) else v}"]
    args.append(SCAD)
    r = subprocess.run(args, capture_output=True, text=True)
    log = r.stdout + r.stderr
    if r.returncode != 0 or "ERROR" in log or "Assertion" in log:
        sys.exit(f"OpenSCAD failed for {out}:\n{log}")
    return log


def parse_params(log):
    p = {}
    for m in re.finditer(r'ECHO: "SPACERPARAM", "(\w+)", ([-\d.e]+)', log):
        p[m.group(1)] = float(m.group(2))
    return p


def checks(p, material):
    warn = []
    lim = STRAIN_LIMIT[material]
    if p["prong_t"] < 2 * LINE_W:
        warn.append(f"prong plate {p['prong_t']:.2f} mm is under two 0.4 mm lines; "
                    "use a smaller nozzle, a larger hole, or a smaller --catch")
    if p["wall_t"] < 2 * LINE_W:
        warn.append(f"outer body wall {p['wall_t']:.2f} mm is under two lines; raise --body")
    if p["strain"] > lim:
        warn.append(f"insertion strain {p['strain']*100:.1f}% exceeds {lim*100:.0f}% for "
                    f"{material.upper()}; lengthen --relief, reduce --catch, or use PETG")
    if p["core"] < 1.5:
        warn.append(f"solid core between the flex slots is only {p['core']:.2f} mm; "
                    "reduce --relief (raises strain) or accept a weaker body")
    if p["overall_len"] > BED - 20:
        warn.append("spacer is too long for the 300 mm bed lying down")
    return warn


def report(p, warn):
    two = abs(p["board_t2"] - p["board_t"]) > 1e-6
    boards = (f"{p['board_t']:.2f} + {p['board_t2']:.2f}" if two else f"{p['board_t']:.2f}")
    rows = [
        ("hole / board / gap", f"{p['hole_d']:.2f} / {boards} / {p['gap']:.3f} mm"),
        ("body (square)", f"{p['body_w']:.2f} mm, half-diagonal {p['half_diag']:.2f} mm"),
        ("pin / barb diameter", f"{p['shank_d']:.2f} / {p['barb_max_d']:.2f} mm "
                                f"(catch {p['catch']:.2f})"),
        ("boards it latches", f"{p['board_min']:.2f} to {p['board_max']:.2f} mm thick"
                              + (f" (end A); {p['board2_min']:.2f} to {p['board2_max']:.2f}"
                                 " mm (end B)" if two else "")),
        ("protrusion past board", f"{p['protrusion']:.2f} mm"
                                  + (f" (A), {p['protrusion2']:.2f} mm (B)" if two else "")),
        ("prong / wall plates", f"{p['prong_t']:.2f} / {p['wall_t']:.2f} mm"),
        ("flex slots / core", f"{p['relief']:.2f} mm deep, {p['core']:.2f} mm solid core"),
        ("insertion strain", f"{p['strain']*100:.2f} % (hand estimate)"),
        ("pins start above bed", f"{p['pin_floor_z']:.2f} mm (needs support)"),
        ("overall length", f"{p['overall_len']:.2f} mm"),
    ]
    for k, v in rows:
        print(f"  {k:24s} {v}")
    for w in warn:
        print(f"  WARNING: {w}")


def slice_cr10(job, name, stl, layer, top_gap, material):
    if material not in PRESETS:
        sys.exit(f"No {material.upper()} preset in presets/. Make one from an "
                 "OrcaSlicer-exported preset (see README) before slicing.")
    src = PRESETS[material]
    used = os.path.join(job, "presets-used")
    os.makedirs(used, exist_ok=True)
    paths = {}
    for t in ("machine", "process", "filament"):
        with open(os.path.join(src, t + ".json"), encoding="utf-8") as f:
            d = json.load(f)
        if t == "process":      # the only fields this script ever changes
            d["layer_height"] = f"{layer:g}"
            d["support_top_z_distance"] = f"{top_gap:g}"
        paths[t] = os.path.join(used, t + ".json")
        with open(paths[t], "w", encoding="utf-8") as f:
            json.dump(d, f, indent=4)
    tmp = tempfile.mkdtemp(prefix="orca-")
    r = subprocess.run([ORCA, "--datadir", ORCA_DATADIR, "--slice", "0",
                        "--arrange", "1", "--orient", "0",
                        "--load-settings", f"{paths['machine']};{paths['process']}",
                        "--load-filaments", paths["filament"],
                        "--outputdir", tmp, stl], capture_output=True, text=True)
    g = os.path.join(tmp, "plate_1.gcode")
    if r.returncode != 0 or not os.path.exists(g):
        sys.exit(f"OrcaSlicer failed (exit {r.returncode}):\n{r.stdout}\n{r.stderr}")
    out = os.path.join(job, name + ".gcode")
    shutil.move(g, out)
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def verify_gcode(path, pin_floor_z):
    text = open(path, encoding="utf-8", errors="replace").read()
    head = text.split("; CONFIG_BLOCK_START")[0]
    x = y = z = sup_z = 0.0
    typ = None
    zs = set()
    over = set()        # layers with downward-facing part surface (pin bottoms)
    for line in head.splitlines():
        if line.startswith(";TYPE:"):
            typ = line[6:].strip()
            continue
        m = re.match(r"G[01]\b([^;]*)", line)
        if not m:
            continue
        w = dict((a[0], float(a[1:])) for a in m.group(1).split() if a[0] in "XYZE")
        nx, ny, z = w.get("X", x), w.get("Y", y), w.get("Z", z)
        if w.get("E", 0) > 0 and (nx, ny) != (x, y):   # real extrusion, not a prime
            zs.add(round(z, 3))
            if typ and typ.startswith("Support"):
                sup_z = max(sup_z, round(z, 3))
            elif typ in ("Overhang wall", "Bridge") and z > 0.3:
                over.add(round(z, 3))
        x, y = nx, ny
    lh = float(re.search(r"^; layer_height = ([\d.]+)", text, re.M).group(1))
    first_pin = min((v for v in over if v > sup_z), default=None)
    air = round(first_pin - lh - sup_z, 3) if first_pin and sup_z else None

    def grab(pat):
        m = re.search(pat, text, re.M)
        return m.group(1).strip() if m else "?"
    res = {
        "estimated_time": grab(r"^; estimated printing time \(normal mode\) = (.*)$"),
        "filament_g": grab(r"^; total filament used \[g\] = (.*)$"),
        "layer_height": grab(r"^; layer_height = (.*)$"),
        "layers": len(zs),
        "max_z": max(zs) if zs else 0,
        "support_top_z": sup_z,
        "first_pin_layer": first_pin,
        "air_gap": air,
    }
    must = {
        "supports present": sup_z > 0,
        "air gap between supports and pins": air is not None and lh / 2 <= air <= 0.3,
        "supports end near the pin floor": 0 < sup_z <= pin_floor_z,
        "bed 60 C wait": "M190 S60" in head,
        "no bed soak": "G4 S300" not in head,
        "bed 55 C after layer 1": "M140 S55" in head,
        "nozzle 220 C": "M109 S220" in head,
    }
    return res, must


def to_card(gcode, card, name):
    drive = card.rstrip("\\/") + "\\"
    if ctypes.windll.kernel32.GetDriveTypeW(drive) != 2:
        sys.exit(f"{drive} is not a removable drive; not copying.")
    dst = os.path.join(drive, name + ".gcode")
    if os.path.exists(dst):
        sys.exit(f"{dst} already exists; pick another --name (never overwrite a job).")
    shutil.copyfile(gcode, dst)
    h = [hashlib.sha256(open(x, "rb").read()).hexdigest().upper() for x in (gcode, dst)]
    if h[0] != h[1]:
        sys.exit(f"HASH MISMATCH after copy to {dst}")
    return dst, h[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hole", required=True, help="finished hole diameter (mm, or e.g. 0.125in)")
    ap.add_argument("--board", default="1.6",
                    help="board thickness, e.g. 1.6, 0.8mm, 0.063in (default 1.6 mm)")
    ap.add_argument("--board2", default="0",
                    help="thickness of the other board if it differs (default: same as --board)")
    ap.add_argument("--gap", required=True, help="board face-to-face gap, e.g. 10.32 or 13/32in")
    ap.add_argument("--count", type=int, default=4)
    ap.add_argument("--name", required=True, help="job name: 1-8 letters/digits, e.g. SPACER02")
    ap.add_argument("--body", default="0", help="square body width (default: derived)")
    ap.add_argument("--catch", default="0", help="barb reach past hole edge (default: derived)")
    ap.add_argument("--relief", default="0", help="flex slot depth (default: derived)")
    ap.add_argument("--clearance", default="0.10", help="radial pin clearance (default 0.10)")
    ap.add_argument("--material", choices=["pla", "petg"], default="pla")
    ap.add_argument("--slice", action="store_true", help="slice for the CR-10S Pro")
    ap.add_argument("--layer", type=float, default=0.08,
                    help="layer height (default 0.08; 0.16 looked coarse)")
    ap.add_argument("--air-gap", type=float, default=0.16,
                    help="printed air gap between support top and pin floor "
                         "(default 0.16, released cleanly on SPACER01)")
    ap.add_argument("--card", help="copy the G-code to this removable drive, e.g. H:")
    a = ap.parse_args()

    if not re.fullmatch(r"[A-Za-z0-9]{1,8}", a.name):
        sys.exit("--name must be 1-8 ASCII letters or digits (CR-10S Pro card rule)")
    if a.card and not a.slice:
        sys.exit("--card needs --slice")
    if a.slice and round(a.layer / 0.04, 6) % 1:
        sys.exit("--layer must be a multiple of 0.04 mm (CR-10S Pro Z full step)")

    job = os.path.join(HERE, "jobs", a.name)
    if a.slice and os.path.exists(os.path.join(job, a.name + ".gcode")):
        sys.exit(f"jobs/{a.name}/{a.name}.gcode exists; pick a new --name")
    os.makedirs(job, exist_ok=True)

    defs = dict(hole_d=length(a.hole), board_t=length(a.board),
                board_t2=length(a.board2), gap=length(a.gap),
                count=a.count, body_w=length(a.body), catch_h=length(a.catch),
                relief=length(a.relief), clearance=length(a.clearance))

    stem = f"{a.name.lower()}"
    plate = os.path.join(job, f"{stem}-x{a.count}.stl")
    log = run_openscad(plate, dict(defs, part="plate"))
    run_openscad(os.path.join(job, f"{stem}-x1.stl"), dict(defs, part="spacer"))
    for view, cam in (("iso", "0,0,0,55,0,25,0"), ("section", "0,0,0,0,0,0,0")):
        part = "assembly" if view == "iso" else "section"
        subprocess.run([OPENSCAD, "-o", os.path.join(job, f"preview-{view}.png"),
                        "--imgsize=900,700", f"--camera={cam}", "--viewall",
                        "--autocenter", "--projection=o",
                        "-D", f'part="{part}"'] +
                       sum((["-D", f"{k}={v}"] for k, v in defs.items()), []) + [SCAD],
                       capture_output=True)
    p = parse_params(log)
    warn = checks(p, a.material)
    print(f"{a.name}: {a.count} spacer(s), {a.material.upper()}")
    report(p, warn)

    rec = {"name": a.name, "made": datetime.now().isoformat(timespec="seconds"),
           "inputs": defs, "material": a.material, "derived": p, "warnings": warn}

    if a.slice:
        # Orca's support_top_z_distance is not the printed air gap: where the
        # pin floor falls relative to the slice planes shifts it by up to a
        # layer. Slice, measure the real gap, correct the setting, reslice.
        top = a.air_gap
        for attempt in range(3):
            g = slice_cr10(job, a.name, plate, a.layer, top, a.material)
            res, must = verify_gcode(g, p["pin_floor_z"])
            air = res["air_gap"]
            if air is None or abs(air - a.air_gap) < 0.01:
                break
            print(f"  air gap {air} with support_top_z_distance {top:g}; reslicing")
            os.remove(g)
            top = round(top + a.air_gap - air, 3)
            if top <= 0:
                break
        rec["slice"] = dict(res, checks=must, layer=a.layer,
                            support_top_z_distance=top, air_gap_target=a.air_gap)
        print(f"  G-code {g}")
        print(f"    {res['layers']} layers at {res['layer_height']} mm, max Z {res['max_z']}, "
              f"{res['estimated_time']}, {res['filament_g']} g")
        print(f"    supports end at Z {res['support_top_z']}, first pin layer "
              f"{res['first_pin_layer']}, air gap {res['air_gap']} mm "
              f"(support_top_z_distance {top:g})")
        bad = [k for k, ok in must.items() if not ok]
        for k, ok in must.items():
            print(f"    {'ok  ' if ok else 'FAIL'} {k}")
        if bad:
            json.dump(rec, open(os.path.join(job, "job.json"), "w"), indent=2)
            sys.exit("G-code checks failed; not copying to a card.")
        if a.card:
            dst, h = to_card(g, a.card, a.name)
            rec["card"] = {"path": dst, "sha256": h}
            print(f"  copied to {dst}, SHA256 {h} matches. Eject the card next.")

    json.dump(rec, open(os.path.join(job, "job.json"), "w"), indent=2)
    print(f"  wrote {job}")


if __name__ == "__main__":
    main()
