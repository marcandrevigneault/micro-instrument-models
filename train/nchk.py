from export import *
from an import bands,demod,resid
from analyze import track
for ins in CFG:
    N,kind=load(ins)
    if kind: continue
    raw={d['name']:d for d in pickle.load(open(ins+'.pkl','rb'))}; o=[]
    for n in N[2::max(1,len(N)//6)]:
        y=render(ins,[(0,2.4,n['midi'],n['dyn'])],'-r',0).mean(1).astype('f4'); f0=440*2**((n['midi']-69)/12); y=np.pad(y[int(.4*SR):int(2.2*SR)],(0,HOP)); f=track(y.astype(float),f0); phi=2*np.pi*np.cumsum(f)/SR; K=min(80,int(17500/f0/1.04)); m=np.arange(1,K+1.); nf=len(y)//HOP; H=int(max(1.6*SR/f0,300)); y=np.ascontiguousarray(y.astype('f4')); z=demod(y,phi,m,H,nf); r=resid(y,phi,m,z); e=(np.abs(z)**2).sum(0).mean()/2; s=10*np.log10(bands(r,nf)[:,10:-10].mean(1)/e+1e-12); o.append(np.maximum(s,-85)-np.maximum(n['m'][-NB:],-85))
    print(f'{ins:11} noise, model minus recording per band',np.median(o,0).round().astype(int).tolist())
