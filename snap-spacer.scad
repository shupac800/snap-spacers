// Snap-in board-stack spacer, parametric.
// A square-section body sets the gap between two boards; a slotted snap pin
// at each end passes through a plain (unplated or plated) mounting hole and
// latches behind the board with a small barb.
//
// Units: mm. Spacer axis = X. Printed lying on a side face of the square body
// (z = -body_w/2 on the bed) so the prongs flex in the layer plane (Y).
//
// Inputs normally come from make_spacer.py via -D overrides. Every derived
// dimension is computed here and echoed as SPACERPARAM lines, so this file is
// the single source of truth for the geometry.
//
// part = "spacer"   one spacer, print orientation
//        "plate"    `count` spacers, print orientation
//        "assembly" one spacer between two board slabs (inspection only)
//        "section"  assembly cut at z = 0 (inspection only)

part      = "plate";
count     = 4;

// ---- interface (required) ---------------------------------------------------
hole_d    = 3.2;          // finished hole diameter (KiCad drill for NPTH;
                          // for a plated hole use the finished size, ~drill - 0.1)
board_t   = 1.6;          // thickness of board A (the +X end)
board_t2  = 0;            // thickness of board B (the -X end); 0 = same as A
gap       = 13/32*25.4;   // board-to-board face gap = shoulder-to-shoulder length

// ---- tunables: 0 means "derive from hole_d" -----------------------------------
body_w    = 0;            // square body width
catch_h   = 0;            // barb reach past the hole edge
relief    = 0;            // depth of the flex slots into each end of the body
clearance = 0.10;         // radial pin-to-hole clearance
preload   = 0.05;         // catch ramp meets the hole edge this far inside board_t
gap_out   = 0.40;         // free gap outside each prong plate
wall_min  = 0.85;         // outer body wall beside the prongs (auto body_w only)

// ---- derived ----------------------------------------------------------------
hole_r   = hole_d/2;
shank_r  = hole_r - clearance;
catch_   = catch_h > 0 ? catch_h : min(0.6, max(0.25, hole_d*3/32));
barb_off = catch_ + 0.05;            // barb arc centred this far outboard ...
barb_r   = hole_r - 0.05;            // ... so it is round and fits when closed
slot_w   = 2*barb_off + 0.5;         // prongs close barb_off each, 0.5 left
body_    = body_w > 0 ? body_w : 2*(shank_r + gap_out + wall_min);
relief_  = relief > 0 ? relief : min(1.25*hole_d, (gap - 2)/2);
board_b  = board_t2 > 0 ? board_t2 : board_t;
tip_r    = shank_r - 0.10;
// axial stations along one pin, measured from the shoulder, for board thickness bt
function catch_s(bt) = bt - preload - clearance;              // ramp start
function barb_s(bt)  = catch_s(bt) + (hole_r + catch_ - shank_r); // 45 deg ramp
function tip_s(bt)   = barb_s(bt) + 1.5*(hole_r + catch_ - tip_r); // ~34 deg lead-in
flat_z   = 0.9*shank_r;                            // pin top/bottom print flats

prong_y0 = slot_w/2;
prong_y1 = shank_r;
wall_y0  = prong_y1 + gap_out;
prong_t  = prong_y1 - prong_y0;
wall_t   = body_/2 - wall_y0;
core     = gap - 2*relief_;
strain   = 1.5*prong_t*barb_off/pow(relief_ + barb_s(min(board_t, board_b)), 2);

eps = 0.01;
$fn = 72;

module p(k, v) echo("SPACERPARAM", k, v);
p("hole_d", hole_d); p("board_t", board_t); p("board_t2", board_b);
p("gap", gap); p("count", count);
p("body_w", body_); p("catch", catch_); p("relief", relief_);
p("clearance", clearance); p("shank_d", 2*shank_r); p("slot_w", slot_w);
p("barb_max_d", 2*(hole_r + catch_));
p("catch_s", catch_s(board_t)); p("barb_s", barb_s(board_t)); p("tip_s", tip_s(board_t));
p("protrusion", tip_s(board_t) - board_t);
p("board_min", catch_s(board_t)); p("board_max", barb_s(board_t) - 0.05);
p("protrusion2", tip_s(board_b) - board_b);
p("board2_min", catch_s(board_b)); p("board2_max", barb_s(board_b) - 0.05);
p("prong_t", prong_t); p("wall_t", wall_t); p("core", core);
p("strain", strain); p("half_diag", body_/sqrt(2));
p("pin_floor_z", body_/2 - flat_z);
p("overall_len", gap + tip_s(board_t) + tip_s(board_b));

assert(shank_r > 0 && board_t > 0 && board_b > 0 && gap > 0, "bad interface values");
assert(prong_t > 0.3, "prongs vanish: hole too small for this catch");
assert(wall_t > 0.3, "body_w too small for the prong slots");
assert(core > 0.5, "gap too short for the flex slots; set relief smaller");

// one prong cross-section in (y,z), for the +Y prong
module sect(r, off) {
    intersection() {
        translate([off, 0]) circle(r = r);
        translate([prong_y0, -flat_z]) square([hole_d + 5, 2*flat_z]);
    }
}
module slice(s, r, off) {
    translate([s, 0, 0]) rotate([90, 0, 90]) linear_extrude(eps) sect(r, off);
}
module prong(bt) {
    c = catch_s(bt); b = barb_s(bt); t = tip_s(bt);
    hull() { slice(-0.2, shank_r, 0); slice(c, shank_r, 0); }
    hull() { slice(c, shank_r, 0);    slice(b, barb_r, barb_off); }
    hull() { slice(b, barb_r, barb_off); slice(t, tip_r, 0); }
}
module pin(bt) { prong(bt); mirror([0, 1, 0]) prong(bt); }

// vertical (through-Z) slot with a round bottom, from x = x0 to past x1
module slot_cut(x0, x1, y0, y1) {
    w = y1 - y0;
    hull() {
        translate([x0 + w/2, (y0 + y1)/2, -body_]) cylinder(d = w, h = 2*body_);
        translate([x1, y0, -body_]) cube([1, w, 2*body_]);
    }
}
module end_cuts() {             // for the +X end
    x0 = gap/2 - relief_; x1 = gap/2;
    slot_cut(x0, x1, -prong_y0, prong_y0);
    slot_cut(x0, x1, prong_y1, wall_y0);
    slot_cut(x0, x1, -wall_y0, -prong_y1);
}

module spacer() {
    difference() {
        translate([-gap/2, -body_/2, -body_/2]) cube([gap, body_, body_]);
        end_cuts();
        mirror([1, 0, 0]) end_cuts();
        // mixed thicknesses: a dimple on the print-top face, in the solid core
        // on the B side, marks the end that goes into board B (board_t2)
        if (board_b != board_t)
            translate([-max(core/4, 0.6), 0, body_/2 - 0.4]) cylinder(d = 1.0, h = 1);
    }
    translate([ gap/2, 0, 0]) pin(board_t);
    translate([-gap/2, 0, 0]) mirror([1, 0, 0]) pin(board_b);
}

module board_slab(x, bt) {      // square of board around the hole, hole on axis
    s = body_ + 6;
    translate([x, 0, 0]) rotate([0, 90, 0]) difference() {
        translate([-s/2, -s/2, 0]) cube([s, s, bt]);
        translate([0, 0, -1]) cylinder(d = hole_d, h = bt + 2);
    }
}

// plate: columns along Y; wrap to a new column when the column passes ~150 mm
pitch_y = body_ + 6;
pitch_x = gap + tip_s(board_t) + tip_s(board_b) + 6;
per_col = max(1, floor(150/pitch_y));
if (part == "spacer") translate([0, 0, body_/2]) spacer();
if (part == "plate")
    for (i = [0:count - 1])
        translate([floor(i/per_col)*pitch_x, (i % per_col)*pitch_y, body_/2]) spacer();
if (part == "assembly") {
    spacer();
    color("green", 0.5) { board_slab(gap/2, board_t); board_slab(-gap/2 - board_b, board_b); }
}
if (part == "section") intersection() {
    union() {
        spacer();
        color("green") { board_slab(gap/2, board_t); board_slab(-gap/2 - board_b, board_b); }
    }
    sa = gap/2 + tip_s(board_t) + 1; sb = gap/2 + tip_s(board_b) + 1;
    sy = body_ + 8;                              // just the cut region, so
    translate([-sb, -sy/2, -body_]) cube([sa + sb, sy, body_]);   // --viewall frames it
}
