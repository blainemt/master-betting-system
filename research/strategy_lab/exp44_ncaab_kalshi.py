#!/usr/bin/env python3
"""STATUS (2026-11-30 ~20:57 PT): NOT RUN TO COMPLETION, NO OUTCOMES COMPUTED. Stopped mid-fetch under the scope split. The NCAAB
track belongs to Model Researcher (research/cbb_track_2026-11-30/), so this overlaps MR; it is kept only as a descriptive design note.
Fetch reached the market lists (GAME 2,710 / SPREAD 18,701 / TOTAL 23,829 settled; 1,358 Nov events, 1,128 matched to ESPN) before stopping.

Exp 44: NCAAB (men's college basketball) vs REAL Kalshi asks, 2026-27 season only. PAPER / READ-ONLY.

Network: unauthenticated public Kalshi GETs only (settled market lists + hourly candlesticks), paced, 429 backoff.
Local reads (read-only): data/cbb/games.parquet (ESPN schedule: start_utc, abbrs, names, conference ids, neutral),
research/college_pregame_2026-11-28/cbb_2026_27_replay_forecasts.parquet (existing frozen-spec model replay; for part M).
Nothing in data/cbb or the production CBB path is written. Cache: research/strategy_lab/exp44_cache/ (not committed).

PREREG (written before any outcome below was computed; ONE look):
 Universe: settled+finalized KXNCAAMBGAME, KXNCAAMBSPREAD, KXNCAAMBTOTAL markets whose event-ticker date is 2026-11-01..2026-11-30
   (2026-27 season = the only holdout; nothing is fit).
 Game match: event suffix == away_abbr+home_abbr (or reversed) of an ESPN game (games.parquet, season 2027) whose ET game_day is within
   +-1 day of the ticker date (closest wins); fallback: the two KXNCAAMBGAME yes_sub_titles == {home_name, away_name} on that date.
   Spread/total events reuse the game event's match via the shared suffix. Unmatched events are excluded and counted.
 Snapshot: S = ESPN start. T = S - 2h. Use the hourly candle with the largest end <= T, required to end in [T-60min, T]; market
   open_time < T. Valid quote: 0 < yes_bid <= yes_ask < 1. YES ask a = yes_ask; NO ask a = 1 - yes_bid.
 y = settlement value (fair-price cancellations kept; binary-only reported too). Fee = 0.07*a*(1-a). r = (y - a - fee)*100 pts.
 Rows: GAME -> YES side of each team market only (a NO on one team ~ the YES on the other; avoids double counting).
       SPREAD/TOTAL -> both YES and NO sides. Keep sides with 0.03 <= a <= 0.97.
 Tests (all game-clustered bootstrap, B=2000, seed 44; 95% CI + one-sided 90% LCB = 10th pct; IDEA-56 date_min/max/n_days/n_games each cell):
  (a) FLB: GAME YES by ask band [.03,.20) [.20,.40) [.40,.60) [.60,.80) [.80,.90) [.90,.97].
  (b) Ladders: SPREAD and TOTAL sides by band [.03,.30) [.30,.50) [.50,.70) [.70,.80) [.80,.90) [.90,.97], by series x band and side.
  (c) Early season: GAME YES fav (a>=.5) / dog (a<.5) x period (ET game_day <= 2026-11-16 'early' vs >= 11-17 'later');
      and x side-team prior games this season (2027 games of that team with start < S) <=3 vs >=4. Also SPREAD/TOTAL pooled x period
      (covers queue item 08 'November CBB totals').
  (d) Conference tier: power = ESPN conference ids {2 ACC, 4 Big East, 7 Big Ten, 8 Big 12, 23 SEC}; game class both/one/neither power.
      GAME YES fav/dog x class; SPREAD/TOTAL x class. Scout #73 cell: class 'neither' sides with a >= .80 (GAME YES + SPREAD both sides)
      predicted r < 0, and a <= .20 predicted r > 0.
  (e) Home court: non-neutral GAME YES home-team vs away-team sides and difference (home - away); SPREAD sides where the rung's team
      (ticker tail code; suffix prefix = away, suffix end = home) is home vs away. Travel: NOT testable (no venue coordinates) -> logged.
  Liquidity (descriptive): share of rows whose snapshot-hour candle had volume > 0; ALL split by lifetime market volume >= median.
  Verdict: a cell is "reported positive" only if its 90% LCB > 0 AND n_days >= 14. Many cells -> expect ~10% of null cells to show LCB>0
  by chance; any positive is report-only (no construction change).
 Part M (model vs Kalshi ask): join the existing replay forecasts (game_id) and score P(YES) for every GAME/SPREAD/TOTAL YES contract at the
  same snapshot: model (GAME: p_home_win; SPREAD: gt_probability(+-mean_margin, sd_margin, strike, no ties); TOTAL: gt_probability(mean_total,
  sd_total, strike)) vs YES ask (as a probability) and vs mid, binary results only. Brier and log loss, paired game bootstrap 95% CI.
  The model "beats" the ask in a market type only if BOTH Brier and LL differences (ask - model) have 95% CI > 0. Note: the 2026-27 season
  was already exposed in the Nov 28 replay (ac3e7879f), so this is a re-score at a new snapshot, not a sealed holdout.
"""
import os, sys, json, time, hashlib, datetime as dt, urllib.request, urllib.error
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..')); C = os.path.join(H, 'exp44_cache'); os.makedirs(C, exist_ok=True)
B = 'https://api.elections.kalshi.com/trade-api/v2'
SERIES = ['KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL']
MON = dict(JAN=1, FEB=2, MAR=3, APR=4, MAY=5, JUN=6, JUL=7, AUG=8, SEP=9, OCT=10, NOV=11, DEC=12)
POWER = {2, 4, 7, 8, 23}
D0, D1 = dt.date(2026, 11, 1), dt.date(2026, 11, 30)
def get(u):
    for i in range(8):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0'}), timeout=40))
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(3 * (i + 1)); continue
            if i >= 3: raise
            time.sleep(2 * (i + 1))
        except Exception:
            if i >= 3: raise
            time.sleep(2 * (i + 1))
    raise RuntimeError('429 persisted: ' + u)
def markets(s):
    f = os.path.join(C, f'mk_{s}.json')
    if os.path.exists(f): return json.load(open(f))
    a = int(dt.datetime(2026, 10, 31, tzinfo=dt.timezone.utc).timestamp()); out = []; cur = ''
    while True:
        d = get(f'{B}/markets?series_ticker={s}&status=settled&limit=1000&min_close_ts={a}' + (f'&cursor={cur}' if cur else ''))
        out += [{k: m.get(k) for k in ('ticker', 'event_ticker', 'open_time', 'close_time', 'result', 'settlement_value_dollars', 'status', 'floor_strike',
                                        'strike_type', 'yes_sub_title', 'occurrence_datetime', 'volume_fp', 'open_interest_fp')} for m in d['markets']]
        cur = d.get('cursor'); time.sleep(0.35)
        if not cur or not d['markets']: break
    json.dump(out, open(f, 'w')); return out
def ev_date(ev):
    seg = ev.split('-')[1]; return dt.date(2000 + int(seg[:2]), MON[seg[2:5]], int(seg[5:7])), seg[7:]
def load_games():
    import pandas as pd
    g = pd.read_parquet(os.path.join(R, 'data/cbb/games.parquet')); g = g[g.season == 2027].copy()
    g['gd'] = pd.to_datetime(g.game_day).dt.date
    return g
def match_events(plan, g):
    """plan: suffix-key -> list of markets. returns key -> game row dict"""
    by_day = {}
    for r in g.itertuples(index=False): by_day.setdefault(r.gd, []).append(r)
    names = {}
    for key, lst in plan.items():
        for m in lst:
            if m['event_ticker'].startswith('KXNCAAMBGAME-'): names.setdefault(key, set()).add((m.get('yes_sub_title') or '').strip())
    out = {}
    for key in plan:
        d, suf = ev_date('X-' + key); best = None
        for dd in (d, d - dt.timedelta(days=1), d + dt.timedelta(days=1)):
            for r in by_day.get(dd, []):
                if suf in (f'{r.away_abbr}{r.home_abbr}', f'{r.home_abbr}{r.away_abbr}'): best = r; break
            if best is not None: break
        if best is None and key in names and len(names[key]) == 2:
            for r in by_day.get(d, []):
                if names[key] == {r.home_name, r.away_name}: best = r; break
        if best is not None: out[key] = best._asdict()
    return out
def candles_batch(tickers, a, b):
    f = os.path.join(C, f'cb_{a}_{b}_{hashlib.sha1(",".join(tickers).encode()).hexdigest()[:16]}.json')
    if os.path.exists(f): return json.load(open(f))
    d = get(f'{B}/markets/candlesticks?market_tickers={",".join(tickers)}&start_ts={a}&end_ts={b}&period_interval=60'); time.sleep(0.4)
    out = {m['market_ticker']: [{'ts': c['end_period_ts'], 'bid': (c.get('yes_bid') or {}).get('close_dollars'), 'ask': (c.get('yes_ask') or {}).get('close_dollars'),
                                  'vol': c.get('volume_fp', c.get('volume')), 'oi': c.get('open_interest_fp', c.get('open_interest'))}
                                 for c in m.get('candlesticks', [])] for m in d.get('markets', [])}
    json.dump(out, open(f, 'w')); return out
def plan_all():
    plan = {}
    for s in SERIES:
        ms = markets(s); print(s, len(ms), file=sys.stderr)
        for m in ms:
            try: d, _ = ev_date(m['event_ticker'])
            except Exception: continue
            if D0 <= d <= D1 and m.get('status') == 'finalized': plan.setdefault(m['event_ticker'].split('-')[1], []).append(m)
    return plan
def fetch():
    import pandas as pd
    plan = plan_all(); g = load_games(); mt = match_events(plan, g); snaps = {}
    print('events', len(plan), 'matched', len(mt), file=sys.stderr)
    for n, (key, lst) in enumerate(sorted(plan.items())):
        if key not in mt: continue
        S = pd.Timestamp(mt[key]['start_utc']).to_pydatetime(); T = int((S - dt.timedelta(hours=2)).timestamp()); a = T - 3 * 3600
        tick = sorted(m['ticker'] for m in lst if m.get('open_time') and dt.datetime.fromisoformat(m['open_time'].replace('Z', '+00:00')).timestamp() < T)
        for i in range(0, len(tick), 100):
            for t, cs in candles_batch(tick[i:i + 100], a, T).items():
                cs = [c for c in cs if c['ts'] <= T]
                if cs: snaps[t] = dict(T=T, S=int(S.timestamp()), c=max(cs, key=lambda c: c['ts']))
        if n % 100 == 0: print(n, len(snaps), file=sys.stderr, flush=True)
    json.dump(dict(snaps=snaps, n_events=len(plan), n_matched=len(mt), unmatched=sorted(set(plan) - set(mt))), open(os.path.join(C, 'snapshots.json'), 'w'))
    print('snaps', len(snaps), 'events', len(plan), 'matched', len(mt), file=sys.stderr)
def build_rows():
    import pandas as pd, numpy as np
    sn = json.load(open(os.path.join(C, 'snapshots.json'))); plan = plan_all(); g = load_games(); mt = match_events(plan, g)
    gs = g.sort_values('start_utc'); starts = {}
    for r in gs.itertuples(index=False):
        for tid in (r.home_id, r.away_id): starts.setdefault(int(tid), []).append(pd.Timestamp(r.start_utc))
    mk = {m['ticker']: (s, m) for s in SERIES for m in markets(s)}
    rows = []
    for t, v in sn['snaps'].items():
        s, m = mk[t]; c = v['c']; key = m['event_ticker'].split('-')[1]; G = mt.get(key)
        if G is None or not (v['T'] - 3600 <= c['ts'] <= v['T']) or c['bid'] is None or c['ask'] is None: continue
        bid, ask = float(c['bid']), float(c['ask'])
        if not (0 < bid <= ask < 1): continue
        res = m.get('result'); sv = m.get('settlement_value_dollars'); yv = 1.0 if res == 'yes' else 0.0 if res == 'no' else (float(sv) if sv is not None else None)
        if yv is None: continue
        d, suf = ev_date(m['event_ticker']); tail = t.split('-')[-1]
        code = tail.rstrip('0123456789') if s == 'KXNCAAMBSPREAD' else tail
        team = 'home' if (code and suf.endswith(code) and not suf.startswith(code)) else 'away' if (code and suf.startswith(code)) else None
        if s == 'KXNCAAMBGAME' and team is None:
            ys = (m.get('yes_sub_title') or '').strip(); team = 'home' if ys == G['home_name'] else 'away' if ys == G['away_name'] else None
        S = pd.Timestamp(G['start_utc'])
        tid = int(G['home_id'] if team == 'home' else G['away_id']) if team else None
        prior = sum(1 for x in starts.get(tid, []) if x < S) if tid is not None else None
        hc, ac = G['home_conference'], G['away_conference']
        npow = int((hc in POWER) if hc == hc else 0) + int((ac in POWER) if ac == ac else 0)
        base = dict(series=s, ticker=t, game_id=int(G['game_id']), day=str(G['gd']), team=team, prior=prior, neutral=bool(G['neutral']),
                    cls=['neither', 'one', 'both'][npow], binary=res in ('yes', 'no'), bid=bid, ask=ask, strike=m.get('floor_strike'),
                    snap_vol=float(c['vol']) if c.get('vol') not in (None, '') else np.nan, mkt_vol=float(m.get('volume_fp') or 0), yv=yv)
        sides = [('yes', ask, yv)] if s == 'KXNCAAMBGAME' else [('yes', ask, yv), ('no', round(1 - bid, 4), 1 - yv)]
        for side, a, y in sides:
            if 0.03 <= a <= 0.97: rows.append(dict(base, side=side, a=a, y=y, r=(y - a - 0.07 * a * (1 - a)) * 100, raw=(y - a) * 100))
    D = pd.DataFrame(rows); D['period'] = np.where(D.day <= '2026-11-16', 'early', 'later')
    return D, sn
def cell(x, seed=44):
    import numpy as np, pandas as pd
    if len(x) == 0: return dict(n=0)
    gg = x.groupby('game_id').r.agg(['sum', 'count']); S, N = gg['sum'].values, gg['count'].values; rng = np.random.default_rng(seed)
    o = np.sort([(lambda i: S[i].sum() / N[i].sum())(rng.integers(0, len(S), len(S))) for _ in range(2000)])
    dd = pd.to_datetime(x.day); nd = int(dd.dt.date.nunique()); lcb = float(o[200])
    return dict(n=len(x), n_games=int(x.game_id.nunique()), mean_ask=round(float(x.a.mean()), 4), hit=round(float(x.y.mean()), 4), raw_pts=round(float(x.raw.mean()), 2),
                fee_adj_pts=round(float(x.r.mean()), 2), ci95=[round(float(o[50]), 2), round(float(o[1949]), 2)], lcb90=round(lcb, 2),
                date_min=str(dd.min().date()), date_max=str(dd.max().date()), n_days=nd, flag='TOO SHORT (n_days<14)' if nd < 14 else 'ok',
                reported_positive=bool(lcb > 0 and nd >= 14), snap_vol_pos=round(float((x.snap_vol > 0).mean()), 3))
def diff(x1, x2, seed=44):
    import numpy as np
    a = x1.groupby('game_id').r.agg(['sum', 'count']); b = x2.groupby('game_id').r.agg(['sum', 'count'])
    ids = sorted(set(a.index) | set(b.index)); A = a.reindex(ids).fillna(0).values; Bm = b.reindex(ids).fillna(0).values; rng = np.random.default_rng(seed); o = []
    for _ in range(2000):
        i = rng.integers(0, len(ids), len(ids)); sa, sb = A[i].sum(0), Bm[i].sum(0)
        if sa[1] and sb[1]: o.append(sa[0] / sa[1] - sb[0] / sb[1])
    o = np.sort(o); return dict(diff_pts=round(float(x1.r.mean() - x2.r.mean()), 2), ci95=[round(float(np.percentile(o, 2.5)), 2), round(float(np.percentile(o, 97.5)), 2)])
def analyze():
    import pandas as pd, numpy as np
    D, sn = build_rows(); D.to_csv(os.path.join(C, 'graded_sides.csv'), index=False)
    GM = D[D.series == 'KXNCAAMBGAME'].copy(); LD = D[D.series != 'KXNCAAMBGAME'].copy()
    GM['band'] = pd.cut(GM.a, [0.0299, .2 - 1e-9, .4 - 1e-9, .6 - 1e-9, .8 - 1e-9, .9 - 1e-9, .9701], labels=['.03-.20', '.20-.40', '.40-.60', '.60-.80', '.80-.90', '.90-.97']).astype(str)
    LD['band'] = pd.cut(LD.a, [0.0299, .3 - 1e-9, .5 - 1e-9, .7 - 1e-9, .8 - 1e-9, .9 - 1e-9, .9701], labels=['.03-.30', '.30-.50', '.50-.70', '.70-.80', '.80-.90', '.90-.97']).astype(str)
    GM['fav'] = np.where(GM.a >= .5, 'fav', 'dog'); LD['sname'] = LD.series.str.replace('KXNCAAMB', '')
    gb = ['.03-.20', '.20-.40', '.40-.60', '.60-.80', '.80-.90', '.90-.97']; lb = ['.03-.30', '.30-.50', '.50-.70', '.70-.80', '.80-.90', '.90-.97']
    OUT = dict(n_events=sn['n_events'], n_matched=sn['n_matched'], n_unmatched=len(sn['unmatched']), n_snapshots=len(sn['snaps']), n_rows=len(D),
               liquidity=dict(game_snap_vol_pos=round(float((GM.snap_vol > 0).mean()), 3), ladder_snap_vol_pos=round(float((LD.snap_vol > 0).mean()), 3),
                              game_median_mkt_vol=float(GM.mkt_vol.median()), ladder_median_mkt_vol=float(LD.mkt_vol.median())))
    OUT['a_game_all'] = cell(GM); OUT['a_game_binary'] = cell(GM[GM.binary])
    OUT['a_game_by_band'] = {b: cell(GM[GM.band == b]) for b in gb}
    OUT['b_ladder_by_series_band'] = {f'{s}|{b}': cell(LD[(LD.sname == s) & (LD.band == b)]) for s in ('SPREAD', 'TOTAL') for b in lb}
    OUT['b_ladder_by_series_side'] = {f'{s}|{sd}': cell(LD[(LD.sname == s) & (LD.side == sd)]) for s in ('SPREAD', 'TOTAL') for sd in ('yes', 'no')}
    OUT['b_ladder_all'] = {s: cell(LD[LD.sname == s]) for s in ('SPREAD', 'TOTAL')}
    OUT['c_game_fav_period'] = {f'{f}|{p}': cell(GM[(GM.fav == f) & (GM.period == p)]) for f in ('fav', 'dog') for p in ('early', 'later')}
    OUT['c_game_fav_prior'] = {f'{f}|{"<=3" if lo else ">=4"}': cell(GM[(GM.fav == f) & ((GM.prior <= 3) == lo) & GM.prior.notna()]) for f in ('fav', 'dog') for lo in (True, False)}
    OUT['c_ladder_period'] = {f'{s}|{p}': cell(LD[(LD.sname == s) & (LD.period == p)]) for s in ('SPREAD', 'TOTAL') for p in ('early', 'later')}
    OUT['d_game_fav_class'] = {f'{f}|{c}': cell(GM[(GM.fav == f) & (GM.cls == c)]) for f in ('fav', 'dog') for c in ('both', 'one', 'neither')}
    OUT['d_ladder_class'] = {f'{s}|{c}': cell(LD[(LD.sname == s) & (LD.cls == c)]) for s in ('SPREAD', 'TOTAL') for c in ('both', 'one', 'neither')}
    s73 = pd.concat([GM, LD[LD.sname == 'SPREAD']])
    OUT['d_scout73'] = {'neither|a>=.80': cell(s73[(s73.cls == 'neither') & (s73.a >= .8)]), 'neither|a<=.20': cell(s73[(s73.cls == 'neither') & (s73.a <= .2)]),
                        'both|a>=.80': cell(s73[(s73.cls == 'both') & (s73.a >= .8)]), 'both|a<=.20': cell(s73[(s73.cls == 'both') & (s73.a <= .2)])}
    NN = GM[~GM.neutral & GM.team.notna()]
    OUT['e_home_game'] = {t: cell(NN[NN.team == t]) for t in ('home', 'away')}; OUT['e_home_game']['home_minus_away'] = diff(NN[NN.team == 'home'], NN[NN.team == 'away'])
    OUT['e_home_game_by_fav'] = {f'{t}|{f}': cell(NN[(NN.team == t) & (NN.fav == f)]) for t in ('home', 'away') for f in ('fav', 'dog')}
    SP = LD[(LD.sname == 'SPREAD') & ~LD.neutral & LD.team.notna()]
    OUT['e_home_spread'] = {f'{t}|{sd}': cell(SP[(SP.team == t) & (SP.side == sd)]) for t in ('home', 'away') for sd in ('yes', 'no')}
    OUT['e_neutral_game'] = cell(GM[GM.neutral])
    OUT['e_travel'] = 'NOT TESTED: no venue/campus coordinates in games.parquet; would need geocoded venues + team home arenas.'
    med = D.mkt_vol.median(); OUT['liq_split'] = {'mkt_vol>=median': cell(D[D.mkt_vol >= med]), 'mkt_vol<median': cell(D[D.mkt_vol < med])}
    OUT['reported_positive_cells'] = [f'{k}:{kk}' for k, v in OUT.items() if isinstance(v, dict) for kk, vv in v.items() if isinstance(vv, dict) and vv.get('reported_positive')]
    OUT['M_model_vs_ask'] = model_vs_ask(D)
    json.dump(OUT, open(os.path.join(H, 'exp44_ncaab_kalshi_results.json'), 'w'), indent=1, default=str); print(json.dumps(OUT, indent=1, default=str))
def model_vs_ask(D):
    import pandas as pd, numpy as np
    sys.path.insert(0, os.path.join(R, 'research/cbb'))
    from scipy.stats import norm
    def gt(mean, sd, line, no_ties=False):  # identical math to research/cbb/model.py gt_probability (copied to avoid importing storage side effects)
        boundary = np.floor(line) + .5; p = norm.sf((boundary - mean) / sd)
        if no_ties:
            zero = norm.cdf((.5 - mean) / sd) - norm.cdf((-.5 - mean) / sd); p = (p - zero * (boundary < 0)) / (1 - zero)
        return np.clip(p, 1e-6, 1 - 1e-6)
    F = pd.read_parquet(os.path.join(R, 'research/college_pregame_2026-11-28/cbb_2026_27_replay_forecasts.parquet')).drop_duplicates('game_id').set_index('game_id')
    Y = D[(D.side == 'yes') & D.binary & D.game_id.isin(F.index) & D.team.notna() | (D.side == 'yes') & D.binary & D.game_id.isin(F.index) & (D.series == 'KXNCAAMBTOTAL')].copy()
    Y = Y.drop_duplicates('ticker'); f = F.loc[Y.game_id]
    sgn = np.where(Y.team.values == 'home', 1.0, -1.0); st = Y.strike.astype(float).values
    p = np.where(Y.series == 'KXNCAAMBGAME', np.where(sgn > 0, f.p_home_win.values, 1 - f.p_home_win.values),
         np.where(Y.series == 'KXNCAAMBSPREAD', gt(sgn * f.mean_margin.values, f.sd_margin.values, np.nan_to_num(st), True), gt(f.mean_total.values, f.sd_total.values, np.nan_to_num(st))))
    Y['pm'] = np.clip(p, 1e-4, 1 - 1e-4); Y['pa'] = Y.ask.clip(1e-4, 1 - 1e-4); Y['pmid'] = ((Y.bid + Y.ask) / 2).clip(1e-4, 1 - 1e-4)
    out = {}
    for s in ('KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL'):
        x = Y[Y.series == s]
        if not len(x): out[s] = dict(n=0); continue
        b = lambda q: (x[q] - x.yv) ** 2; l = lambda q: -(x.yv * np.log(x[q]) + (1 - x.yv) * np.log(1 - x[q]))
        res = dict(n=len(x), n_games=int(x.game_id.nunique()), date_min=x.day.min(), date_max=x.day.max(), n_days=int(x.day.nunique()))
        for nm, q in (('model', 'pm'), ('ask', 'pa'), ('mid', 'pmid')): res[f'brier_{nm}'] = round(float(b(q).mean()), 5); res[f'll_{nm}'] = round(float(l(q).mean()), 5)
        for bench in ('pa', 'pmid'):
            for met, fn in (('brier', b), ('ll', l)):
                dd = (fn(bench) - fn('pm')).groupby(x.game_id).agg(['sum', 'count']); Sm, N = dd['sum'].values, dd['count'].values; rng = np.random.default_rng(44)
                o = np.sort([(lambda i: Sm[i].sum() / N[i].sum())(rng.integers(0, len(Sm), len(Sm))) for _ in range(2000)])
                res[f'{met}_{"ask" if bench == "pa" else "mid"}_minus_model'] = [round(float(Sm.sum() / N.sum()), 5), round(float(o[50]), 5), round(float(o[1949]), 5)]
        res['model_beats_ask'] = bool(res['brier_ask_minus_model'][1] > 0 and res['ll_ask_minus_model'][1] > 0)
        out[s] = res
    return out
if __name__ == '__main__':
    fetch() if sys.argv[1:] == ['fetch'] else analyze()
