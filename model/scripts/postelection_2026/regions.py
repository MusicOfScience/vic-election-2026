import sys,json,numpy as np,pandas as pd
sys.path.insert(0,__import__('os').path.dirname(__file__)); import harness as H, actuals as AC
P=H.P; act=AC.load(); SA=AC.state_actual(act)
dist=H.seed_districts(); ids=list(dist.district_id)
Y=np.array([[act[i]['actual'][p] for p in P] for i in ids])
lp=H.local_pattern(dist)
pred=np.exp(np.log(SA/100)+lp+H.boosts(dist)); pred=100*pred/pred.sum(1,keepdims=True)
R=pd.DataFrame(Y-pred,columns=P); R['region']=dist.region_name.values; R['name']=dist.district_name.values
print('Oracle-state residual (actual - model), mean by region, pp'); print(R.groupby('region')[list(P)].mean().round(1).to_string())
print('\nLargest |residual| districts')
for p in P:
    s=R.reindex(R[p].abs().sort_values(ascending=False).index).head(4)
    print(p, [(n,round(v,1)) for n,v in zip(s.name,s[p])])
# variance decomposition: share of residual variance explained by region means
for p in P:
    tot=R[p].var(); within=R.groupby('region')[p].transform(lambda x:x-x.mean()).var()
    print(p,'resid sd %.2f, region share %.0f%%'%(R[p].std(),100*(1-within/tot)))
