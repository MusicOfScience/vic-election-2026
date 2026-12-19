"""Re-run the 27 Nov 2026 eve model with injectable pieces, for diagnosis."""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
import os
STAGE=Path(os.environ.get('VIC_EVE_STAGE','/tmp/vic-eve-stage'))/'model'
sys.path.insert(0,str(STAGE/'src'))
from vicforecast import forecast_2026 as F
from vicforecast.polling.latent import fit_latent_poll_state, _alr, _inverse_alr
P=F.PARTIES
cfg=F.load_forecast_config(STAGE)
A=cfg['assembly']

def poll_state(as_of=None, half_life=None, events=None, estimates=None, draws=5000, seed=20260826, floor=None):
    ev=events if events is not None else pd.read_csv(STAGE/'data/processed/poll_events_seed.csv')
    es=estimates if estimates is not None else pd.read_csv(STAGE/'data/processed/poll_estimates_seed.csv')
    return fit_latent_poll_state(ev,es,as_of=as_of or cfg['as_of'],draws=draws,seed=seed,
        half_life_days=float(half_life or cfg['polling']['half_life_days']),
        effective_sample_cap=int(cfg['polling']['effective_sample_cap']),
        systematic_floor=float(floor if floor is not None else cfg['polling']['systematic_floor']))

def seed_districts():
    return F.build_assembly_seed(STAGE,cfg)

def local_pattern(districts, assembly=A):
    base=districts.loc[:,P].to_numpy(float)
    lp=np.log(np.clip(base,.002,None)/(F.ASSEMBLY_2022_TARGET/100))
    lim=np.array([float(assembly['local_logit_limits'][p]) for p in P])
    lp=np.clip(lp,-lim,lim)
    lp[:,2]=districts.onp_local_log.to_numpy(float)
    g=float(assembly['greens_local_logit_limit'])
    lp[:,3]=np.clip(lp[:,3]*float(assembly['greens_local_pattern_multiplier']),-g,g)
    return lp

def boosts(districts):
    b=np.zeros((len(districts),len(P)))
    by=json.loads((STAGE/'data/seed/recent_state_by_elections.json').read_text())['events']
    idx={n:i for i,n in enumerate(districts.district_name)}
    for e in by:
        if e['district'] not in idx: continue
        age=(pd.Timestamp(cfg['election_date'])-pd.Timestamp(e['date'])).days
        b[idx[e['district']],P.index(F._family(e.get('elected_party_raw')))]+=float(A['by_election_max_logit_boost'])*np.exp(-age/float(A['by_election_decay_days']))
    return b

def count_irv(primary, pref):
    return F._count_irv(primary, pref)

def simulate(state_draws, districts=None, lp=None, pref_prior=F.PREFERENCE_PRIOR, conc=None, region_sd=None, district_sd=None,
             fixed_primaries=None, seed=20260826, sims=None, counter=None):
    """state_draws: (S,5) fractions. fixed_primaries: (D,5) fractions -> no vote noise."""
    districts=seed_districts() if districts is None else districts
    lp=local_pattern(districts) if lp is None else lp
    bo=boosts(districts)
    S=len(state_draws) if sims is None else sims
    rng=np.random.default_rng(seed+1)
    regions=sorted(districts.region_name.dropna().unique()); ri={n:i for i,n in enumerate(regions)}
    dr=np.array([ri.get(x,0) for x in districts.region_name])
    D=len(districts); wins=np.zeros((D,5)); psum=np.zeros((D,5)); chamber=np.zeros((S,5),int)
    conc=float(A['preference_prior_concentration'] if conc is None else conc)
    rsd=float(A['region_shock_sd'] if region_sd is None else region_sd); dsd=float(A['district_shock_sd'] if district_sd is None else district_sd)
    counter=counter or count_irv
    pairs=[{} for _ in range(D)]
    for s in range(S):
        if fixed_primaries is None:
            st=state_draws[s % len(state_draws)]
            rs=rng.normal(0,rsd,size=(len(regions),5)); ls=rng.normal(0,dsd,size=(D,5))
            lg=np.log(np.clip(st,1e-6,None))+lp+rs[dr]+ls+bo
            pr=np.exp(lg-lg.max(axis=1,keepdims=True)); pr/=pr.sum(axis=1,keepdims=True)
        else:
            pr=fixed_primaries
        psum+=pr
        pref=np.vstack([rng.dirichlet(np.maximum(row*conc,.02)) for row in pref_prior]) if conc<1e6 else pref_prior
        for d in range(D):
            w,pair=counter(pr[d],pref) if counter is count_irv else counter(d,pr[d],pref)
            wins[d,w]+=1; chamber[s,w]+=1
            k=tuple(sorted(pair)); pairs[d][k]=pairs[d].get(k,0)+1
    return dict(win=wins/S, primary=psum/S, chamber=chamber, pairs=pairs, districts=districts)

def shift_draws_to(draws_pct, target_pct):
    """Shift ALR draws so their mean composition equals target (keeps spread)."""
    y=_alr(draws_pct/100.0); t=_alr(np.asarray(target_pct)[None,:]/100.0)
    y=y-y.mean(axis=0)+t
    return _inverse_alr(y)/100.0
