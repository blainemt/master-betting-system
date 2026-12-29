#!/usr/bin/env python3
"""NS-5: rate/floor screen study for low-threshold NBA 2+ AST and 1+/2+ 3PT YES legs (paper only).

No DB access, no network, read-only inputs:
  forward_logger/replay_lowalt/<date>/graded_ladder.jsonl   archived Dec 3-13 market legs (DEV)
  forward_logger/logs/<date>/graded_ladder.jsonl            forward Dec 17, 18, 21, 22 pre-tip legs (TEST)
  floor_screen/box_attempts.jsonl                           ESPN box scores with attempts (built by build_box_attempts.py)
All screen features are strictly lagged: only the player's games on dates < the leg's slate date.
Outputs: floor_screen/results.json, floor_screen/legs_features.jsonl
"""
import json, math, glob, random, statistics as S, collections
from pathlib import Path

ROOT = Path('/workspace/master-betting/research/nba_specialist')
FL = ROOT / 'forward_logger'
HERE = ROOT / 'floor_screen'
FEE = lambda a: 0.07 * a * (1 - a)

# ---------------- box history ----------------
games = [json.loads(l) for l in open(HERE / 'box_attempts.jsonl')]
games.sort(key=lambda g: g['tip'])
hist = collections.defaultdict(list)   # pid -> list of (date, row)
hist_name = collections.defaultdict(list)
for g in games:
    for p in g['players']:
        row = dict(p, date=g['date'], eid=g['eid'])
        hist[p['pid']].append(row)
        hist_name[p['name']].append(row)

def prior(pid, name, date):
    rows = hist.get(str(pid)) if pid else None
    if not rows:
        rows = hist_name.get(name, [])
    # strictly earlier DATE (same-day games excluded too, conservative)
    return [r for r in rows if r['date'] < date]

def pct(xs, q):
    xs = sorted(xs)
    if not xs: return None
    i = (len(xs) - 1) * q
    lo = math.floor(i); hi = math.ceil(i)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)

def feats(rows, market, thr):
    n = len(rows)
    f = dict(n_prior=n)
    if n == 0: return f
    stat = 'AST' if market == 'player_assists' else 'TPM'
    vals = [r[stat] or 0 for r in rows]
    l15 = rows[-15:]; l10 = rows[-10:]
    f['miss_season'] = sum(v < thr for v in vals) / n
    f['miss_l15'] = sum((r[stat] or 0) < thr for r in l15) / len(l15)
    f['miss_l10'] = sum((r[stat] or 0) < thr for r in l10) / len(l10)
    f['mean_min'] = S.mean(r['min'] for r in rows)
    f['mean_min_l15'] = S.mean(r['min'] for r in l15)
    f['mean_ast'] = S.mean(r['AST'] or 0 for r in rows)
    f['mean_ast_l15'] = S.mean(r['AST'] or 0 for r in l15)
    f['ast_per_min'] = sum(r['AST'] or 0 for r in rows) / max(1e-9, sum(r['min'] for r in rows))
    f['p10_ast_l15'] = pct([r['AST'] or 0 for r in l15], 0.10)
    tpa = [r['TPA'] for r in rows if r['TPA'] is not None]
    tpa15 = [r['TPA'] for r in l15 if r['TPA'] is not None]
    f['mean_3pa'] = S.mean(tpa) if tpa else None
    f['mean_3pa_l15'] = S.mean(tpa15) if tpa15 else None
    f['p10_3pa_l15'] = pct(tpa15, 0.10) if tpa15 else None
    f['share_3pa_ge_thr_l15'] = (sum(x >= thr for x in tpa15) / len(tpa15)) if tpa15 else None
    tpm = [r['TPM'] or 0 for r in rows]
    f['mean_3pm'] = S.mean(tpm)
    f['mean_stat'] = S.mean(vals)
    return f

# ---------------- legs ----------------
def load(files, src):
    out = []
    for f in files:
        date = f.split('/')[-2]
        for l in open(f):
            r = json.loads(l)
            r['_src'] = src; r['_date'] = r.get('date') or date
            out.append(r)
    return out

replay = load(sorted(glob.glob(str(FL / 'replay_lowalt/*/graded_ladder.jsonl'))), 'replay')
fwd = load(sorted(glob.glob(str(FL / 'logs/2026-12-1[7-9]/graded_ladder.jsonl')) + glob.glob(str(FL / 'logs/2026-12-2*/graded_ladder.jsonl'))), 'forward')
allrows = replay + fwd

def is_target(r):
    return r.get('side') == 'yes' and ((r['market'] == 'player_assists' and r['threshold'] in (1, 2)) or (r['market'] == 'player_threes' and r['threshold'] in (1, 2)))

legs = []
seen = set()
for r in allrows:
    if not is_target(r): continue
    if r.get('hit') is None: continue           # DNP / ungraded / not final
    key = (r['_src'], r['ticker'], r['side'])
    if key in seen: continue
    seen.add(key)
    pid = r.get('athlete_id')
    pr = prior(pid, r['player'], r['_date'])
    f = feats(pr, r['market'], r['threshold'])
    leg = dict(src=r['_src'], date=r['_date'], event_id=r['event_id'], ticker=r['ticker'], player=r['player'], market=r['market'],
               thr=r['threshold'], ask=r.get('ask'), cal_p=r.get('cal_p'), raw_p=r.get('raw_model_p'), hit=r['hit'],
               logged_hist_n=r.get('hist_n'), logged_hist_miss=r.get('hist_miss_rate'), proj_min=r.get('proj_min'), **f)
    legs.append(leg)

# sanity: recomputed hist miss vs logged hist_miss_rate
cmp_n = 0; cmp_close = 0
for L in legs:
    if L['logged_hist_miss'] is not None and L.get('miss_season') is not None and L['n_prior'] >= 3:
        cmp_n += 1
        cmp_close += abs(L['logged_hist_miss'] - L['miss_season']) <= 0.051

# ---------------- screens ----------------
MIN_N = 5
def ok_n(L): return L['n_prior'] >= MIN_N
SCREENS = {
  'S0_all': lambda L: True,
  'A1_miss_season_le10': lambda L: ok_n(L) and L['miss_season'] <= 0.10,
  'A2_miss_season_le15': lambda L: ok_n(L) and L['miss_season'] <= 0.15,
  'A3_miss_l15_le10': lambda L: ok_n(L) and L['miss_l15'] <= 0.10,
  'A4_miss_l15_le15': lambda L: ok_n(L) and L['miss_l15'] <= 0.15,
  'B1_3PT_mean3pa_l15_ge4 | AST_mean_ast_l15_ge3': lambda L: ok_n(L) and ((L['market'] == 'player_threes' and (L.get('mean_3pa_l15') or 0) >= 4) or (L['market'] == 'player_assists' and L['mean_ast_l15'] >= 3)),
  'B2_3PT_mean3pa_l15_ge5 | AST_mean_ast_l15_ge4': lambda L: ok_n(L) and ((L['market'] == 'player_threes' and (L.get('mean_3pa_l15') or 0) >= 5) or (L['market'] == 'player_assists' and L['mean_ast_l15'] >= 4)),
  'B3_3PT_p10_3pa_l15_ge2 | AST_p10_ast_l15_ge1': lambda L: ok_n(L) and ((L['market'] == 'player_threes' and (L.get('p10_3pa_l15') or 0) >= 2) or (L['market'] == 'player_assists' and (L.get('p10_ast_l15') or 0) >= 1)),
  'B4_min_l15_ge28_and_B1': lambda L: ok_n(L) and L['mean_min_l15'] >= 28 and SCREENS['B1_3PT_mean3pa_l15_ge4 | AST_mean_ast_l15_ge3'](L),
  'C1_not_below_ask': lambda L: L['cal_p'] is not None and L['ask'] is not None and L['cal_p'] >= L['ask'],
  'C2_not_below_ask_and_A2': lambda L: SCREENS['C1_not_below_ask'](L) and SCREENS['A2_miss_season_le15'](L),
  'C3_not_below_ask_and_B1': lambda L: SCREENS['C1_not_below_ask'](L) and SCREENS['B1_3PT_mean3pa_l15_ge4 | AST_mean_ast_l15_ge3'](L),
  'C4_A2_and_B1': lambda L: SCREENS['A2_miss_season_le15'](L) and SCREENS['B1_3PT_mean3pa_l15_ge4 | AST_mean_ast_l15_ge3'](L),
  'X_existing_drop_miss15 (keep if not flagged)': lambda L: not (L['ask'] is not None and L['ask'] >= 0.85 and (L['logged_hist_n'] or 0) >= 5 and (L['logged_hist_miss'] or 0) >= 0.15),
}

def summ(ls):
    n = len(ls)
    if n == 0: return dict(n=0)
    hit = sum(L['hit'] for L in ls) / n
    priced = [L for L in ls if L['ask'] is not None and 0 < L['ask'] < 1]
    ask = S.mean(L['ask'] for L in priced) if priced else None
    pnl = sum(((1 - L['ask']) if L['hit'] else -L['ask']) - FEE(L['ask']) for L in priced)
    cal = [L for L in ls if L['cal_p'] is not None]
    brier_cal = S.mean((L['cal_p'] - L['hit']) ** 2 for L in cal) if cal else None
    brier_ask = S.mean((L['ask'] - L['hit']) ** 2 for L in priced) if priced else None
    mean_cal = S.mean(L['cal_p'] for L in cal) if cal else None
    return dict(n=n, games=len({L['event_id'] for L in ls}), hits=sum(L['hit'] for L in ls), hit=round(hit, 4),
                ask=None if ask is None else round(ask, 4), hit_minus_ask=None if ask is None else round(hit - ask, 4),
                pnl_per_contract_after_fee=None if not priced else round(pnl / len(priced), 4),
                mean_cal=None if mean_cal is None else round(mean_cal, 4),
                brier_cal=None if brier_cal is None else round(brier_cal, 4), brier_ask=None if brier_ask is None else round(brier_ask, 4))

def boot_diff(kept, dropped, B=2000, seed=20261222):
    """game-clustered bootstrap CI of hit(kept) - hit(dropped)"""
    if not kept or not dropped: return None
    rng = random.Random(seed)
    gs = sorted({L['event_id'] for L in kept + dropped})
    kg = collections.defaultdict(list); dg = collections.defaultdict(list)
    for L in kept: kg[L['event_id']].append(L['hit'])
    for L in dropped: dg[L['event_id']].append(L['hit'])
    diffs = []
    for _ in range(B):
        samp = [rng.choice(gs) for _ in gs]
        k = [h for g in samp for h in kg.get(g, [])]; d = [h for g in samp for h in dg.get(g, [])]
        if k and d: diffs.append(sum(k) / len(k) - sum(d) / len(d))
    diffs.sort()
    return [round(diffs[int(0.025 * len(diffs))], 4), round(diffs[int(0.975 * len(diffs))], 4)]

POP = {
  'all_prices': lambda L: True,
  'ask_80_95': lambda L: L['ask'] is not None and 0.80 <= L['ask'] <= 0.95,
  'ask_ge_85': lambda L: L['ask'] is not None and L['ask'] >= 0.85,
}
SPLIT = {'dev_replay_dec03_13': lambda L: L['src'] == 'replay', 'test_forward_dec17_22': lambda L: L['src'] == 'forward', 'pooled': lambda L: True}
MK = {'AST2': lambda L: L['market'] == 'player_assists' and L['thr'] == 2,
      '3PT1': lambda L: L['market'] == 'player_threes' and L['thr'] == 1,
      '3PT2': lambda L: L['market'] == 'player_threes' and L['thr'] == 2,
      'ALL': lambda L: True}

res = dict(counts={}, screens={}, calibration={}, dispersion={}, dec21={}, checks=dict(hist_miss_compare_n=cmp_n, hist_miss_within_5pts=cmp_close))
res['counts']['legs_total'] = len(legs)
res['counts']['by_src_market'] = {f'{s}|{m}': sum(1 for L in legs if L['src'] == s and MK[m](L)) for s in ('replay', 'forward') for m in ('AST2', '3PT1', '3PT2')}
res['counts']['ast1_legs'] = sum(1 for L in legs if L['market'] == 'player_assists' and L['thr'] == 1)
res['counts']['dates_forward'] = sorted({L['date'] for L in legs if L['src'] == 'forward'})
res['counts']['dates_replay'] = sorted({L['date'] for L in legs if L['src'] == 'replay'})

for sp, sf in SPLIT.items():
    for pop, pf in POP.items():
        for mk, mf in MK.items():
            base = [L for L in legs if sf(L) and pf(L) and mf(L)]
            for sn, fn in SCREENS.items():
                kept = [L for L in base if fn(L)]; dropped = [L for L in base if not fn(L)]
                res['screens'][f'{sp}|{pop}|{mk}|{sn}'] = dict(kept=summ(kept), dropped=summ(dropped),
                    kept_minus_dropped_hit_ci=boot_diff(kept, dropped) if sp != 'pooled' or True else None)

# ---------------- calibration by market family (model overrating check) ----------------
def fam(r):
    m, t, s = r['market'], r['threshold'], r['side']
    if s != 'yes': return None
    if m == 'player_assists' and t <= 2: return 'AST<=2 YES'
    if m == 'player_threes' and t <= 2: return '3PT<=2 YES'
    if m == 'player_points' and t <= 10: return 'PTS<=10 YES'
    if m == 'player_rebounds' and t <= 4: return 'REB<=4 YES'
    if m == 'player_assists': return 'AST>=4 YES'
    if m == 'player_threes': return '3PT>=3 YES'
    if m == 'player_points': return 'PTS>=15 YES'
    if m == 'player_rebounds': return 'REB>=6 YES'
    return None

for sp, srcs in (('dev_replay_dec03_13', ('replay',)), ('test_forward_dec17_22', ('forward',)), ('pooled', ('replay', 'forward'))):
    for band, lo, hi in (('ask>=0.80', 0.80, 1.01), ('ask_0.80_0.95', 0.80, 0.95), ('all_asks', 0.0, 1.01)):
        grp = collections.defaultdict(list)
        seen2 = set()
        for r in allrows:
            if r['_src'] not in srcs or r.get('hit') is None: continue
            k = (r['_src'], r['ticker'], r['side'])
            if k in seen2: continue
            seen2.add(k)
            f = fam(r)
            if f is None or r.get('ask') is None or not (lo <= r['ask'] < hi): continue
            grp[f].append(r)
        for f, ls in sorted(grp.items()):
            n = len(ls); hit = sum(x['hit'] for x in ls) / n
            cal = [x for x in ls if x.get('cal_p') is not None]
            res['calibration'][f'{sp}|{band}|{f}'] = dict(n=n, games=len({x['event_id'] for x in ls}), hit=round(hit, 4),
                ask=round(S.mean(x['ask'] for x in ls), 4),
                mean_cal=round(S.mean(x['cal_p'] for x in cal), 4) if cal else None,
                mean_raw=round(S.mean(x['raw_model_p'] for x in ls if x.get('raw_model_p') is not None), 4),
                cal_minus_hit=round(S.mean(x['cal_p'] for x in cal) - sum(x['hit'] for x in cal) / len(cal), 4) if cal else None,
                brier_cal=round(S.mean((x['cal_p'] - x['hit']) ** 2 for x in cal), 4) if cal else None,
                brier_ask=round(S.mean((x['ask'] - x['hit']) ** 2 for x in ls), 4))

# ---------------- discrete count dispersion / zero inflation (box scores, all player-games) ----------------
def disp(stat, thr, min_minutes=10):
    rows = [p for g in games for p in g['players'] if p['min'] >= min_minutes and p[stat] is not None]
    out = {}
    # bucket by player's own season mean (in-sample descriptive only)
    byp = collections.defaultdict(list)
    for p in rows: byp[p['pid']].append(p[stat])
    buckets = collections.defaultdict(list)
    for pid, vals in byp.items():
        if len(vals) < 8: continue
        mu = S.mean(vals)
        b = 'mu<1.5' if mu < 1.5 else 'mu1.5-3' if mu < 3 else 'mu3-5' if mu < 5 else 'mu>=5'
        buckets[b].extend(vals)
    for b, vals in sorted(buckets.items()):
        mu = S.mean(vals); var = S.variance(vals)
        z = sum(v == 0 for v in vals) / len(vals)
        pois0 = math.exp(-mu)
        # NegBin with method-of-moments size
        if var > mu:
            k = mu * mu / (var - mu); nb0 = (k / (k + mu)) ** k
        else:
            nb0 = pois0
        out[b] = dict(n=len(vals), mean=round(mu, 3), var=round(var, 3), var_over_mean=round(var / mu, 3),
                      p_below_thr=round(sum(v < thr for v in vals) / len(vals), 4), zero_rate=round(z, 4),
                      poisson_zero=round(pois0, 4), negbin_zero=round(nb0, 4))
    allv = [v for vals in buckets.values() for v in vals]
    mu = S.mean(allv); var = S.variance(allv)
    out['all'] = dict(n=len(allv), mean=round(mu, 3), var=round(var, 3), var_over_mean=round(var / mu, 3), zero_rate=round(sum(v == 0 for v in allv) / len(allv), 4), poisson_zero=round(math.exp(-mu), 4))
    return out

res['dispersion']['AST (min>=10, players with >=8 games, bucketed by own season mean)'] = disp('AST', 2)
res['dispersion']['3PM (min>=10, players with >=8 games, bucketed by own season mean)'] = disp('TPM', 1)
res['dispersion']['PTS (min>=10)'] = disp('PTS', 10)
res['dispersion']['REB (min>=10)'] = disp('REB', 4)

# zero-rate vs attempts: 3PM=0 share by lagged? descriptive by attempts in same game (structural)
z3 = collections.defaultdict(lambda: [0, 0])
for g in games:
    for p in g['players']:
        if p['TPA'] is None or p['min'] < 10: continue
        b = min(p['TPA'], 8)
        z3[b][0] += 1; z3[b][1] += (p['TPM'] == 0)
res['dispersion']['3PM zero share by same-game 3PA (descriptive, min>=10)'] = {('8+' if k == 8 else str(k)): dict(n=v[0], zero=round(v[1] / v[0], 4)) for k, v in sorted(z3.items())}

# ---------------- Dec 21 autopsy legs ----------------
DEC21 = [('Brandon Ingram', 'player_assists', 2), ('Jaden McDaniels', 'player_assists', 2), ('Austin Reaves', 'player_threes', 1),
         ('Ayo Dosunmu', 'player_assists', 2), ('Deni Avdija', 'player_threes', 1)]
for name, m, t in DEC21:
    L = [x for x in legs if x['date'] == '2026-12-21' and x['player'] == name and x['market'] == m and x['thr'] == t]
    if not L:
        res['dec21'][name] = 'leg not found in graded forward ladder'; continue
    x = L[0]
    res['dec21'][name] = dict({k: (round(v, 4) if isinstance(v, float) else v) for k, v in x.items()},
                              screens={sn: bool(fn(x)) for sn, fn in SCREENS.items()})

with open(HERE / 'legs_features.jsonl', 'w') as fh:
    for L in legs: fh.write(json.dumps(L) + '\n')
json.dump(res, open(HERE / 'results.json', 'w'), indent=1)
print(json.dumps(res['counts']), json.dumps(res['checks']))
print(json.dumps(res['dec21'], indent=0)[:6000])
