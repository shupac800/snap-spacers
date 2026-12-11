"""Report mounting holes and what sits near them on a KiCad board.

Run with KiCad's own Python (read-only; safe while KiCad has the board open):

    "C:\\Program Files\\KiCad\\10.0\\bin\\python.exe" tools/kicad_hole_report.py BOARD.kicad_pcb [REF ...] [--radius 8] [--body 5.5]

--body W flags each hit as inside or clear of a W mm square spacer body
whose faces are parallel to the board axes. With no REFs it reports every footprint whose library name contains
"MountingHole". For each hole it prints position, drill, plating, board
thickness, distance to the board edge bounding box, and every pad and
courtyard within --radius of the hole centre on each side.

Courtyard distances come from the courtyard's bounding box, so they are
conservative (too close) for round or rotated parts; check any hit that is
near the spacer body's half-width or half-diagonal against the real outline.
"""
import math
import sys

import pcbnew


def bbox_dist(bb, x, y):
    dx = max(pcbnew.ToMM(bb.GetX()) - x, 0, x - pcbnew.ToMM(bb.GetRight()))
    dy = max(pcbnew.ToMM(bb.GetY()) - y, 0, y - pcbnew.ToMM(bb.GetBottom()))
    return math.hypot(dx, dy), dx, dy


def main():
    args = sys.argv[1:]
    radius, body = 8.0, None
    for opt in ("--radius", "--body"):
        if opt in args:
            i = args.index(opt)
            v = float(args[i + 1])
            del args[i:i + 2]
            if opt == "--radius":
                radius = v
            else:
                body = v
    fn, refs = args[0], args[1:]
    b = pcbnew.LoadBoard(fn)
    print(f"== {fn}")
    print(f"board thickness {pcbnew.ToMM(b.GetDesignSettings().GetBoardThickness()):.3f} mm")
    ec = b.GetBoardEdgesBoundingBox()
    ex0, ey0 = pcbnew.ToMM(ec.GetX()), pcbnew.ToMM(ec.GetY())
    ex1, ey1 = pcbnew.ToMM(ec.GetRight()), pcbnew.ToMM(ec.GetBottom())
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    if not refs:
        refs = sorted(r for r, f in fps.items()
                      if "mountinghole" in str(f.GetFPID().GetLibItemName()).lower())
    for ref in refs:
        f = fps[ref]
        p = f.GetPosition()
        hx, hy = pcbnew.ToMM(p.x), pcbnew.ToMM(p.y)
        pad = f.Pads()[0]
        plated = pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH
        print(f"\n{ref} {f.GetFPID().GetLibItemName()} at ({hx:.3f}, {hy:.3f})"
              f" drill {pcbnew.ToMM(pad.GetDrillSize().x):.3f} mm"
              f" {'plated' if plated else 'unplated'}")
        print(f"  board edge: left {hx-ex0:.2f}  right {ex1-hx:.2f}"
              f"  top {hy-ey0:.2f}  bottom {ey1-hy:.2f}")
        hits = []
        for g in b.GetFootprints():
            if g.GetReference() == ref:
                continue
            side = "B" if g.IsFlipped() else "F"
            for pd in g.Pads():
                d, dx, dy = bbox_dist(pd.GetBoundingBox(), hx, hy)
                if d < radius:
                    hits.append((d, f"pad {g.GetReference()}.{pd.GetNumber()} side {side}"
                                    f" ({'SMD' if pd.GetAttribute()==pcbnew.PAD_ATTRIB_SMD else 'TH'})"
                                    f" dx {dx:.2f} dy {dy:.2f}", dx, dy))
            for lay, nm in ((pcbnew.F_CrtYd, "F"), (pcbnew.B_CrtYd, "B")):
                try:
                    cy = g.GetCourtyard(lay)
                except Exception:
                    continue
                if cy.OutlineCount() == 0:
                    continue
                d, dx, dy = bbox_dist(cy.BBox(), hx, hy)
                if d < radius:
                    hits.append((d, f"courtyard {g.GetReference()} side {nm}"
                                    f" (bbox) dx {dx:.2f} dy {dy:.2f}", dx, dy))
        for d, s, dx, dy in sorted(hits):
            flag = ""
            if body:
                flag = ("  INSIDE square body" if dx < body / 2 and dy < body / 2
                        else "  clears square body")
            print(f"  {d:5.2f} mm  {s}{flag}")
        if not hits:
            print(f"  nothing within {radius} mm")


if __name__ == "__main__":
    main()
