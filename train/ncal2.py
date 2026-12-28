"""Find the true noise level: residual(recording) = smear + noise, and the model without noise gives the smear."""
from export import *
from an import bands,demod,resid
from analyze import track
from multiprocessing import Pool
def rn(y,mp):
    f0=440*2**((mp-69)/12); y=np.ascontiguousarray(np.pad(y,(0,HOP)).astype('f4')); f=track(y.astype(float),f0); phi=2*np.pi*np.cumsum(f)/SR; K=min(80,int(17500/f0/1.04)); m=np.arange(1,K+1.); nf=len(y)//HOP; H=int(max(1.6*SR/f0,300)); z=demod(y,phi,m,H,nf); r=resid(y,phi,m,z); e=(np.abs(z)**2).sum(0).mean()/2
    return bands(r,nf)[:,10:-10].mean(1)/e
def one(a):
    ins,n,x=a; seg=lambda y:y[int(.5*SR):int(2.3*SR)]; on=int(np.argmax(np.abs(x)>.05*np.abs(x).max()))
    return n['dyn'],rn(seg(x[on:]),n['midi']),rn(seg(render(ins,[(0,2.6,n['midi'],n['dyn'])],'-r',0).mean(1)),n['midi']),rn(seg(render(ins,[(0,2.6,n['midi'],n['dyn'])],'-r',0,'-n',0).mean(1)),n['midi'])
if __name__=='__main__':
    nc=json.load(open('ncorr.json')) if os.path.exists('ncorr.json') else {}
    for ins in sys.argv[1:]:
        N,_=load(ins); ds=sorted({n['dyn'] for n in N}); raw={d['name']:d['x'] for d in pickle.load(open(ins+'.pkl','rb'))}; nc.setdefault(ins,[[0.]*NB for _ in ds])
        for it in range(3):
            json.dump(nc,open('ncorr.json','w')); build(ins,gain=json.load(open('gain.json'))[ins])
            with Pool(2) as P: R=P.map(one,[(ins,n,raw[n['name']]) for n in N[1::4]])
            for i,d in enumerate(ds):
                q=[r for r in R if r[0]==d]; r_,m1,m0=[10*np.log10(np.median([x[j] for x in q],0)+1e-12) for j in(1,2,3)]; g=[]
                for b in range(NB):
                    N_=max(10**(m1[b]/10)-10**(m0[b]/10),1e-12); t=max(10**(r_[b]/10)-10**(m0[b]/10),.03*N_); g.append(float(np.clip(10*np.log10(t/N_),-9,9)))
                if it<2: nc[ins][i]=(np.array(nc[ins][i])+.8*np.array(g)).clip(-30,8).tolist()
                print(ins,it,d,'rec-model',np.round(r_-m1).astype(int).tolist(),'| rec-smear',np.round(r_-m0).astype(int).tolist() if it==0 else '',flush=True)
        json.dump(nc,open('ncorr.json','w'))
