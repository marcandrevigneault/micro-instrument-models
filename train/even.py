from export import *
subprocess.run('gcc -O3 -march=native -ffast-math -Wno-misleading-indentation -o cli eng/cli.c -lm',shell=True,check=True)
R=[0,2,4,5,7,9,11,12,7,4,0,-1,2,5,9,7,5,2,-1,0,4,7,12,16,14,12,11,9,7,5,4,2]
for ins in (sys.argv[1:] or CFG):
    lo,hi=CFG[ins][:2]; o=[]
    for root in np.linspace(lo+4,hi-17,4).astype(int):
        for d in(.35,.8):
            y=render(ins,[(i*.18,.18,int(root)+p,d) for i,p in enumerate(R)],'-r',0).mean(1); l=np.array([10*np.log10((y[int((i*.18+.02)*SR):int((i*.18+.18)*SR)]**2).mean()+1e-12) for i in range(len(R))]); t=[]
            for i in range(1,len(R)): s=np.sqrt(np.convolve(y[int(i*.18*SR):int((i*.18+.18)*SR)]**2,np.ones(220)/220,'same')); t.append(np.argmax(s>.5*s.max())/SR*1000)
            o.append((l.std(),l.min()-np.median(l),np.median(t),np.max(t)))
    o=np.array(o); print(f'{ins:11} level sd {o[:,0].mean():.1f} (worst note {o[:,1].min():.0f} dB)  speaks after {np.median(o[:,2]):.0f} ms (slowest {o[:,3].max():.0f})  by register/dyn sd {o[:,0].round(1).tolist()}')
