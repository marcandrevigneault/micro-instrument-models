"""Noise level against distance from the nearest harmonic (dB re that harmonic), recording vs model."""
from export import *
from analyze import track
from scipy.signal import welch
EDG=[12,20,30,45,65,95,140,200,300]
def prof(y,mp):      # remove vibrato by resampling to constant pitch, then look at the average spectrum
    f0=440*2**((mp-69)/12); f=track(y.astype(float),f0); ph=np.cumsum(f)/f.mean(); g=np.arange(ph[0],ph[-1]); z=np.interp(g,ph,y); fm=f.mean()
    n=16384; F,P=welch(z,SR,'blackmanharris',n,n*3//4); o=[]
    for k in range(1,25):
        c=k*fm
        if c>9000: break
        b=int(round(c/SR*n)); hp=P[b-4:b+5].sum(); r=[]
        for a_,b_ in zip(EDG[:-1],EDG[1:]):
            if b_>fm*.5+1: r.append(np.nan); continue
            m=((np.abs(F-c)>=a_)&(np.abs(F-c)<b_)); r.append(10*np.log10(P[m].mean()/hp+1e-14))
        mid=(np.abs(F-(k+.5)*fm)<fm*.06); r.append(10*np.log10(P[mid].mean()/hp+1e-14)); o.append((r,10*np.log10(hp)))
    top=max(l for _,l in o); return [np.array(r) for r,l in o if l>top-35]
if __name__=='__main__':
    print('distance Hz',list(zip(EDG[:-1],EDG[1:])),'mid')
    for ins in sys.argv[1:]:
        N,_=load(ins); raw={d['name']:d['x'] for d in pickle.load(open(ins+'.pkl','rb'))}
        for dy in sorted({n['dyn'] for n in N})[1:]:
            q=[n for n in N if n['dyn']==dy and n['midi']>57][::4]; R=[];M=[]
            for n in q:
                x=raw[n['name']]; on=int(np.argmax(np.abs(x)>.05*np.abs(x).max())); s=slice(int(.6*SR),int(3.0*SR)); R+=prof(x[on:][s],n['midi']); M+=prof(render(ins,[(0,3.4,n['midi'],dy)],'-r',0).mean(1)[s],n['midi'])
            print(ins,dy,'rec',np.nanmedian(R,0).round().astype(int).tolist(),'\n        model',np.nanmedian(M,0).round().astype(int).tolist(),flush=True)
