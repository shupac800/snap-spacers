# Snap-in board-stack spacers

These are 3D-printed spacers that hold two PCBs a set distance apart without screws. Each spacer has a square body, and the body's length sets the gap. At each end, a slotted pin snaps through a mounting hole and latches behind the board with a small barb. The project makes these spacers for any hole size, board thickness, and gap. A script builds the model, checks that it can be printed, slices it for the Creality CR-10S Pro, verifies the G-code, and can copy the job to the printer's card.

![assembly](examples/noisetester-revF/preview-iso.png)

The project started with the NoiseTester Rev F board stack (see [examples/noisetester-revF](examples/noisetester-revF/README.md)). That design printed well. The separate `~/pcb_spacer` folder holds an older, unrelated spacer design sliced for the Qidi.

## Quick start (for an agent)

1. **Get the inputs.** You need three things.
   - **Hole diameter.** For an unplated hole, use the drill size. For a plated hole, use the finished diameter, about 0.1 mm under the drill.
   - **Board thickness.** If the two boards differ, use `--board` for one and `--board2` for the other.
   - **Gap**, measured between the facing board surfaces.

   For KiCad boards, the hole report script prints the first two, plus anything near each hole. Run it with KiCad's Python. It only reads the board, so it is safe while KiCad is open.

   ```
   "C:\Program Files\KiCad\10.0\bin\python.exe" tools/kicad_hole_report.py BOARD.kicad_pcb [REF ...] --body 5.5
   ```

   Get the gap from David, the enclosure, or an assembly model. Don't guess it. Inches are fine: `13/32in`, `0.4in`, `10.3mm`, `10.3`.
2. **Build and check:**

   ```
   python make_spacer.py --hole 3.2 --board 1.6 --gap 13/32in --count 4 --name SPACER02
   ```

   - It prints the derived dimensions and any warnings.
   - It writes `jobs/<NAME>/`, which holds the plate STL, a single-spacer STL, `preview-iso.png`, `preview-section.png`, and `job.json` (every input, derived value, and check).
   - Look at the section preview before slicing.
3. **Check clearance on both boards.** Each board face that touches the spacer body needs a clear square of the body's width around the hole: no part bodies, tall pads, or courtyards inside it. Use `--body <body_w>` with the hole report to flag hits.
   - Courtyard hits use the bounding box and are often false alarms. Check close ones against the real pad or part outline.
   - If something is in the way, reduce `--body` (down to about `hole + 2.3`), or tell David.
4. **Slice (CR-10S Pro, PLA, 0.4 mm nozzle):** add `--slice`. It refuses a name whose G-code already exists. Every check must print `ok`.
5. **Put it on the card:** add `--card H:`. Confirm the drive letter first; on Loki it is usually G:, and it was H: in December 2026.
   - The script refuses a non-removable drive or an existing file, copies the job, and checks the SHA256.
   - Then eject the card:

     ```powershell
     (New-Object -ComObject Shell.Application).NameSpace(17).ParseName('H:').InvokeVerb('Eject')
     ```

   - Confirm with `Test-Path H:\`, which should return False.
   - Report the exact filename. David starts the print from the touchscreen.

Follow `~/3d/creality/cr-10s-pro/README.md` for the CR-10S Pro card and naming rules. The script applies them: a 1 to 8 character letter or digit stem, the `.gcode` extension, no overwrites, and a hash check.

For the **Qidi**, take the plate STL from `jobs/<NAME>/` and follow `~/3d/qidi/qidi_upload_workflow/README.md`, after reading `~/.claude/references/qidi.md`. The presets here are for the CR-10S Pro only. Keep the print rules below.

## Options

| Option | Default | Meaning |
|---|---|---|
| `--hole` | required | Finished hole diameter. |
| `--board` | 1.6 | Thickness of board A, or of both boards if `--board2` is not given. |
| `--board2` | same | Thickness of board B, when the two boards differ. Each pin is then sized for its own board, and a dimple on the body marks the B end. |
| `--gap` | required | Face-to-face gap between the boards, which equals the body length. |
| `--count` | 4 | Number of spacers on the plate. |
| `--name` | required | Job name, 1 to 8 letters or digits. It is also the G-code name on the card. |
| `--body` | derived | Width of the square body. |
| `--catch` | derived | How far the barb reaches past the hole edge. |
| `--relief` | derived | Depth of the flex slots into each end of the body. |
| `--clearance` | 0.10 | Radial clearance between pin and hole. |
| `--material` | pla | `pla` or `petg`. PETG sets the strain limit, but there is no PETG slicing preset yet. |
| `--slice` | off | Slice for the CR-10S Pro with `presets/cr10spro-pla/`. |
| `--layer` | 0.08 | Layer height. Must be a multiple of 0.04 mm, one full step of the CR-10S Pro Z axis. |
| `--air-gap` | 0.16 | Air gap to leave between the top of the supports and the bottom of the pins. |
| `--card` | none | Removable drive to copy the G-code to. |

## How the geometry is derived

All geometry is in `snap-spacer.scad`. The script passes values to it with `-D`, and the model echoes every derived value back as `SPACERPARAM` lines. Change the formulas only in the `.scad` file. With hole 3.2 mm, board 1.6 mm, and gap 10.32 mm, the formulas give exactly the original NoiseTester part.

| Quantity | Rule | M3 value (3.2 mm hole) |
|---|---|---|
| Pin diameter | hole minus 2 x clearance | 3.00 |
| Catch | hole x 3/32, limited to 0.25 to 0.6 | 0.30 |
| Barb | arc of radius (hole radius - 0.05), centred (catch + 0.05) outboard, so it fits the hole when squeezed closed | 3.80 max diameter |
| Centre slot | 2 x (catch + 0.05) + 0.5 | 1.20 |
| Catch ramp | 45 degrees, starting at (board - 0.05 - clearance) from the shoulder. The hole edge meets it 0.05 mm inside the board, which preloads the board against the body. | 1.45 to 1.85 |
| Boards it latches | from where the ramp starts to (full barb - 0.05) | 1.45 to 1.80 |
| Lead-in | about 34 degrees down to a tip radius of (pin radius - 0.1) | 1.0 mm past the board |
| Body | 2 x (pin radius + 0.4 outer gap + 0.85 wall) | 5.50 square |
| Flex slots | min(1.25 x hole, (gap - 2) / 2) deep | 4.00 |
| Pin flats | top and bottom at 0.9 x pin radius, so the pin prints with flat faces | pins start 1.40 above the bed |

Each pin's catch ramp, barb and tip positions are worked out from its own board's thickness, so each end of a mixed spacer fits its own board.

Insertion strain is estimated as 1.5 x t x d / L^2. Here t is the prong plate thickness, d is the closing distance (catch + 0.05), and L is the slot depth plus the distance from the shoulder to the barb. It uses the thinner board, which has the shorter prong and so the higher strain. It is a hand calculation that treats each prong as a cantilever, not a tested value. M3 at a 10.3 mm gap comes out at 1.4 %.

## Limits and warnings

The script warns, rather than stops, when any of these limits is exceeded:

- **Prong plate under 0.8 mm,** which is two 0.4 mm lines. This happens with holes smaller than about 3.0 mm; M2.5 gives 0.70 mm. To fix it, use a 0.2 to 0.25 mm nozzle, use `--catch 0.2`, or drill the holes larger.
- **Strain over 2 % for PLA or 3 % for PETG.** Short gaps cause this, because the flex slots have to get shorter. A 3.2 mm hole on a 6 mm gap with a 0.8 mm board gives 5 %. To fix it, use PETG, a smaller `--catch`, or accept that the spacer can only be inserted once.
  - The slots cannot run through the whole body, because the two halves would separate.
  - They cannot be turned 90 degrees at one end either, because those prongs would then bend across the layer lines.
- **Solid core between the slot ends under 1.5 mm.**
- **Spacer too long for the 300 mm bed** when printed lying down.

The model itself refuses impossible geometry with an OpenSCAD assert, and the script then stops.

## Printing rules (learned)

- **Orientation:** the plate STL is already oriented, lying on a side face of the body. The prongs then bend within the layer plane. Never print a spacer standing on end, because the prongs would bend across layer lines and snap.
- **Supports:** needed under the pins, on the build plate only, with the threshold at 40 degrees.
  - Orca's "remove small overhangs" must be off, or it deletes the pin supports. The preset already has it off.
  - The supports touch only the top and bottom flats of the pins, never the barb catch faces.
- **Air gap:**
  - **Setting vs. printed gap:** Orca's `support_top_z_distance` is not the printed gap. Where the pin floor falls relative to the slice planes shifts the actual gap by up to a layer: at 0.08 mm layers, a 0.16 mm setting printed no gap at all.
  - **What the script does:** it measures the real gap in the G-code, using the last support layer and the first overhang layer under the pins. It then corrects the setting and reslices until the gap matches `--air-gap`. `job.json` records the final setting.
  - **Target:** 0.16 mm, which released cleanly.
- **Layers:** 0.08 mm. SPACER01 at 0.16 mm was usable, but the layer lines were coarse for a part this small. 0.08 mm roughly doubles the print time, to about 48 minutes for four M3 spacers including a 5-minute bed soak that has since been removed (about 43 minutes without it).
- **Infill and walls:** 100 % infill and 4 walls, so the thin prong and wall plates print solid.
- **Material:** PLA works and is the CR-10S Pro default. PETG has more strain margin and a higher heat limit, so use it near hot parts or for repeated insertion. It needs a PETG preset first (see below).
- **Fit test:** for a new hole size, print `<name>-x1.stl` or a short run first.
  - If insertion is too stiff, try `--catch` 0.05 smaller.
  - If the pin binds in the hole, try `--clearance 0.15`.
  - If the boards rattle, try a 0.05 smaller `--board`; the ramp then preloads harder.

## Assembly

1. **Mixed board thicknesses:** the end nearer the dimple on the body goes into board B (`--board2`). A pin in the wrong board either won't latch (thin-board pin in the thick board) or rattles (thick-board pin in the thin board).
2. **Orientation:** keep the square faces parallel to the board edges. Turned 45 degrees, the body's corners reach the half-diagonal, which is 3.9 mm for M3, and may hit nearby parts.
3. **Alternate the slot directions:** set half the spacers with their slots along X and half along Y. Each spacer is stiff in one direction only, so mixing the directions braces the stack both ways.
4. **Order:** snap all the spacers into one board first. Then lower the other board onto all the pins and press near each hole until it clicks. For four M3 spacers, expect about 30 to 40 N in total.
5. **Removal:** pinch each pin's prongs together from the outside face while lifting.

## Slicer presets

`presets/cr10spro-pla/` holds David's Turtleini CR-10S Pro presets (machine, PLA process, generic PLA filament), flattened through their Creality system parents. The OrcaSlicer command line cannot resolve inherited user presets.

- **How they were made:** they came from Orca's own user preset files by way of `tools/flatten_orca_preset.py`, with three settings changed afterward:
  - `support_remove_small_overhang = 0`
  - `slowdown_for_curled_perimeters = 1`
  - `z_hop_types = Slope Lift`

  The last two match the GUI-sliced reference job CARAB01. On 2026-12-13 the 5-minute bed soak (`G4 S300`) was removed from the machine start G-code, after a no-soak CR-10S Pro print stuck fine. The slice check now rejects a soak.
- **What the script changes:** only the process fields `layer_height` and `support_top_z_distance`, and it writes the result to `jobs/<NAME>/presets-used/`. Never change the files under `presets/` by hand.
- **Settings they carry:** 220 C nozzle, bed 60 C for the first layer and 55 C after, no bed soak, a 4 mm outer brim, 4 walls, and 100 % gyroid infill.
- **Adding a material or printer:** in the OrcaSlicer GUI, save or export the presets for that material or printer. Flatten each one with the tool, add any settings that are needed, then slice once and compare the G-code CONFIG_BLOCK with a GUI-sliced job. Register the new folder in `PRESETS` in `make_spacer.py`. Do not assemble preset JSON by hand.

## Files

- `snap-spacer.scad`: the parametric model. Its `part` setting is `spacer`, `plate`, `assembly`, or `section`.
- `make_spacer.py`: builds, checks, slices, verifies, and copies to the card.
- `presets/cr10spro-pla/`: the flattened OrcaSlicer presets.
- `tools/kicad_hole_report.py`: lists hole positions and sizes and checks neighbors against the body.
- `tools/flatten_orca_preset.py`: flattens a user preset for the command line.
- `tools/plot_gcode.py`: shows support extrusion by layer and plots the toolpaths. Usage: `python tools/plot_gcode.py JOB.gcode out.png`.
- `examples/`: earlier jobs and what was learned from them.
- `jobs/`: build output, one folder per job name.

Requirements: OpenSCAD 2021.01 or later at `C:\Program Files\OpenSCAD`, OrcaSlicer 2.5.3 at `C:\Program Files\OrcaSlicer` with its data in `%APPDATA%\OrcaSlicer`, and Python 3. The hole report needs KiCad 10's Python.
