"""Fully recorded instruments: train on every third semitone, test on the ones in between."""
from cv import *
import json
cv=json.load(open('cv.json'))
for ins in sys.argv[1:]:
    N,_=load(ins); tr=[n for n in N if n['key']%3==0]; te=[n for n in N if n['key']%3!=0 and min(tr,key=lambda q:0)['key']<=n['key']<=max(n['key'] for n in tr)][::3]; X=[rows([n])[0] for n in te]; Y=gp(tr,np.concatenate(X),dict(H0,n=15)); o=0; R=[]
    for n,x in zip(te,X):
        y=Y[o:o+len(x)]; o+=len(x); m=n['m'][:n['K']]; pad=lambda q:np.r_[q['m'][:q['K']],np.full(120,-90)][:n['K']]; s=[q for q in tr if q['dyn']==n['dyn']]; nn=min(s,key=lambda q:abs(q['midi']-n['midi'])); lo=max((q for q in s if q['midi']<n['midi']),key=lambda q:q['midi'],default=nn); hi=min((q for q in s if q['midi']>n['midi']),key=lambda q:q['midi'],default=nn); R.append((err(pad(nn),m),err((pad(lo)+pad(hi))/2,m),err(y,m)))
    cv[ins]=[round(float(v),1) for v in np.mean(R,0)]; print(ins,len(tr),len(te),cv[ins],flush=True)
json.dump(cv,open('cv.json','w'))
