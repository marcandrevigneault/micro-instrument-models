#include <math.h>
#include <stdlib.h>
/* heterodyne at arbitrary partial phase tracks: phase_k(t)=mult[k]*phi(t). frames every hop, hann window of half-length H */
void demod(const float*x,const double*phi,int n,const double*mult,int K,int hop,int H,int nf,float*re,float*im){
  float*w=malloc((2*H+1)*4); double s=0; for(int i=0;i<=2*H;i++){w[i]=.5-.5*cos(M_PI*2*(i+1)/(2*H+2)); s+=w[i];}
  for(int k=0;k<K;k++) for(int f=0;f<nf;f++){ int c=f*hop; float a=0,b=0; int i0=c-H<0?0:c-H,i1=c+H>=n?n-1:c+H;
    /* local phase: use exact phase at block starts, rotate in between */
    for(int i=i0;i<=i1;i+=32){ int e=i+32>i1+1?i1+1:i+32; double p0=mult[k]*phi[i],dp=(mult[k]*phi[e-1]-p0)/(e-1-i>0?e-1-i:1); float cr=cos(dp),ci=sin(dp),r=cos(p0),q=sin(p0);
      for(int j=i;j<e;j++){ float v=x[j]*w[j-c+H]; a+=v*r; b-=v*q; float t=r*cr-q*ci; q=r*ci+q*cr; r=t; } }
    re[k*nf+f]=2*a/s; im[k*nf+f]=2*b/s; } free(w); }
/* x -= sum of partials, complex envelopes linearly interpolated */
void resynth(float*x,const double*phi,int n,const double*mult,int K,int hop,int nf,const float*re,const float*im){
  for(int k=0;k<K;k++) for(int f=0;f<nf-1;f++){ int c=f*hop; if(c+hop>n)break; float A=re[k*nf+f],B=im[k*nf+f],dA=(re[k*nf+f+1]-A)/hop,dB=(im[k*nf+f+1]-B)/hop;
    for(int i=0;i<hop;i+=32){ double p0=mult[k]*phi[c+i],dp=(mult[k]*phi[c+i+31]-p0)/31; float cr=cos(dp),ci=sin(dp),r=cos(p0),q=sin(p0); for(int j=0;j<32;j++){ x[c+i+j]-=A*r-B*q; A+=dA;B+=dB; float t=r*cr-q*ci; q=r*ci+q*cr; r=t; } } } }
