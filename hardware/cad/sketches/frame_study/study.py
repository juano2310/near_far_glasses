import math, sys
from shapely.geometry import Polygon, Point, box
from shapely.ops import unary_union
from shapely import affinity
S=6.0  # px per mm
PD=63.0; ex=PD/2
def sup(a,b,n,cx=0,cy=0,N=120):
    p=[]
    for i in range(N):
        t=2*math.pi*i/N; c,s=math.cos(t),math.sin(t)
        p.append((cx+a*abs(c)**(2/n)*(1 if c>=0 else -1), cy+b*abs(s)**(2/n)*(1 if s>=0 else -1)))
    return Polygon(p)
def mir(poly): return unary_union([poly, affinity.scale(poly,-1,1,origin=(0,0))])
def cutrect(x0,x1,y0,y1,c):  # c = cuts: upper nasal, upper temporal, lower temporal, lower nasal (left eye, +x, nasal = x0)
    un,ut,lt,ln=c
    return Polygon([(x0+un,y1),(x1-ut,y1),(x1,y1-ut),(x1,y0+lt),(x1-lt,y0),(x0+ln,y0),(x0,y0+ln),(x0,y1-un)])
def path(g):
    geoms=getattr(g,'geoms',[g]); d=''
    for q in geoms:
        for ring in [q.exterior]+list(q.interiors):
            c=list(ring.coords); d+='M'+' L'.join(f'{x*S:.1f} {-y*S:.1f}' for x,y in c)+'Z'
    return d
INK='#f2f1ec'; MUT='#8e8d86'; LINE='#2a2a27'; BG='#0a0a09'
def face():
    s=''
    for sx in (-1,1):
        cx=sx*ex
        s+=f'<ellipse cx="{cx*S}" cy="0" rx="{12.2*S}" ry="{5.2*S}" fill="none" stroke="{MUT}" stroke-width="1"/>'
        s+=f'<circle cx="{cx*S}" cy="0" r="{5.9*S}" fill="#3a3a36" stroke="{MUT}" stroke-width="1"/><circle cx="{cx*S}" cy="0" r="{2*S}" fill="#000"/>'
        s+=f'<path d="M{(cx-sx*-16)*S} {-19*S} Q{cx*S} {-25*S} {(cx-sx*15)*S} {-20*S}" fill="none" stroke="{MUT}" stroke-width="{2.2*S}" stroke-linecap="round" opacity=".55"/>'
    s+=f'<path d="M{-7*S} {-6*S} C{-8*S} {14*S} {-17*S} {30*S} {-15*S} {36*S} Q0 {44*S} {15*S} {36*S} C{17*S} {30*S} {8*S} {14*S} {7*S} {-6*S}" fill="none" stroke="{MUT}" stroke-width="1" opacity=".7"/>'
    s+=f'<path d="M{-75*S} {-60*S} C{-80*S} {10*S} {-70*S} {70*S} {-50*S} {95*S} M{75*S} {-60*S} C{80*S} {10*S} {70*S} {70*S} {50*S} {95*S}" fill="none" stroke="{MUT}" stroke-width="1" opacity=".5"/>'
    return s
def halftone(ap, width=2.6, pitch=0.42):
    # dots that fade from the border inwards: full outside ap, none at 'width' inside
    s=''; minx,miny,maxx,maxy=ap.bounds; y=miny; row=0
    while y<maxy:
        x=minx+(pitch/2 if row%2 else 0)
        while x<maxx:
            p=Point(x,y)
            if ap.contains(p):
                d=ap.exterior.distance(p)
                if d<width:
                    r=pitch*0.62*(1-d/width)**0.8
                    if r>0.03: s+=f'<circle cx="{x*S:.1f}" cy="{-y*S:.1f}" r="{r*S:.2f}"/>'
            x+=pitch
        y+=pitch*0.866; row+=1
    return f'<g fill="#050505">{s}</g>'
def draw(name, body, gloss, aps, port=None, tint=None, fade=False, note='', extra=''):
    W,H=170*S,110*S
    o=f'<g transform="translate({W/2} {H*0.42})">'+face()
    o+=f'<path d="{path(body)}" fill="#161615" stroke="{INK}" stroke-width="1.1" fill-rule="evenodd"/>'
    if gloss is not None: o+=f'<path d="{path(gloss)}" fill="#050505" stroke="#55544f" stroke-width=".8" fill-rule="evenodd"/>'
    for a in getattr(aps,'geoms',[aps]):
        fill = 'rgba(30,30,28,.86)' if tint else 'rgba(120,128,126,.30)'
        o+=f'<path d="{path(a)}" fill="{BG}"/>'
        o+='<g>'+face_clip(a)+'</g>'
        o+=f'<path d="{path(a)}" fill="{fill}" stroke="none"/>'
        if fade: o+=halftone(a)
        else: o+=f'<path d="{path(a)}" fill="none" stroke="#55544f" stroke-width=".8"/>'
    if port is not None: o+=f'<path d="{path(port)}" fill="#000" stroke="#55544f" stroke-width=".8"/>'
    o+=extra+'</g>'
    o+=f'<text x="{14}" y="{H-34}" fill="{INK}" font-family="monospace" font-size="15" letter-spacing="2">{name.upper()}</text><text x="{14}" y="{H-14}" fill="{MUT}" font-family="monospace" font-size="12">{note}</text>'
    return W,H,o
_cid=[0]
def face_clip(a):
    _cid[0]+=1; i=_cid[0]
    return f'<clipPath id="c{i}"><path d="{path(a)}"/></clipPath><g clip-path="url(#c{i})">{face()}</g>'
def sheet(items, cols, out):
    W=H=0; cells=[]
    for it in items: w,h,o=draw(**it); W,H=w,h; cells.append(o)
    rows=(len(cells)+cols-1)//cols
    s=f'<svg xmlns="http://www.w3.org/2000/svg" width="{cols*W}" height="{rows*H}" viewBox="0 0 {cols*W} {rows*H}"><rect width="100%" height="100%" fill="{BG}"/>'
    for k,c in enumerate(cells): s+=f'<g transform="translate({(k%cols)*W} {(k//cols)*H})"><rect width="{W}" height="{H}" fill="none" stroke="{LINE}"/>{c}</g>'
    open(out,'w').write(s+'</svg>')
