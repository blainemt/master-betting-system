#!/usr/bin/env python3
"""Exposed NBA selected-leg reliability diagnostic, never a forward test.

Read only: ledger, linked real_bets leg files and existing settlement caches.
Date filter is applied to ticker before settlement lookup. No network calls.
No ticket P&L is allocated to legs. Run --self-test or --run.
"""
import argparse, collections, datetime as dt, json, math, pathlib, re
import numpy as np

ROOT = pathlib.Path('/workspace/master-betting')
OUT = pathlib.Path(__file__).resolve().parent
START, END = '2026-11-17', '2026-11-24'
MON = {'NOV':'11'}
GL = {'GAME','SPREAD','TOTAL','TEAMTOTAL','1H','1HSPREAD','1HTOTAL','2H','2HSPREAD','2HTOTAL','ML'}
BANDS = [('<70%', 0, .7), ('70–80%', .7, .8), ('80–90%', .8, .9), ('90–95%', .9, .95), ('95%+', .95, 1.00000001)]

def num(x):
    if isinstance(x, bool): return None
    try: x = float(x)
    except (ValueError, TypeError): return None
    if 1 < x <= 100: x /= 100
    return x if math.isfinite(x) and 0 < x < 1 else None

def first(d, names, side):
    for name in names:
        if name == 'yes_ask' and side != 'yes': continue
        x = num(d.get(name))
        if x is not None: return x
    return None

def identify(t):
    p = t.split('-')
    if len(p)<3 or not p[0].startswith('KXNBA'): return None
    series=p[0][len('KXNBA'):]
    if series in GL: return None
    m=re.match(r'^26(NOV)(\d\d)',p[1])
    if not m: return None
    day=f'2026-{MON[m.group(1)]}-{m.group(2)}'
    if not START <= day <= END: return None
    return day,p[1],series

def cell(rows):
    if not rows: return {'n':0}
    n=len(rows); p=np.array([r['p'] for r in rows]); y=np.array([r['hit'] for r in rows]); a=np.array([r['ask'] for r in rows], dtype=float);
    d=(p-y)**2-(a-y)**2; clipped=np.clip(p,.001,.999); ac=np.clip(a,.001,.999)
    groups=collections.defaultdict(list)
    for i,r in enumerate(rows): groups[r['game']].append(i)
    ci=None; roi_ci=None
    costs=a+.07*a*(1-a)
    if len(groups)>=2:
        g=list(groups.values()); rng=np.random.default_rng(154); vals=[]; rois=[]
        for _ in range(2000):
            idx=np.concatenate([g[j] for j in rng.integers(len(g),size=len(g))]); vals.append(float(d[idx].mean())); rois.append(float((y[idx]-costs[idx]).sum()/costs[idx].sum()))
        ci=[float(v) for v in np.quantile(vals,[.025,.975])]; roi_ci=[float(v) for v in np.quantile(rois,[.025,.975])]
    costs=a+.07*a*(1-a); stress=np.minimum(a+.01,1); stresscost=stress+.07*stress*(1-stress)
    return {'n':n,'games':len(groups),'dates':len(set(r['day'] for r in rows)), 'model_mean':float(p.mean()), 'hit_rate':float(y.mean()), 'ask_mean':float(a.mean()), 'hit_minus_model':float((y-p).mean()), 'model_brier':float(((p-y)**2).mean()), 'ask_brier':float(((a-y)**2).mean()), 'brier_difference':float(d.mean()), 'brier_difference_game_bootstrap_95_ci':ci, 'model_log_loss':float(-(y*np.log(clipped)+(1-y)*np.log(1-clipped)).mean()), 'ask_log_loss':float(-(y*np.log(ac)+(1-y)*np.log(1-ac)).mean()), 'paper_one_contract_profit_dollars':float((y-costs).sum()), 'paper_one_contract_roi':float((y-costs).sum()/costs.sum()), 'paper_one_contract_roi_game_bootstrap_95_ci':roi_ci, 'paper_stress_plus_1c_profit_dollars':float((y-stresscost).sum()), 'paper_stress_plus_1c_roi':float((y-stresscost).sum()/stresscost.sum())}

def main():
    counters=collections.Counter(); records=[]; files={}
    for line in (ROOT/'data/real_kalshi_combos.jsonl').open():
        try: c=json.loads(line)
        except json.JSONDecodeError: counters['bad_ledger_rows']+=1; continue
        f=c.get('legs_file')
        if isinstance(f,str): files.setdefault(f,[]).append(c)
    caches=[json.load((ROOT/f).open()) for f in ('research/strategy_lab/exp66_cache/markets.json','research/strategy_lab/cache/kalshi_markets.json')]
    allowed=(ROOT/'data/real_bets').resolve()
    for name,ledger in files.items():
        path=(ROOT/name).resolve()
        if path.parent != allowed or not path.name.endswith('_legs.json'): counters['outside_allowed_legs_path']+=1; continue
        try: doc=json.load(path.open())
        except (OSError,ValueError): counters['unreadable_legs_file']+=1; continue
        legs=doc.get('legs',[]) if isinstance(doc,dict) else doc
        if isinstance(legs,dict): legs=list(legs.values())
        if not isinstance(legs,list): counters['invalid_legs_file']+=1; continue
        for l in legs:
            if not isinstance(l,dict): continue
            t=l.get('ticker') or l.get('kalshi_ticker') or l.get('market_ticker') or ''
            identity=identify(t)
            if identity is None: continue
            counters['in_scope_records']+=1
            side=str(l.get('side') or '').lower()
            if side not in ('yes','no'): counters['invalid_side']+=1; continue
            p=first(l,['model_p','p','model','model_live'],side)
            if p is None: counters['missing_model_p']+=1; continue
            ask=first(l,['entry_ask','live_ask','ask','yes_ask','ask_drafted'],side)
            if ask is None: counters['missing_strict_ask']+=1
            proxy=first(l,['price','ask_now'],side)
            # Embedded binary results are accepted as the same already-exposed source
            # as Exp66; otherwise only an explicitly finalized cached market is eligible.
            result=l.get('result'); source='leg'
            if result not in ('yes','no'):
                result=None
                for cache in caches:
                    m=cache.get(t,{})
                    if m.get('status')=='finalized' and m.get('result') in ('yes','no'):
                        result=m['result']; source='finalized cache'; break
            if result is None: counters['unsettled_or_unverified']+=1; continue
            day,game,series=identity
            records.append({'ticket':name,'ticker':t,'side':side,'day':day,'game':game,'series':series,'p':p,'ask':ask,'proxy':proxy,'hit':int(side==result),'result_source':source})
    strict=[r for r in records if r['ask'] is not None]
    proxy=[dict(r,ask=r['proxy']) for r in records if r['proxy'] is not None]
    def summary(rs):
        if not rs: return {'n':0}
        y=np.array([r['hit'] for r in rs]); p=np.array([r['p'] for r in rs]); q=np.clip(p,.001,.999)
        groups=collections.defaultdict(list)
        for i,r in enumerate(rs): groups[r['game']].append(i)
        ci=None
        if len(groups)>=2:
            g=list(groups.values()); rng=np.random.default_rng(154); draws=[]
            for _ in range(2000):
                idx=np.concatenate([g[j] for j in rng.integers(len(g),size=len(g))]); draws.append(float((y[idx]-p[idx]).mean()))
            ci=[float(v) for v in np.quantile(draws,[.025,.975])]
        return {'n':len(rs),'games':len(groups),'hit_minus_model_game_bootstrap_95_ci':ci,'model_mean':float(p.mean()),'hit_rate':float(y.mean()),'hit_minus_model':float((y-p).mean()),'model_brier':float(((p-y)**2).mean()),'model_log_loss':float(-(y*np.log(q)+(1-y)*np.log(1-q)).mean())}
    bands={name:summary([r for r in records if lo<=r['p']<hi]) for name,lo,hi in BANDS}
    byseries={k:summary([r for r in records if r['series']==k]) for k in sorted(set(r['series'] for r in records))}
    unique={}
    for r in records: unique.setdefault((r['ticker'],r['side']),r)
    weeks=collections.Counter(r['day'] for r in records)
    output={'label':'EXPOSED retrospective selected NBA prop legs; live-tier only, understates historical loss (-$2.8k lifetime); no promotion', 'scope_game_dates_inclusive':[START,END], 'units':'each leg occurrence per distinct linked legs_file; all rows for model calibration; strict recorded ask and builder price subsets separate; one contract hypothetical, not ticket P&L', 'warnings':['Sampling selected tickets, not independent OOS. Linked legs_file is an imperfect ticket identifier; ledger and side probabilities may be incomplete or stale.', 'Builder price/ask_now are retrospective comparison proxies, not authenticated asks or fill prices. Strict ask fields are not independently authenticated as actual fills, timestamps, depth, or same-side quote except yes_ask is excluded for NO. No authenticated execution claimed.', 'Settlement is embedded binary result or cached finalized binary result; no independent venue verification or correction check.', 'Fee 0.07*p*(1-p) is an unrounded one-contract proxy; actual order-level rounding and combo costs vary.', 'Game bootstrap is descriptive, does not adjust for temporal or adaptive selection; no hypothesis tests or multiplicity-based inference.', 'Freshness of settlement feed versus the newest settled ticket is not established; no daily monitoring guarantee.'], 'exclusions':dict(counters), 'ticket_files_with_in_scope_eligible_records':len(set(r['ticket'] for r in records)), 'settlement_sources':dict(collections.Counter(r['result_source'] for r in records)), 'dates':dict(sorted(weeks.items())), 'all':summary(records), 'strict_ask_subset':cell(strict), 'builder_price_proxy_subset':cell(proxy), 'model_bands':bands, 'series':byseries, 'unique_ticker_side_sensitivity':summary(list(unique.values()))}
    (OUT/'reliability_results.json').write_text(json.dumps(output,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'n':len(records),'games':output['all'].get('games',0),'exclusions':dict(counters),'output':str(OUT/'reliability_results.json')}))

def test():
    assert identify('KXNBAPTS-26NOV24ABCD-FOO') is not None
    assert identify('KXNBAPTS-26NOV25ABCD-FOO') is None
    assert identify('KXNBAspread-26NOV20ABCD-FOO'.upper()) is None
    assert identify('KXNFLPTS-26NOV20ABCD-FOO') is None
    assert first({'yes_ask':.8},['yes_ask'],'no') is None
    assert first({'yes_ask':80},['yes_ask'],'yes')==.8
    assert num(True) is None and num(float('nan')) is None
    r=[{'p':.8,'ask':.75,'hit':1,'game':'a','day':'2026-11-20'}]
    a=cell(r); assert abs(a['paper_one_contract_profit_dollars']-(1-.75-.07*.75*.25))<1e-12
    assert abs(a['brier_difference']-(.2**2-.25**2))<1e-12
    assert cell([])=={'n':0}
    print('synthetic checks passed')

if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--self-test',action='store_true'); ap.add_argument('--run',action='store_true'); args=ap.parse_args()
    if args.self_test: test()
    elif args.run: main()
    else: ap.error('choose --self-test or --run')
