#!/usr/bin/env python3
"""Small KiCad 7 schematic writer used by the Near Far CORE and FRONT generators.
Symbols: house symbols made here (mk_symbol) plus a few passives copied from the KiCad library.
Everything a sheet uses goes into the project-local library nf.kicad_sym."""
import re, uuid, pathlib
KSYM = "/usr/share/kicad/symbols"
NS = uuid.UUID("7d5a3c52-0000-4000-8000-00000000c0de")

def raw(lib, name):
    s = open(f"{KSYM}/{lib}.kicad_sym").read(); i = s.index(f'(symbol "{name}"'); d = 0
    for j in range(i, len(s)):
        d += (s[j] == '(') - (s[j] == ')')
        if d == 0: return s[i:j+1]

def mk_symbol(name, ref, left=(), right=(), top=(), bottom=(), width=20.32, desc="", pitch=2.54, height=None, top_x=None, bot_x=None):
    """left/right: list of (number, name, type) or None for a gap. top/bottom: same, spread along x."""
    n = max(len(left), len(right), 1); h = height or (n+1)*pitch
    y0 = round(h/2/2.54)*2.54; w = width/2
    o = [f'(symbol "{name}" (pin_names (offset 0.762)) (in_bom yes) (on_board yes)',
         f'(property "Reference" "{ref}" (at {-w} {y0+1.27} 0) (effects (font (size 1.27 1.27)) (justify left)))',
         f'(property "Value" "{name}" (at {-w} {-y0-1.27} 0) (effects (font (size 1.27 1.27)) (justify left)))',
         '(property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
         '(property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
         f'(property "ki_description" "{desc}" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))',
         f'(symbol "{name}_0_1" (rectangle (start {-w} {y0}) (end {w} {-y0}) (stroke (width 0.254) (type default)) (fill (type background))))',
         f'(symbol "{name}_1_1"']
    def pin(num, nm, typ, x, y, a):
        nums = num if isinstance(num, (list, tuple)) else [num]
        for k, q in enumerate(nums):
            hide = " hide" if k else ""
            t = typ if k == 0 or typ == "no_connect" else "passive"
            o.append(f'(pin {t} line (at {round(x,3)} {round(y,3)} {a}) (length 2.54){hide} (name "{nm}" (effects (font (size 1.27 1.27)))) (number "{q}" (effects (font (size 1.016 1.016)))))')
    for i, p in enumerate(left):
        if p: pin(*p, -w-2.54, y0-(i+1)*pitch, 0)
    for i, p in enumerate(right):
        if p: pin(*p, w+2.54, y0-(i+1)*pitch, 180)
    for i, p in enumerate(top):
        if p: pin(*p, (top_x[i] if top_x else (i-(len(top)-1)/2)*5.08), y0+2.54, 270)
    for i, p in enumerate(bottom):
        if p: pin(*p, (bot_x[i] if bot_x else (i-(len(bottom)-1)/2)*5.08), -y0-2.54, 90)
    o.append("))")
    return "\n".join(o)

def power_symbol(name, kind="up"):
    if kind == "gnd":
        g = '(polyline (pts (xy 0 0) (xy 0 -1.27) (xy 1.27 -1.27) (xy 0 -2.54) (xy -1.27 -1.27) (xy 0 -1.27)) (stroke (width 0) (type default)) (fill (type none)))'
        vy, a = -3.81, 270
    else:
        g = '(polyline (pts (xy -1.27 1.905) (xy 1.27 1.905)) (stroke (width 0.254) (type default)) (fill (type none)))(polyline (pts (xy 0 0) (xy 0 1.905)) (stroke (width 0) (type default)) (fill (type none)))'
        vy, a = 3.302, 90
    return (f'(symbol "{name}" (power) (pin_names (offset 0)) (in_bom yes) (on_board yes)'
            f'(property "Reference" "#PWR" (at 0 -6.35 0) (effects (font (size 1.27 1.27)) hide))'
            f'(property "Value" "{name}" (at 0 {vy} 0) (effects (font (size 1.27 1.27))))'
            '(property "Footprint" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))(property "Datasheet" "" (at 0 0 0) (effects (font (size 1.27 1.27)) hide))'
            f'(symbol "{name}_0_1" {g})(symbol "{name}_1_1" (pin power_in line (at 0 0 {a}) (length 0) hide (name "{name}" (effects (font (size 1.27 1.27)))) (number "1" (effects (font (size 1.27 1.27)))))))')

class Lib:
    def __init__(s, name="nf"): s.name, s.sym = name, {}
    def add(s, name, text): s.sym[name] = text
    def copy(s, lib, name, new=None):
        t = raw(lib, name)
        assert "(extends" not in t, name
        s.sym[new or name] = t if not new else t.replace(f'"{name}"', f'"{new}"', 1).replace(f'"{name}_', f'"{new}_')
    def pins(s, name):
        t = s.sym[name]
        return {m.group(3): (float(m.group(1)), float(m.group(2))) for m in
                re.finditer(r'\(pin \w+ \w+ \(at ([-\d.]+) ([-\d.]+) [\d.]+\).*?\(number "([^"]*)"', t, re.S)}
    def write(s, path):
        pathlib.Path(path).write_text("(kicad_symbol_lib (version 20220914) (generator near_far)\n" + "\n".join(s.sym[k] for k in sorted(s.sym)) + "\n)\n")

class Design:
    def __init__(s, project, lib, parts, title, date, comments=()):
        s.project, s.lib, s.parts, s.title, s.date, s.comments = project, lib, parts, title, date, comments
        s.root = str(uuid.uuid5(NS, project+"root")); s.sheets = []; s.npwr = 0; s.nflag = 0; s.used = []
    def sheet(s, name, file, paper="A3"):
        sh = Sheet(s, name, file, paper, len(s.sheets)); s.sheets.append(sh); return sh

class Sheet:
    def __init__(s, d, name, file, paper, idx):
        s.d, s.name, s.file, s.paper, s.idx = d, name, file, paper, idx
        s.items, s.W, s.J, s.used, s._n = [], [], [], {}, 0
        s.uid = d.root if idx == 0 else str(uuid.uuid5(NS, d.project+file))       # uuid of the file
        s.suid = str(uuid.uuid5(NS, d.project+file+"sheet"))                       # uuid of the sheet symbol in the root
        s.path = f"/{d.root}" if idx == 0 else f"/{d.root}/{s.suid}"
    def u(s): s._n += 1; return str(uuid.uuid5(NS, f"{s.d.project}{s.file}{s._n}"))
    # ---- symbols
    def place(s, ref, sym, x, y, a=0, value=None, r=None, v=None, just="left", mirror=None, show_value=True):
        lib = s.d.lib; s.used[sym] = 1; P = s.d.parts.get(ref); power = ref.startswith("#")
        val = value if value is not None else (P["value"] if P else sym)
        r = r or (2.032, -1.27); v = v or (2.032, 1.27)
        fa = 90 if a in (90, 270) else 0
        def prop(k, t, dx, dy, hide=False, j=just):
            jt = "" if j == "center" else f" (justify {j})"
            return f'(property "{k}" "{t}" (at {round(x+dx,3)} {round(y+dy,3)} {fa}) (effects (font (size 1.27 1.27)){jt}{" hide" if hide else ""}))'
        pr = prop("Reference", ref, *r, hide=power) + prop("Value", val, *v, hide=not show_value)
        dnp = "no"; bom = "yes"
        if P:
            pr += prop("Footprint", "nf:"+P["fp"], 0, 0, True) + prop("Datasheet", P.get("ds", ""), 0, 0, True)
            for k in ("Manufacturer", "MPN", "Description"): pr += prop(k, P.get(k.lower(), ""), 0, 0, True)
            if P.get("dnp"): dnp = "yes"; bom = "no"
            if P.get("nobom"): bom = "no"
            assert ref not in s.d.used, ref; s.d.used.append(ref)
        else:
            pr += prop("Footprint", "", 0, 0, True) + prop("Datasheet", "", 0, 0, True)
        pn = lib.pins(sym)
        s.items.append(f'(symbol (lib_id "{lib.name}:{sym}") (at {x} {y} {a}){f" (mirror {mirror})" if mirror else ""} (unit 1) (in_bom {bom}) (on_board yes) (dnp {dnp}) (uuid {s.u()}) {pr}'
            + "".join(f'(pin "{k}" (uuid {s.u()}))' for k in pn)
            + f'(instances (project "{s.d.project}" (path "{s.path}" (reference "{ref}") (unit 1)))))')
        out = {}
        for k, (px, py) in pn.items():
            dx, dy = px, -py
            for _ in range(int(a)//90 % 4): dx, dy = dy, -dx
            if mirror == "y": dx = -dx
            if mirror == "x": dy = -dy
            out[k] = (round(x+dx, 3), round(y+dy, 3))
        return out
    def pwr(s, net, x, y):
        s.d.npwr += 1
        if net == "GND": s.place(f"#PWR{s.d.npwr:03d}", "GND", x, y, 0, "GND", (0, 0), (0, 3.81), "center")
        else: s.place(f"#PWR{s.d.npwr:03d}", net, x, y, 0, net, (0, 0), (0, -3.302), "center")
    def flag(s, x, y, a=0):
        s.d.nflag += 1; s.place(f"#FLG{s.d.nflag:02d}", "PWR_FLAG", x, y, a, "PWR_FLAG", (0, 0), (0, -3.81 if a == 0 else 3.81), "center")
    # ---- wires
    def wire(s, *pts):
        for a, b in zip(pts, pts[1:]):
            a, b = tuple(round(v, 3) for v in a), tuple(round(v, 3) for v in b)
            if a != b:
                assert a[0] == b[0] or a[1] == b[1], (a, b); s.W.append((a, b))
    def dot(s, x, y): s.J.append((round(x, 3), round(y, 3)))
    def lab(s, t, x, y, side="right", shape="bidirectional"):
        """global label; side = where the text goes"""
        a, j = {"right": (0, "left"), "left": (180, "right"), "up": (90, "left"), "down": (270, "right")}[side]
        s.items.append(f'(global_label "{t}" (shape {shape}) (at {round(x,3)} {round(y,3)} {a}) (effects (font (size 1.27 1.27)) (justify {j})) (uuid {s.u()})'
                       f'(property "Intersheetrefs" "" (at {round(x,3)} {round(y,3)} 0) (effects (font (size 1.27 1.27)) hide)))')
    def loc(s, t, x, y, a=0): s.items.append(f'(label "{t}" (at {round(x,3)} {round(y,3)} {a}) (effects (font (size 1.27 1.27)) (justify left bottom)) (uuid {s.u()}))')
    def out(s, p, net, d="right", n=5.08, shape="bidirectional"):
        """pin -> short wire -> global label"""
        q = {"right": (p[0]+n, p[1]), "left": (p[0]-n, p[1]), "up": (p[0], p[1]-n), "down": (p[0], p[1]+n)}[d]
        s.wire(p, q); s.lab(net, *q, d, shape); return q
    def nc(s, p): s.items.append(f'(no_connect (at {p[0]} {p[1]}) (uuid {s.u()}))')
    # ---- idioms
    def bank(s, refs, x, y, rail, dx=10.16, sym="C", drop=3.81, gnd="GND"):
        """capacitors side by side: rail wire on top, one ground wire below"""
        xs = [x+i*dx for i in range(len(refs))]
        for r, cx in zip(refs, xs):
            p = s.place(r, sym, cx, y); s.wire((cx, y-drop-2.54), p["1"]); s.wire(p["2"], (cx, y+drop+1.27))
        s.wire((xs[0], y-drop-2.54), (xs[-1], y-drop-2.54)); s.wire((xs[0], y+drop+1.27), (xs[-1], y+drop+1.27))
        for cx in xs[1:-1]: s.dot(cx, y-drop-2.54); s.dot(cx, y+drop+1.27)
        s.pwr(gnd, xs[0], y+drop+1.27)
        if len(xs) > 1: s.dot(xs[0], y+drop+1.27)
        if rail: s.pwr(rail, xs[0], y-drop-2.54); (len(xs) > 1) and s.dot(xs[0], y-drop-2.54)
        return xs, y-drop-2.54, y+drop+1.27
    # ---- graphics
    def text(s, t, x, y, size=1.27, bold=False):
        t = t.replace("\n", "\\n")
        s.items.append(f'(text "{t}" (at {x} {y} 0) (effects (font (size {size} {size}){" bold" if bold else ""}) (justify left bottom)) (uuid {s.u()}))')
    def block(s, title, x1, y1, x2, y2):
        s.items.append(f'(rectangle (start {x1} {y1}) (end {x2} {y2}) (stroke (width 0.1524) (type dash)) (fill (type none)) (uuid {s.u()}))')
        s.text(title, x1+1.905, y1+4.445, 2, True)
    def _emit(s):
        nodes = set(s.J)
        for a, b in s.W: nodes |= {a, b}
        o = []
        for a, b in s.W:
            cut = [n for n in nodes if n not in (a, b) and min(a[0], b[0]) <= n[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= n[1] <= max(a[1], b[1])]
            seq = [a] + sorted(cut, key=lambda n: abs(n[0]-a[0])+abs(n[1]-a[1])) + [b]
            for p, q in zip(seq, seq[1:]): o.append(f'(wire (pts (xy {p[0]} {p[1]}) (xy {q[0]} {q[1]})) (stroke (width 0) (type default)) (uuid {s.u()}))')
        # junction dots wherever three or more wire ends meet
        cnt = {}
        for l in o:
            for m in re.findall(r'\(xy ([-\d.]+) ([-\d.]+)\)', l): cnt[m] = cnt.get(m, 0)+1
        for (x, y), c in cnt.items():
            if c >= 3: o.append(f'(junction (at {x} {y}) (diameter 0) (color 0 0 0 0) (uuid {s.u()}))')
        return o
    def render(s):
        d = s.d; w = s._emit()
        syms = []
        for n in sorted(s.used):
            syms.append(d.lib.sym[n].replace(f'(symbol "{n}"', f'(symbol "{d.lib.name}:{n}"', 1))
        cm = "".join(f' (comment {i+1} "{c}")' for i, c in enumerate(d.comments))
        tail = '(sheet_instances (path "/" (page "1")))' if s.idx == 0 else ""
        return (f'(kicad_sch (version 20230121) (generator near_far)\n(uuid {s.uid}) (paper "{s.paper}")\n'
                f'(title_block (title "{d.title}{"" if s.idx == 0 else ": "+s.name}") (date "{d.date}") (rev "A") (company "Risso Design"){cm})\n'
                f'(lib_symbols {" ".join(syms)})\n' + "\n".join(s.items+w) + f'\n{tail})\n')
    def sheet_symbol(s, child, x, y, w, h, page):
        s.items.append(f'(sheet (at {x} {y}) (size {w} {h}) (stroke (width 0.254) (type solid)) (fill (color 0 0 0 0.0000)) (uuid {child.suid})'
            f'(property "Sheetname" "{child.name}" (at {x} {y-0.7116} 0) (effects (font (size 1.778 1.778) bold) (justify left bottom)))'
            f'(property "Sheetfile" "{child.file}" (at {x} {y+h+0.5846} 0) (effects (font (size 1.27 1.27)) (justify left top)))'
            f'(instances (project "{s.d.project}" (path "/{s.d.root}" (page "{page}")))))')

def write_all(d, root):
    root = pathlib.Path(root); d.lib.write(root/"nf.kicad_sym")
    (root/"sym-lib-table").write_text('(sym_lib_table\n  (lib (name "nf")(type "KiCad")(uri "${KIPRJMOD}/nf.kicad_sym")(options "")(descr "Near Far symbols"))\n)\n')
    (root/"fp-lib-table").write_text('(fp_lib_table\n  (lib (name "nf")(type "KiCad")(uri "${KIPRJMOD}/nf.pretty")(options "")(descr "Near Far footprints"))\n)\n')
    for s in d.sheets: (root/s.file).write_text(s.render())
    miss = [r for r, p in d.parts.items() if r not in d.used]
    assert not miss, f"parts without a symbol: {miss}"
    print(d.project, "sheets:", len(d.sheets), "parts:", len(d.used))
