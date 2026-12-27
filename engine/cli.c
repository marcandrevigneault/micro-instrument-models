/* cli out.raw model.ltm [model2 ...] < "t0 dur midi dyn flags channel" ; options: -r room -n noise -v vib */
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "lutrin_synth.c"
int main(int c,char**v){ ltr_init(44100); int m=0; for(int i=2;i<c;i++){ if(v[i][0]=='-'&&strlen(v[i])==2){float x=atof(v[i+1]); if(v[i][1]=='r')ltr_set(P_ROOM,x); for(int k=0;k<NCH;k++){if(v[i][1]=='n')ltr_channel(k,C_NOISE,x); if(v[i][1]=='v')ltr_channel(k,C_VIB,x);} i++;continue;}
   FILE*f=fopen(v[i],"rb"); fseek(f,0,2); long n=ftell(f); rewind(f); u8*p=ltr_alloc(n); if(fread(p,1,n,f)!=n)return 1; fclose(f); int k=ltr_load(p,n); if(k<0){printf("bad model\n");return 1;} ltr_channel(m++,C_INS,k); }
 float a,b,md,d;int fl,h; while(scanf("%f %f %f %f %d %d",&a,&b,&md,&d,&fl,&h)==6)ltr_add(a,b,md,d,fl,h); FILE*o=fopen(v[1],"wb"); long n=0; while(ltr_render()&&n<44100L*400){for(int i=0;i<LTR_BLOCK;i++){fwrite(outL+i,4,1,o);fwrite(outR+i,4,1,o);} n+=LTR_BLOCK;} fclose(o); return 0; }
