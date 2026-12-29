"""Offline refresh: earliest contract capture before filtering; source cohorts stay separate."""
import json
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from research.cal89.update import summary


def timestamp(value):
    return datetime.fromisoformat(value.replace('Z','+00:00')) if value else None


def timing(cap,start,flags=''):
    if not cap or not start:return 'unknown'
    return 'pregame' if timestamp(cap)<timestamp(start) and 'placed_in_game' not in flags else 'post_start'


def contracts(c):
    groups=defaultdict(list)
    for r in c.execute('SELECT p.*,coalesce(p.start_utc,e.start_utc) st FROM pick_log p LEFT JOIN events e USING(event_id) ORDER BY shown_at,id'):
        r=dict(r);key=tuple(r[k] or '' for k in ('league','event_id','player','market','selection','line'))
        groups[key].append(r)
    out=[];conflicts=0
    for key,rs in groups.items():
        outcomes={r['result'] for r in rs if r['result'] is not None}
        # A single contract cannot simultaneously be void, win, or loss.
        if len(outcomes)>1:conflicts+=1;continue
        r=rs[0];res=next(iter(outcomes),None)
        out.append(dict(source='pick_log',source_id=r['id'],contract=key,league=r['league'],market=r['market'],venue=r['venue'],model_p=r['model_prob'],price=r['venue_implied'] if r['venue']=='Kalshi' else None,y=int(res=='win') if res in ('win','loss') else None,result=res,captured_at=r['shown_at'],start_utc=r['st'],timing=timing(r['shown_at'],r['st'],r['flags'] or '')))
    return out,conflicts


def main():
    c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True,timeout=30);c.row_factory=sqlite3.Row
    c.execute('BEGIN')
    picks,conflicts=contracts(c)
    previous=json.loads((ROOT/'research/cal89/results.json').read_text())
    real=[r for r in previous['rows'] if r['source']=='real_kalshi']
    finals=json.loads((ROOT/'data/live_snipe/finals_2026-10-21.json').read_text())
    stat={'points':'pts','rebounds':'reb','assists':'ast','threes':'tpm'}
    from models.harness import norm_name
    for r in real:
        ticker=r['contract'][0];code=ticker.split('-')[1][7:];game=f'{code[:3]}@{code[3:]}'
        players=finals.get(game,{}).get('_players',{})
        player=next((p for p in players.values() if norm_name(p['name'])==norm_name(r['player'])),None)
        strike=r['strike'].split();key=stat.get(strike[-1].lower())
        if player and player.get('min',0)>0 and key in player:
            r.update(y=int(player[key]>=int(strike[0].rstrip('+'))),actual=player[key],excluded_reason=None)
        r['timing']=timing(r['captured_at'],r['start_utc'])
    import daily_top50
    lg={};
    for s in sorted(daily_top50.official(c,'*'),key=lambda s:s['created_at']):
        grades=daily_top50.grades(c,s['id'])
        for i,r in enumerate(s['rows']):
            cap=r.get('frozen_at') or r.get('shown_at') or s['created_at'];start=r.get('start_utc')
            key=tuple(r.get(k) or '' for k in ('league','event_id','player','market','selection','line'))
            res=grades.get(i)
            row=dict(source='official_list',source_id=f"{s['id']}:{i}",venue=r.get('venue'),league=r.get('league'),market=r.get('market'),captured_at=cap,start_utc=start,timing=timing(cap,start),model_p=r.get('hit_prob') if r.get('prob_source','model')=='model' else None,price=r.get('yes_ask')/100 if r.get('yes_ask') is not None else r.get('venue_price') if r.get('venue')=='Kalshi' else None,y=int(res=='win') if res in ('win','loss') else None)
            lg.setdefault(key,row)
    rows=picks+real+list(lg.values());tables={}
    for source in ('pick_log','real_kalshi','official_list'):
        tables[source]={}
        for when in ('pregame','post_start','unknown'):
            tables[source][when]={}
            for venue in ('all','Dabble','Kalshi'):
                rs=[r for r in rows if r['source']==source and r['timing']==when and r.get('y') is not None and (venue=='all' or r.get('venue')==venue)]
                tables[source][when][venue]=dict(model_ge89=summary(rs,'model_p'),market_ge89=summary(rs,'price'),binary_n=len(rs))
    result=dict(generated_at=datetime.now(timezone.utc).isoformat(),methodology='Earliest exact contract capture before threshold filtering, later duplicates supply outcome only; conflicts excluded. pick_log includes paper/display legs and is not a real-money-only sample. Source cohorts overlap and must not be added. Binary win/loss only, voids excluded. Kalshi asks are not no-vig probabilities; Dabble has no single-leg market probability. Wilson 95% intervals assume independent trials; correlated props reduce effective sample size.',conflicting_contracts=conflicts,calibration=tables,rows=rows,legacy_frozen_audit=previous.get('legacy_frozen_audit',previous.get('frozen_audit')))
    dest=ROOT/'research/cal89';text=json.dumps(result,indent=2)+'\n'
    (dest/'results.json').write_text(text)
    (dest/'update_2026-10-28.json').write_text(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2)+'\n')
    lines=['# 89% calibration refreshed 2026-10-28','',result['methodology'],'','| Source | Timing | Venue | Field ≥89% | Hits/n | Hit rate | Wilson 95% |','|---|---|---|---|---:|---:|---|']
    for source,ts in tables.items():
        for when,vs in ts.items():
            for venue,fields in vs.items():
                for field in ('model_ge89','market_ge89'):
                    b=fields[field]
                    if not b['n']:continue
                    lo,hi=b['wilson95'];lines.append(f"| {source} | {when} | {venue} | {field} | {b['hits']}/{b['n']} | {b['hit_rate']:.1%} | {lo:.1%}–{hi:.1%} |")
    lines+=['','Empty cells have n=0 and null hit rates/CIs in JSON. The all-venue cohort includes other books. Post-start captures and stale pregame model values cannot validate a live model. Real legs are box-derived results, not official venue settlement. Lists, real legs and pick_log overlap; do not pool.','',f'Conflicting exact pick contracts excluded: {conflicts}. No snapshots exist after Oct 22. Legacy frozen audit is preserved separately in JSON.']
    (dest/'RESULTS.md').write_text('\n'.join(lines)+'\n')
    print('\n'.join(lines))

if __name__=='__main__':main()
