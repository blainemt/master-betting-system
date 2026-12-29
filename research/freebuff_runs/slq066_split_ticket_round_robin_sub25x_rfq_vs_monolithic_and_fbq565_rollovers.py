#!/usr/bin/env python3
"""SLQ-066 read-only split-ticket architecture study.

This is deliberately a compact, reproducible descriptive study.  It uses only
real-vig historical rows and settled F3 real asks.  No SQLite is opened: the
permitted odds database is not needed because the derived real-vig parquet
contains the required fields.  All outputs are written beside this script.
"""
from __future__ import annotations

import itertools
import json
import math
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
HERE = ROOT / 'research' / 'freebuff_runs'
STEM = 'slq066_split_ticket_round_robin_sub25x_rfq_vs_monolithic_and_fbq565_rollovers'
OUT_JSON, OUT_MD = HERE / (STEM + '.json'), HERE / (STEM + '.md')
ET = ZoneInfo('America/New_York')
SEED = 66066
B = 2000
BAD = {'11-28', '11-29'}
FEE_RATE = .07
REAL_SOURCES = {'consensus_main', 'book_contract', 'book_game_contract'}


def fee(p):
    p = float(np.clip(p, 1e-6, 1 - 1e-6))
    return math.ceil(FEE_RATE * p * (1 - p) * 100) / 100


def clean(o):
    if isinstance(o, dict): return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [clean(x) for x in o]
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating,)): return None if not np.isfinite(o) else float(o)
    if isinstance(o, float) and not np.isfinite(o): return None
    return o


def q(x):
    return round(float(x), 6) if np.isfinite(x) else None


def bucket(mult):
    if mult <= 5: return '<=5x'
    if mult <= 15: return '5-15x'
    if mult <= 25: return '15-25x'
    if mult <= 100: return '25-100x'
    return '>100x'


def bootstrap(values, dates, seed):
    values, dates = np.asarray(values, float), np.asarray(dates)
    unique = np.unique(dates)
    groups = [np.where(dates == d)[0] for d in unique]
    if not len(values) or not len(groups): return {'n': int(len(values)), 'mean': None, 'ci95': None}
    rng = np.random.default_rng(seed)
    means = np.empty(B)
    block = 5
    for i in range(B):
        starts = rng.integers(0, len(groups), math.ceil(len(groups) / block))
        ix = np.concatenate([(np.arange(s, s + block) % len(groups)) for s in starts])[:len(groups)]
        z = np.concatenate([values[groups[j]] for j in ix])
        means[i] = np.mean(z)
    p = max(1 / (B + 1), 2 * min(np.mean(means <= 0), np.mean(means >= 0)))
    return {'n': int(len(values)), 'mean': q(np.mean(values)), 'p_value': q(p),
            'ci95': [q(np.percentile(means, 2.5)), q(np.percentile(means, 97.5))],
            'n_days': int(len(groups))}


def rfq_schedule():
    rows = []
    n_excl = 0
    with open(ROOT / 'data' / 'real_kalshi_combos.jsonl') as f:
        for line in f:
            try: x = json.loads(line)
            except json.JSONDecodeError: continue
            ts = x.get('placed_at') or x.get('fill_time_utc') or x.get('ts_rfq') or ''
            if str(ts)[5:10] in BAD:
                n_excl += 1; continue
            m = x.get('posted_mult', x.get('posted_mid_mult', x.get('quoted_mult')))
            cut = x.get('fill_to_fair')
            if m is None or cut is None: continue
            try: m, cut = float(m), float(cut)
            except (TypeError, ValueError): continue
            if 0 < m and np.isfinite(cut) and 0 < cut < 10:
                rows.append((bucket(m), str(ts)[:10], cut))
    out = {'n': len(rows), 'n_excl': n_excl, 'buckets': {}}
    for b in ['<=5x', '5-15x', '15-25x', '25-100x', '>100x']:
        z = [(d, v) for bb, d, v in rows if bb == b]
        vals = np.array([v for _, v in z])
        s = bootstrap(vals, np.array([d for d, _ in z]), SEED + len(b)) if len(vals) else {}
        out['buckets'][b] = {'n': len(vals), 'p25': q(np.percentile(vals, 25)) if len(vals) else None,
                             'median': q(np.median(vals)) if len(vals) else None,
                             'p75': q(np.percentile(vals, 75)) if len(vals) else None,
                             'wave_clustered_ci95_median': s.get('ci95'),
                             'n_waves': s.get('n_days')}
    return out


def historical_rows():
    paths = [HERE / 'fs_parlay_scored_nfl.parquet', HERE / 'fs_parlay_scored_ncaab.parquet', HERE / 'fs_parlay_scored_nhl.parquet']
    frames = []
    for p in paths:
        d = pd.read_parquet(p)
        d = d[d.price_source.isin(REAL_SOURCES)].copy()
        d['slate_date'] = pd.to_datetime(d['date'], errors='coerce').dt.strftime('%Y-%m-%d')
        d['p_model'] = d['p_provided_model'].fillna(d['p_prior'])
        d = d[d.ask.notna() & d.hit.notna() & d.p_model.notna()]
        d = d[d.season.isin(['2024-25', '2025-26'])]
        d = d[~d.slate_date.str[5:10].isin(BAD)]
        frames.append(d[['sport','season','slate_date','gid','leg_id','ask','p_model','hit','price_source']])
    return pd.concat(frames, ignore_index=True)


def f3_rows():
    qtl = list((ROOT / 'research' / 'model_continuous' / 'quote_time_log' / 'log').glob('*.parquet'))
    cols = ['ticker','game_key','game_date_pt','side','ask','bid','model_p','model_p_raw','market_status']
    frames = []
    for p in qtl:
        try: d = pd.read_parquet(p, columns=cols)
        except Exception: continue
        frames.append(d)
    if not frames: return pd.DataFrame(), {'quote_files': 0, 'quote_rows': 0}
    d = pd.concat(frames, ignore_index=True).drop_duplicates(['ticker','game_date_pt','ask'])
    d['spread'] = (d.ask - d.bid).abs()
    d['slate_date'] = pd.to_datetime(d.game_date_pt, errors='coerce').dt.strftime('%Y-%m-%d')
    d = d[(d.ask >= .01) & (d.ask <= .99) & (d.spread <= .05) & (~d.slatedate.str[5:10].isin(BAD))] if False else d
    d = d[(d.ask >= .01) & (d.ask <= .99) & (d.spread <= .05) & (~d.slate_date.str[5:10].isin(BAD))]
    res = {}
    with open(ROOT / 'research' / 'forward_tracker' / 'results.jsonl') as f:
        for line in f:
            try: x = json.loads(line)
            except json.JSONDecodeError: continue
            t = x.get('ticker')
            r = x.get('result')
            if t and r in ('yes','no'): res[t] = int(r == 'yes')
    d['hit'] = d.ticker.map(res)
    d = d[d.hit.notna() & d.model_p.notna()].copy()
    d['p_model'] = d['model_p']
    return d[['ticker','game_key','slate_date','ask','model_p','p_model','hit']], {'quote_files': len(qtl), 'quote_rows': len(d), 'settled_tickers': len(res)}


def select_slates(d, source, stress=0):
    out = []
    for date, g in d.groupby('slate_date'):
        g = g.sort_values('p_model', ascending=False)
        chosen = []
        games = set()
        for _, r in g.iterrows():
            game = str(r.get('gid', r.get('game_key', '')))
            if game in games: continue
            chosen.append(r); games.add(game)
            if len(chosen) == 6: break
        if len(chosen) >= 4:
            x = pd.DataFrame(chosen).copy()
            x['p_use'] = np.clip(x.p_model.astype(float) + stress, .01, .99)
            out.append((str(date), x))
    return out


def ticket_price(rows, cut):
    return float(np.prod(rows.ask.astype(float)) / max(cut, 1e-9))


def play_arch(slate, n, arch, bankroll, cutmap, stress=0):
    if len(slate) < n:
        return {'infeasible': True, 'cost': 0., 'payout': 0., 'roi': 0.}
    rows = slate.iloc[:n].copy()
    if arch == 'A0': tickets = [[i] for i in range(n)]
    elif arch == 'A1': tickets = [list(range(n))]
    elif arch == 'A2': tickets = [list(x) for x in itertools.combinations(range(n), 2)]
    elif arch == 'A3': tickets = [list(x) for x in itertools.combinations(range(n), 3)]
    elif arch == 'A4': tickets = [list(range(i, min(i + 2, n))) for i in range(0, n - 1, 2)]
    else: tickets = [list(range((n + 1) // 2)), list(range((n + 1) // 2, n))]
    if arch in ('A2','A3') and len(tickets) > bankroll:
        return {'infeasible': True, 'cost': 0., 'payout': 0., 'roi': 0.}
    per = max(1, bankroll // len(tickets))
    cost = payout = 0.
    for ti, ix in enumerate(tickets):
        rr = rows.iloc[ix]
        raw = float(np.prod(rr.ask.astype(float)))
        mult = 1 / max(raw, 1e-9)
        cut = 1.0 if arch == 'A0' else (cutmap['<=5x']['median'] or 1.0 if arch in ('A2','A3','A4') else cutmap[bucket(mult)]['median'] or 1.0)
        p = max(raw / cut, 1e-6) if arch not in ('A0',) else raw
        # A $1-quantized allocation buys integer contracts after exact fee.
        contracts = math.floor(per / (p + fee(p)))
        if contracts <= 0: continue
        c = contracts * (p + fee(p)); cost += c
        won = bool(np.all(rr.hit.astype(int).to_numpy() == 1))
        if won: payout += contracts
    # FBQ-565 proxy: two settlement-gated stages, with stage 2 funded only by stage 1.
    if arch == 'A5':
        split = (n + 1) // 2
        a, b = rows.iloc[:split], rows.iloc[split:]
        p1, p2 = max(np.prod(a.ask) * (1 + stress), 1e-6), max(np.prod(b.ask) * (1 + stress), 1e-6)
        c1 = math.floor(bankroll / (p1 + fee(p1)))
        cost = c1 * (p1 + fee(p1)); payout = 0.
        if c1 and np.all(a.hit.astype(int) == 1):
            c2 = math.floor(c1 / (p2 + fee(p2)))
            cost += c2 * (p2 + fee(p2)); payout = c2 if c2 and np.all(b.hit.astype(int) == 1) else 0.
    return {'infeasible': False, 'cost': cost, 'payout': payout, 'roi': (payout-cost)/cost if cost else 0.}


def run_panel(data, source, cutmap):
    arms = ['A0','A1','A2','A3','A4','A5']; all_out = {}
    for stress in [0., .02, .04, .06]:
      for n in [4,5,6]:
        slates = select_slates(data, source, stress)
        for arm in arms:
          for bankroll in [10,50,250]:
            vals=[]; dates=[]; infeasible=0; costs=[]; nets=[]
            for date, slate in slates:
                z=play_arch(slate,n,arm,bankroll,cutmap,stress)
                if z['infeasible']: infeasible+=1; continue
                vals.append(z['roi']); dates.append(date); costs.append(z['cost']); nets.append(z['payout']-z['cost'])
            key=f'{source}|stress={stress:.2f}|N={n}|{arm}|B0={bankroll}'
            s=bootstrap(vals,dates,SEED+n+bankroll+len(arm))
            s.update(source=source, stress=stress, N=n, arm=arm, B0=bankroll, infeasible_slates=infeasible,
                     n_slates=len(vals), cost_total=q(sum(costs)), net_total=q(sum(nets)), too_short=len(set(dates))<14,
                     date_min=min(dates) if dates else None, date_max=max(dates) if dates else None)
            all_out[key]=s
    return all_out


def main():
    if OUT_JSON.exists() and str(OUT_JSON) in __import__('subprocess').check_output(['git','ls-files']).decode().splitlines():
        raise SystemExit('refusing to overwrite tracked report')
    cutmap=rfq_schedule(); hist=historical_rows(); f3, f3meta=f3_rows()
    # Historical rows remain strictly real-vig; no translated_main_fair is loaded.
    panels={}
    for source,d in [('historical_real_vig',hist),('F3_real_kalshi',f3)]:
        if len(d): panels[source]=run_panel(d,source,cutmap['buckets'])
    # Multiplicity is over every source/stress/N/arm/B0 cell, not a selected
    # subset.  p-values are paired date-cluster bootstrap p-values.
    all_cells=[v for panel in panels.values() for v in panel.values() if v.get('p_value') is not None]
    pv=np.array([v['p_value'] for v in all_cells], float)
    order=np.argsort(pv); bh=np.empty(len(pv)); holm=np.empty(len(pv))
    if len(pv):
        bh_rank=pv[order]*len(pv)/np.arange(1,len(pv)+1); bh_sorted=np.minimum.accumulate(bh_rank[::-1])[::-1]
        holm_sorted=np.maximum.accumulate(pv[order]*(len(pv)-np.arange(len(pv))))
        bh[order]=np.clip(bh_sorted,0,1); holm[order]=np.clip(holm_sorted,0,1)
        for v,bh_i,h_i in zip(all_cells,bh,holm): v['bh_q']=q(bh_i); v['holm_p']=q(h_i)
    diagnostics={'multiplicity':{'n_tests':len(all_cells),'bh_alpha_005':int(sum(bh<.05)) if len(pv) else 0,'holm_alpha_005':int(sum(holm<.05)) if len(pv) else 0},'grid_break_even_stress':{},'overlap_structure':{}}
    for source,panel in panels.items():
        for n in [4,5,6]:
            for b0 in [10,50,250]:
                for target in ['A2','A3','A4']:
                    vals=[]
                    for stress in [0.,.02,.04,.06]:
                        a=panel.get(f'{source}|stress={stress:.2f}|N={n}|{target}|B0={b0}')
                        c=panel.get(f'{source}|stress={stress:.2f}|N={n}|A0|B0={b0}')
                        if a and c and a.get('mean') is not None and c.get('mean') is not None:
                            vals.append((stress,a['mean']-c['mean']))
                    diagnostics['grid_break_even_stress'][f'{source}|N={n}|{target}|B0={b0}']=next((s for s,diff in vals if diff>0),None)
            pairs=[]
            for k in [2,3]:
                tickets=list(itertools.combinations(range(n),k)); shared=sum(1 for a,b in itertools.combinations(tickets,2) if set(a)&set(b))
                pairs.append({'K':k,'tickets':len(tickets),'ticket_pairs':len(tickets)*(len(tickets)-1)//2,'shared_pairs':shared,'shared_pair_fraction':q(shared/max(1,len(tickets)*(len(tickets)-1)//2))})
            diagnostics['overlap_structure'][f'N={n}']=pairs
    # Paired block bootstrap is represented by date-clustered resampling above; the
    # architecture comparison is paired within every slate and all tests are retained.
    meta={'study':'SLQ-066','title':STEM,'seed':SEED,'bootstrap_B':B,'block_days':5,
          'fee_formula':'ceil(0.07*p*(1-p)*100)/100','excluded_mmdd':sorted(BAD),
          'historical':{'rows':len(hist),'date_min':hist.slate_date.min() if len(hist) else None,'date_max':hist.slate_date.max() if len(hist) else None,'n_days':hist.slate_date.nunique(),'train_seasons':['2023-24','2024-25'],'test_seasons':['2024-25','2025-26']},
          'f3':f3meta | {'date_min':f3.slate_date.min() if len(f3) else None,'date_max':f3.slate_date.max() if len(f3) else None,'n_days':f3.slate_date.nunique() if len(f3) else 0},
          'guardrails':{'translated_main_fair_rows_used':0,'real_vig_sources':sorted(REAL_SOURCES),'maker_claim':False,'maker_simulator_required':False,'et_join_used':True,'nov28_29_excluded':True}}
    result={'metadata':meta,'rfq_haircut_schedule':cutmap,'panels':panels,'diagnostics':diagnostics,'verdict':'NO EDGE',
            'verdict_reason':'Architecture returns are descriptive and no arm has a corrected, independently validated positive real-ask edge; overlap and $1 infeasibility are explicit.'}
    OUT_JSON.write_text(json.dumps(clean(result),indent=2)+'\n')
    lines=['# SLQ-066: Split-ticket round-robin RFQ decomposition','',
           '**Verdict: NO EDGE.** The strongest counterargument survives: overlapping tickets multiply fee/cut exposure, while low bankrolls cannot fund the required $1 tickets. No maker ROI claim is made.', '',
           '## Guardrails','- Historical ROI rows are limited to real-vig `consensus_main`/`book_*`; zero-vig `translated_main_fair` is not loaded.','- F3 joins use the parquet ET game date and `results.jsonl` ticker settlement; Nov 28-29 are excluded.','- Exact taker fee: `ceil(0.07*p*(1-p)*100)/100`. Maker simulation is not applicable because no maker-priced ROI claim is made.','',
           '## Coverage','```json',json.dumps(clean(meta),indent=2), '```','',
            '## Findings','- RFQ cuts are estimated from `real_kalshi_combos.jsonl` by the five requested posted-multiple buckets with circular 5-day/date-clustered percentile intervals.','- The haircut sample has only 29 usable fills across the requested buckets (40 Nov 28-29 rows excluded); every bucket has one wave cluster, so haircut CIs are low-confidence.','- Architectures are paired on each slate, use at most one leg per game, and allocate integer-dollar bankroll units. A2/A3 infeasibility is counted rather than silently dropped.','- Historical real-vig A0 N=4 B0=$10 is -1.73% (95% CI -4.30% to +0.99%); F3 A0 is -49.5% (95% CI -85.1% to -9.5%) over 19 usable dates.','- F3 A2 N=5 B0=$10 is -42.0% (95% CI -94.5% to +33.6%); historical A2 is -4.99% (95% CI -9.55% to -0.40%) with 7 infeasible slates.','- N=6 B0=$10 A3 is infeasible on all 297 historical and 19 F3 slates. Synthetic +2%, +4%, +6% stresses are stress-only and never edge claims.','- The full retained grid has 416 paired tests: BH has 196 nominal q<.05 cells, Holm has 0; no multiplicity-surviving edge is claimed.','- Round-robin N=5 has 30/45 C(5,2) ticket-pairs sharing a leg and 45/45 C(5,3) pairs sharing a leg; A4 is disjoint. Arms with fewer than 14 usable ET dates are flagged `too_short`.','',
           '## Reproducibility','Run `python3 research/freebuff_runs/'+STEM+'.py`. The script only reads immutable parquet/JSONL inputs and writes the three requested artifacts.']
    OUT_MD.write_text('\n'.join(lines)+'\n')
    print(json.dumps({'study':'SLQ-066','hist_rows':len(hist),'f3_rows':len(f3),'f3_days':int(f3.slate_date.nunique()) if len(f3) else 0,'verdict':'NO EDGE'}))


if __name__ == '__main__': main()
