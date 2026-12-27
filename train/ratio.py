from export import CFG
import an, soundfile as sf, subprocess, os, json
from an import *
from multiprocessing import Pool
def used(ins):
    seen=set(); keep=[]
    for f in [f for g in INS[ins][0] for f in files(g)]:
        k=nameinfo(ins,f)
        if not k: continue
        k=k+((f.split('/')[-2],) if ins=='recorder' else ())
        if k not in seen: seen.add(k); keep.append(f)
    return keep
def size(f):
    i=sf.info(f); by={'PCM_16':2,'PCM_24':3,'PCM_32':4,'FLOAT':4}[i.subtype]; fl='/tmp/r%d.flac'%os.getpid(); subprocess.run(['ffmpeg','-y','-loglevel','error','-i',f,'-compression_level','8',fl],check=True); return i.frames*i.channels*by,os.path.getsize(fl) if not f.endswith('.flac') else os.path.getsize(f),i.duration,f'{i.samplerate}/{i.subtype}/{i.channels}'
if __name__=='__main__':
    T=[0,0,0,0]; out={}; allf=set()
    with Pool(2) as P:
        for ins in CFG:
            fs=used(ins)+(used('violin') if ins=='viola' else []); r=P.map(size,fs); w,f,d=[sum(x[i] for x in r) for i in range(3)]; m=os.path.getsize(f'models/{ins}.ltm'); out[ins]=dict(files=len(fs),wav=w,flac=f,sec=d,model=m)
            print(f"{ins:11} {len(fs):4} files {d/60:5.1f} min {w/1e6:6.1f} MB wav {f/1e6:6.1f} MB flac -> {m/1e3:5.0f} KB  {w/m:5.0f}x  {f/m:5.0f}x  {set(x[3] for x in r)}",flush=True)
            for a,b in zip(fs,r):
                if a not in allf: allf.add(a); T[0]+=b[0];T[1]+=b[1];T[2]+=b[2]
            T[3]+=m
    print('total unique',len(allf),'files %.1f min %.1f MB wav %.1f MB flac model %.2f MB  %.0fx %.0fx'%(T[2]/60,T[0]/1e6,T[1]/1e6,T[3]/1e6,T[0]/T[3],T[1]/T[3])); json.dump(out,open('ratio.json','w'))
