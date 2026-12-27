from prep import *
import sys
from multiprocessing import Pool
KM=100
def rows(N):
    X=[];y=[]
    for n in N:
        k=np.arange(1,n['K']+1); X.append(np.c_[np.full(len(k),n['midi']/12),np.full(len(k),n['dyn']),np.log2(k),np.log2(k*np.sqrt(1+n['B']*k*k))+n['midi']/12,k]); y.append(n['m'][:n['K']])
    return np.concatenate(X),np.concatenate(y)
def base(X): return np.c_[np.ones(len(X)),X[:,0]-5,X[:,1],X[:,2],X[:,2]**2,X[:,3]-9,(X[:,3]-9)**2,X[:,1]*X[:,2]]
def kern(A,B,h):
    d=lambda i:A[:,i][:,None]-B[:,i][None]; dp,dd,dk,df=d(0),d(1),d(2),d(3); same=np.abs(A[:,4][:,None]-B[:,4][None])<.5
    S=np.exp(-.5*((dp/h['lp'])**2+(dd/h['ld'])**2+(dk/h['lk'])**2))
    P=same*np.exp(-np.abs(dp)/h['lh']-.5*(dd/h['ld'])**2)       # each harmonic's own trend over pitch (clarinet odd/even etc.)
    return h['a']*S+h['h']*P+h['b']*np.exp(-.5*(df/h['lb'])**2)*np.exp(-.5*(dd/1.5)**2)
H0=dict(a=60,lp=1.2,ld=.6,lk=.5,h=20,lh=1.0,b=20,lb=.06,n=6)
def gp(N,Xs,h,cache={}):
    X,y=rows(N); w=np.clip((y+75)/75,.05,1); keep=y>-88; X,y,w=X[keep],y[keep],w[keep]; Fm,Fs=base(X),base(Xs); c=np.linalg.solve(Fm.T@(Fm*w[:,None])+1e-2*np.eye(8),Fm.T@(w*y)); r=y-Fm@c
    K=kern(X,X,h); K[np.diag_indices(len(X))]+=h['n']/w**2; return Fs@c+kern(Xs,X,h)@np.linalg.solve(K,r)
def err(p,m): W=np.clip((m+65)/65,0,1); return np.sqrt((W*(np.maximum(p,-80)-np.maximum(m,-80))**2).sum()/W.sum())
def fold(a):
    N,p,h=a; tr=[n for n in N if n['key']!=p]; o=[]
    for n in [n for n in N if n['key']==p]:
        X,_=rows([n]); K=n['K']; m=n['m'][:K]; same=[q for q in tr if q['dyn']==n['dyn']] or tr; lo=[q for q in same if q['midi']<n['midi']]; hi=[q for q in same if q['midi']>n['midi']]
        pad=lambda q:np.r_[q['m'][:q['K']],np.full(120,-90)][:K]; nn=min(same,key=lambda q:abs(q['midi']-n['midi'])); e=[err(pad(nn),m)]
        if lo and hi: a_,b_=max(lo,key=lambda q:q['midi']),min(hi,key=lambda q:q['midi']); w=(n['midi']-a_['midi'])/(b_['midi']-a_['midi']); e.append(err((1-w)*pad(a_)+w*pad(b_),m))
        else: e.append(e[0])
        e+=[err(gp(tr,X,hh),m) for hh in h]; o.append(e)
    return o
if __name__=='__main__':
    G=[dict(H0),dict(H0,b=0.01),dict(H0,h=.01),dict(H0,h=60,n=3),dict(H0,b=60),dict(H0,lb=.12),dict(H0,n=15)]
    print('            sampler interp | GP: full nobody noharm h60 b60 lb.12 n15')
    for ins in sys.argv[1:]:
        N,kind=load(ins); ps=sorted({n['key'] for n in N})[1:-1]; ps=ps[::2] if len(ps)>25 else ps
        with Pool(2) as P: R=np.array(sum(P.map(fold,[(N,p,G) for p in ps],chunksize=1),[]))
        print(f'{ins:11}{len(N):4}',np.round(R.mean(0),2),flush=True)
