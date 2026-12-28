"""J1 contact plan, shared by CORE and FRONT.
T = upper row (head Y up), B = lower row; index 1 = nearest the fold (front end), 25 = rear end.
DF40 numbering with contact 1 at the rear end of the upper row: T[k] = contact 51-2k, B[k] = contact 52-2k.
The order is the order in which the traces leave the tail of the flex, so the flex stays planar."""
T = ["HALL_R", "SCL0", "SDA0", "GND", "TOF_INT", "TOF_LPN", "IR_K", "HALL_L", "GND", "CAML_TRIG", "CAML_FVLD", "CAML_LVLD", "SCL1", "SDA1",
     "CAML_D3", "CAML_D2", "CAML_D1", "CAML_D0", "GND", "CAML_PCLK", "GND", "CAML_MCLK", "GND", "VBAT_L", "VBAT_L"]
B = ["MR_A1", "MR_A2", "MR_B1", "MR_B2", "GND", "CAMR_LVLD", "CAMR_FVLD", "CAMR_TRIG", "GND", "CAMR_MCLK", "GND", "CAMR_PCLK", "CAMR_D0", "CAMR_D1",
     "CAMR_D2", "CAMR_D3", "V28", "V15", "GND", "ML_A1", "ML_A2", "ML_B1", "ML_B2", "V31", "V31"]
assert len(T) == len(B) == 25
PIN = {}
for k, n in enumerate(T, 1): PIN[51-2*k] = n
for k, n in enumerate(B, 1): PIN[52-2*k] = n
