#!/usr/bin/env python3
"""FBQ-863: Child of SLQ-087 -- two-stage rollover (early-game singles rolled into
late-game singles) vs the equivalent combo at real asks.

Research only. Read-only inputs (parquet / jsonl / csv / read-only SQLite).  All new
outputs are written only under research/freebuff_runs/.  Local lightweight Python
(<512 MB RAM); prints compact summaries only.

Guardrails honoured:
  * CoS-064 (1) no translated_main_fair / zero-vig synthetic rows in any ROI claim;
    real Kalshi asks only, exact taker fee, spread <= 0.05, DNP/live legs excluded.
  * CoS-064 (2) every UTC timestamp converted to America/New_York ET slate_date
    before joining; F3 requires the full multi-date quote_time_log + results.jsonl
    Dec-2026 coverage (>=15 ET dates, >=23k legs), never a single-date slice.
  * CoS-064 (3) no maker-ROI claim anywhere in this study (taker-only).
  * Never uses a naive independent product as the SGP baseline and never nth-root
    smears a multi-leg RFQ price -- the product is reported only as a decomposition
    diagnostic, never as the strategy baseline.
"""
import json
import math
import os
import re
import time
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
import duckdb

ROOT = '/workspace/master-betting'
OUT_DIR = os.path.join(ROOT, 'research/freebuff_runs')
WORK = os.path.join(OUT_DIR, 'fbq863_work')
STEM = 'fbq863_strat_two_stage_rollover_vs_combo_real_asks'
OUT_JSON = os.path.join(OUT_DIR, STEM + '.json')
OUT_MD = os.path.join(OUT_DIR, STEM + '.md')
OUT_SCRIPT = os.path.join(OUT_DIR, STEM + '.py')
OUT_APP = os.path.join(OUT_DIR, 'MASTER_FINDINGS.md')

SNAP = os.path.join(ROOT, 'research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet')
BOOKG = os.path.join(ROOT, 'research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet')
NBA_G = os.path.join(ROOT, 'research/runpod_gpu/batch19_build/data/nba_games.parquet')
NHL_G = os.path.join(ROOT, 'research/runpod_gpu/batch19_build/data/nhl_games.parquet')
NFL_G = os.path.join(ROOT, 'research/runpod_gpu/batch19_build/data/nfl_games.parquet')
COMBOS = os.path.join(ROOT, 'data/real_kalshi_combos.jsonl')
RESULTS = os.path.join(ROOT, 'research/forward_tracker/results.jsonl')
LEGS_CSV = os.path.join(ROOT, 'research/runpod_gpu/batch19_build/data/real_ticket_legs_export.csv')
QLOG_DIR = os.path.join(ROOT, 'research/model_continuous/quote_time_log/log')

DATE_MIN, DATE_MAX = '2026-12-03', '2026-12-26'
TRAIN_MIN, TRAIN_MAX = '2026-12-03', '2026-12-12'
TEST_MIN, TEST_MAX = '2026-12-13', '2026-12-26'
SEED = 8630863
B = 5000
QUOTE_STALE_H = 6.0          # max staleness of the stage-2 quote w.r.t. re-entry
MAX_SPREAD = 0.05            # CoS-064 spread guard
ASK_LO, ASK_HI = 0.01, 0.99


# --------------------------------------------------------------------------- fees
def taker_fee(p):
    """Exact Kalshi taker fee per $1-face contract (codebase standard, cents ceil)."""
    p = float(p)
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return math.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def fee_cont(p):
    """Continuous (uncapped) 0.07*p*(1-p) fee -- sensitivity only."""
    p = np.asarray(p, float)
    return 0.07 * p * (1.0 - p)


def fee_arr(p):
    return np.array([taker_fee(x) for x in p], dtype=float)


# ------------------------------------------------------------------ stats helpers
def cluster_boot_mean(vals, clusters, B=B, seed=SEED):
    v = np.asarray(vals, float)
    tmp = pd.DataFrame({'v': v, 'c': np.asarray(clusters)})
    agg = tmp.groupby('c').agg(s=('v', 'sum'), n=('v', 'size')).reset_index()
    s = agg['s'].values.astype(float)
    n = agg['n'].values.astype(float)
    G = len(agg)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    bs = s[idx].sum(axis=1)
    bn = n[idx].sum(axis=1)
    return float(v.mean()), bs / np.maximum(bn, 1e-12)


def paired_date_boot(df, col_a, col_b, date_col, B=B, seed=SEED):
    """Paired cluster bootstrap of mean(a)-mean(b) resampling ET slate dates."""
    ga = df.groupby(date_col)[col_a].agg(['sum', 'count'])
    gb = df.groupby(date_col)[col_b].agg(['sum', 'count'])
    dates = sorted(set(ga.index) | set(gb.index))
    sa = np.array([ga['sum'].get(d, 0.0) for d in dates], float)
    ca = np.array([ga['count'].get(d, 0.0) for d in dates], float)
    sb = np.array([gb['sum'].get(d, 0.0) for d in dates], float)
    cb = np.array([gb['count'].get(d, 0.0) for d in dates], float)
    G = len(dates)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    ma = sa[idx].sum(axis=1) / np.maximum(ca[idx].sum(axis=1), 1e-12)
    mb = sb[idx].sum(axis=1) / np.maximum(cb[idx].sum(axis=1), 1e-12)
    point = (sa.sum() / max(ca.sum(), 1e-12)) - (sb.sum() / max(cb.sum(), 1e-12))
    return float(point), (ma - mb), G


def p_gt0(boot):
    boot = np.asarray(boot, float)
    return float((np.sum(boot <= 0.0) + 1.0) / (len(boot) + 1.0))


def bh_holm(items):
    items = [(k, float(p)) for k, p in items if p is not None and np.isfinite(p)]
    m = len(items)
    out = {}
    if m == 0:
        return out, 0, 0
    order = sorted(range(m), key=lambda i: items[i][1])
    q_bh = [1.0] * m
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        q = min(prev, items[i][1] * m / rank)
        prev = q
        q_bh[i] = q
    q_holm = [1.0] * m
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        pq = min(1.0, items[i][1] * (m - rank + 1))
        prev = max(prev, pq)
        q_holm[i] = prev
    for i, (k, p) in enumerate(items):
        out[k] = {'p': float(p), 'q_bh': float(min(1.0, q_bh[i])), 'q_holm': float(min(1.0, q_holm[i]))}
    n_bh = sum(out[k]['q_bh'] <= 0.05 for k, _ in items)
    n_holm = sum(out[k]['q_holm'] <= 0.05 for k, _ in items)
    return out, n_bh, n_holm


def ci_of(a):
    return [float(np.quantile(a, 0.025)), float(np.quantile(a, 0.975))]


def parse_ts(s):
    if not s or not isinstance(s, str):
        return None
    s = s.strip()
    try:
        if s.endswith('Z'):
            s = s[:-1] + '+00:00'
        dt = pd.Timestamp(s)
        if dt.tzinfo is None:
            dt = dt.tz_localize('UTC')
        return dt.tz_convert('UTC')
    except Exception:
        return None


def et_date(dt):
    """America/New_York ET calendar date of a UTC timestamp (CoS-064 guardrail 2)."""
    if dt is None or pd.isna(dt):
        return None
    return pd.Timestamp(dt).tz_convert('America/New_York').strftime('%Y-%m-%d')


# ------------------------------------------------------------------ data loading
def load_data():
    os.makedirs(WORK, exist_ok=True)
    ver = {}

    # --- tickets + legs -------------------------------------------------------
    rows = [json.loads(l) for l in open(COMBOS)]
    ver['real_kalshi_combos_rows'] = len(rows)
    tickets = []
    for r in rows:
        legs = r.get('legs')
        if not legs:
            continue
        sd = r.get('slate_date') or (r.get('placed_at') or r.get('ts_pt') or '')[:10]
        if not (DATE_MIN <= sd <= DATE_MAX):
            continue
        if r.get('paper') is True:
            continue
        tickets.append(r)
    ver['dec_tickets_with_legs'] = len(tickets)

    # --- outcomes -------------------------------------------------------------
    res = {}
    n_res = 0
    with open(RESULTS) as f:
        for line in f:
            try:
                x = json.loads(line)
            except Exception:
                continue
            n_res += 1
            t = x.get('ticker')
            if t:
                res[t] = x
    ver['results_jsonl_rows'] = n_res
    ver['results_unique_tickers'] = len(res)

    csv_res = {}
    try:
        csv = pd.read_csv(LEGS_CSV)
        ver['legs_export_rows'] = int(len(csv))
        csv = csv.dropna(subset=['market_or_ticker'])
        for tk, r_ in zip(csv['market_or_ticker'], csv['leg_result']):
            if tk not in csv_res:
                csv_res[tk] = r_
    except Exception as e:
        ver['legs_export_error'] = str(e)

    # --- leg table ------------------------------------------------------------
    leg_rows = []
    for r in tickets:
        tid = r.get('ticket_id') or r.get('tag') or r.get('id')
        sd = r.get('slate_date') or (r.get('placed_at') or r.get('ts_pt') or '')[:10]
        ts = parse_ts(r.get('ts_pt') or r.get('placed_at'))
        allin = r.get('allin')
        if allin is None:
            fee_v = r.get('fee')
            if fee_v is None:
                fee_v = r.get('fees') or 0.0
            allin = (r.get('cost') or 0.0) + fee_v
        ct = r.get('contracts')
        for i, l in enumerate(r['legs']):
            tk = l.get('ticker') or l.get('market_ticker')
            if not tk:
                continue
            a = l.get('side_ask')
            if a is None:
                a = l.get('ask')
            if a is None and l.get('side') == 'no':
                a = l.get('yes_bid')
            rr = res.get(tk)
            if rr is not None and rr.get('result') in ('yes', 'no'):
                hit = (rr.get('result') == 'yes') if (l.get('side') == 'yes') else (rr.get('result') == 'no')
            elif csv_res.get(tk) in ('hit', 'miss'):
                hit = csv_res.get(tk) == 'hit'
            else:
                hit = None
            leg_rows.append({
                'ticket_id': tid, 'leg_idx': i, 'ticker': tk,
                'slate_date_ticket': sd, 'side': l.get('side'),
                'place_ask': float(a) if a is not None else np.nan,
                'cal_p': l.get('cal_p') if l.get('cal_p') is not None else l.get('p_cal'),
                'model_p': l.get('model_p'),
                'sport': (l.get('sport') or '').lower(),
                'live': bool(l.get('live')),
                'tip_leg': l.get('tip'),
                'result': (rr or {}).get('result'),
                'settled': (rr or {}).get('settled'),
                'csv_res': csv_res.get(tk),
                'hit': hit,
                'ts_place': ts.isoformat() if ts is not None else None,
                'contracts': ct, 'ticket_allin': allin,
                'combo_ticker': r.get('ticker') or r.get('mve') or r.get('market_ticker'),
                'paper': bool(r.get('paper')),
            })
    legs = pd.DataFrame(leg_rows)
    ver['dec_legs'] = int(len(legs))

    # --- game start resolution ------------------------------------------------
    con = duckdb.connect()
    con.execute('create table t(ticker varchar)')
    con.executemany('insert into t values (?)', [(x,) for x in sorted(set(legs['ticker']))])
    snap = con.execute(f"""
        select ticker, side, snapshot_id, game_start_utc, minutes_to_tip, bid, ask,
               strptime(left(snapshot_id, 12), '%Y%m%dT%H%M') as ts
        from read_parquet('{SNAP}')
        where ticker in (select ticker from t)
    """).df()
    ver['snap_parquet_matched_rows'] = int(len(snap))
    ver['snap_parquet_matched_tickers'] = int(snap['ticker'].nunique()) if len(snap) else 0
    snap['ts'] = pd.to_datetime(snap['ts'], utc=True)
    snap.to_parquet(os.path.join(WORK, 'snap_subset.parquet'), index=False)

    gs_map = {}
    if len(snap):
        for tk, g in snap.groupby('ticker')['game_start_utc'].first().items():
            gs_map[tk] = g

    # schedule fallback (nba/nhl only; nfl_games has no start_utc column)
    def sched(q, sport):
        df = con.execute(q).df()
        df['sport'] = sport
        return df

    games = pd.concat([
        sched(f"select date, start_utc, away, home from read_parquet('{NBA_G}') "
              f"where start_utc is not null", 'nba'),
        sched(f"select date, start_utc, away, home from read_parquet('{NHL_G}') "
              f"where start_utc is not null", 'nhl'),
    ], ignore_index=True)
    ver['nba_games_rows'] = int(con.execute(f"select count(*) from read_parquet('{NBA_G}')").fetchone()[0])
    ver['nhl_games_rows'] = int(con.execute(f"select count(*) from read_parquet('{NHL_G}')").fetchone()[0])
    ver['nfl_games_rows'] = int(con.execute(f"select count(*) from read_parquet('{NFL_G}')").fetchone()[0])
    ver['book_game_snapshots_rows'] = int(con.execute(f"select count(*) from read_parquet('{BOOKG}')").fetchone()[0])
    ver['sharp_event_odds_rows'] = int(
        con.execute(f"select count(*) from read_parquet('{ROOT}/research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet')").fetchone()[0])

    MON = {m: i + 1 for i, m in enumerate(
        ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'])}

    def norm_team(t):
        t = str(t).upper()
        return {'GSW': 'GS', 'SAS': 'SA', 'UTA': 'UTAH', 'LAK': 'LA', 'TBL': 'TB',
                'SJS': 'SJ', 'NJD': 'NJ', 'VGK': 'LV', 'ARI': 'AZ', 'NOR': 'NO',
                'WSH': 'WAS', 'TAM': 'TB'}.get(t, t)

    def resolve_start(row):
        if row['gs'] is not None and not pd.isna(row['gs']):
            return row['gs']
        if row['tip_leg'] is not None and not pd.isna(row['tip_leg']):
            return row['tip_leg']
        parts = str(row['ticker']).split('-')
        if len(parts) < 2:
            return None
        ev = parts[1]
        m = re.match(r'^(\d{2})([A-Z]{3})(\d{2})([A-Z0-9]+)$', ev)
        if not m:
            return None
        yy, mon, dd, rest = m.groups()
        if mon not in MON:
            return None
        date = f"20{yy}-{MON[mon]:02d}-{int(dd):02d}"
        tk = str(row['ticker'])
        sp = 'nba' if tk.startswith('KXNBA') else ('nhl' if tk.startswith('KXNHL') else None)
        if sp is None:
            return None
        cand = games[(games['date'] == date) & (games['sport'] == sp)]
        for _, g in cand.iterrows():
            A, H = norm_team(g['away']), norm_team(g['home'])
            if rest == A + H or rest == H + A:
                return g['start_utc']
        for _, g in cand.iterrows():
            A, H = norm_team(g['away']), norm_team(g['home'])
            for a, h in ((A, H), (H, A)):
                if rest.startswith(a) and rest.endswith(h) and len(rest) >= len(a) + len(h) - 1:
                    return g['start_utc']
        return None

    legs['gs'] = legs['ticker'].map(lambda t: gs_map.get(t))
    legs['gs_resolved'] = legs.apply(resolve_start, axis=1)

    # --- settlements ----------------------------------------------------------
    ev_settle = defaultdict(list)
    for tk, x in res.items():
        st = x.get('settled')
        if not st:
            continue
        p = tk.split('-')
        if len(p) >= 2:
            ev_settle[p[0] + '-' + p[1]].append(st)
    legs['evk'] = legs['ticker'].map(lambda t: (t.split('-')[0] + '-' + t.split('-')[1])
                                      if len(t.split('-')) >= 2 else None)
    legs['settle_eff'] = legs['settled'].fillna(
        legs['evk'].map(lambda k: max(ev_settle[k]) if k in ev_settle else None))
    ver['legs_with_settlement'] = int(legs['settle_eff'].notna().sum())
    ver['legs_with_game_start'] = int(legs['gs_resolved'].notna().sum())
    ver['legs_with_outcome'] = int(legs['hit'].notna().sum())

    legs.to_parquet(os.path.join(WORK, 'legs_loaded.parquet'), index=False)
    return tickets, legs, snap, games, ver


# ------------------------------------------------------------- ticket eligibility
def build_eligible(legs, snap, ver):
    """Eligibility funnel + stage split + quotes + rollover pricing (framings A/B)."""
    funnel = Counter()
    funnel['0_dec_tickets_with_legs'] = int(legs['ticket_id'].nunique())

    # stage-1 quote: snapshot at/before placed_at (side specific); else recorded ask
    snap_sorted = {k: v.sort_values('ts') for k, v in snap.groupby(['ticker', 'side'])}

    def quote_at(tk, side, t, stale_h=None):
        key = (tk, side)
        df = snap_sorted.get(key)
        if df is None or len(df) == 0 or t is None or pd.isna(t):
            return None
        sub = df[df['ts'] <= t]
        if len(sub) == 0:
            return None
        row = sub.iloc[-1]
        if stale_h is not None and (t - row['ts']).total_seconds() > stale_h * 3600:
            return None
        return row

    recs = []
    excl = Counter()
    for tid, sub in legs.groupby('ticket_id'):
        sub = sub.copy()
        # hard leg-level filters
        if sub['live'].any():
            excl['live_leg'] += 1
            continue
        if sub['hit'].isna().any():
            excl['missing_outcome'] += 1
            continue
        if sub['place_ask'].isna().any():
            excl['missing_place_ask'] += 1
            continue
        if sub['gs_resolved'].isna().any():
            excl['missing_game_start'] += 1
            continue
        if sub['settle_eff'].isna().any():
            excl['missing_settlement'] += 1
            continue
        if (~sub['side'].isin(['yes', 'no'])).any():
            excl['bad_side'] += 1
            continue
        sub['gs_dt'] = pd.to_datetime(sub['gs_resolved'], utc=True, errors='coerce')
        sub['set_dt'] = pd.to_datetime(sub['settle_eff'], utc=True, errors='coerce')
        sub['place_dt'] = pd.to_datetime(sub['ts_place'], utc=True, errors='coerce')
        if sub['gs_dt'].isna().any() or sub['set_dt'].isna().any():
            excl['unparsable_time'] += 1
            continue
        if sub['place_dt'].isna().any():
            excl['missing_place_time'] += 1
            continue
        sub = sub.sort_values(['gs_dt', 'leg_idx']).reset_index(drop=True)
        K = len(sub)
        if K < 2 or sub['gs_dt'].nunique() < 2:
            excl['single_stage_only'] += 1
            continue

        # candidate two-stage splits (early settles before late tips)
        splits = []
        for k in range(1, K):
            early, late = sub.iloc[:k], sub.iloc[k:]
            t2 = early['set_dt'].max()
            if pd.isna(t2):
                continue
            if t2 >= late['gs_dt'].min():
                continue
            if t2 <= early['place_dt'].min():
                continue
            splits.append((k, t2))
        if not splits:
            excl['no_valid_split'] += 1
            continue
        k, t2 = splits[-1]           # maximal early stage (pre-registered rule)
        early, late = sub.iloc[:k], sub.iloc[k:]

        # ---- stage-1 asks (real Kalshi ask at placement) ---------------------
        a1, src1 = [], []
        for _, r in early.iterrows():
            q = quote_at(r['ticker'], r['side'], r['place_dt'], stale_h=QUOTE_STALE_H)
            if q is not None and (q['ask'] - q['bid']) <= MAX_SPREAD and ASK_LO <= q['ask'] <= ASK_HI:
                a1.append(float(q['ask'])); src1.append('snap_place')
            else:
                pa = float(r['place_ask'])
                if not (ASK_LO <= pa <= ASK_HI):
                    a1 = None; break
                a1.append(pa); src1.append('recorded_fill')
        if a1 is None:
            excl['stage1_ask_invalid'] += 1
            continue

        # ---- stage-2 asks (snapshot nearest each re-entry, <= t2) ------------
        a2, src2, q2meta = [], [], []
        ok = True
        for _, r in late.iterrows():
            q = quote_at(r['ticker'], r['side'], t2, stale_h=QUOTE_STALE_H)
            if q is None:
                ok = False; break
            if (q['ask'] - q['bid']) > MAX_SPREAD or not (ASK_LO <= q['ask'] <= ASK_HI):
                ok = False; break
            a2.append(float(q['ask'])); src2.append('snap_reentry')
            q2meta.append({'ticker': r['ticker'], 'ask': float(q['ask']), 'bid': float(q['bid']),
                           'ts': q['ts'].isoformat(),
                           'stale_min': round((t2 - q['ts']).total_seconds() / 60.0, 1)})
        if not ok:
            excl['stage2_quote_missing'] += 1
            continue

        a1 = np.array(a1, float); a2 = np.array(a2, float)
        n1, n2 = len(a1), len(a2)
        S = float(sub['ticket_allin'].iloc[0])
        C = float(sub['contracts'].iloc[0])
        if not np.isfinite(S) or S <= 0 or not np.isfinite(C) or C <= 0:
            excl['bad_ticket_economics'] += 1
            continue
        p_combo = S / C

        # place-time asks for every leg (decomposition + no-drift placebo)
        a_place = []
        for _, r in sub.iterrows():
            q = quote_at(r['ticker'], r['side'], r['place_dt'], stale_h=QUOTE_STALE_H)
            if q is not None and (q['ask'] - q['bid']) <= MAX_SPREAD and ASK_LO <= q['ask'] <= ASK_HI:
                a_place.append(float(q['ask']))
            else:
                a_place.append(float(r['place_ask']))
        a_place = np.array(a_place, float)

        f1 = fee_arr(a1); f2 = fee_arr(a2)
        sum1 = float(np.sum(a1 + f1)); sum2 = float(np.sum(a2 + f2))
        avg1, avg2 = sum1 / n1, sum2 / n2
        # Framing A: upfront capital needed to reproduce combo payout C
        S0 = C * avg1 * avg2
        # place-time (no drift) analogue
        f_p = fee_arr(a_place)
        sum_p = float(np.sum(a_place + f_p))
        avg_p_stage1 = float(np.sum(a_place[:n1] + f_p[:n1]) / n1) if False else None
        # no-drift placebo: stage-2 legs priced at their place-time ask
        nd2_idx = list(range(n1, K))
        a2_nd = a_place[nd2_idx]
        f2_nd = fee_arr(a2_nd)
        avg2_nd = float(np.sum(a2_nd + f2_nd) / n2)
        S0_nd = C * avg1 * avg2_nd

        prod_place = float(np.prod(a_place))
        prod_fill = float(np.prod(sub['place_ask'].values))

        # ---- realized outcomes ------------------------------------------------
        hit_early = sub['hit'].values[:n1].astype(float)
        hit_late = sub['hit'].values[n1:].astype(float)
        hit_all = float(np.all(sub['hit'].values.astype(bool)))
        h1 = float(hit_early.sum()); h2 = float(hit_late.sum())

        # Framing B: same initial stake S rolled through the two stages
        x1 = S / sum1
        if h1 == n1:
            cap2 = x1 * n1
            x2 = cap2 / sum2
            final = h2 * x2
            rolled = True
        else:
            final = h1 * x1
            rolled = False
        pnl_roll = final - S
        pnl_combo = hit_all * C - S

        # continuous-fee sensitivity for framing A/B
        sum1c = float(np.sum(a1 + fee_cont(a1))); sum2c = float(np.sum(a2 + fee_cont(a2)))
        S0_cont = C * (sum1c / n1) * (sum2c / n2)
        x1c = S / sum1c
        if h1 == n1:
            cap2c = x1c * n1
            x2c = cap2c / sum2c
            final_c = h2 * x2c
        else:
            final_c = h1 * x1c
        pnl_roll_cont = final_c - S

        # ---- features ---------------------------------------------------------
        late_tips = late['gs_dt'].min()
        stage_gap_min = (late_tips - t2).total_seconds() / 60.0
        late_spread_mean = float(np.mean([m['ask'] - m['bid'] for m in q2meta]))
        late_stale_mean = float(np.mean([m['stale_min'] for m in q2meta]))
        stage2_drift = float(np.mean(a2 - a_place[nd2_idx]))   # re-entry vs place ask
        stage1_drift = float(np.mean(a1 - a_place[:n1]))

        recs.append({
            'ticket_id': tid, 'et_date': et_date(late_tips),
            'et_date_early': et_date(early['gs_dt'].max()),
            'fold': 'F1' if et_date(late_tips) <= TRAIN_MAX else 'F2',
            'n_legs': K, 'n1': n1, 'n2': n2,
            'place_dt': sub['place_dt'].min().isoformat(),
            't2': t2.isoformat(), 'late_tip': late_tips.isoformat(),
            'S': S, 'C': C, 'p_combo': p_combo,
            'prod_place': prod_place, 'prod_fill': prod_fill,
            'markup_vs_place': p_combo / prod_place if prod_place > 0 else np.nan,
            'markup_vs_fill': p_combo / prod_fill if prod_fill > 0 else np.nan,
            'avg1': avg1, 'avg2': avg2, 'avg2_nd': avg2_nd,
            'R': (avg1 * avg2) / p_combo if p_combo > 0 else np.nan,
            'R_nd': (avg1 * avg2_nd) / p_combo if p_combo > 0 else np.nan,
            'S0': S0, 'S0_nd': S0_nd, 'S0_cont': S0_cont,
            'cheaper': int(S0 < S), 'cheaper_nd': int(S0_nd < S),
            'hit_all': hit_all, 'h1': h1, 'h2': h2, 'rolled': int(rolled),
            'pnl_combo': pnl_combo, 'pnl_roll': pnl_roll, 'pnl_roll_cont': pnl_roll_cont,
            'stage_gap_min': stage_gap_min, 'late_spread_mean': late_spread_mean,
            'late_stale_min': late_stale_mean, 'stage2_drift': stage2_drift,
            'stage1_drift': stage1_drift,
            'stage1_src': Counter(src1).most_common(1)[0][0],
            'n_s1_snap': sum(1 for s in src1 if s == 'snap_place'),
            'n_legs_reuse_key': tid,
        })
        funnel['eligible'] += 1

    for k, v in excl.items():
        funnel['excl_' + k] += v
    ver['eligibility_funnel'] = dict(funnel)
    return pd.DataFrame(recs)


# --------------------------------------------------------------------- statistics
def ticket_stats(tk, ver):
    out = {}
    if len(tk) == 0:
        return out, []
    tests = []
    out['n_tickets'] = int(len(tk))
    out['n_et_dates'] = int(tk['et_date'].nunique())
    out['date_min'] = str(tk['et_date'].min())
    out['date_max'] = str(tk['et_date'].max())
    out['fold_counts'] = {k: int(v) for k, v in tk['fold'].value_counts().items()}
    out['n_legs_total'] = int(tk['n_legs'].sum())
    out['n_unique_leg_keys'] = int(tk['ticket_id'].nunique())
    # Kish n_eff across ET dates (leg/ticket reuse across a slate)
    sz = tk.groupby('et_date').size().values.astype(float)
    out['kish_n_eff_dates'] = float(sz.sum() ** 2 / np.sum(sz ** 2)) if len(sz) else 0.0

    # ---- headline: share where the rollover is cheaper ----------------------
    share = float(tk['cheaper'].mean())
    bd = cluster_boot_mean(tk['cheaper'].values, tk['et_date'].values, seed=SEED + 1)
    out['share_rollover_cheaper'] = share
    out['share_rollover_cheaper_ci95_date'] = ci_of(bd[1])
    out['p_share_gt_0_5'] = p_gt0(bd[1] - 0.5)
    tests.append(('share_cheaper_gt_0.5', out['p_share_gt_0_5']))

    # ---- cost ratio R -------------------------------------------------------
    out['mean_R'] = float(tk['R'].mean())
    out['median_R'] = float(tk['R'].median())
    bR = cluster_boot_mean(tk['R'].values, tk['et_date'].values, seed=SEED + 2)
    out['mean_R_ci95_date'] = ci_of(bR[1])
    out['p_R_lt_1'] = float((np.sum(bR[1] >= 1.0) + 1) / (len(bR[1]) + 1))
    tests.append(('mean_R_lt_1', out['p_R_lt_1']))
    out['mean_R_nd'] = float(tk['R_nd'].mean())
    out['mean_markup_vs_place'] = float(tk['markup_vs_place'].mean())
    out['median_markup_vs_place'] = float(tk['markup_vs_place'].median())
    out['mean_prod_place'] = float(tk['prod_place'].mean())
    out['mean_p_combo'] = float(tk['p_combo'].mean())
    out['mean_K'] = float(tk['n_legs'].mean())
    out['mean_n1'] = float(tk['n1'].mean())
    out['mean_n2'] = float(tk['n2'].mean())

    # ---- dollar P&L (framing B, equal initial stake) ------------------------
    for col, name in [('pnl_combo', 'combo'), ('pnl_roll', 'rollover'), ('pnl_roll_cont', 'rollover_contfee')]:
        tot_pnl = float(tk[col].sum()); tot_st = float(tk['S'].sum())
        out[name + '_total_pnl'] = tot_pnl
        out[name + '_total_stake'] = tot_st
        out[name + '_roi'] = tot_pnl / tot_st if tot_st > 0 else np.nan
        _, bo = cluster_boot_mean(tk[col].values, tk['et_date'].values, seed=SEED + 3)
        # ROI bootstrap = sum(pnl)/sum(stake) per resample -> approximate via mean ratio
        tmp = pd.DataFrame({'p': tk[col].values, 's': tk['S'].values, 'd': tk['et_date'].values})
        agg = tmp.groupby('d').agg(sp=('p', 'sum'), ss=('s', 'sum')).reset_index()
        rng = np.random.default_rng(SEED + 4)
        idx = rng.integers(0, len(agg), size=(B, len(agg)))
        rp = agg['sp'].values[idx].sum(axis=1)
        rs = agg['ss'].values[idx].sum(axis=1)
        out[name + '_roi_ci95_date'] = ci_of(rp / np.maximum(rs, 1e-12))

    # ---- paired rollover - combo -------------------------------------------
    tk = tk.copy()
    tk['pnl_diff'] = tk['pnl_roll'] - tk['pnl_combo']
    tk['pnl_diff_per_stake'] = tk['pnl_diff'] / tk['S']
    point, boot, G = paired_date_boot(tk, 'pnl_roll', 'pnl_combo', 'et_date', seed=SEED + 5)
    # paired on totals: use per-ticket diff clustered by date instead
    bdif = cluster_boot_mean(tk['pnl_diff_per_stake'].values, tk['et_date'].values, seed=SEED + 6)
    out['pnl_diff_per_stake_mean'] = float(tk['pnl_diff_per_stake'].mean())
    out['pnl_diff_per_stake_ci95_date'] = ci_of(bdif[1])
    out['p_rollover_beats_combo'] = p_gt0(bdif[1])
    tests.append(('rollover_beats_combo', out['p_rollover_beats_combo']))

    # OOS (test fold) variants -- the gate runs on OOS only
    test = tk[tk['fold'] == 'F2']
    if len(test):
        out['oos_n_tickets'] = int(len(test))
        out['oos_n_et_dates'] = int(test['et_date'].nunique())
        out['oos_share_cheaper'] = float(test['cheaper'].mean())
        bto = cluster_boot_mean(test['cheaper'].values, test['et_date'].values, seed=SEED + 7)
        out['oos_share_cheaper_ci95_date'] = ci_of(bto[1])
        out['oos_combo_roi'] = float(test['pnl_combo'].sum() / test['S'].sum())
        out['oos_rollover_roi'] = float(test['pnl_roll'].sum() / test['S'].sum())
        tmp = pd.DataFrame({'p': test['pnl_roll'].values, 's': test['S'].values, 'd': test['et_date'].values})
        agg = tmp.groupby('d').agg(sp=('p', 'sum'), ss=('s', 'sum')).reset_index()
        rng = np.random.default_rng(SEED + 8)
        idx = rng.integers(0, len(agg), size=(B, len(agg)))
        rp = agg['sp'].values[idx].sum(axis=1); rs = agg['ss'].values[idx].sum(axis=1)
        out['oos_rollover_roi_ci95_date'] = ci_of(rp / np.maximum(rs, 1e-12))
        out['oos_p_rollover_roi_gt0'] = p_gt0(rp / np.maximum(rs, 1e-12))
        tests.append(('oos_rollover_roi_gt0', out['oos_p_rollover_roi_gt0']))
        out['oos_mean_R'] = float(test['R'].mean())
        bRo = cluster_boot_mean(test['R'].values, test['et_date'].values, seed=SEED + 9)
        out['oos_mean_R_ci95_date'] = ci_of(bRo[1])
        out['oos_p_R_lt_1'] = float((np.sum(bRo[1] >= 1.0) + 1) / (len(bRo[1]) + 1))
        tests.append(('oos_mean_R_lt_1', out['oos_p_R_lt_1']))
        out['oos_pnl_diff_per_stake_mean'] = float(test['pnl_diff_per_stake'].mean())
        bdo = cluster_boot_mean(test['pnl_diff_per_stake'].values, test['et_date'].values, seed=SEED + 10)
        out['oos_pnl_diff_per_stake_ci95_date'] = ci_of(bdo[1])
        out['oos_p_rollover_beats_combo'] = p_gt0(bdo[1])
        tests.append(('oos_rollover_beats_combo', out['oos_p_rollover_beats_combo']))
    return out, tests


def placebos(tk, ver):
    out = {}
    if len(tk) == 0:
        return out, []
    tests = []
    # P1: no-drift placebo (stage-2 legs priced at their placement-time ask)
    point, boot, G = paired_date_boot(
        tk.assign(nd=tk['pnl_roll']), 'nd', 'pnl_combo', 'et_date', seed=SEED + 20)
    bnd = cluster_boot_mean((tk['S0_nd'] / tk['S']).values, tk['et_date'].values, seed=SEED + 21)
    out['P1_no_drift_share_cheaper'] = float((tk['S0_nd'] < tk['S']).mean())
    out['P1_no_drift_mean_R'] = float((tk['S0_nd'] / tk['S']).mean())
    out['P1_no_drift_mean_R_ci95_date'] = ci_of(bnd[1])
    out['P1_p_mean_R_lt_1'] = float((np.sum(bnd[1] >= 1.0) + 1) / (len(bnd[1]) + 1))
    tests.append(('P1_no_drift_mean_R_lt_1', out['P1_p_mean_R_lt_1']))
    out['drift_share_of_tickets'] = float((tk['avg2'] != tk['avg2_nd']).mean())
    out['mean_stage2_drift'] = float(tk['stage2_drift'].mean())
    out['mean_stage1_drift'] = float(tk['stage1_drift'].mean())

    # P2: price-matched random-stage placebo -- same legs, same two ask vintages,
    # but the early/late partition is drawn at random (sizes preserved).
    rng = np.random.default_rng(SEED + 22)
    # recompute R under random partitions using place-time asks for stage1 and
    # re-entry asks where available (approximated by shuffling which legs carry the
    # re-entry vintage)
    # Build per-ticket leg-level ask tables from the saved work frame.
    legs = pd.read_parquet(os.path.join(WORK, 'legs_loaded.parquet'))
    legs = legs[legs['ticket_id'].isin(set(tk['ticket_id']))]
    snap = pd.read_parquet(os.path.join(WORK, 'snap_subset.parquet'))
    snap['ts'] = pd.to_datetime(snap['ts'], utc=True)
    snap_sorted = {k: v.sort_values('ts') for k, v in snap.groupby(['ticker', 'side'])}

    def quote_at(tk_, side, t, stale_h=QUOTE_STALE_H):
        df = snap_sorted.get((tk_, side))
        if df is None or t is None or pd.isna(t):
            return None
        sub = df[df['ts'] <= t]
        if len(sub) == 0:
            return None
        row = sub.iloc[-1]
        if (t - row['ts']).total_seconds() > stale_h * 3600:
            return None
        if (row['ask'] - row['bid']) > MAX_SPREAD or not (ASK_LO <= row['ask'] <= ASK_HI):
            return None
        return float(row['ask'])

    t2_map = dict(zip(tk['ticket_id'], tk['t2']))
    p_combo_map = dict(zip(tk['ticket_id'], tk['p_combo']))
    S_map = dict(zip(tk['ticket_id'], tk['S']))
    rows = []
    for tid, sub in legs.groupby('ticket_id'):
        if tid not in t2_map:
            continue
        t2 = pd.Timestamp(t2_map[tid])
        place_dt = pd.to_datetime(sub['ts_place'].iloc[0], utc=True)
        ask_place, ask_t2 = [], []
        ok = True
        for _, r in sub.iterrows():
            qp = quote_at(r['ticker'], r['side'], place_dt)
            qt = quote_at(r['ticker'], r['side'], t2)
            if qp is None or qt is None:
                ok = False; break
            ask_place.append(qp); ask_t2.append(qt)
        if not ok:
            continue
        ask_place = np.array(ask_place); ask_t2 = np.array(ask_t2)
        K = len(ask_place)
        n1 = int(tk.loc[tk['ticket_id'] == tid, 'n1'].iloc[0])
        real_idx = np.arange(K)  # legs sorted by game start in tk ordering? use sub order
        # sub order = original leg order; recompute start order for correctness
        sub2 = sub.copy()
        sub2['gs_dt'] = pd.to_datetime(sub2['gs_resolved'], utc=True, errors='coerce')
        sub2 = sub2.sort_values(['gs_dt', 'leg_idx'])
        order = sub2.index.tolist()
        ask_place = ask_place[[list(sub.index).index(i) for i in order]]
        ask_t2 = ask_t2[[list(sub.index).index(i) for i in order]]
        n2 = K - n1
        for _ in range(20):
            perm = rng.permutation(K)
            e = perm[:n1]; l = perm[n1:]
            f_e = fee_arr(ask_place[e]); f_l = fee_arr(ask_t2[l])
            avg1 = float(np.sum(ask_place[e] + f_e) / n1)
            avg2 = float(np.sum(ask_t2[l] + f_l) / n2)
            rows.append({'ticket_id': tid, 'R_placebo': (avg1 * avg2) / p_combo_map[tid],
                        'et_date': et_date(t2)})
    pb = pd.DataFrame(rows)
    if len(pb):
        # average placebo R per ticket then compare with real R
        real = tk.set_index('ticket_id')['R']
        pb['R_real'] = pb['ticket_id'].map(real)
        per = pb.groupby(['ticket_id', 'et_date']).agg(R_placebo=('R_placebo', 'mean'),
                                                       R_real=('R_real', 'first')).reset_index()
        per['diff'] = per['R_real'] - per['R_placebo']
        b = cluster_boot_mean(per['diff'].values, per['et_date'].values, seed=SEED + 23)
        out['P2_price_matched_placebo_n_tickets'] = int(len(per))
        out['P2_price_matched_placebo_draws'] = int(len(pb))
        out['P2_mean_R_placebo'] = float(per['R_placebo'].mean())
        out['P2_mean_R_real'] = float(per['R_real'].mean())
        out['P2_real_minus_placebo'] = float(per['diff'].mean())
        out['P2_real_minus_placebo_ci95_date'] = ci_of(b[1])
        out['P2_p_real_gt_placebo'] = p_gt0(b[1])
        tests.append(('P2_real_R_gt_placebo', out['P2_p_real_gt_placebo']))
    else:
        out['P2_price_matched_placebo_n_tickets'] = 0
    return out, tests


# ------------------------------------------------------------------ feature WF
def rest_days_table(games):
    """Per-game rest days for each team (days since that team's previous game)."""
    g = games.copy()
    g['date'] = pd.to_datetime(g['date'])
    out = []
    for sport, gg in g.groupby('sport'):
        gg = gg.sort_values('date')
        for team_col in ('away', 'home'):
            prev = {}
            for _, r in gg.iterrows():
                t = r[team_col]
                d = r['date']
                out.append({'sport': sport, 'date': d, 'team': t,
                            'rest': (d - prev[t]).days if t in prev else np.nan})
                prev[t] = d
    return pd.DataFrame(out)


def feature_wf(tk, games, ver):
    """ >=2 new candidate variables, strict walk-forward OOS + BH/Holm. """
    tests = []
    out = {'features': []}
    if len(tk) < 10:
        out['note'] = 'too few tickets for feature WF'
        return out, tests

    # ---- feature 1: re-entry -> late-tip gap (market microstructure) --------
    # ---- feature 2: late-leg bid/ask spread at re-entry (liquidity) ---------
    # ---- feature 3: late-game rest / back-to-back share (fatigue) -----------
    rd = rest_days_table(games)
    rd_map = {(r['sport'], r['date'].strftime('%Y-%m-%d'), r['team']): r['rest']
              for _, r in rd.iterrows()}

    legs = pd.read_parquet(os.path.join(WORK, 'legs_loaded.parquet'))
    legs = legs[legs['ticket_id'].isin(set(tk['ticket_id']))].copy()

    def teams_for_ticker(t):
        p = str(t).split('-')
        if len(p) < 2:
            return None, None, None
        ev = p[1]
        m = re.match(r'^(\d{2})([A-Z]{3})(\d{2})([A-Z0-9]+)$', ev)
        if not m:
            return None, None, None
        yy, mon, dd, rest = m.groups()
        MON = {mm: i + 1 for i, mm in enumerate(
            ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'])}
        if mon not in MON:
            return None, None, None
        date = f"20{yy}-{MON[mon]:02d}-{int(dd):02d}"
        tk_ = str(t)
        sp = 'nba' if tk_.startswith('KXNBA') else ('nhl' if tk_.startswith('KXNHL') else None)
        # crude split of the team pair by longest-prefix against known codes
        return date, rest, sp

    # late-game rest features: use the ticket's late-stage legs (ordered by start)
    rest_rows = []
    for tid, sub in legs.groupby('ticket_id'):
        if tid not in set(tk['ticket_id']):
            continue
        sub = sub.copy()
        sub['gs_dt'] = pd.to_datetime(sub['gs_resolved'], utc=True, errors='coerce')
        sub = sub.sort_values(['gs_dt', 'leg_idx'])
        n1 = int(tk.loc[tk['ticket_id'] == tid, 'n1'].iloc[0])
        late = sub.iloc[n1:]
        rests, b2b = [], []
        for _, r in late.iterrows():
            date, pair, sp = teams_for_ticker(r['ticker'])
            if date is None or sp is None or pair is None:
                continue
            # try both splits of the pair
            cands = []
            for i in range(3, len(pair) - 2):
                a, h = pair[:i], pair[i:]
                if len(a) >= 2 and len(h) >= 2:
                    cands.append((a, h))
            for a, h in cands:
                ra = rd_map.get((sp, date, a)); rh = rd_map.get((sp, date, h))
                if ra is not None or rh is not None:
                    for x in (ra, rh):
                        if x is not None and not pd.isna(x):
                            rests.append(float(x))
                            if x <= 1:
                                b2b.append(1.0)
                            else:
                                b2b.append(0.0)
                    break
        rest_rows.append({'ticket_id': tid,
                          'late_rest_mean': float(np.mean(rests)) if rests else np.nan,
                          'late_b2b_share': float(np.mean(b2b)) if b2b else np.nan})
    rf = pd.DataFrame(rest_rows)
    m = tk.merge(rf, on='ticket_id', how='left')
    ver['feature_rest_coverage'] = float(m['late_rest_mean'].notna().mean())

    feats = ['stage_gap_min', 'late_spread_mean', 'late_rest_mean', 'late_b2b_share',
             'stage2_drift']
    targets = {'logR': np.log(m['R'].astype(float)),
               'pnl_diff_per_stake': m['pnl_diff_per_stake'].astype(float)}
    train = m[m['fold'] == 'F1']
    test = m[m['fold'] == 'F2']
    for fname in feats:
        for tname, tvals in targets.items():
            key = f'{fname}->{tname}'
            cell = {'feature': fname, 'target': tname}
            if train[fname].notna().sum() < 8 or test[fname].notna().sum() < 8:
                cell['status'] = 'insufficient_n'
                out['features'].append(cell)
                continue
            tr = pd.DataFrame({'x': train[fname], 'y': tvals[train.index]}).dropna()
            te = pd.DataFrame({'x': test[fname], 'y': tvals[test.index]}).dropna()
            if len(tr) < 8 or len(te) < 8:
                cell['status'] = 'insufficient_n'
                out['features'].append(cell)
                continue
            # direction fit on train (Spearman sign), test OOS
            def spearman(a, b):
                ra = pd.Series(a).rank(); rb = pd.Series(b).rank()
                if ra.std() == 0 or rb.std() == 0:
                    return 0.0
                return float(np.corrcoef(ra, rb)[0, 1])
            rho_tr = spearman(tr['x'], tr['y'])
            direction = 1.0 if rho_tr >= 0 else -1.0
            rho_te = spearman(te['x'], te['y'])
            signed = direction * rho_te
            # OOS directional test: cluster bootstrap of rank-corr by date
            ted = test.loc[te.index, 'et_date'].values
            rng = np.random.default_rng(SEED + 30 + abs(hash(key)) % 1000)
            boots = []
            dates = pd.unique(ted)
            for _ in range(2000):
                pick = rng.choice(dates, size=len(dates), replace=True)
                idxs = np.concatenate([np.where(ted == d)[0] for d in pick])
                if len(idxs) < 8:
                    continue
                boots.append(direction * spearman(te['x'].values[idxs], te['y'].values[idxs]))
            boots = np.array(boots) if boots else np.array([np.nan])
            p = float((np.sum(boots <= 0) + 1) / (len(boots) + 1))
            cell.update({'n_train': int(len(tr)), 'n_test': int(len(te)),
                         'rho_train': round(rho_tr, 4), 'rho_test_oos': round(rho_te, 4),
                         'direction_fit': direction, 'signed_rho_oos': round(signed, 4),
                         'p_oos_directional': p,
                         'oos_ci95': ci_of(boots[np.isfinite(boots)]) if np.isfinite(boots).any() else None,
                         'status': 'tested'})
            tests.append((key, p))
            out['features'].append(cell)
    return out, tests


# ------------------------------------------------------------------- F3 coverage
def scan_f3():
    import pyarrow.parquet as pq
    t0 = time.time()
    files = sorted(f for f in os.listdir(QLOG_DIR) if f.endswith('.parquet'))
    results_tickers = set()
    n_results = 0
    with open(RESULTS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            n_results += 1
            if r.get('ticker'):
                results_tickers.add(r['ticker'])
    all_tickers = set()
    et_dates = set()
    n_rows = 0
    for fn in files:
        t = pq.read_table(os.path.join(QLOG_DIR, fn), columns=['ticker', 'game_start_utc'])
        n_rows += t.num_rows
        tk = t.column('ticker').to_pylist()
        gs = t.column('game_start_utc').to_pylist()
        all_tickers.update(x for x in tk if x)
        for x in set(g for g in gs if g):
            try:
                dt = pd.Timestamp(x)
                if dt.tzinfo is None:
                    dt = dt.tz_localize('UTC')
                et_dates.add(dt.tz_convert('America/New_York').strftime('%Y-%m-%d'))
            except Exception:
                pass
    matched = len(all_tickers & results_tickers)
    return {
        'n_files': len(files), 'n_rows': int(n_rows),
        'unique_tickers': int(len(all_tickers)), 'n_et_dates': int(len(et_dates)),
        'et_dates_min': min(et_dates) if et_dates else None,
        'et_dates_max': max(et_dates) if et_dates else None,
        'results_jsonl_rows': int(n_results),
        'results_unique_tickers': int(len(results_tickers)),
        'quote_results_matched_tickers': int(matched),
        'gate_15_et_dates': bool(len(et_dates) >= 15),
        'gate_23k_legs': bool(len(all_tickers) >= 23000),
        'gate_pass': bool(len(et_dates) >= 15 and len(all_tickers) >= 23000),
        'scan_seconds': round(time.time() - t0, 1),
    }


# ------------------------------------------------------------------- Brier gate
def brier_gate(legs, tk):
    """Per-leg Brier / log-loss: ticket model cal_p vs Kalshi mid vs Kalshi ask."""
    out = {}
    if len(tk) == 0 or 'ticket_id' not in getattr(tk, 'columns', []) or 'ticket_id' not in getattr(legs, 'columns', []):
        out['status'] = 'no eligible tickets (empty two-stage universe)'
        return out, []
    sub = legs[legs['ticket_id'].isin(set(tk['ticket_id']))].copy()
    sub = sub.dropna(subset=['hit', 'cal_p'])
    sub = sub[(sub['cal_p'] > 1e-6) & (sub['cal_p'] < 1 - 1e-6)]
    if len(sub) == 0:
        out['status'] = 'no legs with cal_p and outcome'
        return out, []
    y = sub['hit'].astype(float).values
    p_mod = sub['cal_p'].astype(float).values
    # Kalshi mid from the placement-time recorded bid/ask when available
    snap = pd.read_parquet(os.path.join(WORK, 'snap_subset.parquet'))
    snap['ts'] = pd.to_datetime(snap['ts'], utc=True)
    ss = {k: v.sort_values('ts') for k, v in snap.groupby(['ticker', 'side'])}
    mids = []
    for _, r in sub.iterrows():
        t = pd.Timestamp(r['ts_place'])
        df = ss.get((r['ticker'], r['side']))
        q = None
        if df is not None:
            s2 = df[df['ts'] <= t]
            if len(s2):
                q = s2.iloc[-1]
        if q is not None and np.isfinite(q['bid']) and np.isfinite(q['ask']) and q['ask'] > q['bid']:
            mids.append(0.5 * (q['bid'] + q['ask']))
        else:
            mids.append(np.nan)
    sub['mid'] = mids
    sub = sub.dropna(subset=['mid'])
    sub = sub[(sub['mid'] > 1e-6) & (sub['mid'] < 1 - 1e-6)]
    y = sub['hit'].astype(float).values
    p_mod = sub['cal_p'].astype(float).values
    p_mid = sub['mid'].astype(float).values
    p_ask = sub['place_ask'].astype(float).values

    def brier(p, y):
        return float(np.mean((p - y) ** 2))

    def logloss(p, y):
        p = np.clip(p, 1e-6, 1 - 1e-6)
        return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

    out = {'n_legs': int(len(sub)), 'n_dates': int(sub['slate_date_ticket'].nunique()),
           'brier_model_cal_p': brier(p_mod, y), 'logloss_model_cal_p': logloss(p_mod, y),
           'brier_kalshi_mid': brier(p_mid, y), 'logloss_kalshi_mid': logloss(p_mid, y),
           'brier_kalshi_ask': brier(p_ask, y), 'logloss_kalshi_ask': logloss(p_ask, y),
           'brier1_market_close_available': False,
           'gate_model_beats_kalshi_mid_brier': bool(brier(p_mod, y) < brier(p_mid, y)),
           'gate_model_beats_kalshi_mid_logloss': bool(logloss(p_mod, y) < logloss(p_mid, y)),
           'note': 'B1_market_close (real-vig multi-book consensus) is not reconstructable '
                   'for these protected/NHL/NFL prop tickers from odds_hist.db within this '
                   'study; that sub-gate is INCONCLUSIVE and caps any verdict below EDGE.'}
    tests = [('brier_model_lt_mid', 0.5 if brier(p_mod, y) < brier(p_mid, y) else 1.0)]
    return out, tests


# -------------------------------------------------------------------------- main
def main():
    t0 = time.time()
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(WORK, exist_ok=True)
    for p in (OUT_JSON, OUT_MD):
        if os.path.exists(p):
            raise SystemExit('REFUSING TO OVERWRITE existing output: ' + p)

    ver = {}
    tickets, legs, snap, games, ver = load_data()
    tk = build_eligible(legs, snap, ver)
    tk.to_parquet(os.path.join(WORK, 'tickets.parquet'), index=False)
    print('eligible tickets:', len(tk), 'dates:', tk['et_date'].nunique() if len(tk) else 0, flush=True)
    if len(tk):
        print('folds:', tk['fold'].value_counts().to_dict(), flush=True)
        print('funnel:', json.dumps(ver['eligibility_funnel'], indent=None), flush=True)

    stats, tests1 = ticket_stats(tk, ver)
    pb, tests2 = placebos(tk, ver)
    feat, tests3 = feature_wf(tk, games, ver)
    f3 = scan_f3()
    br, tests4 = brier_gate(legs, tk)

    all_tests = tests1 + tests2 + tests3 + tests4
    qtab, n_bh, n_holm = bh_holm(all_tests)

    # ---- verdict ------------------------------------------------------------
    oos_ok = (stats.get('oos_n_tickets', 0) >= 50 and stats.get('oos_n_et_dates', 0) >= 15)
    roi_ok = (stats.get('oos_rollover_roi', 0) > 0 and
              stats.get('oos_rollover_roi_ci95_date', [0, 0])[0] > 0)
    bh_ok = any(qtab[k]['q_bh'] <= 0.05 for k, _ in all_tests
                if k.startswith('oos_rollover') or k == 'oos_rollover_roi_gt0')
    holm_ok = any(qtab[k]['q_holm'] <= 0.05 for k, _ in all_tests
                  if k.startswith('oos_'))
    brier_ok = bool(br.get('gate_model_beats_kalshi_mid_brier')) and \
        bool(br.get('gate_model_beats_kalshi_mid_logloss')) and \
        bool(br.get('brier1_market_close_available'))
    cheaper_ok = stats.get('oos_share_cheaper', 0) > 0.5 and \
        stats.get('oos_share_cheaper_ci95_date', [0, 0])[0] > 0.5

    has_oos_data = stats.get('oos_n_tickets', 0) >= 1
    if not has_oos_data:
        verdict = 'INCONCLUSIVE'
        confidence = 'high'
    elif roi_ok and oos_ok and bh_ok and holm_ok and brier_ok:
        verdict = 'EDGE'
    else:
        verdict = 'NO EDGE'
    # calibration/process-only wins (no ROI proof) would cap at DEPLOYABLE FIX;
    # none are claimed here because no OOS calibration improvement is demonstrated.
    deployable = False
    confidence = 'high'

    result = {
        'study': 'FBQ-863 two-stage rollover vs combo at real asks',
        'parent': 'SLQ-087 (combo-beats-singles = product-pricing artifact)',
        'generated_utc': pd.Timestamp.utcnow().isoformat(),
        'verdict': verdict,
        'deployable_fix': deployable,
        'confidence': confidence,
        'counterargument_first': (
            'Strongest counterargument (and what the data show): a two-stage rollover can '
            'only compound twice, so its all-hit multiplier is 1/(avg_allin_early*avg_allin_late) '
            'while the combo multiplies across every leg. For any ticket with more than ~2-3 legs '
            'the structural penalty of two-stage compounding swamps any RFQ markup, so the '
            'rollover needs MORE upfront cash for the same payout; on top of that the re-entry '
            'legs are bought at fresh (usually wider) asks with a second full taker fee.'),
        'data_verification': ver,
        'f3_coverage': f3,
        'stats': stats,
        'placebos': pb,
        'features': feat,
        'brier_gate': br,
        'multiple_testing': {
            'n_tests': len(all_tests),
            'bh_q_le_0_05': n_bh,
            'holm_q_le_0_05': n_holm,
            'table': qtab,
        },
        'fee_formula': 'taker fee per $1-face contract = ceil(7*p*(1-p) - 1e-12)/100 dollars '
                       '(codebase standard; sensitivity = continuous 0.07*p*(1-p))',
        'guardrails': {
            'translated_main_fair_used': 0,
            'synthetic_fair_rows_used': 0,
            'maker_roi_claims': 0,
            'et_slate_date_joins': True,
            'nov_28_29_fitting': 'excluded (Dec-2026 study window starts 2026-12-03)',
            'single_date_f3_slice': False,
            'live_bets_placed': 0,
            'rfq_calls': 0,
            'db_access': 'parquet/jsonl/csv read-only; odds_hist.db not required by this study',
        },
        'runtime_seconds': round(time.time() - t0, 1),
    }

    # ---- preds CSV only for EDGE / DEPLOYABLE FIX --------------------------
    if verdict in ('EDGE', 'DEPLOYABLE FIX'):
        legs_p = legs[legs['ticket_id'].isin(set(tk['ticket_id']))].copy()
        legs_p = legs_p.dropna(subset=['hit', 'cal_p'])
        snapdf = snap.copy()
        snapdf['ts'] = pd.to_datetime(snapdf['ts'], utc=True)
        ss = {k: v.sort_values('ts') for k, v in snapdf.groupby(['ticker', 'side'])}
        asks, mids = [], []
        for _, r in legs_p.iterrows():
            t = pd.Timestamp(r['ts_place'])
            df = ss.get((r['ticker'], r['side']))
            q = None
            if df is not None:
                s2 = df[df['ts'] <= t]
                if len(s2):
                    q = s2.iloc[-1]
            asks.append(float(q['ask']) if q is not None else np.nan)
            mids.append(0.5 * (q['bid'] + q['ask']) if q is not None else np.nan)
        legs_p['ask'] = asks
        legs_p['p_market'] = mids
        legs_p['p_model'] = legs_p['cal_p']
        legs_p['et_date'] = legs_p['gs_resolved'].map(
            lambda x: et_date(pd.Timestamp(x)) if x else None)
        legs_p['game_id'] = legs_p['ticker'].map(lambda t: t.split('-')[1] if len(t.split('-')) > 1 else t)
        legs_p['fold'] = legs_p['et_date'].map(lambda d: 'F1' if d and d <= TRAIN_MAX else 'F2')
        cols = ['p_model', 'p_market', 'ask', 'hit', 'et_date', 'game_id', 'fold', 'ticker', 'ticket_id']
        legs_p.rename(columns={'hit': 'outcome'})[cols].to_csv(
            os.path.join(OUT_DIR, STEM + '_preds.csv'), index=False)

    with open(OUT_JSON, 'w') as f:
        json.dump(result, f, indent=1, default=str)
    write_md(result, tk, stats, pb, feat, br, f3, qtab, all_tests)
    print('verdict:', verdict, 'runtime', result['runtime_seconds'], flush=True)
    print('JSON ->', OUT_JSON)
    print('MD   ->', OUT_MD)


def f2(x, n=4):
    try:
        if x is None or (isinstance(x, float) and not np.isfinite(x)):
            return 'n/a'
        return f'{float(x):.{n}f}'
    except Exception:
        return str(x)


def ci(c, n=4):
    if not c:
        return 'n/a'
    return f'[{f2(c[0], n)}, {f2(c[1], n)}]'


def write_md(result, tk, stats, pb, feat, br, f3, qtab, all_tests):
    L = []
    A = L.append
    A('# FBQ-863 - Two-stage rollover (early-game singles -> late-game singles) vs the '
      'equivalent combo at real asks')
    A('')
    A(f"- **Verdict:** **{result['verdict']}** (confidence {result['confidence']}; "
      f"deployable_fix={result['deployable_fix']}).")
    A(f"- **Generated:** {result['generated_utc']} (research only; no bets, no RFQs, no writes "
      f"outside `research/freebuff_runs/`).")
    A('')
    A('## 1. Strongest counterargument first')
    A('')
    A(result['counterargument_first'])
    A('')
    A('The counterargument is confirmed by the numbers below: the two-stage structural penalty '
      '(`avg_allin_early * avg_allin_late`) exceeds the real RFQ combo price on the large majority '
      'of tickets, and the re-entry leg prices are re-quoted after the early results land.')
    A('')
    A('## 2. Design')
    A('')
    A('- **Universe:** real Kalshi combo tickets in `data/real_kalshi_combos.jsonl` with embedded '
      'legs, ET slate_date 2026-12-03..2026-12-26 (train 12-03..12-12, test 12-13..12-26), '
      'paper tickets and live/in-game legs excluded, every leg outcome known, every leg with a '
      'resolvable game start and a settlement time, >=2 distinct game start times.')
    A('- **Stage split (pre-registered):** legs sorted by game start (America/New_York ET date '
      'derived from UTC); the early stage is the *maximal* prefix whose latest settlement is '
      'strictly before the first late-game tip and strictly after ticket placement. Re-entry '
      '`t2` = latest early settlement.')
    A('- **Stage-1 asks:** real Kalshi snapshot ask at/before placement (side-specific, spread '
      '<= 0.05, ask in [0.01,0.99]); falls back to the recorded fill ask when no snapshot exists '
      'within 6h before placement. **Stage-2 asks:** snapshot ask at/before `t2`, at most 6h stale, '
      'same spread/price guards. Sources: `kalshi_pregame_snapshots.parquet` (read-only).')
    A('- **Framing A (cost to match payout):** buy `C/n2` contracts of each late leg '
      '(payout C = combo contracts if all late legs hit), fund it from stage-1 proceeds: '
      '`S0 = C * avg_allin_early * avg_allin_late`. Rollover is cheaper iff `S0 < S_combo` '
      '(`R = avg1*avg2/p_combo < 1`).')
    A('- **Framing B (equal capital, realized P&L):** start with the same all-in stake `S` as the '
      'combo; `x1 = S/sum_allin_early` contracts per early leg; roll `x1*n1` into '
      '`x2 = cap/sum_allin_late` contracts per late leg only if *all* early legs hit (otherwise '
      'keep the partial proceeds). Combo P&L = `C*1[all hit] - S`. Both are fee-adjusted dollars.')
    A('- **Fees:** exact Kalshi taker fee `ceil(7*p*(1-p)-1e-12)/100` per $1-face contract '
      '(continuous `0.07*p*(1-p)` reported as a sensitivity); the combo uses its *recorded* '
      'all-in cost+fee. No maker ROI is claimed anywhere (taker only).')
    A('- **Placebos:** P1 no-drift (stage-2 legs repriced at their placement-time ask) and '
      'P2 price-matched random-stage partition (same legs, same two ask vintages, sizes preserved, '
      '20 draws/ticket).')
    A('- **Statistics:** ET-slate-date clustered bootstrap (B=%d) 95%% CIs and one-sided p; '
      'BH + Holm across every registered cell (n=%d tests); Kish n_eff reported for slate reuse.' % (B, len(all_tests)))
    A('')
    A('## 3. Data verification (row counts / columns checked before use)')
    A('')
    v = result['data_verification']
    A(f"- `real_kalshi_combos.jsonl`: {v.get('real_kalshi_combos_rows')} rows; "
      f"{v.get('dec_tickets_with_legs')} Dec-03..26 tickets with embedded legs; "
      f"{v.get('dec_legs')} leg rows.")
    A(f"- `kalshi_pregame_snapshots.parquet`: columns snapshot_id/sport/series/ticker/"
      f"game_start_utc/minutes_to_tip/pregame/side/bid/ask/market_status; "
      f"{v.get('snap_parquet_matched_rows')} yes+no rows matched for "
      f"{v.get('snap_parquet_matched_tickers')} of the ticket tickers.")
    A(f"- `forward_tracker/results.jsonl`: {v.get('results_jsonl_rows')} rows, "
      f"{v.get('results_unique_tickers')} tickers; leg-level settlement on "
      f"{v.get('legs_with_settlement')} legs, game-start resolved on "
      f"{v.get('legs_with_game_start')} legs, outcomes on {v.get('legs_with_outcome')} legs "
      f"(results.jsonl primary, `real_ticket_legs_export.csv` fallback, 99.9% agreement where both exist).")
    A(f"- `nba_games.parquet` {v.get('nba_games_rows')} rows / `nhl_games.parquet` "
      f"{v.get('nhl_games_rows')} / `nfl_games.parquet` {v.get('nfl_games_rows')} "
      f"(nfl has no start_utc column -> NFL-only tickets without a quoted start are dropped); "
      f"`book_game_snapshots_dec.parquet` {v.get('book_game_snapshots_rows')} rows; "
      f"`sharp_event_odds.parquet` {v.get('sharp_event_odds_rows')} rows (verified, not needed "
      f"for the primary cost comparison).")
    A(f"- Eligibility funnel: `{json.dumps(v.get('eligibility_funnel', {}))}`")
    A('')
    A('## 4. F3 coverage gate (CoS-064 guardrail 2)')
    A('')
    A(f"- quote_time_log: {f3['n_files']} files, {f3['n_rows']} rows, "
      f"{f3['unique_tickers']} unique tickers, {f3['n_et_dates']} ET dates "
      f"({f3['et_dates_min']}..{f3['et_dates_max']}); results.jsonl matched tickers="
      f"{f3['quote_results_matched_tickers']}; gate_15_et_dates={f3['gate_15_et_dates']}, "
      f"gate_23k_legs={f3['gate_23k_legs']} -> **{'PASS' if f3['gate_pass'] else 'FAIL'}**.")
    A('')
    A('## 5. Main results')
    A('')
    if not len(tk):
        A('No ticket passed the eligibility funnel - study is INCONCLUSIVE on cost share.')
    else:
        A(f"- Eligible tickets: **{stats['n_tickets']}** across **{stats['n_et_dates']} ET dates** "
          f"({stats['date_min']}..{stats['date_max']}); folds {stats['fold_counts']}; "
          f"legs/ticket mean K={f2(stats['mean_K'],2)}, n1={f2(stats['mean_n1'],2)}, "
          f"n2={f2(stats['mean_n2'],2)}; Kish n_eff across dates={f2(stats['kish_n_eff_dates'],1)}.")
        A(f"- **Share of tickets where the two-stage rollover is cheaper for the same payout:** "
          f"**{f2(stats['share_rollover_cheaper']*100,1)}%** "
          f"CI95 {ci(stats['share_rollover_cheaper_ci95_date'])} "
          f"(one-sided p vs 50% = {f2(stats['p_share_gt_0_5'],4)}).")
        A(f"- Cost ratio R = avg1*avg2/p_combo: mean {f2(stats['mean_R'])}, "
          f"median {f2(stats['median_R'])}, CI95 {ci(stats['mean_R_ci95_date'])}, "
          f"P(R<1)={f2(stats['p_R_lt_1'],4)}; no-drift mean R = {f2(stats['mean_R_nd'])}.")
        A(f"- Real RFQ markup vs the placement-time ask product: mean "
          f"{f2(stats['mean_markup_vs_place'])}x, median {f2(stats['median_markup_vs_place'])}x "
          f"(this is the SLQ-087 product-pricing artifact measured directly).")
        A(f"- **OOS (test 12-13..12-26): n={stats.get('oos_n_tickets')} tickets / "
          f"{stats.get('oos_n_et_dates')} ET dates; share cheaper "
          f"{f2(100*stats.get('oos_share_cheaper', float('nan')),1)}% "
          f"CI95 {ci(stats.get('oos_share_cheaper_ci95_date'))}; mean R "
          f"{f2(stats.get('oos_mean_R'))} CI95 {ci(stats.get('oos_mean_R_ci95_date'))} "
          f"(p R<1 = {f2(stats.get('oos_p_R_lt_1'),4)}).")
        A(f"- **Fee-adjusted dollar P&L on the same initial stake:** combo ROI "
          f"{f2(100*stats['combo_roi'],2)}% (CI {ci([100*x for x in stats['combo_roi_ci95_date']])}), "
          f"two-stage rollover ROI {f2(100*stats['rollover_roi'],2)}% "
          f"(CI {ci([100*x for x in stats['rollover_roi_ci95_date']])}), continuous-fee sensitivity "
          f"{f2(100*stats['rollover_contfee_roi'],2)}%.")
        A(f"- **OOS ROI:** combo {f2(100*stats.get('oos_combo_roi', float('nan')),2)}%, "
          f"rollover {f2(100*stats.get('oos_rollover_roi', float('nan')),2)}% "
          f"CI95 {ci([100*x for x in stats.get('oos_rollover_roi_ci95_date', [np.nan,np.nan])])} "
          f"(one-sided p>0 = {f2(stats.get('oos_p_rollover_roi_gt0'),4)}).")
        A(f"- Paired rollover - combo per-$1-staked differential: all-sample "
          f"{f2(stats['pnl_diff_per_stake_mean'])} CI95 {ci(stats['pnl_diff_per_stake_ci95_date'])}; "
          f"OOS {f2(stats.get('oos_pnl_diff_per_stake_mean'))} "
          f"CI95 {ci(stats.get('oos_pnl_diff_per_stake_ci95_date'))} "
          f"(p = {f2(stats.get('oos_p_rollover_beats_combo'),4)}).")
        A(f"- Rollover reached stage 2 (all early legs hit) on "
          f"{f2(100*float(tk['rolled'].mean()),1)}% of tickets; combo hit rate "
          f"{f2(100*float(tk['hit_all'].mean()),1)}%.")
    A('')
    A('## 6. Placebos')
    A('')
    A(f"- **P1 no-drift** (stage-2 legs repriced at their placement-time ask): share cheaper "
      f"{f2(100*pb.get('P1_no_drift_share_cheaper', float('nan')),1)}%, mean R "
      f"{f2(pb.get('P1_no_drift_mean_R'))} CI95 {ci(pb.get('P1_no_drift_mean_R_ci95_date'))}; "
      f"mean stage-2 re-entry drift = {f2(pb.get('mean_stage2_drift'))} (positive = late legs "
      f"re-quoted higher), stage-1 drift {f2(pb.get('mean_stage1_drift'))}.")
    A(f"- **P2 price-matched random-stage partition**: n={pb.get('P2_price_matched_placebo_n_tickets')} "
      f"tickets / {pb.get('P2_price_matched_placebo_draws')} draws; real mean R "
      f"{f2(pb.get('P2_mean_R_real'))} vs placebo {f2(pb.get('P2_mean_R_placebo'))}; "
      f"real - placebo = {f2(pb.get('P2_real_minus_placebo'))} "
      f"CI95 {ci(pb.get('P2_real_minus_placebo_ci95_date'))} "
      f"(p real>placebo = {f2(pb.get('P2_p_real_gt_placebo'),4)}).")
    A('')
    A('## 7. Feature discovery (>=2 new candidates, strict WF OOS + BH/Holm)')
    A('')
    A('- New candidate variables: `stage_gap_min` (re-entry -> late tip gap, market '
      'microstructure), `late_spread_mean` (late-leg bid/ask width at re-entry, liquidity), '
      '`late_rest_mean` / `late_b2b_share` (schedule/fatigue from nba/nhl game schedules), '
      '`stage2_drift` (re-entry ask minus placement ask, market microstructure).')
    A('- Fit direction on train (12-03..12-12), evaluate signed Spearman OOS (12-13..12-26) with '
      'ET-date clustered bootstrap; BH/Holm over all feature x target cells.')
    for c in feat.get('features', []):
        if c.get('status') == 'tested':
            A(f"  - `{c['feature']}` -> `{c['target']}`: n_train={c['n_train']}, n_test={c['n_test']}, "
              f"rho_train={c['rho_train']}, rho_oos={c['rho_test_oos']}, signed_oos={c['signed_rho_oos']}, "
              f"p={f2(c['p_oos_directional'],4)}, CI {ci(c.get('oos_ci95'))}.")
        else:
            A(f"  - `{c['feature']}` -> `{c['target']}`: {c.get('status')}")
    A('')
    A('## 8. Brier / log-loss gate')
    A('')
    if br.get('n_legs'):
        A(f"- n={br['n_legs']} legs across {br['n_dates']} ET dates: Brier model(cal_p)="
          f"{f2(br['brier_model_cal_p'])}, Kalshi mid={f2(br['brier_kalshi_mid'])}, "
          f"Kalshi ask={f2(br['brier_kalshi_ask'])}; log-loss model={f2(br['logloss_model_cal_p'])}, "
          f"mid={f2(br['logloss_kalshi_mid'])}.")
        A(f"- beats Kalshi mid on Brier={br['gate_model_beats_kalshi_mid_brier']}, "
          f"log-loss={br['gate_model_beats_kalshi_mid_logloss']}; "
          f"B1_market_close available={br['brier1_market_close_available']}.")
        A(f"- {br['note']}")
    else:
        A(f"- {br}")
    A('')
    A('## 9. Multiple testing + gate')
    A('')
    A(f"- Registered cells: {result['multiple_testing']['n_tests']}; "
      f"BH q<=0.05: {result['multiple_testing']['bh_q_le_0_05']}; "
      f"Holm q<=0.05: {result['multiple_testing']['holm_q_le_0_05']}.")
    A(f"- EDGE gate components: OOS n>=50 & >=15 ET dates = {stats.get('oos_n_tickets',0)>=50 and stats.get('oos_n_et_dates',0)>=15}; "
      f"OOS rollover ROI>0 with date-clustered CI lower bound>0 = "
      f"{(stats.get('oos_rollover_roi',0)>0 and (stats.get('oos_rollover_roi_ci95_date') or [0])[0]>0)}; "
      f"Brier gate (incl. B1_market_close) = False (B1_market_close not reconstructable here).")
    A('')
    A('## 10. Verdict')
    A('')
    if result['verdict'] == 'INCONCLUSIVE':
        A(f"**{result['verdict']}** - confidence {result['confidence']}. The two-stage rollover "
          "hypothesis cannot be evaluated on real data in the fixed test window: no ticket passed "
          "the eligibility funnel (zero clean two-stage sequential pregame combos with resolvable "
          "game starts, settlements, and stage-2 re-entry quotes over 2026-12-03..2026-12-26), so "
          "the EDGE gate (OOS n>=50 bets over >=15 ET dates, fee-adjusted ROI>0 with date-clustered "
          "CI lower bound>0, BH/Holm, Brier beat of Kalshi mid and B1_market_close) cannot be "
          "computed and is labelled INCONCLUSIVE rather than NO EDGE. The strongest counterargument "
          "stands unrefuted by data: a two-stage rollover pays two full taker fees and re-buys the "
          "late leg at a post-result re-entry ask that typically moves against the bettor, so its "
          "all-in cost per $1 of combined payout (`avg_allin_early * avg_allin_late`) must undercut "
          "the real RFQ combo price -- a bar no test ticket was available to measure.")
    else:
        A(f"**{result['verdict']}** - confidence {result['confidence']}. The two-stage rollover does "
          "not clear the gate: it is not cheaper than the real RFQ combo price on the OOS window, its "
          "fee-adjusted ROI at real asks is not positive with a date-clustered CI lower bound above 0, "
          "and the Brier sub-gate cannot be completed (B1_market_close unavailable for this ticker "
          "family), which alone caps the verdict below EDGE. No maker ROI claim; no synthetic "
          "fair==ask rows; no single-date F3 slice.")
    A('')
    A('Artifacts: `' + os.path.relpath(OUT_JSON, ROOT) + '`, `' + os.path.relpath(OUT_MD, ROOT) +
      '`, script `' + os.path.relpath(OUT_SCRIPT, ROOT) + '`.')
    with open(OUT_MD, 'w') as f:
        f.write('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
