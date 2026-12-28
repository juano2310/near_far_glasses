"""Layer 4 (In3.Cu): two supply rails along the long edges, V31 on top, VBAT at the bottom, each with a column to its regulator. The middle is left to signals. Board coordinates, mm."""
from place import W, H, ZONE
E = 0.25
V31 = [(E, 0.6), (0.6, E), (ZONE, E), (ZONE, 2.0), (15.35, 2.0), (15.35, 8.05), (13.55, 8.05), (13.55, 2.0), (12.75, 2.0), (12.75, 0.72), (11.55, 0.72), (11.55, 2.0), (E, 2.0)]
VBAT = [(E, 8.75), (11.7, 8.75), (11.7, 0.86), (12.6, 0.86), (12.6, 3.2), (13.25, 3.2), (13.25, 8.75), (22.4, 8.75), (22.4, H-E), (0.6, H-E), (E, H-0.6)]
NETS = dict(V31=V31, VBAT=VBAT)
KEEP = [(0, 0, ZONE, 2.05), (0, 8.7, 22.5, H), (11.65, 2.0, 15.4, 8.75)]      # no signals on layer 4 here
FREE = [(12.45, 2.4, 13.05, 9.0)]        # inside the VBAT column: no foreign vias, so 0.6 mm and more of copper stays
