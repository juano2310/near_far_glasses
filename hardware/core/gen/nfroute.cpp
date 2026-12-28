// nfroute: small grid router for dense boards. Negotiated congestion (PathFinder), exact clearances on a 0.05 mm grid,
// 45 degree geometry, no via in pad, every plane-net pad gets its own short run to a via.
// usage: nfroute in.txt out.txt iterations seed
#include <bits/stdc++.h>
using namespace std;
typedef pair<double,double> P2;
static const double G=0.05; static const double EPS=1e-6;
int NX,NY,NL; double X0,Y0;
struct Net{string name; double w; int k; bool plane; vector<int> pads;};
struct Pad{int net; int lay; vector<P2> poly; double cx,cy; bool vip=false;};      // lay: signal layer index, -1 = all
struct Seg{int net,lay; double x1,y1,x2,y2,w;}; struct Via{int net; double x,y;};
vector<Net> nets; vector<Pad> pads; vector<Seg> fseg; vector<Via> fvia; vector<double> LC, LH, LV; vector<string> lname;
double MARG=2.0; double CLR=0.1, VR=0.2, EDGE=0.2, VPAD=0.1, VCOST=14, BEND=0.6; double HH=0.45;
vector<double> W; int KV; // width classes, KV = via class index
static double segd(double px,double py,double ax,double ay,double bx,double by){double dx=bx-ax,dy=by-ay,l=dx*dx+dy*dy,t=l>0?((px-ax)*dx+(py-ay)*dy)/l:0; t=max(0.,min(1.,t)); return hypot(px-ax-t*dx,py-ay-t*dy);}
static bool inside(const vector<P2>&p,double x,double y){bool c=false; for(size_t i=0,j=p.size()-1;i<p.size();j=i++) if((p[i].second>y)!=(p[j].second>y)&&x<(p[j].first-p[i].first)*(y-p[i].second)/(p[j].second-p[i].second)+p[i].first)c=!c; return c;}
static double polyd(const vector<P2>&p,double x,double y){if(inside(p,x,y))return 0; double d=1e9; for(size_t i=0,j=p.size()-1;i<p.size();j=i++) d=min(d,segd(x,y,p[j].first,p[j].second,p[i].first,p[i].second)); return d;}
static double edged(const vector<P2>&p,double x,double y){double d=1e9; for(size_t i=0,j=p.size()-1;i<p.size();j=i++) d=min(d,segd(x,y,p[j].first,p[j].second,p[i].first,p[i].second)); return inside(p,x,y)?d:-d;}
// maps: [k][lay][mid][cell]
inline size_t idx(int k,int l,int m,int x,int y){return ((((size_t)k*NL+l)*2+m)*NY+y)*NX+x;}
vector<int> stat_;           // 0 free, >0 only for that net, -1 blocked
vector<unsigned short> occ;  // number of foreign stamps
vector<float> histT; vector<float> histV;
void block(int k,int l,int m,int x,int y,int net){int&s=stat_[idx(k,l,m,x,y)]; if(net<=0)s=-1; else if(s==0)s=net; else if(s!=net)s=-1;}
template<class F> void area(double x1,double y1,double x2,double y2,double r,int m,F f){double o=m?0.5:0; int a=max(0,(int)floor((x1-r-X0)/G-o)),b=min(NX-1,(int)ceil((x2+r-X0)/G-o)),c=max(0,(int)floor((y1-r-Y0)/G-o)),d=min(NY-1,(int)ceil((y2+r-Y0)/G-o)); for(int y=c;y<=d;y++)for(int x=a;x<=b;x++)f(x,y,X0+(x+o)*G,Y0+(y+o)*G);}
vector<unsigned short> seen; unsigned short sgen=0;
double thr(int k,double hw){return k==KV? hw+CLR+VR : hw+CLR+W[k]/2;}
// columns of row y (world) that lie closer than r to the segment: the region is convex, so one interval per row
inline bool span(double y,double x1,double y1,double x2,double y2,double r,double&lo,double&hi){ lo=1e9;hi=-1e9; auto disk=[&](double cx,double cy){double d=r*r-(y-cy)*(y-cy); if(d>0){d=sqrt(d);lo=min(lo,cx-d);hi=max(hi,cx+d);}}; disk(x1,y1); if(x1!=x2||y1!=y2){disk(x2,y2); double L=hypot(x2-x1,y2-y1),nx=-(y2-y1)/L*r,ny=(x2-x1)/L*r; double qx[4]={x1+nx,x2+nx,x2-nx,x1-nx},qy[4]={y1+ny,y2+ny,y2-ny,y1-ny}; for(int i=0,j=3;i<4;j=i++){ double ya=qy[i],yb=qy[j]; if((ya>y)!=(yb>y)){double x=qx[i]+(y-ya)/(yb-ya)*(qx[j]-qx[i]); lo=min(lo,x);hi=max(hi,x);} } } return hi>lo; }
void stamp(int lay,double x1,double y1,double x2,double y2,double hw,int sgn,bool isvia){
  for(int k=0;k<=KV;k++)for(int m=0;m<2;m++){ if(k==KV&&m)continue; double r=thr(k,hw)-EPS; if(k==KV&&isvia)r=max(r,HH-EPS); double o=m?0.5:0; int c=max(0,(int)floor((min(y1,y2)-r-Y0)/G-o)),d=min(NY-1,(int)ceil((max(y1,y2)+r-Y0)/G-o));
    for(int y=c;y<=d;y++){ double lo,hi; if(!span(Y0+(y+o)*G,x1,y1,x2,y2,r,lo,hi))continue; int a=max(0,(int)ceil((lo-X0)/G-o)),b=min(NX-1,(int)floor((hi-X0)/G-o)); if(a>b)continue;
      for(int l=0;l<NL;l++){ if(!isvia&&l!=lay)continue; if(k==KV&&isvia&&l)continue; size_t q=idx(k,l,m,0,y); unsigned short*oc=&occ[q],*se=&seen[q]; const unsigned short g=sgen,w=(unsigned short)sgn; for(int x=a;x<=b;x++){ unsigned short nw=se[x]!=g; oc[x]+=(unsigned short)(nw*w); se[x]=g; } } } } }
void statseg(int net,int lay,double x1,double y1,double x2,double y2,double hw,bool isvia){
  for(int k=0;k<=KV;k++)for(int l=0;l<NL;l++){ if(!isvia&&l!=lay)continue; for(int m=0;m<2;m++){ if(k==KV&&m)continue; double r=thr(k,hw); if(k==KV&&isvia)r=max(r,HH);
    area(min(x1,x2),min(y1,y2),max(x1,x2),max(y1,y2),r,m,[&](int x,int y,double px,double py){ double d=segd(px,py,x1,y1,x2,y2); if(d<r-EPS) block(k,l,m,x,y,net); if(k==KV&&isvia&&d<HH-EPS)block(k,l,m,x,y,0);});}}}
struct Node{int x,y,l;}; struct Path{vector<Node> n; bool endvia=false;};
struct Route{vector<Path> paths; set<pair<int,int>> vias;};
vector<Route> R;
void stampRoute(int i,int s){ if(++sgen==0){fill(seen.begin(),seen.end(),0);sgen=1;} Route&r=R[i]; double hw=nets[i].w/2; set<array<int,5>> done;
  for(auto&p:r.paths)for(size_t a=0;a+1<p.n.size();a++){auto&u=p.n[a];auto&v=p.n[a+1]; if(u.l==v.l) stamp(u.l,X0+u.x*G,Y0+u.y*G,X0+v.x*G,Y0+v.y*G,hw,s,false);}
  for(auto&v:r.vias)stamp(0,X0+v.first*G,Y0+v.second*G,X0+v.first*G,Y0+v.second*G,VR,s,true);}
// ---- search
// one record per cell, the direction of arrival rides along (4 times faster than one per direction)
struct Rec{float g;int from;int mark;int d;}; vector<Rec> rec; vector<int> vmark; int gen_=0; map<int,vector<char>> REG; vector<unsigned char> tgt; vector<int> tlist;
static const int DX[8]={1,1,0,-1,-1,-1,0,1},DY[8]={0,1,1,1,0,-1,-1,-1};
int BX0=0,BY0=0,BX1=1<<20,BY1=1<<20; double PF=0.5,HF=1,HI=0.5; double PFC=300; float HW=1.0f; bool hard=false,FAST=false;
inline size_t cid(int l,int x,int y){return ((size_t)l*NY+y)*NX+x;}
bool search(int i,const vector<Node>&src,const vector<char>&isTree,bool toPlane,Path&out){
  int k=nets[i].k; gen_++; typedef pair<float,int> Q; priority_queue<Q,vector<Q>,greater<Q>> pq; 
  int bx0=1e9,by0=1e9,bx1=-1,by1=-1; if(!toPlane)for(int t:tlist){int x=t%NX,y=(t/NX)%NY; bx0=min(bx0,x);bx1=max(bx1,x);by0=min(by0,y);by1=max(by1,y);}
  auto H=[&](int x,int y)->float{ if(toPlane)return 0; int dx=max({0,bx0-x,x-bx1}),dy=max({0,by0-y,y-by1}); return HW*(max(dx,dy)+0.4142f*min(dx,dy));};
  auto rel=[&](int l,int x,int y,int d,float g,int fr){ size_t s=cid(l,x,y); Rec&q=rec[s]; if(q.mark!=gen_||g<q.g-1e-5){q.mark=gen_;q.g=g;q.from=fr;q.d=d; pq.push({g+H(x,y),(int)s});}};
  for(auto&n:src) rel(n.l,n.x,n.y,8,0,-1);
  int goal=-1; bool gv=false; double lim=toPlane?(PF*60+400):1e9;
  while(!pq.empty()){ auto [f,s]=pq.top();pq.pop(); int d=rec[s].d; size_t c=s; int x=c%NX,y=(c/NX)%NY,l=c/NX/NY; if(f>rec[s].g+H(x,y)+1e-3)continue; float g=rec[s].g;
    if(g>lim)break;
    if(toPlane){ // arrived on a plane via?
      if(d==8&&rec[s].from>=0){ size_t pc=rec[s].from; auto rg=REG.find(i); if((int)(pc/NX/NY)!=l&&(rg==REG.end()||rg->second[(size_t)y*NX+x])){goal=rec[s].from; gv=true; break;} }
      if(tgt[c]){goal=s;break;}
    } else if(tgt[c]){goal=s;break;}
    // in-plane moves
    for(int nd=0;nd<8;nd++){ if(d<8){int t=abs(nd-d); t=min(t,8-t); if(t>1)continue;} int nx=x+DX[nd],ny=y+DY[nd]; if(nx<0||ny<0||nx>=NX||ny>=NY||nx<BX0||ny<BY0||nx>BX1||ny>BY1)continue; size_t q=idx(k,l,0,nx,ny); int st=stat_[q]; if(st!=0&&st!=i)continue; double o=occ[q]; bool dg=nd&1; if(dg){size_t qm=idx(k,l,1,min(x,nx),min(y,ny)); int sm=stat_[qm]; if(sm!=0&&sm!=i)continue; o=max(o,(double)occ[qm]);}
      if(hard&&o>0)continue; double step=dg?1.41421356:1.0; double lc=LC[l]*((nd%4==0)?LH[l]:(nd%4==2)?LV[l]:1.0); double cst=step*lc*(1+HF*histT[cid(l,nx,ny)])*(1+PF*o)+(o>0?PF*0.5*o:0); if(d<8&&nd!=d)cst+=BEND; rel(l,nx,ny,nd,g+cst,s);}
    // via
    if(vmark[c]!=gen_){ vmark[c]=gen_; double o=0; bool ok=true; for(int m=0;m<NL&&ok;m++){size_t q=idx(KV,m,0,x,y); int st=stat_[q]; if(st!=0&&st!=i)ok=false; o=max(o,(double)occ[q]);}
      if(ok&&hard&&o>0)ok=false; if(ok){ for(auto&v:R[i].vias){int dx=v.first-x,dy=v.second-y; if((dx||dy)&&(dx*dx+dy*dy)*G*G<HH*HH-EPS){ok=false;break;}} }
      if(ok&&hypot(0,0)==0){ // also keep away from own vias of the running path
        int t=s; int cnt=0; while(t>=0&&cnt<14){ int ft=rec[t].from; if(ft>=0){size_t a=t,b=ft; if(a/NX/NY!=b/NX/NY){int vx=a%NX,vy=(a/NX)%NY; int dx=vx-x,dy=vy-y; if((dx||dy)&&(dx*dx+dy*dy)*G*G<HH*HH-EPS)ok=false; } } t=ft; cnt++; } }
      if(ok){ bool own=R[i].vias.count({x,y}); double vc=own?0.5:VCOST; vc=vc*(1+HF*histV[(size_t)y*NX+x])*(1+PF*o)+(o>0?PF*4*o:0); for(int nl=0;nl<NL;nl++) if(nl!=l) rel(nl,x,y,8,g+vc,s); } }
  }
  if(goal<0){ if(getenv("DBG")&&hard){ int cnt=0,mnx=1e9,mxx=-1,mny=1e9,mxy=-1; for(size_t c=0;c<vmark.size();c++)if(vmark[c]==gen_){cnt++;int x=c%NX,y=(c/NX)%NY;mnx=min(mnx,x);mxx=max(mxx,x);mny=min(mny,y);mxy=max(mxy,y);} fprintf(stderr,"   hard fail %s reach %d cells box %.2f..%.2f %.2f..%.2f src %.2f %.2f\n",nets[i].name.c_str(),cnt,mnx*G,mxx*G,mny*G,mxy*G,src.empty()?0:src[0].x*G,src.empty()?0:src[0].y*G);} return false;} vector<Node> r; int t=goal; while(t>=0){size_t c=t; r.push_back({(int)(c%NX),(int)((c/NX)%NY),(int)(c/NX/NY)}); t=rec[t].from;} reverse(r.begin(),r.end()); out.n=r; out.endvia=gv; return true;}
vector<vector<vector<Node>>> padcells; // per pad: list of one vector
vector<Node> cellsOf(int p,double w){Pad&q=pads[p]; vector<Node> v; double sh=min(w/2,0.08); for(int l=0;l<NL;l++){ if(q.lay>=0&&q.lay!=l)continue; double x1=1e9,y1=1e9,x2=-1e9,y2=-1e9; for(auto&a:q.poly){x1=min(x1,a.first);x2=max(x2,a.first);y1=min(y1,a.second);y2=max(y2,a.second);} for(double s=sh;s>=0&&v.empty();s-=0.02) area(x1,y1,x2,y2,0,0,[&](int x,int y,double px,double py){ if(inside(q.poly,px,py)&&edged(q.poly,px,py)>=s-1e-6) v.push_back({x,y,l});}); } return v;}
// Route a net, or repair it: with partial=true every path that touches nobody stays, only the others are drawn again.
bool pathBad(int i,const Path&p){ int k=nets[i].k; for(size_t a=0;a<p.n.size();a++){auto&u=p.n[a]; if(occ[idx(k,u.l,0,u.x,u.y)])return true; if(a+1<p.n.size()){auto&v=p.n[a+1]; if(u.l==v.l&&u.x!=v.x&&u.y!=v.y&&occ[idx(k,u.l,1,min(u.x,v.x),min(u.y,v.y))])return true; if(u.l!=v.l)for(int l=0;l<NL;l++)if(occ[idx(KV,l,0,u.x,u.y)])return true;}} if(p.endvia){auto&u=p.n.back(); for(int l=0;l<NL;l++)if(occ[idx(KV,l,0,u.x,u.y)])return true;} return false; }
void remakeVias(Route&r){ r.vias.clear(); for(auto&p:r.paths){ for(size_t a=0;a+1<p.n.size();a++)if(p.n[a].l!=p.n[a+1].l)r.vias.insert({p.n[a].x,p.n[a].y}); if(p.endvia)r.vias.insert({p.n.back().x,p.n.back().y}); } }
bool routeNet(int i,int partial=0){ Net&n=nets[i]; Route&r=R[i]; if(!partial)r=Route(); else if(partial==1){   // 0: from nothing, 1: drop what collides, 2: only close the gaps
  vector<Path> k; for(auto&p:r.paths)if(!pathBad(i,p))k.push_back(p); r.paths=k; remakeVias(r); }
  vector<char> dummy; auto rg=REG.find(i); auto onPlane=[&](int x,int y){return n.plane&&(rg==REG.end()||rg->second[(size_t)y*NX+x]);};
  for(int guard=0;guard<400;guard++){
    // elements: pads, fixed copper, paths; joined where they share a cell
    struct El{vector<Node> c; int kind; bool plane;}; vector<El> E; for(int p:n.pads){E.push_back({cellsOf(p,n.w),0,false}); for(auto&f:fvia)if(f.net==i&&inside(pads[p].poly,f.x,f.y))E.back().plane=onPlane(lround((f.x-X0)/G),lround((f.y-Y0)/G));}
    auto addv=[&](El&q,int x,int y){for(int l=0;l<NL;l++)q.c.push_back({x,y,l}); if(onPlane(x,y))q.plane=true;};
    for(auto&f:fvia)if(f.net==i){El q; q.kind=1;q.plane=false; addv(q,lround((f.x-X0)/G),lround((f.y-Y0)/G)); E.push_back(q);}
    for(auto&f:fseg)if(f.net==i){El q; q.kind=1;q.plane=false; int s=max(1,(int)lround(max(fabs(f.x2-f.x1),fabs(f.y2-f.y1))/G)); for(int a=0;a<=s;a++)q.c.push_back({(int)lround((f.x1+(f.x2-f.x1)*a/s-X0)/G),(int)lround((f.y1+(f.y2-f.y1)*a/s-Y0)/G),f.lay}); E.push_back(q);}
    size_t np=E.size(); for(auto&p:r.paths){El q; q.kind=2;q.plane=false; q.c=p.n; for(size_t a=0;a+1<p.n.size();a++)if(p.n[a].l!=p.n[a+1].l)addv(q,p.n[a].x,p.n[a].y); if(p.endvia)addv(q,p.n.back().x,p.n.back().y); E.push_back(q);}
    vector<int> par(E.size()); iota(par.begin(),par.end(),0); function<int(int)> fd=[&](int a){return par[a]==a?a:par[a]=fd(par[a]);}; unordered_map<size_t,int> own; for(size_t a=0;a<E.size();a++)for(auto&c:E[a].c){size_t q=cid(c.l,c.x,c.y); auto it=own.find(q); if(it==own.end())own[q]=a; else par[fd(a)]=fd(it->second);}
    map<int,vector<int>> comp; for(size_t a=0;a<E.size();a++)comp[fd(a)].push_back(a);
    // paths that lost every pad go away
    vector<char> kill(r.paths.size(),0); bool any=false; for(auto&q:comp){bool live=false; for(int a:q.second)if(E[a].kind<2)live=true; if(!live)for(int a:q.second){kill[a-np]=1;any=true;}} if(any){vector<Path> k; for(size_t a=0;a<r.paths.size();a++)if(!kill[a])k.push_back(r.paths[a]); r.paths=k; remakeVias(r); continue;}
    vector<int> open_,donec; for(auto&q:comp){bool pl=false,pad=false; for(int a:q.second){pl|=E[a].plane;pad|=E[a].kind==0;} if(n.plane){ if(pl)donec.push_back(q.first); else if(pad)open_.push_back(q.first);} else if(pad)open_.push_back(q.first);}
    if(n.plane?open_.empty():open_.size()<=1)return true;
    fill(tgt.begin(),tgt.end(),0); tlist.clear(); vector<Node> src; int pick; if(n.plane)pick=open_[rand()%open_.size()]; else { int b=0; size_t bs=0; for(size_t a=0;a<open_.size();a++){size_t z=comp[open_[a]].size(); if(z>bs||(z==bs&&rand()%2)){bs=z;b=a;}} pick=open_[b]; }
    for(int a:comp[pick])for(auto&c:E[a].c)src.push_back(c); for(auto&q:comp)if(q.first!=pick){ if(n.plane&&find(donec.begin(),donec.end(),q.first)==donec.end())continue; for(int a:q.second)for(auto&c:E[a].c){size_t z=cid(c.l,c.x,c.y); if(!tgt[z]){tgt[z]=1; tlist.push_back(z);}} }
    Path pa; bool got; if(n.plane){got=search(i,src,dummy,true,pa);} else { int a=1e9,b=-1,cc=1e9,e=-1; for(int q:tlist){int x=q%NX,y=(q/NX)%NY;a=min(a,x);b=max(b,x);cc=min(cc,y);e=max(e,y);} for(auto&q:src){a=min(a,q.x);b=max(b,q.x);cc=min(cc,q.y);e=max(e,q.y);} int M=(int)(MARG/G); BX0=a-M;BX1=b+M;BY0=cc-M;BY1=e+M; got=search(i,src,dummy,false,pa); if(!got&&!(hard&&FAST)){BX0=BY0=0;BX1=BY1=1<<20; got=search(i,src,dummy,false,pa);} BX0=BY0=0;BX1=BY1=1<<20; }
    if(!got){ if(!hard)fprintf(stderr,"  no path: %s\n",n.name.c_str()); return false; }
    r.paths.push_back(pa); remakeVias(r); }
  return false; }
// a net marks each cell once, so on its own (stamped) path every count above 1 is somebody else
int conflicts(int i,bool add){ int c=0; int k=nets[i].k; for(auto&p:R[i].paths)for(size_t a=0;a<p.n.size();a++){auto&u=p.n[a]; bool bad=false; if(occ[idx(k,u.l,0,u.x,u.y)]>1){bad=true; if(add)histT[cid(u.l,u.x,u.y)]+=HI;} if(a+1<p.n.size()){auto&v=p.n[a+1]; if(u.l==v.l&&u.x!=v.x&&u.y!=v.y&&occ[idx(k,u.l,1,min(u.x,v.x),min(u.y,v.y))]>1)bad=true;} c+=bad;}
  for(auto&v:R[i].vias){bool bad=false; for(int l=0;l<NL;l++)if(occ[idx(KV,l,0,v.first,v.second)]>1)bad=true; if(bad){c+=3; if(add)histV[(size_t)v.second*NX+v.first]+=HI*1.5;}} return c;}
// exact geometry of routed nets, for a fast count of who hits whom
struct GS{int l;double x1,y1,x2,y2;}; struct Geo{vector<GS> s; vector<P2> v;}; vector<Geo> GEO;
void addgeo(Geo&g,const Path&p){ size_t a=0; while(a+1<p.n.size()){ if(p.n[a].l!=p.n[a+1].l){a++;continue;} size_t b=a+1; int dx=p.n[b].x-p.n[a].x,dy=p.n[b].y-p.n[a].y; while(b+1<p.n.size()&&p.n[b+1].l==p.n[b].l&&p.n[b+1].x-p.n[b].x==dx&&p.n[b+1].y-p.n[b].y==dy)b++; g.s.push_back({p.n[a].l,X0+p.n[a].x*G,Y0+p.n[a].y*G,X0+p.n[b].x*G,Y0+p.n[b].y*G}); a=b; }
  set<pair<int,int>> v; for(size_t k=0;k+1<p.n.size();k++)if(p.n[k].l!=p.n[k+1].l)v.insert({p.n[k].x,p.n[k].y}); if(p.endvia)v.insert({p.n.back().x,p.n.back().y}); for(auto&q:v)g.v.push_back({X0+q.first*G,Y0+q.second*G}); }
void mkgeo(int i){ Geo&g=GEO[i]; g.s.clear(); g.v.clear(); Geo t; for(auto&p:R[i].paths)addgeo(t,p); g.s=t.s; set<pair<double,double>> q(t.v.begin(),t.v.end()); g.v.assign(q.begin(),q.end()); }
static double ssd(const GS&a,const GS&b){ auto cr=[](double ax,double ay,double bx,double by){return ax*by-ay*bx;}; double d1=cr(a.x2-a.x1,a.y2-a.y1,b.x1-a.x1,b.y1-a.y1),d2=cr(a.x2-a.x1,a.y2-a.y1,b.x2-a.x1,b.y2-a.y1),d3=cr(b.x2-b.x1,b.y2-b.y1,a.x1-b.x1,a.y1-b.y1),d4=cr(b.x2-b.x1,b.y2-b.y1,a.x2-b.x1,a.y2-b.y1); if(((d1>0)!=(d2>0))&&((d3>0)!=(d4>0)))return 0; return min({segd(a.x1,a.y1,b.x1,b.y1,b.x2,b.y2),segd(a.x2,a.y2,b.x1,b.y1,b.x2,b.y2),segd(b.x1,b.y1,a.x1,a.y1,a.x2,a.y2),segd(b.x2,b.y2,a.x1,a.y1,a.x2,a.y2)}); }
double pairg(int i,const Geo&a,int j,const Geo&b){ double c=0; double hi=nets[i].w/2,hj=nets[j].w/2,r=hi+hj+CLR-EPS;
  for(auto&p:a.s)for(auto&q:b.s)if(p.l==q.l){ if(max(p.x1,p.x2)+r<min(q.x1,q.x2)||max(q.x1,q.x2)+r<min(p.x1,p.x2)||max(p.y1,p.y2)+r<min(q.y1,q.y2)||max(q.y1,q.y2)+r<min(p.y1,p.y2))continue; if(ssd(p,q)<r)c+=1; }
  double ri=VR+hj+CLR-EPS,rj=VR+hi+CLR-EPS,rv=max(HH,2*VR+CLR)-EPS; for(auto&v:a.v){for(auto&q:b.s)if(segd(v.first,v.second,q.x1,q.y1,q.x2,q.y2)<ri)c+=1.5; for(auto&u:b.v)if(hypot(u.first-v.first,u.second-v.second)<rv)c+=2;} for(auto&v:b.v)for(auto&q:a.s)if(segd(v.first,v.second,q.x1,q.y1,q.x2,q.y2)<rj)c+=1.5; return c; }
double pairc(int i,int j){return pairg(i,GEO[i],j,GEO[j]);}
double setcost(const vector<int>&A,const vector<int>&ord){ double c=0; for(size_t a=0;a<A.size();a++)for(int j:ord){ bool dup=false; for(size_t b=0;b<=a;b++)if(A[b]==j)dup=true; if(!dup)c+=pairc(A[a],j);} return c; }
// Rip up and reroute, one run at a time: draw one colliding run again, then move only those runs of other nets that it hits.
// The result stays if the board got better (or, with temp > 0, sometimes when it did not).
double ripfix(const vector<int>&ord,vector<char>&okv,int budget,double temp){ for(int i:ord)mkgeo(i); vector<pair<int,int>> cand; for(int i:ord)for(size_t p=0;p<R[i].paths.size();p++){Geo g; addgeo(g,R[i].paths[p]); double c=0; for(int j:ord)if(j!=i)c+=pairg(i,g,j,GEO[j]); if(c>0)cand.push_back({i,rand()});} random_shuffle(cand.begin(),cand.end()); double won=0;
  for(auto&cd:cand){ if(budget--<=0)break; int i=cd.first; vector<int> bad; for(size_t p=0;p<R[i].paths.size();p++){Geo g; addgeo(g,R[i].paths[p]); for(int j:ord)if(j!=i&&pairg(i,g,j,GEO[j])>0){bad.push_back(p);break;}} if(bad.empty())continue; int pick=bad[rand()%bad.size()];
    map<int,pair<Route,Geo>> save; save[i]={R[i],GEO[i]}; stampRoute(i,-1); for(auto&q:R[i].paths[pick].n){int o=occ[idx(nets[i].k,q.l,0,q.x,q.y)]; if(o)histT[cid(q.l,q.x,q.y)]+=HI*0.5;}
    bool full=!nets[i].plane&&rand()%4==0; if(full)R[i]=Route(); else {R[i].paths.erase(R[i].paths.begin()+pick); remakeVias(R[i]);} size_t keep=R[i].paths.size();
    if(!routeNet(i,2)){R[i]=save[i].first; stampRoute(i,1); continue;} stampRoute(i,1); mkgeo(i); Geo ng; keep=min(keep,R[i].paths.size()); for(size_t p=full?0:max<int>(0,(int)keep-1);p<R[i].paths.size();p++)addgeo(ng,R[i].paths[p]);
    vector<int> J; for(int j:ord)if(j!=i&&pairg(i,ng,j,GEO[j])>0)J.push_back(j); random_shuffle(J.begin(),J.end());
    if(J.size()<=9){ vector<int> late; for(int j:J){ save[j]={R[j],GEO[j]}; stampRoute(j,-1); vector<Path> k; for(auto&p:R[j].paths){Geo g; addgeo(g,p); if(pairg(i,ng,j,g)==0)k.push_back(p);} R[j].paths=k; remakeVias(R[j]); stampRoute(j,1);} 
      for(int j:J){ stampRoute(j,-1); Route part=R[j]; hard=true; bool ok=routeNet(j,2); hard=false; if(!ok){R[j]=part; late.push_back(j);} stampRoute(j,1);} for(int j:late){ stampRoute(j,-1); if(!routeNet(j,2))R[j]=save[j].first; stampRoute(j,1);} for(int j:J)mkgeo(j); }
    vector<int> A; for(auto&q:save)A.push_back(q.first); double after=setcost(A,ord); vector<Geo> cur; for(int j:A){cur.push_back(GEO[j]); GEO[j]=save[j].second;} double before=setcost(A,ord); for(size_t a=0;a<A.size();a++)GEO[A[a]]=cur[a];
    double dlt=after-before; if(dlt<0||(temp>0&&exp(-dlt/temp)>rand()/(double)RAND_MAX)){ won-=dlt; for(int j:A)okv[j]=1; } else for(auto&q:save){stampRoute(q.first,-1); R[q.first]=q.second.first; GEO[q.first]=q.second.second; stampRoute(q.first,1);} }
  return won; }
// cut the runs of a net into straight pieces and single vias, so that a window takes out only what lies inside it
void split(int i){ vector<Path> o; for(auto&p:R[i].paths){ size_t a=0; while(a+1<p.n.size()){ size_t b=a+1; if(p.n[a].l==p.n[b].l){int dx=p.n[b].x-p.n[a].x,dy=p.n[b].y-p.n[a].y; while(b+1<p.n.size()&&p.n[b+1].l==p.n[b].l&&p.n[b+1].x-p.n[b].x==dx&&p.n[b+1].y-p.n[b].y==dy&&b-a<24)b++;} Path q; q.n.assign(p.n.begin()+a,p.n.begin()+b+1); o.push_back(q); a=b; } if(p.endvia){Path q; Node e=p.n.back(); q.n={e,e}; q.n[1].l=(e.l+1)%NL; o.push_back(q);} } R[i].paths=o; }
// Large neighbourhood step: around one collision take out every run that enters a window, draw them again in a new order against hard obstacles
// (what does not fit goes in soft), keep the result if the board got better or by the annealing rule.
double lns(const vector<int>&ord,vector<char>&okv,double secs,double temp,double&best,function<void()> onbest){ for(int i:ord)mkgeo(i); static vector<double> pri(nets.size(),0); for(int i:ord)split(i); auto T0=chrono::steady_clock::now(); double cur=0; for(size_t a=0;a<ord.size();a++)for(size_t b=a+1;b<ord.size();b++)cur+=pairc(ord[a],ord[b]); int n=0,acc=0; double start=cur;
  while(cur>0&&chrono::duration<double>(chrono::steady_clock::now()-T0).count()<secs){ n++; vector<int> cf; for(int i:ord)for(int j:ord)if(j!=i&&pairc(i,j)>0){cf.push_back(i);break;} if(cf.empty()){cur=0;break;} int c=cf[rand()%cf.size()]; vector<Node> hot; for(auto&p:R[c].paths)for(auto&q:p.n)if(occ[idx(nets[c].k,q.l,0,q.x,q.y)]>1||(occ[idx(KV,0,0,q.x,q.y)]>1&&R[c].vias.count({q.x,q.y})))hot.push_back(q); if(hot.empty())continue; Node h=hot[rand()%hot.size()];
    double r=(0.5+1.9*pow(rand()/(double)RAND_MAX,1.5))/G; vector<int> A; map<int,pair<Route,Geo>> save; int cnt=0; const int wh=rand()%3?0:50; vector<pair<int,vector<char>>> sel; for(int i:ord){ vector<char> k(R[i].paths.size(),0); bool any=false; for(size_t p=0;p<R[i].paths.size();p++){ bool in=false; for(auto&q:R[i].paths[p].n)if(abs(q.x-h.x)<r&&abs(q.y-h.y)<r){in=true;break;} if(in&&(i==c||rand()%8)){k[p]=1;any=true;cnt++;} } if(any&&!nets[i].plane&&(wh&&(i==c||rand()%100<wh))){fill(k.begin(),k.end(),1);} if(any)sel.push_back({i,k}); }
    if(sel.size()>18)continue; for(auto&q:sel){int i=q.first; A.push_back(i); save[i]={R[i],GEO[i]}; stampRoute(i,-1); vector<Path> k; for(size_t p=0;p<R[i].paths.size();p++)if(!q.second[p])k.push_back(R[i].paths[p]); R[i].paths=k; remakeVias(R[i]); stampRoute(i,1);}
    // negotiate among the runs that were taken out: price of a collision grows, collisions leave a memory
    static const vector<double> LC0=LC; static const double VC0=VCOST; for(int l=0;l<NL;l++)LC[l]=LC0[l]*(1+(rand()%3?0:0.9)*rand()/RAND_MAX); VCOST=VC0*(0.5+0.8*rand()/RAND_MAX);
    double before=setcost(A,ord); map<int,Route> base; for(int i:A)base[i]=R[i]; double p0=PF; fill(histT.begin(),histT.end(),0); fill(histV.begin(),histV.end(),0); vector<int> o=A; double bc=1e9; map<int,Route> bst; bool ok=true; int stale=0;
    const int nit=rand()%3?14:28; for(int it=0;it<nit&&ok;it++){ PF=1.0*pow(1.7,min(it*14.0/nit,8.0)); random_shuffle(o.begin(),o.end()); for(int i:o){ if(it>1&&conflicts(i,false)==0&&rand()%4)continue; stampRoute(i,-1); R[i]=base[i]; if(!routeNet(i,2)){ok=false;R[i]=base[i];} stampRoute(i,1);} if(!ok)break; for(int i:o)conflicts(i,true); for(int i:A)mkgeo(i); double q=setcost(A,ord); if(q<bc-1e-6){bc=q;stale=0;for(int i:A)bst[i]=R[i];} else stale++; if(q<=0||stale>nit/2)break; } LC=LC0; VCOST=VC0;
    PF=p0; if(!bst.empty()){ok=true; for(int i:A){stampRoute(i,-1);R[i]=bst[i];stampRoute(i,1);mkgeo(i);}} else ok=false;
    double after=setcost(A,ord); double d=after-before; if(ok&&(d<=0||exp(-d/temp)>rand()/(double)RAND_MAX)){cur+=d; acc++; for(int i:A){okv[i]=1;split(i);} if(cur<best-1e-6){best=cur; onbest();}} else for(auto&q:save){stampRoute(q.first,-1); R[q.first]=q.second.first; GEO[q.first]=q.second.second; stampRoute(q.first,1);} }
  double t=0; for(size_t a=0;a<ord.size();a++)for(size_t b=a+1;b<ord.size();b++)t+=pairc(ord[a],ord[b]); fprintf(stderr,"  lns: %d tries, %d kept, %.1f -> %.1f (best %.1f)\n",n,acc,start,t,best); return t; }
double length(int i){double s=0; for(auto&p:R[i].paths)for(size_t a=0;a+1<p.n.size();a++)s+=G*hypot(p.n[a].x-p.n[a+1].x,p.n[a].y-p.n[a+1].y); return s;}
void writeState(const char*file,const vector<int>&ord){ ofstream o(string(file)+".state"); for(int i:ord)for(auto&p:R[i].paths){ o<<nets[i].name<<" "<<p.endvia<<" "<<p.n.size(); for(auto&q:p.n)o<<" "<<q.x<<" "<<q.y<<" "<<q.l; o<<"\n"; } }
// warm start: earlier paths that are still legal against pads, edge and keep-outs
bool legal(int i,const Path&p){ int k=nets[i].k; auto bad=[&](size_t q){int s=stat_[q]; return s!=0&&s!=i;}; auto vb=[&](const Node&u){for(int l=0;l<NL;l++)if(bad(idx(KV,l,0,u.x,u.y)))return true; return false;}; for(size_t a=0;a<p.n.size();a++){auto&u=p.n[a]; if(u.x<0||u.y<0||u.x>=NX||u.y>=NY||bad(idx(k,u.l,0,u.x,u.y)))return false; if(a+1<p.n.size()){auto&v=p.n[a+1]; if(u.l!=v.l){if(vb(u))return false;} else if(u.x!=v.x&&u.y!=v.y&&bad(idx(k,u.l,1,min(u.x,v.x),min(u.y,v.y))))return false;}} if(p.endvia&&vb(p.n.back()))return false; return true; }
int readState(const char*file){ ifstream f(file); string l; map<string,int> id; for(size_t i=1;i<nets.size();i++)id[nets[i].name]=i; int n=0,drop=0; while(getline(f,l)){ istringstream q(l); string nm; Path p; int e; size_t c; q>>nm>>e>>c; p.endvia=e; p.n.resize(c); for(auto&u:p.n)q>>u.x>>u.y>>u.l; if(!id.count(nm))continue; int i=id[nm]; if(legal(i,p)){R[i].paths.push_back(p);n++;} else drop++; } fprintf(stderr,"warm start: %d runs kept, %d dropped\n",n,drop); for(size_t i=1;i<nets.size();i++)remakeVias(R[i]); return n; }
void writeOut(const char*file,int bestc,const vector<int>&ord){ writeState(file,ord); ofstream o(file); o<<"result "<<bestc<<"\n";
  for(int i:ord){ for(auto&p:R[i].paths){ size_t a=0; while(a+1<p.n.size()){ if(p.n[a].l!=p.n[a+1].l){a++;continue;} size_t b=a+1; int dx=p.n[b].x-p.n[a].x,dy=p.n[b].y-p.n[a].y; while(b+1<p.n.size()&&p.n[b+1].l==p.n[b].l&&p.n[b+1].x-p.n[b].x==dx&&p.n[b+1].y-p.n[b].y==dy)b++; o<<"seg "<<nets[i].name<<" "<<lname[p.n[a].l]<<" "<<nets[i].w<<" "<<X0+p.n[a].x*G<<" "<<Y0+p.n[a].y*G<<" "<<X0+p.n[b].x*G<<" "<<Y0+p.n[b].y*G<<"\n"; a=b; } } for(auto&q:R[i].vias)o<<"via "<<nets[i].name<<" "<<X0+q.first*G<<" "<<Y0+q.second*G<<"\n"; } }
int main(int c,char**v){ ifstream f(v[1]); int iters=atoi(v[3]); srand(c>4?atoi(v[4]):1); string t; vector<P2> edge; struct KO{int lay;int kind;vector<P2> p;}; vector<KO> ko; struct RG{int n,inv;vector<P2> p;}; vector<RG> regs; nets.push_back({"",0,0,false,{}}); vector<double> hw;
  auto rp=[&](vector<P2>&p){int n;f>>n;p.resize(n);for(auto&a:p)f>>a.first>>a.second;};
  while(f>>t){ if(t=="grid"){f>>X0>>Y0>>NX>>NY;} else if(t=="layer"){string n;double a,h,w;f>>n>>a>>h>>w;lname.push_back(n);LC.push_back(a);LH.push_back(h);LV.push_back(w);NL=lname.size();} else if(t=="net"){Net n;int pl;f>>n.name>>n.w>>pl;n.plane=pl;nets.push_back(n);} else if(t=="pad"){Pad p;f>>p.net>>p.lay>>p.cx>>p.cy;rp(p.poly);pads.push_back(p);if(p.net>0)nets[p.net].pads.push_back(pads.size()-1);} else if(t=="seg"){Seg s;f>>s.net>>s.lay>>s.x1>>s.y1>>s.x2>>s.y2>>s.w;fseg.push_back(s);} else if(t=="via"){Via q;f>>q.net>>q.x>>q.y;fvia.push_back(q);} else if(t=="vip"){int a;f>>a;pads[a].vip=true;} else if(t=="edge"){rp(edge);} else if(t=="region"){int n,inv;f>>n>>inv; vector<P2> p; rp(p); regs.push_back({n,inv,p});} else if(t=="keep"){KO k;f>>k.lay>>k.kind;rp(k.p);ko.push_back(k);} else if(t=="set"){string n;double q;f>>n>>q; if(n=="vcost")VCOST=q; if(n=="pfc")PFC=q; if(n=="hi")HI=q; if(n=="bend")BEND=q; if(n=="clr")CLR=q; if(n=="vpad")VPAD=q; if(n=="edge")EDGE=q;} }
  set<double> ws; for(size_t i=1;i<nets.size();i++)ws.insert(nets[i].w); W.assign(ws.begin(),ws.end()); KV=W.size(); for(size_t i=1;i<nets.size();i++)nets[i].k=lower_bound(W.begin(),W.end(),nets[i].w-1e-9)-W.begin();
  size_t T=(size_t)(KV+1)*NL*2*NY*NX; stat_.assign(T,0); occ.assign(T,0); seen.assign(T,0); histT.assign((size_t)NL*NY*NX,0); histV.assign((size_t)NY*NX,0); rec.assign((size_t)NL*NY*NX,Rec{0,-1,0,8}); vmark.assign((size_t)NL*NY*NX,0); tgt.assign((size_t)NL*NY*NX,0); R.resize(nets.size()); GEO.resize(nets.size());
  for(int k=0;k<=KV;k++)for(int l=0;l<NL;l++)for(int m=0;m<2;m++){ double r=(k==KV?VR:W[k]/2)+EDGE; for(int y=0;y<NY;y++)for(int x=0;x<NX;x++){double o=m?.5:0; if(edged(edge,X0+(x+o)*G,Y0+(y+o)*G)<r-EPS)block(k,l,m,x,y,0);} }
  for(auto&q:ko)for(int k=0;k<=KV;k++)for(int l=0;l<NL;l++)for(int m=0;m<2;m++){ if(q.lay>=0&&q.lay!=l)continue; if(q.kind==1&&k!=KV)continue; if(q.kind==2&&k==KV)continue; double r=(k==KV?VR:W[k]/2); double x1=1e9,y1=1e9,x2=-1e9,y2=-1e9; for(auto&a:q.p){x1=min(x1,a.first);x2=max(x2,a.first);y1=min(y1,a.second);y2=max(y2,a.second);} area(x1,y1,x2,y2,r,m,[&](int x,int y,double px,double py){ if(polyd(q.p,px,py)<r-EPS)block(k,l,m,x,y,0);}); }
  for(size_t p=0;p<pads.size();p++){Pad&q=pads[p]; double x1=1e9,y1=1e9,x2=-1e9,y2=-1e9; for(auto&a:q.poly){x1=min(x1,a.first);x2=max(x2,a.first);y1=min(y1,a.second);y2=max(y2,a.second);} for(int k=0;k<=KV;k++)for(int l=0;l<NL;l++){ if(q.lay>=0&&q.lay!=l)continue; for(int m=0;m<2;m++){ double r=(k==KV?VR:W[k]/2)+CLR; double rs=VR+VPAD; area(x1,y1,x2,y2,max(r,rs),m,[&](int x,int y,double px,double py){double d=polyd(q.poly,px,py); if(d<r-EPS)block(k,l,m,x,y,q.net>0?q.net:0); if(k==KV&&!q.vip&&d<rs-EPS)block(k,l,m,x,y,0);});}}}
  for(auto&s:fseg)statseg(s.net,s.lay,s.x1,s.y1,s.x2,s.y2,s.w/2,false); for(auto&q:fvia)statseg(q.net,0,q.x,q.y,q.x,q.y,VR,true);
  for(auto&q:regs){auto&m=REG[q.n]; m.assign((size_t)NX*NY,0); for(int y=0;y<NY;y++)for(int x=0;x<NX;x++){double px=X0+x*G,py=Y0+y*G; bool in=inside(q.p,px,py); double d=polyd(q.p,px,py),e=in?1e9:d; if(q.inv)m[(size_t)y*NX+x]=!in&&e>0.35; else m[(size_t)y*NX+x]=edged(q.p,px,py)>0.22;}}
  vector<int> ord; for(size_t i=1;i<nets.size();i++)if(nets[i].pads.size()>1||(nets[i].plane&&nets[i].pads.size()))ord.push_back(i);
  auto span=[&](int i){double a=1e9,b=-1e9,cc=1e9,d=-1e9; for(int p:nets[i].pads){a=min(a,pads[p].cx);b=max(b,pads[p].cx);cc=min(cc,pads[p].cy);d=max(d,pads[p].cy);} return (b-a)+(d-cc);};
  sort(ord.begin(),ord.end(),[&](int a,int b){ if(nets[a].plane!=nets[b].plane)return nets[a].plane<nets[b].plane; return span(a)<span(b);});
  vector<Route> best; int bestc=1e9; vector<char> okv(nets.size(),0);
  if(getenv("WARM")){ readState(getenv("WARM")); PF=20; for(int i:ord){okv[i]=1;stampRoute(i,1);} for(int i:ord){stampRoute(i,-1); okv[i]=routeNet(i,2); stampRoute(i,1);} best=R; bestc=0; for(int i:ord)bestc+=conflicts(i,false); fprintf(stderr,"warm start: %d grid conflicts\n",bestc); iters=0; }
  for(int it=0;it<iters;it++){ PF=it<6?0.5*pow(1.6,it):min(PFC,20*pow(1.5,it-6)); MARG=1.5+0.25*it; auto T0=chrono::steady_clock::now(); int routed=0; vector<int> todo; if(it<7||it%6==0)for(int i:ord) if(it<4||!okv[i]||conflicts(i,false)>0) todo.push_back(i); if(it%5==4)random_shuffle(todo.begin(),todo.end());
    for(int i:todo){ if(it)stampRoute(i,-1); else if(!R[i].paths.empty())stampRoute(i,-1); okv[i]=routeNet(i,it>=3&&(nets[i].plane||it%3)); stampRoute(i,1); routed++; }
    if(it>=6){ auto T1=chrono::steady_clock::now(); for(int q=0;q<4;q++){ double w=ripfix(ord,okv,150,q<2?1.0:0.0); double tt=0; for(size_t a=0;a<ord.size();a++)for(size_t b=a+1;b<ord.size();b++)tt+=pairc(ord[a],ord[b]); fprintf(stderr,"  rip-up won %.1f, left %.1f, %.1fs\n",w,tt,chrono::duration<double>(chrono::steady_clock::now()-T1).count()); } }
    if(it>=12&&it%6==0){ // try the conflicting nets against hard obstacles: whatever fits stays
      hard=true; for(int i:ord) if(conflicts(i,false)>0){ stampRoute(i,-1); Route old=R[i]; bool ok=routeNet(i,true); if(!ok)R[i]=old; else okv[i]=1; stampRoute(i,1);} hard=false; }
    int tot=0,nb=0,fail=0; double len=0; int nv=0; string who; for(int i:ord){int q=conflicts(i,true); tot+=q; if(q){nb++; if(nb<8)who+=" "+nets[i].name;} fail+=!okv[i]; len+=length(i); nv+=R[i].vias.size();}
    fprintf(stderr,"it %d routed %d conflicts %d in %d nets, fail %d, length %.1f, vias %d, %.1fs%s\n",it,routed,tot,nb,fail,len,nv,chrono::duration<double>(chrono::steady_clock::now()-T0).count(),who.c_str()); int sc=tot+fail*1000; if(sc<bestc){bestc=sc;best=R; writeOut(v[2],bestc,ord);} if(sc==0)break; }
  if(bestc!=0){ double lb=1e9; PF=60; FAST=true; MARG=2.0; auto wr=[&](){ best=R; writeOut(v[2],(int)ceil(lb),ord); }; double temp=getenv("LT")?atof(getenv("LT")):0.6; int rounds=getenv("LR")?atoi(getenv("LR")):60; double left=1; for(int q=0;q<rounds&&left>0;q++){ left=lns(ord,okv,20,temp*pow(0.97,q),lb,wr); for(float&x:histT)x*=0.8f; } R=best; if(left<=0||lb<=0){ int t=0; for(int i:ord)t+=conflicts(i,false); fprintf(stderr,"grid conflicts %d\n",t); if(t==0)bestc=0; } }
  if(bestc==0){ // polish: shorten one net at a time against hard obstacles
    hard=true; for(int pass=0;pass<3;pass++){ double l0=0,l1=0; int v0=0,v1=0; for(int i:ord){ stampRoute(i,-1); Route old=R[i]; double a=length(i)+0.7*old.vias.size(); l0+=length(i); v0+=old.vias.size(); bool ok=routeNet(i); double b=length(i)+0.7*R[i].vias.size(); if(!ok||b>a+1e-6)R[i]=old; stampRoute(i,1); l1+=length(i); v1+=R[i].vias.size();} fprintf(stderr,"polish %d: %.1f -> %.1f mm, vias %d -> %d\n",pass,l0,l1,v0,v1);} best=R; }
  if(getenv("DBG")){ int k; for(int i:ord){ stampRoute(i,-1); k=nets[i].k; int n=0; for(auto&p:R[i].paths)for(auto&u:p.n)if(occ[idx(k,u.l,0,u.x,u.y)]&&n++<3)fprintf(stderr,"  conf %s %s (%.2f,%.2f)\n",nets[i].name.c_str(),lname[u.l].c_str(),X0+u.x*G,Y0+u.y*G); for(auto&q:R[i].vias)for(int l=0;l<NL;l++)if(occ[idx(KV,l,0,q.first,q.second)])fprintf(stderr,"  confvia %s (%.2f,%.2f) lay %d\n",nets[i].name.c_str(),X0+q.first*G,Y0+q.second*G,l); stampRoute(i,1);} }
  R=best; writeOut(v[2],bestc,ord);
  return bestc!=0; }
