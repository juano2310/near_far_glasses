#!/usr/bin/env python3
"""The iris of the web page, drawn strand by strand: thousands of fibres that flow round crypts, a frilled collarette, furrows and a dark rim.
Written unrolled (angle across, pupil edge at the top, white of the eye at the bottom), so that the pupil can open and close on the page.
    python3 iris.py [preview.png]      -> ../img/iris.webp"""
import math, pathlib, sys
import cairocffi as cairo, cv2, numpy as np
W, H = 4096, 1024; rng = np.random.default_rng(11); T = 2*math.pi
def smooth_noise(n, k, seed):                                     # periodic 1-D noise, k knots
    r = np.random.default_rng(seed).normal(size=k); f = np.fft.rfft(r); out = np.zeros(n//2+1, complex); out[:len(f)] = f; return np.fft.irfft(out, n)*n/k
def noise2(kx, ky, seed, w=W, h=H):                               # periodic in x
    r = np.random.default_rng(seed).normal(size=(ky+3, kx)).astype(np.float32); r = np.hstack([r[:, -2:], r, r[:, :2]]); s = w/kx
    m = np.float32([[1/s, 0, 2], [0, ky/h, 1]]); return cv2.warpAffine(r, m, (w, h), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
collar = 0.30+0.030*smooth_noise(W, 14, 1)+0.014*smooth_noise(W, 90, 2)              # where the collarette runs
crypts = []                                                        # x, rho, half width, half height
for i in range(46): x = (i+rng.uniform(-.45, .45))*W/46; c = collar[int(x) % W]; crypts.append((x % W, c+rng.uniform(.03, .10), rng.uniform(16, 44), rng.uniform(.035, .10)))
for i in range(26): crypts.append((rng.uniform(0, W), rng.uniform(.55, .86), rng.uniform(8, 22), rng.uniform(.03, .07)))
CX, CR, CW, CH = np.array(crypts).T
wob = noise2(60, 5, 3)*13+noise2(180, 7, 4)*4.5
def flow(x, rho):                                                 # sideways shift of a fibre that started at x
    d = (x-CX+W/2) % W-W/2; v = (rho-CR)/CH; g = np.exp(-v*v*1.15); push = np.sum(np.tanh(d/(CW*.35))*CW*.92*g*np.exp(-np.abs(d)/(CW*2.6)))
    return x+push+wob[min(H-1, int(rho*H)), int(x) % W]
def layer(): s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W+512, H); c = cairo.Context(s); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND); return s, c
def done(s): a = np.frombuffer(s.get_data(), np.uint8).reshape(H, -1, 4).astype(np.float32)/255; m = a[:, 256:256+W].copy(); m[:, :256] += a[:, W+256:]*(1-m[:, :256, 3:]); m[:, -256:] += a[:, :256]*(1-m[:, -256:, 3:]); return m[..., [2, 1, 0, 3]]
def strand(c, x0, r0, r1, wd, col, al, n=26, bend=0):
    pts = []
    for i in range(n+1): r = r0+(r1-r0)*i/n; pts.append((flow(x0+bend*math.sin(math.pi*i/n), r)+256, r*H))
    for k in range(3):                                            # tapered: three overlapping strokes, the middle one the widest
        a, b = ((0, n), (n//6, n-n//6), (n//3, n-n//3))[k]; c.set_source_rgba(*col, al*(.45, .4, .35)[k]); c.set_line_width(wd*(.45, .8, 1.15)[k]); c.move_to(*pts[a]); [c.line_to(*q) for q in pts[a+1:b+1]]; c.stroke()
mix = lambda a, b, t: tuple(p+(q-p)*t for p, q in zip(a, b))
# colours: amber round the pupil, then slate, steel and a trace of green
def tint(r, x):
    k = collar[int(x) % W]; t = np.clip((r-k-.02+rng.normal(0, .085))/.30, 0, 1); a = mix((.80, .50, .20), (.93, .70, .38), rng.uniform()); b = mix((.40, .56, .62), (.70, .82, .84), rng.uniform()**1.4); return mix(a, b, float(t*t*(3-2*t)))
rho = np.linspace(0, 1, H, dtype=np.float32)[:, None]
kk = collar[None].astype(np.float32); t = np.clip((rho-kk+.08+.05*noise2(120, 3, 9))/.42, 0, 1); t = t*t*(3-2*t)
base = np.stack([np.array(a, np.float32)*(1-t)+np.array(b, np.float32)*t for a, b in zip((.20, .095, .030), (.055, .115, .145))], -1)
base *= (1+.35*noise2(26, 4, 5)[..., None]*.6)
img = np.clip(base, 0, 1)
def over(img, L): return img*(1-L[..., 3:])+L[..., :3]
s, c = layer()                                                    # deep, broad and dim
for i in range(1500):
    x = rng.uniform(0, W); r0 = rng.uniform(.0, .45); strand(c, x, r0, min(1, r0+rng.uniform(.3, .7)), rng.uniform(5, 13), mix(tint(r0+.25, x), (0, 0, 0), .55), .30)
img = over(img, cv2.GaussianBlur(done(s), (0, 0), 2.2))
back = img.copy()
s, c = layer()                                                    # dark gaps
for i in range(2600):
    x = rng.uniform(0, W); r0 = rng.uniform(.02, .8); strand(c, x, r0, min(1, r0+rng.uniform(.12, .5)), rng.uniform(1.5, 5), (.012, .018, .02), .5)
img = over(img, cv2.GaussianBlur(done(s), (0, 0), .9))
for wd, n, al, dark in ((3.4, 2300, .55, .28), (2.0, 4200, .62, .10), (1.15, 5200, .75, -.12)):      # the fibres, from the back to the front
    s, c = layer()
    for i in range(n):
        x = rng.uniform(0, W); inner = rng.uniform() < .30; k = collar[int(x) % W]
        r0, r1 = (rng.uniform(.0, .06), k+rng.uniform(-.06, .05)) if inner else (k+rng.uniform(-.05, .14), rng.uniform(.62, 1.0))
        if rng.uniform() < .22: r0 = rng.uniform(k, .75); r1 = r0+rng.uniform(.1, .3)
        q = tint((r0+r1)/2, x); q = mix(q, (0, 0, 0), dark) if dark > 0 else mix(q, (1, 1, 1), -dark*rng.uniform()); g = rng.uniform(.5, 1.0)
        c.save(); c.translate(1.5, .5); strand(c, x, r0, min(r1, 1), wd*1.5, (0, 0, 0), al*.5, 20); c.restore(); strand(c, x, r0, min(r1, 1), wd*rng.uniform(.6, 1.5), tuple(v*g for v in q), al, 26, rng.normal(0, 5))
    img = over(img, done(s))
s, c = layer()                                                    # collarette: a frill of short arcs that overlap like lace
for i in range(1500):
    x = rng.uniform(0, W); q = mix((.96, .72, .38), (.86, .88, .80), rng.uniform()**2); g = rng.uniform(.35, .95); a = rng.uniform(.004, .032); w2 = rng.uniform(10, 42); lift = rng.normal(0, .012); c.set_source_rgba(*(v*g for v in q), .34); c.set_line_width(rng.uniform(1.0, 3.6)); n = 16
    for j in range(n+1): u = x+w2*(j/n-.5)*2; c.line_to(256+u, (np.interp(u % W, np.arange(0, W, 32), collar[::32])+lift-a*math.cos(math.pi*(j/n-.5)))*H)
    c.stroke()
img = over(img, done(s))
m = np.ones((H, W), np.float32)                                   # crypts, furrows, ruff and rim as shade
yy = np.arange(H, dtype=np.float32)[:, None]/H; xx = np.arange(W, dtype=np.float32)[None]
for x, r, w, h in crypts:
    d = (xx-x+W/2) % W-W/2; y0, y1 = max(0, int((r-2*h)*H)), min(H, int((r+2*h)*H)); e = (d/w)**2+((yy[y0:y1]-r)/h)**2; m[y0:y1] *= 1-.70*np.exp(-e**1.2*1.1)
for r0, a, seed in ((.60, .16, 21), (.70, .20, 22), (.78, .20, 23), (.85, .16, 24)):
    y = r0+.012*smooth_noise(W, 24, seed)[None]; on = np.clip(.5+.7*smooth_noise(W, 11, seed+50), 0, 1)[None]; m *= 1-a*on*np.exp(-((yy-y)/.010)**2)+.5*a*on*np.exp(-((yy-y-.016)/.010)**2)
bead = .016+.0035*smooth_noise(W, 110, 31)[None]+.0018*smooth_noise(W, 300, 32)[None]
m *= .05+.95*np.clip((yy-bead)/.030, 0, 1)**1.1                   # the ruff at the pupil
rim = np.clip((yy-.80-.02*smooth_noise(W, 30, 33)[None])/.20, 0, 1); m *= 1-.90*rim**1.7
img = np.clip(img*m[..., None]*1.12, 0, 1); img += (cv2.GaussianBlur(img, (0, 0), 1.0)-cv2.GaussianBlur(img, (0, 0), 7))*.5
img = np.clip(img, 0, 1); out = (img*255+.5).astype(np.uint8)
cv2.imwrite(str(pathlib.Path(__file__).resolve().parent.parent / 'img/iris.webp'), out[..., ::-1], [cv2.IMWRITE_WEBP_QUALITY, 84])
if len(sys.argv) > 1:                                             # flat look at it, rolled up
    N = 1400; y, x = np.mgrid[:N, :N].astype(np.float32); x -= N/2; y -= N/2; r = np.hypot(x, y)/(N/2)*1.04; a = (np.arctan2(y, x)/T) % 1; P = .34
    q = cv2.remap(np.hstack([out, out[:, :8]]), (a*W).astype(np.float32), ((r-P)/(1-P)*(H-1)).astype(np.float32), cv2.INTER_AREA if 0 else cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT); q[(r < P) | (r > 1)] = 0; cv2.imwrite(sys.argv[1], q[..., ::-1])
