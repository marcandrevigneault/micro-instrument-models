from cv import *
import struct, os, json, subprocess
H=json.load(open('hyp.json')) if os.path.exists('hyp.json') else dict(H0,n=15)
CFG={ # lo hi release(dB/s) synth-vib depth,rate,delay glide ldyn
'violin':(54,100,300,0,5.5,.15,.014,0),'viola':(47,96,280,0,5.3,.15,.016,0),'cello':(35,84,260,0,5.2,.16,.018,0),'contrabass':(26,62,220,0,5,.2,.022,0),
'bass':(23,67,230,0,5,.2,.02,0),'piano':(21,108,165,0,5,.2,.02,0),'accordion':(43,86,600,0,5,.2,.005,11),'trumpet':(50,87,420,0,5,.3,.012,0),
'clarinet':(48,93,420,0,5,.3,.010,0),'flute':(57,98,380,0,5,.2,.010,0),'recorder':(60,99,450,0,5,.2,.008,7),'banjo':(48,86,95,0,5,.2,.02,0),'ukulele':(57,86,110,0,5,.2,.02,12)}
def detrend(n):
    D=n['D'].copy(); T=n['T']; t=TG0[:T]/FR; m=n['m'][:n['K']]; w=10**(m/10); lv=10*np.log10((w*10**(D[:,:n['K']]/10)).sum(1)/w.sum()); u=np.arange(0,t[-1],.01); l=gaussian_filter1d(np.interp(u,t,lv),28,mode='nearest'); sl=np.interp(t,u,l); g=np.clip((t-.25)/.35,0,1); D-=(g*sl*.8)[:,None]; return D
def rbfnoise(N,ps,ds):
    X=np.array([[n['midi']/12,n['dyn'],b/20] for n in N for b in range(NB)]); y=np.concatenate([np.clip(n['m'][-NB:],-88,-15) for n in N]); q=np.array([[p/12,d,b/20] for p in ps for d in ds for b in range(NB)]); s=np.array([1.2,.6,.09]); mu=np.array([np.mean(y.reshape(-1,NB)[:,b]) for b in range(NB)]); r=y-np.tile(mu,len(N))
    k=lambda A,B:70*np.exp(-.5*(((A[:,None]-B[None])/s)**2).sum(-1)); return (np.tile(mu,len(ps)*len(ds))+k(q,X)@np.linalg.solve(k(X,X)+25*np.eye(len(X)),r)).reshape(len(ps),len(ds),NB)
ROUGH=json.load(open('rough.json')) if os.path.exists('rough.json') else {}
def build(ins,target=190e3,gain=0.):
    N,kind=load(ins); lo,hi,rel,vd,vr,vl,gl,ld=CFG[ins]; ds=sorted({n['dyn'] for n in N}); ps=np.arange(lo,hi+1.)
    pB=np.exp(np.polyval(pickle.load(open('prior.pkl','rb'))[ins],ps/50)) if kind else 0*ps
    tune=0*ps
    if ins=='piano': g=[n for n in N if abs(n['tune'])<25]; c=np.polyfit([n['midi']/50 for n in g],[n['tune'] for n in g],3); tune=np.polyval(c,ps/50); tune-=np.interp(69,ps,tune)
    f=440*2**((ps-69)/12); KS=min(80,int(17400/f[0])); S=np.full((len(ds),len(ps),KS+NB),-100.)
    X=[];ix=[]
    for i,d in enumerate(ds):
        for j,p in enumerate(ps):
            k=np.arange(1,KS+1); st=np.sqrt(1+pB[j]*k*k); ok=k*st*f[j]<17600; X.append(np.c_[np.full(ok.sum(),np.clip(p,min(n['midi'] for n in N)-3,max(n['midi'] for n in N)+2)/12),np.full(ok.sum(),d),np.log2(k[ok]),np.log2(k[ok]*st[ok])+p/12,k[ok]]); ix.append((i,j,ok.sum()))
    chrom=len({n['key'] for n in N})>30 and not kind and len(N)>90      # every semitone recorded: no need to infer
    Y=gp([n for n in N if n['key']%4==0] if chrom else N,np.concatenate(X),H); o=0
    for i,j,c in ix:
        y=np.minimum(Y[o:o+c],3); o+=c
        if not kind: y=y-10*np.log10((10**(y/10)).sum()/2)-0+0     # unit level
        S[i,j,:c]=y
    if chrom:
        raw=np.full_like(S[:,:,:KS],np.nan)
        for n in N:
            j=n['key']-lo; i=ds.index(n['dyn']); c=min(n['K'],KS)
            if 0<=j<len(ps): m=np.minimum(n['m'][:c],3); raw[i,j,:c]=m-10*np.log10((10**(m/10)).sum()/2)
        for i in range(len(ds)):
            for j in range(len(ps)):
                w=[(raw[i,q],a) for q,a in((j,.8),(j-1,.1),(j+1,.1)) if 0<=q<len(ps) and np.isfinite(raw[i,q,0])]
                if np.isfinite(raw[i,j,0]): 
                    c=S[i,j]>-99.9; c=c[:KS]; v=sum(a*np.nan_to_num(r,nan=-80) for r,a in w)/sum(a for _,a in w); S[i,j,:KS][c]=v[c]
    if ins=='banjo':      # G4 is the short fifth string: keep its own tone instead of blending it with its neighbours
        for i,d in enumerate(ds):
            m5=[n for n in N if n['name'].startswith('string5') and n['dyn']==d][0]; j=67-lo; c=min(m5['K'],KS); S[i,j,:c]=.2*S[i,j,:c]+.8*np.minimum(m5['m'][:c],3)
    nc=json.load(open('ncorr.json')) if os.path.exists('ncorr.json') else {}
    S[:,:,KS:]=rbfnoise(N,ps,ds).transpose(1,0,2)+(np.array(nc[ins])[:,None,:] if ins in nc else -{'accordion':8,'violin':3,'flute':2}.get(ins,0))
    # loudness per layer and pitch from the recordings, smoothed
    M=np.array([[1,n['dyn'],(n['midi']-60)/24,((n['midi']-60)/24)**2,n['s']] for n in N]); A=M[:,:4] if len(ds)>1 else M[:,[0,2,3]]; co=np.linalg.lstsq(A.T@A+np.diag([1e-3]*(A.shape[1]-1)+[.5]),A.T@M[:,4],rcond=None)[0]; sl=float(np.clip(co[1],14,28)) if len(ds)>1 else 0; pc=co[-2:]; lp=pc[0]*(ps-60)/24+pc[1]*((ps-60)/24)**2; lim=9 if kind else 4; lp=np.clip(lp-np.interp(np.median([n['midi'] for n in N]),ps,lp),-lim,lim); lev=np.array([sl*(d-.8)+lp for d in ds])
    # gestures
    G=N; shift=0
    if chrom: G=[n for n in N if n['dyn']==ds[-1] or n['key']%2==0]
    if ins=='flute': G=[n for n in N if n['dyn']<.5]
    if ins=='banjo': G=[n for n in N if n['key']!=67 or n['name'].startswith('string5')]
    cost=lambda R:sum(12+R*8+R*(n['K']+NB)+R*n['T']+n['T']+3 for n in G)
    R=min(24,max(r for r in range(4,25) if cost(r)<=target-len(ds)*len(ps)*(KS+NB)-6000)); blob=b''; er=[]
    for n in G:
        D=n['D'].copy() if kind else detrend(n); D=np.clip(D,-70,40); K=n['K']; w=np.r_[np.clip((n['m'][:K]+72)/72,.04,1),np.clip((n['m'][K:]+80)/60,.08,.6)]; tw=np.ones(len(D)); 
        U_,s_,V_=np.linalg.svd((D*w)*tw[:,None],full_matrices=False); r=min(R,len(s_)); v=U_[:,:r]*np.sqrt(s_[:r]); u=(V_[:r].T*np.sqrt(s_[:r]))/w[:,None]; us=np.maximum(np.abs(u).max(0),1e-6)/127; vs=np.maximum(np.abs(v).max(0),1e-6)/127; uq=np.round(u/us).astype(np.int8); vq=np.round(v/vs).astype(np.int8)
        e=(uq*us)@(vq*vs).T; er.append(np.sqrt(((e.T-D)[:,:K]**2*w[:K]**2).sum()/(w[:K]**2).sum()/len(D)))
        lvl=10*np.log10((10**((D+n['m'])[:,:K]/10)).sum(1)); at=int(np.argmax(lvl>np.median(lvl[20:60] if not kind else lvl[:20])-3)); cq=np.clip(np.round(n['c'][:n['T']]*2),-127,127).astype(np.int8); loop=min(max(44,at+6),n['T']-12)
        mid=n['midi']+shift; blob+=struct.pack('<f8B',mid,ds.index(n['dyn']) if n['dyn'] in ds else int(n['dyn']>.5)*(len(ds)-1),K,n['T'],at,loop,0,0,0)+us.astype('<f4').tobytes()+b'\0'*4*(R-r)+vs.astype('<f4').tobytes()+b'\0'*4*(R-r)+uq.T.tobytes()+b'\0'*((R-r)*(K+NB))+vq.T.tobytes()+b'\0'*((R-r)*n['T'])+cq.tobytes(); blob+=b'\0'*(-len(blob)%4)
    pad=lambda b:b+b'\0'*(-len(b)%4); tg=(TG1 if kind else TG0); d4=(ds+[1.]*4)[:4]
    head=b'LTM2'+struct.pack('<8B',kind,len(G),R,len(ds),KS,lo,hi,len(tg))+struct.pack('<12f',*d4,ld,rel,vd,vr,vl,gl,gain,ROUGH.get(ins,0))
    out=head+pB.astype('<f4').tobytes()+tune.astype('<f4').tobytes()+pad(tg.astype('<u2').tobytes())+pad(np.clip(np.round(lev*4),-127,127).astype(np.int8).tobytes())+pad(np.clip(np.round((S+50)/.45),-127,127).astype(np.int8).tobytes())+blob
    os.makedirs('models',exist_ok=True); open(f'models/{ins}.ltm','wb').write(out); print(f'{ins:11}{len(out)/1e3:7.1f} KB rank {R} gestures {len(G)} KS {KS} gesture error {np.mean(er):.2f} dB  loudness slope {sl:.0f}',flush=True)
def render(ins,notes,*a):
    fn=f'/tmp/o{os.getpid()}.raw'; subprocess.run(['./cli',fn,f'models/{ins}.ltm',*map(str,a)],input='\n'.join(' '.join(map(str,(*n,0,0)[:6])) for n in notes),text=True,check=True); y=np.fromfile(fn,'f4').reshape(-1,2); os.remove(fn); return y
def loud(y):
    from scipy.signal import welch
    f,P=welch(y.mean(1),SR,nperseg=4096); a=(12194**2*f**4)/((f**2+20.6**2)*np.sqrt((f**2+107.7**2)*(f**2+737.9**2))*(f**2+12194**2)+1e-9)*1.26; return 10*np.log10((P*a**2).sum()*(f[1])+1e-12)
def full(ins):
    g=json.load(open('gain.json')).get(ins,0.) if os.path.exists('gain.json') else 0.; build(ins,gain=g)
if __name__=='__main__':
    subprocess.run('gcc -O3 -march=native -ffast-math -o cli eng/cli.c -lm',shell=True,check=True,stderr=subprocess.DEVNULL)
    for ins in (sys.argv[1:] or CFG): full(ins)
