import numpy as np, json, sys
sys.path.insert(0,__import__('os').path.dirname(__file__))
from fine import load
r=load()
FAMS=['ALP','LIB','NAT','ONP','GRN','VS','FF','IND','OTH']
def fit(pairtype, target):
    rows=[];y=[];names=[]
    for s,v in r.items():
        if not v['pair']: continue
        fams=sorted(f for f,_ in v['pair'])
        if tuple(fams)!=pairtype: continue
        pv=dict(v['pair']); F=v['formal']
        excl={f:q for f,q in v['prim'].items() if f not in fams}
        x=np.array([excl.get(f,0)/F for f in FAMS]); rows.append(x)
        y.append((pv[target]-v['prim'].get(target,0))/F); names.append(v['name'])
    X=np.array(rows); y=np.array(y)
    used=X.sum(0)>0
    b=np.full(len(FAMS),.5)
    for _ in range(20000):
        g=X.T@(X@b-y); b=np.clip(b-0.5*g/ (np.linalg.norm(X,2)**2),0,1)
    res=y-X@b
    return dict(pair=pairtype,target=target,n=len(y),flows={f:round(float(b[i]),3) for i,f in enumerate(FAMS) if used[i]},
                rmse_pp=round(float(np.sqrt((res**2).mean())*100),2))
out=[fit(('GRN','LIB'),'GRN'),fit(('ALP','LIB'),'ALP'),fit(('LIB','ONP'),'LIB'),fit(('NAT','ONP'),'NAT')]
for o in out: print(o)
json.dump(out,open(__import__('os').environ.get('OUT','/tmp')+'/flows.json','w'),indent=1)
