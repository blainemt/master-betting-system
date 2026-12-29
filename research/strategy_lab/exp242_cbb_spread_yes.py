#!/usr/bin/env python3
"""Exp 242 (Scout #248): CBB spread YES at mid .90-.99. Spec exp242_SPEC_cbb_spread_yes.md (hash in exp242_SHA256.txt).
PAPER, read-only: tracker log/results, recorder parquet, games.parquet; public GETs for settlement only. Writes only exp242_cbb_spread_yes_results.* and exp242_forward/.
  python3 exp242_cbb_spread_yes.py source_check | backtest | exact | freeze --date D | score"""
import os, sys, json, math, hashlib, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
L, M, F = X.L, X.M, X.F
ROOT = os.path.abspath(os.path.join(H, '..', '..')); TRK = os.path.join(ROOT, 'research', 'forward_tracker'); PQ = os.path.join(ROOT, 'research', 'ncaab', 'capture', 'settled_last_pretip.parquet'); GAMES = os.path.join(ROOT, 'data', 'cbb', 'games.parquet')
FWD = os.path.join(H, 'exp242_forward'); FROZEN = os.path.join(FWD, 'frozen.jsonl'); HOLD0 = '2026-12-10'; LO, HI = 0.90, 0.99; OUT = os.path.join(H, 'exp242_cbb_spread_yes_results.json')
def canon(o): return json.dumps(o, sort_keys=True, separators=(',', ':'), default=float)
def jload(): return json.load(open(OUT)) if os.path.exists(OUT) else {}
def jsave(o): json.dump(o, open(OUT, 'w'), indent=1, default=float)
def tkres():
    res = {}
    for l in open(os.path.join(TRK, 'results.jsonl')):
        try: r = json.loads(l)
        except Exception: continue
        if r.get('status') in ('finalized', 'settled') and r.get('result') in ('yes', 'no'): res[r['ticker']] = (r['result'], (r.get('settled') or '')[:10])
    return res
def scout_rows(res=None, need_result=True):
    """exact scout #248 definition: ncaab, no player, market spread, side yes, last row per (ticker, side) with 0<lead<=6h, mid in [.90,.99)"""
    res = tkres() if res is None else res; last = {}
    for l in open(os.path.join(TRK, 'log.jsonl')):
        try: r = json.loads(l)
        except Exception: continue
        if r.get('sport') != 'ncaab' or r.get('player') or r.get('market') != 'spread' or r.get('side') != 'yes': continue
        tk = r.get('ticker'); a, b = r.get('ask'), r.get('bid')
        if a is None or b is None or not r.get('tip') or not r.get('logged_at'): continue
        if need_result and tk not in res: continue
        lead = (X.ep(r['tip']) - X.ep(r['logged_at'])) / 3600.0
        if lead <= 0 or lead > 6: continue
        k = (tk, 'yes')
        if k not in last or lead < last[k][0]: last[k] = (lead, r)
    return last
def source_check():
    import pandas as pd
    o = dict(checked=[]); 
    for p in (PQ, GAMES, os.path.join(TRK, 'log.jsonl'), os.path.join(TRK, 'results.jsonl'), os.path.join(ROOT, 'research', 'ncaab', 'capture', 'quotes.jsonl'), os.path.join(ROOT, 'research', 'college_pregame_2026-11-28', 'kalshi_pregame_prices.parquet')):
        o['checked'].append(dict(path=os.path.relpath(p, ROOT), exists=os.path.exists(p), bytes=os.path.getsize(p) if os.path.exists(p) else None))
    s = pd.read_parquet(PQ); o['recorder_parquet'] = dict(rows=len(s), observed_min=str(s.observed_at.min()), observed_max=str(s.observed_at.max()), series=s.series.value_counts().to_dict(), spread_rows=int((s.series == 'KXNCAAMBSPREAD').sum()))
    first = None
    for l in open(os.path.join(TRK, 'log.jsonl')):
        try: r = json.loads(l)
        except Exception: continue
        if r.get('sport') == 'ncaab': first = r.get('logged_at'); break
    o['tracker_first_ncaab_row_logged_at'] = first; o['conclusion'] = 'earlier independent CBB near-tip Kalshi quotes: only recorder parquet Dec 1-2 games (see backtest); no earlier source on disk'
    r = jload(); r['source_check'] = o; jsave(r); print(json.dumps(o, indent=1))
def bt_cell(lab, v, gm):
    X0 = X; m, ci = X0.boot_mean(v, gm); return dict(label=lab, n=len(v), mean_pp=X0.pp(m), CI95_game_pp=[X0.pp(ci[0]), X0.pp(ci[1])])
def backtest():
    import pandas as pd
    s = pd.read_parquet(PQ); g = pd.read_parquet(GAMES)[['game_id', 'start_utc']]; s = s[s.series == 'KXNCAAMBSPREAD'].copy(); n_all = len(s)
    s = s.merge(g, on='game_id', how='left'); n_nostart = int(s.start_utc.isna().sum()); s = s[s.start_utc.notna()].copy()
    s['lead'] = (pd.to_datetime(s.start_utc, utc=True) - pd.to_datetime(s.observed_at, utc=True)).dt.total_seconds() / 3600
    s = s[(s.lead > 0) & (s.lead <= 6)].copy(); s['mid'] = (s.ya + s.yb) / 2; n_near = len(s); w = s[(s.mid >= LO - 1e-9) & (s.mid < HI - 1e-9) & (s.yb > 0)].copy()
    w['legdate'] = [L.tkdate(t) for t in w.ticker]; w['game'] = w.game_id.astype(str); w['y'] = w.outcome.astype(float); w['d'] = w.y - w.mid
    gm = w.groupby('game').agg(n=('y', 'size'), misses=('y', lambda x: int((x == 0).sum()))); gl = gm[gm.misses > 0]
    ds = sorted(w.legdate.unique()); o = dict(spread_rows=n_all, rows_without_start=n_nostart, rows_near_tip_le6h=n_near, legs=len(w), games=int(w.game.nunique()), date_min=ds[0] if ds else None, date_max=ds[-1] if ds else None, n_days=len(ds), flag='TOO SHORT (n_days<14)' if len(ds) < 14 else 'ok',
                                             hit=round(float(w.y.mean()), 4), mid=round(float(w.mid.mean()), 4), leg_misses=int((w.y == 0).sum()), games_with_any_miss=int(len(gl)))
    o['leg_level_hit_minus_mid'] = bt_cell('leg-level hit-mid (pp), game-clustered', list(w.d), list(w.game))
    pg = w.groupby('game').agg(d=('d', 'mean')); o['game_level_hit_minus_mid'] = bt_cell('game-level hit-mid (pp), equal weight per game', list(pg.d), list(pg.index))
    r = jload(); r['backtest'] = o; r['m_cells_backtest'] = 2; jsave(r); print(json.dumps(o, indent=1))
def prod(x): return float(np.prod(list(x)))
def exact():
    res = tkres(); last = scout_rows(res); legs = []
    for (tk, side), (lead, r) in last.items():
        mid = (r['ask'] + r['bid']) / 2
        if LO - 1e-9 <= mid < HI - 1e-9: legs.append(dict(ticker=tk, game=str(r.get('game_id') or r.get('event')), mid=mid, y=1 if res[tk][0] == 'yes' else 0, d=res[tk][1]))
    byg = collections.defaultdict(list)
    for x in legs: byg[x['game']].append(x['mid'])
    ds = sorted({x['d'] for x in legs}); o = dict(legs=len(legs), games=len(byg), hits=sum(x['y'] for x in legs), settled_date_min=ds[0], settled_date_max=ds[-1], n_days=len(ds), mid_mean=round(float(np.mean([x['mid'] for x in legs])), 4), games_with_any_miss=len({x['game'] for x in legs if x['y'] == 0}))
    ind = {g: prod(v) for g, v in byg.items()}; nest = {g: min(v) for g, v in byg.items()}
    for nm, d in (('independent_legs_lower_bound', ind), ('nested_yes_legs_upper_bound', nest)):
        o[nm] = dict(P_zero_game_misses=prod(d.values()), log10=round(sum(math.log10(v) for v in d.values()), 3), expected_game_misses=round(sum(1 - v for v in d.values()), 3), one_in=round(1 / prod(d.values()), 1))
    o['caveat'] = 'mid is not a fair probability; quotes are the market probability incl. spread, so this is how surprising 90/90 is under the market itself'
    r = jload(); r['exact'] = o; r['m_cells_exact'] = 1; jsave(r); print(json.dumps(o, indent=1))
def latest():
    d = {}
    if os.path.exists(FROZEN):
        for l in open(FROZEN):
            if l.strip(): j = json.loads(l); d[(j['ticker'], j['side'])] = j
    return d
def freeze(date):
    os.makedirs(FWD, exist_ok=True); now = datetime.datetime.now(F.PT); nowe = now.timestamp(); nt = scout_rows(need_result=False); done = latest(); new = []
    for k in sorted(nt):
        lead, r = nt[k]
        if L.tkdate(k[0]) != date or X.ep(r['tip']) <= nowe: continue
        a, b = float(r['ask']), float(r['bid'])
        if not (0 < b < a): continue
        mid = (a + b) / 2; inb = bool(LO - 1e-9 <= mid < HI - 1e-9); prev = done.get(k)
        if prev is None and not inb: continue
        if prev is not None and prev['late_logged'] == r['logged_at']: continue
        ent = dict(ticker=k[0], side='yes', game=str(r.get('game_id') or r.get('event')), legdate=date, tip=r['tip'], late_logged=r['logged_at'], lead_h=round(lead, 3), ask=a, bid=b, mid=round(mid, 4), in_band=inb, threshold=r.get('threshold'), frozen_at=now.isoformat(timespec='seconds'), revision=0 if prev is None else prev['revision'] + 1)
        ent['entry_sha256'] = hashlib.sha256(canon(ent).encode()).hexdigest(); new.append(ent)
    with open(FROZEN, 'a') as fh:
        for e in new: fh.write(json.dumps(e, default=float) + '\n')
    row = dict(ts=F.now_pt(), cmd='freeze', date=date, n_new=len(new), n_new_in_band=sum(e['in_band'] for e in new), n_ledger_total=len(latest()), n_ledger_in_band=sum(1 for e in latest().values() if e['in_band']), ledger_sha256=hashlib.sha256(open(FROZEN, 'rb').read()).hexdigest() if os.path.exists(FROZEN) else None)
    open(os.path.join(FWD, 'freeze_log.jsonl'), 'a').write(json.dumps(row) + '\n'); print(json.dumps(row, indent=1))
def score():
    os.makedirs(FWD, exist_ok=True); now = datetime.datetime.now(F.PT).timestamp(); A = [r for r in latest().values() if r['in_band'] and r['legdate'] >= HOLD0 and X.ep(r['tip']) < now]
    res, cp = F.results(); n = F.settle_public(sorted({r['ticker'] for r in A}), res, cp, max_get=50000); S = []
    for r in A:
        if r['ticker'] in res: S.append(dict(r, y=1.0 if res[r['ticker']] == 'yes' else 0.0))
    byg = collections.defaultdict(list)
    for x in S: byg[x['game']].append(x)
    ds = sorted({x['legdate'] for x in S}); row = dict(ts=F.now_pt(), cmd='score', n_ledger=len(latest()), n_in_band_holdout_past_tip=len(A), n_legs_settled=len(S), n_games_settled=len(byg), date_min=ds[0] if ds else None, date_max=ds[-1] if ds else None, n_days=len(ds), flag='TOO SHORT (n_days<14)' if len(ds) < 14 else 'ok', public_GET_needed=n)
    row['game_level_misses'] = sum(1 for v in byg.values() if any(x['y'] == 0 for x in v)); trig = len(byg) >= 120 and len(ds) >= 10; lf = os.path.join(FWD, 'LOOK.json')
    if byg:
        gd = [float(np.mean([x['y'] - x['mid'] for x in v])) for v in byg.values()]; row['game_level_hit_minus_mid_pp_descriptive'] = X.pp(np.mean(gd)); row['leg_hit'] = round(float(np.mean([x['y'] for x in S])), 4); row['mid'] = round(float(np.mean([x['mid'] for x in S])), 4)
        row['expected_game_misses_indep_upper'] = round(sum(1 - prod([x['mid'] for x in v]) for v in byg.values()), 2); row['expected_game_misses_nested_lower'] = round(sum(1 - min(x['mid'] for x in v) for v in byg.values()), 2)
    if os.path.exists(lf): row['look'] = 'REFUSED: one-shot look already taken (LOOK.json)'; row['LOOK_on_file'] = json.load(open(lf))
    elif not trig: row['look'] = f'REFUSED: kill-rule look needs >= 120 settled holdout games and >= 10 dates; have {len(byg)} games, {len(ds)} dates. Counts only.'; row.pop('game_level_hit_minus_mid_pp_descriptive', None)
    else:
        m, ci = X.boot_mean(gd, list(byg.keys())); look = dict(games=len(byg), mean_pp=X.pp(m), CI95_game_pp=[X.pp(ci[0]), X.pp(ci[1])], KILL=bool(m <= 0), verdict='KILLED (game-level hit-mid <= 0)' if m <= 0 else 'SURVIVES (not killed)', counted_cell=1); json.dump(look, open(lf, 'w'), indent=1); row['look'] = look
    open(os.path.join(FWD, 'score_log.jsonl'), 'a').write(json.dumps(row) + '\n'); print(json.dumps(row, indent=1))
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    if c == 'freeze': freeze(sys.argv[sys.argv.index('--date') + 1])
    else: {'source_check': source_check, 'backtest': backtest, 'exact': exact, 'score': score}.get(c, lambda: print(__doc__))()
