"""Offline leg-level admission audit: python3 -m research.cal89.wave10_backtest."""
import json
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path

from engine import parlay_rules as rules
from research.cal89.refresh import contracts, timing, timestamp
from research.cal89.nhl_unders import key
from research.cal89.update import wilson

ROOT = Path(__file__).resolve().parents[2]


def numeric(r, floor=.89, ceiling=.90, gap=.15):
    p, a = r.get('p'), r.get('ask')
    return (rules._number(p) and floor <= p <= 1 and rules._number(a)
            and 0 < a <= ceiling and p-a <= gap+1e-12)


def summary(rows):
    rows = list(rows); n = len(rows); wins = sum(r['y'] for r in rows)
    ps = [r['p'] for r in rows if rules._number(r.get('p')) and 0 <= r['p'] <= 1]
    return dict(n=n, wins=wins, hit_rate=wins/n if n else None,
                wilson95=wilson(wins,n), mean_model=sum(ps)/len(ps) if ps else None,
                model_n=len(ps),
                brier=sum((r['p']-r['y'])**2 for r in rows if rules._number(r.get('p')) and 0 <= r['p'] <= 1)/len(ps) if ps else None,
                games=len({r.get('event_id') or r.get('game') for r in rows}),
                dates=sorted({r['date'] for r in rows}))


def filters(rows):
    joint = [r for r in rows if numeric(r)]
    return dict(all=summary(rows), model_ge89=summary(r for r in rows if rules._number(r.get('p')) and .89 <= r['p'] <= 1),
        ask_le90=summary(r for r in rows if rules._number(r.get('ask')) and 0 < r['ask'] <= .90),
        joint_89_90_gap15=summary(joint),
        joint_with_role=summary(r for r in joint if not r.get('player') or (r.get('starter') is True and r.get('in_lineup') is True)),
        full_admit=summary(r for r in rows if rules.admit(r)[0]))


def market(r):
    m = str(r.get('market','')).lower()
    if r.get('player'):
        if r.get('league') == 'nba' and r.get('contract_side','yes') == 'yes' and r.get('selection') != 'under': return 'nba_props_yes'
        if r.get('league') == 'nhl' and 'points' in m and r.get('selection') == 'under': return 'nhl_points_under'
        return str(r.get('league'))+'_other_props'
    return str(r.get('league'))+'_'+('total' if 'total' in m or r.get('kind') == 'total' else 'spread' if 'spread' in m or r.get('kind') == 'spread' else 'ml')


def date_of(start):
    return timestamp(start).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat() if start else 'unknown'


def load(c):
    picks, conflicts = contracts(c); out = []
    for p in picks:
        raw = dict(c.execute('SELECT * FROM pick_log WHERE id=?',(p['source_id'],)).fetchone())
        extra = json.loads(raw.get('entry_snapshot_json') or '{}')
        if not isinstance(extra,dict): extra = {}
        r = dict(extra, **{k:raw[k] for k in ('league','event_id','player','market','selection','line')})
        r.update(source='pick_log', source_id=p['source_id'], p=p['model_p'], ask=p['price'], y=p['y'],
                 start_utc=p['start_utc'], captured_at=p['captured_at'], timing=p['timing'])
        # Frozen live probabilities are used only when explicitly marked live; post-start alone is insufficient.
        r['p_model'] = r['p']; r['p'] = rules.normalize(r)['p']
        r['starter'] = r.get('starter',r.get('pregame_starter'))
        out.append(r)
    captures = {}; outcomes = defaultdict(set)
    for s in c.execute('SELECT * FROM list_snapshots ORDER BY created_at,id'):
        grades = dict(c.execute('SELECT idx,result FROM list_grades WHERE snapshot_id=?',(s['id'],)))
        for i,raw in enumerate(json.loads(s['rows_json'])):
            k = key(raw); cap = raw.get('frozen_at') or raw.get('shown_at') or s['created_at']
            if grades.get(i) is not None: outcomes[k].add(grades[i])
            if k in captures and timestamp(captures[k]['captured_at']) <= timestamp(cap): continue
            a = raw.get('yes_ask')
            r = dict(raw, source='list_snapshots',source_id=f"{s['id']}:{i}",captured_at=cap,
                ask=a/100 if a is not None else raw.get('venue_price') if raw.get('venue')=='Kalshi' else None,
                p=raw.get('hit_prob') if raw.get('prob_source','model')=='model' else None,
                timing=timing(cap,raw.get('start_utc')))
            r['p_model']=r['p']; r['p']=rules.normalize(r)['p']
            r['starter']=r.get('starter',r.get('pregame_starter')); captures[k]=r
    list_conflicts=0
    for k,r in captures.items():
        if len(outcomes[k])>1: list_conflicts+=1; continue
        r['y'] = int(outcomes[k]=={'win'}) if outcomes[k] in ({'win'},{'loss'}) else None
        out.append(r)
    for r in out: r['date']=date_of(r.get('start_utc'))
    return out,dict(pick_log=conflicts,list_snapshots=list_conflicts)


def load_live():
    from research.live_snipe.select_combo import to_leg
    from research.model_v2.live_eval import outcome
    out=[]; coverage={}
    for path in sorted((ROOT/'data/live_snipe').glob('scans_*.jsonl')):
        date=path.stem.removeprefix('scans_'); final=path.with_name('finals_'+date+'.json')
        if not final.exists(): coverage[path.name]='no local finals'; continue
        finals=json.loads(final.read_text()); seen=set(); missing=0
        scans=sorted((json.loads(l) for l in path.read_text().splitlines() if l.strip()),key=lambda r:r['scan_ts'])
        for raw in scans:
            if raw['ticker'] in seen: continue
            seen.add(raw['ticker'])  # before filtering, never select first threshold crossing
            y=outcome(raw,finals)
            if y is None: missing+=1; continue
            r=to_leg(raw,'v1')
            # A logged starter flag alone does not prove a confirmed lineup capture.
            r['in_lineup']=raw.get('in_lineup')
            r.update(source='live_scans_v1',source_id=raw['ticker'],y=y,date=date,timing='live',
                     market=raw.get('stat'),selection='over',event_id=raw['game'])
            out.append(r)
        coverage[path.name]=dict(unique_tickers=len(seen),unknown_outcomes=missing)
    return out,coverage


def build(rows):
    groups=defaultdict(list); coverage=Counter()
    for r in rows:
        coverage[(r['source'],r['timing'],'binary' if r.get('y') is not None else 'nonbinary_ungraded')]+=1
        if r.get('y') is None: continue
        groups[(r['source'],r['timing'],'all')].append(r)
        groups[(r['source'],r['timing'],market(r))].append(r)
    return dict(cohorts={'/'.join(k):filters(rs) for k,rs in sorted(groups.items())},
        coverage={'/'.join(k):n for k,n in sorted(coverage.items())},
        nights={'/'.join((*k,d)):filters(r for r in rs if r['date']==d) for k,rs in groups.items() if k[2]=='all' for d in sorted({r['date'] for r in rs})},
        calibration={'/'.join(k):{label:summary(r for r in rs if rules._number(r.get('p')) and lo<=r['p']<hi) for label,lo,hi in [('below80',0,.8),('80to89',.8,.89),('89to95',.89,.95),('95to100',.95,1.000001)]} for k,rs in sorted(groups.items())},
        rejection_reasons=dict(Counter(reason for r in rows if r.get('y') is not None for reason in rules.admit(r)[1])))


def supply(rows):
    groups={'all':rows,'nba_props_yes':[r for r in rows if market(r)=='nba_props_yes'],
            'nhl_points_under':[r for r in rows if market(r)=='nhl_points_under']}
    return {k:dict(n=len(rs),max_model_ask_le90=max((r['p_model'] for r in rs if rules._number(r.get('ask')) and 0<r['ask']<=.90),default=None),
        scenarios={name:dict(numeric=sum(numeric(dict(r,p=r['p_model']),floor,ceil,gap) for r in rs),
            with_captured_role=sum(numeric(dict(r,p=r['p_model']),floor,ceil,gap) and r.get('starter') is True and r.get('in_lineup') is True for r in rs))
        for name,floor,ceil,gap in [('current',.89,.90,.15),('floor87',.87,.90,.15),('ask92',.89,.92,.15),('ask93',.89,.93,.15),('gap20',.89,.90,.20)]}) for k,rs in groups.items()}


def main():
    with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True) as c:
        c.row_factory=sqlite3.Row; c.execute('BEGIN'); rows,conflicts=load(c)
    live,coverage=load_live(); rows+=live
    report=build(rows); report.update(status='NOT-READY',conflicts=conflicts,live_coverage=coverage,
        supply=supply(json.loads((ROOT/'research/cal89/w10_supply_capture.json').read_text())['rows']),
        methodology='Earliest exact contract capture before threshold/grade filtering, later grades supply outcomes only. All list versions diagnostic; source cohorts overlap, never pool. Binary outcomes only; no retrospective lineup inference. Post-start picks are not validation of live models. Live v1 scans: earliest ticker capture, local finals only, no refit. PT event-start nights (live filenames PT). Descriptive Wilson ignores game correlation. Current admit called directly; missing evidence fails closed. pick_log venue_implied is a logged Kalshi execution-price proxy, not a proven historical best ask; Dabble prices excluded. List yes_ask has no venue fallback unless Kalshi. Supply uses archived W8 reconstruction, not current executable quotes.',
        rows=[{k:r.get(k) for k in ('source','source_id','league','event_id','game','player','market','selection','line','contract_side','p','ask','y','date','timing','captured_at','start_utc','live','live_p','mid','starter','in_lineup','b2b','core','fouls','margin','period','blowout_high','projected_blowout','blowout_spread','blowout_total','total_anchor','estimator','pace_extrapolated','minutes_dependent') if k in r} for r in rows])
    (ROOT/'research/cal89/w10_backtest.json').write_text(json.dumps(report,indent=2)+'\n')
    lines=['# Wave10 admission backtest — NOT-READY','',report['methodology'],'',
        '| Source/timing/market | Filter | Wins/n | Hit | Mean model | Wilson 95% |','|---|---|---:|---:|---:|---|']
    pc=lambda v:'—' if v is None else f'{v:.1%}'
    for k,fs in report['cohorts'].items():
        for name,b in fs.items():
            ci=b['wilson95']; lines.append(f"| {k} | {name} | {b['wins']}/{b['n']} | {pc(b['hit_rate'])} | {pc(b['mean_model'])} | {pc(ci[0])}–{pc(ci[1])} |")
    lines+=['','Night-level filters, coverage, conflicts, rejection reasons and exact captures: `w10_backtest.json`. Empty n is no evidence; no supplied role metadata is inferred from final boxes. Ask≤90 is an affordability filter, not a high-confidence price floor.','', 'Reproduce: `python3 -m research.cal89.wave10_backtest`.']
    (ROOT/'research/cal89/W10_BACKTEST.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k in ('supply','conflicts','coverage','live_coverage')},indent=2))


if __name__=='__main__': main()
