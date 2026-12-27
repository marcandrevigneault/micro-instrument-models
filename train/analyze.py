import numpy as np, soundfile as sf, glob, re, os, pickle
from scipy.signal import fftconvolve
from scipy.ndimage import gaussian_filter1d
SR=44100; HOP=256
N={'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}
def lp(z,L):
    w=np.hanning(L+2)[1:-1]; w/=w.sum(); return fftconvolve(z,w,mode='same')
def demod(x,phi,k,L): return 2*lp(x*np.exp(-1j*k*phi),L)
def track(x,f0):
    n=len(x)
    # coarse: long FFT peak near nominal, comb score over +-80 cents
    m=x[n//4:n//4+131072]; X=np.abs(np.fft.rfft(m*np.hanning(len(m)),2**18)); 
    c=np.arange(-80,81,2); sc=[]
    for ci in c:
        fk=f0*2**(ci/1200)*np.arange(1,6); b=(fk*2**18/SR).astype(int)
        sc.append(sum(X[bi-int(bi*.012)-1:bi+int(bi*.012)+2].max()*0+np.log(1e-6+(X[bi-int(bi*.008)-1:bi+int(bi*.008)+2]**2).sum()) for bi in b))
    f=np.full(n,f0*2**(c[int(np.argmax(sc))]/1200))
    for it,(K,per,sm) in enumerate([(2,5,500),(4,5,350),(6,4,250),(8,4,200)]):
        phi=2*np.pi*np.cumsum(f)/SR; L=int(per*SR/f0)
        num=np.zeros(n); den=np.zeros(n)+1e-12
        for k in range(1,K+1):
            if k*f0*1.03>SR/2*.8: break
            z=demod(x,phi,k,L); d=np.angle(z[1:]*np.conj(z[:-1])); d=np.r_[d,d[-1]]
            a=np.abs(z)**2; num+=k*a*d; den+=k*k*a
        num=gaussian_filter1d(num,sm); den=gaussian_filter1d(den,sm)
        f=np.clip(f+num/den*SR/2/np.pi, f0*2**(-1.2/12), f0*2**(1.2/12))
    return f
def run(p):
    x,sr=sf.read(p); x=x.mean(1); assert sr==SR
    n,o,dyn=re.search(r'_([A-G])(\d)_([fp])',p).groups()
    midi=12*(int(o)+1)+N[n]; f0=440*2**((midi-69)/12)
    f=track(x,f0); phi=2*np.pi*np.cumsum(f)/SR
    K=min(90,int(17500/(f0*1.04))); L=int(max(4*SR/f0,512)); T=np.arange(0,len(x),HOP)
    A=np.zeros((len(T),K),np.float32); P=np.zeros_like(A); h=np.zeros(len(x))
    for k in range(1,K+1):
        z=demod(x,phi,k,L); A[:,k-1]=np.abs(z)[T]; P[:,k-1]=np.angle(z)[T]; h+=np.real(z*np.exp(1j*k*phi))
    return dict(name=os.path.basename(p)[:-4],midi=midi,dyn=dyn,f=f[T].astype(np.float32),A=A,P=P,x=x.astype(np.float32),r=(x-h).astype(np.float32),nominal=f0)
if __name__=='__main__':
    from multiprocessing import Pool
    fs=sorted(glob.glob('data/vsco/Strings/Solo Violin/Arco Vib/*.wav'))
    with Pool(2) as p: D=p.map(run,fs)
    D.sort(key=lambda d:(d['midi'],d['dyn'])); pickle.dump(D,open('ana.pkl','wb'))
    for d in D:
        s=slice(len(d['f'])//5,len(d['f'])//2); c=1200*np.log2(d['f'][s]/d['nominal']); c0=c-gaussian_filter1d(c,40)
        S=np.abs(np.fft.rfft(c0*np.hanning(len(c0)))); fr=np.fft.rfftfreq(len(c0),HOP/SR)
        e=np.sqrt((d['A']**2).sum(1)/2); on=np.argmax(e>.1*e.max()); 
        rr=d['r'][s.start*HOP:s.stop*HOP]; xx=d['x'][s.start*HOP:s.stop*HOP]
        print(f"{d['name'][14:]:6} tune{c.mean():6.1f}c vib {fr[np.argmax(S)]:.1f}Hz ±{c0.std()*1.41:4.1f}c lvl{20*np.log10(e[s].mean()):6.1f} resid{10*np.log10((rr**2).mean()/(xx**2).mean()):6.1f}dB on{on*HOP/SR:.2f}s K{d['A'].shape[1]}")
