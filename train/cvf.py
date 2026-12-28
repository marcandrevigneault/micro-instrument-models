from cv import *
import json
if __name__=='__main__':
    out={}
    import sys,os
    out=json.load(open('cv.json')) if os.path.exists('cv.json') else {}
    for ins in sys.argv[1:] or ['violin','viola','cello','contrabass','bass','piano','accordion','trumpet','clarinet','flute','recorder','banjo','ukulele']:
        N,k=load(ins); ps=sorted({n['key'] for n in N})[1:-1]; ps=ps[::3] if len(ps)>25 else ps
        with Pool(2) as P: R=np.array(sum(P.map(fold,[(N,p,[dict(H0,n=15)]) for p in ps],chunksize=1),[])).mean(0)
        out[ins]=[round(float(x),1) for x in R]; print(ins,out[ins],flush=True)
    json.dump(out,open('cv.json','w'))
