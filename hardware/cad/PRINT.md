# Print settings

Bambu Lab H2D, Bambu Studio. The STL files lie in print orientation, z = 0 is the bed. The 3MF plates in `3mf/` are plain: one object per part, laid out, no settings inside. Set these by hand. **One support: the ledge for the windows in `front_bezel`.** Everything else prints without.

## In this order
1. One `carriage` first. Measure its width: 45.2 mm is right. Shorter by 0.2 mm means 0.5 % of shrinkage: set it in the filament settings, then print the rest. The seats of the lenses and windows accept up to 0.5 %, the temples and the flex are happier with less.
2. The cells before the temple shells: room for 35.6 x 12.4 x 5.8 mm with the protection board.
3. The key that fits the head: `temple_key` up to 150 mm above the ears, `_splay_6` up to 157, `_splay_7` above.

The plates stay inside 285 x 285 mm around (150, 150). That fits both nozzles of the H2D (300 x 320) with a brim.

## Settings

| Part | Material | Nozzle | Layer | Walls | Infill | On the bed | Note |
|---|---|---|---|---|---|---|---|
| front_body | ASA black | 0.4 | 0.12 | 3 | solid | eye side | 10 mm mark bridges 0.4 mm deep; brim 3 mm |
| front_bezel | ASA black | 0.4 | 0.12, first 0.2 | 3 | solid | visible face | textured or satin plate gives the matt face; **support on, "on build plate only", gap 0.2 mm**: the ledge behind each window is 1.0 mm wide and starts in the air. The seat is open to the bed, so the support lifts out. Elephant foot compensation 0.15 |
| camera_mount L R (and trims) | ASA black | 0.2 | 0.08 | 3 | solid | rear face | 0.4 works, the window edge gets softer |
| carriage L R | ASA black | 0.2 | 0.08 | 2 | solid | lip | 0.2 pays here: 0.4 mm lip, bores, fork. The drive fin is a 2 mm overhang |
| slider_adapter L R | ASA black | 0.2 | 0.08 | 2 | solid | flat | print three, they are small |
| slider_tray L R | ASA black | 0.4 | 0.12 | 2 | solid | floor | |
| temple shells | ASA black | 0.4 | 0.16 | 3 | solid | outer face | same plate as the bezel for the same texture. Right one: the button prints on six webs of 0.5 mm, cut them with a knife; clear the 1.2 mm reset hole in the lower edge with a drill by hand |
| temple lids | ASA black | 0.4 | 0.16 | 3 | solid | outer face | |
| temple_key L R (and splay 6, 7) | PA6-CF or PAHT-CF | 0.4 hardened | 0.16 | 4 | solid | inner face | dry the filament; carries the whole temple |
| nose_pad S, L | TPU 85A to 95A black | 0.4 | 0.12 | 2 | 25 % gyroid | skin side | |
| ear_tip short, long | TPU 95A black | 0.4 | 0.16 | 3 | 40 % gyroid | flat | |
| dock_clip, dock_cover | ASA or PETG black | 0.4 | 0.16 | 3 | 40 % | back | cover: 9 mm bridge over the USB-C shell |
| dock_latch | PETG orange | 0.4 | 0.16 | 4 | solid | side | the only orange part. Not PLA: it must flex |
| plate_dummy (4) | PETG clear | 0.4 | 0.12 | 2 | solid | flat | |
| phantom_base, phantom_eye (2), rig_face, rig_base, travel_gauge | PLA | 0.4 | 0.2 | 3 | 15 % | as laid out | phantom_eye: the arm is solid, 5 walls |

- First fit check in PLA on one plate, then ASA (chamber 60 degrees C, let it cool inside: the front is long and flat).
- ASA shrinks by about 0.5 %: 0.7 mm over the width. See step 1.
- Screw holes print small: run a 1.3 mm drill through them by hand.
- The skin of the front is 1.0 mm. Solid means solid: no infill lines, or the LED windows show light between them.
- Skin contact: nose pads and ear tips in TPU, temples in ASA. Wash printed parts before wearing.
