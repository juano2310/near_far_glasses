"""One parts table for the schematic, the board and the BOM."""
LIB = "nf_dock"
PARTS = {
 # ref: (value, footprint, manufacturer, mpn, description, type, note)
 "J1": ("USB4105-GF-A", f"{LIB}:USB4105_NF", "GCT", "USB4105-GF-A", "USB-C 2.0 receptacle, 16 pin, top mount, 3.26 mm high", "SMD + THT",
        "SMT leads and four shell legs. Leads are 0.5 mm pitch: solder mask web between them is 0.22 mm"),
 "U1": ("USBLC6-2SC6", f"{LIB}:SOT-23-6", "STMicroelectronics", "USBLC6-2SC6", "ESD array for D+, D- and VBUS", "SMD", ""),
 "F1": ("0.5 A hold", f"{LIB}:Fuse_1206_3216Metric", "Bel Fuse", "0ZCJ0050FF2G", "Resettable fuse, 0.5 A hold, 1 A trip, 8 V, 1206", "SMD", ""),
 "R1": ("5.1k", f"{LIB}:R_0603_1608Metric", "Yageo", "RC0603FR-075K1L", "Resistor 5.1 k 1 % 0603, CC1 pull-down", "SMD", ""),
 "R2": ("5.1k", f"{LIB}:R_0603_1608Metric", "Yageo", "RC0603FR-075K1L", "Resistor 5.1 k 1 % 0603, CC2 pull-down", "SMD", ""),
 "R3": ("2.2k", f"{LIB}:R_0603_1608Metric", "Yageo", "RC0603FR-072K2L", "Resistor 2.2 k 1 % 0603, LED, about 1 mA", "SMD", ""),
 "C1": ("1u 25V", f"{LIB}:C_0603_1608Metric", "Murata", "GRM188R61E105KA12D", "Capacitor 1 uF 25 V X5R 0603", "SMD", ""),
 "D1": ("White", f"{LIB}:LED_0603_1608Metric", "Lite-On", "LTW-C191TS5", "LED, white, 0603", "SMD", "Cathode towards the USB connector (mark on the silkscreen)"),
 "P1": ("VBUS", f"{LIB}:Pogo_MillMax_0906-2", "Mill-Max", "0906-2-15-20-75-14-11-0", "Spring contact, 5.0 mm free height, 1.4 mm stroke, 60 g", "THT", "Solder with the pin square to the board: use the cradle or a drilled block as a jig"),
 "P2": ("USB_D-", f"{LIB}:Pogo_MillMax_0906-2", "Mill-Max", "0906-2-15-20-75-14-11-0", "", "THT", ""),
 "P3": ("USB_D+", f"{LIB}:Pogo_MillMax_0906-2", "Mill-Max", "0906-2-15-20-75-14-11-0", "", "THT", ""),
 "P4": ("GND", f"{LIB}:Pogo_MillMax_0906-2", "Mill-Max", "0906-2-15-20-75-14-11-0", "", "THT", ""),
}
