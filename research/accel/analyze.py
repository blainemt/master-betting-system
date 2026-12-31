#!/usr/bin/env python3
"""GB-221 step 1: daily / batch time series + change-point detection. Read-only on ledger."""
import json, collections, math, datetime as dt
import numpy as np
from pathlib import Path
ROOT = Path('/workspace/master-betting'); OUT = ROOT/'research/accel'
L = json.load(open(OUT/'legs.json'))
T = json.load(open(OUT/'tickets_raw.json'))
rows = [json.loads(x) for x in open(ROOT/'data/real_kalshi_combos.jsonl') if x.strip()]

def P(l):
    for k in ('p_cal', 'model_p'):
        if isinstance(l[k], (int, float)): return l[k]
    return None
def A(l): return l['side_ask'] if isinstance(l['side_ask'], (int, float)) else None

def wilson(k, n, z=1.96):
    if n == 0: return [None, None]
    p = k/n; d = 1+z*z/n; c = (p+z*z/(2*n))/d; h = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return [round(c-h, 4), round(c+h, 4)]

# ---------- ticket money ----------
closes = collections.defaultdict(list)
for i, r in enumerate(rows):
    if r.get('event') in ('close', 'close_correction') and r.get('ticker'):
        closes[r['ticker']].append((i, r))
buys = collections.defaultdict(list)
for r in rows:
    if r.get('row_type') == 'leg_grades': continue
    t = r.get('ticker') or r.get('market_ticker')
    if t and r.get('event') in ('combo_fill', None) and isinstance(r.get('stake'), (int, float)) and not r.get('is_correction'):
        buys[t].append(r)

def ticket_money(t):
    tk = t['ticker']
    stake = t['stake']
    # duplicate-fill positions: stake from close rows if present
    cl = closes.get(tk)
    if cl:
        last = cl[-1][1]
        st = last.get('stake') if isinstance(last.get('stake'), (int, float)) else stake
        return st, last.get('pnl'), 'cashed_out'
    return stake, t['pnl_last'], 'held'

# ---------- legs ----------
G = [l for l in L if l['outcome'] in ('hit', 'miss') and l['slate']]
for l in G:
    l['hit'] = 1 if l['outcome'] == 'hit' else 0
    l['p'] = P(l); l['ask'] = A(l)
    l['real'] = l['src_class'] in ('real_model', 'model_p_unlabeled')
    l['manual'] = bool(l['tag'] and ('blaine' in str(l['tag']).lower() or 'untracked' in str(l['tag']).lower() or 'rinser' in str(l['tag']).lower()))

def uniq(ls):
    u = {}
    for l in ls:
        k = (l['market_ticker'], l['side'])
        if k not in u: u[k] = l
    return list(u.values())

def summarize(ls):
    n = len(ls); h = sum(l['hit'] for l in ls)
    ge = [l for l in ls if l['p'] is not None and l['p'] >= 0.85]
    gh = sum(l['hit'] for l in ge)
    pp = [l for l in ls if l['p'] is not None]
    aa = [l for l in ls if l['ask'] is not None]
    return dict(n=n, hits=h, hit=round(h/n, 4) if n else None, ci=wilson(h, n),
        ge85_n=len(ge), ge85_hits=gh, ge85_hit=round(gh/len(ge), 4) if ge else None, ge85_ci=wilson(gh, len(ge)),
        pred=round(sum(l['p'] for l in pp)/len(pp), 4) if pp else None,
        gap_pred=round(h/n - sum(l['p'] for l in pp)/len(pp), 4) if pp and n else None,
        ask=round(sum(l['ask'] for l in aa)/len(aa), 4) if aa else None,
        gap_ask=round(sum(l['hit'] for l in aa)/len(aa) - sum(l['ask'] for l in aa)/len(aa), 4) if aa else None,
        real_share=round(sum(l['real'] for l in ls)/n, 3) if n else None,
        mkt_share=round(sum(l['src_class'] == 'market_derived' for l in ls)/n, 3) if n else None,
        none_share=round(sum(l['src_class'] == 'none' for l in ls)/n, 3) if n else None,
        no_share=round(sum(l['side'] == 'no' for l in ls)/n, 3) if n else None,
        sport=dict(collections.Counter(l['sport'] for l in ls).most_common()),
        market=dict(collections.Counter(l['market'] for l in ls).most_common()),
        sf_logged=sum(l['side_first_status'] is not None for l in ls),
        sf_aligned=sum(l['side_first_status'] == 'aligned' for l in ls))

daily = []
slates = sorted(set(l['slate'] for l in G))
for d in slates:
    ls = [l for l in G if l['slate'] == d]
    u = uniq(ls)
    ts = [t for t in T if t['slate'] == d]
    st = su = pnl = 0.0; wins = perfect = 0; mults = []; legs_pt = []
    for t in ts:
        s, p, how = ticket_money(t)
        if isinstance(s, (int, float)): st += s
        if isinstance(p, (int, float)): pnl += p
        won = t['ticket_result'] == 'yes'
        wins += won
        perf = (t['n_miss'] or 0) == 0 and (t['n_unfin'] or 0) == 0
        perfect += perf
        if perf and isinstance(t['contracts'], (int, float)) and isinstance(t['stake'], (int, float)) and t['stake']:
            mults.append(t['contracts']/t['stake'])
        legs_pt.append(t['n_legs'])
    daily.append(dict(slate=d, tickets=len(ts), tickets_won=wins, ticket_win=round(wins/len(ts), 3) if ts else None,
        tickets_legperfect=perfect, stake=round(st, 2), pnl=round(pnl, 2), roi=round(pnl/st, 3) if st else None,
        realized_mult_perfect=round(float(np.mean(mults)), 2) if mults else None,
        legs_per_ticket=round(float(np.mean(legs_pt)), 1) if legs_pt else None,
        ticketlegs=summarize(ls), unique=summarize(u),
        unique_bot=summarize([l for l in u if not l['manual']])))
json.dump(daily, open(OUT/'daily_series.json', 'w'), indent=1, default=str)

# ---------- batches (placement clusters, gap > 45 min) ----------
tk_time = {t['ticker']: t['placed_at'] for t in T}
def parse(s):
    try: return dt.datetime.fromisoformat(str(s))
    except Exception: return None
batches = []
for d in slates:
    ts = sorted([t for t in T if t['slate'] == d and parse(t['placed_at'])], key=lambda t: parse(t['placed_at']))
    cur = []
    groups = []
    for t in ts:
        if cur and (parse(t['placed_at']) - parse(cur[-1]['placed_at'])).total_seconds() > 45*60:
            groups.append(cur); cur = []
        cur.append(t)
    if cur: groups.append(cur)
    for g in groups:
        ids = set(t['ticker'] for t in g)
        ls = [l for l in G if l['combo'] in ids]
        u = uniq(ls)
        s = summarize(u)
        batches.append(dict(slate=d, start=str(g[0]['placed_at'])[:16], tickets=len(g), tags=[str(t['tag'])[:26] for t in g],
            won=sum(t['ticket_result'] == 'yes' for t in g), legs_per_ticket=round(float(np.mean([t['n_legs'] for t in g])), 1),
            manual_share=round(sum(1 for t in g if t['tag'] and any(x in str(t['tag']).lower() for x in ('blaine','untracked','rinser')))/len(g), 2),
            unique=s))
json.dump(batches, open(OUT/'batch_series.json', 'w'), indent=1, default=str)

for r in daily:
    if r['slate'] < '2026-12-10': continue
    u = r['unique']; tl = r['ticketlegs']
    print(r['slate'], 'tix', r['tickets'], 'won', r['tickets_won'], 'perfect', r['tickets_legperfect'], 'roi', r['roi'], 'pnl', r['pnl'], 'lpt', r['legs_per_ticket'],
          '| uniq', u['n'], u['hit'], u['ci'], 'ge85', u['ge85_n'], u['ge85_hit'], 'pred', u['pred'], 'ask', u['ask'], 'gapA', u['gap_ask'],
          'real', u['real_share'], 'mkt', u['mkt_share'], 'none', u['none_share'], 'NO', u['no_share'], '| tl', tl['n'], tl['hit'])
