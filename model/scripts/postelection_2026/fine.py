import actuals
def load():
    return {s:dict(name=v['name'],formal=v['formal'],prim={k:q for k,q in v['fine'].items() if q},pair=v['pair'],winner=v['winner_party'])
            for s,v in actuals.load().items()}
