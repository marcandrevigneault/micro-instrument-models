import numpy as np, pickle
from scipy.ndimage import gaussian_filter1d
SR=44100;HOP=256;NB=20;FR=SR/HOP
TG0=np.r_[np.arange(33),32+4*np.arange(1,112)]          # sustain grid (frames)
TG1=np.unique(np.r_[np.arange(17),np.round(16*(12*FR/16)**(np.arange(1,81)/80)*1).astype(int)])   # decay grid
db=lambda a:20*np.log10(np.maximum(a,1e-7))
def grid(M,g):
    out=[]
    for j,t in enumerate(g):
        if t>=len(M): break
        a=(t-g[j-1])//2 if j else 0; b=(g[j+1]-t)//2 if j+1<len(g) else a; out.append(M[max(0,t-a):t+b+1].mean(0))
    return np.array(out)
def smnoise(P):
    l=10*np.log10(P+1e-14); a=10*np.log10(gaussian_filter1d(P,1.5,axis=0)+1e-14); b=gaussian_filter1d(l,30,axis=0,mode='nearest'); w=np.clip((np.arange(len(P))-14)/20,0,1)[:,None]; b2=gaussian_filter1d(l[min(30,len(l)//3):],30,axis=0,mode='nearest'); b[min(30,len(l)//3):]=b2; b[:min(30,len(l)//3)]=b2[0]; return a*(1-w)+(b+1.6)*w
def prep(d,kind):
    A=d['A']; e=np.sqrt((A**2).sum(1)/2); ed=db(e); n=len(e)
    nz=np.maximum(d['nz']-d['bg'],.12*d['nz'])+1e-14
    if kind==0:
        lv=np.percentile(ed,60); on=int(np.argmax(ed>lv-28)); body=np.where(gaussian_filter1d(ed,8)>lv-9)[0]; end=body[-1]-12; mid=slice(on+int(.25*(end-on)),end); s=10*np.log10((10**(ed[mid]/10)).mean())
        L=db(A[on:end])-s; NZ=smnoise(nz[on:end])-s; f=d['f'][on:end]; fm=np.exp(np.log(f[len(f)//4:]).mean()); c=np.clip(1200*np.log2(f/fm),-60,60); lvl=ed[on:end]-s; c[lvl<-15]=0
        M=grid(np.c_[np.maximum(L,-95),np.maximum(NZ,-95)],TG0); c=grid(gaussian_filter1d(c,1.5)[:,None],TG0)[:,0]; T=len(M); sus=M[min(40,T//2):]
        m=10*np.log10((10**(sus/10)).mean(0)); m[-NB:]=np.median(sus[:,-NB:],0); return dict(midi=69+12*np.log2(fm/440),key=d['midi'],dyn=d['dyn'],m=m,D=M-m,c=c,s=s,B=0,K=A.shape[1],T=T,name=d['name'])
    pk=int(np.argmax(ed[:int(.4*FR)+20])); on=max(0,int(np.argmax(ed>ed[pk]-30)))+max(0,int(d['H']/HOP)); on=min(on,pk+2); 
    st=gaussian_filter1d(ed,4); dr=st[:-34]-st[34:]; q=np.where(dr[on+100:]>16)[0]; end=on+100+q[0]-4 if len(q) else n-24
    if d['ins'] in('banjo','ukulele'):      # short plucked takes: stop where the player damped the string (decay suddenly much faster than before)
        s2=gaussian_filter1d(ed,2); sl_=s2[:-12]-s2[12:]; j0=on+18; q=[j for j in range(j0,len(sl_)) if sl_[j]>9 and sl_[j]>2.2*max(np.median(sl_[on+6:max(j-10,on+16)]),.8)]; end=q[0]-2 if len(q) else n-30
        if (end-on)/FR<.3: raise ValueError('damped after %.2f s'%((end-on)/FR))
    s=10*np.log10((10**(ed[on:on+52]/10)).mean()); L=db(A[on:end])-s; NZ=10*np.log10(np.maximum(gaussian_filter1d(nz[max(0,on-8):end],1.,axis=0),1e-14))-s; NZ=NZ[min(8,on):] if 1 else NZ; H=max(1,d['H']//HOP)
    NZ=np.where((np.arange(len(NZ))<24)[:,None],NZ,gaussian_filter1d(NZ,12,axis=0)); X=np.concatenate([L,np.maximum(NZ,-95)],1); G=grid(X,TG1); t=TG1[:len(G)]/FR; K=A.shape[1]; fl=db(np.median(A[-60:] if not len(q) else A[max(on,end-40):end],0))-s; FM=np.zeros((len(TG1),K+NB)); tt=TG1/FR
    for k in range(K+NB):
        y=G[:,k]
        if k<K:
            ok=(y>max(-85,fl[k]+8 if not len(q) else -85)); j=len(y) if ok.all() else int(np.argmax(~ok)); j=max(j,6 if k>0 else 12); j=min(j,len(y)); a=max(0,int(j*.55)); sl=np.polyfit(t[a:j],y[a:j],1)[0] if j-a>3 else -20; sl=min(sl,-.7 if d['midi']<50 else -2.); FM[:j,k]=y[:j]; FM[j:,k]=y[j-1]+sl*(tt[j:]-t[j-1])
        else: FM[:len(y),k]=y; FM[len(y):,k]=y[-1]; 
    FM=np.maximum(FM,-110); m=FM[(tt>.03)&(tt<.35)].mean(0); c=1200*np.log2(np.median(d['f'])/d['nominal'])
    return dict(midi=float(d['midi']),key=d['midi'],dyn=d['dyn'],m=m,D=FM-m,c=np.zeros(len(TG1)),s=s,B=d['B'],K=K,T=len(TG1),name=d['name'],tune=c,end=(end-on)/FR)
def load(ins):
    D=pickle.load(open(f'{ins}.pkl','rb')); kind=int(ins in('piano','bass','banjo','ukulele')); out=[]
    for d in D:
        try: q=prep(d,kind)
        except Exception as e: print('skip',ins,d['name'],e); continue
        if kind==0 and q['T']<50: print('short',d['name'],q['T']); continue
        out.append(q)
    return out,kind
