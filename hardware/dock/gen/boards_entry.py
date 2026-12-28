#!/usr/bin/env python3
"""Merge the DOCK entry into ../../boards.json without touching the other boards."""
import json, pathlib
P = pathlib.Path(__file__).resolve().parents[2]/"boards.json"
d = json.loads(P.read_text()) if P.exists() else {}
d["DOCK"] = {
 "frame": "mm, seen from the parts side (the side the spring contacts point out of), x right, y up, origin at the bottom left corner. The USB-C opening is at the bottom edge and points to -y.",
 "outline": [[0, 0], [15, 0], [15, 25], [0, 25]], "thickness": 1.2,
 "notches": [{"x": 0, "y": 16.8, "r": 1.1, "screw": "M2, head up to 3.8 mm"}, {"x": 15, "y": 16.8, "r": 1.1, "screw": "M2, head up to 3.8 mm"}],
 "pogo": [[3.69, 22.4, "GND"], [6.23, 22.4, "USB_D+"], [8.77, 22.4, "USB_D-"], [11.31, 22.4, "VBUS"]],
 "pogo_height": {"free": 5.0, "working": 4.3, "min": 3.6, "tip_d": 1.07, "body_d": 1.5, "tail_below_board": 0.55},
 "usb_c": {"x": 7.5, "edge_y": 0, "body_w": 8.94, "body_l": 7.35, "body_h": 3.26, "opening": "-y"},
 "max_h": {"usb_c": 3.26, "other_parts": 1.45, "below_board": 0.6},
 "led": {"x": 1.35, "y": 7.5, "word": "ON", "note": "leave a 2 mm hole or slot in the clip over it"},
 "note": "The contact row mates with CORE face to face. With CORE's order (VBUS towards the front, pads near the top edge) the USB opening points down. Seen from the parts side, USB down, the row reads GND, D+, D-, VBUS from left to right."}
P.write_text(json.dumps(d, indent=1)); print(sorted(d))
