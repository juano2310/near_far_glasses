#!/usr/bin/env python3
"""IR safety driver, ngspice study. Writes out/ir_driver.json and docs/analysis/img/ir_*.svg.
Needs: ngspice 42 (apt install ngspice), numpy, matplotlib.
Circuit (values at the top):
  V31 -> LED -> 220R (x4, each its own) -> IR_K -> R_COM -> FET2 drain, FET2 source -> FET1 drain, FET1 source -> GND
  IR_PWM -> R_G -> gate 1, 100k to GND
  IR_PWM -> C_P -> node X; D1 GND->X; D2 X->gate 2; C_H and R_B gate 2 -> GND
"""
import json, os, subprocess, sys, tempfile, pathlib
import numpy as np
HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out"; OUT.mkdir(exist_ok=True)

NOM = dict(vdd=3.1, rled=220.0, cp=1e-9, ch=10e-9, rb=100e3, rpd=100e3, ron=40.0,
           vto=0.75, temp=25.0, f=80e3, cs=1.0, rcom=15.0)

MODELS = """
* DMG1024UV: V(GS)th 0.5..1.0 V at 250 uA, RDS(on) 0.5 ohm typ at 1.8 V, Ciss 60.7 / Coss 9.7 / Crss 5.4 pF.
* VDMOS model; vto moved for the corners, kp from RDS(on) at 1.8 V, subthreshold slope about 90 mV/decade.
.model NF VDMOS nchan vto={vtoeff} kp=1.6 rs=0.08 rd=0.12 cgdmax=30p cgdmin=4p cgs=55p cjo=20p is=1e-14 ksubthres=0.04 tcvth=1.5m
* BAT54 class Schottky, fitted to the datasheet MAXIMUM forward voltages (0.24 V 0.1 mA, 0.32 V 1 mA, 0.40 V 10 mA), 10 pF
.model SK D is=1.1e-8 n=1.02 rs=2.0 cjo=10p vj=0.4 m=0.3 eg=0.69 xti=2 bv=30
* VSMY1850X01: 1.65 V at 100 mA, 2.9 V at 1 A, -1.18 mV/K at 10 mA, 125 pF
.model LD D is=1.5e-14 n=1.98 rs=1.27 cjo=125p eg=1.46 xti=3 bv=6
"""

def deck(p, pin, tstop, tran_step=50e-9, ic=False):
    """pin: list of spice lines that drive node 'src' (volts) and 'hz' (1 = high impedance)."""
    m = MODELS.format(vtoeff=p['vto'] - 0.0)
    leds = "\n".join(f"DL{k} va{k} ak{k} LD\nVI{k} v31 va{k} 0\nRL{k} ak{k} irk {p['rled']}" for k in range(4))
    return f"""* near far IR safety driver
.options temp={p['temp']} reltol=1e-3 abstol=1e-11 method=gear
V1 v31 0 {p['vdd']}
{leds}
RCOM irk dr2 {p['rcom']}
M2 dr2 g2 mid NF
M1 mid g1 0 NF
Cirk irk 0 100p
{pin}
* pad: driver on-resistance through a switch that opens when hz = 1; optional pull-up in reset
Bron pad src I = (V(pad)-V(src)) * (V(hz) > 0.5 ? 1e-9 : 1/{p['ron']})
Cpad pad 0 8p
RG1 pad g1 1
RPD g1 0 {p['rpd']}
CP pad x {p['cp']*p['cs']}
D1 0 x SK
D2 x g2 SK
CH g2 0 {p['ch']*p['cs']}
RB g2 0 {p['rb']}
{m}
.control
set wr_vecnames
set wr_singlescale
tran {tran_step} {tstop} 0 {tran_step*4}
wrdata OUTFILE i(VI0) v(pad) v(g2) v(g1) i(VI1)
quit
.endc
.end
"""

def run(p, pin, tstop, step=50e-9, mod=lambda t: t):
    with tempfile.TemporaryDirectory() as d:
        o = os.path.join(d, "o.txt"); f = os.path.join(d, "a.cir")
        open(f, "w").write(mod(deck(p, pin, tstop, step)).replace("OUTFILE", o))
        r = subprocess.run(["ngspice", "-b", f], capture_output=True, text=True)
        if not os.path.exists(o):
            sys.exit(r.stdout[-3000:] + r.stderr[-3000:])
        a = np.loadtxt(o, skiprows=1)
    return dict(t=a[:, 0], i=a[:, 1], pad=a[:, 2], g2=a[:, 3], g1=a[:, 4], i1=a[:, 5])

def pwm_src(p, duty, t_end=None, after=0.0, hz_after=False, pull_up=False, t_on=0.0):
    """PWM until t_end, then stuck at 'after' volts, or high impedance."""
    T = 1 / p['f']; hi = duty * T
    s = [f"Vp pw 0 PULSE(0 1 {t_on} 20n 20n {max(hi-20e-9,1e-9)} {T})"]
    if t_end is None:
        s += [f"Bs src 0 V = V(pw)*{p['vdd']}", "Vhz hz 0 0"]
    else:
        s += [f"Vk k 0 PWL(0 0 {t_end} 0 {t_end+2e-8} 1)",
              f"Bs src 0 V = (1-V(k))*V(pw)*{p['vdd']} + V(k)*{after}",
              f"Bhz hz 0 V = V(k)*{1 if hz_after else 0}"]
        if pull_up: s += [f"Bpu 0 pad I = V(k)*({p['vdd']}-V(pad))/45000"]
    return "\n".join(s)

def avg_tail(r, t0):
    m = r['t'] > t0
    return float(np.trapezoid(r['i'][m], r['t'][m]) / (r['t'][m][-1] - r['t'][m][0]))

def plateau(r, t0):
    """on-state current, ignoring the first 0.1 us after an edge (junction and trace charge)"""
    m = (r['t'] > t0) & (r['pad'] > 0.9*r['pad'].max()) & (r['i'] > 0)
    return float(np.median(r['i'][m]))

def time_to_dark(r, t_f, frac=0.01, ipk=None):
    ipk = ipk or plateau(dict(t=r['t'][r['t'] < t_f], i=r['i'][r['t'] < t_f], pad=r['pad'][r['t'] < t_f]), t_f*0.7)
    m = (r['t'] > t_f) & (r['i'] > frac * ipk)
    return float(r['t'][m][-1] - t_f) if m.any() else 0.0

def main():
    res = {"values": {k: v for k, v in NOM.items()}, "duty": [], "stuck": {}, "corners": []}
    traces = {}
    # 1. normal running
    for d in (0.02, 0.1, 0.5, 0.9, 0.98):
        r = run(NOM, pwm_src(NOM, d), 1.5e-3)
        m = r['t'] > 1.2e-3
        res["duty"].append(dict(duty=d, i_on_mA=plateau(r, 1.2e-3)*1e3, i_avg_mA=avg_tail(r, 1.2e-3)*1e3,
                                g2_min=r['g2'][m].min(), g2_max=r['g2'][m].max(),
                                t_on_us=float(r['t'][np.argmax(r['i'] > 0.9*r['i'][m].max())]*1e6)))
        traces[f"d{int(d*100)}"] = r
    # 2. faults at t = 1 ms
    tf = 1.0e-3 + 3e-6   # inside the high phase of a cycle
    for name, kw in dict(stuck_high=dict(after=NOM['vdd']), stuck_low=dict(after=0.0),
                         reset_float=dict(after=0.0, hz_after=True),
                         reset_pullup=dict(after=0.0, hz_after=True, pull_up=True)).items():
        r = run(NOM, pwm_src(NOM, 0.5, tf, **kw), 8e-3)
        res["stuck"][name] = dict(t_dark_ms=time_to_dark(r, tf)*1e3, g2_at_fault=float(np.interp(tf, r['t'], r['g2'])))
        traces[name] = r
    # 3. boot: the pin sits high from power up, and one 60 us high glitch
    r = run(NOM, f"Vs src 0 PWL(0 0 10u 0 10.02u {NOM['vdd']})\nVhz hz 0 0", 5e-3)
    res["boot_high"] = dict(charge_nC=float(np.trapezoid(np.maximum(r['i'],0), r['t']))*1e9, g2_peak=r['g2'].max()); traces["boot_high"] = r
    r = run(NOM, f"Vs src 0 PULSE(0 {NOM['vdd']} 100u 20n 20n 60u 1)\nVhz hz 0 0", 2e-3)
    res["glitch_60us"] = dict(charge_nC=float(np.trapezoid(np.maximum(r['i'],0), r['t']))*1e9, g2_peak=r['g2'].max())
    # how many edges until the lamps can light, weakest threshold
    p = dict(NOM, vto=0.5, temp=60)
    r = run(p, pwm_src(p, 0.5), 3e-4)
    # count cycles until the current passes 1 % of plateau for longer than an edge blip
    T = 1/p['f']; cyc = [float(np.trapezoid(r['i'][(r['t']>=k*T)&(r['t']<(k+1)*T)], r['t'][(r['t']>=k*T)&(r['t']<(k+1)*T)])/T) for k in range(20)]
    res["cycles_to_light_worst"] = int(np.argmax(np.array(cyc) > 0.01*max(cyc)*1.0)) + 1
    # 4. corners of time to dark (stuck high) and of drive margin
    for temp in (-10, 25, 60):
        for vto in (0.5, 0.75, 1.0):
            for cs in (0.8, 1.0, 1.2):
                p = dict(NOM, temp=temp, vto=vto, cs=cs)
                r = run(p, pwm_src(p, 0.5, tf, after=p['vdd']), 9e-3, 100e-9)
                m = (r['t'] > 0.8e-3) & (r['t'] < 1e-3)
                res["corners"].append(dict(temp=temp, vto=vto, cs=cs, t_dark_ms=time_to_dark(r, tf)*1e3,
                                           i_on_mA=plateau(dict(t=r['t'][m], i=r['i'][m], pad=r['pad'][m]), 0)*1e3, g2_min=r['g2'][m].min()))
                if cs == 1.2 and vto == 0.5 and temp == 60: traces["corner_slow"] = r
    # 5. what if the PWM frequency is wrong
    res["freq"] = []
    for f in (1e3, 5e3, 10e3, 20e3, 40e3, 80e3, 160e3):
        p = dict(NOM, f=f, vto=1.0, temp=-10)
        r = run(p, pwm_src(p, 0.5), max(3e-3, 5/f), 100e-9)
        m = r['t'] > r['t'][-1] - 1/f
        res["freq"].append(dict(f=f, g2_min=r['g2'][m].min(), g2_max=r['g2'][m].max(), i_avg_mA=float(np.trapezoid(r['i'][m], r['t'][m])*f)*1e3))
    # 5b. one part failed, then (a) normal PWM and (b) the pin stuck high for 100 ms
    res["fmea"] = []
    faults = {"none": None, "FET 1 drain-source short": ("add", "Rf mid 0 0.1"), "FET 2 drain-source short": ("add", "Rf dr2 mid 0.1"),
              "C_P short": ("add", "Rf pad x 0.1"), "C_P open": ("del", "CP "), "D1 open": ("del", "D1 "), "D1 short": ("add", "Rf x 0 0.1"),
              "D2 open": ("del", "D2 "), "D2 short": ("add", "Rf x g2 0.1"), "C_H open": ("del", "CH "), "C_H short": ("add", "Rf g2 0 0.1"),
              "R_B open": ("del", "RB "), "R_PD open": ("del", "RPD ")}
    for nm, ft in faults.items():
        def mod(txt):
            if ft is None: return txt
            if ft[0] == "add": return txt.replace(".control", ft[1] + "\n.control", 1)
            return "\n".join(l for l in txt.split("\n") if not l.startswith(ft[1]))
        a = run(NOM, pwm_src(NOM, 0.5), 2e-3, 100e-9, mod); b = run(NOM, pwm_src(NOM, 0.5, tf, after=NOM['vdd']), 60e-3, 400e-9, mod)
        res["fmea"].append(dict(fault=nm, pwm_avg_mA=avg_tail(a, 1.5e-3)*1e3, stuck_high_avg_mA_after_50ms=avg_tail(b, 50e-3)*1e3,
                                t_dark_ms=time_to_dark(b, tf, ipk=7.6e-3)*1e3))
    # 5c. one LED resistor shorted (LED 0), pin high all the time so that only the resistors limit: worst LED current
    res["short_r"] = []
    for rc in (0.0, 10.0, 15.0):
        for nm, kw in dict(typ={}, max=dict(vdd=3.1*1.02, temp=60, vto=0.5)).items():
            p = dict(NOM, rcom=rc or 0.001, **kw)
            m_ = lambda txt: txt.replace(".control", "Rf ak0 irk 0.05\n.control", 1)
            r = run(p, pwm_src(p, 0.5), 1.5e-3, 100e-9, m_)
            res["short_r"].append(dict(rcom=rc, case=nm, i_short_mA=plateau(r, 1.2e-3)*1e3, i_other_mA=plateau(dict(r, i=r["i1"]), 1.2e-3)*1e3))
    # 6. low battery / rail and tolerance extremes for current
    for nm, kw in dict(max=dict(vdd=3.1*1.02, rled=217.8, temp=60, vto=0.5), min=dict(vdd=3.1*0.98, rled=222.2, temp=-10, vto=1.0)).items():
        p = dict(NOM, **kw); r = run(p, pwm_src(p, 0.5), 1.5e-3); m = r['t'] > 1.2e-3
        res["i_"+nm] = plateau(r, 1.2e-3)*1e3
    json.dump(res, open(OUT/"ir_driver.json", "w"), indent=1, default=float)
    np.savez_compressed(OUT/"ir_traces.npz", **{f"{k}__{n}": v for k, r in traces.items() for n, v in r.items()})
    print(json.dumps({k: v for k, v in res.items() if k != "corners"}, indent=1, default=float))
    c = res["corners"]; print("corner t_dark min/max", min(x['t_dark_ms'] for x in c), max(x['t_dark_ms'] for x in c),
        "ipk", min(x['i_on_mA'] for x in c), max(x['i_on_mA'] for x in c), "g2min", min(x['g2_min'] for x in c))
if __name__ == "__main__": main()
