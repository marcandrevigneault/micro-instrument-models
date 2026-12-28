from export import *
subprocess.run('gcc -O3 -march=native -ffast-math -Wno-misleading-indentation -o cli eng/cli.c -lm',shell=True,check=True)
for ins in (sys.argv[1:] or CFG):
    lo,hi=CFG[ins][:2]; root=(lo+hi)//2-4; r=[]
    for fl in(0,1):
        y=render(ins,[(i*.2,.2,root+p,.8,fl if i else 0) for i,p in enumerate([0,2,4,5,7,5,4,2]*2)],'-r',0).mean(1); e=10*np.log10(np.convolve(y**2,np.ones(441*2)/882,'same')+1e-12); r.append(np.median([np.median(e[int((i*.2-.12)*SR):int((i*.2-.05)*SR)])-e[int((i*.2-.03)*SR):int((i*.2+.05)*SR)].min() for i in range(1,16)]))
    print(ins,'dip separate %.1f dB, slurred %.1f dB'%tuple(r))
