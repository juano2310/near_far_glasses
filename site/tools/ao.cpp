// How much light reaches each spot of a part: rays from every texel of the unwrapped surface, stopped by the part itself within `reach` mm.
// ao in.bin out.raw size rays reach      in: int nparts, then per part int ntri, float v[ntri][3][3], n[ntri][3][3], uv[ntri][3][2]
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <thread>
#include <vector>
struct V { float x, y, z; V operator+(V b) const { return {x+b.x, y+b.y, z+b.z}; } V operator-(V b) const { return {x-b.x, y-b.y, z-b.z}; } V operator*(float s) const { return {x*s, y*s, z*s}; } };
static float dot(V a, V b) { return a.x*b.x+a.y*b.y+a.z*b.z; } static V cross(V a, V b) { return {a.y*b.z-a.z*b.y, a.z*b.x-a.x*b.z, a.x*b.y-a.y*b.x}; } static V norm(V a) { return a*(1/std::sqrt(std::max(1e-20f, dot(a, a)))); }
struct Tri { V a, e1, e2, c; }; struct Node { V lo, hi; int l, n; };
struct Bvh { std::vector<Tri> t; std::vector<Node> k;
  int build(int a, int b) { int i = k.size(); k.push_back({}); V lo{1e9, 1e9, 1e9}, hi{-1e9, -1e9, -1e9}; for (int j = a; j < b; j++) for (V p : {t[j].a, t[j].a+t[j].e1, t[j].a+t[j].e2}) { lo = {std::min(lo.x, p.x), std::min(lo.y, p.y), std::min(lo.z, p.z)}; hi = {std::max(hi.x, p.x), std::max(hi.y, p.y), std::max(hi.z, p.z)}; }
    k[i].lo = lo; k[i].hi = hi; if (b-a <= 4) { k[i].l = a; k[i].n = b-a; return i; } V d = hi-lo; int ax = d.x > d.y && d.x > d.z ? 0 : d.y > d.z ? 1 : 2, m = (a+b)/2; std::nth_element(t.begin()+a, t.begin()+m, t.begin()+b, [&](const Tri &p, const Tri &q) { return (&p.c.x)[ax] < (&q.c.x)[ax]; }); build(a, m); int r = build(m, b); k[i].l = r; k[i].n = 0; return i; }
  float hit(V o, V d, float far) const { V q{1/d.x, 1/d.y, 1/d.z}; int st[64], s = 0; st[s++] = 0; while (s) { int i = st[--s]; const Node &n = k[i]; float a = (n.lo.x-o.x)*q.x, b = (n.hi.x-o.x)*q.x, t0 = std::min(a, b), t1 = std::max(a, b); a = (n.lo.y-o.y)*q.y; b = (n.hi.y-o.y)*q.y; t0 = std::max(t0, std::min(a, b)); t1 = std::min(t1, std::max(a, b)); a = (n.lo.z-o.z)*q.z; b = (n.hi.z-o.z)*q.z; t0 = std::max(t0, std::min(a, b)); t1 = std::min(t1, std::max(a, b)); if (t1 < std::max(t0, 0.f) || t0 > far) continue;
      if (n.n) { for (int j = n.l; j < n.l+n.n; j++) { const Tri &T = t[j]; V p = cross(d, T.e2); float det = dot(T.e1, p); if (std::fabs(det) < 1e-9f) continue; float f = 1/det; V r = o-T.a; float u = dot(r, p)*f; if (u < 0 || u > 1) continue; V z = cross(r, T.e1); float v = dot(d, z)*f; if (v < 0 || u+v > 1) continue; float h = dot(T.e2, z)*f; if (h > 1e-4f && h < far) far = h; } }
      else { st[s++] = i+1; st[s++] = n.l; } } return far; } };
int main(int c, char **v) {
  FILE *f = fopen(v[1], "rb"); int N = atoi(v[3]), S = atoi(v[4]); float reach = atof(v[5]); int np; if (!f || fread(&np, 4, 1, f) != 1) return 1; std::vector<float> sum(N*N, 0), cnt(N*N, 0);
  std::vector<V> dir; for (int i = 0; i < S; i++) { float u = (i+.5f)/S, a = i*2.399963f, r = std::sqrt(u); dir.push_back({r*std::cos(a), r*std::sin(a), std::sqrt(1-u)}); }
  for (int p = 0; p < np; p++) { int nt; if (fread(&nt, 4, 1, f) != 1) return 1; std::vector<float> A(nt*24); if (fread(A.data(), 4, nt*24, f) != (size_t)nt*24) return 1; Bvh B; for (int i = 0; i < nt; i++) { V *q = (V *)&A[i*9]; B.t.push_back({q[0], q[1]-q[0], q[2]-q[0], (q[0]+q[1]+q[2])*(1/3.f)}); } B.build(0, nt); float *Nn = &A[nt*9], *U = &A[nt*18];
    auto work = [&](int id) { for (int i = id; i < nt; i += 2) { V *q = (V *)&A[i*9], *n = (V *)&Nn[i*9]; float *u = &U[i*6]; float x[3], y[3]; for (int k = 0; k < 3; k++) { x[k] = u[2*k]*N-.5f; y[k] = u[2*k+1]*N-.5f; } float ar = (x[1]-x[0])*(y[2]-y[0])-(x[2]-x[0])*(y[1]-y[0]); if (std::fabs(ar) < 1e-7f) continue; V g = norm(cross(q[1]-q[0], q[2]-q[0]));
      int x0 = std::max(0, (int)std::floor(std::min({x[0], x[1], x[2]})-1)), x1 = std::min(N-1, (int)std::ceil(std::max({x[0], x[1], x[2]})+1)), y0 = std::max(0, (int)std::floor(std::min({y[0], y[1], y[2]})-1)), y1 = std::min(N-1, (int)std::ceil(std::max({y[0], y[1], y[2]})+1));
      for (int Y = y0; Y <= y1; Y++) for (int X = x0; X <= x1; X++) { float b = ((X-x[0])*(y[2]-y[0])-(x[2]-x[0])*(Y-y[0]))/ar, cc = ((x[1]-x[0])*(Y-y[0])-(X-x[0])*(y[1]-y[0]))/ar, a = 1-b-cc; float e = 1.0f*std::sqrt(1/std::fabs(ar)); bool in = a >= -1e-4 && b >= -1e-4 && cc >= -1e-4; if (!in && (a < -e || b < -e || cc < -e)) continue; float w = in ? 1.f : .001f; a = std::clamp(a, 0.f, 1.f); b = std::clamp(b, 0.f, 1.f); cc = std::clamp(cc, 0.f, 1.f); float k = 1/(a+b+cc); V o = q[0]*(a*k)+q[1]*(b*k)+q[2]*(cc*k), m = norm(n[0]*a+n[1]*b+n[2]*cc); if (dot(m, g) < 0) m = g; V t = norm(std::fabs(m.x) > .7f ? cross(m, {0, 1, 0}) : cross(m, {1, 0, 0})), s = cross(m, t); float rot = std::fmod(52.9829189f*std::fmod(.06711056f*X+.00583715f*Y, 1.f), 1.f)*6.2832f, co = std::cos(rot), si = std::sin(rot), L = 0; o = o+g*.012f;
        for (V d : dir) { float dx = d.x*co-d.y*si, dy = d.x*si+d.y*co; V r = t*dx+s*dy+m*d.z; if (dot(r, g) < 0) continue; float h = B.hit(o, r, reach); float z = h/reach; L += z >= .999f ? 1 : z*z*.6f; } L /= S; int j = Y*N+X; sum[j] += L*w; cnt[j] += w; } } };
    std::thread a(work, 0), b(work, 1); a.join(); b.join(); fprintf(stderr, "%d ", p); }
  std::vector<unsigned char> im(N*N, 255); std::vector<float> z(N*N); for (int i = 0; i < N*N; i++) z[i] = cnt[i] > 0 ? sum[i]/cnt[i] : -1;
  for (int k = 0; k < 6; k++) { auto q = z; for (int y = 1; y < N-1; y++) for (int x = 1; x < N-1; x++) if (q[y*N+x] < 0) { float s = 0, n = 0; for (int d : {-1, 1, -N, N, -N-1, -N+1, N-1, N+1}) if (q[y*N+x+d] >= 0) { s += q[y*N+x+d]; n++; } if (n) z[y*N+x] = s/n; } }
  for (int i = 0; i < N*N; i++) im[i] = z[i] < 0 ? 255 : (unsigned char)std::lround(255*std::clamp(z[i], 0.f, 1.f)); FILE *o = fopen(v[2], "wb"); fwrite(im.data(), 1, N*N, o); fclose(o); }
