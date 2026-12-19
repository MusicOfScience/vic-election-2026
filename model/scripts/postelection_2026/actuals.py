"""Official 2026 VEC Assembly results (public VEC result pages, captured 19 Dec 2026)."""
from pathlib import Path
import csv, numpy as np
ROOT=Path(__file__).resolve().parents[3]
CSV=ROOT/'model/data/validation/postelection-2026/vec_2026_assembly_results.csv'
P=('ALP','LIB_NAT','ONP','GRN','OTH_IND')
FINE=('ALP','LIB','NAT','ONP','GRN','VS','FF','IND','OTH')
WINFAM={'Liberal':'LIB_NAT','The Nationals':'LIB_NAT','Australian Labor Party':'ALP','The Greens':'GRN','One Nation Victoria':'ONP'}
def rows():
    return list(csv.DictReader(open(CSV)))
def load():
    out={}
    for r in rows():
        F=int(r['formal_votes']); v={k:int(r['votes_'+k.lower()]) for k in FINE}
        fam={'ALP':v['ALP'],'LIB_NAT':v['LIB']+v['NAT'],'ONP':v['ONP'],'GRN':v['GRN'],'OTH_IND':v['VS']+v['FF']+v['IND']+v['OTH']}
        pair=None
        if r['final_pair_a']:
            pair=[(r['final_pair_a'],int(r['final_pair_a_votes'])),(r['final_pair_b'],int(r['final_pair_b_votes']))]
        out[r['district_id']]=dict(name=r['district_name'],region=r['region_name'],formal=F,fine=v,
            actual={k:100*x/F for k,x in fam.items()},winner=WINFAM[r['elected_party']],winner_party=r['elected_party'],pair=pair)
    return out
def state_actual(o):
    tot=sum(x['formal'] for x in o.values())
    return np.array([sum(x['actual'][p]*x['formal'] for x in o.values())/tot for p in P])
