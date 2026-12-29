"""Audit: do ticket-building code paths treat NFL SPREAD/TOTAL legs whose only probability is the
0.5 'unknown_neutral' placeholder as MISSING? Uses 50 real pick_log rows (master.db read-only extract).
Run: python3 research/issues_bot/nfl_placeholder_audit/audit_paths.py   (OVERLAY=<dir> to test patched copies)"""
import os, sys, math, importlib.util, json
from pathlib import Path
import pandas as pd
ROOT=Path(__file__).resolve().parents[3]; HERE=Path(__file__).parent
sys.path.insert(0,str(ROOT))
OV=os.environ.get('OVERLAY')
if OV:  # load patched engine modules under their real names
    import importlib
    for name,rel in (('engine.leg_floor','engine/leg_floor.py'),('engine.parlay_rules','engine/parlay_rules.py'),('picks','picks.py')):
        p=Path(OV)/rel
        if p.exists():
            spec=importlib.util.spec_from_file_location(name,p); m=importlib.util.module_from_spec(spec); sys.modules[name]=m; spec.loader.exec_module(m)
import picks
from engine import leg_floor, parlay_rules

def real_legs():
    d=pd.read_csv(HERE/'real_pick_log_nfl_placeholder_rows.csv')
    out=[]
    for r in d.to_dict('records'):
        out.append(dict(id='q%d'%r['id'],event_id=str(r['event_id']),league='nfl',player=None,market=r['market'],selection=r['selection'],line=r['line'],
                        book='Kalshi',ask=r['venue_price'],price_american=None,p_model=None,p_market=None,team='X',game=str(r['event_id']),
                        kind='total' if r['market']=='TOTAL' else 'spread'))
    return d,out

def results():
    d,legs=real_legs(); R={}
    ranked=picks.rank_legs(legs)
    R['rank_legs: source']=sorted({l['source'] for l in ranked}); R['rank_legs: p']=sorted({l['p'] for l in ranked})
    R['parlay_rules.model_probability (ranked legs)']=sorted({repr(parlay_rules.model_probability(l)) for l in ranked})
    R['leg_floor.probability (raw legs)']=sorted({repr(leg_floor.probability(l)) for l in legs})
    R['leg_floor.probability (ranked, app_picks.floor_violations shape)']=sorted({repr(leg_floor.probability(dict(l,entry_mode='all_in'))) for l in ranked})
    R['leg_floor.probability (parlay.py/parlay_rules shape: model_probability=p)']=sorted({repr(leg_floor.probability(dict(l,model_probability=l['p']))) for l in ranked})
    viol=lambda ls,**kw: sorted({v['reason'] for v in leg_floor.check_slip(ls,'kalshi',**kw)})
    R['check_slip default floor, ranked legs (app_picks.floor_violations)']=viol(ranked)
    R['check_slip allow_longshot=True, ranked legs (app_picks.floor_violations)']=viol(ranked,allow_longshot=True)
    R['check_slip default, model_probability=parlay_rules.model_probability']=viol([dict(l,model_probability=parlay_rules.model_probability(l)) for l in ranked])
    R['check_slip allow_longshot=True, model_probability=parlay_rules.model_probability']=viol([dict(l,model_probability=parlay_rules.model_probability(l)) for l in ranked],allow_longshot=True)
    R['check_slip allow_longshot=True, model_probability=l[p] (engine/parlay.py:119)']=viol([dict(l,model_probability=l['p']) for l in ranked],allow_longshot=True)
    R['parlay_rules.normalize p']=sorted({repr(parlay_rules.normalize(l)['p']) for l in ranked})
    return R
if __name__=='__main__':
    R=results()
    for k,v in R.items(): print(f'{k:80s} {v}')
