#!/usr/bin/env python3
"""Read-only join of Dec 26 NBA candidate legs (slate-planner pool + filled-ticket legs) to the 12:52 PM PT forward-logger
ladder and archived pregame forecasts. Writes audit_legs.json/csv here. No DB access."""
import json, csv, os, collections
ROOT='/workspace/master-betting'; HERE=os.path.dirname(os.path.abspath(__file__)); DATE='2026-12-26'
FL=ROOT+'/research/nba_specialist/forward_logger'
L=[json.loads(x) for x in open(FL+f'/logs/{DATE}/ladder.jsonl')]
idx={}
for r in L: idx[(r['ticker'],r['side'])]=r   # last capture wins
pool=[r for r in csv.DictReader(open(ROOT+f'/research/slate_planner/{DATE}_leg_pool.csv')) if r['sport']=='NBA']
filled={}
for r in (json.loads(l) for l in open(ROOT+'/data/real_kalshi_combos.jsonl') if l.strip()):
    if r.get('event')!='combo_fill' or r.get('slate_date')!=DATE: continue
    for lg in r.get('legs') or []:
        if not lg['ticker'].startswith('KXNBA'): continue
        e=filled.setdefault((lg['ticker'],lg.get('side')),dict(lg,tickets=[])); e['tickets'].append(r.get('tag'))
TAGS=['1933','0845','1115','1245']
preds={}
for tag in TAGS:
    d=json.load(open(ROOT+f'/data/predictions/nba_{DATE}_{tag}.json'))
    preds[tag]={v['display'].lower():v for v in d['players'].values()}
# status changes across forecast versions
chg=[]
for name,v in preds['1245'].items():
    sts=[(t,(preds[t].get(name) or {}).get('injury_status')) for t in TAGS]
    if len(set(s for _,s in sts))>1: chg.append((v.get('team'),v['display'],sts))
open(HERE+'/status_changes.txt','w').write('\n'.join(f'{t} {p} {s}' for t,p,s in sorted(chg,key=lambda x:str(x[0]))))
print('status changes', len(chg))
for t,p,s in sorted(chg,key=lambda x:str(x[0])): print(' ',t,p,s)
def pm(tag,player,mk='player_points'):
    v=preds[tag].get((player or '').lower())
    if not v: return None,None
    return v.get('injury_status'), round((v['markets'].get(mk) or {}).get('mean',0) or 0,2)
MK={'points':'player_points','rebounds':'player_rebounds','assists':'player_assists','threes':'player_threes'}
keys={}
for r in pool: t,s=r['leg_id'].split('|'); keys[(t,s)]=r
for k in filled: keys.setdefault(k,None)
out=[]
for (t,s),pr in keys.items():
    lad=idx.get((t,s)); fl=filled.get((t,s)); b=lad or {}
    player=b.get('player') or (pr or {}).get('player') or (fl or {}).get('player')
    mkt=b.get('market') or MK.get((pr or fl or {}).get('market'),(pr or fl or {}).get('market'))
    rec={'ticker':t,'side':s,'player':player,'team':b.get('team') or (pr or fl)['team'],
         'game':b.get('game') or (fl or pr)['game'],'market':mkt,
         'threshold':b.get('threshold') if lad else int(t.rsplit('-',1)[1]),
         'in_pool':bool(pr),'pool_tier':(pr or {}).get('tier'),
         'filled_tickets':','.join(sorted(set(fl['tickets']))) if fl else '',
         'pool_model_p':float(pr['model_p']) if pr and pr['model_p'] else None,
         'pool_cal':float(pr['model_p_cal']) if pr and pr['model_p_cal'] else None,
         'pool_ask':float(pr['kalshi_ask']) if pr and pr['kalshi_ask'] else None,
         'filled_cal_at_placement':(fl or {}).get('cal_p'),'filled_side_ask_at_placement':(fl or {}).get('side_ask'),
         'series':t.split('-')[0]}
    if lad:
        for k in ['ask','bid','raw_model_p','model_p','cal_p','cal_p_blend40','hist_n','hist_miss_rate','hist_mean','price_band',
                  'is_low_alt_yes','flag_drop_lowalt_yes_miss15','model_below_ask','flag_trap_miss_gt15','proj_min',
                  'pred_injury_status','own_status','is_starter','starter_status','has_qdtd_teammate','qdtd_mates','p_if_mate_out','p_mix','unmodeled_reason']:
            rec['now_'+k]=lad.get(k)
    for tag in ['0845','1245']:
        st,mn=pm(tag,player,mkt or 'player_points'); rec[f'pred_{tag}_status']=st; rec[f'pred_{tag}_mean']=mn
    out.append(rec)
json.dump(out,open(HERE+'/audit_legs.json','w'),indent=1)
with open(HERE+'/audit_legs.csv','w',newline='') as f:
    fields=sorted({k for r in out for k in r}); w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(out)
print('candidates',len(out),'pool',sum(r['in_pool'] for r in out),'filled',sum(bool(r['filled_tickets']) for r in out),'both',sum(r['in_pool'] and bool(r['filled_tickets']) for r in out))
print('with ladder',sum('now_ask' in r for r in out))
print(collections.Counter((r['game'],'now_ask' in r) for r in out))
