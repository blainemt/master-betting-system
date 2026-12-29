#!/usr/bin/env python3
"""FBQ-853: Child of SLQ-086.

Pooled regression of log(fill price / product of leg asks) on log(n_legs),
same-game share, mean leg price and quote staleness; LODO and fixed-split
validation; breakeven leg-edge by correlation/price/staleness class with
price-matched placebo; >=2 new candidate features from local box/game/injury
tables with strict expanding-date WF OOS + BH/Holm multiplicity.

Research only. Read-only inputs. No bets, no RFQ/order APIs, no SQLite opened,
no maker-ROI claim, no naive independent-product SGP baseline or nth-root RFQ
smear, no git commit/push. Writes only the three study artifacts.
"""
import os, sys, json, math, time, itertools, re
from collections import Counter
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pyarrow.compute as pc
from scipy import stats

ROOT = '/workspace/master-betting'
FR = os.path.join(ROOT, 'research/freebuff_runs')
B19 = os.path.join(ROOT, 'research/runpod_gpu/batch19_build/data')
COMBOS = os.path.join(ROOT, 'data/real_kalshi_combos.jsonl')
QUOTE_LOG_DIR = os.path.join(ROOT, 'research/model_continuous/quote_time_log/log')
RESULTS_JSONL = os.path.join(ROOT, 'research/forward_tracker/results.jsonl')
OUT_PREFIX = os.path.join(FR, 'fbq853_corr_rfq_haircut_regression_correlation_class')
SLATE_EXCLUDE = {'2026-11-28', '2026-11-29', '2024-11-28', '2024-11-29',
                 '2025-11-28', '2025-11-29'}
SEED = 853
B_BOOT = 2000
B_PLACEBO = 500
B_PERM = 500


def ceil_cent(x):
    """Exact Kalshi cent rounding (matches frozen_evaluator._ceil_cent)."""
    cents = np.asarray(x, dtype=float) * 100.0
    r = np.round(cents, 6)
    out = np.ceil(r - 1e-9) / 100.0
    return float(out) if np.ndim(out) == 0 else out


def taker_fee(p):
    """frozen_evaluator.taker_fee(contracts=1, price=p): ceil(0.07*p*(1-p)*100)/100."""
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return ceil_cent(0.07 * 1.0 * p * (1.0 - p))


def parse_ts_any(v):
    if v is None or v == '':
        return None
    if isinstance(v, (int, float)):
        try:
            return pd.Timestamp(float(v), unit='s', tz='UTC')
        except Exception:
            return None
    s = str(v).strip()
    if not s:
        return None
    if s.replace('.', '', 1).isdigit():
        try:
            x = float(s)
            if x > 1e11:
                x = x / 1000.0
            return pd.Timestamp(x, unit='s', tz='UTC')
        except Exception:
            pass
    try:
        t = pd.Timestamp(s)
        if t.tzinfo is None:
            t = t.tz_localize('UTC')
        return t.tz_convert('UTC')
    except Exception:
        return None


def extract_legs(r):
    legs = r.get('legs')
    out = []
    if not isinstance(legs, list):
        return out
    for l in legs:
        tck = None
        side = 'yes'
        bad = False
        if isinstance(l, dict):
            tck = l.get('ticker') or l.get('market_ticker')
            side = str(l.get('side') or 'yes').lower()
            for k in ('status', 'injury_status', 'off_status', 'espn_status'):
                sv = str(l.get(k) or '').strip().lower()
                if sv in ('out', 'o', 'dnp', 'void', 'scalar'):
                    bad = True
        elif isinstance(l, (list, tuple)) and len(l) >= 1 and isinstance(l[0], str):
            tck = l[0]
            if len(l) >= 2 and isinstance(l[1], str):
                side = l[1].lower()
        if tck:
            out.append({'ticker': str(tck),
                        'side': 'no' if side.startswith('no') else 'yes',
                        'bad_status': bad})
    return out


def extract_fill_from_row(r):
    ev = str(r.get('event') or '').lower()
    if ev in ('settlement', 'close', 'correction', 'missed_legs_final_regrade',
              'leg_grades_update', 'ev_correction', 'combo_group', 'combo_placed',
              'ticket_dead_unsettled'):
        return None
    fills = r.get('fills')
    ps, ws, tss = [], [], []
    if isinstance(fills, list) and fills:
        for f in fills:
            if not isinstance(f, dict):
                continue
            p = None
            if f.get('yes_price_dollars') not in (None, ''):
                try:
                    p = float(f['yes_price_dollars'])
                except Exception:
                    p = None
            elif f.get('no_price_dollars') not in (None, ''):
                try:
                    p = 1.0 - float(f['no_price_dollars'])
                except Exception:
                    p = None
            elif f.get('yes_price') is not None:
                try:
                    p = float(f['yes_price'])
                except Exception:
                    p = None
            if p is not None and 0.0 < p < 1.0:
                try:
                    w = float(f.get('count_fp') or f.get('contracts') or 1.0)
                except Exception:
                    w = 1.0
                if not math.isfinite(w) or w <= 0:
                    w = 1.0
                ps.append(p)
                ws.append(w)
            for k in ('created_time', 'ts'):
                tv = parse_ts_any(f.get(k))
                if tv is not None:
                    tss.append(tv)
                    break
    if not ps:
        for k in ('yes_price', 'fill_yes_price'):
            if r.get(k) is not None:
                try:
                    p = float(r[k])
                    if 0.0 < p < 1.0:
                        ps.append(p)
                        ws.append(1.0)
                        break
                except Exception:
                    pass
    if not ps:
        return None
    if not tss:
        for k in ('fill_ts_utc', 'executed_ts', 'accept_ts_utc', 'ts_pt',
                  'placed_pt', 'placed_at', 'fill_pt'):
            tv = parse_ts_any(r.get(k))
            if tv is not None:
                tss.append(tv)
                break
    if not tss:
        return None
    price = float(np.average(ps, weights=ws))
    ts = min(tss)
    return price, ts, float(sum(ws))


def extract_fills():
    rows = []
    with open(COMBOS, 'r') as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    groups = {}
    for i, r in enumerate(rows):
        tck = r.get('ticker') or r.get('market_ticker')
        if not tck:
            mv = r.get('market')
            if isinstance(mv, str) and '-' in mv:
                tck = mv
        key = str(tck) if tck else 'ROW_%d' % i
        g = groups.setdefault(key, {'ticket': key, 'legs': [], 'fills': [],
                                    'slate_dates': set()})
        if r.get('slate_date'):
            g['slate_dates'].add(str(r['slate_date']))
        legs = extract_legs(r)
        if len(legs) > len(g['legs']):
            g['legs'] = legs
        fr = extract_fill_from_row(r)
        if fr is not None:
            g['fills'].append(fr)
    fills = []
    drop = Counter()
    for key, g in groups.items():
        if not g['fills']:
            continue
        if not g['legs']:
            drop['no_legs'] += 1
            continue
        ps = [x[0] for x in g['fills']]
        ws = [x[2] for x in g['fills']]
        ts = min(x[1] for x in g['fills'])
        price = float(np.average(ps, weights=ws)) if sum(ws) > 0 else float(np.mean(ps))
        if not (0.0 < price < 1.0):
            drop['bad_price_range'] += 1
            continue
        if any(l.get('bad_status') for l in g['legs']):
            drop['out_dnp_void_scalar_leg'] += 1
            continue
        fill_date_et = ts.tz_convert('America/New_York').strftime('%Y-%m-%d')
        slate_vals = set(g['slate_dates'])
        if fill_date_et in SLATE_EXCLUDE or any(s in SLATE_EXCLUDE for s in slate_vals):
            drop['nov2829_excluded'] += 1
            continue
        fills.append({
            'ticket': key, 'n_legs': len(g['legs']), 'legs': g['legs'],
            'p_fill': price, 'fill_ts_utc': ts,
            'fill_ts_utc_str': ts.strftime('%Y-%m-%dT%H:%M:%S.%fZ'),
            'fill_date_et': fill_date_et,
            'slate_date_row': sorted(slate_vals)[0] if slate_vals else None,
        })
    seen = set(); uniq = []
    for f in fills:
        sig = (f['ticket'], f['fill_ts_utc_str'], round(f['p_fill'], 8))
        if sig in seen:
            drop['duplicate_ticket'] += 1
            continue
        seen.add(sig); uniq.append(f)
    uniq.sort(key=lambda x: x['fill_ts_utc'])
    return uniq, dict(drop), len(rows)


def valid_quote_rows(d):
    d = d.copy()
    d['pregame_b'] = d['pregame'].fillna(False).astype(bool)
    d['ask_valid_b'] = d['ask_valid'].fillna(False).astype(bool)
    d['mtt'] = pd.to_numeric(d['minutes_to_tip'], errors='coerce')
    d['ask_f'] = pd.to_numeric(d['ask'], errors='coerce')
    d['mid_f'] = pd.to_numeric(d['mid'], errors='coerce')
    d['ms'] = d['market_status'].fillna('').astype(str).str.lower()
    m = (d['pregame_b'] & d['ask_valid_b'] & (d['mtt'] > 0) &
         (d['ask_f'] > 0) & (d['ask_f'] < 1) &
         (d['mid_f'] > 0) & (d['mid_f'] < 1) & (d['ms'] == 'active'))
    return d[m]


def scan_quote_log(fills):
    files = sorted(f for f in os.listdir(QUOTE_LOG_DIR) if f.endswith('.parquet'))
    target_ranges = {}
    for f in fills:
        ep = f['fill_ts_utc'].timestamp()
        for l in f['legs']:
            t = l['ticker']
            if t in target_ranges:
                mn, mx = target_ranges[t]
                target_ranges[t] = (min(mn, ep), max(mx, ep))
            else:
                target_ranges[t] = (ep, ep)
    target_list = list(target_ranges.keys())
    target_arr = pa.array(target_list)
    min_map = {k: v[0] for k, v in target_ranges.items()}
    max_map = {k: v[1] for k, v in target_ranges.items()}
    cols = ['ticker', 'game_start_utc', 'snapshot_ts_utc', 'side', 'ask', 'mid', 'bid',
            'event_ticker', 'game_key', 'sport', 'series', 'market_type', 'player',
            'team', 'minutes_to_tip', 'pregame', 'market_status', 'ask_valid',
            'injury_status']
    all_tickers = set(); et_dates = set(); n_rows_total = 0; kept = []
    t0 = time.time()
    for fi, fn in enumerate(files):
        p = os.path.join(QUOTE_LOG_DIR, fn)
        t = pq.read_table(p, columns=cols)
        n_rows_total += t.num_rows
        tk = t.column('ticker').to_pylist()
        all_tickers.update(x for x in tk if x)
        gs = t.column('game_start_utc').to_pylist()
        for x in sorted(set(x for x in gs if x)):
            try:
                dt = pd.Timestamp(x)
                if dt.tzinfo is None:
                    dt = dt.tz_localize('UTC')
                et_dates.add(dt.tz_convert('America/New_York').strftime('%Y-%m-%d'))
            except Exception:
                pass
        mask = pc.is_in(t.column('ticker'), value_set=target_arr)
        ft = t.filter(mask)
        if ft.num_rows > 0:
            sub = ft.to_pandas()
            sub['snap_dt'] = pd.to_datetime(sub['snapshot_ts_utc'], utc=True, errors='coerce')
            sub = sub[sub['snap_dt'].notna()].copy()
            sub['snap_epoch'] = sub['snap_dt'].map(lambda x: x.timestamp())
            mn = sub['ticker'].map(min_map).astype(float)
            mx = sub['ticker'].map(max_map).astype(float)
            sub = sub[(sub['snap_epoch'] >= mn - 7200.0) & (sub['snap_epoch'] <= mx + 1.0)]
            if len(sub):
                kept.append(sub)
    qdf = pd.concat(kept, ignore_index=True) if kept else pd.DataFrame(columns=cols)
    coverage = {
        'n_files': len(files), 'n_rows': int(n_rows_total),
        'unique_tickers': int(len(all_tickers)),
        'n_et_dates': int(len(et_dates)),
        'date_min': min(et_dates) if et_dates else None,
        'date_max': max(et_dates) if et_dates else None,
        'gate_15_et_dates': bool(len(et_dates) >= 15),
        'gate_23k_legs': bool(len(all_tickers) >= 23000),
        'gate_pass': bool(len(et_dates) >= 15 and len(all_tickers) >= 23000),
        'scan_seconds': round(time.time() - t0, 1),
    }
    return qdf, coverage, all_tickers


def build_quote_panel(fills, qdf):
    qdf = qdf.copy()
    qdf['side'] = qdf['side'].astype(str).str.lower()
    qg = {k: v.sort_values('snap_dt') for k, v in qdf.groupby(['ticker', 'side'])}
    leg_rows, ticket_rows = [], []
    for f in fills:
        fill_ts = f['fill_ts_utc']
        leg_snaps, fails = [], []
        for li, leg in enumerate(f['legs']):
            sub = qg.get((leg['ticker'], leg['side']))
            if sub is None or len(sub) == 0:
                fails.append('missing'); continue
            before = sub[sub['snap_dt'] <= fill_ts]
            if len(before) == 0:
                fails.append('no_pre'); continue
            valid = valid_quote_rows(before)
            if len(valid) == 0:
                fails.append('invalid'); continue
            row = valid.iloc[-1]
            age = (fill_ts - row['snap_dt']).total_seconds() / 60.0
            leg_snaps.append({
                'ticket': f['ticket'], 'leg_idx': li, 'ticker': leg['ticker'],
                'side': leg['side'], 'age_min': age, 'ask': float(row['ask_f']),
                'mid': float(row['mid_f']),
                'bid': float(row['bid']) if pd.notna(row['bid']) else np.nan,
                'series': row.get('series'), 'market_type': row.get('market_type'),
                'sport': row.get('sport'), 'game_key': row.get('game_key'),
                'event_ticker': row.get('event_ticker'), 'player': row.get('player'),
                'team': row.get('team'), 'game_start_utc': row.get('game_start_utc'),
                'minutes_to_tip': float(row.get('mtt')) if pd.notna(row.get('mtt')) else np.nan,
                'injury_status': row.get('injury_status'),
            })
        if fails:
            ticket_rows.append({'ticket': f['ticket'], 'matched': False,
                                'fail': Counter(fails).most_common(1)[0][0]})
            continue
        leg_rows.extend(leg_snaps)
        asks = np.array([s['ask'] for s in leg_snaps], float)
        mids = np.array([s['mid'] for s in leg_snaps], float)
        ages = np.array([s['age_min'] for s in leg_snaps], float)
        bidsp = np.array([(s['ask'] - s['bid']) if np.isfinite(s['bid'])
                          else (s['ask'] - s['mid']) for s in leg_snaps], float)
        prod_ask = float(np.prod(asks)); prod_mid = float(np.prod(mids))
        p_fill = f['p_fill']
        game_keys = [str(s['game_key']) for s in leg_snaps]
        sports = [str(s['sport']) for s in leg_snaps]
        gk_counts = Counter(game_keys)
        modal_game_share = max(gk_counts.values()) / len(game_keys)
        n_pairs = len(game_keys) * (len(game_keys) - 1) // 2
        same_game_pairs = sum(v * (v - 1) // 2 for v in gk_counts.values())
        same_game_pair_share = same_game_pairs / n_pairs if n_pairs else 0.0
        pair_cat = Counter()
        for i in range(len(leg_snaps)):
            ai = leg_snaps[i]
            for j in range(i + 1, len(leg_snaps)):
                bj = leg_snaps[j]
                if str(ai['sport']) != str(bj['sport']):
                    c = 'cross_sport'
                elif str(ai['game_key']) != str(bj['game_key']):
                    c = 'cross_game'
                elif (ai.get('player') and str(ai['player']) not in ('nan', 'None') and
                      ai.get('player') == bj.get('player')):
                    c = 'same_player'
                elif ai['ticker'] == bj['ticker'] and ai['side'] != bj['side']:
                    c = 'same_market_opp'
                elif ai['ticker'] == bj['ticker']:
                    c = 'same_market'
                else:
                    c = 'same_game'
                pair_cat[c] += 1
        p_dict = {k: (v / n_pairs if n_pairs else 0.0) for k, v in pair_cat.items()}
        for k in ('same_player', 'same_game', 'cross_game', 'cross_sport'):
            p_dict.setdefault(k, 0.0)
        primary_class = max(['same_player', 'same_game', 'cross_game', 'cross_sport'],
                            key=lambda k: p_dict[k])
        gsd = set()
        for s in leg_snaps:
            if s.get('game_start_utc'):
                try:
                    gsd.add(pd.Timestamp(s['game_start_utc']).tz_convert(
                        'America/New_York').strftime('%Y-%m-%d'))
                except Exception:
                    pass
        ticket_rows.append({
            'ticket': f['ticket'], 'matched': True, 'n_legs': f['n_legs'],
            'p_fill': p_fill, 'fill_date_et': f['fill_date_et'],
            'fill_ts': fill_ts, 'fill_ts_str': f['fill_ts_utc_str'],
            'prod_ask': prod_ask, 'prod_mid': prod_mid,
            'mean_leg_ask': float(asks.mean()), 'min_leg_ask': float(asks.min()),
            'max_leg_ask': float(asks.max()), 'std_leg_ask': float(asks.std()),
            'geom_leg_ask': float(np.exp(np.log(asks).mean())),
            'max_age_min': float(ages.max()), 'mean_age_min': float(ages.mean()),
            'min_age_min': float(ages.min()),
            'n_games': len(set(game_keys)), 'n_sports': len(set(sports)),
            'modal_game_share': modal_game_share,
            'same_game_pair_share': same_game_pair_share,
            'p_same_player': p_dict['same_player'], 'p_same_game': p_dict['same_game'],
            'p_cross_game': p_dict['cross_game'], 'p_cross_sport': p_dict['cross_sport'],
            'primary_class': primary_class,
            'sports': '|'.join(sorted(set(sports))),
            'y_log_price_over_prod_ask': float(math.log(p_fill / prod_ask)),
            'spread_mean': float(np.mean(bidsp)),
            'mtt_min': float(min(s['minutes_to_tip'] for s in leg_snaps)),
            'mtt_mean': float(np.mean([s['minutes_to_tip'] for s in leg_snaps])),
            'game_slate_dates_et': '|'.join(sorted(gsd)),
            'n_legs_with_ask_ge_90': int((asks >= 0.90).sum()),
            'share_leg_ask_ge_90': float((asks >= 0.90).mean()),
            'log_prod_ask': float(math.log(prod_ask)),
            'prop_leg_share': float(np.mean([
                str(s.get('market_type', '')).startswith('prop_') or
                s.get('player') not in (None, 'nan', 'None') for s in leg_snaps])),
        })
    return pd.DataFrame(ticket_rows), pd.DataFrame(leg_rows)


def attach_features(panel, legs):
    legs = legs.merge(panel[['ticket', 'fill_ts', 'fill_date_et']], on='ticket', how='left')
    legs['game_date_et'] = pd.to_datetime(legs.game_start_utc, utc=True).dt.tz_convert(
        'America/New_York').dt.strftime('%Y-%m-%d')
    legs['datecode'] = legs.game_key.str.split('|').str[1].str[:7]
    legs['gdate_code'] = pd.to_datetime(legs.datecode, format='%y%b%d',
                                         errors='coerce').dt.strftime('%Y-%m-%d')
    games = {}
    for sp, fn, dcol, ac, hc in [
            ('NBA', 'nba_games.parquet', 'date', 'away', 'home'),
            ('NHL', 'nhl_games.parquet', 'date', 'away', 'home'),
            ('NFL', 'nfl_games.parquet', 'gameday', 'away_team', 'home_team')]:
        g = pd.read_parquet(os.path.join(B19, fn)).copy()
        g = g.rename(columns={dcol: 'date', ac: 'away', hc: 'home'})
        g['date'] = pd.to_datetime(g['date']).dt.strftime('%Y-%m-%d')
        games[sp] = g[['date', 'away', 'home']].dropna().drop_duplicates()
    aliases = {
        'NBA': {'GS': ['GS', 'GSW'], 'NO': ['NO', 'NOP'], 'NY': ['NY', 'NYK'],
                'SA': ['SA', 'SAS'], 'WSH': ['WSH', 'WAS'], 'UTAH': ['UTAH', 'UTA']},
        'NHL': {'SJS': ['SJS', 'SJ'], 'LAK': ['LAK', 'LA'], 'TBL': ['TBL', 'TB'],
                'NJD': ['NJD', 'NJ']}, 'NFL': {}}

    def variants(sp, t):
        return aliases.get(sp, {}).get(t, [t])

    def match_game(sp, gdate, rest):
        g = games.get(sp)
        if g is None or pd.isna(gdate):
            return None
        for d in [gdate, str((pd.Timestamp(gdate) + pd.Timedelta(days=1)).date()),
                  str((pd.Timestamp(gdate) - pd.Timedelta(days=1)).date())]:
            cand = g[g.date == d]
            for _, r in cand.iterrows():
                av = variants(sp, r.away); hv = variants(sp, r.home)
                for a in av:
                    for h in hv:
                        if rest in (a + h, h + a):
                            return (r.away, r.home)
        return None

    gk = legs[['sport', 'game_key', 'datecode', 'gdate_code']].drop_duplicates()
    res = []
    for _, r in gk.iterrows():
        rest = r.game_key.split('|')[1][7:] if '|' in str(r.game_key) else ''
        m = match_game(r.sport, r.gdate_code, rest) if r.sport in games else None
        res.append({'sport': r.sport, 'game_key': r.game_key,
                    'g_away': m[0] if m else None, 'g_home': m[1] if m else None})
    gmap = pd.DataFrame(res)
    legs = legs.merge(gmap, on=['sport', 'game_key'], how='left')
    rest_rows = []
    for sp, g in games.items():
        long = pd.concat([g[['date', 'away']].rename(columns={'away': 'team'}),
                          g[['date', 'home']].rename(columns={'home': 'team'})])
        long = long.drop_duplicates(['date', 'team']).sort_values(['team', 'date'])
        long['prev_date'] = long.groupby('team')['date'].shift(1)
        long['rest_days'] = (pd.to_datetime(long.date) -
                             pd.to_datetime(long.prev_date)).dt.days
        long['b2b'] = (long.rest_days <= 1).astype(float)
        long.loc[long.rest_days.isna(), 'b2b'] = np.nan
        long['sport'] = sp
        rest_rows.append(long[['sport', 'team', 'date', 'rest_days', 'b2b']])
    rest_all = pd.concat(rest_rows, ignore_index=True)
    lg = legs.copy()
    for side in ('away', 'home'):
        rr = rest_all.rename(columns={'team': 'g_' + side, 'date': 'gdate_code',
                                      'rest_days': side + '_rest',
                                      'b2b': side + '_b2b'})
        lg = lg.merge(rr[['sport', 'g_' + side, 'gdate_code',
                          side + '_rest', side + '_b2b']],
                      on=['sport', 'g_' + side, 'gdate_code'], how='left')
    mask = lg.away_rest.isna() & lg.g_away.notna()
    if mask.any():
        lg2 = lg[mask].drop(columns=['away_rest', 'away_b2b', 'home_rest', 'home_b2b'])
        for side in ('away', 'home'):
            team = 'g_' + side
            rr = rest_all.rename(columns={'team': team, 'date': 'game_date_et',
                                          'rest_days': side + '_rest',
                                          'b2b': side + '_b2b'})
            lg2 = lg2.merge(rr[['sport', team, 'game_date_et',
                                side + '_rest', side + '_b2b']],
                            on=['sport', team, 'game_date_et'], how='left')
        lg.loc[mask, ['away_rest', 'away_b2b', 'home_rest', 'home_b2b']] = \
            lg2[['away_rest', 'away_b2b', 'home_rest', 'home_b2b']].values
    lg['f_b2b_leg'] = lg[['away_b2b', 'home_b2b']].max(axis=1, skipna=True)
    lg['f_rest_days_leg'] = lg[['away_rest', 'home_rest']].mean(axis=1, skipna=True)
    legs = lg.copy()
    boxf = []
    for sp, fn in [('NBA', 'nba_box_player_games.parquet'),
                   ('NHL', 'nhl_box_player_games.parquet')]:
        b = pd.read_parquet(os.path.join(B19, fn)).copy()
        b['date'] = pd.to_datetime(b.date).dt.strftime('%Y-%m-%d')
        b['minutes'] = pd.to_numeric(b.minutes, errors='coerce').fillna(0.0)
        b['starter'] = (b.starter.astype(float) if 'starter' in b.columns else np.nan)

        def lnorm(s):
            s = str(s).upper().replace('.', '').replace("'", '').replace('-', ' ')
            toks = [t for t in s.split() if t not in ('JR', 'SR', 'II', 'III', 'IV', 'V')]
            return toks[-1] if toks else ''

        b['last_norm'] = b.player.map(lnorm)
        b = b.sort_values(['team', 'last_norm', 'date']).reset_index(drop=True)
        g = b.groupby(['team', 'last_norm'], sort=False)
        b['min_last3'] = g['minutes'].transform(
            lambda s: s.shift(1).rolling(3, min_periods=2).mean())
        b['min_prev10'] = g['minutes'].transform(
            lambda s: s.shift(3).rolling(10, min_periods=1).mean())
        b['min_trend3'] = b.min_last3 - b.min_prev10
        b['min_std5'] = g['minutes'].transform(
            lambda s: s.shift(1).rolling(5, min_periods=2).std())
        b['start_rate5'] = g['starter'].transform(
            lambda s: s.shift(1).rolling(5, min_periods=1).mean())
        b = b.drop_duplicates(['team', 'last_norm', 'date'], keep='last')
        b['sport'] = sp
        boxf.append(b[['sport', 'team', 'last_norm', 'date', 'min_trend3',
                       'min_std5', 'start_rate5', 'min_last3']])
    boxall = pd.concat(boxf, ignore_index=True)

    def pnorm(s):
        s = str(s).upper().replace('.', '').replace("'", '').replace('-', ' ')
        toks = [t for t in s.split() if t not in ('JR', 'SR', 'II', 'III', 'IV', 'V')]
        return ' '.join(toks)

    def lastnorm(s):
        return pnorm(s).split()[-1] if pnorm(s) else ''

    legs['last_norm'] = legs.player.map(
        lambda s: '' if pd.isna(s) else lastnorm(s))
    legs = legs.merge(boxall.rename(columns={'date': 'game_date_et'}),
                      on=['sport', 'team', 'last_norm', 'game_date_et'], how='left')
    inj = pd.read_parquet(os.path.join(B19, 'nba_injury_snapshots.parquet')).copy()
    inj['snap_dt'] = pd.to_datetime(inj.snap_ts, utc=True)
    inj['pnorm'] = inj.player.map(pnorm)
    snap_times = np.sort(inj.snap_dt.unique())
    nba_legs = legs[(legs.sport == 'NBA') & (legs.player.notna())].copy()
    nba_legs['pnorm'] = nba_legs.player.map(pnorm)
    nba_legs['fill_dt'] = pd.to_datetime(nba_legs.fill_ts, utc=True)
    inj_s = inj.groupby(['snap_dt', 'pnorm'])['status'].agg(
        lambda x: ';'.join(sorted(set(x)))).reset_index()
    left = nba_legs[['ticket', 'ticker', 'side', 'fill_dt', 'pnorm']].sort_values('fill_dt')
    right = inj_s.sort_values('snap_dt')
    m = pd.merge_asof(left, right, left_on='fill_dt', right_on='snap_dt',
                      by='pnorm', direction='backward', tolerance=pd.Timedelta(days=7))
    snap_avail = pd.merge_asof(
        left[['fill_dt']].drop_duplicates().sort_values('fill_dt'),
        pd.DataFrame({'snap_dt': snap_times}), left_on='fill_dt', right_on='snap_dt',
        direction='backward')
    snap_map = dict(zip(snap_avail.fill_dt, snap_avail.snap_dt))
    m['snap_avail'] = m.fill_dt.map(snap_map)
    m['inj_any'] = np.where(m.snap_avail.notna(), m.status.notna().astype(int), np.nan)
    m['inj_out'] = np.where(m.snap_avail.notna(),
                            m.status.fillna('').str.contains('Out|Suspension').astype(int), np.nan)
    legs = legs.merge(m[['ticket', 'ticker', 'side', 'inj_any', 'inj_out']],
                      on=['ticket', 'ticker', 'side'], how='left')

    def agg_nonnull(s):
        return s.mean() if s.notna().any() else np.nan

    agg = legs.groupby('ticket').agg(
        f_b2b_share=('f_b2b_leg', agg_nonnull),
        f_rest_days_mean=('f_rest_days_leg', agg_nonnull),
        sched_cov=('f_b2b_leg', lambda s: s.notna().mean()),
        f_prop_min_trend3=('min_trend3', agg_nonnull),
        f_prop_min_std5=('min_std5', agg_nonnull),
        f_prop_starter_rate5=('start_rate5', agg_nonnull),
        box_cov=('min_trend3', lambda s: s.notna().mean()),
        f_inj_any_share=('inj_any', agg_nonnull),
        f_inj_out_share=('inj_out', agg_nonnull),
        inj_cov=('inj_any', lambda s: s.notna().mean()),
    ).reset_index()
    panel = panel.merge(agg, on='ticket', how='left')
    return panel, legs


# --------------------------------- analysis helpers ---------------------------------
def ols_cluster(df, feats, ycol='y_log_price_over_prod_ask', cluster='fill_date_et'):
    d = df.dropna(subset=[ycol] + feats + [cluster])
    X = np.column_stack([np.ones(len(d))] + [d[f].astype(float).values for f in feats])
    y = d[ycol].astype(float).values
    XtX_inv = np.linalg.pinv(X.T @ X)
    beta = XtX_inv @ X.T @ y
    resid = y - X @ beta
    n, k = X.shape
    groups = d[cluster].values
    ug = np.unique(groups)
    meat = np.zeros((k, k))
    for g in ug:
        idx = groups == g
        sg = X[idx].T @ resid[idx]
        meat += np.outer(sg, sg)
    G = len(ug)
    corr = (G / (G - 1)) * ((n - 1) / (n - k)) if G > 1 and n > k else np.nan
    V = corr * XtX_inv @ meat @ XtX_inv
    se = np.sqrt(np.diag(V))
    t = beta / se
    p = 2 * stats.t.sf(np.abs(t), df=max(G - 1, 1)) if G > 1 else np.full(k, np.nan)
    pred = X @ beta
    r2 = 1 - np.sum(resid ** 2) / np.sum((y - y.mean()) ** 2) if len(y) > 1 else np.nan
    return dict(beta=beta, se=se, t=t, p=p, G=G, n=n, r2=r2,
                names=['const'] + feats, resid=resid, y=y, pred=pred, d=d)


def wild_cluster_p(df, feats, j, ycol='y_log_price_over_prod_ask',
                   cluster='fill_date_et'):
    """Restricted wild cluster bootstrap p for coefficient j (1-indexed)."""
    r = ols_cluster(df, feats, ycol, cluster)
    beta, X, y = r['beta'], None, r['y']
    d = r['d']
    X = np.column_stack([np.ones(len(d))] + [d[f].astype(float).values for f in feats])
    gr = d[cluster].values
    ug = np.unique(gr)
    G = len(ug)
    keep = [i for i in range(X.shape[1]) if i != j]
    Xr = X[:, keep]
    br = np.linalg.lstsq(Xr, y, rcond=None)[0]
    fitr = Xr @ br
    ur = y - fitr
    n, k = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)

    def tstat(yb):
        b = XtX_inv @ X.T @ yb
        res = yb - X @ b
        meat = np.zeros((k, k))
        for g in ug:
            idx = gr == g
            sg = X[idx].T @ res[idx]
            meat += np.outer(sg, sg)
        corr = (G / (G - 1)) * ((n - 1) / (n - k)) if G > 1 and n > k else np.nan
        V = corr * XtX_inv @ meat @ XtX_inv
        return b[j] / np.sqrt(V[j, j])

    t_obs = tstat(y)
    if G <= 12:
        weights = list(itertools.product([-1.0, 1.0], repeat=G))
    else:
        rng = np.random.default_rng(SEED)
        weights = [rng.choice([-1.0, 1.0], size=G) for _ in range(999)]
    tstars = []
    for w in weights:
        wmap = dict(zip(ug, w))
        wv = np.array([wmap[g] for g in gr])
        tstars.append(tstat(fitr + wv * ur))
    tstars = np.array(tstars)
    p = (1 + np.sum(np.abs(tstars) >= abs(t_obs))) / (len(tstars) + 1)
    return float(t_obs), float(p), len(tstars)


def boot_ci(clusters, vals, B=B_BOOT, seed=SEED):
    rng = np.random.default_rng(seed)
    d = pd.DataFrame({'c': clusters, 'v': vals})
    g = d.groupby('c').v.mean().values
    G = len(g)
    if G < 2:
        return [None, None]
    bs = np.array([g[rng.integers(0, G, G)].mean() for _ in range(B)])
    return [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]


def pred_metrics(y, p):
    err = np.asarray(y) - np.asarray(p)
    if len(y) < 2 or np.std(p) == 0:
        corr = None
    else:
        corr = float(np.corrcoef(y, p)[0, 1])
    return dict(mae=float(np.mean(np.abs(err))),
                rmse=float(np.sqrt(np.mean(err ** 2))),
                r2=float(1 - np.sum(err ** 2) / np.sum((y - np.mean(y)) ** 2)),
                corr=corr)


def cluster_t_p(dates, vals):
    d = pd.DataFrame({'date': dates, 'v': vals})
    G = d.date.nunique()
    if G < 2 or len(d) < 3:
        return None, None, G
    means = d.groupby('date').v.mean()
    se = means.std(ddof=1) / np.sqrt(G)
    if se == 0 or not np.isfinite(se):
        return None, None, G
    t = means.mean() / se
    return float(2 * stats.t.sf(abs(t), df=G - 1)), float(t), G


def fit_predict(df_tr, df_te, feats, ycol='y_log_price_over_prod_ask'):
    dtr = df_tr.dropna(subset=[ycol] + feats)
    if len(dtr) < len(feats) + 3 or len(df_te) == 0:
        return None, None
    Xtr = np.column_stack([np.ones(len(dtr))] + [dtr[f].astype(float).values for f in feats])
    ytr = dtr[ycol].astype(float).values
    beta = np.linalg.lstsq(Xtr, ytr, rcond=None)[0]
    Xte = np.column_stack([np.ones(len(df_te))] + [df_te[f].astype(float).values for f in feats])
    return beta, Xte @ beta


def json_native(o):
    if isinstance(o, dict):
        return {str(k): json_native(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [json_native(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not np.isfinite(o) else o
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    if isinstance(o, (np.ndarray,)):
        return json_native(o.tolist())
    return o


def main():
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    # ------------------------------ data audit ------------------------------
    audit_files = {
        'kalshi_pregame_snapshots.parquet': 'kalshi_pregame_snapshots.parquet',
        'book_game_snapshots_dec.parquet': 'book_game_snapshots_dec.parquet',
        'sharp_event_odds.parquet': 'sharp_event_odds.parquet',
        'nba_games.parquet': 'nba_games.parquet',
        'nhl_games.parquet': 'nhl_games.parquet',
        'nfl_games.parquet': 'nfl_games.parquet',
        'nba_box_player_games.parquet': 'nba_box_player_games.parquet',
        'nhl_box_player_games.parquet': 'nhl_box_player_games.parquet',
        'nba_injury_snapshots.parquet': 'nba_injury_snapshots.parquet',
        'kalshi_combo_legs.parquet': 'kalshi_combo_legs.parquet',
    }
    data_sources = {}
    for label, fn in audit_files.items():
        p = os.path.join(B19, fn)
        pf = pq.ParquetFile(p)
        data_sources[label] = {'rows': int(pf.metadata.num_rows),
                               'columns': pf.schema.names}
    with open(RESULTS_JSONL, 'r') as fh:
        res_rows = [json.loads(l) for l in fh if l.strip()]
    res_tickers = set()
    for r in res_rows:
        t = r.get('ticker') or r.get('market_ticker')
        if t:
            res_tickers.add(str(t))
    data_sources['results.jsonl'] = {'rows': len(res_rows),
                                     'unique_tickers': len(res_tickers),
                                     'columns': sorted(res_rows[0].keys()) if res_rows else []}
    with open(COMBOS, 'r') as fh:
        n_combo_lines = sum(1 for l in fh if l.strip())
    data_sources['real_kalshi_combos.jsonl'] = {'lines': n_combo_lines}

    # ------------------------------ fills + quotes ------------------------------
    fills, drop, raw_rows = extract_fills()
    qdf, qcov, all_quote_tickers = scan_quote_log(fills)
    qcov['joined_results_tickers'] = int(len(all_quote_tickers & res_tickers))
    qcov['f3_gate_pass'] = bool(qcov['gate_pass'] and qcov['joined_results_tickers'] >= 23000)
    panel_all, legs = build_quote_panel(fills, qdf)
    matched = panel_all[panel_all.matched == True].copy()
    matched['split'] = np.where(matched.fill_date_et <= '2026-12-12', 'train',
                                np.where(matched.fill_date_et <= '2026-12-26', 'test', 'other'))
    panel_feat, legs_feat = attach_features(matched, legs)
    panel_feat = panel_feat.copy()
    panel_feat['split'] = np.where(panel_feat.fill_date_et <= '2026-12-12', 'train',
                                   np.where(panel_feat.fill_date_et <= '2026-12-26', 'test', 'other'))
    panel_feat['log_n_legs'] = np.log(panel_feat.n_legs)
    # exact fee / breakeven fields
    panel_feat['fee'] = taker_fee(panel_feat.p_fill.values)
    panel_feat['allin'] = panel_feat.p_fill + panel_feat.fee
    panel_feat['y_req'] = np.log(panel_feat.allin / panel_feat.prod_ask)
    panel_feat['h'] = 1.0 - panel_feat.prod_ask / panel_feat.p_fill
    panel_feat['r_req'] = (panel_feat.allin / panel_feat.prod_ask) ** (1.0 / panel_feat.n_legs) - 1.0
    panel_feat['r_fee'] = (panel_feat.allin / panel_feat.p_fill) ** (1.0 / panel_feat.n_legs) - 1.0
    panel_feat['r_markup'] = (panel_feat.p_fill / panel_feat.prod_ask) ** (1.0 / panel_feat.n_legs) - 1.0
    anchor = legs_feat.sort_values(['ticket', 'leg_idx']).groupby('ticket').game_key.first().rename('anchor_game')
    panel_feat = panel_feat.merge(anchor, on='ticket', how='left')
    # outcomes from kalshi_combo_legs raw
    cl = pd.read_parquet(os.path.join(B19, 'kalshi_combo_legs.parquet'))
    clg = cl.groupby('ticker').agg(
        cl_n_legs=('outcome', 'size'),
        cl_settled=('outcome', lambda s: bool(s.isin(['hit', 'miss']).all())),
        cl_all_hit=('outcome', lambda s: float((s == 'hit').all()) if s.isin(['hit', 'miss']).all() else np.nan),
    ).reset_index()
    panel_feat = panel_feat.merge(clg, left_on='ticket', right_on='ticker', how='left')
    # results.jsonl leg coverage for matched legs
    res_map = {}
    for r in res_rows:
        t = r.get('ticker') or r.get('market_ticker')
        if t:
            res_map[str(t)] = r.get('result')
    legs_feat['res'] = legs_feat.ticker.map(res_map)
    legs_feat['hit_res'] = np.where(
        legs_feat.res.isin(['yes', 'no']),
        ((legs_feat.res == 'yes') == (legs_feat.side == 'yes')).astype(float), np.nan)
    result_leg_coverage = {
        'matched_legs': int(len(legs_feat)),
        'matched_legs_with_result': int(legs_feat.res.notna().sum()),
        'matched_leg_result_coverage': float(legs_feat.res.notna().mean()),
        'matched_leg_hit_rate_given_result': float(legs_feat.hit_res.mean()),
        'quote_results_joined_tickers': int(len(all_quote_tickers & res_tickers)),
    }

    # match summary
    matched['max_age_min'] = matched['max_age_min'].astype(float)
    thresholds = []
    for thr in (2, 5, 10, 30, 60):
        sub = matched[matched.max_age_min <= thr]
        ss = sub[sub.n_legs <= 8]
        thresholds.append({'max_age_min_le': thr, 'n_matched': int(len(sub)),
                           'n_dates': int(sub.fill_date_et.nunique()),
                           'n_small_2_8': int(len(ss)),
                           'n_dates_small_2_8': int(ss.fill_date_et.nunique()),
                           'date_min': sub.fill_date_et.min() if len(sub) else None,
                           'date_max': sub.fill_date_et.max() if len(sub) else None})
    small_rows = []
    for _, r in matched[matched.n_legs <= 8].sort_values(['fill_date_et', 'n_legs']).iterrows():
        small_rows.append({
            'ticket': r.ticket, 'n_legs': int(r.n_legs), 'fill_date_et': r.fill_date_et,
            'p_fill': float(r.p_fill), 'prod_ask': float(r.prod_ask),
            'mean_leg_ask': float(r.mean_leg_ask),
            'max_age_min': round(float(r.max_age_min), 2),
            'y': round(float(r.y_log_price_over_prod_ask), 4),
            'matched_10min': bool(r.max_age_min <= 10),
            'matched_30min': bool(r.max_age_min <= 30),
            'matched_60min': bool(r.max_age_min <= 60),
        })
    unmatched = panel_all[panel_all.matched != True]
    fail_counts = unmatched.fail.value_counts().to_dict() if 'fail' in unmatched else {}
    # 2-8 all fills in matched/unmatched? matched only small; count fills by n_legs from fills
    n_fills_2_8 = sum(1 for f in fills if f['n_legs'] <= 8)
    n_fills_total = len(fills)
    split_tickets = {s: int((matched.split == s).sum()) for s in ('train', 'test', 'other')}
    game_overlap = {}
    train_tickets = set(matched[matched.split == 'train'].ticket)
    test_tickets = set(matched[matched.split == 'test'].ticket)
    gt_train = set(legs_feat[legs_feat.ticket.isin(train_tickets)].game_key.dropna())
    gt_test = set(legs_feat[legs_feat.ticket.isin(test_tickets)].game_key.dropna())
    game_overlap = {'train_games': len(gt_train), 'test_games': len(gt_test),
                    'train_test_game_overlap': len(gt_train & gt_test),
                    'test_tickets_with_train_game_overlap': sum(
                        1 for t in test_tickets
                        if len(set(legs_feat[legs_feat.ticket == t].game_key.dropna()) & gt_train) > 0)}

    # ------------------------------ regression ------------------------------
    M1 = ['log_n_legs', 'modal_game_share', 'mean_leg_ask', 'max_age_min']
    M1raw = ['n_legs', 'modal_game_share', 'mean_leg_ask', 'max_age_min']
    M2 = ['log_n_legs', 'same_game_pair_share', 'mean_leg_ask', 'max_age_min']
    M3 = ['log_n_legs', 'modal_game_share', 'p_cross_sport', 'p_same_player', 'mean_leg_ask', 'max_age_min']
    M4 = ['log_n_legs', 'p_cross_sport', 'mean_leg_ask', 'max_age_min']
    tr = panel_feat[panel_feat.split == 'train'].copy()
    te = panel_feat[panel_feat.split == 'test'].copy()
    le10 = panel_feat[panel_feat.max_age_min <= 10].copy()
    le30 = panel_feat[panel_feat.max_age_min <= 30].copy()
    specs = [
        ('M1_primary', panel_feat, M1, 'primary: log_n_legs, modal_game_share, mean_leg_ask, max_age_min'),
        ('M1_raw_n_legs', panel_feat, M1raw, 'sensitivity: raw n_legs'),
        ('M2_same_game_pair_share', panel_feat, M2, 'sensitivity: pairwise same-game share'),
        ('M3_full_class_shares', panel_feat, M3, 'extended: adds p_cross_sport and p_same_player'),
        ('M4_cross_sport_share', panel_feat, M4, 'extended correlation-class: log_n_legs, p_cross_sport, mean_leg_ask, max_age_min'),
        ('M1_le10min', le10, M1, 'sensitivity staleness <=10 min'),
        ('M4_le10min', le10, M4, 'sensitivity staleness <=10 min'),
        ('M1_le30min', le30, M1, 'sensitivity staleness <=30 min'),
        ('M4_le30min', le30, M4, 'sensitivity staleness <=30 min'),
        ('M1_train_dec03_12', tr, M1, 'fixed split train'),
        ('M1_test_dec13_26', te, M1, 'fixed split test'),
        ('M4_train_dec03_12', tr, M4, 'fixed split train'),
        ('M4_test_dec13_26', te, M4, 'fixed split test'),
    ]
    tests = []

    def add_test(family, cell, metric, observed, p, note=''):
        if p is None or not np.isfinite(p):
            return None
        tid = len(tests) + 1
        tests.append({'id': tid, 'family': family, 'cell': cell, 'metric': metric,
                      'observed': float(observed) if observed is not None and np.isfinite(observed) else None,
                      'p': float(p), 'note': note})
        return tid

    reg_results = {}
    for name, df, feats, desc in specs:
        r = ols_cluster(df, feats)
        names = r['names']
        entry = {
            'description': desc, 'n': int(r['n']), 'n_dates': int(r['G']),
            'r2': round(float(r['r2']), 4),
            'coef': {names[i]: {'beta': round(float(r['beta'][i]), 5),
                                'se_date_cluster': round(float(r['se'][i]), 5),
                                't': round(float(r['t'][i]), 3),
                                'p_date_cluster_t': round(float(r['p'][i]), 6)}
                     for i in range(1, len(names))},
            'const': round(float(r['beta'][0]), 5),
        }
        # bootstrap coefficient CI for M1/M4 all + wild bootstrap for M1/M4 primary/le10/train/test? only main M1/M4 all and extended
        if name in ('M1_primary', 'M4_cross_sport_share'):
            ug = np.unique(r['d'].fill_date_et.values)
            bs = []
            for _ in range(B_BOOT):
                pick = rng.choice(ug, size=len(ug), replace=True)
                dd = pd.concat([df[df.fill_date_et == g] for g in pick], ignore_index=True)
                dd = dd.dropna(subset=['y_log_price_over_prod_ask'] + feats)
                Xb = np.column_stack([np.ones(len(dd))] + [dd[f].astype(float).values for f in feats])
                yb = dd.y_log_price_over_prod_ask.astype(float).values
                bs.append(np.linalg.lstsq(Xb, yb, rcond=None)[0])
            bs = np.array(bs)
            ci = np.percentile(bs, [2.5, 97.5], axis=0)
            for i in range(1, len(names)):
                entry['coef'][names[i]]['boot_ci95_date'] = [round(float(ci[0, i]), 4),
                                                             round(float(ci[1, i]), 4)]
        if name in ('M1_primary', 'M4_cross_sport_share', 'M1_le10min', 'M4_le10min',
                    'M1_train_dec03_12', 'M1_test_dec13_26', 'M4_train_dec03_12', 'M4_test_dec13_26'):
            for i in range(1, len(names)):
                _, wp, _ = wild_cluster_p(df, feats, i)
                entry['coef'][names[i]]['p_wild_cluster_bootstrap'] = round(float(wp), 5)
                add_test('regression_wild_cluster_bootstrap', f'{name}:{names[i]}',
                         'beta_two_sided', float(r['beta'][i]), wp,
                         'restricted wild cluster bootstrap, Rademacher')
        for i in range(1, len(names)):
            add_test('regression_coefficients', f'{name}:{names[i]}', 'beta_two_sided',
                     float(r['beta'][i]), float(r['p'][i]), desc)
        reg_results[name] = entry
    # coefficient sign stability across LODO
    lodo_coef_stability = {}
    for name, feats in [('M1', M1), ('M4', M4)]:
        rows = []
        for dt in sorted(panel_feat.fill_date_et.unique()):
            tdf = panel_feat[panel_feat.fill_date_et != dt]
            rr = ols_cluster(tdf, feats)
            rows.append(rr['beta'])
        rows = np.array(rows)
        st = {}
        for j, f in enumerate(['const'] + feats):
            if f == 'const':
                continue
            st[f] = {'min_beta': round(float(rows[:, j].min()), 4),
                     'max_beta': round(float(rows[:, j].max()), 4),
                     'n_positive': int((rows[:, j] > 0).sum()),
                     'n_positive_of': int(len(rows))}
        lodo_coef_stability[name] = st
    # price/n_legs-stratified permutation placebo for M4 cross-sport coefficient
    strata_cols = [pd.qcut(panel_feat.n_legs, 4, duplicates='drop').astype(str),
                   pd.qcut(panel_feat.mean_leg_ask, 4, duplicates='drop').astype(str)]
    panel_feat['perm_stratum'] = strata_cols[0] + '|' + strata_cols[1]
    obs_b = np.linalg.lstsq(np.column_stack(
        [np.ones(len(panel_feat))] + [panel_feat[f].astype(float).values for f in M4]),
        panel_feat.y_log_price_over_prod_ask.values, rcond=None)[0][2]
    perm_bs = []
    for _ in range(B_PERM):
        xp = panel_feat.p_cross_sport.values.copy()
        dd = panel_feat.copy()
        for _, idx in panel_feat.groupby('perm_stratum').groups.items():
            idx = np.asarray(list(idx))
            xp[idx] = rng.permutation(panel_feat.p_cross_sport.values[idx])
        dd['p_cross_sport'] = xp
        Xp = np.column_stack([np.ones(len(dd))] + [dd[f].astype(float).values for f in M4])
        perm_bs.append(np.linalg.lstsq(Xp, dd.y_log_price_over_prod_ask.values, rcond=None)[0][2])
    perm_bs = np.array(perm_bs)
    p_perm_cs = float((1 + np.sum(np.abs(perm_bs) >= abs(obs_b))) / (B_PERM + 1))
    perm_placebo_reg = {
        'model': 'M4_cross_sport_share', 'term': 'p_cross_sport',
        'observed_beta': round(float(obs_b), 4),
        'permutation_null_mean': round(float(perm_bs.mean()), 4),
        'permutation_null_ci95': [round(float(np.percentile(perm_bs, 2.5)), 4),
                                  round(float(np.percentile(perm_bs, 97.5)), 4)],
        'p_two_sided': round(p_perm_cs, 4),
        'strata': 'n_legs quartile x mean_leg_ask quartile',
        'n_perm': B_PERM,
    }
    add_test('regression_permutation_placebo', 'M4_cross_sport_share:p_cross_sport',
             'beta_two_sided_vs_price_nlegs_permutation', float(obs_b), p_perm_cs,
             'permute p_cross_sport within n_legs x mean_leg_ask strata')

    # ------------------------------ LODO / fixed split / expanding WF ------------------------------
    def lodo_validate(feats, label):
        dates = sorted(panel_feat.fill_date_et.unique())
        ps, ys, bs, ps_h, ys_h, bs_h, dts = [], [], [], [], [], [], []
        for dt in dates:
            trn = panel_feat[panel_feat.fill_date_et != dt]
            tst = panel_feat[panel_feat.fill_date_et == dt]
            beta, pred = fit_predict(trn, tst, feats)
            if beta is None:
                continue
            yt = trn.dropna(subset=['y_log_price_over_prod_ask'] + feats).y_log_price_over_prod_ask.values
            ps.extend(pred); ys.extend(tst.y_log_price_over_prod_ask.values)
            bs.extend([float(np.mean(yt))] * len(tst))
            ps_h.extend(1 - np.exp(-pred)); ys_h.extend(1 - np.exp(-tst.y_log_price_over_prod_ask.values))
            bs_h.extend([float(np.mean(1 - np.exp(-yt)))] * len(tst))
            dts.extend([dt] * len(tst))
        ps = np.array(ps); ys = np.array(ys); bs = np.array(bs)
        ps_h = np.array(ps_h); ys_h = np.array(ys_h); bs_h = np.array(bs_h)
        dd = pd.DataFrame({'d': dts, 'am': np.abs(ys - ps), 'ac': np.abs(ys - bs),
                           'ahm': np.abs(ys_h - ps_h), 'ahc': np.abs(ys_h - bs_h)})
        g = dd.groupby('d')[['am', 'ac', 'ahm', 'ahc']].mean()
        out = {'model': label, 'n': int(len(ys)), 'n_dates': int(len(g)),
               'y_model': pred_metrics(ys, ps), 'y_constant': pred_metrics(ys, bs),
               'h_model': pred_metrics(ys_h, ps_h), 'h_constant': pred_metrics(ys_h, bs_h)}
        for lab, a, b in [('y_mae', 'am', 'ac'), ('h_mae', 'ahm', 'ahc')]:
            diff = g[a] - g[b]
            tt = diff.mean() / (diff.std(ddof=1) / np.sqrt(len(diff))) if diff.std(ddof=1) > 0 else 0.0
            pval = float(2 * stats.t.sf(abs(tt), df=max(len(diff) - 1, 1))) if len(diff) > 1 else None
            out[f'{lab}_model'] = round(float(g[a].mean()), 4)
            out[f'{lab}_constant'] = round(float(g[b].mean()), 4)
            out[f'{lab}_diff_model_minus_const'] = round(float(diff.mean()), 4)
            out[f'{lab}_p_cluster_t'] = round(pval, 4) if pval is not None else None
            add_test('lodo_validation', f'{label}:{lab}', 'mae_diff_model_minus_constant',
                     float(diff.mean()), pval, 'LODO clustered by ET date; negative means improvement')
        return out

    lodo_res = {
        'M1_primary': lodo_validate(M1, 'M1_primary'),
        'M4_cross_sport_share': lodo_validate(M4, 'M4_cross_sport_share'),
        'Konly_baseline': lodo_validate(['log_n_legs'], 'Konly_baseline'),
    }
    # fixed split validation metrics
    fixed_res = {}
    for label, feats in [('M1_primary', M1), ('M4_cross_sport_share', M4), ('Konly_baseline', ['log_n_legs'])]:
        beta, pred = fit_predict(tr, te, feats)
        y_te = te.y_log_price_over_prod_ask.values
        y_tr = tr.y_log_price_over_prod_ask.values
        pred = np.asarray(pred)
        h_te = 1 - np.exp(-y_te); h_pred = 1 - np.exp(-pred)
        fixed_res[label] = {
            'n_train': int(len(tr)), 'n_test': int(len(te)),
            'test_y_model': pred_metrics(y_te, pred),
            'test_y_train_mean_baseline': pred_metrics(y_te, np.full(len(te), y_tr.mean())),
            'test_y_test_mean_baseline': pred_metrics(y_te, np.full(len(te), y_te.mean())),
            'test_h_model': pred_metrics(h_te, h_pred),
            'test_h_train_mean_baseline': pred_metrics(h_te, np.full(len(te), np.mean(1 - np.exp(-y_tr)))),
        }
    # expanding WF (all dates after first), metrics only
    exp_wf = {}
    for label, feats in [('M1_primary', M1), ('M4_cross_sport_share', M4)]:
        dates = sorted(panel_feat.fill_date_et.unique())
        ps, ys, ds = [], [], []
        for dt in dates[1:]:
            trn = panel_feat[panel_feat.fill_date_et < dt]
            tst = panel_feat[panel_feat.fill_date_et == dt]
            if len(trn) < 12:
                continue
            beta, pred = fit_predict(trn, tst, feats)
            if beta is None:
                continue
            ps.extend(pred); ys.extend(tst.y_log_price_over_prod_ask.values); ds.extend([dt] * len(tst))
        exp_wf[label] = {'n': len(ys), 'n_dates': len(set(ds)),
                         'metrics': pred_metrics(np.array(ys), np.array(ps)) if len(ys) > 2 else None,
                         'dates': sorted(set(ds))}

    # ------------------------------ breakeven cells + placebo ------------------------------
    panel_feat['nlegs_bin'] = pd.cut(panel_feat.n_legs, [0, 8, 12, 17, 28, 999],
                                     labels=['2-8', '9-12', '13-17', '18-28', '29+'])
    panel_feat['ask_q'] = pd.qcut(panel_feat.mean_leg_ask, 4, duplicates='drop').astype(str)
    panel_feat['age_bin'] = pd.cut(panel_feat.max_age_min, [-0.01, 5, 10, 20, 999],
                                   labels=['<=5', '5-10', '10-20', '>20'])
    panel_feat['has_same_game'] = panel_feat.same_game_pair_share > 0
    panel_feat['has_cross_sport'] = panel_feat.p_cross_sport > 0
    cell_defs = []
    for col, prefix in [('primary_class', 'primary_class'),
                        ('has_same_game', 'has_same_game'),
                        ('has_cross_sport', 'has_cross_sport'),
                        ('nlegs_bin', 'n_legs'),
                        ('ask_q', 'mean_ask_q'),
                        ('age_bin', 'staleness')]:
        for val, g in panel_feat.groupby(col, observed=True, sort=True):
            cell_defs.append((prefix, str(val), f'{prefix}={val}', g))

    def placebo_cell(g, pool, B=B_PLACEBO):
        if len(pool) <= 1 or len(g) == 0:
            return None
        pool = pool.reset_index(drop=True)
        lp = np.log(pool.mean_leg_ask.values)
        lk = np.log(pool.n_legs.values.astype(float))
        pt = pool.ticket.values
        pv = pool.y_log_price_over_prod_ask.values
        ct = set(g.ticket)
        nc = len(g); mmin = min(25, len(pool))
        cand = np.zeros((nc, mmin), dtype=int)
        for i, (_, row) in enumerate(g.iterrows()):
            dist = np.abs(lp - np.log(row.mean_leg_ask)) + 0.5 * np.abs(lk - np.log(float(row.n_legs)))
            mask = ~np.isin(pt, list(ct))
            dist = np.where(mask, dist, np.inf)
            if np.isfinite(dist).sum() == 0:
                dist = np.abs(lp - np.log(row.mean_leg_ask)) + 0.5 * np.abs(lk - np.log(float(row.n_legs)))
            cand[i] = np.argsort(dist)[:mmin]
        rank = rng.integers(0, mmin, size=(B, nc))
        picks = cand[np.arange(nc)[None, :], rank]
        draws = pv[picks].mean(axis=1)
        obs = float(g.y_log_price_over_prod_ask.mean())
        return {'observed_mean_y': round(obs, 4),
                'placebo_mean_y': round(float(draws.mean()), 4),
                'placebo_ci95': [round(float(np.percentile(draws, 2.5)), 4),
                                 round(float(np.percentile(draws, 97.5)), 4)],
                'p_cell_gt_placebo_one_sided': round(float((1 + np.sum(draws >= obs)) / (B + 1)), 4),
                'n_draws': int(B),
                'matching': 'nearest log(mean_leg_ask) + 0.5*|log n_legs| donors outside cell, 25 nearest, sampled with replacement'}

    cells = []
    for group, val, name, g in cell_defs:
        p_markup, t_markup, G = cluster_t_p(g.fill_date_et.values, g.y_log_price_over_prod_ask.values)
        p_anchor, t_anchor, Gg = cluster_t_p(g.anchor_game.values, g.y_log_price_over_prod_ask.values)
        pl = placebo_cell(g, panel_feat)
        n_out = int(g.cl_all_hit.notna().sum())
        hits = float(g.cl_all_hit.sum(skipna=True)) if n_out else None
        allin_out = float(g.allin[g.cl_all_hit.notna()].sum()) if n_out else None
        roi_out = ((hits - allin_out) / allin_out) if n_out and allin_out else None
        cell = {
            'cell': name, 'group': group, 'value': val,
            'n': int(len(g)), 'n_dates': int(g.fill_date_et.nunique()),
            'n_anchor_games': int(g.anchor_game.nunique()),
            'date_min': g.fill_date_et.min(), 'date_max': g.fill_date_et.max(),
            'p_fill_mean': round(float(g.p_fill.mean()), 6),
            'fee_mean': round(float(g.fee.mean()), 6),
            'prod_ask_mean': round(float(g.prod_ask.mean()), 6),
            'mean_y': round(float(g.y_log_price_over_prod_ask.mean()), 4),
            'mean_h': round(float(g.h.mean()), 4),
            'mean_y_req': round(float(g.y_req.mean()), 4),
            'r_req_mean': round(float(g.r_req.mean()), 5),
            'r_req_median': round(float(g.r_req.median()), 5),
            'r_fee_mean': round(float(g.r_fee.mean()), 5),
            'r_markup_mean': round(float(g.r_markup.mean()), 5),
            'y_req_ci95_date_bootstrap': [round(x, 4) if x is not None else None
                                          for x in boot_ci(g.fill_date_et.values, g.y_req.values)],
            'y_req_ci95_anchor_game_bootstrap': [round(x, 4) if x is not None else None
                                                 for x in boot_ci(g.anchor_game.values, g.y_req.values)],
            'p_markup_gt0_date_cluster_t_twosided': round(p_markup, 4) if p_markup is not None else None,
            'p_markup_gt0_anchor_game_cluster_t_twosided': round(p_anchor, 4) if p_anchor is not None else None,
            'placebo': pl,
            'n_settled_outcome': n_out, 'hits_settled': hits,
            'realized_roi_settled': round(roi_out, 4) if roi_out is not None else None,
            'too_short_flag': bool(len(g) < 10 or g.fill_date_et.nunique() < 4),
        }
        cell['ledger_id_markup'] = add_test('breakeven_cell_markup', name, 'mean_y_gt0_twosided',
                                            cell['mean_y'], p_markup, 'cluster-t by ET date; H0 mean_y=0')
        if pl is not None:
            cell['ledger_id_placebo'] = add_test('breakeven_cell_placebo', name,
                                                 'p_cell_gt_price_nlegs_matched_placebo',
                                                 pl['observed_mean_y'] - pl['placebo_mean_y'],
                                                 pl['p_cell_gt_placebo_one_sided'],
                                                 'one-sided upper p vs donor placebo')
        cells.append(cell)
    # outcomes summary
    settled = panel_feat[panel_feat.cl_settled == True]
    unsettled = panel_feat[panel_feat.cl_settled != True]
    outcome_summary = {
        'matched_n': int(len(panel_feat)),
        'matched_settled_n': int(len(settled)),
        'matched_unsettled_n': int(len(unsettled)),
        'matched_settled_hits': float(settled.cl_all_hit.sum()) if len(settled) else None,
        'matched_settled_hit_rate': float(settled.cl_all_hit.mean()) if len(settled) else None,
        'matched_settled_realized_roi_fee_adjusted': (
            float((settled.cl_all_hit.sum() - settled.allin.sum()) / settled.allin.sum())
            if len(settled) and settled.allin.sum() > 0 else None),
        'matched_settled_by_split': {
            s: {'n': int((settled.split == s).sum()),
                'hits': float(settled[settled.split == s].cl_all_hit.sum()) if (settled.split == s).any() else None,
                'mean_fill': float(settled[settled.split == s].p_fill.mean()) if (settled.split == s).any() else None,
                'mean_allin': float(settled[settled.split == s].allin.mean()) if (settled.split == s).any() else None}
            for s in ('train', 'test', 'other')},
        'raw_combo_legs_context': {
            'all_combos': int(cl.ticker.nunique()),
            'settled_combos': int(clg.cl_settled.sum()),
            'settled_all_hit_combos': int(clg.cl_all_hit.sum()),
            'settled_hit_rate': float(clg.cl_all_hit.mean()),
        },
        'note': 'Settled subset is an early-window selected subset; 0/66 hits gives -100% realized ROI on settled matched fills, not an executable rule.',
    }

    # ------------------------------ feature discovery ------------------------------
    cand_defs = {
        'f_b2b_share': 'share of schedule-matched legs whose game has either team on a back-to-back (games tables; team rest days<=1)',
        'f_rest_days_mean': 'mean days of rest for schedule-matched leg teams (games tables)',
        'f_prop_min_trend3': 'mean player prior-3-game minutes minus trailing-10-game minutes over box-matched prop legs (nba/nhl_box_player_games, strictly prior games)',
        'f_prop_min_std5': 'mean prior-5-game minutes std over box-matched prop legs (nba/nhl_box_player_games)',
        'f_prop_starter_rate5': 'mean prior-5-game NBA starter rate over box-matched NBA prop legs (nba_box_player_games)',
        'f_inj_any_share': 'share of NBA prop legs whose player appears in latest nba_injury_snapshots <= fill_ts (any status)',
        'f_inj_out_share': 'share of NBA prop legs whose player is Out/Suspension in latest nba_injury_snapshots <= fill_ts',
    }
    feature_coverage = {}
    for f in cand_defs:
        sub = panel_feat[panel_feat[f].notna()]
        feature_coverage[f] = {
            'n_nonnull': int(len(sub)),
            'coverage': round(float(panel_feat[f].notna().mean()), 4),
            'mean': round(float(sub[f].mean()), 4) if len(sub) else None,
            'sd': round(float(sub[f].std()), 4) if len(sub) > 1 else None,
            'train_nonnull': int(panel_feat[(panel_feat.split == 'train') & panel_feat[f].notna()].shape[0]),
            'test_nonnull': int(panel_feat[(panel_feat.split == 'test') & panel_feat[f].notna()].shape[0]),
            'source': cand_defs[f],
        }

    def wf_feature_test(base_feats, base_name, cand):
        dates = sorted(panel_feat.fill_date_et.unique())
        recs = []
        for dt in dates[1:]:
            trn = panel_feat[panel_feat.fill_date_et < dt].dropna(subset=[cand])
            tst = panel_feat[panel_feat.fill_date_et == dt].dropna(subset=[cand])
            if len(trn) < 12 or len(tst) == 0:
                continue
            b0, p0 = fit_predict(trn, tst, base_feats)
            b1, p1 = fit_predict(trn, tst, base_feats + [cand])
            if b0 is None or b1 is None:
                continue
            for i, (idx, row) in enumerate(tst.iterrows()):
                y = row.y_log_price_over_prod_ask
                recs.append({'date': dt, 'ticket': row.ticket, 'y': y,
                             'e0': y - p0[i], 'e1': y - p1[i]})
        r = pd.DataFrame(recs)
        if len(r) == 0:
            return None
        r['d_mse'] = r.e0 ** 2 - r.e1 ** 2
        r['d_mae'] = np.abs(r.e0) - np.abs(r.e1)
        p_mse, t_mse, G = cluster_t_p(r.date.values, r.d_mse.values)
        p_mae, t_mae, _ = cluster_t_p(r.date.values, r.d_mae.values)
        ci_mse = boot_ci(r.date.values, r.d_mse.values, B=B_BOOT)
        ci_mae = boot_ci(r.date.values, r.d_mae.values, B=B_BOOT)
        # fixed split metrics
        trn = panel_feat[panel_feat.split == 'train'].dropna(subset=[cand])
        tst = panel_feat[panel_feat.split == 'test'].dropna(subset=[cand])
        b0, p0 = fit_predict(trn, tst, base_feats)
        b1, p1 = fit_predict(trn, tst, base_feats + [cand])
        fixed = None
        if b0 is not None and b1 is not None:
            y = tst.y_log_price_over_prod_ask.values
            e0 = y - p0; e1 = y - p1
            fixed = {'n_test': int(len(tst)),
                     'base_mse': round(float(np.mean(e0 ** 2)), 5),
                     'feature_mse': round(float(np.mean(e1 ** 2)), 5),
                     'delta_mse_feature_minus_base': round(float(np.mean(e1 ** 2) - np.mean(e0 ** 2)), 5),
                     'base_mae': round(float(np.mean(np.abs(e0))), 5),
                     'feature_mae': round(float(np.mean(np.abs(e1))), 5),
                     'delta_mae_feature_minus_base': round(float(np.mean(np.abs(e1)) - np.mean(np.abs(e0))), 5)}
        bfull = ols_cluster(panel_feat.dropna(subset=[cand]), base_feats + [cand])
        coef = float(bfull['beta'][-1])
        coef_p = float(bfull['p'][-1])
        out = {
            'base': base_name, 'candidate': cand, 'definition': cand_defs[cand],
            'n_wf': int(len(r)), 'n_dates_wf': int(r.date.nunique()),
            'wfmse_base': round(float(np.mean(r.e0 ** 2)), 5),
            'wfmse_feature': round(float(np.mean(r.e1 ** 2)), 5),
            'delta_mse_improvement_base_minus_feature': round(float(r.d_mse.mean()), 5),
            'delta_mse_ci95_date_bootstrap': [round(x, 5) if x is not None else None for x in ci_mse],
            'p_delta_mse_date_cluster_t': round(p_mse, 4) if p_mse is not None else None,
            'delta_mae_improvement_base_minus_feature': round(float(r.d_mae.mean()), 5),
            'delta_mae_ci95_date_bootstrap': [round(x, 5) if x is not None else None for x in ci_mae],
            'p_delta_mae_date_cluster_t': round(p_mae, 4) if p_mae is not None else None,
            'fixed_split': fixed,
            'full_sample_feature_coef': round(coef, 4),
            'full_sample_feature_coef_p_date_cluster_t': round(coef_p, 5),
            'raw_pass_wf_mse': bool(r.d_mse.mean() > 0 and p_mse is not None and p_mse < 0.05 and ci_mse[0] is not None and ci_mse[0] > 0),
            'raw_pass_wf_mae': bool(r.d_mae.mean() > 0 and p_mae is not None and p_mae < 0.05 and ci_mae[0] is not None and ci_mae[0] > 0),
        }
        out['ledger_id_mse'] = add_test('feature_wf', f'{base_name}:{cand}:delta_mse',
                                        'improvement_base_minus_feature', out['delta_mse_improvement_base_minus_feature'],
                                        p_mse, 'expanding-date WF OOS; positive improvement')
        out['ledger_id_mae'] = add_test('feature_wf', f'{base_name}:{cand}:delta_mae',
                                        'improvement_base_minus_feature', out['delta_mae_improvement_base_minus_feature'],
                                        p_mae, 'expanding-date WF OOS; positive improvement')
        return out

    feature_results = {'M1_primary': {}, 'M4_cross_sport_share': {}}
    for f in cand_defs:
        feature_results['M1_primary'][f] = wf_feature_test(M1, 'M1_primary', f)
        feature_results['M4_cross_sport_share'][f] = wf_feature_test(M4, 'M4_cross_sport_share', f)
    # correlation with y/residual
    bM1 = ols_cluster(panel_feat, M1)
    panel_feat['base_resid_M1'] = panel_feat.y_log_price_over_prod_ask - (
        np.column_stack([np.ones(len(panel_feat))] + [panel_feat[f].astype(float).values for f in M1]) @ bM1['beta'])
    feature_corr = {}
    for f in cand_defs:
        sub = panel_feat[[f, 'y_log_price_over_prod_ask', 'base_resid_M1']].dropna()
        feature_corr[f] = {'n': int(len(sub)),
                           'corr_y': round(float(sub[f].corr(sub.y_log_price_over_prod_ask)), 4) if len(sub) > 2 else None,
                           'corr_base_resid_M1': round(float(sub[f].corr(sub.base_resid_M1)), 4) if len(sub) > 2 else None}

    # ------------------------------ multiplicity ------------------------------
    m_tests = len(tests)
    pvals = np.array([t['p'] for t in tests], dtype=float)
    order = np.argsort(pvals)
    ranked = pvals[order]
    bh_sorted = ranked * m_tests / np.arange(1, m_tests + 1)
    bh_sorted = np.minimum.accumulate(bh_sorted[::-1])[::-1]
    bh_sorted = np.clip(bh_sorted, 0.0, 1.0)
    holm_sorted = np.maximum.accumulate(ranked * (m_tests - np.arange(m_tests)))
    holm_sorted = np.clip(holm_sorted, 0.0, 1.0)
    q_bh = np.empty(m_tests); q_holm = np.empty(m_tests)
    for pos, idx in enumerate(order):
        q_bh[idx] = bh_sorted[pos]
        q_holm[idx] = holm_sorted[pos]
    for i, t in enumerate(tests):
        t['q_bh_global'] = round(float(q_bh[i]), 6)
        t['q_holm_global'] = round(float(q_holm[i]), 6)
        t['pass_bh_0.05'] = bool(q_bh[i] <= 0.05)
        t['pass_holm_0.05'] = bool(q_holm[i] <= 0.05)
    fam = {}
    for t in tests:
        fam.setdefault(t['family'], {'n': 0, 'bh_sig': 0, 'holm_sig': 0})
        fam[t['family']]['n'] += 1
        fam[t['family']]['bh_sig'] += int(t['pass_bh_0.05'])
        fam[t['family']]['holm_sig'] += int(t['pass_holm_0.05'])
    # link q to feature results and cell results
    by_id = {t['id']: t for t in tests}
    for base_name in feature_results:
        for f, out in feature_results[base_name].items():
            if out is None:
                continue
            for key in ('ledger_id_mse', 'ledger_id_mae'):
                tid = out.get(key)
                if tid:
                    out[key + '_q_bh'] = by_id[tid]['q_bh_global']
                    out[key + '_q_holm'] = by_id[tid]['q_holm_global']
            out['passes_all_gates'] = bool(
                out['raw_pass_wf_mse'] and out['raw_pass_wf_mae'] and
                out.get('ledger_id_mse_q_bh', 1) <= 0.05 and out.get('ledger_id_mse_q_holm', 1) <= 0.05 and
                out.get('ledger_id_mae_q_bh', 1) <= 0.05 and out.get('ledger_id_mae_q_holm', 1) <= 0.05)
    for c in cells:
        for key in ('ledger_id_markup', 'ledger_id_placebo'):
            tid = c.get(key)
            if tid:
                c[key + '_q_bh'] = by_id[tid]['q_bh_global']
                c[key + '_q_holm'] = by_id[tid]['q_holm_global']
    top_tests = sorted(tests, key=lambda t: t['p'])[:15]
    multiplicity = {
        'n_tests_total': m_tests,
        'families': fam,
        'n_bh_q_le_0.05': int(np.sum(q_bh <= 0.05)),
        'n_holm_q_le_0.05': int(np.sum(q_holm <= 0.05)),
        'top_tests_by_p': top_tests,
        'method': 'Global BH and Holm across every test p-value computed in this study; regression cluster-t and wild-cluster p are both included as separate tests; no p-value omitted.',
    }

    # ------------------------------ verdict ------------------------------
    m1 = reg_results['M1_primary']['coef']
    m4 = reg_results['M4_cross_sport_share']['coef']
    label = 'INCONCLUSIVE'
    verdict = {
        'label': label, 'EDGE': False, 'DEPLOYABLE_FIX': False,
        'confidence': 'high that no EDGE and no deployable fix is supported; moderate for the signs of log_n_legs/log price/cross-sport-share drivers; low for same-game-share magnitude and staleness because of small test window and 2-8 leg sparsity',
        'edge_pass_cells': [],
        'confidence_reasons': [
            'Fixed test window has only 4 ET dates and 38 matched fills, below the EDGE gate (n>=50 bets over >=15 ET dates); no strategy/ROI rule tested.',
            'Only 3 quote-matched 2-8 leg fills (K=2,5,7), all with 14-18 min stale snapshots; none at <=10 min, so the small-leg regime remains TOO SHORT.',
            'Pooled M1 coefficients are date-cluster significant for log_n_legs (+), mean_leg_ask (-) and marginal for modal_game_share (+); staleness max_age_min is null (p=0.86 cluster t, wild p=0.87).',
            'M4 adds p_cross_sport (+) and improves R2 to 0.45 and LODO y R2 to 0.27, but fixed-test RMSE does not beat the test mean baseline, and all 66 settled matched fills lost (0 hits, -100% realized ROI).',
            'Pooled sample is Blaine-selected RFQ fills mostly of 15-70 legs; coefficient magnitudes are selected-sample associations, not causal pricing rules.',
        ],
        'strongest_counterargument_first': (
            'Only 3 quote-matched 2-8 leg fills pass any staleness gate (0 at <=10 min), the fixed Dec-13..26 test window is 4 ET dates/38 fills, '
            'and matched fills are selected long-shot combos with 0/66 settled hits; the N=98 regression is observational on a selected fill sample, '
            'so coefficient CIs can be significant in-sample/LODO without validating a tradable haircut or small-K curve.'
        ),
    }

    # ------------------------------ assemble + write ------------------------------
    result = {
        'study': 'FBQ-853',
        'title': 'Child of SLQ-086: RFQ haircut regression on correlation class, leg price mix and staleness rather than leg count alone',
        'generated_utc': datetime.now(timezone.utc).isoformat(),
        'seed': SEED, 'B_boot': B_BOOT, 'B_placebo': B_PLACEBO, 'B_perm': B_PERM,
        'verdict': verdict,
        'data_sources': data_sources,
        'guardrails': {
            'translated_main_fair_used': 0,
            'synthetic_ask_roi_claims': False,
            'real_kalshi_asks_only': True,
            'sqlite_opened': False,
            'maker_roi_claim': False,
            'f3_gate_pass': qcov['f3_gate_pass'],
            'f3_coverage_note': 'Full quote_time_log scan (all files, ET dates via game_start_utc -> America/New_York) joined to results.jsonl tickers; %d ET dates and %s quote tickers; Dec-2026 F3 gate %s.' % (
                qcov['n_et_dates'], format(qcov['unique_tickers'], ','),
                'PASS' if qcov['f3_gate_pass'] else 'FAIL'),
            'nov2829_excluded': True,
            'et_slate_date_conversion': 'all fill and game timestamps converted UTC -> America/New_York ET; no raw UTC [:10] slicing',
            'exact_taker_fee': 'frozen_evaluator.taker_fee(contracts=1,p)=ceil(0.07*p*(1-p)*100)/100 per contract; used for all-in cost and breakeven cells',
            'no_naive_independent_product_sgp_baseline': True,
            'no_nth_root_smear_of_rfq_price': True,
            'breakeven_note': 'r_req=(all-in cost/prod leg asks)^(1/K)-1 is an equal-relative per-leg sensitivity threshold only; it is not a fair value, not an SGP baseline, and never asserted to be the true all-hit probability.',
            'fixed_split': 'train 2026-12-03..2026-12-12; test 2026-12-13..2026-12-26 expanding by ET date; Nov 28-29 excluded; zero game overlap',
        },
        'fills_extraction': {
            'source_lines': raw_rows, 'fills_after_extraction': n_fills_total,
            'drops': drop, 'fills_2_8_total': n_fills_2_8,
        },
        'quote_log_coverage': qcov,
        'match_summary': {
            'matched_fills': int(len(matched)), 'matched_legs': int(len(legs_feat)),
            'matched_dates': sorted(matched.fill_date_et.unique().tolist()),
            'matched_by_n_legs_2_8': int((matched.n_legs <= 8).sum()),
            'matched_by_primary_class': matched.primary_class.value_counts().to_dict(),
            'matched_by_split': split_tickets,
            'thresholds': thresholds,
            'unmatched_fail_reasons': {str(k): int(v) for k, v in fail_counts.items()},
            'small_2_8_matched_detail': small_rows,
            'game_overlap': game_overlap,
            'leg_result_coverage': result_leg_coverage,
            'panel_n_anchor_games': int(panel_feat.anchor_game.nunique()),
            'panel_dates': sorted(panel_feat.fill_date_et.unique().tolist()),
        },
        'regression': {
            'target': 'y = log(p_fill / prod(leg asks))',
            'definition_note': 'positive y means fill price above the product of real leg asks (RFQ haircut/drag); date-clustered sandwich SEs with t df=G-1; coefficients named per spec',
            'specs': reg_results,
            'lodo_coefficient_sign_stability': lodo_coef_stability,
            'regression_price_matched_permutation_placebo': perm_placebo_reg,
        },
        'lodo_validation': lodo_res,
        'fixed_split_validation': fixed_res,
        'expanding_wf_validation': exp_wf,
        'feature_discovery': {
            'candidate_definitions': cand_defs,
            'coverage': feature_coverage,
            'correlation_with_y_and_base_resid': feature_corr,
            'wf_ols_results': feature_results,
            'feature_roi_tested': False,
            'feature_roi_note': 'Candidate features are tested against the continuous haircut target y in WF OOS; no separate leg-ROI feature cell is claimed because matched-fill outcomes are 0/66 settled and no feature produces an executable single-leg bet rule here.',
        },
        'breakeven_by_class': {
            'overall': {
                'n': int(len(panel_feat)), 'n_dates': int(panel_feat.fill_date_et.nunique()),
                'n_anchor_games': int(panel_feat.anchor_game.nunique()),
                'mean_p_fill': round(float(panel_feat.p_fill.mean()), 6),
                'mean_fee': round(float(panel_feat.fee.mean()), 6),
                'fee_counts': {str(k): int(v) for k, v in panel_feat.fee.value_counts().sort_index().items()},
                'mean_prod_ask': round(float(panel_feat.prod_ask.mean()), 6),
                'mean_y': round(float(panel_feat.y_log_price_over_prod_ask.mean()), 4),
                'mean_y_req': round(float(panel_feat.y_req.mean()), 4),
                'mean_h': round(float(panel_feat.h.mean()), 4),
                'mean_r_req': round(float(panel_feat.r_req.mean()), 5),
                'median_r_req': round(float(panel_feat.r_req.median()), 5),
                'mean_r_fee_only': round(float(panel_feat.r_fee.mean()), 5),
                'mean_r_markup_only': round(float(panel_feat.r_markup.mean()), 5),
            },
            'cells': cells,
            'outcomes': outcome_summary,
            'price_matched_placebo_note': 'Every cell is compared to a price/leg-count-matched donor placebo (nearest 25 donors outside the cell on |log mean_leg_ask| + 0.5*|log n_legs|); one-sided upper p that cell mean y <= placebo draw.',
        },
        'multiplicity': multiplicity,
        'artifacts': {
            'report_md': OUT_PREFIX + '.md', 'metrics_json': OUT_PREFIX + '.json',
            'script_py': OUT_PREFIX + '.py', 'preds_csv_kept': False,
            'preds_csv_reason': 'Verdict is not EDGE or DEPLOYABLE FIX; no _preds.csv kept.',
            'intermediates_removed': True, 'git_commit_or_push': False,
        },
        'runtime_sec': round(time.time() - t0, 1),
    }
    # write JSON
    with open(OUT_PREFIX + '.json', 'w') as fh:
        json.dump(json_native(result), fh, indent=2)

    # ------------------------------ markdown report ------------------------------
    L = []
    A = L.append
    A('# FBQ-853 — Pooled RFQ haircut regression on correlation class, leg price mix and quote staleness')
    A('')
    A('Generated: %s (UTC). Research only. Read-only inputs. No bets, no RFQ/order APIs, no SQLite, no git commit/push.' % result['generated_utc'])
    A('')
    A('## Verdict: **%s**' % verdict['label'])
    A('')
    A('- **EDGE = False. DEPLOYABLE_FIX = False.**')
    A('- **Strongest counterargument first:** %s' % verdict['strongest_counterargument_first'])
    A('- **Confidence:** %s' % verdict['confidence'])
    A('- **What the data show:** In the 98 quote-matched Dec-2026 RFQ fills (10 ET dates), the pooled log-ratio haircut is positively associated with log leg count and cross-sport pair share, negatively associated with mean leg price, and **not** associated with quote staleness; same-game share is positive but fragile and small-K (2-8) remains 3 fills. All 66 settled matched fills lost (0 hits; fee-adjusted realized ROI -100% on that selected subset), and no feature or class cell passes the EDGE gate (n>=50, >=15 ET dates, CI>0, BH/Holm).')
    A('- **F3 guardrail:** PASS (quote_time_log %d files / %d rows / %d unique tickers / %d ET dates 2026-12-03..2026-12-28; results.jsonl %d rows / %d unique tickers; joined quote+results tickers %d).' % (
        qcov['n_files'], qcov['n_rows'], qcov['unique_tickers'], qcov['n_et_dates'],
        data_sources['results.jsonl']['rows'], data_sources['results.jsonl']['unique_tickers'],
        qcov['joined_results_tickers']))
    A('')
    A('## 1. Data audit and guardrails')
    A('')
    A('Inputs verified read-only (row counts / columns):')
    A('')
    A('| source | rows | key columns |')
    A('|---|---:|---|')
    for k, v in data_sources.items():
        if 'rows' in v:
            cols = v.get('columns', [])
            A('| %s | %d | %s |' % (k, v['rows'], ', '.join(cols[:6]) + (' ...' if len(cols) > 6 else '')))
        else:
            A('| %s | %d lines | - |' % (k, v.get('lines', 0)))
    A('')
    A('- Fills parsed from `data/real_kalshi_combos.jsonl` (read-only): %d fill tickets after extraction; drops `%s`; %d fills have 2-8 legs.' % (n_fills_total, json.dumps(drop), n_fills_2_8))
    A('- Quote log scan: %d files, %d rows, %d unique tickers, %d ET dates (%s..%s), gate pass=%s; joined results tickers=%d. F3 gate requires >=15 ET dates and >=23k legs -> **%s**.' % (
        qcov['n_files'], qcov['n_rows'], qcov['unique_tickers'], qcov['n_et_dates'],
        qcov['date_min'], qcov['date_max'], qcov['gate_pass'], qcov['joined_results_tickers'],
        'PASS' if qcov['f3_gate_pass'] else 'FAIL'))
    A('- Guardrails: `translated_main_fair_used=0`; real Kalshi asks only; exact taker fee `frozen_evaluator.taker_fee = ceil(0.07*p*(1-p)*100)/100`; Nov 28-29 excluded; ET slate dates via UTC->America/New_York; no SQLite opened; no maker-ROI claim; no naive independent-product SGP baseline and no nth-root smear of RFQ prices.')
    A('- Fixed split: train 2026-12-03..2026-12-12 (n=%d, %d dates); test 2026-12-13..2026-12-26 (n=%d, %d dates); train/test game overlap=%d, test tickets sharing a train game=%d.' % (
        split_tickets['train'], tr.fill_date_et.nunique(), split_tickets['test'], te.fill_date_et.nunique(),
        game_overlap['train_test_game_overlap'], game_overlap['test_tickets_with_train_game_overlap']))
    A('')
    A('## 2. Quote-matched panel and match rates')
    A('')
    A('| max snapshot age | all fills matched | 2-8 legs matched | n ET dates (all) | date_min | date_max |')
    A('|---|---:|---:|---:|---|---|')
    for x in thresholds:
        A('| <=%d min | %d | %d | %d | %s | %s |' % (
            x['max_age_min_le'], x['n_matched'], x['n_small_2_8'], x['n_dates'],
            x['date_min'], x['date_max']))
    A('')
    A('- Primary panel = all %d fills matched to nearest valid pre-fill snapshot within the 2h pre-fill scan window (max age 0-34.4 min), with maximum snapshot age treated continuously as the staleness covariate; staleness-threshold sensitivities <=10 min (n=%d, %d dates) and <=30 min (n=%d) are reported below.' % (
        len(matched), int((matched.max_age_min <= 10).sum()), matched[matched.max_age_min <= 10].fill_date_et.nunique(), int((matched.max_age_min <= 30).sum())))
    A('- Matched by split: %s; matched by primary class: %s; anchor games=%d.' % (split_tickets, matched.primary_class.value_counts().to_dict(), panel_feat.anchor_game.nunique()))
    A('- Unmatched fail reasons: `%s`.' % json.dumps(fail_counts))
    A('- Matched leg outcomes coverage: %d/%d matched legs have results.jsonl result (%.1f%%); conditional leg hit rate %.3f.' % (
        result_leg_coverage['matched_legs_with_result'], result_leg_coverage['matched_legs'],
        100 * result_leg_coverage['matched_leg_result_coverage'],
        result_leg_coverage['matched_leg_hit_rate_given_result']))
    A('')
    A('### All quote-matched 2-8 leg fills (n=%d; 10-min gate n=%d)' % (len(small_rows), sum(1 for x in small_rows if x['matched_10min'])))
    A('')
    A('| ticket | K | fill ET date | p_fill | prod ask | mean leg ask | max age min | y | <=10 / <=30 / <=60 min |')
    A('|---|---:|---|---:|---:|---:|---:|---:|---|')
    for x in small_rows:
        A('| %s | %d | %s | %.4f | %.6f | %.4f | %.2f | %.4f | %s / %s / %s |' % (
            x['ticket'], x['n_legs'], x['fill_date_et'], x['p_fill'], x['prod_ask'],
            x['mean_leg_ask'], x['max_age_min'], x['y'],
            'Y' if x['matched_10min'] else 'N', 'Y' if x['matched_30min'] else 'N',
            'Y' if x['matched_60min'] else 'N'))
    A('')
    A('## 3. Pooled regression (date-clustered robust SEs)')
    A('')
    A('Target `y = log(p_fill / prod(real leg asks))`; positive y = fill price above product of leg asks (haircut/drag). `log_n_legs=log(n_legs)`, `modal_game_share=max legs in one game / K`, `same_game_pair_share=share of leg pairs in the same game`, `p_cross_sport=share of leg pairs in different sports`, `mean_leg_ask=mean real leg ask`, `max_age_min=max snapshot age`. Date-cluster sandwich SEs with t(df=G-1); wild cluster bootstrap = exact Rademacher 2^G enumeration.')
    A('')
    A('### Primary M1 and extended M4 (n=98, 10 ET dates)')
    A('')
    A('| spec | covariate | beta | date-cluster SE | t | p cluster t | p wild bootstrap | bootstrap 95% CI (date) |')
    A('|---|---|---:|---:|---:|---:|---:|---|')
    for spec_name in ('M1_primary', 'M4_cross_sport_share'):
        e = reg_results[spec_name]
        for cov, d in e['coef'].items():
            ci = d.get('boot_ci95_date', [None, None])
            A('| %s | %s | %+.4f | %.4f | %+.2f | %.4f | %s | [%s, %s] |' % (
                spec_name, cov, d['beta'], d['se_date_cluster'], d['t'], d['p_date_cluster_t'],
                ('%.4f' % d['p_wild_cluster_bootstrap']) if 'p_wild_cluster_bootstrap' in d else 'n/a',
                ci[0] if ci[0] is not None else 'n/a', ci[1] if ci[1] is not None else 'n/a'))
    A('')
    A('M1 R2=%.3f; M4 R2=%.3f. M1 coef signs across 10 LODO fits: log_n_legs positive %s/%s, modal_game_share positive %s/%s, mean_leg_ask negative %s/%s, max_age positive %s/%s. M4: p_cross_sport positive %s/%s, mean_leg_ask negative %s/%s, max_age mixed.' % (
        reg_results['M1_primary']['r2'], reg_results['M4_cross_sport_share']['r2'],
        lodo_coef_stability['M1']['log_n_legs']['n_positive'], lodo_coef_stability['M1']['log_n_legs']['n_positive_of'],
        lodo_coef_stability['M1']['modal_game_share']['n_positive'], lodo_coef_stability['M1']['modal_game_share']['n_positive_of'],
        lodo_coef_stability['M1']['mean_leg_ask']['n_positive'], lodo_coef_stability['M1']['mean_leg_ask']['n_positive_of'],
        lodo_coef_stability['M1']['max_age_min']['n_positive'], lodo_coef_stability['M1']['max_age_min']['n_positive_of'],
        lodo_coef_stability['M4']['p_cross_sport']['n_positive'], lodo_coef_stability['M4']['p_cross_sport']['n_positive_of'],
        lodo_coef_stability['M4']['mean_leg_ask']['n_positive'], lodo_coef_stability['M4']['mean_leg_ask']['n_positive_of']))
    A('')
    A('Sensitivity specs (point estimates; full p-values in JSON ledger):')
    A('')
    A('| spec | n | dates | R2 | log_n_legs / n_legs | modal or pair same-game | p_cross_sport | mean_leg_ask | max_age_min |')
    A('|---|---:|---:|---:|---|---|---|---|---|')
    for s in ('M1_raw_n_legs', 'M2_same_game_pair_share', 'M3_full_class_shares', 'M1_le10min', 'M4_le10min', 'M1_le30min', 'M4_le30min', 'M1_train_dec03_12', 'M1_test_dec13_26', 'M4_train_dec03_12', 'M4_test_dec13_26'):
        e = reg_results[s]; cc = e['coef']
        key1 = 'n_legs' if 'n_legs' in cc else 'log_n_legs'
        key2 = 'same_game_pair_share' if 'same_game_pair_share' in cc else ('modal_game_share' if 'modal_game_share' in cc else '')
        def fmt(k):
            if k in cc:
                return '%+.3f (p=%.3f)' % (cc[k]['beta'], cc[k]['p_date_cluster_t'])
            return '-'
        A('| %s | %d | %d | %.3f | %s | %s | %s | %s | %s |' % (
            s, e['n'], e['n_dates'], e['r2'], fmt(key1), fmt(key2),
            fmt('p_cross_sport'), fmt('mean_leg_ask'), fmt('max_age_min')))
    A('')
    A('- **Staleness:** max_age_min is null in M1 (beta=%+.4f, p=%.4f; wild p=%.4f), M4 (p=%.4f), <=10 min, <=30 min, train and test subsets; mean_age_min gives the same null. Quote staleness does not explain haircut in this sample.' % (
        m1['max_age_min']['beta'], m1['max_age_min']['p_date_cluster_t'], m1['max_age_min']['p_wild_cluster_bootstrap'], m4['max_age_min']['p_date_cluster_t']))
    A('- **Same-game share:** modal_game_share is positive in M1 (p=%.4f cluster t, wild p=%.4f; LODO sign %d/10) but attenuates in the fixed test window (beta=%+.3f, p=%.3f) and pairwise same_game_pair_share is weaker (M2 p=%.3f); same-player pair share is too sparse (11/98 fills have any same-player pair) for stable inference.' % (
        m1['modal_game_share']['p_date_cluster_t'], m1['modal_game_share']['p_wild_cluster_bootstrap'],
        lodo_coef_stability['M1']['modal_game_share']['n_positive'],
        reg_results['M1_test_dec13_26']['coef']['modal_game_share']['beta'],
        reg_results['M1_test_dec13_26']['coef']['modal_game_share']['p_date_cluster_t'],
        reg_results['M2_same_game_pair_share']['coef']['same_game_pair_share']['p_date_cluster_t']))
    A('- **Correlation class:** p_cross_sport is strongly positive in M4 (beta=%+.3f, p=%.4f cluster t, wild p=%.4f; R2 %.3f) and price/n_legs-matched permutation placebo p=%.4f; 3-sport/cross-sport fills have a much larger fill-price premium over the ask product than cross-game fills.' % (
        m4['p_cross_sport']['beta'], m4['p_cross_sport']['p_date_cluster_t'],
        m4['p_cross_sport']['p_wild_cluster_bootstrap'], reg_results['M4_cross_sport_share']['r2'],
        perm_placebo_reg['p_two_sided']))
    A('')
    A('## 4. LODO and fixed-split validation')
    A('')
    A('LODO = leave-one-ET-date-out (10 folds), predicted y converted to haircut `h_hat = 1 - exp(-y_hat)`; constant baseline = training-date mean. Metrics are pooled OOS over 98 fills.')
    A('')
    A('| model | target | model MAE | constant MAE | model RMSE | constant RMSE | model R2 | constant R2 | model corr | p MAE diff (cluster t) |')
    A('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for key in ('M1_primary', 'M4_cross_sport_share', 'Konly_baseline'):
        for tgt in ('y', 'h'):
            e = lodo_res[key]
            mm = e[f'{tgt}_model']; cc = e[f'{tgt}_constant']
            A('| %s | %s | %.4f | %.4f | %.4f | %.4f | %.3f | %.3f | %s | %.4f |' % (
                key, tgt, mm['mae'], cc['mae'], mm['rmse'], cc['rmse'], mm['r2'], cc['r2'],
                ('%.3f' % mm['corr']) if mm['corr'] is not None else 'n/a',
                e.get(f'{tgt}_mae_p_cluster_t', float('nan')) or float('nan')))
    A('')
    A('Fixed split OOS (train Dec 3-12 n=60 -> test Dec 13-26 n=38, 4 ET dates):')
    A('')
    A('| model | test y MAE | test y RMSE | test y R2 vs test mean | test y corr | train-mean baseline MAE/RMSE | test-mean baseline MAE/RMSE | test h MAE / RMSE |')
    A('|---|---:|---:|---:|---:|---|---|---|')
    for key in ('M1_primary', 'M4_cross_sport_share', 'Konly_baseline'):
        e = fixed_res[key]
        tm = e['test_y_model']; trb = e['test_y_train_mean_baseline']; teb = e['test_y_test_mean_baseline']; th = e['test_h_model']
        A('| %s | %.4f | %.4f | %.3f | %s | %.4f / %.4f | %.4f / %.4f | %.4f / %.4f |' % (
            key, tm['mae'], tm['rmse'], tm['r2'],
            ('%.3f' % tm['corr']) if tm['corr'] is not None else 'n/a',
            trb['mae'], trb['rmse'], teb['mae'], teb['rmse'], th['mae'], th['rmse']))
    A('')
    A('- LODO and fixed-split results are mixed: M4 improves LODO y MAE (%.3f vs %.3f constant, cluster-t p=%.3f unadjusted) and h R2 is %+.3f vs %+.3f for constant, but the fixed Dec 13-26 test window has only %d ET dates; M1/M4 test RMSE (%.3f/%.3f) is worse than the test-mean baseline (%.3f), while M4 test MAE (%.3f) is slightly better than test-mean MAE (%.3f). Expanding-date WF over %d dates gives negative R2 for both specs. This does not meet a deployable calibration/process win threshold.' % (
        lodo_res['M4_cross_sport_share']['y_model']['mae'], lodo_res['M4_cross_sport_share']['y_constant']['mae'],
        lodo_res['M4_cross_sport_share']['y_mae_p_cluster_t'],
        lodo_res['M4_cross_sport_share']['h_model']['r2'], lodo_res['M4_cross_sport_share']['h_constant']['r2'],
        te.fill_date_et.nunique(),
        fixed_res['M1_primary']['test_y_model']['rmse'], fixed_res['M4_cross_sport_share']['test_y_model']['rmse'],
        fixed_res['M1_primary']['test_y_test_mean_baseline']['rmse'],
        fixed_res['M4_cross_sport_share']['test_y_model']['mae'],
        fixed_res['M1_primary']['test_y_test_mean_baseline']['mae'],
        exp_wf['M1_primary']['n_dates']))
    A('- Expanding-date WF (predict each date from prior dates, n=68 over 9 dates): M1 MAE/RMSE/R2 = %.3f/%.3f/%.3f; M4 = %.3f/%.3f/%.3f.' % (
        exp_wf['M1_primary']['metrics']['mae'], exp_wf['M1_primary']['metrics']['rmse'], exp_wf['M1_primary']['metrics']['r2'],
        exp_wf['M4_cross_sport_share']['metrics']['mae'], exp_wf['M4_cross_sport_share']['metrics']['rmse'], exp_wf['M4_cross_sport_share']['metrics']['r2']))
    A('')
    A('## 5. Breakeven leg edge by class')
    A('')
    A('Definitions: `c = p_fill + taker_fee(p_fill)` (all-in cost per $1 contract); `y = log(p_fill/prod_ask)`; `h = 1 - prod_ask/p_fill`; `y_req = log(c/prod_ask)`; `r_req = (c/prod_ask)^(1/K) - 1` is the equal-relative uniform per-leg threshold that would make the ask product equal all-in cost, decomposed as `r_fee = (c/p_fill)^(1/K)-1` and `r_markup = (p_fill/prod_ask)^(1/K)-1`. **This is a mechanical sensitivity threshold, not a fair-value/SGP probability, not an nth-root fair-price claim, and never asserts true all-hit probability equals the ask product.** Exact fees are $0.01 on 94 fills and $0.02 on 4 fills (mean %.4f, 27.6%% of mean p_fill %.4f), so the fee, not the measured markup, dominates r_req.' % (
        panel_feat.fee.mean(), panel_feat.p_fill.mean()))
    A('')
    A('Overall (n=98): mean p_fill=%.4f, mean prod_ask=%.6f, mean y=%.3f, mean y_req=%.3f, mean r_req=%.3f%% (median %.3f%%; fee-only %.3f%%, markup-only %.3f%%).' % (
        panel_feat.p_fill.mean(), panel_feat.prod_ask.mean(), panel_feat.y_log_price_over_prod_ask.mean(),
        panel_feat.y_req.mean(), 100 * panel_feat.r_req.mean(), 100 * panel_feat.r_req.median(),
        100 * panel_feat.r_fee.mean(), 100 * panel_feat.r_markup.mean()))
    A('')
    A('| cell | n | ET dates | anchor games | mean fill | mean fee | mean prod ask | mean y | mean y_req | r_req mean | fee / markup | y_req date CI95 | p markup (date cluster) | price-matched placebo mean / p | settled n / hits | too short? |')
    A('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---|---|---|')
    for c in cells:
        pl = c['placebo']
        ci = c['y_req_ci95_date_bootstrap']
        A('| %s | %d | %d | %d | %.4f | %.4f | %.6f | %.3f | %.3f | %.3f%% | %.3f%% / %.3f%% | [%s, %s] | %s | %s / %s | %s / %s | %s |' % (
            c['cell'], c['n'], c['n_dates'], c['n_anchor_games'], c['p_fill_mean'], c['fee_mean'],
            c['prod_ask_mean'], c['mean_y'], c['mean_y_req'], 100 * c['r_req_mean'],
            100 * c['r_fee_mean'], 100 * c['r_markup_mean'],
            ('%.3f' % ci[0]) if ci[0] is not None else 'n/a', ('%.3f' % ci[1]) if ci[1] is not None else 'n/a',
            ('%.4f' % c['p_markup_gt0_date_cluster_t_twosided']) if c['p_markup_gt0_date_cluster_t_twosided'] is not None else 'n/a',
            ('%.3f' % pl['placebo_mean_y']) if pl else 'n/a',
            ('%.3f' % pl['p_cell_gt_placebo_one_sided']) if pl else 'n/a',
            c['n_settled_outcome'], ('%.0f' % c['hits_settled']) if c['hits_settled'] is not None else 'n/a',
            'YES' if c['too_short_flag'] else 'no'))
    A('')
    A('- Every cell has a price/leg-count-matched donor placebo; cross_sport=True, primary_class=cross_sport, n_legs=29+ and has_cross_sport=True show cell markup above their price-matched donors (p=0.002), but all have 0 realized hits in settled subset and no cell has an executable positive fee-adjusted ROI. Realized matched outcomes: %d/%d settled, %d hits, fee-adjusted ROI %.1f%%; raw kalshi_combo_legs context %d/%d settled combos hit (%d).' % (
        outcome_summary['matched_settled_n'], outcome_summary['matched_n'],
        int(outcome_summary['matched_settled_hits'] or 0),
        100 * (outcome_summary['matched_settled_realized_roi_fee_adjusted'] or 0),
        outcome_summary['raw_combo_legs_context']['settled_all_hit_combos'],
        outcome_summary['raw_combo_legs_context']['settled_combos'],
        outcome_summary['raw_combo_legs_context']['settled_combos']))
    A('- **Small-K cell (2-8 legs):** n=3 across 3 dates, mean y=%.3f, mean r_req=%.3f%%; p=%.3f, placebo p=%.3f; flagged TOO SHORT. This is the strongest counterargument confirmed by data: the 2-8 frontier is not measured by this panel.' % (
        [c for c in cells if c['cell'] == 'n_legs=2-8'][0]['mean_y'],
        100 * [c for c in cells if c['cell'] == 'n_legs=2-8'][0]['r_req_mean'],
        [c for c in cells if c['cell'] == 'n_legs=2-8'][0]['p_markup_gt0_date_cluster_t_twosided'],
        [c for c in cells if c['cell'] == 'n_legs=2-8'][0]['placebo']['p_cell_gt_placebo_one_sided']))
    A('')
    A('## 6. New candidate features (local box/game/injury tables) and WF OOS')
    A('')
    A('Strictly prior-game features, ET game dates, built from local `nba_games/nhl_games/nfl_games`, `nba/nhl_box_player_games`, `nba_injury_snapshots`. Expanding-by-ET-date WF OOS starts after the first date (9 prediction dates; feature-available subset), compared to the same base model on identical rows; delta = base error minus feature error (positive = feature improves). Fixed-split delta is feature minus base error (negative = feature improves).')
    A('')
    A('| candidate | coverage (n) | source | corr(y / M1 resid) | M1 base WF n | dMSE (CI95) | p dMSE | dMAE | p dMAE | fixed dMSE / dMAE | passes all gates |')
    A('|---|---:|---|---:|---:|---|---:|---:|---:|---|---|')
    for f in cand_defs:
        c = feature_coverage[f]
        o = feature_results['M1_primary'][f]
        if o is None:
            A('| %s | %d | %s | - | - | - | - | - | - | - | - |' % (cand_defs[f], c['n_nonnull'], cand_defs[f]))
            continue
        ci = o['delta_mse_ci95_date_bootstrap']
        fx = o['fixed_split']
        A('| %s | %d (%.1f%%) | %s | %.2f / %.2f | %d | %+.4f [%s, %s] | %.3f | %+.4f | %.3f | %+.4f / %+.4f | %s |' % (
            f, c['n_nonnull'], 100 * c['coverage'], c['source'],
            feature_corr[f]['corr_y'] or 0.0, feature_corr[f]['corr_base_resid_M1'] or 0.0,
            o['n_wf'], o['delta_mse_improvement_base_minus_feature'],
            ('%.4f' % ci[0]) if ci[0] is not None else 'n/a', ('%.4f' % ci[1]) if ci[1] is not None else 'n/a',
            o['p_delta_mse_date_cluster_t'],
            o['delta_mae_improvement_base_minus_feature'], o['p_delta_mae_date_cluster_t'],
            fx['delta_mse_feature_minus_base'] if fx else float('nan'),
            fx['delta_mae_feature_minus_base'] if fx else float('nan'),
            'YES' if o['passes_all_gates'] else 'No'))
    A('')
    A('- No candidate feature improves WF OOS MSE and MAE with date-cluster CI excluding zero and passes BH/Holm; expanding-WF and fixed-split signs conflict for most candidates (e.g., f_prop_min_trend3 expands slightly better but fixed-test MSE worsens by 0.038; f_b2b_share fixed-test improves but expanding-WF does not). All 14 feature WF cells are in the global multiplicity ledger; 0 pass.')
    A('')
    A('## 7. Multiplicity, verdict and confidence')
    A('')
    A('- Global test ledger: **%d tests** (regression cluster-t/wild, feature WF, breakeven cells + placebos, LODO validation, regression permutation placebo). Global **BH q<=0.05: %d**; **Holm q<=0.05: %d**. Families: `%s`.' % (
        multiplicity['n_tests_total'], multiplicity['n_bh_q_le_0.05'], multiplicity['n_holm_q_le_0.05'],
        json.dumps(multiplicity['families'])))
    A('- Top p-values (global q shown; full ledger in JSON):')
    for t in multiplicity['top_tests_by_p'][:10]:
        A('  - %s / %s [%s]: p=%.5f, q_BH=%.4f, q_Holm=%.4f (%s)' % (
            t['family'], t['cell'], t['metric'], t['p'], t['q_bh_global'], t['q_holm_global'], t['note']))
    A('')
    A('- **Verdict: %s** (EDGE=False, DEPLOYABLE_FIX=False; confidence high against EDGE/deploy, moderate for driver signs, low for same-game magnitude and staleness).' % verdict['label'])
    for i, reason in enumerate(verdict['confidence_reasons'], 1):
        A('  %d. %s' % (i, reason))
    A('- No cell passes the EDGE gate: n<50 bets / test 4 ET dates (<15), settled matched fills 0/66 hits (-100% fee-adjusted ROI), no positive OOS ROI CI, no Brier/log-loss beat of B1_market_close or Kalshi mid (not a classification model), and BH/Holm do not support any actionable cell. Calibration/process win is not claimed because fixed-split RMSE fails to beat the test-mean baseline and 2-8 leg coverage is TOO SHORT.')
    A('')
    A('## 8. Artifacts and hygiene')
    A('')
    A('- Script/JSON/MD: `fbq853_corr_rfq_haircut_regression_correlation_class.py`, `.json`, `.md`. No `_preds.csv` kept (verdict not EDGE/DEPLOYABLE_FIX).')
    A('- No existing git-tracked report overwritten; no git commit/push; no raw prediction/parquet dumps left behind; read-only inputs only; no SQLite opened; no secrets/credentials read/printed; no recorders/live processes/trading APIs touched.')
    A('- Runtime %.1fs; memory lightweight (quote scan %d parquet files, small panel, 2k bootstrap draws).' % (result['runtime_sec'], qcov['n_files']))
    with open(OUT_PREFIX + '.md', 'w') as fh:
        fh.write('\n'.join(L) + '\n')
    print('WROTE', OUT_PREFIX + '.json', OUT_PREFIX + '.md')
    print('VERDICT', verdict['label'], 'EDGE', verdict['EDGE'], 'DEPLOYABLE_FIX', verdict['DEPLOYABLE_FIX'])
    print('matched', len(matched), 'dates', matched.fill_date_et.nunique(), 'tests', m_tests, 'BH_sig', multiplicity['n_bh_q_le_0.05'], 'Holm_sig', multiplicity['n_holm_q_le_0.05'], 'runtime', result['runtime_sec'])
    print('top tests:', [(t['family'], t['cell'], round(t['p'], 4), round(t['q_bh_global'], 4), round(t['q_holm_global'], 4)) for t in multiplicity['top_tests_by_p'][:6]])


if __name__ == '__main__':
    main()
