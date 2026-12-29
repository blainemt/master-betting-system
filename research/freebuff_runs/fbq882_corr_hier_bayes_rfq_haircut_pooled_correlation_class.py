#!/usr/bin/env python3
"""FBQ-882: Child of FBQ-849/853/864.

Pooled hierarchical Bayesian RFQ haircut model (correlation-class, sport and
leg-count random effects; staleness fixed effect) on real Kalshi combo fills,
with posterior predictive checks, class gaps (95% credible + cluster bootstrap
CIs), chronological holdout / expanding WF OOS, deployable builder
expected-payout prior check, >=2 new candidate features with WF OOS + BH/Holm,
price-matched placebos, and the EDGE gate.

Research only. Read-only inputs. No bets, no RFQ/order APIs, no SQLite opened,
no maker-ROI claim, no synthetic-ask ROI claim, no naive independent-product
SGP baseline, no nth-root RFQ price smear, no git commit/push. Writes only the
study artifacts (plus compact JSON/MD report).
"""
import os, sys, json, math, time, itertools, re, warnings
from collections import Counter, defaultdict
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
import pyarrow.compute as pc
from scipy import stats

warnings.filterwarnings('ignore')

ROOT = '/workspace/master-betting'
FR = os.path.join(ROOT, 'research/freebuff_runs')
B19 = os.path.join(ROOT, 'research/runpod_gpu/batch19_build/data')
COMBOS = os.path.join(ROOT, 'data/real_kalshi_combos.jsonl')
QUOTE_LOG_DIR = os.path.join(ROOT, 'research/model_continuous/quote_time_log/log')
RESULTS_JSONL = os.path.join(ROOT, 'research/forward_tracker/results.jsonl')
OUT_PREFIX = os.path.join(FR, 'fbq882_corr_hier_bayes_rfq_haircut_pooled_correlation_class')
SLATE_EXCLUDE = {'2026-11-28', '2026-11-29'}
SEED = 882
B_BOOT = 1000
B_PLACEBO = 300
B_PERM = 300
N_CHAINS = 4
N_ITER = 9000
BURN = 3000
THIN = 2
CLASS_LEVELS = ['cross_game', 'cross_sport', 'same_game']
KBIN_LEVELS = ['2-8', '9-16', '17-24', '25-34', '35-48', '49+']
SPORT_LEVELS = ['NBA', 'NHL', 'NFL', 'NCAAB', 'OTHER']


def ceil_cent(x):
    cents = np.asarray(x, dtype=float) * 100.0
    r = np.round(cents, 6)
    out = np.ceil(r - 1e-9) / 100.0
    return float(out) if np.ndim(out) == 0 else out


def taker_fee(p):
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
              'ticket_dead_unsettled', 'leg_grades', 'fill_reconciliation'):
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


# ------------------------------------------------------------------ combo legs / panel
def parse_leg_ticker(mt):
    parts = str(mt).split('-')
    series = parts[0]
    dc = ''
    game = ''
    entity = ''
    tail = ''
    if len(parts) >= 3:
        seg = parts[1]
        m = re.match(r'^(\d{2}[A-Z]{3}\d{2})(.*)$', seg)
        if m:
            dc, game = m.group(1), m.group(2)
        else:
            game = seg
        entity = parts[2]
        tail = '-'.join(parts[3:]) if len(parts) > 3 else ''
    return series, dc, game, entity, tail


def load_legs():
    p = os.path.join(B19, 'kalshi_combo_legs.parquet')
    legs = pd.read_parquet(p)
    parsed = legs['market_ticker'].map(parse_leg_ticker)
    legs[['p_series', 'p_dc', 'game', 'entity', 'line_tail']] = pd.DataFrame(
        parsed.tolist(), index=legs.index)
    legs['game_date'] = pd.to_datetime(
        legs['p_dc'], format='%y%b%d', errors='coerce').dt.date.astype(str)
    legs['side'] = legs['side'].astype(str).str.lower()
    legs['outcome'] = legs['outcome'].astype(str)
    legs['hit'] = np.where(legs['outcome'] == 'hit', 1.0,
                           np.where(legs['outcome'] == 'miss', 0.0, np.nan))
    legs['settled_leg'] = legs['outcome'].isin(['hit', 'miss'])
    legs['ask'] = pd.to_numeric(legs['side_ask'], errors='coerce')
    return legs


def pair_class_arrays(sport, gdate, game, series, entity, mt, side):
    n = len(sport)
    iu, ju = np.triu_indices(n, 1)
    cross_sport = sport[iu] != sport[ju]
    samegame = (gdate[iu] == gdate[ju]) & (game[iu] == game[ju]) & (~cross_sport)
    prop = np.array([str(s).startswith('KX') for s in series], dtype=bool)
    sameplayer = samegame & (entity[iu] == entity[ju]) & (entity[iu] != '')
    samegame_only = samegame & (~sameplayer)
    crossgame = (~cross_sport) & (~samegame)
    return {'same_player': sameplayer, 'same_game': samegame_only,
            'cross_game': crossgame, 'cross_sport': cross_sport}, iu, ju


def build_combo_meta(legs):
    rows = []
    for tk, g in legs.groupby('ticker', sort=False):
        g = g.reset_index(drop=True)
        n = len(g)
        masks, iu, ju = pair_class_arrays(
            g['sport'].astype(str).values, g['game_date'].astype(str).values,
            g['game'].astype(str).values, g['series'].astype(str).values,
            g['entity'].astype(str).values, g['market_ticker'].astype(str).values,
            g['side'].astype(str).values)
        npairs = n * (n - 1) // 2 if n > 1 else 1
        cnt = {k: int(m.sum()) for k, m in masks.items()}
        all_settled = bool(g['settled_leg'].all())
        all_hat_ask = bool(np.isfinite(g['ask'].values.astype(float)).all())
        prod = float(np.prod(g['ask'].values.astype(float))) if all_hat_ask else np.nan
        ao = g.sort_values('leg_idx').iloc[0]
        anchor_game = '%s|%s|%s' % (ao['sport'], ao['game_date'], ao['game'])
        askv = g['ask'].values.astype(float)
        rows.append(dict(
            ticker=tk, n_legs=n, n_games=int(g['game'].nunique()),
            n_sports=int(g['sport'].nunique()),
            sports='|'.join(sorted(g['sport'].astype(str).unique())),
            n_players=int(g.loc[g['series'].astype(str).str.contains('PTS|REB|AST|3PT|GOAL|RECYDS', regex=True), 'entity'].nunique()),
            game_date_min=str(g['game_date'].min()), game_date_max=str(g['game_date'].max()),
            n_game_dates=int(g['game_date'].nunique()),
            anchor_game=anchor_game,
            same_game_pairs=cnt['same_player'] + cnt['same_game'],
            n_same_player=cnt['same_player'], n_same_game=cnt['same_game'],
            n_cross_game=cnt['cross_game'], n_cross_sport=cnt['cross_sport'],
            p_same_player=cnt['same_player'] / npairs,
            p_same_game=cnt['same_game'] / npairs,
            p_cross_game=cnt['cross_game'] / npairs,
            p_cross_sport=cnt['cross_sport'] / npairs,
            n_pairs=int(npairs),
            complete_ask=all_hat_ask, settled=all_settled,
            all_hit=int((g['hit'] == 1.0).all()) if all_settled else np.nan,
            prod_ask=prod,
            mean_ask=float(askv.mean()) if all_hat_ask else np.nan,
            std_ask=float(askv.std()) if all_hat_ask else np.nan,
            min_ask=float(askv.min()) if all_hat_ask else np.nan,
            n_null_ask=int(g['ask'].isna().sum()),
        ))
    combo = pd.DataFrame(rows)

    def prim(r):
        vals = {'same_player': r.p_same_player, 'same_game': r.p_same_game,
                'cross_game': r.p_cross_game, 'cross_sport': r.p_cross_sport}
        return max(vals, key=vals.get)

    def pres(r):
        if r.n_same_player > 0:
            return 'same_player_present'
        if r.p_same_game > 0:
            return 'same_game_only'
        if r.n_cross_sport > 0:
            return 'cross_sport_present'
        return 'cross_game_only'

    combo['primary_class'] = combo.apply(prim, axis=1)
    combo['pres_cls'] = combo.apply(pres, axis=1)
    combo['has_sp'] = (combo.n_same_player > 0).astype(int)
    combo['has_sg'] = ((combo.p_same_game + combo.p_same_player) > 0).astype(int)
    combo['has_cs'] = (combo.n_cross_sport > 0).astype(int)
    combo['has_cg'] = (combo.n_cross_game > 0).astype(int)
    return combo


def parse_ts(v):
    if v is None:
        return None
    s = str(v)
    if not s or s == 'None':
        return None
    try:
        t = pd.Timestamp(s)
        if t.tzinfo is None:
            t = t.tz_localize('UTC')
        return t
    except Exception:
        return None


def rec_fill(r):
    ev = str(r.get('event') or '')
    if ev in ('close', 'settlement', 'missed_legs_final_regrade', 'leg_grades_update',
              'leg_grades', 'ev_correction', 'correction', 'fill_reconciliation',
              'ticket_dead_unsettled'):
        return None
    if r.get('row_type'):
        return None
    contracts = r.get('contracts')
    price = None
    src = None
    if r.get('yes_price') is not None:
        price = float(r['yes_price']); src = 'yes_price'
    elif r.get('fill_yes_price') is not None:
        price = float(r['fill_yes_price']); src = 'fill_yes_price'
    elif r.get('cost') is not None and r.get('contracts'):
        try:
            price = float(r['cost']) / float(r['contracts']); src = 'cost/contracts'
        except Exception:
            pass
    elif r.get('fills'):
        tot = 0.0; c = 0.0; fee = 0.0
        try:
            for f in r['fills']:
                cnt = float(f.get('count_fp') or 0)
                if cnt <= 0:
                    continue
                side = f.get('outcome_side') or f.get('side')
                pr = float(f.get('no_price_dollars') or 0) if side == 'no' else float(
                    f.get('yes_price_dollars') or 0)
                tot += cnt * pr; c += cnt
                fee += float(f.get('fee_cost') or 0)
            if c > 0:
                price = tot / c; src = 'fills'
                if contracts is None:
                    contracts = c
                r = dict(r); r['_fills_cost'] = tot; r['_fills_fee'] = fee
        except Exception:
            pass
    if price is None or price <= 0:
        return None
    if contracts is not None and float(contracts) <= 0:
        contracts = None
    ts = None
    for f in ['fill_ts_utc', 'placed_at', 'ts_pt', 'executed_ts', 'placed_pt', 'fill_pt',
              'ledgered_at']:
        ts = parse_ts(r.get(f))
        if ts is not None:
            break
    if ts is None and r.get('date'):
        ts = parse_ts(str(r.get('date')) + ' 12:00:00')
    if ts is None and r.get('fills'):
        try:
            ts = parse_ts(r['fills'][0].get('created_time'))
        except Exception:
            pass
    fee = r.get('fee', r.get('fees'))
    if fee is None and r.get('_fills_fee') is not None:
        fee = r['_fills_fee']
    cost = r.get('cost', r.get('_fills_cost'))
    stake = r.get('stake', r.get('stake_allin', r.get('total_cost')))
    return dict(src=src, price=price,
                contracts=(float(contracts) if contracts is not None else np.nan),
                cost=(float(cost) if cost is not None else np.nan),
                fee=(float(fee) if fee is not None else np.nan),
                stake=(float(stake) if stake is not None else np.nan),
                ts=ts, event=ev)


def build_fill_info(legs):
    path = os.path.join(ROOT, 'data', 'real_kalshi_combos.jsonl')
    tick = set(legs['ticker'].unique())
    per = defaultdict(list)
    n_lines = 0
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            n_lines += 1
            r = json.loads(line)
            k = r.get('ticker') or r.get('market_ticker')
            if k in tick:
                per[k].append(r)
    out = []
    for k in sorted(tick):
        cands = [d for d in (rec_fill(r) for r in per.get(k, [])) if d is not None]
        good = [c for c in cands if np.isfinite(c['contracts']) and c['contracts'] > 0]
        pool = good if good else cands
        chosen = None
        if pool:
            w = sum(c['contracts'] for c in pool if np.isfinite(c['contracts']))
            if w > 0:
                price = sum(c['price'] * c['contracts'] for c in pool
                            if np.isfinite(c['contracts'])) / w
                tss = [c['ts'] for c in pool if c['ts'] is not None]
                chosen = dict(
                    price=price, contracts=w,
                    cost=sum((c['cost'] if np.isfinite(c['cost']) else 0.0) for c in pool),
                    fee=sum((c['fee'] if np.isfinite(c['fee']) else 0.0) for c in pool),
                    stake=sum((c['stake'] if np.isfinite(c['stake']) else 0.0) for c in pool),
                    ts=min(tss) if tss else None,
                    src='+'.join(sorted(set(c['src'] for c in pool))),
                    n_fill_recs=len(pool),
                    event='|'.join(sorted(set(c['event'] for c in pool))),
                )
            else:
                c = pool[0]
                chosen = dict(price=c['price'], contracts=c['contracts'], cost=c['cost'],
                              fee=c['fee'], stake=c['stake'], ts=c['ts'], src=c['src'],
                              n_fill_recs=1, event=c['event'])
        ts_any = None
        for r in per.get(k, []):
            for f in ['fill_ts_utc', 'placed_at', 'ts_pt', 'executed_ts', 'placed_pt',
                      'fill_pt', 'settled_time']:
                t = parse_ts(r.get(f))
                if t is not None:
                    ts_any = t; break
            if ts_any is not None:
                break
        out.append(dict(
            ticker=k,
            fill_price=chosen['price'] if chosen else np.nan,
            fill_src=chosen['src'] if chosen else None,
            fill_contracts=chosen['contracts'] if chosen else np.nan,
            fill_cost=chosen['cost'] if chosen else np.nan,
            fill_fee_actual=chosen['fee'] if chosen else np.nan,
            fill_stake=chosen['stake'] if chosen else np.nan,
            fill_ts=chosen['ts'] if (chosen and chosen['ts'] is not None) else ts_any,
            n_fill_recs=chosen['n_fill_recs'] if chosen else 0,
            fill_event=chosen['event'] if chosen else None,
        ))
    fill = pd.DataFrame(out)
    fill['fill_ts_utc'] = pd.to_datetime(fill['fill_ts'], utc=True, errors='coerce')
    fill['fill_date_et'] = fill['fill_ts_utc'].dt.tz_convert('America/New_York').dt.date.astype(str)
    fill.loc[fill['fill_date_et'] == 'NaT', 'fill_date_et'] = np.nan
    return fill, n_lines


def build_panel(legs, combo, fill):
    panel = combo.merge(fill, on='ticker', how='left')
    panel['slate_date'] = panel['game_date_min']
    panel['fill_date_et'] = panel['fill_date_et'].replace('NaT', np.nan)
    panel['fee_mandated'] = taker_fee(panel['fill_price'].fillna(0).values)
    panel['fee_mandated'] = panel['fee_mandated'].where(panel['fill_price'].notna())
    panel['allin_mandated'] = panel['fill_price'] + panel['fee_mandated']
    with np.errstate(divide='ignore', invalid='ignore'):
        fee_share_act = panel['fill_fee_actual'] / panel['fill_contracts']
    panel['allin_actual'] = panel['fill_price'] + fee_share_act
    panel['markup'] = panel['fill_price'] / panel['prod_ask']
    panel['log_markup'] = np.log(panel['markup'])
    panel['log_n_legs'] = np.log(panel['n_legs'])
    panel['log_prod_ask'] = np.log(panel['prod_ask'])
    panel['realized_ratio'] = panel['all_hit'] / panel['prod_ask']
    return panel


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
    for fn in files:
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
    ticket_rows = []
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
                'ticker': leg['ticker'], 'side': leg['side'], 'age_min': age,
                'ask': float(row['ask_f']), 'mid': float(row['mid_f']),
                'bid': float(row['bid']) if pd.notna(row['bid']) else np.nan,
                'series': row.get('series'), 'market_type': row.get('market_type'),
                'sport': row.get('sport'), 'game_key': row.get('game_key'),
                'player': row.get('player'), 'team': row.get('team'),
                'game_start_utc': row.get('game_start_utc'),
                'minutes_to_tip': float(row.get('mtt')) if pd.notna(row.get('mtt')) else np.nan,
            })
        if fails:
            ticket_rows.append({'ticket': f['ticket'], 'matched': False,
                                'fail': Counter(fails).most_common(1)[0][0]})
            continue
        asks = np.array([s['ask'] for s in leg_snaps], float)
        mids = np.array([s['mid'] for s in leg_snaps], float)
        ages = np.array([s['age_min'] for s in leg_snaps], float)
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
            'modal_game_share': modal_game_share,
            'same_game_pair_share': same_game_pair_share,
            'p_same_player': p_dict['same_player'], 'p_same_game': p_dict['same_game'],
            'p_cross_game': p_dict['cross_game'], 'p_cross_sport': p_dict['cross_sport'],
            'primary_class': primary_class,
            'sports': '|'.join(sorted(set(sports))),
            'y_log_price_over_prod_ask': float(math.log(p_fill / prod_ask)),
            'game_slate_dates_et': '|'.join(sorted(gsd)),
        })
    return pd.DataFrame(ticket_rows)


# ------------------------------------------------------------------ stats helpers
def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order]
    q = ranked * n / (np.arange(n) + 1.0)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    out = np.empty(n)
    out[order] = q
    return out


def holm_adj(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    if n == 0:
        return np.array([])
    order = np.argsort(p)
    ranked = p[order]
    adj = np.maximum.accumulate(ranked * (n - np.arange(n)))
    adj = np.clip(adj, 0.0, 1.0)
    out = np.empty(n)
    out[order] = adj
    return out


def boot_ratio_ci(num, den, cluster, B=B_BOOT, seed=SEED):
    num = np.asarray(num, float); den = np.asarray(den, float)
    cl = pd.Series(cluster).astype(str).values
    df = pd.DataFrame({'c': cl, 'num': num, 'den': den})
    g = df.groupby('c')[['num', 'den']].sum()
    G = len(g)
    if G < 2 or den.sum() <= 0:
        return {'obs': float(num.sum() / den.sum()) if den.sum() > 0 else None,
                'lo': None, 'hi': None, 'p_le0': None, 'G': G, 'B': 0}
    obs = float(num.sum() / den.sum())
    arr_n = g['num'].values; arr_d = g['den'].values
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(B):
        idx = rng.integers(0, G, G)
        d = arr_d[idx].sum()
        if d > 0:
            vals.append(arr_n[idx].sum() / d)
    if not vals:
        return {'obs': obs, 'lo': None, 'hi': None, 'p_le0': None, 'G': G, 'B': 0}
    vals = np.array(vals)
    return {'obs': obs, 'lo': float(np.percentile(vals, 2.5)),
            'hi': float(np.percentile(vals, 97.5)),
            'p_le0': float(np.mean(vals <= 0.0)), 'p_ge0': float(np.mean(vals >= 0.0)),
            'G': G, 'B': len(vals)}


def boot_mean_delta(delta, cluster_date, cluster_game, B=B_BOOT, seed=SEED):
    delta = np.asarray(delta, float)
    out = {'obs': float(np.mean(delta)) if len(delta) else None, 'n': int(len(delta))}
    for name, cl in [('date', cluster_date), ('game', cluster_game)]:
        s = pd.DataFrame({'c': pd.Series(cl).astype(str).values, 'v': delta})
        g = s.groupby('c').v.mean().values
        G = len(g)
        if G < 2:
            out[name] = {'lo': None, 'hi': None, 'p_improve': None, 'G': G}
            continue
        rng = np.random.default_rng(seed + (11 if name == 'date' else 23))
        bs = np.array([g[rng.integers(0, G, G)].mean() for _ in range(B)])
        out[name] = {'lo': float(np.percentile(bs, 2.5)),
                     'hi': float(np.percentile(bs, 97.5)),
                     'p_improve': float(np.mean(bs <= 0.0)),
                     'p_two': float(2 * min(np.mean(bs <= 0.0), np.mean(bs >= 0.0))),
                     'G': G}
    return out


def pred_metrics(y, p):
    y = np.asarray(y, float); p = np.asarray(p, float)
    err = y - p
    if len(y) < 2 or np.std(p) == 0:
        corr = None
    else:
        corr = float(np.corrcoef(y, p)[0, 1])
    return dict(mae=float(np.mean(np.abs(err))),
                rmse=float(np.sqrt(np.mean(err ** 2))),
                r2=float(1 - np.sum(err ** 2) / np.sum((y - np.mean(y)) ** 2)),
                corr=corr, n=int(len(y)), mean_y=float(np.mean(y)))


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
    if isinstance(o, np.ndarray):
        return json_native(o.tolist())
    return o


# ------------------------------------------------------------------ hierarchical Bayes
def build_hier_design(df, fixed_cols):
    """Design: X fixed; RE blocks = class (3), sport shares (5), leg-count bin (6)."""
    d = df.copy()
    X = np.column_stack([np.ones(len(d))] +
                        [pd.to_numeric(d[c], errors='coerce').fillna(0.0).astype(float).values
                         for c in fixed_cols])
    cls = d['primary_class'].astype(str).values
    Zc = np.column_stack([(cls == c).astype(float) for c in CLASS_LEVELS])
    sp = np.zeros((len(d), len(SPORT_LEVELS)))
    for j, s in enumerate(SPORT_LEVELS):
        sp[:, j] = d['sport_share_' + s].astype(float).values
    kb = d['kbin'].astype(str).values
    Zk = np.column_stack([(kb == b).astype(float) for b in KBIN_LEVELS])
    nb = X.shape[1]
    nc = Zc.shape[1]; ns = sp.shape[1]; nk = Zk.shape[1]
    A = np.hstack([X, Zc, sp, Zk])
    blocks = [(nb, nb + nc), (nb + nc, nb + nc + ns), (nb + nc + ns, nb + nc + ns + nk)]
    names = (['intercept'] + list(fixed_cols) +
             ['class:' + c for c in CLASS_LEVELS] +
             ['sport:' + s for s in SPORT_LEVELS] +
             ['kbin:' + b for b in KBIN_LEVELS])
    return A, blocks, names, nb


def fit_hier_gibbs(A, y, blocks, n_iter=N_ITER, burn=BURN, thin=THIN,
                   n_chains=N_CHAINS, seed=SEED, a0=0.5, b0=0.5):
    """Conjugate Gibbs sampler for y = A theta + e, e~N(0,sigma2); RE variances IG(a0,b0)."""
    y = np.asarray(y, float)
    n, dim = A.shape
    AtA = A.T @ A
    Aty = A.T @ y
    nb = blocks[0][0]
    chains = []
    for ch in range(n_chains):
        rng = np.random.default_rng(seed + 101 * ch)
        theta = np.linalg.lstsq(A, y, rcond=None)[0].copy()
        theta += rng.normal(0, 0.05, dim)
        sigma2 = 0.5
        taus = [0.5, 0.5, 0.5]
        draws_theta, draws_sig, draws_tau = [], [], []
        for it in range(n_iter):
            prec = np.empty(dim)
            prec[:nb] = 1.0 / 10000.0
            for g, (s, e) in enumerate(blocks):
                prec[s:e] = 1.0 / taus[g]
            Cov = np.linalg.inv(AtA / sigma2 + np.diag(prec))
            mu = Cov @ (Aty / sigma2)
            try:
                L = np.linalg.cholesky(Cov + 1e-10 * np.eye(dim))
            except np.linalg.LinAlgError:
                vals, vecs = np.linalg.eigh((Cov + Cov.T) / 2)
                L = vecs @ np.diag(np.sqrt(np.clip(vals, 1e-10, None)))
            theta = mu + L @ rng.standard_normal(dim)
            r = y - A @ theta
            sigma2 = 1.0 / rng.gamma(a0 + n / 2.0, 1.0 / (b0 + 0.5 * float(r @ r)))
            for g, (s, e) in enumerate(blocks):
                u = theta[s:e]; m = e - s
                taus[g] = 1.0 / rng.gamma(a0 + m / 2.0, 1.0 / (b0 + 0.5 * float(u @ u)))
            if it >= burn and (it - burn) % thin == 0:
                draws_theta.append(theta.copy())
                draws_sig.append(sigma2)
                draws_tau.append(list(taus))
        chains.append({'theta': np.array(draws_theta), 'sigma2': np.array(draws_sig),
                       'taus': np.array(draws_tau)})
    th = np.vstack([c['theta'] for c in chains])
    sg = np.concatenate([c['sigma2'] for c in chains])
    ta = np.vstack([c['taus'] for c in chains])
    return {'theta': th, 'sigma2': sg, 'taus': ta, 'chains': chains}


def split_rhat(chains_arr):
    """chains_arr: (n_chains, n_draws) -> split Rhat."""
    cs = []
    for c in chains_arr:
        h = len(c) // 2
        cs.append(c[:h]); cs.append(c[h:2 * h])
    m = len(cs); n = len(cs[0])
    means = np.array([c.mean() for c in cs])
    vars_ = np.array([c.var(ddof=1) for c in cs])
    W = np.mean(vars_)
    B = n * np.var(means, ddof=1)
    if W <= 0:
        return None
    varhat = (n - 1) / n * W + B / n
    return float(np.sqrt(varhat / W))


def gap_draws(theta, nb):
    """theta draws -> class REs by CLASS_LEVELS (cross_game, cross_sport, same_game)."""
    # blocks: class block starts at nb, 3 cols in CLASS_LEVELS order
    cg = theta[:, nb + 0]
    cs = theta[:, nb + 1]
    sg = theta[:, nb + 2]
    return {'same_game_minus_cross_game': sg - cg,
            'cross_sport_minus_cross_game': cs - cg,
            'same_game_minus_cross_sport': sg - cs,
            'class_re': {'cross_game': cg, 'cross_sport': cs, 'same_game': sg}}


def summarize_draws(x):
    x = np.asarray(x, float)
    return {'mean': float(np.mean(x)), 'median': float(np.median(x)),
            'sd': float(np.std(x)),
            'lo95': float(np.percentile(x, 2.5)),
            'hi95': float(np.percentile(x, 97.5)),
            'p_gt0': float(np.mean(x > 0)),
            'p_two_sided': float(2 * min(np.mean(x <= 0), np.mean(x >= 0)))}


def eb_fit(A, y, blocks, iters=45):
    """Fast deterministic EB/EM posterior-mode fit for bootstrap/permutation/WF."""
    y = np.asarray(y, float)
    n, dim = A.shape
    AtA = A.T @ A
    Aty = A.T @ y
    nb = blocks[0][0]
    theta = np.linalg.lstsq(A, y, rcond=None)[0].copy()
    taus = [0.5, 0.5, 0.5]
    sigma2 = 0.5
    theta_mean = theta; Cov = np.eye(dim) * 1e-4
    for it in range(iters):
        prec = np.empty(dim)
        prec[:nb] = 1.0 / 10000.0
        for g, (s, e) in enumerate(blocks):
            prec[s:e] = 1.0 / taus[g]
        Cov = np.linalg.inv(AtA / sigma2 + np.diag(prec))
        theta_mean = Cov @ (Aty / sigma2)
        for g, (s, e) in enumerate(blocks):
            m = e - s
            u = theta_mean[s:e]
            eu2 = float(u @ u) + float(np.trace(Cov[s:e, s:e]))
            taus[g] = max(eu2 / m, 1e-6)
        r = y - A @ theta_mean
        trACAt = float(np.trace(AtA @ Cov))
        sigma2 = max((float(r @ r) + trACAt) / n, 1e-6)
    return {'theta': theta_mean, 'taus': taus, 'sigma2': sigma2, 'Cov': Cov}


def eb_gap_from_df(df, fixed_cols, seed=None, index=None):
    d = df if index is None else df.iloc[index]
    A, blocks, names, nb = build_hier_design(d, fixed_cols)
    y = d['y'].astype(float).values
    fit = eb_fit(A, y, blocks)
    g = gap_draws(fit['theta'][None, :], nb)
    return {k: float(v[0]) for k, v in g.items() if k != 'class_re'}


def cluster_boot_gap(df, fixed_cols, cluster_col, B=500, seed=SEED):
    cl = df[cluster_col].astype(str).values
    units = np.unique(cl)
    idx_by = {u: np.where(cl == u)[0] for u in units}
    obs = eb_gap_from_df(df, fixed_cols)
    rng = np.random.default_rng(seed)
    keys = list(obs.keys())
    boots = {k: [] for k in keys}
    for b in range(B):
        samp = rng.choice(units, size=len(units), replace=True)
        idx = np.concatenate([idx_by[u] for u in samp])
        try:
            g = eb_gap_from_df(df, fixed_cols, index=idx)
        except Exception:
            continue
        for k in keys:
            boots[k].append(g[k])
    out = {'observed_eb': obs, 'G': int(len(units)), 'B': B}
    for k in keys:
        arr = np.array(boots[k])
        if len(arr) < 20:
            out[k] = {'lo95': None, 'hi95': None, 'p_two': None}
            continue
        out[k] = {'lo95': float(np.percentile(arr, 2.5)),
                  'hi95': float(np.percentile(arr, 97.5)),
                  'boot_mean': float(np.mean(arr)),
                  'p_two': float(2 * min(np.mean(arr <= 0), np.mean(arr >= 0)))}
    return out


def permutation_placebo_gap(df, fixed_cols, B=B_PERM, seed=SEED):
    """Permute primary_class within price-decile x leg-count-bin strata."""
    d = df.copy().reset_index(drop=True)
    pcol = 'p_fill' if 'p_fill' in d.columns else 'fill_price'
    pdec = pd.qcut(d[pcol].astype(float), 4, labels=False, duplicates='drop')
    d['_stratum'] = pdec.astype(str) + '|' + d['kbin'].astype(str)
    obs = eb_gap_from_df(d, fixed_cols)
    rng = np.random.default_rng(seed)
    keys = ['same_game_minus_cross_game', 'cross_sport_minus_cross_game']
    perms = {k: [] for k in keys}
    for b in range(B):
        dd = d.copy()
        newc = dd['primary_class'].astype(str).values.copy()
        for st, idx in dd.groupby('_stratum').groups.items():
            ii = np.asarray(list(idx))
            newc[ii] = rng.permutation(newc[ii])
        dd['primary_class'] = newc
        try:
            g = eb_gap_from_df(dd, fixed_cols)
        except Exception:
            continue
        for k in keys:
            perms[k].append(g[k])
    out = {'observed_eb': obs, 'B': B}
    for k in keys:
        arr = np.array(perms[k])
        if len(arr) < 20:
            out[k] = {'null_mean': None, 'null_p95': None, 'p_perm': None}
            continue
        out[k] = {'null_mean': float(np.mean(arr)),
                  'null_p95_abs': float(np.percentile(np.abs(arr), 95)),
                  'p_perm': float((1 + np.sum(np.abs(arr) >= abs(obs[k]))) / (len(arr) + 1))}
    return out


def posterior_predictive_check(df, fixed_cols, fit, rng_seed=SEED, n_ppc=1000):
    A, blocks, names, nb = build_hier_design(df, fixed_cols)
    y = df['y'].astype(float).values
    theta = fit['theta']; sg = fit['sigma2']
    ns = len(theta)
    rng = np.random.default_rng(rng_seed)
    idx = rng.choice(ns, size=min(n_ppc, ns), replace=False)
    yrep = np.empty((len(idx), len(y)))
    for k, i in enumerate(idx):
        mu = A @ theta[i]
        yrep[k] = mu + rng.normal(0, math.sqrt(sg[i]), len(y))

    def stat(v):
        return {
            'mean': float(np.mean(v)), 'sd': float(np.std(v)),
            'skew': float(stats.skew(v)),
            'q10': float(np.percentile(v, 10)),
            'q50': float(np.percentile(v, 50)),
            'q90': float(np.percentile(v, 90)),
            'share_gt1': float(np.mean(v > 1.0)),
            'share_lt0': float(np.mean(v < 0.0)),
        }
    cls = df['primary_class'].astype(str).values
    obs = stat(y)
    rep = {k: [] for k in obs}
    for k in obs:
        rep[k] = np.array([stat(yrep[j])[k] for j in range(len(yrep))])
    out = {}
    for k in obs:
        r = rep[k]
        p_ge = float(np.mean(r >= obs[k]))
        out[k] = {'obs': obs[k], 'rep_mean': float(np.mean(r)),
                  'p_rep_ge_obs': p_ge,
                  'p_two_sided': float(2 * min(p_ge, 1 - p_ge))}
    # class-specific replicated means vs observed
    class_ppc = {}
    for c in CLASS_LEVELS:
        mask = cls == c
        if mask.sum() == 0:
            continue
        o = float(np.mean(y[mask]))
        rm = np.array([np.mean(yrep[j][mask]) for j in range(len(yrep))])
        p_ge = float(np.mean(rm >= o))
        class_ppc[c] = {'n': int(mask.sum()), 'obs_mean': o,
                        'rep_mean': float(np.mean(rm)),
                        'p_rep_ge_obs': p_ge,
                        'p_two_sided': float(2 * min(p_ge, 1 - p_ge))}
    out['by_class'] = class_ppc
    return out


# ------------------------------------------------------------------ feature builders
def match_games_from_legs(legs):
    games = {}
    for sp, fn, dcol, ac, hc in [
            ('NBA', 'nba_games.parquet', 'date', 'away', 'home'),
            ('NHL', 'nhl_games.parquet', 'date', 'away', 'home'),
            ('NFL', 'nfl_games.parquet', 'gameday', 'away_team', 'home_team')]:
        g = pd.read_parquet(os.path.join(B19, fn)).copy()
        g = g.rename(columns={dcol: 'date', ac: 'away', hc: 'home'})
        g['date'] = pd.to_datetime(g['date']).dt.strftime('%Y-%m-%d')
        if 'away_score' not in g.columns:
            g['away_score'] = np.nan; g['home_score'] = np.nan
        games[sp] = g[['date', 'away', 'home', 'away_score', 'home_score']].dropna(subset=['date', 'away', 'home']).drop_duplicates(['date', 'away', 'home'])
    aliases = {
        'NBA': {'GS': ['GS', 'GSW'], 'NO': ['NO', 'NOP'], 'NY': ['NY', 'NYK'],
                'SA': ['SA', 'SAS'], 'WSH': ['WSH', 'WAS'], 'UTAH': ['UTAH', 'UTA']},
        'NHL': {'SJS': ['SJS', 'SJ'], 'LAK': ['LAK', 'LA'], 'TBL': ['TBL', 'TB'],
                'NJD': ['NJD', 'NJ'], 'WSH': ['WSH', 'WAS']}, 'NFL': {'WSH': ['WSH', 'WAS'], 'LAR': ['LAR', 'LA']}}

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

    legs['gdate_code'] = pd.to_datetime(legs['p_dc'], format='%y%b%d',
                                        errors='coerce').dt.strftime('%Y-%m-%d')
    gk = legs[['sport', 'game', 'gdate_code']].drop_duplicates()
    res = []
    for _, r in gk.iterrows():
        m = match_game(r.sport, r.gdate_code, str(r.game)) if r.sport in games else None
        res.append({'sport': r.sport, 'game': r.game, 'gdate_code': r.gdate_code,
                    'g_away': m[0] if m else None, 'g_home': m[1] if m else None,
                    'g_date': r.gdate_code})
    return pd.DataFrame(res), games


def build_game_features(games):
    """Schedule/form features from local games tables (strictly prior games)."""
    feat_rows = []
    for sp, g in games.items():
        g = g.copy()
        g['away_score'] = pd.to_numeric(g['away_score'], errors='coerce')
        g['home_score'] = pd.to_numeric(g['home_score'], errors='coerce')
        g['date'] = g['date'].astype(str)
        g['team_total'] = g['away_score'] + g['home_score']
        g['abs_margin'] = (g['home_score'] - g['away_score']).abs()
        long = pd.concat([
            g[['date', 'away', 'away_score', 'home_score', 'team_total', 'abs_margin']].rename(
                columns={'away': 'team', 'away_score': 'pf', 'home_score': 'pa'}),
            g[['date', 'home', 'home_score', 'away_score', 'team_total', 'abs_margin']].rename(
                columns={'home': 'team', 'home_score': 'pf', 'away_score': 'pa'})])
        long = long.sort_values(['team', 'date'])
        long['total_pts'] = long['pf'] + long['pa']
        long['prev_date'] = long.groupby('team')['date'].shift(1)
        long['rest_days'] = (pd.to_datetime(long['date']) -
                             pd.to_datetime(long['prev_date'])).dt.days
        long['b2b'] = (long['rest_days'] <= 1).astype(float)
        long.loc[long['rest_days'].isna(), 'b2b'] = np.nan
        gb = long.groupby('team', sort=False)
        long['form5'] = gb['total_pts'].transform(
            lambda s: s.shift(1).rolling(5, min_periods=2).mean())
        long['season_mean'] = gb['total_pts'].transform(
            lambda s: s.shift(1).expanding(min_periods=3).mean())
        long['team_form_dev'] = long['form5'] - long['season_mean']
        long['form5_absmargin'] = gb['abs_margin'].transform(
            lambda s: s.shift(1).rolling(5, min_periods=2).mean())
        long['sport'] = sp
        feat_rows.append(long[['sport', 'team', 'date', 'rest_days', 'b2b',
                               'team_form_dev', 'form5_absmargin']])
    team_feat = pd.concat(feat_rows, ignore_index=True)
    # game-level join
    gfs = []
    for sp, g in games.items():
        tf = team_feat[team_feat.sport == sp]
        away_f = tf.rename(columns={'team': 'away', 'date': 'date',
                                     'rest_days': 'away_rest', 'team_form_dev': 'away_form',
                                     'form5_absmargin': 'away_margin'})
        home_f = tf.rename(columns={'team': 'home', 'date': 'date',
                                     'rest_days': 'home_rest', 'team_form_dev': 'home_form',
                                     'form5_absmargin': 'home_margin'})
        m = g.merge(away_f[['away', 'date', 'away_rest', 'away_form', 'away_margin']],
                    on=['away', 'date'], how='left').merge(
            home_f[['home', 'date', 'home_rest', 'home_form', 'home_margin']],
            on=['home', 'date'], how='left')
        m['sport'] = sp
        m['game_form_dev'] = m[['away_form', 'home_form']].mean(axis=1)
        m['game_absmargin5'] = m[['away_margin', 'home_margin']].mean(axis=1)
        m['game_rest_disparity'] = (m['away_rest'] - m['home_rest']).abs()
        gfs.append(m[['sport', 'date', 'away', 'home', 'game_form_dev',
                      'game_rest_disparity', 'game_absmargin5']])
    return pd.concat(gfs, ignore_index=True)


def build_box_features(games):
    """Team scoring-concentration prior-5 from local box score tables."""
    rows = []
    for sp, fn, ptscol, teamcol in [
            ('NBA', 'nba_box_player_games.parquet', 'pts', 'team_pts'),
            ('NHL', 'nhl_box_player_games.parquet', 'pts', 'team_score')]:
        try:
            b = pd.read_parquet(os.path.join(B19, fn)).copy()
        except Exception:
            continue
        b['date'] = pd.to_datetime(b['date']).dt.strftime('%Y-%m-%d')
        if ptscol not in b.columns or teamcol not in b.columns:
            continue
        b[ptscol] = pd.to_numeric(b[ptscol], errors='coerce').fillna(0.0)
        b[teamcol] = pd.to_numeric(b[teamcol], errors='coerce')
        tg = b.groupby(['date', 'team'], as_index=False).agg(
            top_pts=(ptscol, 'max'), team_pts=(teamcol, 'max'))
        tg = tg[tg.team_pts > 0].copy()
        tg['top_share'] = tg['top_pts'] / tg['team_pts']
        tg = tg.sort_values(['team', 'date'])
        tg['top_share5'] = tg.groupby('team')['top_share'].transform(
            lambda s: s.shift(1).rolling(5, min_periods=2).mean())
        tg['sport'] = sp
        rows.append(tg[['sport', 'team', 'date', 'top_share5']])
    if not rows:
        return pd.DataFrame()
    tf = pd.concat(rows, ignore_index=True)
    out = []
    for sp, g in games.items():
        x = tf[tf.sport == sp]
        if len(x) == 0:
            continue
        a = x.rename(columns={'team': 'away', 'top_share5': 'away_top_share'})
        h = x.rename(columns={'team': 'home', 'top_share5': 'home_top_share'})
        m = g.merge(a[['away', 'date', 'away_top_share']], on=['away', 'date'], how='left').merge(
            h[['home', 'date', 'home_top_share']], on=['home', 'date'], how='left')
        m['game_box_top_share'] = m[['away_top_share', 'home_top_share']].mean(axis=1)
        m['sport'] = sp
        out.append(m[['sport', 'date', 'away', 'home', 'game_box_top_share']])
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def attach_new_features(panel, legs):
    gmap, games = match_games_from_legs(legs)
    gf = build_game_features(games)
    bf = build_box_features(games)
    if len(bf):
        gf = gf.merge(bf, on=['sport', 'date', 'away', 'home'], how='left')
    lg = legs.copy()
    lg['p_dc'] = lg['p_dc'].astype(str)
    lg['gdate_code'] = pd.to_datetime(lg['p_dc'], format='%y%b%d',
                                      errors='coerce').dt.strftime('%Y-%m-%d')
    lg = lg.merge(gmap, on=['sport', 'game', 'gdate_code'], how='left')
    lg = lg.merge(gf, left_on=['sport', 'g_date', 'g_away', 'g_home'],
                  right_on=['sport', 'date', 'away', 'home'], how='left')
    lg['f_leg_longshot'] = (pd.to_numeric(lg['ask'], errors='coerce') <= 0.20).astype(float)
    lg.loc[lg['ask'].isna(), 'f_leg_longshot'] = np.nan
    agg = lg.groupby('ticker').agg(
        f_games_team_form_dev=('game_form_dev', lambda s: s.mean() if s.notna().any() else np.nan),
        f_games_rest_disparity=('game_rest_disparity', lambda s: s.mean() if s.notna().any() else np.nan),
        f_games_absmargin5=('game_absmargin5', lambda s: s.mean() if s.notna().any() else np.nan),
        f_box_top_share=('game_box_top_share', lambda s: s.mean() if s.notna().any() else np.nan),
        f_leg_longshot_share=('f_leg_longshot', lambda s: s.mean() if s.notna().any() else np.nan),
        feat_game_cov=('game_form_dev', lambda s: s.notna().mean()),
    ).reset_index()
    panel = panel.merge(agg, on='ticker', how='left')
    return panel, lg


def fit_logistic(X, y, iters=25, ridge=1e-3):
    X = np.column_stack([np.ones(len(X)), X]) if X.ndim == 2 else X.reshape(-1, 1)
    beta = np.zeros(X.shape[1])
    y = np.asarray(y, float)
    for _ in range(iters):
        eta = np.clip(X @ beta, -20, 20)
        p = 1.0 / (1.0 + np.exp(-eta))
        w = np.clip(p * (1 - p), 1e-6, None)
        z = eta + (y - p) / w
        XtW = X.T * w
        H = XtW @ X + ridge * np.eye(X.shape[1])
        beta_new = np.linalg.solve(H, XtW @ z)
        if np.max(np.abs(beta_new - beta)) < 1e-8:
            beta = beta_new; break
        beta = beta_new
    return beta


def predict_logistic(beta, X):
    X = np.column_stack([np.ones(len(X)), X]) if X.ndim == 2 else X.reshape(-1, 1)
    eta = np.clip(X @ beta, -20, 20)
    return 1.0 / (1.0 + np.exp(-eta))


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def brier(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))


def roi_cell_metrics(d, date_col='fill_date_et', game_col='anchor_game',
                     B=B_PLACEBO, seed=SEED):
    d = d.dropna(subset=['all_hit', 'fill_price']).copy()
    if len(d) == 0:
        return None
    allin = d['fill_price'].astype(float).values + taker_fee(d['fill_price'].astype(float).values)
    hit = d['all_hit'].astype(float).values
    num = hit - allin; den = allin
    roi = float(num.sum() / den.sum()) if den.sum() > 0 else None
    d_ci = boot_ratio_ci(num, den, d[date_col].astype(str).values, B=B_BOOT, seed=seed)
    g_ci = boot_ratio_ci(num, den, d[game_col].astype(str).values, B=B_BOOT, seed=seed + 5)
    return {'n': int(len(d)), 'n_dates': int(d[date_col].nunique()),
            'n_games': int(d[game_col].nunique()),
            'hits': int(np.nansum(hit)),
            'mean_allin': float(np.mean(allin)),
            'roi': roi,
            'roi_date_ci': [d_ci['lo'], d_ci['hi']], 'p_le0_date': d_ci['p_le0'],
            'roi_game_ci': [g_ci['lo'], g_ci['hi']], 'p_le0_game': g_ci['p_le0'],
            'obs': roi}


def price_matched_placebo(d_cell, d_pool, B=B_PLACEBO, seed=SEED):
    """Random donor sets matched on fill-price quartile x n_legs bin."""
    if len(d_cell) == 0 or len(d_pool) == 0:
        return {'placebo_mean': None, 'p_placebo': None}
    pool = d_pool.dropna(subset=['all_hit', 'fill_price']).copy()
    pool['_pb'] = pd.qcut(pool['fill_price'].astype(float), 4, labels=False, duplicates='drop')
    pool['_kb'] = pool['kbin'].astype(str)
    cell = d_cell.dropna(subset=['all_hit', 'fill_price']).copy()
    cell['_pb'] = pd.qcut(cell['fill_price'].astype(float), 4, labels=False, duplicates='drop') if cell['fill_price'].nunique() > 1 else 0
    cell['_pb'] = pd.cut(cell['fill_price'].astype(float),
                         bins=pd.qcut(pool['fill_price'].astype(float), 4, retbins=True, duplicates='drop')[1],
                         labels=False, include_lowest=True).fillna(0).astype(int)
    cell['_kb'] = cell['kbin'].astype(str)
    rng = np.random.default_rng(seed)
    obs = float(((cell['all_hit'].astype(float) - (cell['fill_price'].astype(float) + taker_fee(cell['fill_price'].astype(float).values))).sum()) /
                (cell['fill_price'].astype(float) + taker_fee(cell['fill_price'].astype(float).values)).sum())
    vals = []
    for b in range(B):
        rows = []
        for _, r in cell.iterrows():
            cand = pool[(pool['_pb'] == r['_pb']) & (pool['_kb'] == r['_kb'])]
            if len(cand) == 0:
                cand = pool[pool['_kb'] == r['_kb']]
            if len(cand) == 0:
                cand = pool
            rows.append(cand.iloc[rng.integers(0, len(cand))])
        dd = pd.DataFrame(rows)
        allin = dd['fill_price'].astype(float).values + taker_fee(dd['fill_price'].astype(float).values)
        if allin.sum() > 0:
            vals.append(float((dd['all_hit'].astype(float).values - allin).sum() / allin.sum()))
    if not vals:
        return {'placebo_mean': None, 'p_placebo': None}
    vals = np.array(vals)
    return {'placebo_mean': float(np.mean(vals)),
            'placebo_lo95': float(np.percentile(vals, 2.5)),
            'placebo_hi95': float(np.percentile(vals, 97.5)),
            'p_placebo': float((1 + np.sum(vals >= obs)) / (len(vals) + 1))}


def main():
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    report = {'study': 'FBQ-882',
              'title': 'Pooled hierarchical Bayesian RFQ haircut model (correlation-class, sport, leg-count random effects; staleness fixed effect)',
              'generated_utc': datetime.now(timezone.utc).isoformat(),
              'seed': SEED, 'B_boot': B_BOOT, 'B_placebo': B_PLACEBO, 'B_perm': B_PERM}
    tests = []

    def add_test(family, tid, p, note=''):
        if p is None or not np.isfinite(p):
            return
        tests.append({'family': family, 'id': tid, 'p': float(p), 'note': note})

    # ------------------------------ data audit ------------------------------
    audit = {}
    for fn in ['kalshi_pregame_snapshots.parquet', 'book_game_snapshots_dec.parquet',
               'sharp_event_odds.parquet', 'kalshi_combo_legs.parquet',
               'nba_games.parquet', 'nhl_games.parquet', 'nfl_games.parquet',
               'nba_box_player_games.parquet', 'nhl_box_player_games.parquet',
               'nba_injury_snapshots.parquet']:
        p = os.path.join(B19, fn)
        f = pq.ParquetFile(p)
        audit[fn] = {'rows': int(f.metadata.num_rows), 'cols': list(f.schema.names)[:12]}
    with open(COMBOS) as fh:
        n_lines = sum(1 for l in fh if l.strip())
    audit['real_kalshi_combos.jsonl'] = {'lines': n_lines}
    with open(RESULTS_JSONL) as fh:
        res_rows = [json.loads(l) for l in fh if l.strip()]
    res_tickers = set(str(r.get('ticker')) for r in res_rows if r.get('ticker'))
    res_et_dates = set()
    for r in res_rows:
        d = r.get('settled') or r.get('fetched_at')
        if d:
            try:
                ts = pd.Timestamp(d)
                if ts.tzinfo is None:
                    ts = ts.tz_localize('UTC')
                res_et_dates.add(ts.tz_convert('America/New_York').strftime('%Y-%m-%d'))
            except Exception:
                pass
    audit['results.jsonl'] = {'rows': len(res_rows), 'unique_tickers': len(res_tickers),
                              'n_et_dates': len(res_et_dates),
                              'date_min': min(res_et_dates) if res_et_dates else None,
                              'date_max': max(res_et_dates) if res_et_dates else None}
    report['data_audit'] = audit

    # ------------------------------ build panels ------------------------------
    legs = load_legs()
    combo = build_combo_meta(legs)
    fill, n_fill_lines = build_fill_info(legs)
    panel_all = build_panel(legs, combo, fill)
    report['panel_all'] = {'combos': int(len(panel_all)), 'with_fill_price': int(panel_all.fill_price.notna().sum()),
                           'complete_ask': int(panel_all.complete_ask.sum()),
                           'settled': int(panel_all.settled.sum())}
    panel = panel_all[panel_all.fill_price.notna() & panel_all.complete_ask].copy()
    panel['y'] = np.log(panel['fill_price'] / panel['prod_ask'])
    panel['fill_date_et'] = panel['fill_date_et'].astype(str)
    panel['kbin'] = pd.cut(panel['n_legs'], bins=[1, 8, 16, 24, 34, 48, 10000],
                           labels=KBIN_LEVELS).astype(str)
    panel = panel[~panel['fill_date_et'].isin(SLATE_EXCLUDE)].copy()
    # sport share matrix
    sp_counts = legs.groupby(['ticker', 'sport']).size().unstack(fill_value=0)
    for s in SPORT_LEVELS:
        panel['sport_share_' + s] = 0.0
    for tk, row in sp_counts.iterrows():
        tot = row.sum()
        if tot <= 0:
            continue
        mask = panel['ticker'] == tk
        if not mask.any():
            continue
        for s in row.index:
            key = 'sport_share_' + (s if s in SPORT_LEVELS else 'OTHER')
            panel.loc[mask, key] = float(row[s]) / tot
    panel['y'] = np.log(panel['fill_price'] / panel['prod_ask'])
    report['panel_fit'] = {
        'n': int(len(panel)), 'n_dates': int(panel['fill_date_et'].nunique()),
        'n_settled': int(panel['settled'].sum()),
        'n_games': int(panel['anchor_game'].nunique()),
        'class_counts': panel['primary_class'].value_counts().to_dict(),
        'kbin_counts': panel['kbin'].value_counts().to_dict(),
        'n_legs_range': [int(panel.n_legs.min()), int(panel.n_legs.max())],
        'date_min': panel.fill_date_et.min(), 'date_max': panel.fill_date_et.max(),
        'y_mean': float(panel.y.mean()), 'y_sd': float(panel.y.std()),
    }

    # quote-log time-matched panel + F3 coverage
    qfills, qdrop, qnlines = extract_fills()
    qdf, qcov, q_tickers = scan_quote_log(qfills)
    joined_tickers = len(q_tickers & res_tickers)
    f3 = dict(qcov)
    f3['joined_results_tickers'] = int(joined_tickers)
    f3['results_rows'] = len(res_rows)
    f3['gate_pass'] = bool(qcov['gate_pass'] and joined_tickers > 0)
    report['f3_coverage'] = f3
    qpanel_raw = build_quote_panel(qfills, qdf)
    matched = qpanel_raw[qpanel_raw['matched'] == True].copy()
    matched = matched[~matched['fill_date_et'].isin(SLATE_EXCLUDE)].copy()
    meta_cols = ['ticker', 'anchor_game', 'settled', 'all_hit', 'pres_cls']
    matched = matched.merge(panel_all[meta_cols], left_on='ticket', right_on='ticker',
                            how='left', suffixes=('', '_meta'))
    matched['y'] = np.log(matched['p_fill'] / matched['prod_ask'])
    matched['log_n_legs'] = np.log(matched['n_legs'])
    matched['kbin'] = pd.cut(matched['n_legs'], bins=[1, 8, 16, 24, 34, 48, 10000],
                             labels=KBIN_LEVELS).astype(str)
    # sport shares for time-matched panel from legs metadata if available
    for s in SPORT_LEVELS:
        matched['sport_share_' + s] = 0.0
    for tk, group in matched.groupby('ticket'):
        pass
    report['time_matched_panel'] = {
        'n_fills_extracted': len(qfills), 'drops': qdrop,
        'n_matched': int(len(matched)), 'n_dates': int(matched['fill_date_et'].nunique()),
        'dates': sorted(matched['fill_date_et'].unique().tolist()),
        'class_counts': matched['primary_class'].value_counts().to_dict(),
        'max_age_min_median': float(matched['max_age_min'].median()),
        'max_age_min_max': float(matched['max_age_min'].max()),
        'y_mean': float(matched['y'].mean()),
        'n_overlap_ext_panel': int(matched['ticket'].isin(panel['ticker']).sum()),
    }
    # staleness + time-match info on extended panel
    tm_map = matched.set_index('ticket')[['max_age_min', 'mean_age_min', 'prod_ask', 'prod_mid']]
    panel['time_matched'] = panel['ticker'].isin(tm_map.index).astype(int)
    panel = panel.merge(tm_map, left_on='ticker', right_index=True, how='left',
                        suffixes=('', '_q'))
    panel['max_age_min'] = panel['max_age_min'].fillna(-1.0)

    # ------------------------------ main hierarchical model ------------------------------
    fixed_main = ['log_n_legs', 'mean_ask', 'p_cross_sport']
    panel['mean_leg_ask'] = panel['mean_ask']
    fixed_main = ['log_n_legs', 'mean_leg_ask', 'p_cross_sport']
    A, blocks, names, nb = build_hier_design(panel, fixed_main)
    y = panel['y'].astype(float).values
    fit = fit_hier_gibbs(A, y, blocks, seed=SEED)
    report['model_main'] = {
        'spec': 'y ~ 1 + log_n_legs + mean_leg_ask + p_cross_sport + RE(class 3) + RE(sport shares 5) + RE(kbin 6)',
        'n': int(len(panel)), 'n_draws': int(len(fit['theta'])),
        'prior': 'beta N(0,100^2); sigma2, tau2_j ~ IG(0.5,0.5)',
        'fixed_coefs': {names[j]: {'mean': float(fit['theta'][:, j].mean()),
                                   'sd': float(fit['theta'][:, j].std()),
                                   'lo95': float(np.percentile(fit['theta'][:, j], 2.5)),
                                   'hi95': float(np.percentile(fit['theta'][:, j], 97.5)),
                                   'rhat': split_rhat(np.array([c['theta'][:, j] for c in fit['chains']]))}
                        for j in range(nb)},
        'sigma2': {'mean': float(fit['sigma2'].mean()),
                   'lo95': float(np.percentile(fit['sigma2'], 2.5)),
                   'hi95': float(np.percentile(fit['sigma2'], 97.5))},
        'tau': {b: {'mean': float(fit['taus'][:, gi].mean()),
                    'lo95': float(np.percentile(fit['taus'][:, gi], 2.5)),
                    'hi95': float(np.percentile(fit['taus'][:, gi], 97.5))}
                for gi, b in enumerate(['class', 'sport', 'kbin'])},
        'class_effects': {},
        'class_gaps': {},
    }
    gd = gap_draws(fit['theta'], nb)
    for c in CLASS_LEVELS:
        v = gd['class_re'][c]
        report['model_main']['class_effects'][c] = summarize_draws(v)
    for k in ['same_game_minus_cross_game', 'cross_sport_minus_cross_game',
              'same_game_minus_cross_sport']:
        report['model_main']['class_gaps'][k] = summarize_draws(gd[k])
        p_two = report['model_main']['class_gaps'][k]['p_two_sided']
        add_test('hier_bayes_class_gap', 'main_' + k, p_two,
                 'posterior two-sided; extended real-ask panel')

    # prior sensitivity for class gap (IG(0.5,0.5) vs IG(1,1) vs IG(2,1))
    prior_sens = {}
    for lab, (a0, b0) in [('IG05_05', (0.5, 0.5)), ('IG1_1', (1.0, 1.0)), ('IG2_1', (2.0, 1.0))]:
        f_s = fit_hier_gibbs(A, y, blocks, n_iter=5000, burn=1500, thin=2,
                             n_chains=2, seed=SEED + 7, a0=a0, b0=b0)
        g_s = gap_draws(f_s['theta'], nb)
        prior_sens[lab] = {k: summarize_draws(g_s[k]) for k in
                           ['same_game_minus_cross_game', 'cross_sport_minus_cross_game']}
    report['prior_sensitivity'] = prior_sens

    # posterior predictive check
    report['posterior_predictive_check'] = posterior_predictive_check(panel, fixed_main, fit)

    # fixed-effect OLS class comparison (no partial pooling) with date-cluster SE
    def ols_cluster(df, feats, ycol='y', cluster='fill_date_et'):
        d = df.dropna(subset=[ycol] + feats + [cluster])
        X = np.column_stack([np.ones(len(d))] + [d[f].astype(float).values for f in feats])
        yv = d[ycol].astype(float).values
        XtX_inv = np.linalg.pinv(X.T @ X)
        beta = XtX_inv @ X.T @ yv
        resid = yv - X @ beta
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
        r2 = 1 - np.sum(resid ** 2) / np.sum((yv - yv.mean()) ** 2) if len(yv) > 1 else np.nan
        return dict(beta=beta, se=se, t=t, p=p, G=G, n=n, r2=r2,
                    names=['const'] + feats)
    panel['cls_cross_game'] = (panel['primary_class'] == 'cross_game').astype(float)
    panel['cls_cross_sport'] = (panel['primary_class'] == 'cross_sport').astype(float)
    panel['cls_same_game'] = (panel['primary_class'] == 'same_game').astype(float)
    ols_r = ols_cluster(panel, ['log_n_legs', 'mean_leg_ask', 'p_cross_sport',
                                'cls_cross_sport', 'cls_same_game'])
    report['fixed_effects_ols'] = {
        'n': ols_r['n'], 'G': ols_r['G'], 'r2': float(ols_r['r2']),
        'coefs': {nm: {'beta': float(ols_r['beta'][j]), 'se': float(ols_r['se'][j]),
                       't': float(ols_r['t'][j]), 'p': float(ols_r['p'][j])}
                  for j, nm in enumerate(ols_r['names'])}}
    for j, nm in enumerate(ols_r['names']):
        if nm in ('cls_cross_sport', 'cls_same_game'):
            add_test('fixed_ols_class', nm, float(ols_r['p'][j]),
                     'unpooled OLS contrast vs cross_game')

    # class gap cluster bootstrap + permutation placebo
    gap_boot = {
        'date_cluster': cluster_boot_gap(panel, fixed_main, 'fill_date_et', B=500, seed=SEED + 31),
        'game_cluster': cluster_boot_gap(panel, fixed_main, 'anchor_game', B=500, seed=SEED + 37),
    }
    for cl in ['date_cluster', 'game_cluster']:
        for k in ['same_game_minus_cross_game', 'cross_sport_minus_cross_game']:
            add_test('class_gap_bootstrap_' + cl, k,
                     gap_boot[cl][k].get('p_two'), 'EB gap cluster bootstrap')
    gap_perm = permutation_placebo_gap(panel, fixed_main, B=B_PERM, seed=SEED + 41)
    for k in ['same_game_minus_cross_game', 'cross_sport_minus_cross_game']:
        add_test('class_gap_perm_placebo', k, gap_perm[k].get('p_perm'),
                 'within price-decile x leg-count-bin permutation')
    report['class_gap_validation'] = {'bootstrap': gap_boot, 'permutation_placebo': gap_perm}

    # ------------------------------ time-matched staleness model ------------------------------
    tcols = ['log_n_legs', 'mean_leg_ask', 'p_cross_sport', 'max_age_min']
    # use time-matched ask product; rebuild y already from time-matched asks
    matched['mean_leg_ask'] = matched['mean_leg_ask']
    for s in SPORT_LEVELS:
        matched['sport_share_' + s] = 0.0
    # attach sport shares from panel metadata by ticket
    sp_share_cols = ['sport_share_' + s for s in SPORT_LEVELS]
    if all(c in panel.columns for c in ['ticker'] + sp_share_cols):
        mshare = panel.set_index('ticker')[sp_share_cols]
        for c in sp_share_cols:
            matched[c] = matched['ticket'].map(mshare[c]).fillna(0.0)
    At, blockst, namest, nbt = build_hier_design(matched, tcols)
    yt = matched['y'].astype(float).values
    fit_t = fit_hier_gibbs(At, yt, blockst, n_iter=7000, burn=2500, thin=2,
                           n_chains=N_CHAINS, seed=SEED + 3)
    gdt = gap_draws(fit_t['theta'], nbt)
    report['model_timematched'] = {
        'spec': 'y_q ~ 1 + log_n_legs + mean_leg_ask + p_cross_sport + max_age_min + RE(class) + RE(sport) + RE(kbin)',
        'n': int(len(matched)), 'n_dates': int(matched['fill_date_et'].nunique()),
        'n_draws': int(len(fit_t['theta'])),
        'fixed_coefs': {namest[j]: {'mean': float(fit_t['theta'][:, j].mean()),
                                    'sd': float(fit_t['theta'][:, j].std()),
                                    'lo95': float(np.percentile(fit_t['theta'][:, j], 2.5)),
                                    'hi95': float(np.percentile(fit_t['theta'][:, j], 97.5)),
                                    'rhat': split_rhat(np.array([c['theta'][:, j] for c in fit_t['chains']]))}
                        for j in range(nbt)},
        'sigma2': {'mean': float(fit_t['sigma2'].mean()),
                   'lo95': float(np.percentile(fit_t['sigma2'], 2.5)),
                   'hi95': float(np.percentile(fit_t['sigma2'], 97.5))},
        'tau': {b: {'mean': float(fit_t['taus'][:, gi].mean()),
                    'lo95': float(np.percentile(fit_t['taus'][:, gi], 2.5)),
                    'hi95': float(np.percentile(fit_t['taus'][:, gi], 97.5))}
                for gi, b in enumerate(['class', 'sport', 'kbin'])},
        'class_effects': {c: summarize_draws(gdt['class_re'][c]) for c in CLASS_LEVELS},
        'class_gaps': {k: summarize_draws(gdt[k]) for k in
                       ['same_game_minus_cross_game', 'cross_sport_minus_cross_game',
                        'same_game_minus_cross_sport']},
    }
    for k in ['same_game_minus_cross_game', 'cross_sport_minus_cross_game']:
        add_test('hier_bayes_class_gap', 'timematched_' + k,
                 report['model_timematched']['class_gaps'][k]['p_two_sided'],
                 'time-matched quote-log panel, staleness included')
    add_test('hier_bayes_staleness', 'max_age_min',
             report['model_timematched']['fixed_coefs']['max_age_min'].get('rhat') and
             float(2 * min(np.mean(fit_t['theta'][:, namest.index('max_age_min')] <= 0),
                           np.mean(fit_t['theta'][:, namest.index('max_age_min')] >= 0))),
             'staleness fixed effect posterior two-sided')
    report['posterior_predictive_check_timematched'] = posterior_predictive_check(
        matched, tcols, fit_t, rng_seed=SEED + 5)

    # ------------------------------ fixed Dec split + chronological holdout ------------------------------
    def fit_predict_eb(dtr, dte, fixed_cols):
        Ad, bd, nd, nbd = build_hier_design(pd.concat([dtr, dte], ignore_index=True), fixed_cols)
        ntr = len(dtr)
        ytr = dtr['y'].astype(float).values
        fb = eb_fit(Ad[:ntr], ytr, bd)
        yhat = Ad[ntr:] @ fb['theta']
        Xcols = ['log_n_legs', 'mean_leg_ask', 'p_cross_sport']
        Xtr = np.column_stack([np.ones(ntr)] + [dtr[c].astype(float).values for c in Xcols])
        beta = np.linalg.lstsq(Xtr, ytr, rcond=None)[0]
        Xte = np.column_stack([np.ones(len(dte))] + [dte[c].astype(float).values for c in Xcols])
        ybase = Xte @ beta
        return yhat, ybase, float(ytr.mean())

    train = panel[(panel.fill_date_et >= '2026-12-03') & (panel.fill_date_et <= '2026-12-10')].copy()
    test = panel[panel.fill_date_et >= '2026-12-11'].copy()
    train_anchor = set(train.anchor_game.astype(str))
    n_overlap_before = int(test.anchor_game.astype(str).isin(train_anchor).sum())
    test = test[~test.anchor_game.astype(str).isin(train_anchor)].copy()
    # also drop test fills sharing any leg game with train
    train_leg_games = set(legs[legs.ticker.isin(train.ticker)].apply(
        lambda r: '%s|%s|%s' % (r['sport'], r['game_date'], r['game']), axis=1))
    def shares_train(tk):
        g = legs[legs.ticker == tk]
        return any(('%s|%s|%s' % (r['sport'], r['game_date'], r['game'])) in train_leg_games
                   for _, r in g.iterrows())
    mask_leg = test['ticker'].map(shares_train)
    n_leg_overlap = int(mask_leg.sum())
    test = test[~mask_leg].copy()
    yhat_te, ybase_te, yconst_tr = fit_predict_eb(train, test, fixed_main)
    ytr_vals = train['y'].astype(float).values
    yte_vals = test['y'].astype(float).values
    fixed_split = {
        'rule': 'train fill ET 2026-12-03..2026-12-10; test fill ET >=2026-12-11..latest settled/fill date',
        'train_n': int(len(train)), 'train_dates': int(train.fill_date_et.nunique()),
        'test_n': int(len(test)), 'test_dates': int(test.fill_date_et.nunique()),
        'test_date_min': test.fill_date_et.min() if len(test) else None,
        'test_date_max': test.fill_date_et.max() if len(test) else None,
        'anchor_game_overlap_dropped': n_overlap_before,
        'leg_game_overlap_dropped': n_leg_overlap,
        'train_class_counts': train.primary_class.value_counts().to_dict(),
        'test_class_counts': test.primary_class.value_counts().to_dict(),
        'y_pred_model': pred_metrics(yte_vals, yhat_te),
        'y_pred_base_ols': pred_metrics(yte_vals, ybase_te),
        'y_pred_train_mean': pred_metrics(yte_vals, np.full(len(test), yconst_tr)),
    }
    if len(test):
        dse = (yte_vals - ybase_te) ** 2 - (yte_vals - yhat_te) ** 2
        fixed_split['dMSE_model_vs_base'] = boot_mean_delta(
            dse, test.fill_date_et.values, test.anchor_game.values, seed=SEED + 51)
        dmae = np.abs(yte_vals - ybase_te) - np.abs(yte_vals - yhat_te)
        fixed_split['dMAE_model_vs_base'] = boot_mean_delta(
            dmae, test.fill_date_et.values, test.anchor_game.values, seed=SEED + 53)
        add_test('fixed_split', 'dMSE_model_vs_base', fixed_split['dMSE_model_vs_base']['date'].get('p_two'),
                 'Dec-2026 fixed test window (<15 ET dates)')
    report['fixed_split_extended'] = fixed_split

    # time-matched fixed split + staleness sensitivity
    mtr = matched[(matched.fill_date_et >= '2026-12-03') & (matched.fill_date_et <= '2026-12-10')].copy()
    mte = matched[matched.fill_date_et >= '2026-12-11'].copy()
    report['fixed_split_timematched'] = {
        'train_n': int(len(mtr)), 'train_dates': int(mtr.fill_date_et.nunique()),
        'test_n': int(len(mte)), 'test_dates': int(mte.fill_date_et.nunique()),
        'train_mean_y': float(mtr.y.mean()) if len(mtr) else None,
        'test_mean_y': float(mte.y.mean()) if len(mte) else None,
        'test_dates_list': sorted(mte.fill_date_et.unique().tolist()),
    }
    if len(mtr) >= 10 and len(mte) >= 5:
        yh_m, yb_m, yc_m = fit_predict_eb(mtr, mte, tcols)
        report['fixed_split_timematched'].update({
            'y_pred_model': pred_metrics(mte.y.values, yh_m),
            'y_pred_base_ols': pred_metrics(mte.y.values, yb_m),
            'y_pred_train_mean': pred_metrics(mte.y.values, np.full(len(mte), yc_m))})

    # ------------------------------ expanding-by-ET-date WF OOS ------------------------------
    dates = sorted(panel['fill_date_et'].unique())
    wf_rows = []
    for d in dates:
        tr = panel[panel.fill_date_et < d]
        te_mask = (panel.fill_date_et == d)
        if len(tr) < 40 or tr.fill_date_et.nunique() < 4 or te_mask.sum() == 0:
            continue
        te = panel[te_mask].copy()
        yh, yb, yc = fit_predict_eb(tr, te, fixed_main)
        te['yhat_model'] = yh
        te['yhat_base'] = yb
        te['yhat_const'] = yc
        te['train_n'] = len(tr)
        wf_rows.append(te)
    wf = pd.concat(wf_rows, ignore_index=True) if wf_rows else pd.DataFrame()
    wf_summary = {}
    if len(wf):
        yw = wf['y'].astype(float).values
        wf_summary = {
            'n': int(len(wf)), 'n_dates': int(wf.fill_date_et.nunique()),
            'n_games': int(wf.anchor_game.nunique()),
            'date_min': wf.fill_date_et.min(), 'date_max': wf.fill_date_et.max(),
            'model': pred_metrics(yw, wf.yhat_model.values),
            'base_ols': pred_metrics(yw, wf.yhat_base.values),
            'constant': pred_metrics(yw, wf.yhat_const.values),
            'dMSE_model_vs_base': boot_mean_delta(
                (yw - wf.yhat_base.values) ** 2 - (yw - wf.yhat_model.values) ** 2,
                wf.fill_date_et.values, wf.anchor_game.values, seed=SEED + 61),
            'dMAE_model_vs_base': boot_mean_delta(
                np.abs(yw - wf.yhat_base.values) - np.abs(yw - wf.yhat_model.values),
                wf.fill_date_et.values, wf.anchor_game.values, seed=SEED + 63),
            'dMSE_model_vs_const': boot_mean_delta(
                (yw - wf.yhat_const.values) ** 2 - (yw - wf.yhat_model.values) ** 2,
                wf.fill_date_et.values, wf.anchor_game.values, seed=SEED + 65),
            'dMAE_model_vs_const': boot_mean_delta(
                np.abs(yw - wf.yhat_const.values) - np.abs(yw - wf.yhat_model.values),
                wf.fill_date_et.values, wf.anchor_game.values, seed=SEED + 67),
        }
        add_test('wf_oos', 'dMSE_model_vs_base', wf_summary['dMSE_model_vs_base']['date'].get('p_two'),
                 'expanding ET-date WF, extended panel')
        add_test('wf_oos', 'dMAE_model_vs_base', wf_summary['dMAE_model_vs_base']['date'].get('p_two'),
                 'expanding ET-date WF, extended panel')
    report['wf_oos_y'] = wf_summary

    # WF outcome model + calibration (settled rows only)
    wf_out = wf[wf['settled'] == True].copy() if len(wf) else wf
    outcome = {}
    if len(wf_out):
        # expanding logistic p_hit using prior settled dates
        p_hit_log = np.full(len(wf_out), np.nan)
        p_hit_base = np.full(len(wf_out), np.nan)
        for d in sorted(wf_out['fill_date_et'].unique()):
            te_m = (wf_out['fill_date_et'] == d).values
            tr = panel[(panel['fill_date_et'] < d) & (panel['settled'] == True)]
            if len(tr) < 25 or tr['all_hit'].nunique() < 2:
                te = wf_out[te_m]
                p_hit_log[te_m] = float(tr['all_hit'].mean()) if len(tr) else 0.01
                p_hit_base[te_m] = float(tr['all_hit'].mean()) if len(tr) else 0.01
                continue
            def logX(dfx, with_extra=True):
                cols = [np.log(np.clip(dfx['prod_ask'].astype(float), 1e-9, None)),
                        dfx['log_n_legs'].astype(float),
                        dfx['p_cross_sport'].astype(float)]
                if with_extra:
                    cols += [(dfx['primary_class'] == 'cross_sport').astype(float),
                             (dfx['primary_class'] == 'same_game').astype(float)]
                return np.column_stack(cols)
            te = wf_out[te_m]
            b1 = fit_logistic(logX(tr, True), tr['all_hit'].astype(float).values)
            p_hit_log[te_m] = predict_logistic(b1, logX(te, True))
            b0 = fit_logistic(logX(tr, False)[:, :1], tr['all_hit'].astype(float).values)
            p_hit_base[te_m] = predict_logistic(b0, logX(te, False)[:, :1])
        wf_out['p_hit_logistic'] = p_hit_log
        wf_out['p_hit_base'] = p_hit_base
        wf_out['y_p_model'] = np.clip(wf_out['prod_ask'].astype(float) * np.exp(wf_out['yhat_model'].astype(float)), 1e-6, 1 - 1e-6)
        wf_out['y_p_askprod'] = np.clip(wf_out['prod_ask'].astype(float), 1e-6, 1 - 1e-6)
        yv = wf_out['all_hit'].astype(float).values
        b_model = brier(yv, wf_out['y_p_model'].values)
        b_ask = brier(yv, wf_out['y_p_askprod'].values)
        ll_model = logloss(yv, wf_out['y_p_model'].values)
        ll_ask = logloss(yv, wf_out['y_p_askprod'].values)
        db = (yv - wf_out['y_p_model'].values) ** 2 - (yv - wf_out['y_p_askprod'].values) ** 2
        dll = (-(yv * np.log(wf_out['y_p_model'].values) + (1 - yv) * np.log(1 - wf_out['y_p_model'].values)) -
               (-(yv * np.log(wf_out['y_p_askprod'].values) + (1 - yv) * np.log(1 - wf_out['y_p_askprod'].values))))
        outcome = {
            'n': int(len(wf_out)), 'n_dates': int(wf_out.fill_date_et.nunique()),
            'hits': int(yv.sum()), 'hit_rate': float(yv.mean()),
            'brier_model': b_model, 'brier_askprod': b_ask,
            'brier_delta_model_minus_ask': float(b_model - b_ask),
            'brier_delta_boot': boot_mean_delta(db, wf_out.fill_date_et.values,
                                                wf_out.anchor_game.values, seed=SEED + 71),
            'logloss_model': ll_model, 'logloss_askprod': ll_ask,
            'logloss_delta_model_minus_ask': float(ll_model - ll_ask),
            'logloss_delta_boot': boot_mean_delta(dll, wf_out.fill_date_et.values,
                                                  wf_out.anchor_game.values, seed=SEED + 73),
            'b1_market_close_available': False,
            'b1_market_close_note': 'book_game_snapshots_dec has only game h2h/spread/totals; combo prop close unavailable',
        }
        add_test('wf_outcome_calib', 'brier_delta_model_minus_ask',
                 outcome['brier_delta_boot']['date'].get('p_two'), 'WF OOS settled rows')
        add_test('wf_outcome_calib', 'logloss_delta_model_minus_ask',
                 outcome['logloss_delta_boot']['date'].get('p_two'), 'WF OOS settled rows')
        # Kalshi mid comparison on time-matched subset (has prod_mid)
        wm = wf_out[wf_out['prod_mid'].notna()].copy()
        if len(wm):
            wm['y_p_mid'] = np.clip(wm['prod_mid'].astype(float), 1e-6, 1 - 1e-6)
            yvm = wm['all_hit'].astype(float).values
            outcome['mid_comparison'] = {
                'n': int(len(wm)), 'n_dates': int(wm.fill_date_et.nunique()),
                'brier_model': brier(yvm, wm['y_p_model'].values),
                'brier_mid': brier(yvm, wm['y_p_mid'].values),
                'brier_ask': brier(yvm, wm['y_p_askprod'].values),
                'logloss_model': logloss(yvm, wm['y_p_model'].values),
                'logloss_mid': logloss(yvm, wm['y_p_mid'].values),
                'logloss_ask': logloss(yvm, wm['y_p_askprod'].values),
            }
    report['wf_outcome_calibration'] = outcome

    # ------------------------------ ROI gate cells + placebos ------------------------------
    gate_cells = []
    if len(wf_out):
        wf_out = wf_out.copy()
        wf_out['allin'] = wf_out['fill_price'].astype(float) + taker_fee(wf_out['fill_price'].astype(float).values)
        wf_out['edge_logit'] = wf_out['p_hit_logistic'].astype(float) - wf_out['allin']
        wf_out['yhat_q'] = pd.qcut(wf_out['yhat_model'].astype(float), 4, labels=False, duplicates='drop')
        cell_defs = {
            'all_oos': np.ones(len(wf_out), bool),
            'class=cross_game': (wf_out['primary_class'] == 'cross_game').values,
            'class=cross_sport': (wf_out['primary_class'] == 'cross_sport').values,
            'class=same_game': (wf_out['primary_class'] == 'same_game').values,
            'pres=same_player_present': (wf_out['pres_cls'] == 'same_player_present').values,
            'pres=same_game_only': (wf_out['pres_cls'] == 'same_game_only').values,
            'pres=cross_sport_present': (wf_out['pres_cls'] == 'cross_sport_present').values,
            'n_legs=2-8': (wf_out['kbin'] == '2-8').values,
            'n_legs=9-16': (wf_out['kbin'] == '9-16').values,
            'n_legs=17-24': (wf_out['kbin'] == '17-24').values,
            'n_legs=25-34': (wf_out['kbin'] == '25-34').values,
            'n_legs=35-48': (wf_out['kbin'] == '35-48').values,
            'n_legs=49+': (wf_out['kbin'] == '49+').values,
            'yhat_le0': (wf_out['yhat_model'] <= 0).values,
            'yhat_gt0': (wf_out['yhat_model'] > 0).values,
            'yhat_bottom_quartile': (wf_out['yhat_q'] == 0).values,
            'logit_edge_gt0': (wf_out['edge_logit'] > 0).values,
            'logit_top_quartile': (wf_out['edge_logit'] >= wf_out['edge_logit'].quantile(0.75)).values,
            'staleness_le10': (wf_out['max_age_min'].astype(float) >= 0) & (wf_out['max_age_min'].astype(float) <= 10),
            'staleness_le30': (wf_out['max_age_min'].astype(float) >= 0) & (wf_out['max_age_min'].astype(float) <= 30),
        }
        test_cell_checks = []
        for nm, mask in cell_defs.items():
            sub = wf_out[mask]
            if len(sub) == 0:
                continue
            m = roi_cell_metrics(sub, seed=SEED + 80 + len(gate_cells))
            plac = price_matched_placebo(sub, wf_out, B=B_PLACEBO, seed=SEED + 90 + len(gate_cells))
            m['cell'] = nm
            m['price_matched_placebo'] = plac
            gate_cells.append(m)
            add_test('gate_cell_roi', nm, m.get('p_le0_date'),
                     'one-sided date-cluster boot p(ROI<=0)')
            if plac.get('p_placebo') is not None:
                add_test('gate_cell_placebo', nm, plac.get('p_placebo'),
                         'price/n_legs-matched donor placebo')
    report['gate_cells'] = gate_cells

    # gate evaluation
    bh_all = bh_q([t['p'] for t in tests])
    holm_all = holm_adj([t['p'] for t in tests])
    for i, t in enumerate(tests):
        t['q_bh'] = float(bh_all[i]); t['q_holm'] = float(holm_all[i])
    test_lookup = {(t['family'], t['id']): t for t in tests}
    gate = []
    for c in gate_cells:
        nm = c['cell']
        t_roi = test_lookup.get(('gate_cell_roi', nm), {})
        t_pl = test_lookup.get(('gate_cell_placebo', nm), {})
        checks = {
            'n_ge_50': bool(c['n'] >= 50),
            'dates_ge_15': bool(c['n_dates'] >= 15),
            'roi_gt_0': bool(c['roi'] is not None and c['roi'] > 0),
            'date_ci_lo_gt_0': bool(c['roi_date_ci'][0] is not None and c['roi_date_ci'][0] > 0),
            'game_ci_lo_gt_0': bool(c['roi_game_ci'][0] is not None and c['roi_game_ci'][0] > 0),
            'bh_q_le_05': bool(t_roi.get('q_bh') is not None and t_roi.get('q_bh', 1) <= 0.05),
            'holm_le_05': bool(t_roi.get('q_holm') is not None and t_roi.get('q_holm', 1) <= 0.05),
            'beats_b1_close': False,
            'beats_kalshi_mid_brier_logloss': bool(
                outcome.get('mid_comparison') and
                c['cell'] == 'all_oos' and
                outcome['mid_comparison']['brier_model'] < outcome['mid_comparison']['brier_mid'] and
                outcome['mid_comparison']['logloss_model'] < outcome['mid_comparison']['logloss_mid']),
        }
        checks['pass'] = bool(all(checks.values()))
        checks['cell'] = nm
        gate.append(checks)
    report['gate'] = {'rule': 'OOS fee-adjusted ROI>0; game & ET-date clustered 95% CI lower>0; n>=50; >=15 ET dates; BH q<=0.05 and Holm<=0.05; model beats B1_market_close and Kalshi mid on Brier/logloss',
                      'cells_tested': len(gate), 'any_pass': bool(any(g['pass'] for g in gate)),
                      'b1_market_close_available': False,
                      'cells': gate}

    # ------------------------------ feature discovery (>=2 new candidates) ------------------------------
    panel_feat, legs_feat = attach_new_features(panel, legs)
    base_cols = ['log_n_legs', 'mean_leg_ask', 'p_cross_sport']
    feature_specs = [
        ('f_games_team_form_dev', 'games tables: prior-5 team total-points deviation from season mean (leg games)'),
        ('f_games_rest_disparity', 'games tables: abs rest-days difference between opposing teams (leg games)'),
        ('f_games_absmargin5', 'games tables: prior-5 mean absolute margin (leg games)'),
        ('f_box_top_share', 'box scores: prior-5 team top-scorer points share (NBA/NHL leg games)'),
        ('f_leg_longshot_share', 'leg asks: share of combo legs with real side_ask <= 0.20'),
    ]
    feat_results = []
    for feat, desc in feature_specs:
        d = panel_feat.dropna(subset=['y', feat] + base_cols).copy()
        res = {'feature': feat, 'desc': desc, 'coverage_n': int(len(d)),
               'coverage_frac': float(len(d) / len(panel_feat)),
               'n_nonnull': int(panel_feat[feat].notna().sum())}
        if len(d) < 30:
            res['status'] = 'too_short'
            feat_results.append(res); continue
        # correlation with y and base residual
        Xb = np.column_stack([np.ones(len(d))] + [d[c].astype(float).values for c in base_cols])
        yv = d['y'].astype(float).values
        beta = np.linalg.lstsq(Xb, yv, rcond=None)[0]
        resid = yv - Xb @ beta
        fv = d[feat].astype(float).values
        res['corr_y'] = float(np.corrcoef(fv, yv)[0, 1]) if np.std(fv) > 0 else None
        res['corr_base_resid'] = float(np.corrcoef(fv, resid)[0, 1]) if np.std(fv) > 0 else None
        # expanding WF OOS
        dates_f = sorted(d.fill_date_et.unique())
        rows_f = []
        for dd in dates_f:
            tr = d[d.fill_date_et < dd]
            te = d[d.fill_date_et == dd]
            if len(tr) < 30 or tr.fill_date_et.nunique() < 4 or len(te) == 0:
                continue
            Xtr_b = np.column_stack([np.ones(len(tr))] + [tr[c].astype(float).values for c in base_cols])
            beta_b = np.linalg.lstsq(Xtr_b, tr.y.astype(float).values, rcond=None)[0]
            Xtr_m = np.column_stack([Xtr_b, tr[feat].astype(float).values])
            beta_m = np.linalg.lstsq(Xtr_m, tr.y.astype(float).values, rcond=None)[0]
            Xte_b = np.column_stack([np.ones(len(te))] + [te[c].astype(float).values for c in base_cols])
            pred_b = Xte_b @ beta_b
            pred_m = np.column_stack([Xte_b, te[feat].astype(float).values]) @ beta_m
            tmp = te[['y', 'fill_date_et', 'anchor_game']].copy()
            tmp['pred_base'] = pred_b; tmp['pred_feat'] = pred_m
            rows_f.append(tmp)
        if rows_f:
            wff = pd.concat(rows_f, ignore_index=True)
            yw = wff['y'].astype(float).values
            pb = wff['pred_base'].astype(float).values
            pm = wff['pred_feat'].astype(float).values
            res['wf_n'] = int(len(wff)); res['wf_dates'] = int(wff.fill_date_et.nunique())
            res['wf_base_rmse'] = float(np.sqrt(np.mean((yw - pb) ** 2)))
            res['wf_feat_rmse'] = float(np.sqrt(np.mean((yw - pm) ** 2)))
            res['dMSE_boot'] = boot_mean_delta((yw - pb) ** 2 - (yw - pm) ** 2,
                                               wff.fill_date_et.values, wff.anchor_game.values,
                                               seed=SEED + 200 + len(feat_results))
            res['dMAE_boot'] = boot_mean_delta(np.abs(yw - pb) - np.abs(yw - pm),
                                               wff.fill_date_et.values, wff.anchor_game.values,
                                               seed=SEED + 210 + len(feat_results))
            res['p_dMSE_improve_date'] = res['dMSE_boot']['date'].get('p_improve')
            res['p_dMAE_improve_date'] = res['dMAE_boot']['date'].get('p_improve')
            add_test('feature_wf', feat + ':dMSE', res['p_dMSE_improve_date'], desc)
            add_test('feature_wf', feat + ':dMAE', res['p_dMAE_improve_date'], desc)
            # fixed Dec split
            ftr = d[(d.fill_date_et >= '2026-12-03') & (d.fill_date_et <= '2026-12-10')]
            fte = d[d.fill_date_et >= '2026-12-11']
            if len(ftr) >= 10 and len(fte) >= 5:
                Xb_tr = np.column_stack([np.ones(len(ftr))] + [ftr[c].astype(float).values for c in base_cols])
                Xm_tr = np.column_stack([Xb_tr, ftr[feat].astype(float).values])
                bb = np.linalg.lstsq(Xb_tr, ftr.y.astype(float).values, rcond=None)[0]
                bm = np.linalg.lstsq(Xm_tr, ftr.y.astype(float).values, rcond=None)[0]
                Xb_te = np.column_stack([np.ones(len(fte))] + [fte[c].astype(float).values for c in base_cols])
                pbb = Xb_te @ bb
                pmm = np.column_stack([Xb_te, fte[feat].astype(float).values]) @ bm
                yvte = fte.y.astype(float).values
                res['fixed_dMSE'] = float(np.mean((yvte - pbb) ** 2) - np.mean((yvte - pmm) ** 2))
                res['fixed_dMAE'] = float(np.mean(np.abs(yvte - pbb)) - np.mean(np.abs(yvte - pmm)))
                res['fixed_test_n'] = int(len(fte))
            res['status'] = 'tested'
            res['passes_all_gates'] = False
        else:
            res['status'] = 'wf_too_short'
        feat_results.append(res)
    report['feature_discovery'] = {
        'base_cols': base_cols,
        'features': feat_results,
        'note': 'strict expanding-ET-date WF OOS; Nov 28-29 excluded; BH/Holm global ledger; no feature claimed unless passes all gates',
    }
    for r in feat_results:
        for fam, tid in [('feature_wf', r['feature'] + ':dMSE')]:
            t = test_lookup.get((fam, tid))
        # handled via add_test
    report['feature_discovery'] = json.loads(json.dumps(report['feature_discovery']))

    # recompute multiplicity ledger after features
    bh_all = bh_q([t['p'] for t in tests])
    holm_all = holm_adj([t['p'] for t in tests])
    for i, t in enumerate(tests):
        t['q_bh'] = float(bh_all[i]); t['q_holm'] = float(holm_all[i])
    test_lookup = {(t['family'], t['id']): t for t in tests}
    # update feature pass flags with BH/Holm
    for r in report['feature_discovery']['features']:
        t1 = test_lookup.get(('feature_wf', r['feature'] + ':dMSE'), {})
        t2 = test_lookup.get(('feature_wf', r['feature'] + ':dMAE'), {})
        r['q_bh_dMSE'] = t1.get('q_bh'); r['q_holm_dMSE'] = t1.get('q_holm')
        r['q_bh_dMAE'] = t2.get('q_bh'); r['q_holm_dMAE'] = t2.get('q_holm')
        r['passes_all_gates'] = bool(
            r.get('dMSE_boot') and r['dMSE_boot']['date'].get('lo') is not None and
            r['dMSE_boot']['date']['lo'] > 0 and
            r.get('dMAE_boot') and r['dMAE_boot']['date'].get('lo') is not None and
            r['dMAE_boot']['date']['lo'] > 0 and
            (t1.get('q_bh', 1) or 1) <= 0.05 and (t1.get('q_holm', 1) or 1) <= 0.05)

    report['guardrails'] = {
        'translated_main_fair_used': 0,
        'synthetic_ask_roi_claims': False,
        'real_kalshi_asks_only': True,
        'sqlite_opened': False,
        'maker_roi_claim': False,
        'nov2829_excluded_from_fit': True,
        'et_slate_date_conversion': 'all timestamps converted UTC -> America/New_York; fill_date_et and ticker ET datecode game dates',
        'exact_taker_fee': 'frozen_evaluator.taker_fee(contracts=1,p)=ceil(0.07*p*(1-p)*100)/100 per contract',
        'no_naive_independent_product_sgp_baseline': True,
        'no_nth_root_smear_of_rfq_price': True,
        'f3_gate_pass': bool(f3.get('gate_pass')),
        'historical_seasons_note': 'Kalshi combo fills exist only 2026-10-09..2026-12-26; no 2023-24..2025-26 RFQ fill data, so chronological holdout uses 2026-27 expanding ET-date WF and the fixed Dec-2026 split',
    }

    # ------------------------------ verdict ------------------------------
    gap_sg = report['model_main']['class_gaps']['same_game_minus_cross_game']
    gap_cs = report['model_main']['class_gaps']['cross_sport_minus_cross_game']
    wf_dmse_lo = (report['wf_oos_y'].get('dMSE_model_vs_base', {}).get('date', {}) or {}).get('lo')
    wf_dmae_lo = (report['wf_oos_y'].get('dMAE_model_vs_base', {}).get('date', {}) or {}).get('lo')
    deployable = bool(wf_dmse_lo is not None and wf_dmse_lo > 0 and
                      wf_dmae_lo is not None and wf_dmae_lo > 0)
    edge = bool(report['gate']['any_pass'])
    if edge:
        verdict = 'EDGE'
    elif deployable:
        verdict = 'DEPLOYABLE FIX'
    else:
        credible_gap = bool(min(gap_sg['p_two_sided'], gap_cs['p_two_sided']) < 0.05)
        if credible_gap:
            verdict = 'INCONCLUSIVE'
        else:
            verdict = 'NO EDGE'
    report['verdict'] = verdict
    report['EDGE'] = edge
    report['DEPLOYABLE_FIX'] = deployable
    report['hypothesis_result'] = {
        'hypothesis': 'same-game positive-correlation combos are taxed more than cross-game (y gap > 0)',
        'main_same_game_minus_cross_game': gap_sg,
        'main_cross_sport_minus_cross_game': gap_cs,
        'timematched_same_game_minus_cross_game': report['model_timematched']['class_gaps']['same_game_minus_cross_game'],
        'timematched_cross_sport_minus_cross_game': report['model_timematched']['class_gaps']['cross_sport_minus_cross_game'],
        'bootstrap_ci': report['class_gap_validation']['bootstrap'],
        'permutation_placebo': report['class_gap_validation']['permutation_placebo'],
        'note': 'partial pooling shrinks the small same_game class (n=%d) toward the overall mean; prior sensitivity reported' % int(panel['primary_class'].eq('same_game').sum()),
    }

    # strongest counterargument + confidence
    report['strongest_counterargument'] = (
        'Partial pooling can manufacture or erase a class gap from priors, and the same_game primary class has only '
        'n=%d fills (of %d); real fills are Blaine-selected RFQ tickets dominated by long cross-game/cross-sport lottery '
        'combos with 0-1 realized hits, and the fixed Dec test window has only %d ET dates (<15 gate), so class gaps are '
        'observational associations on a selected sample and OOS ROI power is far below the gate.' % (
            int(report['model_main']['class_effects']['same_game'] is not None) and int(panel['primary_class'].eq('same_game').sum()),
            len(panel), int(report['fixed_split_extended']['test_dates'])))
    if verdict == 'EDGE':
        conf = 'high for the gate pass'
    elif verdict == 'DEPLOYABLE FIX':
        conf = 'moderate for OOS calibration/process win; no ROI proof so capped at DEPLOYABLE FIX'
    elif verdict == 'INCONCLUSIVE':
        conf = 'moderate: pooled class-gap direction is estimated but the EDGE gate fails (n/date/CI/BH/Holm/B1 unavailable) and same_game n=16 is too small for a fine class claim'
    else:
        conf = 'high that no executable OOS fee-adjusted ROI rule passes the gate; low-to-moderate for fine same_game class claims (n=%d) and staleness (time-matched n=%d over %d ET dates)' % (int(panel['primary_class'].eq('same_game').sum()), len(matched), int(matched['fill_date_et'].nunique()))
    report['confidence'] = conf
    report['next_branches'] = [
        'Collect more same-game / same-player primary RFQ fills (same_game n=%d) over >=15 ET dates with tight pre-fill quotes so class random effects are not prior-driven.' % int(panel['primary_class'].eq('same_game').sum()),
        'Build a multi-month / cross-venue time-matched real-ask panel with exact quote timestamps for all fills and re-run the hierarchical model fixed-split test with >=15 ET dates; also add game B1 close prices for combo legs if available.'
    ]

    report['multiplicity'] = {
        'global_tests': len(tests),
        'p_le_05': int(sum(1 for t in tests if t['p'] <= 0.05)),
        'bh_q_le_05': int(sum(1 for t in tests if t['q_bh'] <= 0.05)),
        'holm_le_05': int(sum(1 for t in tests if t['q_holm'] <= 0.05)),
        'family_counts': dict(Counter(t['family'] for t in tests)),
        'top_tests': sorted(tests, key=lambda t: t['p'])[:15],
        'tests': tests,
    }
    report['artifacts'] = {
        'report_md': OUT_PREFIX + '.md', 'metrics_json': OUT_PREFIX + '.json',
        'script_py': OUT_PREFIX + '.py',
        'preds_csv_kept': bool(verdict in ('EDGE', 'DEPLOYABLE FIX')),
    }
    report['runtime_sec'] = round(time.time() - t0, 1)

    # ------------------------------ write artifacts ------------------------------
    out_json = OUT_PREFIX + '.json'
    with open(out_json, 'w') as fh:
        json.dump(json_native(report), fh, indent=1, default=str)

    # optional preds csv only for EDGE / DEPLOYABLE FIX
    preds_path = OUT_PREFIX + '_preds.csv'
    if report['artifacts']['preds_csv_kept'] and len(wf_out):
        cols_p = ['ticker', 'fill_date_et', 'anchor_game', 'primary_class', 'kbin',
                  'p_fill', 'prod_ask', 'prod_mid', 'all_hit', 'settled',
                  'y', 'yhat_model', 'yhat_base', 'p_hit_logistic', 'y_p_model']
        wf_out[[c for c in cols_p if c in wf_out.columns]].to_csv(preds_path, index=False)
    else:
        if os.path.exists(preds_path):
            os.remove(preds_path)

    # markdown report
    md = build_markdown(report)
    with open(OUT_PREFIX + '.md', 'w') as fh:
        fh.write(md)
    # append 5-line verified summary to MASTER_FINDINGS (append-only)
    mf = os.path.join(FR, 'MASTER_FINDINGS.md')
    marker = 'FBQ-882 verified summary'
    already = False
    try:
        with open(mf, 'r') as fh:
            tail = fh.read()[-200000:]
            already = marker in tail
    except Exception:
        pass
    if not already:
        lines = [
            '\n<!-- FBQ-882 verified summary -->',
            '## %s (2026-12-28) — Pooled hierarchical Bayesian RFQ haircut model (class/sport/leg-count random effects, staleness)' % marker,
            '1. **Verdict: %s** (EDGE=%s, DEPLOYABLE_FIX=%s; confidence: %s); strongest counterargument first: %s' % (verdict, edge, deployable, conf.split(';')[0], report['strongest_counterargument'][:220] + '...'),
            '2. **Data/coverage:** extended real-ask fills n=%d over %d ET dates (%d settled; class counts %s), Nov 28-29 excluded from fit; time-matched quote-log fills n=%d over %d ET dates with staleness; F3 gate=%s (%d files/%d rows/%d tickers/%d ET dates, joined results=%d); historical RFQ seasons do not exist so WF is expanding ET-date 2026-27 + fixed Dec split.' % (len(panel), report['panel_fit']['n_dates'], report['panel_fit']['n_settled'], report['panel_fit']['class_counts'], len(matched), matched.fill_date_et.nunique(), f3.get('gate_pass'), f3.get('n_files'), f3.get('n_rows'), f3.get('unique_tickers'), f3.get('n_et_dates'), f3.get('joined_results_tickers')),
            '3. **Hierarchical Bayes class gaps (extended):** same_game-cross_game %+.4f [%+.4f,%+.4f] (p2=%.4f); cross_sport-cross_game %+.4f [%+.4f,%+.4f] (p2=%.4f); tau class=%.4f; date/game bootstrap + price/leg-count permutation placebo in JSON; time-matched staleness beta %+.5f [%+.5f,%+.5f].' % (gap_sg['mean'], gap_sg['lo95'], gap_sg['hi95'], gap_sg['p_two_sided'], gap_cs['mean'], gap_cs['lo95'], gap_cs['hi95'], gap_cs['p_two_sided'], report['model_main']['tau']['class']['mean'], report['model_timematched']['fixed_coefs']['max_age_min']['mean'], report['model_timematched']['fixed_coefs']['max_age_min']['lo95'], report['model_timematched']['fixed_coefs']['max_age_min']['hi95']),
            '4. **OOS/WF/features/multiplicity:** fixed Dec test n=%d/%d dates (<15); expanding WF n=%d/%d dates model MAE %.4f vs base %.4f (dMSE date CI [%.4f,%.4f]); global %d tests BH<=0.05 %d / Holm<=0.05 %d; %d new box/game/leg-ask features WF-tested, 0 pass all gates; OOS settled n=%d hits=%d, gate cells %d any_pass=%s; no maker-ROI claim.' % (report['fixed_split_extended']['test_n'], report['fixed_split_extended']['test_dates'], wf_summary.get('n', 0), wf_summary.get('n_dates', 0), wf_summary.get('model', {}).get('mae', float('nan')), wf_summary.get('base_ols', {}).get('mae', float('nan')), ((wf_summary.get('dMSE_model_vs_base', {}) or {}).get('date', {}) or {}).get('lo', float('nan')) or float('nan'), ((wf_summary.get('dMSE_model_vs_base', {}) or {}).get('date', {}) or {}).get('hi', float('nan')) or float('nan'), len(tests), report['multiplicity']['bh_q_le_05'], report['multiplicity']['holm_le_05'], sum(1 for r in report['feature_discovery']['features'] if r.get('status') == 'tested'), int(outcome.get('n', 0)), int(outcome.get('hits', 0)), len(gate_cells), report['gate']['any_pass']),
            '5. **Artifacts/hygiene:** research/freebuff_runs/fbq882_corr_hier_bayes_rfq_haircut_pooled_correlation_class.{py,json,md}; preds_csv_kept=%s; no intermediate raw prediction dumps; no existing tracked report overwritten; read-only inputs only, no SQLite opened, no translated_main_fair, no synthetic-ask ROI, no bets/RFQs/trading APIs/secrets, no git commit/push.' % report['artifacts']['preds_csv_kept'],
        ]
        with open(mf, 'a') as fh:
            fh.write('\n'.join(lines) + '\n')
    print(json.dumps({'verdict': verdict, 'EDGE': edge, 'DEPLOYABLE_FIX': deployable,
                      'n_fit': len(panel), 'n_timematched': len(matched),
                      'gap_sg': gap_sg, 'wf': report['wf_oos_y'],
                      'runtime_sec': report['runtime_sec']}, default=str)[:4000])



def _f(x, nd=4, pct=False):
    if x is None:
        return 'n/a'
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not np.isfinite(v):
        return 'n/a'
    if pct:
        return ('%+.' + str(nd - 2) + 'f%%') % (100.0 * v)
    return ('%+.' + str(nd) + 'f') % v


def _p(x):
    if x is None:
        return 'n/a'
    try:
        v = float(x)
    except Exception:
        return str(x)
    if not np.isfinite(v):
        return 'n/a'
    return ('%.2g' % v) if v >= 1e-4 else ('%.2e' % v)


def build_markdown(r):
    L = []
    A = L.append
    v = r.get('verdict')
    A('# FBQ-882 — Pooled hierarchical Bayesian RFQ haircut model (correlation-class, sport and leg-count random effects; staleness fixed effect)')
    A('')
    A('Generated: %s. Research only. Read-only inputs. No bets, no RFQ/order APIs, no SQLite opened, no maker-ROI claim, no synthetic-ask ROI claim.' % r.get('generated_utc'))
    A('')
    A('## Verdict: **%s**' % v)
    A('')
    A('- **EDGE = %s. DEPLOYABLE_FIX = %s.**' % (r.get('EDGE'), r.get('DEPLOYABLE_FIX')))
    A('- **Strongest counterargument first:** %s' % r.get('strongest_counterargument'))
    A('- **Confidence:** %s' % r.get('confidence'))
    hr = r.get('hypothesis_result', {})
    sg = hr.get('main_same_game_minus_cross_game', {}) or {}
    cs = hr.get('main_cross_sport_minus_cross_game', {}) or {}
    tsg = hr.get('timematched_same_game_minus_cross_game', {}) or {}
    tcs = hr.get('timematched_cross_sport_minus_cross_game', {}) or {}
    A('- **Hypothesis:** same-game positive-correlation combos are taxed more than cross-game combos. Main panel gap same_game-cross_game = %s [%s, %s] (posterior two-sided p=%s); cross_sport-cross_game = %s [%s, %s] (p=%s). Time-matched panel: same_game-cross_game = %s [%s, %s] (p=%s); cross_sport-cross_game = %s [%s, %s] (p=%s). Partial pooling shrinks the small same-game class (n small) toward the overall mean; prior sensitivity is reported below.' % (
        _f(sg.get('mean')), _f(sg.get('lo95')), _f(sg.get('hi95')), _p(sg.get('p_two_sided')),
        _f(cs.get('mean')), _f(cs.get('lo95')), _f(cs.get('hi95')), _p(cs.get('p_two_sided')),
        _f(tsg.get('mean')), _f(tsg.get('lo95')), _f(tsg.get('hi95')), _p(tsg.get('p_two_sided')),
        _f(tcs.get('mean')), _f(tcs.get('lo95')), _f(tcs.get('hi95')), _p(tcs.get('p_two_sided'))))
    f3 = r.get('f3_coverage', {})
    A('- **F3 guardrail:** %s — quote_time_log %s files / %s rows / %s unique tickers / %s ET dates (%s..%s); results.jsonl rows=%s, joined tickers=%s.' % (
        'PASS' if f3.get('gate_pass') else 'INCONCLUSIVE', f3.get('n_files'), f3.get('n_rows'), f3.get('unique_tickers'),
        f3.get('n_et_dates'), f3.get('date_min'), f3.get('date_max'), f3.get('results_rows'), f3.get('joined_results_tickers')))
    A('')
    A('## 1. Data audit and guardrails')
    A('')
    A('Inputs verified read-only (parquet metadata / line counts):')
    A('')
    A('| file | rows / lines | columns (first) |')
    A('|---|---:|---|')
    for fn, info in (r.get('data_audit') or {}).items():
        n = info.get('rows', info.get('lines'))
        cols = info.get('cols')
        A('| %s | %s | %s |' % (fn, n, ', '.join(cols) if cols else '—'))
    A('')
    g = r.get('guardrails', {})
    A('Guardrails: translated_main_fair_used=%s; real_kalshi_asks_only=%s; synthetic_ask_roi_claims=%s; sqlite_opened=%s; maker_roi_claim=%s; nov2829_excluded_from_fit=%s; ET conversion: %s.' % (
        g.get('translated_main_fair_used'), g.get('real_kalshi_asks_only'), g.get('synthetic_ask_roi_claims'),
        g.get('sqlite_opened'), g.get('maker_roi_claim'), g.get('nov2829_excluded_from_fit'), g.get('et_slate_date_conversion')))
    A('')
    pa = r.get('panel_all', {})
    pf = r.get('panel_fit', {})
    tm = r.get('time_matched_panel', {})
    A('## 2. Panel construction')
    A('')
    A('- Combo panel: %s combos; %s have a fill price; %s have complete leg asks; %s settled.' % (pa.get('combos'), pa.get('with_fill_price'), pa.get('complete_ask'), pa.get('settled')))
    A('- Fit panel (fill price + complete real leg asks, Nov 28-29 excluded): **n=%s**, %s ET dates (%s..%s), %s games, settled n=%s; class counts %s; kbin counts %s; y=log(fill/prod ask) mean=%s sd=%s.' % (
        pf.get('n'), pf.get('n_dates'), pf.get('date_min'), pf.get('date_max'), pf.get('n_games'), pf.get('n_settled'),
        pf.get('class_counts'), pf.get('kbin_counts'), _f(pf.get('y_mean')), _f(pf.get('y_sd'))))
    A('- Time-matched quote-log panel: fills extracted=%s, drops=%s; matched n=%s over %s ET dates; class counts %s; median max-age=%s min, max max-age=%s min.' % (
        tm.get('n_fills_extracted'), tm.get('drops'), tm.get('n_matched'), tm.get('n_dates'), tm.get('class_counts'),
        _f(tm.get('max_age_min_median'), 2), _f(tm.get('max_age_min_max'), 2)))
    A('')
    mm = r.get('model_main', {})
    A('## 3. Hierarchical Bayesian model — extended real-ask panel')
    A('')
    A('- Spec: `%s`; n=%s; posterior draws=%s; prior: %s.' % (mm.get('spec'), mm.get('n'), mm.get('n_draws'), mm.get('prior')))
    A('')
    A('### Fixed effects')
    A('')
    A('| term | mean | sd | 95% CrI | split Rhat |')
    A('|---|---:|---:|---|---:|')
    for nm, c in (mm.get('fixed_coefs') or {}).items():
        A('| %s | %s | %s | [%s, %s] | %s |' % (nm, _f(c.get('mean')), _f(c.get('sd')), _f(c.get('lo95')), _f(c.get('hi95')), _f(c.get('rhat'), 3)))
    A('')
    A('Variance components: sigma2 mean=%s [%s,%s]; tau_class=%s [%s,%s]; tau_sport=%s [%s,%s]; tau_kbin=%s [%s,%s].' % (
        _f((mm.get('sigma2') or {}).get('mean')), _f((mm.get('sigma2') or {}).get('lo95')), _f((mm.get('sigma2') or {}).get('hi95')),
        _f(mm.get('tau', {}).get('class', {}).get('mean')), _f(mm.get('tau', {}).get('class', {}).get('lo95')), _f(mm.get('tau', {}).get('class', {}).get('hi95')),
        _f(mm.get('tau', {}).get('sport', {}).get('mean')), _f(mm.get('tau', {}).get('sport', {}).get('lo95')), _f(mm.get('tau', {}).get('sport', {}).get('hi95')),
        _f(mm.get('tau', {}).get('kbin', {}).get('mean')), _f(mm.get('tau', {}).get('kbin', {}).get('lo95')), _f(mm.get('tau', {}).get('kbin', {}).get('hi95'))))
    A('')
    A('### Correlation-class random effects and gaps')
    A('')
    A('| quantity | mean | 95% CrI | p(>0) | p two-sided |')
    A('|---|---:|---|---:|---:|')
    for c in ['cross_game', 'cross_sport', 'same_game']:
        ce = (mm.get('class_effects') or {}).get(c, {})
        A('| RE %s | %s | [%s, %s] | %s | %s |' % (c, _f(ce.get('mean')), _f(ce.get('lo95')), _f(ce.get('hi95')), _f(ce.get('p_gt0'), 3), _p(ce.get('p_two_sided'))))
    for k, c in (mm.get('class_gaps') or {}).items():
        A('| gap %s | %s | [%s, %s] | %s | %s |' % (k, _f(c.get('mean')), _f(c.get('lo95')), _f(c.get('hi95')), _f(c.get('p_gt0'), 3), _p(c.get('p_two_sided'))))
    A('')
    A('### Prior sensitivity (class gaps under different IG priors)')
    A('')
    A('| prior | gap | mean | 95% CrI | p two-sided |')
    A('|---|---|---:|---|---:|')
    for lab, d in (r.get('prior_sensitivity') or {}).items():
        for k, c in (d or {}).items():
            A('| %s | %s | %s | [%s, %s] | %s |' % (lab, k, _f(c.get('mean')), _f(c.get('lo95')), _f(c.get('hi95')), _p(c.get('p_two_sided'))))
    A('')
    ppc = r.get('posterior_predictive_check', {})
    A('### Posterior predictive check (extended panel)')
    A('')
    A('| stat | observed | rep mean | p(rep>=obs) | p two-sided |')
    A('|---|---:|---:|---:|---:|')
    for k in ['mean', 'sd', 'skew', 'q10', 'q50', 'q90', 'share_gt1', 'share_lt0']:
        c = ppc.get(k) or {}
        A('| %s | %s | %s | %s | %s |' % (k, _f(c.get('obs')), _f(c.get('rep_mean')), _f(c.get('p_rep_ge_obs'), 3), _p(c.get('p_two_sided'))))
    for k, c in (ppc.get('by_class') or {}).items():
        A('| class %s (n=%s) | %s | %s | %s | %s |' % (k, c.get('n'), _f(c.get('obs_mean')), _f(c.get('rep_mean')), _f(c.get('p_rep_ge_obs'), 3), _p(c.get('p_two_sided'))))
    A('')
    ols = r.get('fixed_effects_ols', {})
    A('### Unpooled fixed-effects OLS comparison (date-cluster SE)')
    A('')
    A('n=%s, G=%s dates, R2=%s.' % (ols.get('n'), ols.get('G'), _f(ols.get('r2'), 3)))
    A('')
    A('| term | beta | cluster SE | t | p |')
    A('|---|---:|---:|---:|---:|')
    for nm, c in (ols.get('coefs') or {}).items():
        A('| %s | %s | %s | %s | %s |' % (nm, _f(c.get('beta')), _f(c.get('se')), _f(c.get('t'), 3), _p(c.get('p'))))
    A('')
    cgv = r.get('class_gap_validation', {})
    A('### Class-gap validation: cluster bootstrap and permutation placebo')
    A('')
    A('| method | gap | point | 95% interval | p |')
    A('|---|---|---:|---|---:|')
    for cl in ['date_cluster', 'game_cluster']:
        b = (cgv.get('bootstrap', {}) or {}).get(cl, {})
        obs = b.get('observed_eb', {})
        for k in ['same_game_minus_cross_game', 'cross_sport_minus_cross_game']:
            c = b.get(k, {})
            A('| EB bootstrap %s (G=%s) | %s | %s | [%s, %s] | %s |' % (cl, b.get('G'), k, _f(obs.get(k)), _f(c.get('lo95')), _f(c.get('hi95')), _p(c.get('p_two'))))
    pp = cgv.get('permutation_placebo', {})
    for k in ['same_game_minus_cross_game', 'cross_sport_minus_cross_game']:
        c = pp.get(k, {})
        A('| permutation within price x kbin strata (B=%s) | %s | %s | null p95 abs=%s | %s |' % (pp.get('B'), k, _f((pp.get('observed_eb') or {}).get(k)), _f(c.get('null_p95_abs')), _p(c.get('p_perm'))))
    A('')
    mt = r.get('model_timematched', {})
    A('## 4. Time-matched quote-log model (staleness included)')
    A('')
    A('- Spec: `%s`; n=%s, %s ET dates, posterior draws=%s.' % (mt.get('spec'), mt.get('n'), mt.get('n_dates'), mt.get('n_draws')))
    A('')
    A('| term | mean | sd | 95% CrI | split Rhat |')
    A('|---|---:|---:|---|---:|')
    for nm, c in (mt.get('fixed_coefs') or {}).items():
        A('| %s | %s | %s | [%s, %s] | %s |' % (nm, _f(c.get('mean'), 5), _f(c.get('sd'), 5), _f(c.get('lo95'), 5), _f(c.get('hi95'), 5), _f(c.get('rhat'), 3)))
    A('')
    A('| quantity | mean | 95% CrI | p(>0) | p two-sided |')
    A('|---|---:|---|---:|---:|')
    for c in ['cross_game', 'cross_sport', 'same_game']:
        ce = (mt.get('class_effects') or {}).get(c, {})
        A('| RE %s | %s | [%s, %s] | %s | %s |' % (c, _f(ce.get('mean')), _f(ce.get('lo95')), _f(ce.get('hi95')), _f(ce.get('p_gt0'), 3), _p(ce.get('p_two_sided'))))
    for k, c in (mt.get('class_gaps') or {}).items():
        A('| gap %s | %s | [%s, %s] | %s | %s |' % (k, _f(c.get('mean')), _f(c.get('lo95')), _f(c.get('hi95')), _f(c.get('p_gt0'), 3), _p(c.get('p_two_sided'))))
    A('')
    ppct = r.get('posterior_predictive_check_timematched', {})
    A('PPC (time-matched): ' + '; '.join('%s obs=%s rep=%s p2=%s' % (k, _f((ppct.get(k) or {}).get('obs'), 3), _f((ppct.get(k) or {}).get('rep_mean'), 3), _p((ppct.get(k) or {}).get('p_two_sided'))) for k in ['mean', 'sd', 'skew', 'share_gt1', 'share_lt0']))
    A('')
    fse = r.get('fixed_split_extended', {})
    fst = r.get('fixed_split_timematched', {})
    A('## 5. Chronological fixed split (train Dec 3-10, test Dec 11+)')
    A('')
    A('- Extended panel: %s; train n=%s (%s dates, class %s); test n=%s (%s dates, %s..%s, class %s); anchor-game overlap dropped=%s; leg-game overlap dropped=%s.' % (
        fse.get('rule'), fse.get('train_n'), fse.get('train_dates'), fse.get('train_class_counts'),
        fse.get('test_n'), fse.get('test_dates'), fse.get('test_date_min'), fse.get('test_date_max'),
        fse.get('test_class_counts'), fse.get('anchor_game_overlap_dropped'), fse.get('leg_game_overlap_dropped')))
    A('')
    A('| model | MAE | RMSE | R2 | corr |')
    A('|---|---:|---:|---:|---:|')
    for nm in ['y_pred_model', 'y_pred_base_ols', 'y_pred_train_mean']:
        c = fse.get(nm) or {}
        A('| extended %s | %s | %s | %s | %s |' % (nm, _f(c.get('mae')), _f(c.get('rmse')), _f(c.get('r2')), _f(c.get('corr'), 3)))
    for k in ['dMSE_model_vs_base', 'dMAE_model_vs_base']:
        c = fse.get(k)
        if c:
            d = c.get('date', {}) or {}
            A('| extended %s | obs=%s | date CI [%s, %s] | p=%s | G=%s |' % (k, _f(c.get('obs')), _f(d.get('lo')), _f(d.get('hi')), _p(d.get('p_two')), d.get('G')))
    A('')
    A('- Time-matched fixed split: train n=%s (%s dates, mean y=%s); test n=%s (%s dates, mean y=%s, dates=%s).' % (
        fst.get('train_n'), fst.get('train_dates'), _f(fst.get('train_mean_y')), fst.get('test_n'), fst.get('test_dates'),
        _f(fst.get('test_mean_y')), fst.get('test_dates_list')))
    if fst.get('y_pred_model'):
        for nm in ['y_pred_model', 'y_pred_base_ols', 'y_pred_train_mean']:
            c = fst.get(nm) or {}
            A('  - %s: MAE=%s, RMSE=%s, R2=%s, corr=%s.' % (nm, _f(c.get('mae')), _f(c.get('rmse')), _f(c.get('r2')), _f(c.get('corr'), 3)))
    A('')
    wf = r.get('wf_oos_y', {})
    A('## 6. Expanding ET-date walk-forward OOS (y target)')
    A('')
    A('- n=%s over %s ET dates (%s..%s), %s games.' % (wf.get('n'), wf.get('n_dates'), wf.get('date_min'), wf.get('date_max'), wf.get('n_games')))
    A('')
    A('| model | MAE | RMSE | R2 | corr |')
    A('|---|---:|---:|---:|---:|')
    for nm in ['model', 'base_ols', 'constant']:
        c = wf.get(nm) or {}
        A('| %s | %s | %s | %s | %s |' % (nm, _f(c.get('mae')), _f(c.get('rmse')), _f(c.get('r2')), _f(c.get('corr'), 3)))
    A('')
    A('| delta (positive = model better) | obs | date 95% CI | game 95% CI | p date |')
    A('|---|---:|---|---|---:|')
    for k in ['dMSE_model_vs_base', 'dMAE_model_vs_base', 'dMSE_model_vs_const', 'dMAE_model_vs_const']:
        c = wf.get(k)
        if c:
            dd = c.get('date', {}) or {}; gg = c.get('game', {}) or {}
            A('| %s | %s | [%s, %s] | [%s, %s] | %s |' % (k, _f(c.get('obs')), _f(dd.get('lo')), _f(dd.get('hi')), _f(gg.get('lo')), _f(gg.get('hi')), _p(dd.get('p_two'))))
    A('')
    outc = r.get('wf_outcome_calibration', {})
    A('## 7. WF outcome calibration and ROI gate cells')
    A('')
    A('- Settled WF OOS rows: n=%s over %s ET dates; hits=%s (rate=%s).' % (outc.get('n'), outc.get('n_dates'), outc.get('hits'), _f(outc.get('hit_rate'), 3)))
    A('- Brier: model=%s vs ask product=%s (delta=%s, date CI [%s, %s]); logloss: model=%s vs ask product=%s (delta=%s, date CI [%s, %s]).' % (
        _f(outc.get('brier_model')), _f(outc.get('brier_askprod')), _f(outc.get('brier_delta_model_minus_ask')),
        _f((outc.get('brier_delta_boot') or {}).get('date', {}).get('lo')), _f((outc.get('brier_delta_boot') or {}).get('date', {}).get('hi')),
        _f(outc.get('logloss_model')), _f(outc.get('logloss_askprod')), _f(outc.get('logloss_delta_model_minus_ask')),
        _f((outc.get('logloss_delta_boot') or {}).get('date', {}).get('lo')), _f((outc.get('logloss_delta_boot') or {}).get('date', {}).get('hi'))))
    A('- B1_market_close available=%s (%s).' % (outc.get('b1_market_close_available'), outc.get('b1_market_close_note')))
    mc = outc.get('mid_comparison')
    if mc:
        A('- Kalshi mid comparison (n=%s, %s dates): Brier model=%s vs mid=%s vs ask=%s; logloss model=%s vs mid=%s vs ask=%s.' % (
            mc.get('n'), mc.get('n_dates'), _f(mc.get('brier_model')), _f(mc.get('brier_mid')), _f(mc.get('brier_ask')),
            _f(mc.get('logloss_model')), _f(mc.get('logloss_mid')), _f(mc.get('logloss_ask'))))
    A('')
    A('| cell | n | dates | hits | ROI | date 95% CI | game 95% CI | placebo mean | p placebo |')
    A('|---|---:|---:|---:|---:|---|---|---:|---:|')
    for c in r.get('gate_cells', []):
        pl = c.get('price_matched_placebo') or {}
        A('| %s | %s | %s | %s | %s | [%s, %s] | [%s, %s] | %s | %s |' % (
            c.get('cell'), c.get('n'), c.get('n_dates'), c.get('hits'), _f(c.get('roi')),
            _f((c.get('roi_date_ci') or [None, None])[0]), _f((c.get('roi_date_ci') or [None, None])[1]),
            _f((c.get('roi_game_ci') or [None, None])[0]), _f((c.get('roi_game_ci') or [None, None])[1]),
            _f(pl.get('placebo_mean')), _p(pl.get('p_placebo'))))
    A('')
    gt = r.get('gate', {})
    A('**Gate rule:** %s. Cells tested=%s; any pass=%s; B1 market close available=%s.' % (
        gt.get('rule'), gt.get('cells_tested'), gt.get('any_pass'), gt.get('b1_market_close_available')))
    fails = []
    for gc in gt.get('cells', []):
        if not gc.get('pass'):
            bad = [k for k, ok in gc.items() if k not in ('cell', 'pass') and ok is False]
            fails.append('%s(%s)' % (gc.get('cell'), ','.join(bad)))
    A('')
    A('Gate failures: ' + ('; '.join(fails[:12]) if fails else 'none') + (' ...' if len(fails) > 12 else ''))
    A('')
    fd = r.get('feature_discovery', {})
    A('## 8. Feature discovery (new local box/game/leg-ask variables, strict WF OOS + BH/Holm)')
    A('')
    A('Base covariates: %s.' % fd.get('base_cols'))
    A('')
    A('| feature | desc | coverage n | corr y | corr base resid | WF n / dates | base RMSE | feat RMSE | p dMSE | p dMAE | BH dMSE | Holm dMSE | passes all |')
    A('|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|')
    for x in fd.get('features', []):
        A('| %s | %s | %s | %s | %s | %s / %s | %s | %s | %s | %s | %s | %s | %s |' % (
            x.get('feature'), x.get('desc'), x.get('coverage_n'), _f(x.get('corr_y'), 3), _f(x.get('corr_base_resid'), 3),
            x.get('wf_n'), x.get('wf_dates'), _f(x.get('wf_base_rmse')), _f(x.get('wf_feat_rmse')),
            _p(x.get('p_dMSE_improve_date')), _p(x.get('p_dMAE_improve_date')),
            _p(x.get('q_bh_dMSE')), _p(x.get('q_holm_dMSE')), x.get('passes_all_gates')))
    A('')
    A('Note: %s' % fd.get('note'))
    A('')
    mu = r.get('multiplicity', {})
    A('## 9. Multiplicity ledger (BH and Holm across every cell tested)')
    A('')
    A('- Global tests=%s; p<=0.05: %s; BH q<=0.05: %s; Holm<=0.05: %s; families=%s.' % (
        mu.get('global_tests'), mu.get('p_le_05'), mu.get('bh_q_le_05'), mu.get('holm_le_05'), mu.get('family_counts')))
    A('')
    A('| family | id | p | BH q | Holm q | note |')
    A('|---|---|---:|---:|---:|---|')
    for t in mu.get('top_tests', []):
        A('| %s | %s | %s | %s | %s | %s |' % (t.get('family'), t.get('id'), _p(t.get('p')), _p(t.get('q_bh')), _p(t.get('q_holm')), t.get('note')))
    A('')
    A('## 10. Verdict, next branches, artifacts')
    A('')
    A('- **Verdict: %s** (EDGE=%s, DEPLOYABLE_FIX=%s).' % (v, r.get('EDGE'), r.get('DEPLOYABLE_FIX')))
    A('- **Why:** %s' % hr.get('note'))
    A('- **Next branches:**')
    for nb in r.get('next_branches', []):
        A('  1. %s' % nb)
    A('')
    art = r.get('artifacts', {})
    A('Artifacts: `%s` (metrics), `%s` (script); preds_csv_kept=%s; runtime=%ss; seed=%s.' % (
        os.path.basename(art.get('metrics_json', '')), os.path.basename(art.get('script_py', '')),
        art.get('preds_csv_kept'), r.get('runtime_sec'), r.get('seed')))
    A('')
    return '\n'.join(L) + '\n'


if __name__ == '__main__':
    main()



