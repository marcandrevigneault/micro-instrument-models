import pickle,numpy as np
import sys,os
P=pickle.load(open('prior.pkl','rb')) if os.path.exists('prior.pkl') else {}
for ins in sys.argv[1:]:
    D=pickle.load(open(ins+'.pkl','rb')); x=np.array([d['midi']/50 for d in D]); b=np.array([d['B'] for d in D]); c=np.array([abs(1200*np.log2(np.median(d['f'])/d['nominal'])) for d in D]); ok=(b>3e-5)&(b<1.9e-2)&(c<25); x,y=x[ok],np.log(b[ok]); best=None; rng=np.random.default_rng(0); deg=2 if ins=='piano' else 1
    for _ in range(4000):
        i=rng.choice(len(x),deg+1,replace=False)
        if len(set(x[i]))<=deg: continue
        q=np.polyfit(x[i],y[i],deg); e=np.minimum(np.abs(np.polyval(q,x)-y),.6).sum()
        if deg==2 and q[0]<0: continue
        if best is None or e<best[0]: best=(e,q)
    q=best[1]; g=np.abs(np.polyval(q,x)-y)<.5; P[ins]=np.polyfit(x[g],y[g],deg); print(ins,g.sum(),len(x),[f'{m}:{np.exp(np.polyval(P[ins],m/50)):.1e}' for m in(28,40,52,64,76,88,100)])
pickle.dump(P,open('prior.pkl','wb'))
