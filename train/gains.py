from export import *
import json
G={}
for ins in (sys.argv[1:] or CFG):
    lo,hi=CFG[ins][:2]; mid={'contrabass':43,'bass':40,'cello':52,'piano':60,'trumpet':67,'clarinet':65,'accordion':67}.get(ins,71); y=render(ins,[(i*.6,.55,mid+s,.8) for i,s in enumerate((0,2,4,5,7))],'-r',0); G[ins]=(-24+{'bass':-6,'contrabass':-4,'piano':-3,'cello':-1,'banjo':-4,'ukulele':-1}.get(ins,0)-loud(y[:int(3*SR)]))+0.; print(ins,round(G[ins],1),'peak',round(float(np.abs(y).max()),2))
old=json.load(open('gain.json')) if os.path.exists('gain.json') else {}
G={k:float(v+old.get(k,0)) for k,v in G.items()}; json.dump({**old,**G},open('gain.json','w'))
for ins,g in G.items(): b=bytearray(open(f'models/{ins}.ltm','rb').read()); b[12+40:12+44]=struct.pack('<f',g); open(f'models/{ins}.ltm','wb').write(b)
