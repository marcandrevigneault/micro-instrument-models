from export import *
import time
for ins in (sys.argv[1:] or CFG):
    lo,hi=CFG[ins][:2]; r=[]
    # chromatic run over (and past) the whole range at three dynamics
    ns=[(i*.12,.12,p,[.15,.5,.95][p%3]) for i,p in enumerate(range(lo-4,hi+5))]; t=time.time(); y=render(ins,ns); dt=time.time()-t
    c=np.abs(np.diff(y[:,0],2)); lv=np.array([10*np.log10((y[int((i*.12+.05)*SR):int((i*.12+.12)*SR)]**2).mean()+1e-12) for i in range(len(ns))]); mid=[l+(0 if d[3]<.3 else -9 if d[3]<.8 else -16) for l,d in zip(lv,ns)]
    # legato vs tongued, and tuning of each semitone
    pc=[]
    for p in range(lo+2,hi-1,7):
        z=render(ins,[(0,1.2,p,.7)],'-r',0,'-v',0,'-n',0).mean(1)[int(.3*SR):int(1.1*SR)]; X=np.abs(np.fft.rfft(z*np.hanning(len(z)),2**19)); f0=440*2**((p-69)/12); b=int(f0/(SR/2**19)); w=int(b*.03)+2; pk=[]
        for k in(1,2,3): q=k*b; j=q-w*k+int(np.argmax(X[q-w*k:q+w*k])); pk.append((X[j],1200*np.log2(j*SR/2**19/(k*f0))))
        pc.append(max(pk)[1])
    print(f'{ins:11} {len(y)/SR/dt:5.0f}x realtime, nan {np.isnan(y).sum()}, peak {np.abs(y).max():.2f}, quietest/loudest note vs median {min(mid)-np.median(mid):.0f}/{max(mid)-np.median(mid):+.0f} dB, tuning {np.min(pc):.0f}..{np.max(pc):.0f} c',flush=True)
t=time.time(); y=render('piano',[(i*.1,3,36+(i*7)%50,.8) for i in range(200)]); print('dense piano',len(y)/SR/(time.time()-t),'x','peak',np.abs(y).max())
