"""Amplitude and phase modulation of each harmonic between 12 and 70 Hz: size vs k, and how much is shared between harmonics."""
from export import *
import sys; from analyze import track
from an import demod
from scipy.signal import butter,sosfiltfilt
def mods(y,mp,K=12):
    f0=440*2**((mp-69)/12); y=np.ascontiguousarray(y.astype('f4')); f=track(y.astype(float),f0); f=gaussian_filter1d(f,1500); phi=2*np.pi*np.cumsum(f)/SR; K=min(K,int(9000/f0)); hop=128; nf=len(y)//hop; H=int(SR/f0*1.5) if f0>250 else int(SR/f0*1.1)
    z=demod(y,phi,np.arange(1,K+1.),max(H,150),nf,hop)[:,20:-20]; fr=SR/hop; lo=sosfiltfilt(butter(2,12,'low',fs=fr,output='sos'),np.abs(z),axis=1); sos=butter(3,[12,min(70,f0*.4)],'band',fs=fr,output='sos')
    am=sosfiltfilt(sos,np.abs(z)/np.maximum(lo,1e-9),axis=1); pm=sosfiltfilt(sos,np.unwrap(np.angle(z),axis=1),axis=1); return am,pm,20*np.log10(np.abs(z).mean(1)+1e-9)
def slope(ins,N,raw,src):
    o=[];a_=[]
    for n in [n for n in N if n['dyn']>.4][1::max(1,len(N)//24)]:
        x=raw[n['name']] if src=='rec' else render(ins,[(0,3.6,n['midi'],n['dyn'])],'-r',0).mean(1); on=int(np.argmax(np.abs(x)>.05*np.abs(x).max())); am,pm,l=mods(x[on+int(.6*SR):on+int(3.2*SR)],n['midi']); ok=np.where(l>l.max()-25)[0]; o.append(np.median(pm.std(1)[ok]/(ok+1))); a_.append(np.median(am.std(1)[ok]/(ok+1)))
    return float(np.median(o)),float(np.median(a_))
if __name__=='__main__':
    import export as X
    G=json.load(open('gain.json'))
    for ins in sys.argv[1:]:
        N,_=load(ins); raw={d['name']:d['x'] for d in pickle.load(open(ins+'.pkl','rb'))}; r,ra=slope(ins,N,raw,'rec'); v=0.
        for it in range(4):
            X.ROUGH[ins]=v; json.dump(X.ROUGH,open('rough.json','w')); X.build(ins,gain=G[ins]); m,ma=slope(ins,N,raw,'model'); print(ins,it,'roughness param %.4f'%v,'phase jitter per harmonic: rec %.1f model %.1f mrad | amplitude rec %.2f model %.2f %%'%(r*1e3,m*1e3,ra*100,ma*100),flush=True)
            if it<3: v=float(np.sqrt(max(v*v+(r*r-m*m)/.38,0)))
