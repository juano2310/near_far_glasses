from study import *
import cairosvg
def full(h): return mir(Polygon(h))
B=[(0,25),(72.3,25),(72.3,10.2),(60.5,-1.6),(60.5,-12),(52.2,-20.3),(20.3,-20.3),(4.3,-4.3),(0,-4.3)]
T=[(0,25),(72.3,25),(72.3,10.2),(58.2,-17.3),(55.2,-20.3),(20.3,-20.3),(4.3,-4.3),(0,-4.3)]
Wv=[(0,25),(72.3,25),(72.3,-0.2),(52.2,-20.3),(20.3,-20.3),(4.3,-4.3),(0,-4.3)]
K=[(0,25),(72.3,25),(72.3,10.2),(64.0,1.9),(60.5,-12),(52.2,-20.3),(20.3,-20.3),(4.3,-4.3),(0,-4.3)]
ap=mir(sup(17.8,13.4,2.0,ex,0))
glyph=Polygon([(-6.1,7.2),(6.1,7.2),(6.1,16.2),(-3.1,16.2),(-6.1,13.2)])
def brackets(leg=3.2, m=1.6, col=INK, w=1.3):
    s=''
    for sx in (-1,1):
        cx=sx*ex; a,b=17.8+m,13.4+m
        for qx in (-1,1):
            for qy in (-1,1):
                X,Y=(cx+qx*a)*S,(qy*b)*S
                s+=f'<path d="M{X-qx*leg*S:.1f} {Y:.1f} H{X:.1f} V{Y-qy*leg*S:.1f}" fill="none" stroke="{col}" stroke-width="{w}"/>'
    return s
def face_shield(h): 
    b=full(h); return b, b.intersection(box(-67.8,-99,67.8,22.5)).buffer(-0.9,join_style=2)
items=[]
for nm,h,note in (('B  45 sweep',B,'octilinear, the side zigzags'),('T  single rake',T,'one straight side, 27 deg'),('W  vertical + long cut',Wv,'two segments, widest'),('K  sweep then rake',K,'sweep meets the lower cut')):
    b,g=face_shield(h)
    items.append(dict(name=nm+'  noir', body=b, gloss=g, aps=ap, port=glyph, fade=True, tint=True, note=note, extra=brackets()))
    items.append(dict(name=nm+'  clear', body=b, gloss=g, aps=ap, port=glyph, fade=True, note=note, extra=brackets()))
sheet(items,2,'s2.svg'); cairosvg.svg2png(url='s2.svg',write_to='s2.png',scale=0.62)
