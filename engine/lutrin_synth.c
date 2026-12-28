/* lutrin_synth.c - one small engine for every Lutrin instrument model (.ltm). No libc, no malloc, no dependencies.
 *
 * A model holds
 *   static table  S[layer][semitone][partial | noise band]   dB, filled for every semitone by a Gaussian process
 *   gestures      D(k,t) = sum_r U[r][k] V[r][t]             dB, low-rank copies of how real notes evolve
 *   c(t)          real pitch movement in cents, locked to D
 * and a note is  a_k(t) = 10^((S + D)/20),  f_k = k f0 sqrt(1 + B k^2),  plus 20 bands of shaped noise.
 * One global state: use it from one thread. Render in blocks of LTR_BLOCK frames.                      */
#define LTR_BLOCK 128
#define KM 92
#define NB 20
#define NV 40
#define MAXN 16384
#define NCH 16
#define MAXI 24
#define NTM 160
#ifndef LTR_ARENA
#define LTR_ARENA (12*1024*1024)
#endif
#define PI 3.14159265358979f
#ifdef __wasm__
#define API __attribute__((visibility("default")))
#else
#define API
#endif
enum{ LTR_SLUR=1, LTR_STACC=2, LTR_ACCENT=4 };
enum{ P_ROOM=0,P_A4=1,P_GAIN=2 };                       /* global  */
enum{ C_INS=0,C_GAIN=1,C_PAN=2,C_VIB=3,C_NOISE=4,C_CENTS=5 };  /* channel */
typedef unsigned char u8; typedef signed char i8; typedef unsigned short u16;

typedef struct{ float midi; u8 layer,K; u16 T; u16 att,loop; const float*us,*vs; const i8*u,*v,*c; }Src;
typedef struct{ int kind,nn,R,NL,T,KS,lo,hi; float dyn[4],ldyn,relr,vdep,vrate,vdel,glide,gain,rough; const u16*tg; const i8*S; const i8*lev; const float*B,*tune; Src s[250]; }Ins;
typedef struct{ float t0,dur,midi,dyn; u8 fl,ch; }Note;
typedef struct{ int on,rel,ch,K,first,Ks,stac; const Ins*I; const Src*s; float age,relage,slur,end,midi,mt,dyn,dynt,pos,dir,speed,lvl,phi,vph,jit,acc,len,gl,gr,d0; int gi;
  float a[KM],psi[KM],ra[KM],rp[KM],rj,ng[NB]; int no[NB]; }Voice;

static u8 arena[LTR_ARENA] __attribute__((aligned(16))); static unsigned used; static Ins I[MAXI]; static int ni_;
static Note N[MAXN]; static int nn,ni; static Voice V[NV]; static int cur[NCH]; static float ch[NCH][8]; static double T; static float SR,par[4];
static float outL[LTR_BLOCK],outR[LTR_BLOCK]; static unsigned rs;

static float fabs_(float x){return x<0?-x:x;} static float clampf(float x,float a,float b){return x<a?a:x>b?b:x;}
static float exp2_(float x){ if(x<-100)return 0; int i=(int)x; if(x<i)i--; float f=x-i; union{int i;float f;}u; u.i=(i+127)<<23; return u.f*(1+f*(.69314718f+f*(.24022651f+f*(.05550411f+f*(.00961813f+f*.00133336f))))); }
static float log2_(float x){ union{float f;int i;}u; u.f=x; int e=((u.i>>23)&255)-127; u.i=(u.i&0x7fffff)|0x3f800000; float m=u.f; if(m>1.41421356f){m*=.5f;e++;} float s=(m-1)/(m+1),q=s*s; return e+2.88539008f*s*(1+q*(.33333333f+q*(.2f+q*.14285714f))); }
static float sqrt_(float x){return __builtin_sqrtf(x);} static float db(float x){return exp2_(x*.16609640f);} static float ex(float x){return exp2_(x*1.44269504f);}
static float sin_(float x){ x*=.15915494f; int i=(int)x; if(x<i)i--; x-=i; float s=1; if(x>=.5f){x-=.5f;s=-1;} if(x>.25f)x=.5f-x; x*=2*PI; float q=x*x; return s*x*(1-q*(.16666667f-q*(.00833333f-q*(.00019841f-q*2.7557e-6f)))); }
static float cos_(float x){return sin_(x+PI/2);}
static float rnd(void){ rs^=rs<<13; rs^=rs>>17; rs^=rs<<5; return (float)(int)rs*4.6566129e-10f; }

/* ---- noise: 20 looping band-passed tables shared by all voices ---- */
#define NL_ 32768
static float nt[NB][NL_+LTR_BLOCK]; static int nl[NB];
static void noise_init(void){ for(int b=0;b<NB;b++){ float f=60*exp2_((b+.5f)/NB*8.2288187f),w=2*PI*f/SR; nl[b]=NL_-1-b*311; if(f>SR*.46f){for(int i=0;i<NL_+LTR_BLOCK;i++)nt[b][i]=0;continue;}
    float al=sin_(w)/5.f,a0=1+al,a=al/a0,a1=-2*cos_(w)/a0,a2=(1-al)/a0,s1=0,s2=0,r1=0,r2=0; double p=0; int L=nl[b];
    for(int pass=0;pass<2;pass++){ unsigned keep=77777u+b*99991u; rs=keep; for(int i=0;i<L;i++){ float x=rnd(),y=a*x+s1; s1=s2-a1*y; s2=-a*x-a2*y; float z=a*y+r1; r1=r2-a1*z; r2=-a*y-a2*z; nt[b][i]=z; if(pass)p+=z*z; } }
    float g=1/sqrt_((float)(p/L)); for(int i=0;i<L;i++)nt[b][i]*=g; for(int i=0;i<LTR_BLOCK+1&&L+i<NL_+LTR_BLOCK;i++)nt[b][L+i]=nt[b][i]; } }

/* ---- room: 8-line feedback delay network ---- */
#define RL 8192
static float rb[8][RL],rlp[8],preL[4096],preR[4096],rg[8]; static int rw,rd[8];
static void room_init(void){ static const int d[8]={1423,1777,1999,2243,2617,2971,3301,3659}; for(int i=0;i<8;i++){ rd[i]=(int)(d[i]*SR/44100); if(rd[i]>RL-1)rd[i]=RL-1; rg[i]=db(-60.f*rd[i]/(SR*1.25f)); rlp[i]=0; for(int j=0;j<RL;j++)rb[i][j]=0; } for(int j=0;j<4096;j++)preL[j]=preR[j]=0; rw=0; }

API void ltr_clear(void){ nn=ni=0; T=0; for(int v=0;v<NV;v++)V[v].on=0; for(int c=0;c<NCH;c++)cur[c]=-1; }
API void ltr_init(float sr){ SR=sr; noise_init(); room_init(); rs=22222; used=0; ni_=0; par[0]=.2f;par[1]=440;par[2]=1; for(int c=0;c<NCH;c++){float*q=ch[c];q[0]=0;q[1]=1;q[2]=0;q[3]=1;q[4]=1;q[5]=0;} ltr_clear(); }
/* reserve space for a model file, copy it there, then call ltr_load with that pointer. returns the instrument number */
API u8*ltr_alloc(int n){ used=(used+15)&~15u; if(used+n>LTR_ARENA)return 0; u8*p=arena+used; used+=n; return p; }
API int ltr_load(const u8*p,int len){ (void)len; if(!p||ni_>=MAXI||p[0]!='L'||p[1]!='T'||p[2]!='M'||p[3]!='2')return -1; Ins*q=&I[ni_]; const u8*h=p+4; q->kind=h[0];q->nn=h[1];q->R=h[2];q->NL=h[3];q->KS=h[4];q->lo=h[5];q->hi=h[6];q->T=h[7];
  const float*f=(const float*)(p+12); for(int i=0;i<4;i++)q->dyn[i]=f[i]; q->ldyn=f[4];q->relr=f[5];q->vdep=f[6];q->vrate=f[7];q->vdel=f[8];q->glide=f[9];q->gain=f[10];q->rough=f[11]; const u8*c=(const u8*)(f+12); int ns=q->hi-q->lo+1;
  q->B=(const float*)c;c+=ns*4;q->tune=(const float*)c;c+=ns*4;q->tg=(const u16*)c;c+=((q->T*2+3)&~3); q->lev=(const i8*)c;c+=(q->NL*ns+3)&~3; q->S=(const i8*)c;c+=(q->NL*ns*(q->KS+NB)+3)&~3;
  for(int i=0;i<q->nn;i++){ Src*s=&q->s[i]; s->midi=*(const float*)c; s->layer=c[4];s->K=c[5];s->T=c[6];s->att=c[7];s->loop=c[8]; c+=12; s->us=(const float*)c;c+=q->R*4;s->vs=(const float*)c;c+=q->R*4; s->u=(const i8*)c;c+=q->R*(s->K+NB);s->v=(const i8*)c;c+=q->R*s->T;s->c=(const i8*)c;c+=s->T; c=p+(((unsigned)(c-p)+3)&~3u); }
  return ni_++; }
API void ltr_set(int i,float v){par[i]=v;}
API void ltr_channel(int c,int i,float v){ if(c>=0&&c<NCH)ch[c][i]=v; }
API int ltr_low(int i){return I[i].lo;} API int ltr_high(int i){return I[i].hi;}
/* in order of start time; seconds, sounding MIDI pitch (may be fractional), dyn 0..1 */
API int ltr_add(float t0,float dur,float midi,float dyn,int fl,int c){ if(nn>=MAXN){ if(!ni)return -1; for(int i=ni;i<nn;i++)N[i-ni]=N[i]; nn-=ni;ni=0; } Note*n=&N[nn]; n->t0=t0;n->dur=dur;n->midi=midi;n->dyn=dyn;n->fl=fl;n->ch=c; return nn++; }
API float*ltr_left(void){return outL;} API float*ltr_right(void){return outR;} API float ltr_time(void){return (float)T;}

static void layer(const Ins*q,float dyn,int*l,float*w){ int i=0; while(i<q->NL-2&&dyn>q->dyn[i+1])i++; *l=i; *w=q->NL<2?0:clampf((dyn-q->dyn[i])/(q->dyn[i+1]-q->dyn[i]),-.35f,1.2f); }
static float lay(const Ins*q,const i8*t,int stride,int l,float w){ float a=t[l*stride]; return q->NL<2?a:a+w*(t[(l+1)*stride]-a); }

static void start(const Note*n){
  const Ins*q=&I[(int)ch[n->ch][C_INS]]; if((int)ch[n->ch][C_INS]>=ni_)return; int cv=cur[n->ch],leg=q->kind==0&&(n->fl&LTR_SLUR)&&cv>=0&&V[cv].on&&!V[cv].rel; Voice*v;
  float end=n->t0+n->dur*((n->fl&LTR_STACC)?.5f:1.f); if(q->kind==0&&!(n->fl&LTR_STACC))end-=n->dur*.09f<.022f?n->dur*.09f:.022f;
  if(leg){ v=&V[cv]; v->mt=n->midi; v->dynt=n->dyn; v->slur=0; v->end=end; v->len=n->dur; return; }
  int same=cv>=0&&V[cv].on&&!V[cv].rel&&V[cv].age<.02f; if(cv>=0&&!same&&q->kind==0){V[cv].rel=1;V[cv].relage=0;}
  if(q->kind) for(int i=0;i<NV;i++)if(V[i].on&&!V[i].rel&&V[i].ch==n->ch&&fabs_(V[i].midi-n->midi)<.1f){V[i].rel=2;V[i].relage=0;}      /* same string struck again */
  int b=0; float qv=1e9f; for(int i=0;i<NV;i++){ float z=V[i].on?(V[i].rel?V[i].lvl:V[i].lvl+60):-1e6f; if(z<qv){qv=z;b=i;} }
  v=&V[b]; u8*p=(u8*)v; for(unsigned i=0;i<sizeof*v;i++)p[i]=0; cur[n->ch]=b;
  v->on=1;v->first=1;v->ch=n->ch;v->I=q;v->midi=v->mt=n->midi;v->dyn=v->dynt=n->dyn;v->end=end;v->len=n->dur;v->slur=9;v->stac=n->fl&LTR_STACC;v->acc=n->fl&LTR_ACCENT?2.5f:0;v->jit=.6f*rnd();
  /* gesture: the closest real note, sometimes the runner-up so repeats differ */
  int L=0; float best=9,gd=n->dyn+(q->kind?0:clampf((.45f-n->dur)*1.2f,0,.35f)); for(int i=0;i<q->NL;i++){float d=fabs_(q->dyn[i]-gd); if(d<best){best=d;L=i;}}
  const Src*s1=0,*s2=0; float d1=1e9f,d2=1e9f; float want=clampf(n->dur*.28f,.035f,.02f+.10f*(1.3f-n->dyn)),lc=q->kind?40:n->dur<.7f?1.5f:n->dur<1.4f?6:40;   /* short notes may borrow a quicker stroke from another dynamic */
  for(int i=0;i<q->nn;i++){ const Src*s=&q->s[i]; float d=fabs_(s->midi-n->midi)+(s->layer!=L)*lc; if(q->kind==0){ float a=q->tg[s->att]*256.f/44100; if(a>want*1.3f)d+=2.5f*log2_(a/(want*1.3f)); } if(d<d1){d2=d1;s2=s1;d1=d;s1=s;} else if(d<d2){d2=d;s2=s;} }
  v->s=(s2&&d2<d1+1.6f&&d2<4.5f&&rnd()>.2f)?s2:s1;
  /* and if none is quick enough, play its attack faster */
  float at=q->tg[v->s->att]*256.f/44100; v->speed=q->kind?1:clampf(at/want,1,12); v->dir=1; v->vph=rnd()*PI;
  float pan=clampf(ch[n->ch][C_PAN]+(q->kind&&q->hi>95?(n->midi-60)*.008f:0),-1,1)*.7f; v->gl=sqrt_((1-pan)*.5f)*1.4142f; v->gr=sqrt_((1+pan)*.5f)*1.4142f;
  for(int k=0;k<KM;k++)v->psi[k]=.8f*rnd();
  for(int i=0;i<NB;i++)v->no[i]=(int)((rnd()*.5f+.5f)*(nl[i]-1)); }

static void voice(Voice*v,float*oL,float*oR){
  const int n=LTR_BLOCK; const Ins*q=v->I; const Src*s=v->s; const float*c=ch[v->ch]; float dt=n/SR; v->slur+=dt;
  if(!v->rel&&T>=v->end){ int leg=0; if(q->kind==0) for(int i=ni;i<nn&&N[i].t0<v->end+.05f;i++) if(N[i].ch==v->ch&&(N[i].fl&LTR_SLUR)){leg=1;break;} if(!leg){v->rel=1;v->relage=0;} }
  if(v->rel)v->relage+=dt;
  /* position on the gesture's time grid (units: 256/44100 s) */
  float adv=dt*44100/256*((v->pos<q->tg[s->att])?v->speed:1.f); if(!v->first)v->pos+=adv*v->dir; v->age+=dt;
  float hiT=q->tg[s->T-1],loT=q->tg[s->loop]; if(q->kind==0){ if(v->pos>=hiT-1){v->pos=hiT-1;v->dir=-1;} if(v->dir<0&&v->pos<=loT){v->pos=loT;v->dir=1;} } else if(v->pos>hiT-1)v->pos=hiT-1;
  while(v->gi<s->T-2&&q->tg[v->gi+1]<=v->pos)v->gi++; while(v->gi>0&&q->tg[v->gi]>v->pos)v->gi--; int g=v->gi; float gw=clampf((v->pos-q->tg[g])/(q->tg[g+1]-q->tg[g]),0,1);
  float vt[32]; int R=q->R,TT=s->T; for(int r=0;r<R;r++){ const i8*vr=s->v+r*TT; vt[r]=(vr[g]+gw*(vr[g+1]-vr[g]))*s->vs[r]*s->us[r]; }
  /* pitch */
  v->midi+=(v->mt-v->midi)*(1-ex(-dt/q->glide)); v->dyn+=(v->dynt-v->dyn)*(1-ex(-dt/.06f)); float cents=(s->c[g]+gw*(s->c[g+1]-s->c[g]))*.5f*c[C_VIB]*(v->age<.05f?.3f:1);
  if(q->vdep>0&&v->len>.32f){ float on=clampf(((v->slur<v->age?v->slur:v->age)-q->vdel)/.3f,0,1); v->vph+=2*PI*q->vrate*(1+.04f*v->jit)*dt; if(v->vph>PI)v->vph-=2*PI; cents+=q->vdep*c[C_VIB]*on*(.6f+.5f*v->dyn)*sin_(v->vph); }
  float mp=v->midi+cents*.01f, x=clampf(mp,q->lo,q->hi-.001f)-q->lo; int si=(int)x; float sw=x-si; if(si>q->hi-q->lo-1){si=q->hi-q->lo-1;sw=1;} int ns=q->hi-q->lo+1,W=q->KS+NB;
  float tune=q->tune[si]+sw*(q->tune[si+1]-q->tune[si]), Bi=q->B[si]+sw*(q->B[si+1]-q->B[si]), f=par[P_A4]*exp2_((mp-69+(tune+c[C_CENTS])*.01f)/12);
  int l; float lw; layer(q,v->dyn,&l,&lw); const i8*S0=q->S+si*W,*S1=S0+W; int st=ns*W;
  float lev=(lay(q,q->lev+si,ns,l,lw)*(1-sw)+lay(q,q->lev+si+1,ns,l,lw)*sw)*.25f+q->ldyn*(v->dyn-q->dyn[0])+v->jit*.8f+v->acc*ex(-v->age/.15f);
  if(q->kind==0)lev-=16*ex(-v->age/(q->glide*.9f))+1.3f*ex(-(v->slur-.015f)*(v->slur-.015f)/.0004f);
  float cut=0,tilt=0; if(v->rel){ float rr=q->relr; if(q->kind){ rr*=clampf(1.f+(v->midi-48)*.02f,.45f,2.2f); if(q->hi>95&&v->midi>=90)rr*=.12f; if(v->rel==2)rr*=2.5f; } cut=-rr*v->relage*(q->kind?1:1.3f); tilt=cut*.012f; }
  float G=db(lev+q->gain)*par[P_GAIN]*c[C_GAIN];
  /* partials */
  int K=q->KS; float am[KM],mult[KM]; float top=(SR*.46f<17500?SR*.46f:17500); int Kn=0; float tot=0;
  for(int k=0;k<K;k++){ float kk=k+1,m=kk*sqrt_(1+Bi*kk*kk); if(m*f>top)break; mult[k]=m; Kn=k+1; int ks=k<s->K?k:s->K-1; float D=0; for(int r=0;r<R;r++)D+=vt[r]*s->u[r*(s->K+NB)+ks];
    float S=(lay(q,S0+k,st,l,lw)*(1-sw)+lay(q,S1+k,st,l,lw)*sw)*.45f-50; float y=S+D+cut+tilt*k; am[k]=y>-92?db(y)*G:0; tot+=am[k]*am[k]; }
  v->lvl=3.0103f*log2_(tot+1e-20f); if((v->rel&&tot<1e-9f*G*G+1e-14f&&v->relage>.02f)||(q->kind&&!v->first&&v->age>.5f&&tot<1e-13f)){ float z=0; for(int k=0;k<v->Ks;k++)z+=v->a[k]; if(z<1e-4f){v->on=0;return;} }
  /* bow roughness: stick-slip timing jitter (phase error grows as k, partly shared by all partials) and matching amplitude grain */
  float dj[KM]; if(q->rough>0){ float c1=ex(-dt/.014f),s1=sqrt_(1-c1*c1),j=v->rj*c1+(rnd()+rnd()+rnd())*s1,dJ=j-v->rj; v->rj=j;
    for(int k=0;k<Kn;k++){ float sg=q->rough*(k+1); if(sg>.6f)sg=.6f; float o=v->rp[k]*c1+(rnd()+rnd()+rnd())*s1; dj[k]=sg*(.6f*dJ+.8f*(o-v->rp[k])); v->rp[k]=o; v->ra[k]=v->ra[k]*c1+(rnd()+rnd()+rnd())*s1; float g=1+.55f*sg*v->ra[k]; am[k]*=g<.1f?.1f:g; } }
  else for(int k=0;k<Kn;k++)dj[k]=0;
  float phi1=v->phi+2*PI*f/SR*n; int Kv=Kn>v->Ks?Kn:v->Ks; float re[KM]__attribute__((aligned(16))),im[KM]__attribute__((aligned(16))),cr[KM]__attribute__((aligned(16))),ci[KM]__attribute__((aligned(16))),a[KM]__attribute__((aligned(16))),da[KM]__attribute__((aligned(16)));
  int j=0; for(int k=0;k<Kv;k++){ float a1=k<Kn?am[k]:0,a0=v->a[k]; v->a[k]=a1; float m=k<Kn?mult[k]:k+1,dp=m*2*PI*f/SR+(k<Kn?dj[k]/n:0); if(a1<2e-6f&&a0<2e-6f){ v->psi[k]+=dp*n; if(v->psi[k]>1e3f||v->psi[k]>PI)v->psi[k]-=2*PI*(int)(v->psi[k]/(2*PI)); continue; }
    re[j]=cos_(v->psi[k]);im[j]=sin_(v->psi[k]);cr[j]=cos_(dp);ci[j]=sin_(dp);a[j]=a0;da[j]=(a1-a0)/n;j++; v->psi[k]+=dp*n; v->psi[k]-=2*PI*(int)(v->psi[k]/(2*PI)); }
  while(j&3){re[j]=im[j]=a[j]=da[j]=0;cr[j]=1;ci[j]=0;j++;} v->Ks=Kn; float m[LTR_BLOCK];
  for(int i=0;i<n;i++){ float o=0; for(int k=0;k<j;k++){ o+=im[k]*a[k]; a[k]+=da[k]; float t=re[k]*cr[k]-im[k]*ci[k]; im[k]=re[k]*ci[k]+im[k]*cr[k]; re[k]=t; } m[i]=o; }
  v->phi=phi1-2*PI*(int)(phi1/(2*PI));
  /* noise */
  float ncut=cut*(q->kind?1.5f:1); for(int b=0;b<NB;b++){ float D=0; for(int r=0;r<R;r++)D+=vt[r]*s->u[r*(s->K+NB)+s->K+b]; const int o=q->KS+b; float S=(lay(q,S0+o,st,l,lw)*(1-sw)+lay(q,S1+o,st,l,lw)*sw)*.45f-50,y=S+D+ncut,g1=y>-88?db(y)*G*c[C_NOISE]:0,g0=v->ng[b],dg=(g1-g0)/n; v->ng[b]=g1; const float*t=nt[b]+v->no[b]; v->no[b]+=n; if(v->no[b]>=nl[b])v->no[b]-=nl[b]; if(g0+g1<2e-6f)continue; for(int i=0;i<n;i++)m[i]+=t[i]*(g0+dg*i); }
  for(int i=0;i<n;i++){oL[i]+=m[i]*v->gl;oR[i]+=m[i]*v->gr;} v->first=0; }

static float lim(float x){ float a=fabs_(x); if(a<=.7f)return x; float e=ex(2*(a-.7f)/.3f); a=.7f+.3f*(e-1)/(e+1); return x<0?-a:a; }
/* render the next LTR_BLOCK stereo frames into ltr_left()/ltr_right(). returns 0 when finished and silent */
API int ltr_render(void){
  float mL[LTR_BLOCK],mR[LTR_BLOCK]; for(int i=0;i<LTR_BLOCK;i++)mL[i]=mR[i]=0;
  while(ni<nn&&N[ni].t0<=T+.5f*LTR_BLOCK/SR)start(&N[ni++]);
  int act=0; for(int i=0;i<NV;i++)if(V[i].on){voice(&V[i],mL,mR);act=1;}
  float wet=par[P_ROOM]; const int d1=(int)(.0113f*SR),d2=(int)(.0237f*SR),d3=(int)(.0149f*SR),d4=(int)(.0291f*SR),dp=(int)(.018f*SR);
  for(int i=0;i<LTR_BLOCK;i++){ preL[rw&4095]=mL[i];preR[rw&4095]=mR[i]; int q=rw+4096; float eL=.5f*preR[(q-d1)&4095]+.35f*preL[(q-d2)&4095],eR=.5f*preL[(q-d3)&4095]+.35f*preR[(q-d4)&4095],iL=preL[(q-dp)&4095]*.5f,iR=preR[(q-dp)&4095]*.5f,o[8],s=0;
    for(int j=0;j<8;j++){ rlp[j]+=.55f*(rb[j][(rw-rd[j]+RL*2)&(RL-1)]-rlp[j]); o[j]=rlp[j]*rg[j]; s+=o[j]; } s*=.25f; for(int j=0;j<8;j++)rb[j][rw&(RL-1)]=((j&1)?iR:iL)+o[j]-s;
    outL[i]=lim(mL[i]+wet*(eL+.8f*(o[0]-o[2]+o[4]-o[6]))); outR[i]=lim(mR[i]+wet*(eR+.8f*(o[1]-o[3]+o[5]-o[7]))); rw=(rw+1)&0xffffff; }
  T+=LTR_BLOCK/(double)SR; for(int j=0;j<8;j++)if(fabs_(rlp[j])>1e-5f)act=1; return act||ni<nn; }
