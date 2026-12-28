# Design notes: the form

![Three silhouettes at true scale](../hardware/cad/sketches/silhouettes.png)

**Chosen: S2, the browline, because it is the only one of the three that reads as eyewear, keeps an even rim, and gives the parts that need depth (sliders, depth sensor) the one place on a pair of glasses that is allowed to be deep.**

- S1, equal cuts all round: leaves 0.8 mm of rim at the lower nose corner. It does not build.
- S3, one visor over both eyes: 6 g of window, reads as a ski goggle, and puts the depth sensor behind a sheet with 5 mm of air, which ST's cover-glass note rules out without a gasket.

## Rules the shape follows
- **Three layers from the front.** A matt brow bar, two gloss lenses, a thin rim of 3.0 to 3.6 mm. Nothing on the face that is not one of them.
- **Everything hangs from one shadow line** under the brow: both lenses and the port of the depth sensor. The line runs like a trace: along the brow, down beside the lens, out at 45 degrees where the end piece meets the rim.
- **Only 45 degree cuts.** On the lens 2.2, 6.6 and 8.8 mm (1 : 3 : 4). The large one makes room for the nose, the middle one runs parallel to the camera mount behind it. The one other slope is the rising lower edge at the end of the temple.
- **The temples are the brow going on.** Same height (14.4 mm), same outer face, same 1 mm edge cut, 0.5 mm shadow gap at the joint. They fall 5 degrees towards the ears.
- **No screw is visible when the glasses are worn.** Five sit on the eye side, one inside each temple lid. The mark is debossed on the eye side of the bridge, 10 mm, where only the wearer sees it when the glasses are off.
- **The reset hole sits in the lower edge.** 1.2 mm, in the middle of the 45 degree edge of the right temple, where the edge line hides it. The outer face stays plain. A hole of 1.5 mm would be wider than the edge.
- **One orange part**: the latch of the dock clip.
- The camera mount is a wedge that runs parallel to the lower 45 degree edge. Its sloped face looks at the eye. From the front it is hidden behind the rim.

## Size
144.6 mm wide, 45.3 mm tall. 8.55 mm from the lens to the eye-side face; the camera mounts stand 9.4 mm further back at the two lower temporal corners, behind the rim. Temples 14.4 x 7.8 mm. The measured list, with all gaps and masses, is `hardware/cad/reports/check.md`.

## What the shape costs
- The cover windows add 3.4 g and take 7.6 % of the light, uncoated.
- 62 g in total, most of it in front. The sliders, the lens plates and the front are 36 g of that and cannot move back.
- The temples are thick because the cells are 5 mm thick. A 3 mm cell would take 2 mm off.
