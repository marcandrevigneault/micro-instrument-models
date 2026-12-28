from export import *
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from scipy.signal import stft
def mel(y,n=2048,h=512):
    f,t,Z=stft(y,SR,nperseg=n,noverlap=n-h); P=np.abs(Z)**2; m=np.linspace(2595*np.log10(1+50/700),2595*np.log10(1+16000/700),65); e=700*(10**(m/2595)-1); return np.array([P[(f>=a)&(f<max(b,a+SR/n))].mean(0) for a,b in zip(e[:-1],e[1:])])
def cmp(ins,plot=None):
    N,kind=load(ins); raw={d['name']:d for d in pickle.load(open(ins+'.pkl','rb'))}; E=[]; st=max(1,len(N)//10)
    for q,n in enumerate(N[st//2::st]):
        x=raw[n['name']]['x']; on=int(np.argmax(np.abs(x)>.05*np.abs(x).max())); x=x[on:on+int(2.0*SR)]; mp=n['key'] if kind else n['midi']; y=render(ins,[(0,3,mp,n['dyn'])],'-r',0).mean(1); oy=int(np.argmax(np.abs(y)>.05*np.abs(y).max())); y=y[oy:oy+len(x)]
        A,B=mel(x),mel(y); g=lambda M:10*np.log10(M/M.max()+1e-7); a,b=g(A),g(B); w=np.clip((a+60)/60,0,1); o=((a-b)*w).sum()/w.sum(); E.append(np.sqrt((w*(a-b-o)**2).sum()/w.sum()))
        if plot is not None and q==len(N[st//2::st])//2:
            for ax,s,t in((plot[0],x,'recording'),(plot[1],y,'model')): ax.specgram(s/np.abs(s).max()+1e-7,NFFT=2048,Fs=SR,noverlap=1536,vmin=-140,vmax=-40,cmap='magma'); ax.set_ylim(0,8000); ax.set_title(f"{ins} {n['midi']:.0f} {t}",fontsize=9)
    return np.mean(E),np.max(E),y
if __name__=='__main__':
    fig,ax=plt.subplots(4,8,figsize=(28,15)); ax=ax.reshape(-1,2)
    for i,ins in enumerate(sys.argv[1:] or CFG): m,M,y=cmp(ins,ax[i]); print(f'{ins:11} time-frequency error mean {m:.1f} dB worst {M:.1f}',flush=True)
    plt.tight_layout(); plt.savefig('ev.png',dpi=50)
