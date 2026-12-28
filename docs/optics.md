# Optics: the Alvarez plate and the cover window

One plate design, used four times. All numbers on this page come from `hardware/cad/optics_check.py` (exact ray trace through all four plate surfaces) and are stored in `hardware/cad/reports/optics.json`. Nothing here has been measured on a real plate yet.

## The surface

Flat face at z = 0. Cubic face, in millimetres:

    t(x, y) = t0 + A (x^3 / 3 + x y^2) - D x + q1 x^5 + q2 x^3 y^2 + q3 x y^4

| | Surface A (the SPEC equation) | Surface B (optional) |
|---|---|---|
| t0 | 1.85 mm | 1.85 mm |
| A | 8.493e-4 /mm2 | same |
| D | 0.1191 (smallest thickness spread) | same |
| q1, q2, q3 | 0 | -6.232e-8, -3.930e-7, -3.458e-7 |
| Thickness, min / max | 0.91 / 2.79 mm at x = +11.8 / -11.8 | 0.89 / 2.81 mm |
| Steepest slope | 20.3 degrees, at the edge | 15.5 degrees |

Outline: superellipse |x / 21.5|^2.4 + |y / 14.8|^2.4 = 1, so 43.0 x 29.6 mm. Material: PMMA, n = 1.4906 at 589 nm, Abbe number 57.4. Mass 2.3 g.

Files: `hardware/cad/optic/alvarez_plate_A.step` and `_B.step` (the cubic is a single Bezier patch, so the STEP carries the equation itself, not an approximation), fine STL of both, and the sag tables `docs/sag_table_A.csv` and `docs/sag_table_B.csv` (1 mm grid, thickness and both slopes).

Placement. Rear plate of the left eye: flat face towards the eye, local +x towards the temple. Front plate: the same part turned over about its y axis. Right eye: both turned 180 degrees. The cubic faces look at each other, 0.70 mm apart. The front plate moves towards the nose for near.

## Why the gap is 0.70 mm and not 0.40 mm

The linear term D keeps the plate thin, but it also closes the gap in the middle by D x travel: 0.39 mm at 3.3 mm. With the 0.40 mm of the first SPEC the plates would touch at full near. With t0 = 1.85 mm and a gap of 0.70 mm the stack height stays the same and 0.31 mm is left at +3.3 mm.

## Power against travel (surface A)

| Travel, mm | Nominal, D | Ray trace, D | Optical centre, mm to the nose | Prism for a gaze straight ahead, prism dioptres | Smallest gap, mm |
|---|---|---|---|---|---|
| -0.3 | -0.25 | -0.29 | -0.17 | 0.01 | 0.62 |
| 0.0 | 0.00 | -0.04 | 0.00 | 0.00 | 0.70 |
| 0.5 | 0.42 | 0.39 | 0.23 | 0.01 | 0.64 |
| 1.0 | 0.83 | 0.81 | 0.48 | 0.04 | 0.58 |
| 1.5 | 1.25 | 1.23 | 0.74 | 0.09 | 0.52 |
| 2.0 | 1.67 | 1.65 | 0.99 | 0.16 | 0.46 |
| 2.5 | 2.08 | 2.08 | 1.24 | 0.26 | 0.40 |
| 3.0 | 2.50 | 2.50 | 1.49 | 0.37 | 0.35 |
| 3.3 | 2.75 | 2.76 | 1.64 | 0.45 | 0.31 |

- 0.846 D per mm. The zero sits 0.04 mm further out than the formula says, because light crosses the gap at an angle. Homing calibration takes that out.
- For a target at 0.4 m the line of sight crosses the lens 2.1 mm nasal of straight ahead. The optical centre is there to 0.6 mm, so the prism that is left is about 0.15 prism dioptres.
- On the lens axis the unwanted cylinder is zero at every travel. That axis points 8 degrees below the horizon, because the front leans. See the next table.

## Looking straight ahead

The front leans by 8 degrees, so a level gaze crosses the gap between the plates at 8 degrees. That acts like 0.1 mm of height between them and gives cylinder at 45 / 135 degrees.

| Gaze against the horizon | far, 0 D: cylinder | mid, 1.25 D | near, 2.5 D |
|---|---|---|---|
| 10 up | 0.41 | 0.38 | 0.39 |
| 5 up | 0.28 | 0.20 | 0.16 |
| **level** | **0.17** | 0.10 | 0.06 |
| 5 down | 0.06 | 0.04 | 0.02 |
| 8 down (lens axis) | 0.00 | 0.00 | 0.01 |
| 15 down | 0.14 | 0.15 | 0.17 |
| 20 down | 0.25 | 0.38 | 0.51 |

People look a few degrees down most of the time, so this is left as it is. If level gaze matters more, bond the front plate 0.05 mm higher in its carriage: that halves the value for level gaze at far.

## Off the axis

![Unwanted cylinder over the gaze field](img/alvarez_cylinder.svg)

Field that the printed border leaves open, seen from the centre of rotation of the eye: 28 degrees to each side, 22 degrees up and down from the lens axis. Against the horizon, with the lean: **19.7 degrees up, 24.2 degrees down**. The angles in the table count from the lens axis.

| Gaze within | Setting | A: power | A: worst cylinder | B: power | B: worst cylinder |
|---|---|---|---|---|---|
| 12 degrees | 0 D | -0.14 .. 0.12 | 0.26 | -0.13 .. 0.11 | 0.23 |
| | 1.25 D | 1.20 .. 1.39 | 0.27 | 1.13 .. 1.28 | 0.18 |
| | 2.5 D | 2.50 .. 2.69 | 0.31 | 2.41 .. 2.52 | 0.18 |
| 18 degrees | 0 D | -0.15 .. 0.24 | 0.54 | -0.13 .. 0.21 | 0.42 |
| | 1.25 D | 1.15 .. 1.69 | 0.87 | 0.98 .. 1.37 | 0.43 |
| | 2.5 D | 2.46 .. 3.20 | 1.24 | 2.16 .. 2.53 | 0.64 |
| 24 degrees | 0 D | -0.15 .. 0.61 | 1.36 | -0.13 .. 0.36 | 0.76 |
| | 1.25 D | 1.04 .. 2.66 | 2.69 | 0.74 .. 1.62 | 0.82 |
| | 2.5 D | 2.23 .. 4.81 | 4.13 | 1.67 .. 2.87 | 1.40 |
| Reading (6 to 18 down, 0 to 9 in) | 2.5 D | 2.48 .. 2.81 | 0.76 | 2.01 .. 2.48 | 0.88 |

What that means for the wearer:
- Sharp (cylinder under 0.25 D) in a cone of about 10 degrees around the line of sight. That is the normal weakness of a plain Alvarez pair with a real gap, and it is why the head turns with the eyes a little.
- Surface A gets worse towards the temple and stays good where people read, down and in. Surface B spreads the error evenly and costs reading power. **Build A first.** B costs the same to turn, and is the better choice if looking to the side at arm's length matters more than reading.
- Colour: 0.04 D between blue and red at 2.5 D. Not visible.

## Tolerances to ask for

| Quantity | Value | Reason (at 2.5 D) |
|---|---|---|
| Form error of the cubic face | 5 um peak to valley over the outline, 1 um over any 6 mm | 1 um of sag over a 4 mm pupil is about 0.25 D |
| Roughness | 5 nm rms or better | haze |
| Thickness t0 | +-0.05 mm | only moves the gap: 0.005 D per 0.1 mm |
| Flat face to cubic axis, in y | 0.05 degree | vertical prism: 0.043 prism dioptres per plate, 0.17 if all four add up. 0.1 degree could reach 0.34, over the usual limit of 0.25. Or measure the four plates and pair equal ones left and right |
| Flat face to cubic axis, in x | 0.1 degree | 0.09 prism dioptres, sideways |
| Outline to cubic axis in y | +-0.05 mm | 0.1 mm of height between the two plates of an eye gives 0.17 D of cylinder |
| Outline to cubic axis in x | +-0.1 mm | 0.04 D per 0.05 mm, homing takes it out |
| Turn about z | +-0.5 degree | 0.02 D of cylinder |

Height is the critical one. In the glasses it is set by the four posts in the body, the bond gap in the carriage and the upper guide rod: printed parts add up to about +-0.2 mm. So the rear plate has 0.2 mm of room between its posts and is cured last, after lining up the pair on lines at 45 and 135 degrees (docs/assembly.md, step 11). A cross of level and upright lines does not show the error.

**The plates carry no mark, and turned by 180 degrees they still fit.** Edge thickness tells: 2.10 mm at the thick end, 1.60 mm at the thin end. Rear plate: thick end to the temple. Front plate: thin end to the temple.

## The cover window

1.0 mm clear cast PMMA, 47.5 x 33.2 mm, corners cut 2.2 / 2.2 / 6.6 / 8.8 mm, 1.7 g each, flush in the bezel with 0.2 mm around it. It keeps dust and fingers off the moving plate. A gloss black border is UV printed on the inner face; the opening in it is a superellipse, 35.6 x 26.8 mm. It hides the carriage, the camera corner and the rods.

- Cut lines: `hardware/cad/lens/cover_window_L.dxf`, `_R.dxf` and the same as SVG, 1:1.
- Border: `hardware/cad/lens/border_L_inner_face.svg` and `.pdf`, 1:1, already mirrored, because the inner face is the side that is printed. 0.4 mm of bleed over the edge, grey hairline = edge of the part, ticks 1 mm inside the page corners. Print two passes of black: a single pass is not opaque against a bright sky.
- Let the laser-cut parts rest at 70 degrees C for an hour before printing. Fresh cut edges of PMMA craze when UV ink or adhesive touches them.
- Power: none (flat and parallel). It moves the image by less than 0.1 mm.

| Light path | Air to PMMA surfaces | Transmission, uncoated | With AR (0.5 % per surface) |
|---|---|---|---|
| Two Alvarez plates | 4 | 85 % | 98 % |
| Plates and window | 6 | 79 % | 97 % |

Each bare surface reflects 3.9 %. The window alone costs 7.6 %. Reflections: the window's own double reflection is 0.15 % and lies on the image (parallel faces). The ghosts between the flat faces and the curved faces are spread by up to 20 degrees of slope and are as weak. The visible problem is the plain front reflection, as on any uncoated glasses. AR-coated PMMA sheet (sold for display covers, 1.0 and 1.5 mm) solves that for the window: worth it on the second build.

If the window is left out, everything else still works. The bezel then has an open seat.

## Where to get the plates

1. **Diamond turning, PMMA (what the files are for).** Any shop with a slow tool servo lathe can cut it: the sag is about 1.9 mm, the slope 20 degrees. Four plates fit on one blank holder. Expect a set-up charge and weeks, not days; ask for a quote with the STEP, the sag table and the tolerance table above. A published glass-moulded Alvarez pair of 45 mm aperture reached about 10 um peak to valley and 3 nm rms roughness ([NSF public access, 10097967](https://par.nsf.gov/servlets/purl/10097967)), so 5 um in turned plastic is a fair request, not a given.
2. **Plates from adjustable reading glasses, for the mechanism and the electronics.** Adlens glasses slide two polycarbonate plates per eye with a dial and started at about US$30 ([New Atlas review](https://newatlas.com/health-wellbeing/review-adlens-adjustables-glasses-change-focus-to-suit-the-user/)). Eyejusters covers +0.50 to +4.00 D at about $90 ([Core77](https://www.core77.com/posts/116264/Eyejusters-Self-Adjustable-Reading-Glasses)). Whether either is still sold was not checked. Their outline, thickness and dioptres per millimetre are not published: measure them.
3. **Printing or casting them yourself** will not give usable optics: 1 um matters.
4. **No optics at all:** `stl/plate_dummy.stl` is flat, has the right outline and 1.85 mm of thickness. Motion, homing, cameras and depth sensing can all be proven with it.

### If the plates are different

Change these in `hardware/cad/params.py` and run `build.py` and `check.py`:

| Measure on the bought plate | Parameter |
|---|---|
| Outline: half width, half height, corner fullness | `pl_a`, `pl_b`, `pl_n` |
| Thickness in the middle | `pl_t0` |
| Gap that the maker used between the plates | `pl_gap` |
| Travel for the wanted power (slide the pair over a line target) | `tr_far`, `tr_near` |
| Clear opening that stays covered over the travel | `ap_a`, `ap_b`, `bo_a`, `bo_b` |

`pl_A` only matters for the picture and the clearance between the plates; `check.py` prints that clearance. A plate that is cut down from a bigger lens needs its optical centre marked first: put it over graph paper, at zero shift the lines run straight everywhere.
