import numpy as np, soundfile as sf, glob, re, os, sys, pickle, ctypes
from scipy.ndimage import gaussian_filter1d, median_filter
from scipy.signal import stft, resample_poly
from math import gcd
from analyze import track
C=ctypes.CDLL('./libhet.so'); SR=44100; HOP=256; F=np.float32; NB=20; ED=np.geomspace(60,18000,NB+1)
p=lambda a:a.ctypes.data_as(ctypes.c_void_p)
def demod(x,phi,mult,H,nf,hop=HOP):
    re_=np.zeros((len(mult),nf),F); im=np.zeros_like(re_); mult=np.asarray(mult,float); C.demod(p(x),p(phi),len(x),p(mult),len(mult),hop,H,nf,p(re_),p(im)); return re_+1j*im
def resid(x,phi,mult,z,hop=HOP):
    y=x.copy(); r=np.ascontiguousarray(z.real.astype(F)); i=np.ascontiguousarray(z.imag.astype(F)); mult=np.asarray(mult,float); C.resynth(p(y),p(phi),len(x),p(mult),len(mult),hop,z.shape[1],p(r),p(i)); return y
R='data/'; V=R+'vsco/'; N={'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}
def files(pat): return sorted(glob.glob(R+pat))
INS={ # name: (glob list, kind, {layer token: dyn}, regex)
'violin':(['tinysol/ts/TinySOL/Strings/Vn/ordinario/*.wav'],0,{'pp':.15,'mf':.5,'ff':.9},r'-ord-([A-G]#?)(\d)-(pp|mf|ff)'),
'viola':(['tinysol/ts/TinySOL/Strings/Va/ordinario/*.wav'],0,{'pp':.15,'mf':.5,'ff':.9},r'-ord-([A-G]#?)(\d)-(pp|mf|ff)'),
'cello':(['tinysol/ts/TinySOL/Strings/Vc/ordinario/*.wav'],0,{'pp':.15,'mf':.5,'ff':.9},r'-ord-([A-G]#?)(\d)-(pp|mf|ff)'),
'contrabass':(['vsco/Strings/Solo Contrabass/SusVib/*.wav'],0,{'v1':.3,'v3':.85},r'_([A-G]#?)(\d)_(v\d)'),
'bass':(['karoryfer.growlybass/sustain/*_rr1.wav'],1,{'p':.25,'f':.6,'ff':.92},r'^([A-Ga-g][#b]?)(\d)_(p|f|ff)_'),
'piano':(['vcsl/Chordophones/Zithers/Grand Piano, Steinway B/Sus/*.wav'],1,{'vl2':.25,'vl3':.6,'vl4':.92},r'_([A-G]#?)(\d)_(vl\d)'),
'accordion':(['acc/*.flac'],0,{'':.7},r'HN ([A-G]#?)(\d)()'),
'trumpet':(['vsco/Brass/Trumpet/sus/*.wav'],0,{'v1':.3,'v3':.85},r'_([A-G]#?)(\d)_(v\d)'),
'clarinet':(['vsco/Woodwinds/Clarinet/susLong/*.wav'],0,{'v1':.2,'v2':.55,'v3':.9},r'_([A-G]#?)(\d)_(v\d)'),
'flute':(['vsco/Woodwinds/Flute/susvib/*.wav','vsco/Woodwinds/Flute/susNV/*.wav'],0,{'v1':.3,'v2':.85,'v3':.85},r'_([A-G]#?)(\d)_(v\d)'),
'banjo':(['kay/samples/string*/*.wav'],1,{'soft':.35,'hard':.85},r'^(soft|hard)_(\d+)'),
'ukulele':(['ukulele1/samples/[A-G]*.flac'],1,{'':.7},r'^([A-G]#?)(\d)()\.flac'),
'recorder':(['vcsl/Aerophones/Edge-blown Aerophones/Baroque Alto Recorder/Sustain/*.wav','vcsl/Aerophones/Edge-blown Aerophones/Baroque Soprano Recorder/Sustain/*.wav'],0,{'':.7},r'_([A-G]#?)(\d)()_rr1'),
}
def nameinfo(ins,f):
    m=re.search(INS[ins][3],os.path.basename(f)); 
    if ins=='banjo': return (int(m[2])+24,INS[ins][2][m[1]]) if m else None      # files are numbered by MIDI note, two octaves low
    if not m or m[3] not in INS[ins][2]: return None
    s=m[1].upper().replace('B','b') if len(m[1])>1 and m[1][1]=='b' else m[1].upper(); n=N[m[1][0].upper()]+(1 if '#' in m[1] else -1 if m[1][1:]=='b' else 0)
    return 12*(int(m[2])+1)+n, INS[ins][2][m[3]]
def read(f):
    x,sr=sf.read(f,always_2d=True); x=x.mean(1)
    if sr!=SR: g=gcd(sr,SR); x=resample_poly(x,SR//g,sr//g)
    return x.astype(F)
def octave(x,midi):  # which octave (and which nearby semitone) does the recording really sound at
    on=np.argmax(np.abs(x)>.1*np.abs(x).max()); m=x[on+4000:on+4000+65536].astype(float); X=np.abs(np.fft.rfft(m*np.hanning(len(m)),2**18)); fr=SR/2**18; best=[]
    L=np.log(X+X.max()*1e-4)
    for o in range(-24,37,12):
        f0=440*2**((midi+o-69)/12)
        if f0<25 or f0>5000: continue
        s=0; w=0
        for k in range(1,11):
            f=k*f0
            if f*1.03>16000: break
            b=int(f/fr); a=max(2,int(b*.02)); pk=L[b-a:b+a].max(); h=int((k-.5)*f0/fr); a2=max(2,int(b*.02)); vl=L[max(h-a2,0):h+a2].max(); s+=(pk-vl)/k; w+=1/k
        best.append((s/w,o))
    return max(best)[1]
def bands(r,nf):
    f,t,Z=stft(np.pad(r,(0,2048)),SR,nperseg=1024,noverlap=1024-HOP); P=np.abs(Z)**2; P=P[:,:nf]; out=np.zeros((NB,nf),F)
    for b in range(NB):
        m=(f>=ED[b])&(f<ED[b+1]); w=(ED[b+1]-ED[b])/(SR/1024)
        if m.sum()==0: m=np.zeros(len(f),bool); m[int(round(np.sqrt(ED[b]*ED[b+1])/(SR/1024)))]=True
        out[b]=np.median(P[m],0)*(1.0/.693)*w/1.5*2   # power in band
    return out
PRIOR=pickle.load(open('prior.pkl','rb')) if os.path.exists('prior.pkl') else {}
def analyse(a):
    ins,f,off=a; midi,dyn=nameinfo(ins,f); midi+=off; kind=INS[ins][1]; x=read(f); f0=440*2**((midi-69)/12)
    on=np.argmax(np.abs(x)>.03*np.abs(x).max()); x=x[max(0,on-3000):]; maxs=(14 if kind else 7)*SR; x=x[:maxs]
    x=np.pad(x,(0,HOP)); n=len(x); nf=n//HOP
    if kind==0:
        f_=track(x.astype(float),f0); phi=2*np.pi*np.cumsum(f_)/SR; K=min(80,int(17500/(f0*1.04))); mult=np.arange(1,K+1.); Bi=0; ff=f_[np.arange(nf)*HOP].astype(F)
    else:
        seg=x[3000+2000:3000+2000+int(1.5*SR)]; X=np.abs(np.fft.rfft(seg*np.hanning(len(seg)),2**19)); fr=SR/2**19; P0=PRIOR.get(ins); B0=float(np.exp(np.polyval(P0,midi/50))) if P0 is not None else 0; Bi=B0 or (1e-4 if midi>40 else 2e-4); fe=f0; pk=[]
        fl=median_filter(X[::16],101)
        for k in range(1,81):
            g=k*fe*np.sqrt(1+Bi*k*k)
            if g>14000: break
            tol=max(min(.25*fe,.012*g if k>3 else .03*g),3); i0,i1=int((g-tol)/fr),int((g+tol)/fr); i=i0+int(np.argmax(X[i0:i1])); 
            if X[i]<6*fl[min(i//16,len(fl)-1)]: continue
            pk.append((k,i*fr,X[i])); q=np.array(pk)
            if len(q)>=4:
                A=np.c_[np.ones(len(q)),q[:,0]**2]; w=1/q[:,0]**0.5; y=(q[:,1]/q[:,0])**2
                for _ in range(3): c=np.linalg.lstsq(A*w[:,None],y*w,rcond=None)[0]; e=np.abs(A@c/y-1); w=1/q[:,0]**.5/(1+(e/3e-3)**2)
                fe=float(np.clip(np.sqrt(max(c[0],1)),f0*.972,f0*1.03)); Bi=float(np.clip(c[1]/c[0],B0/1.6,B0*1.6)) if B0 else float(np.clip(c[1]/c[0],0,2e-2))
        ff=np.full(nf,fe,F); K=0; mult=[]; got={int(k):g for k,g,_ in pk}
        for k in range(1,91):
            g=k*fe*np.sqrt(1+Bi*k*k)
            if g>17000: break
            mult.append((got[k] if k in got and abs(got[k]/g-1)<.004 else g)/fe)
        phi=2*np.pi*fe*np.arange(n)/SR; K=len(mult)
    H=int(max(1.6*SR/f0,300)); z=demod(x,phi,mult,H,nf); r=resid(x,phi,mult,z); nz=bands(r,nf); bg=np.percentile(nz[:,-40:],30,axis=1) if kind==0 else nz[:,-20:].mean(1)*.5
    return dict(ins=ins,name=(f.split('/')[-2]+'/' if ins=='banjo' else '')+os.path.basename(f),midi=midi,dyn=dyn,f=ff,A=np.abs(z).T.astype(F),nz=nz.T,bg=bg,B=Bi,x=x,H=H,nominal=f0,rr=10*np.log10((r**2).mean()/(x**2).mean()))
if __name__=='__main__':
    from multiprocessing import Pool
    for ins in (sys.argv[1:] or INS):
        fs=[f for g in INS[ins][0] for f in files(g)]; fs=[f for f in fs if nameinfo(ins,f)]; seen=set(); keep=[]
        for f in fs:
            k=nameinfo(ins,f); k=k+((f.split('/')[-2],) if ins=='recorder' else (f.split('/')[-2],) if ins=='banjo' else ())
            if k not in seen: seen.add(k); keep.append(f)
        off=[octave(read(f),nameinfo(ins,f)[0]) for f in keep[::max(1,len(keep)//16)]]; vals,c=np.unique(off,return_counts=True); o=int(vals[np.argmax(c)])
        if ins=='recorder': print(ins,off)
        with Pool(2) as P: D=P.map(analyse,[(ins,f,o) for f in keep],chunksize=1)
        D.sort(key=lambda d:(d['midi'],d['dyn'])); pickle.dump(D,open(f'{ins}.pkl','wb'))
        c=[1200*np.log2(np.median(d['f'][len(d['f'])//6:len(d['f'])//2])/d['nominal']) for d in D]
        print(f"{ins:11} {len(D):3} notes midi {D[0]['midi']}-{D[-1]['midi']} octave shift {o} ({dict(zip(vals.tolist(),np.unique(off,return_counts=True)[1].tolist()))}) tuning {np.median(c):.0f}c [{min(c):.0f},{max(c):.0f}] resid {np.median([d['rr'] for d in D]):.0f} dB"+(f" inharm {D[0]['B']:.1e}..{D[-1]['B']:.1e}" if INS[ins][1] else ''),flush=True)
