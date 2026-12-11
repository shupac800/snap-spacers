# Example: NoiseTester Rev F board stack

This was the first use of the design (December 11, 2026). Four spacers join the MAIN board to the FILTER board. The original files are in `~/carlson/noiseTester/noise-fixture-ss-revF/spacers/`.

- **Holes:** KiCad `MountingHole_3.2mm_M3`, unplated, 3.2 mm drill.
  - MAIN: H9, H10, H11, H12.
  - FILTER: H5, H6, H7, H8.
- **Boards:** 1.6 mm (0.063 in) thick. MAIN's component side faces FILTER's rear side.
- **Gap:** 13/32 in (10.319 mm) between the facing surfaces.
- **Command:** with the defaults it reproduces the original geometry (same volume and extents) and slices at the newer 0.08 mm layer height:

  ```
  python make_spacer.py --hole 3.2 --board 0.063in --gap 13/32in --count 4 --name SPACER02 --slice
  ```

- **Clearance check:** `tools/kicad_hole_report.py --body 5.5` flags the courtyard of D1 at FILTER H6 as inside the body. This is a false alarm caused by the bounding box. The D1 pad is 3.9 mm away, so the 5.5 mm body clears it with its faces parallel to the board edges. Turned 45 degrees, the body's corners would reach both D1 and the R7 courtyard at MAIN H12.
- **Result of the first print:** SPACER01, PLA, 0.16 mm layers, CR-10S Pro.
  - Usable, and the supports broke off cleanly.
  - The layer lines were too coarse for a part this small, so the default is now 0.08 mm.

The two preview images in this folder are from the original model.
