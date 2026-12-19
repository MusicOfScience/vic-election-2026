import sys,json,numpy as np,pandas as pd
sys.path.insert(0,__import__('os').path.dirname(__file__)); import harness as H, actuals as AC
sys.path.insert(0,str(H.STAGE/'scripts')); 
from run_current_evidence_shadow import _scenario_registry
P=H.P; SA=AC.state_actual(AC.load())
ev=pd.read_csv(H.STAGE/'data/processed/poll_events_seed.csv'); es=pd.read_csv(H.STAGE/'data/processed/poll_estimates_seed.csv')
rv=json.load(open(H.STAGE.parent/'metadata/election-eve-poll-review-2026-11-27.json'))
held=[p for p in rv['polls'] if p['id'] not in set(ev.poll_id)]
ev2,es2=_scenario_registry(ev,es,held)
res={}
def row(ps): return {p:round(ps.mean[p],2) for p in P}
for hl in (21,45,90):
    res[f'eve_admitted_hl{hl}']=row(H.poll_state(half_life=hl,draws=500))
    res[f'all5final_hl{hl}']=row(H.poll_state(half_life=hl,events=ev2,estimates=es2,draws=500))
fin=pd.DataFrame([dict(id=p['id'],ALP=p['primaryVote']['alp'],LIB_NAT=p['primaryVote']['coalition'],ONP=p['primaryVote']['oneNation'],GRN=p['primaryVote']['greens']) for p in rv['polls']])
res['final_week_simple_mean']={p:round(float(fin[p].mean()),2) for p in ['ALP','LIB_NAT','ONP','GRN']}
res['actual']=dict(zip(P,SA.round(2)))
for k,v in res.items(): print(f'{k:28s}',v, ' MAE(4 majors)=%.2f'%np.mean([abs(v[p]-res['actual'][p]) for p in ['ALP','LIB_NAT','ONP','GRN']]))
ps=H.poll_state(draws=5000)
d=ps.draws; 
for j,p in enumerate(P): print(p,'sd pp %.2f'%d[:,j].std(),'P(draw<=actual) %.5f'%(d[:,j]<=SA[j]).mean())
SD=pd.read_csv(H.STAGE/'data/processed/experimental_forecast_2026_seat_distribution.csv')
sd=dict(zip(SD.seats,SD.probability))
print('P(ALP seats<=3)=',sum(v for k,v in sd.items() if k<=3), 'P(ALP<=10)=',sum(v for k,v in sd.items() if k<=10))
json.dump(res,open(__import__('os').environ.get('OUT','/tmp')+'/polls.json','w'),indent=1)
