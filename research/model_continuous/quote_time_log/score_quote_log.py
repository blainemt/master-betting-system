#!/usr/bin/env python3
"""Score model p vs Kalshi ask (and mid) from the quote-time log. Paper only. Public Kalshi GET for settlement only.

Pre-declared protocol (do not change after seeing results):
  * Quote selected per (ticker, side): the snapshot with minutes_to_tip in [MIN_MTT, MAX_MTT] closest to TARGET (default 30 min
    before tip; ties -> the later snapshot). Rows with pregame False or minutes_to_tip <= 0 are never scored.
  * Excluded: model_p missing, saturated (raw >= .999 or <= .001), invalid ask (not in (0,1)), model observed after the quote
    (model_age_min < 0), void / scalar / unsettled markets (counted, never scored).
  * Brier and log loss per row for model and for ask (side ask as the market probability); also mid when valid.
    diff = model - benchmark, negative = model better. Game-clustered percentile bootstrap, B=2000, seed 20261203;
    cluster = game_key = sport|event_ticker.split('-')[1].
  * n_ask == 0 -> NON-EVIDENCE. n_days < 14 Pacific game dates -> TOO SHORT. Never claim BEATS/CERTIFIED from one slice.
Usage: python3 score_quote_log.py [--target-min 30] [--fetch-results] [--log-dir log] [--out score_out]
"""
from __future__ import annotations
import argparse, glob, json, math, sys, time, urllib.parse, urllib.request
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
B_DRAWS, SEED = 2000, 20261203
EPS = 1e-4
MIN_MTT, MAX_MTT = 5.0, 240.0
KALSHI = 'https://api.elections.kalshi.com/trade-api/v2'
UA = 'quote-time-log/1.0 (paper research; public GET only; no orders)'
MAIN_SPREAD_TOTAL_RANK = 1.0


def load_log(log_dir):
    fs = sorted(glob.glob(str(Path(log_dir) / 'snap_*.parquet')))
    if not fs: return pd.DataFrame()
    return pd.concat([pd.read_parquet(f).assign(_file=Path(f).name) for f in fs], ignore_index=True)


def select_quotes(df, target=30.0, lo=MIN_MTT, hi=MAX_MTT):
    d = df[(df.pregame == True) & (df.minutes_to_tip > 0)].copy()
    d = d[(d.minutes_to_tip >= lo) & (d.minutes_to_tip <= hi)]
    d['_dist'] = (d.minutes_to_tip - target).abs()
    d = d.sort_values(['ticker', 'side', '_dist', 'snapshot_ts_utc'], ascending=[True, True, True, False])
    return d.drop_duplicates(['ticker', 'side'], keep='first').drop(columns='_dist')


# ---------------------------------------------------------------- outcomes (public Kalshi GET)
def load_results(path):
    res = {}
    p = Path(path)
    if p.exists():
        for ln in p.read_text().splitlines():
            if ln.strip():
                r = json.loads(ln); res[r['ticker']] = r
    return res


def fetch_results(tickers, path, now_ts=None):
    res = load_results(path); need = [t for t in tickers if t not in res or res[t].get('status') not in ('finalized', 'settled')]
    out = open(path, 'a')
    for i in range(0, len(need), 40):
        chunk = need[i:i + 40]
        url = KALSHI + '/markets?' + urllib.parse.urlencode({'tickers': ','.join(chunk)})
        j = None
        for k in range(3):
            try:
                j = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=30)); break
            except Exception:
                time.sleep(2 ** k)
        time.sleep(0.25)
        for m in (j or {}).get('markets', []):
            r = dict(ticker=m['ticker'], status=m.get('status'), result=m.get('result'), settlement_value_dollars=m.get('settlement_value_dollars'),
                     fetched_at=pd.Timestamp.now('UTC').isoformat())
            res[m['ticker']] = r; out.write(json.dumps(r) + '\n')
    out.close()
    return res


def attach_outcomes(d, res):
    def y_of(t, side):
        r = res.get(t)
        if not r or r.get('status') not in ('finalized', 'settled'): return np.nan, 'unsettled'
        if r.get('result') in ('yes', 'no'): return float(r['result'] == side), 'graded'
        return np.nan, 'void_or_scalar'
    out = [y_of(t, s) for t, s in zip(d.ticker, d.side)]
    d = d.copy(); d['y'] = [o[0] for o in out]; d['outcome_state'] = [o[1] for o in out]
    return d


# ---------------------------------------------------------------- metrics
def _ll(p, y):
    p = np.clip(p, EPS, 1 - EPS); return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def row_losses(d):
    y = d.y.values; m = d.model_p.values; a = d.ask.values
    mid = d.mid.values if 'mid' in d else np.full(len(d), np.nan)
    return pd.DataFrame(dict(game=d.game_key.values, y=y, m=m, a=a,
                             bm=(m - y) ** 2, ba=(a - y) ** 2, lm=_ll(m, y), la=_ll(a, y),
                             gap=y - a, mg=m - y), index=d.index)


STATS = ['bm', 'ba', 'dB', 'lm', 'la', 'dL', 'hit_minus_ask', 'hit_minus_model']


def _vec(L):
    return np.column_stack([L.bm, L.ba, L.bm - L.ba, L.lm, L.la, L.lm - L.la, L.gap, -L.mg])


def boot(L, B=B_DRAWS, seed=SEED):
    """Game-clustered percentile bootstrap of the mean of each stat in STATS."""
    V = _vec(L); games, gi = np.unique(L.game.values, return_inverse=True); G = len(games)
    S = np.zeros((G, V.shape[1])); N = np.zeros(G)
    np.add.at(S, gi, V); np.add.at(N, gi, 1)
    pt = V.mean(0)
    rng = np.random.default_rng(seed); est = np.empty((B, V.shape[1]))
    for s in range(0, B, 250):
        e = min(B, s + 250); idx = rng.integers(0, G, size=(e - s, G))
        W = np.zeros((e - s, G))
        for r in range(e - s): W[r] = np.bincount(idx[r], minlength=G)
        est[s:e] = (W @ S) / (W @ N)[:, None]
    lo, hi = np.percentile(est, [2.5, 97.5], axis=0)
    return pt, lo, hi, G


def summarize(d, label, extra=None):
    """d: scorable rows (model_p, valid ask, y)."""
    n_ask = int(len(d))
    row = dict(group=label, n=n_ask, n_ask=n_ask)
    if n_ask == 0:
        row.update(flag='NON-EVIDENCE (n_ask=0)', n_games=0, n_days=0); return row
    L = row_losses(d); pt, lo, hi, G = boot(L)
    row.update(n_games=int(G), n_days=int(d.game_date_pt.nunique()))
    for k, p, l, h in zip(STATS, pt, lo, hi):
        row[k] = round(float(p), 5); row[k + '_lo'] = round(float(l), 5); row[k + '_hi'] = round(float(h), 5)
    fl = []
    if row['n_days'] < 14: fl.append('TOO SHORT (<14 Pacific dates)')
    if G < 30: fl.append('LOW n_games (<30)')
    row['flag'] = '; '.join(fl) or 'ok'
    # descriptive direction only; never a promotion claim
    row['model_better_both_ci_excl0'] = bool(row['dB_hi'] < 0 and row['dL_hi'] < 0)
    return row


def reliability(d):
    bins = np.array([0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0001])
    d = d.copy(); d['bk'] = pd.cut(d.ask, bins, right=False)
    rows = []
    for bk, g in d.groupby('bk', observed=True):
        if len(g) == 0: continue
        L = row_losses(g); pt, lo, hi, G = boot(L, B=B_DRAWS)
        i = STATS.index('hit_minus_ask'); j = STATS.index('hit_minus_model')
        rows.append(dict(ask_bucket=str(bk), n=len(g), n_games=G, n_days=g.game_date_pt.nunique(), mean_ask=round(g.ask.mean(), 4), mean_model=round(g.model_p.mean(), 4),
                         hit_rate=round(g.y.mean(), 4), hit_minus_ask=round(pt[i], 4), hit_minus_ask_lo=round(lo[i], 4), hit_minus_ask_hi=round(hi[i], 4),
                         hit_minus_model=round(pt[j], 4), flag='NON-EVIDENCE' if len(g) == 0 else ('LOW n_games' if G < 30 else 'ok')))
    return pd.DataFrame(rows)


def run(log_dir, target, results_path, do_fetch, out_dir, write=True):
    raw = load_log(log_dir)
    if raw.empty:
        print('NO SNAPSHOTS in', log_dir); return None
    sel = select_quotes(raw, target)
    acct = dict(snapshots_files=int(raw._file.nunique()), rows_all=int(len(raw)), rows_selected=int(len(sel)),
                tickers_sides_all=int(raw.drop_duplicates(['ticker', 'side']).shape[0]), target_min=target)
    # only games already started can be settled
    now = pd.Timestamp.now('UTC')
    sel = sel[pd.to_datetime(sel.game_start_utc, utc=True) < now]
    acct['selected_started'] = int(len(sel))
    res = fetch_results(sorted(set(sel.ticker)), results_path) if do_fetch else load_results(results_path)
    d = attach_outcomes(sel, res)
    acct.update({f'outcome_{k}': int(v) for k, v in d.outcome_state.value_counts().items()})
    g = d[d.outcome_state == 'graded']
    acct['no_model_p'] = int(g.model_p.isna().sum())
    acct['saturated_excluded'] = int((g.saturated == True).sum())
    acct['invalid_ask_excluded'] = int((g.ask_valid != True).sum())
    acct['model_after_quote_excluded'] = int(((g.model_age_min.fillna(0)) < 0).sum())
    s = g[g.model_p.notna() & (g.saturated != True) & (g.ask_valid == True) & (g.model_age_min.fillna(0) >= 0)]
    acct['scorable_rows'] = int(len(s))
    acct['median_minutes_to_tip_selected'] = float(s.minutes_to_tip.median()) if len(s) else None
    acct['median_model_age_min'] = float(s.model_age_min.median()) if len(s) else None
    tabs = {}
    tabs['overall'] = pd.DataFrame([summarize(s, 'ALL')])
    tabs['by_sport'] = pd.DataFrame([summarize(x, k) for k, x in s.groupby('sport')]) if len(s) else pd.DataFrame([summarize(s, 'ALL')])
    tabs['by_market_type'] = pd.DataFrame([summarize(x, k) for k, x in s.groupby('market_type')]) if len(s) else pd.DataFrame()
    tabs['by_sport_market'] = pd.DataFrame([summarize(x, f'{a}|{b}') for (a, b), x in s.groupby(['sport', 'market_type'])]) if len(s) else pd.DataFrame()
    main = s[(s.market_type == 'moneyline') | (s.market_type.isin(['spread', 'total']) & (s.main_line_rank == MAIN_SPREAD_TOTAL_RANK))]
    tabs['main_lines_only'] = pd.DataFrame([summarize(main, 'ALL main lines')] + [summarize(x, f'{a}|{b}') for (a, b), x in main.groupby(['sport', 'market_type'])]) if len(main) else pd.DataFrame([summarize(main, 'ALL main lines')])
    tabs['reliability_by_ask_bucket'] = reliability(s) if len(s) else pd.DataFrame()
    if write:
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        for k, t in tabs.items(): t.to_csv(Path(out_dir) / f'{k}.csv', index=False)
        json.dump(acct, open(Path(out_dir) / 'accounting.json', 'w'), indent=1, default=str)
    return acct, tabs


def show(acct, tabs):
    print('ACCOUNTING', json.dumps(acct, indent=1, default=str))
    pd.set_option('display.width', 250); pd.set_option('display.max_columns', 40)
    for k, t in tabs.items():
        print(f'\n== {k} ==')
        if t.empty: print('(empty: NON-EVIDENCE, n_ask=0)'); continue
        print(t.to_string(index=False))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--log-dir', default=str(HERE / 'log'))
    ap.add_argument('--results', default=str(HERE / 'results_cache.jsonl'))
    ap.add_argument('--out', default=str(HERE / 'score_out'))
    ap.add_argument('--target-min', type=float, default=30.0)
    ap.add_argument('--fetch-results', action='store_true')
    a = ap.parse_args()
    r = run(a.log_dir, a.target_min, a.results, a.fetch_results, a.out)
    if r: show(*r)


if __name__ == '__main__':
    main()
