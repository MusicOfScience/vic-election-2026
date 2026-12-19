import sys, json, numpy as np, pandas as pd
sys.path.insert(0,__import__('os').path.dirname(__file__))
import harness as H, actuals as AC
P=H.P; act=AC.load(); SA=AC.state_actual(act)
dist=H.seed_districts(); ids=list(dist.district_id)
assert set(ids)==set(act), set(ids)^set(act)
Y=np.array([[act[i]['actual'][p] for p in P] for i in ids])/100
W=np.array([P.index(act[i]['winner']) for i in ids])
formal=np.array([act[i]['formal'] for i in ids])
out={}
def score(win, prim, label):
    win=np.clip(win,1e-4,1); win=win/win.sum(1,keepdims=True)
    onehot=np.eye(5)[W]
    r=dict(label=label,
      winner_acc=float((win.argmax(1)==W).mean()),
      brier=float(((win-onehot)**2).sum(1).mean()),
      logloss=float(-np.log(win[np.arange(len(W)),W]).mean()),
      seats_expected={p:round(float(win[:,j].sum()),1) for j,p in enumerate(P)},
      seats_modal={p:int((win.argmax(1)==j).sum()) for j,p in enumerate(P)})
    if prim is not None:
        e=(prim-Y)*100
        r['primary_mae']={p:round(float(np.abs(e[:,j]).mean()),2) for j,p in enumerate(P)}
        r['primary_mae_all']=round(float(np.abs(e).mean()),2)
        r['primary_bias']={p:round(float(e[:,j].mean()),2) for j,p in enumerate(P)}
    return r
# 1. eve as published
import pandas as pd
ED=pd.read_csv(H.STAGE/'data/processed/experimental_forecast_2026_districts.csv')
ed={r['district_id']:r for r in ED.to_dict('records')}
ewin=np.array([[ed[i]['win_'+p.lower()] for p in P] for i in ids]); eprim=np.array([[ed[i]['primary_'+p.lower()] for p in P] for i in ids])/100
out['eve']=score(ewin,eprim,'27 Nov published forecast')
out['actual_seats']={p:int((W==j).sum()) for j,p in enumerate(P)}
out['state']={'actual':dict(zip(P,SA.round(2)))}
# 2. oracle statewide vote (keep poll spread)
ps=H.poll_state(draws=2000)
od=H.shift_draws_to(ps.draws,SA)
r=H.simulate(od,dist,sims=2000)
out['oracle_state']=score(r['win'],r['primary'],'Model with actual statewide vote')
# 3. oracle district primaries, model preferences
r2=H.simulate(None,dist,fixed_primaries=Y,sims=1000)
out['oracle_primaries']=score(r2['win'],None,'Actual district primaries, model preference flows')
wrong=[(ids[k],P[W[k]],P[r2['win'][k].argmax()],round(float(r2['win'][k,W[k]]),2)) for k in range(len(ids)) if r2['win'][k].argmax()!=W[k]]
out['oracle_primaries_misses']=wrong
# 4. swing-model comparison with actual state, deterministic
base=dist.loc[:,P].to_numpy(float); lp=H.local_pattern(dist)
def norm(x): x=np.clip(x,1e-4,None); return x/x.sum(1,keepdims=True)
b22=H.F.ASSEMBLY_2022_TARGET/100
cands={
 'model_logit': norm(np.exp(np.log(SA)+lp+H.boosts(dist))),
 'uniform_additive': norm(base+(SA-b22)),
 'proportional': norm(base*SA/b22),
}
mae={}
for k,v in cands.items():
    e=np.abs(v-Y)*100; mae[k]={'all':round(float(e.mean()),2),**{p:round(float(e[:,j].mean()),2) for j,p in enumerate(P)}}
out['swing_models_given_actual_state']=mae
json.dump(out,open(__import__('os').environ.get('OUT','/tmp')+'/diagnosis.json','w'),indent=1,default=float)
print(json.dumps(out,indent=1,default=float))
