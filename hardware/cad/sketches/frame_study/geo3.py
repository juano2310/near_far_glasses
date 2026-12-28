"""Massing v2: swept flat-top blade with facets. mm, X left, Y up, Z forward."""
import json, math, sys
import numpy as np, trimesh, cairosvg
from shapely.geometry import Polygon, box, Point
from shapely import affinity
sys.path.insert(0,'/tmp/study'); from study import sup, mir, ex
ZR, ZF = 12.0, 20.55
TOPC, CORN, RIM = 2.5, 4.5, 0.9
def ext(poly, z0, z1):
    out=[]
    for g in getattr(poly,'geoms',[poly]):
        m=trimesh.creation.extrude_polygon(g, z1-z0); m.apply_translation((0,0,z0)); out.append(m)
    return trimesh.util.concatenate(out)
def prism(pts2d, axis, a0, a1):
    """triangular or polygonal prism: pts in the plane normal to axis ('x': (y,z), 'y': (x,z))"""
    m=trimesh.creation.extrude_polygon(Polygon(pts2d), a1-a0)
    if axis=='x': T=np.array([[0,0,1,a0],[1,0,0,0],[0,1,0,0],[0,0,0,1]],float)
    else: T=np.array([[1,0,0,0],[0,0,1,a0],[0,-1,0,0],[0,0,0,1]],float)
    m.apply_transform(T); m.fix_normals(); return m
def vol(m):
    if not m.is_volume:
        m.merge_vertices(); m.update_faces(m.nondegenerate_faces()); m.fix_normals()
    return m
def cut(m, cutters):
    m=vol(m)
    for c in cutters:
        c=vol(c)
        if not (m.is_volume and c.is_volume): print('not a volume:', m.is_volume, c.is_volume, m.is_watertight, c.is_watertight)
        m=trimesh.boolean.difference([m,c],engine='manifold',check_volume=False)
    return m
def flipx(m): m=m.copy(); m.apply_transform(np.diag([-1,1,1,1])); m.invert(); return m
half=[(0,25),(72.3,25),(72.3,10.2),(58.55,-17.3),(55.55,-20.3),(20.3,-20.3),(4.3,-4.3),(0,-4.3)]   # 1:2 rake from the temple to the cheek
body2=mir(Polygon(half))
# lens zone: navigator octagon inside the field opening (superellipse 17.8 x 13.4, n 2.4)
def nav(k=1.0):
    a,b=16.9*k,12.6*k; un,ut,lt,ln=4.2*k,4.2*k,6.0*k,8.6*k   # cuts: upper nasal, upper temporal, lower temporal, lower nasal
    return Polygon([(-a+un,b),(a-ut,b),(a,b-ut),(a,-b+lt),(a-lt,-b),(-a+ln,-b),(-a,-b+ln),(-a,b-un)])
field=sup(17.8,13.4,2.4)
def octa(a,b,c): return Polygon([(-a+c,b),(a-c,b),(a,b-c),(a,-b+c),(a-c,-b),(-a+c,-b),(-a,-b+c),(-a,b-c)])
ZONE=sys.argv[1] if len(sys.argv)>1 else 'oval'
shape={'oval':sup(17.8,13.4,2.0), 'squircle':sup(17.8,13.4,2.4), 'octa':octa(16.0,11.6,5.5)}[ZONE]
print(ZONE,'inside field:',field.buffer(0.05).contains(shape),'area',round(shape.area),'of',round(field.area))
apL=affinity.translate(shape,ex,0)
ap=mir(apL)
port=Polygon([(-6.1,7.2),(6.1,7.2),(6.1,16.2),(-3.1,16.2),(-6.1,13.2)])
# cutters
BIG=200
topc=prism([(25-TOPC,ZF+.01),(25+.01,ZF+.01),(25+.01,ZF-TOPC)],'x',-BIG,BIG)
def corner(s):
    m=prism([(72.3-CORN,ZF+.01),(72.3+.01,ZF+.01),(72.3+.01,ZF-CORN)],'y',-BIG,BIG)   # (x,z)
    return m if s>0 else flipx(m)
bodym=ext(body2.difference(ap.buffer(0.5)).difference(port.buffer(0.25)), ZR, ZF)
bodym=cut(bodym,[topc,corner(1),corner(-1)])
# the glass: inset from the faceted face
face=body2.intersection(box(-(72.3-CORN),-99,72.3-CORN,25-TOPC)).buffer(-RIM,join_style=2)
pocket=ext(face.buffer(0.02), ZF-1.0, ZF+1)
bodym=cut(bodym,[pocket])
glass=ext(face.difference(port), ZF-1.0, ZF)
def temple(s, h=14.4, w=7.8, L=97.5, ch=1.3, splay=4.0, droop=5.0):
    x1=72.3; x0=x1-w; yt=25.0; yb=yt-h
    sec=Polygon([(x0,yt),(x1-ch,yt),(x1,yt-ch),(x1,yb+ch),(x1-ch,yb),(x0,yb)])
    m=ext(sec,ZR-L,ZR)
    # the corner facet runs on from the front; the underside rises behind the cell
    m=cut(m,[prism([(yb-.01,ZR-58),(yb-.01,ZR-L-.01),(yb+6.0,ZR-L-.01)],'x',x0-1,x1+1)])
    tip=ext(Polygon([(x0+.9,yt),(x1-.9,yt),(x1-.9,yb+6.0),(x0+.9,yb+6.0)]),ZR-L-40,ZR-L)
    tip=cut(tip,[prism([(yb+5.9,ZR-L),(yb+5.9,ZR-L-40.1),(yt-4.6,ZR-L-40.1)],'x',x0,x1)])
    tip.apply_transform(trimesh.transformations.rotation_matrix(math.radians(-36),(1,0,0),(x1,yt,ZR-L)))
    out=[]
    for p in (m,tip):
        p.apply_transform(trimesh.transformations.rotation_matrix(math.radians(-droop),(1,0,0),(0,yt,ZR)))
        p.apply_transform(trimesh.transformations.rotation_matrix(math.radians(splay),(0,1,0),(x1,0,ZR)))
        out.append(p if s>0 else flipx(p))
    return out
def pod(s):
    m=prism([(-20.3,ZR),(-20.3,ZR-4.0),(-14.3,ZR-10.0),(-9.5,ZR-10.0),(-1.5,ZR)],'x',40.0,57.5)
    m=cut(m,[prism([(40-.01,ZR+.01),(40-.01,ZR-11),(47,ZR-11)],'y',-30,10), prism([(57.51,ZR+.01),(57.51,ZR-11),(50.5,ZR-11)],'y',-30,10)])
    return m if s>0 else flipx(m)
def pad(s):
    m=prism([(-19.5,ZR),(-8,ZR),(-10,ZR-6.0),(-17.5,ZR-6.0)],'x',0,2.6)
    m.apply_transform(trimesh.transformations.rotation_matrix(math.radians(-45),(0,0,1))); m.apply_translation((12.2,-6.0,0))
    return m if s>0 else flipx(m)
tl,tr=temple(1),temple(-1)
g=dict(satin=[bodym,pod(1),pod(-1),tl[0],tr[0],ext(port,ZR+2.0,ZR+2.5)], gloss=[glass], soft=[pad(1),pad(-1),tl[1],tr[1]])
d={}
for k_,ms in g.items():
    m=trimesh.util.concatenate(ms); d[k_]=dict(v=np.round(m.vertices,3).tolist(), f=m.faces.tolist())
d['_face']=dict(bounds=list(face.bounds), z=ZF-1.0)
json.dump(d,open(f'/tmp/mass/V3{ZONE}.json','w'))
# the print behind the glass: black, lens zones clear with a halftone fade. One file per tint.
PX=20.0; x0,y0,x1,y1=face.bounds; Wp,Hp=int((x1-x0)*PX),int((y1-y0)*PX)
def P(g):
    d_=''
    for q in getattr(g,'geoms',[g]):
        d_+='M'+' L'.join(f'{(x-x0)*PX:.1f} {(y1-y)*PX:.1f}' for x,y in q.exterior.coords)+'Z'
    return d_
def dots(a, width=2.4, pitch=0.40):
    s=''; minx,miny,maxx,maxy=a.bounds; y=miny; row=0
    while y<maxy:
        x=minx+(pitch/2 if row%2 else 0)
        while x<maxx:
            p=Point(x,y)
            if a.contains(p):
                dd=a.exterior.distance(p)
                if dd<width:
                    r=pitch*0.60*(1-dd/width)**0.85
                    if r>0.02: s+=f'<circle cx="{(x-x0)*PX:.1f}" cy="{(y1-y)*PX:.1f}" r="{r*PX:.2f}"/>'
            x+=pitch
        y+=pitch*0.866; row+=1
    return s
dd=''.join(dots(a) for a in ap.geoms)
br=''
for sx in (-1,1):
    for qx in (-1,1):
        for qy in (-1,1):
            X,Y=(sx*ex+qx*16.4-x0)*PX,(y1-qy*12.4)*PX; L=3.0*PX
            br+=f'<path d="M{X-qx*L:.1f} {Y:.1f} H{X:.1f} V{Y+qy*L:.1f}" fill="none" stroke="#fff" stroke-width="{0.24*PX:.1f}"/>'
for name,op in (('clear',0.0),('smoke',0.45),('noir',0.86)):
    svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="{Wp}" height="{Hp}"><path d="{P(face)}" fill="#000"/><path d="{P(ap)}" fill="#fff"/><path d="{P(ap)}" fill="#000" opacity="{op}"/><g fill="#000">{dd}</g>{br}</svg>'
    cairosvg.svg2png(bytestring=svg.encode(),write_to=f'/tmp/mass/print_{ZONE}_{name}.png')
print('ok',Wp,Hp)
