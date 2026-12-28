"""Thin Alvarez pair for a +1.00 add: thickness, clearance and off-axis astigmatism, with the project's own ray trace."""
import sys, numpy as np
sys.path.insert(0,__import__('os').path.join(__import__('os').path.dirname(__import__('os').path.abspath(__file__)),'..'))
import optics_check as oc
p=oc.p
S=np.linspace(-1,1,161); X,Y=np.meshgrid(S*p.pl_a,S*p.pl_b); M=(np.abs(X)/p.pl_a)**p.pl_n+(np.abs(Y)/p.pl_b)**p.pl_n<=1
def setup(k,t0,gap):
    oc.A=p.pl_A*k; oc.D=p.pl_D*k; oc.T0=t0; oc.Z4=oc.Z1+2*t0+gap
def gapmin(tr):   # rear z=Z1+f(x,y); front z=Z4-f(-(x+tr),y)
    U=-(X+tr); m=M&((np.abs(U)/p.pl_a)**p.pl_n+(np.abs(Y)/p.pl_b)**p.pl_n<=1)
    return float((oc.Z4-oc.f(U,Y)-oc.Z1-oc.f(X,Y))[m].min())
def report(name,k,t0,gap,near):
    setup(k,t0,gap); T=oc.f(X,Y)[M]
    out=[]
    for tag,tr in (('far',0.0),('near',near)):
        r={}
        for lim in (12,18,24):
            s=[];c=[]
            for a in range(0,360,15):
                for g in ((0,) if lim==0 else (lim/2,lim)):
                    x,y=oc.gaze_xy(g*np.cos(np.radians(a)),g*np.sin(np.radians(a)))
                    if oc.through(x,y,tr):
                        q=oc.local_power(x,y,tr); s.append(q[0]); c.append(q[1])
            r[lim]=(min(s),max(s),max(c))
        s0=oc.local_power(-tr/2,0,tr,parallel=True)[0]
        out.append(f"{tag}: centre {s0:+.2f} D | "+' | '.join(f"{l} deg: {r[l][0]:+.2f}..{r[l][1]:+.2f}, cyl {r[l][2]:.2f}" for l in r))
    m=2*T.mean()*np.pi  # placeholder
    area=M.mean()*4*p.pl_a*p.pl_b
    print(f"{name}\n  plate {T.min():.2f}..{T.max():.2f} mm, pair {2*t0+gap:.2f} mm, least gap {gapmin(near):.2f} mm, one plate {area*T.mean()*1.18e-3:.2f} g\n  "+'\n  '.join(out))
print('sag half range now', round(float((oc.f(X,Y)[M]).max()-1.85),2))
report('Rev A plates, 3.0 mm for 2.5 D',1.0,1.85,0.70,3.0)
report('Rev A plates, only 1.2 mm for 1.0 D',1.0,1.85,0.70,1.18)
for tr in (3.0,2.0):
    k=1.0/2.5*3.0/tr
    report(f'new plate, {tr} mm for 1.0 D, k={k:.2f}',k,1.10 if tr==3 else 1.30,0.40,tr)
