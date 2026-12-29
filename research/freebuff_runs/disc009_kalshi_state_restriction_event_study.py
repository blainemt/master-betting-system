#!/usr/bin/env python3
"""DISC-009: Event study of state court/AG restrictions on Kalshi sports
contracts vs liquidity, spread, and fill/fair ratio (2025-26).

Research only. Read-only derived inputs; all outputs stay under
research/freebuff_runs/. No SQLite writes, no trading APIs, no git actions.

Inputs (existing derived files only):
  research/freebuff_runs/ess001_trades.parquet          (Kalshi public trade tape sample, 2025-04..2026-12)
  research/model_continuous/quote_time_log/log/snap_*.parquet (real Kalshi top-of-book quotes, 2026-12-03..27)
  research/freebuff_runs/_fbq711_work/f3_panel.parquet  (quote-log panel with real ask + mid fair, Dec 2026)
  research/freebuff_runs/fbq005_fills.csv               (real RFQ fills, 2026-10..12)
  research/freebuff_runs/rfq_fills.csv                  (credibility flags for RFQ fills)
  research/freebuff_runs/corr_rfq_concentration.csv     (same-game concentration for RFQ fills)
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
HERE = ROOT / 'research/freebuff_runs'
TAPE = HERE / 'ess001_trades.parquet'
QLOG = str(ROOT / 'research/model_continuous/quote_time_log/log/snap_*.parquet')
F3 = HERE / '_fbq711_work/f3_panel.parquet'
FBQ = HERE / 'fbq005_fills.csv'
RFQ = HERE / 'rfq_fills.csv'
CORR = HERE / 'corr_rfq_concentration.csv'
OUT_JSON = HERE / 'disc009_kalshi_state_restriction_event_study.json'

SEED = 20261227
B_BOOT = 4000
HALF_WIN = 14
CTRL_GAP = 15
CTRL_END = 42
MIN_WIN_DAYS = 14
MIN_CTRL_DAYS = 14

T0 = time.time()


def log(msg):
    print(f'[{time.time() - T0:6.1f}s] {msg}', flush=True)


# --- Event list (dates verified in primary sources, see report) ------------
EVENTS = [
    {'id': 'OH_2025-03-09', 'date': '2026-03-09', 'state': 'OH',
     'action': 'S.D. Ohio denies Kalshi preliminary injunction (KalshiEX v. Schuler, Doc. 69)',
     'source': 'https://www.govinfo.gov/content/pkg/USCOURTS-ohsd-2_25-cv-01165/pdf/USCOURTS-ohsd-2_25-cv-01165-0.pdf'},
    {'id': 'MI_2026-06-29', 'date': '2026-06-29', 'state': 'MI',
     'action': 'Ingham County Circuit Court grants TRO (MGCB release 2026-06-30)',
     'source': 'https://www.michigan.gov/mgcb/news/2026/06/30/mgcb-reacts-to-temporary-restraining-order-against-kalshiex'},
    {'id': 'WA_2026-07-20', 'date': '2026-07-20', 'state': 'WA',
     'action': 'King County Superior Court signs preliminary injunction (AG release 2026-07-21)',
     'source': 'https://www.atg.wa.gov/news/news-releases/judge-finds-kalshi-s-online-gambling-likely-violates-state-law'},
    {'id': 'OH_2026-09-25', 'date': '2026-09-25', 'state': 'OH/TN',
     'action': 'Sixth Circuit affirms denial of Kalshi PI (Ohio; vacates Tennessee PI)',
     'source': 'https://www.opn.ca6.uscourts.gov/opinions.pdf/26a0272p-06.pdf'},
    {'id': 'NY_2026-12-02', 'date': '2026-12-02', 'state': 'NY',
     'action': 'S.D.N.Y. TRO bars Kalshi sports betting to New York users under 21',
     'source': 'https://ag.ny.gov/press-release/2026/attorney-general-james-and-governor-hochul-secure-court-order-banning-kalshi'},
    {'id': 'CA_2026-12-02', 'date': '2026-12-02', 'state': 'CA',
     'action': 'California AG files lawsuit against Kalshi',
     'source': 'https://oag.ca.gov/news/press-releases/attorney-general-bonta-files-lawsuit-against-kalshi-operating-illegal-sports'},
    {'id': 'MA_2026-12-14', 'date': '2026-12-14', 'state': 'MA',
     'action': 'Massachusetts SJC affirms preliminary injunction blocking Kalshi sports wagers',
     'source': 'https://www.mass.gov/news/ag-campbell-issues-statement-after-sjc-upholds-order-temporarily-blocking-kalshi-from-offering-unlawful-sports-wagers-in-massachusetts'},
]
# Same-day NY+CA actions share one date cluster for pooled inference.
EVENT_CLUSTERS = [
    {'id': 'OH_2026-03-09', 'date': '2026-03-09'},
    {'id': 'MI_2026-06-29', 'date': '2026-06-29'},
    {'id': 'WA_2026-07-20', 'date': '2026-07-20'},
    {'id': 'OH_2026-09-25', 'date': '2026-09-25'},
    {'id': 'NY_CA_2026-12-02', 'date': '2026-12-02'},
    {'id': 'MA_2026-12-14', 'date': '2026-12-14'},
]
EVENT_DATES = [pd.Timestamp(e['date']) for e in EVENT_CLUSTERS]


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.clip(ranked, 0, 1)
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * (n - np.arange(1, n + 1) + 1)
    ranked = np.maximum.accumulate(ranked)
    out = np.empty(n)
    out[order] = np.clip(ranked, 0, 1)
    return out


def boot_diff_from_matrices(A_w, N_w, A_c, N_c, rng, B=B_BOOT):
    """Bootstrap win-mean minus ctrl-mean, resampling calendar-date clusters.

    A_* (cells x D) sums of values, N_* (cells x D) observation counts.
    Returns (cells x B) differences, where columns with <=0 denominator -> nan.
    """
    D = A_w.shape[1]
    W = rng.multinomial(D, np.full(D, 1.0 / D), size=B).astype(float).T  # D x B
    den_w = N_w @ W
    den_c = N_c @ W
    with np.errstate(divide='ignore', invalid='ignore'):
        mw = (A_w @ W) / den_w
        mc = (A_c @ W) / den_c
    diff = mw - mc
    return diff


def cluster_boot_mean_diff(pre_vals, post_vals, pre_dates, post_dates, rng, B=B_BOOT):
    """Bootstrap mean(post)-mean(pre), resampling date clusters per side."""
    pd_codes, pd_uniq = pd.factorize(pd.Series(pre_dates).astype(str))
    qd_codes, qd_uniq = pd.factorize(pd.Series(post_dates).astype(str))
    pv = np.asarray(pre_vals, float)
    qv = np.asarray(post_vals, float)
    ok_p = np.isfinite(pv)
    ok_q = np.isfinite(qv)
    cp, cq = len(pd_uniq), len(qd_uniq)
    if cp < 2 or cq < 2:
        return None
    sp = np.bincount(pd_codes[ok_p], weights=pv[ok_p], minlength=cp)
    np_ = np.bincount(pd_codes[ok_p], minlength=cp).astype(float)
    sq = np.bincount(qd_codes[ok_q], weights=qv[ok_q], minlength=cq)
    nq = np.bincount(qd_codes[ok_q], minlength=cq).astype(float)
    Wp = rng.multinomial(cp, np.full(cp, 1.0 / cp), size=B).astype(float)
    Wq = rng.multinomial(cq, np.full(cq, 1.0 / cq), size=B).astype(float)
    with np.errstate(divide='ignore', invalid='ignore'):
        mp = (Wp @ sp) / (Wp @ np_)
        mq = (Wq @ sq) / (Wq @ nq)
    d = mq - mp
    est = float(np.nanmean(qv) - np.nanmean(pv))
    d = d[np.isfinite(d)]
    if len(d) < 10:
        return None
    lo, hi = np.percentile(d, [2.5, 97.5])
    p = 2.0 * min((np.sum(d <= 0) + 1) / (len(d) + 1), (np.sum(d >= 0) + 1) / (len(d) + 1))
    return {'diff': est, 'ci_lo': float(lo), 'ci_hi': float(hi), 'p': float(min(p, 1.0)),
            'n_pre_dates': int(cp), 'n_post_dates': int(cq)}


# --- 1. Trade tape daily series panel -------------------------------------
def build_tape_panel(con):
    log('building tape daily panel from ess001_trades.parquet')
    q = f"""
    WITH td AS (
      SELECT series, ticker, etd,
             count(*)::DOUBLE AS n_tr,
             sum(count)::DOUBLE AS vol,
             avg(count)::DOUBLE AS avg_sz,
             sum(CASE WHEN is_block THEN count ELSE 0 END)::DOUBLE AS block_vol,
             avg(CASE WHEN taker='yes' THEN yp END) AS my,
             avg(CASE WHEN taker='no' THEN yp END) AS mn,
             count(CASE WHEN taker='yes' THEN 1 END) AS ny,
             count(CASE WHEN taker='no' THEN 1 END) AS nn
      FROM (
        SELECT series, ticker, trade_ts, count, is_block, side, p_taker,
               timezone('America/New_York', CAST(trade_ts AS TIMESTAMPTZ))::DATE AS etd,
               CASE WHEN side='no' THEN 'yes' ELSE 'no' END AS taker,
               CASE WHEN side='no' THEN p_taker ELSE 1.0-p_taker END AS yp
        FROM read_parquet('{TAPE}')
      )
      GROUP BY 1,2,3
    )
    SELECT series, etd AS d,
           sum(n_tr) AS n_trades, sum(vol) AS volume, count(*) AS n_tickers,
           sum(avg_sz*n_tr)/sum(n_tr) AS avg_trade_size,
           sum(block_vol)/NULLIF(sum(vol),0) AS block_share,
           sum(CASE WHEN ny>=2 AND nn>=2 AND my IS NOT NULL AND mn IS NOT NULL
                    THEN (my-mn)*least(ny,nn) END)
             / NULLIF(sum(CASE WHEN ny>=2 AND nn>=2 AND my IS NOT NULL AND mn IS NOT NULL
                    THEN least(ny,nn) END),0) AS spread_proxy,
           count(CASE WHEN ny>=2 AND nn>=2 THEN 1 END) AS n_tickers_bidask
    FROM td
    GROUP BY 1,2
    ORDER BY 1,2
    """
    df = con.execute(q).fetchdf()
    df['d'] = pd.to_datetime(df['d'])
    df['log_vol_per_ticker'] = np.log1p(df['volume'] / df['n_tickers'])
    df['log_trades_per_ticker'] = np.log1p(df['n_trades'] / df['n_tickers'])
    df['log_tickers'] = np.log1p(df['n_tickers'])
    df['log_avg_trade_size'] = np.log1p(df['avg_trade_size'])
    return df


def _run_cell_boot(A_w, N_w, A_c, N_c, obs_diffs, rng):
    """Date-clustered bootstrap for list of cells represented as D-vectors."""
    diff_boot = boot_diff_from_matrices(A_w, N_w, A_c, N_c, rng)
    out = []
    for i in range(A_w.shape[0]):
        bd = diff_boot[i, :]
        bd = bd[np.isfinite(bd)]
        if len(bd) < 10:
            out.append(None)
            continue
        lo, hi = np.percentile(bd, [2.5, 97.5])
        p = 2.0 * min((np.sum(bd <= 0) + 1) / (len(bd) + 1),
                      (np.sum(bd >= 0) + 1) / (len(bd) + 1))
        out.append({'diff': obs_diffs[i], 'ci_lo': float(lo), 'ci_hi': float(hi),
                    'p': float(min(p, 1.0))})
    return out


def tape_event_study(panel, metrics):
    """Tape event study with two views:

    1) per-event pooled across series (series-demeaned): event window
       [-14,+14] vs matched control windows; only events with >= 14 active
       dates in both windows are kept.
    2) per-series pooled across events: union of all event windows vs union
       of matched controls (dates inside any event window excluded); series
       needs >= 14 active dates in both. BH/Holm across series.
    """
    log('running tape event study (pooled event and per-series views)')
    all_dates = pd.DatetimeIndex(sorted(panel['d'].unique()))
    D = len(all_dates)
    date_pos = {d: i for i, d in enumerate(all_dates)}
    panel = panel.copy()
    # Deduplicate to one row per series-date (should already be unique)
    panel = panel.groupby(['series', 'd'], as_index=False).first()
    # Series-demeaned metric columns
    for m in metrics:
        panel[m + '_dm'] = panel[m] - panel.groupby('series')[m].transform('mean')

    # Event masks
    ev_win_masks, ev_ctrl_masks = {}, {}
    for e in EVENT_CLUSTERS:
        d0 = pd.Timestamp(e['date'])
        win = (all_dates >= d0 - pd.Timedelta(days=HALF_WIN)) & (all_dates <= d0 + pd.Timedelta(days=HALF_WIN))
        ctrl = (
            ((all_dates >= d0 - pd.Timedelta(days=CTRL_END)) & (all_dates <= d0 - pd.Timedelta(days=CTRL_GAP))) |
            ((all_dates >= d0 + pd.Timedelta(days=CTRL_GAP)) & (all_dates <= d0 + pd.Timedelta(days=CTRL_END)))
        )
        for d1 in EVENT_DATES:
            ctrl &= ~((all_dates >= d1 - pd.Timedelta(days=HALF_WIN)) &
                      (all_dates <= d1 + pd.Timedelta(days=HALF_WIN)))
        ev_win_masks[e['id']] = win
        ev_ctrl_masks[e['id']] = ctrl
    union_win = np.zeros(D, dtype=bool)
    union_ctrl = np.zeros(D, dtype=bool)
    for e in EVENT_CLUSTERS:
        union_win |= ev_win_masks[e['id']]
        union_ctrl |= ev_ctrl_masks[e['id']]
    union_ctrl &= ~union_win

    results = {}
    for metric in metrics:
        col = metric + '_dm'
        # Build per-series arrays on global date grid
        s_dates, s_vals = {}, {}
        for s, g in panel.groupby('series'):
            arr = np.full(D, np.nan)
            pos = [date_pos[d] for d in g['d']]
            arr[pos] = g[col].to_numpy(float)
            s_dates[s] = arr

        # ---- View A: per-event pooled across series ----
        ev_id_list, ev_Aw, ev_Nw, ev_Ac, ev_Nc, ev_obs = [], [], [], [], [], []
        ev_detail = {}
        for e in EVENT_CLUSTERS:
            wmask = ev_win_masks[e['id']]
            cmask = ev_ctrl_masks[e['id']]
            Aw = np.zeros(D); Nw = np.zeros(D)
            Ac = np.zeros(D); Nc = np.zeros(D)
            for s, arr in s_dates.items():
                ok = np.isfinite(arr)
                mw = wmask & ok
                mc = cmask & ok
                Aw[mw] += arr[mw]; Nw[mw] += 1.0
                Ac[mc] += arr[mc]; Nc[mc] += 1.0
            n_w_days = int(np.sum(Nw > 0)); n_c_days = int(np.sum(Nc > 0))
            n_w_obs = int(Nw.sum()); n_c_obs = int(Nc.sum())
            if n_w_days < MIN_WIN_DAYS or n_c_days < MIN_CTRL_DAYS:
                ev_detail[e['id']] = {
                    'eligible': False, 'n_win_days': n_w_days, 'n_ctrl_days': n_c_days,
                    'n_win_obs': n_w_obs, 'n_ctrl_obs': n_c_obs,
                    'reason': f'n_days < {MIN_WIN_DAYS}',
                }
                continue
            obs = float(Aw.sum() / Nw.sum() - Ac.sum() / Nc.sum())
            ev_detail[e['id']] = {
                'eligible': True, 'n_win_days': n_w_days, 'n_ctrl_days': n_c_days,
                'n_win_obs': n_w_obs, 'n_ctrl_obs': n_c_obs,
                'win_mean_dm': float(Aw.sum() / Nw.sum()),
                'ctrl_mean_dm': float(Ac.sum() / Nc.sum()),
            }
            ev_id_list.append(e['id'])
            ev_Aw.append(Aw); ev_Nw.append(Nw); ev_Ac.append(Ac); ev_Nc.append(Nc)
            ev_obs.append(obs)
        rng = np.random.default_rng(SEED + (abs(hash(metric)) % 10000))
        if ev_id_list:
            ev_res = _run_cell_boot(np.vstack(ev_Aw), np.vstack(ev_Nw),
                                    np.vstack(ev_Ac), np.vstack(ev_Nc), ev_obs, rng)
            pvals = []
            for eid, r in zip(ev_id_list, ev_res):
                ev_detail[eid].update(r or {})
                if r is not None:
                    pvals.append(r['p'])
                ev_detail[eid]['eligible'] = r is not None
            if pvals:
                # BH across eligible events for this metric
                elig_ids = [eid for eid in ev_id_list if ev_detail[eid].get('eligible')]
                qbh = bh_adjust([ev_detail[eid]['p'] for eid in elig_ids])
                qhl = holm_adjust([ev_detail[eid]['p'] for eid in elig_ids])
                for eid, a, b in zip(elig_ids, qbh, qhl):
                    ev_detail[eid]['q_bh'] = float(a)
                    ev_detail[eid]['q_holm'] = float(b)

        # ---- View B: per-series pooled across events (union masks) ----
        series_out = {}
        sA_w, sN_w, sA_c, sN_c, s_obs, s_ids = [], [], [], [], [], []
        s_days = {}
        for s, arr in s_dates.items():
            ok = np.isfinite(arr)
            mw = union_win & ok
            mc = union_ctrl & ok
            nw = int(mw.sum()); nc = int(mc.sum())
            Aw = np.zeros(D); Nw = np.zeros(D); Ac = np.zeros(D); Nc = np.zeros(D)
            Aw[mw] = arr[mw]; Nw[mw] = 1.0
            Ac[mc] = arr[mc]; Nc[mc] = 1.0
            s_days[s] = {'n_win_days': nw, 'n_ctrl_days': nc,
                         'n_win_obs': nw, 'n_ctrl_obs': nc}
            if nw < MIN_WIN_DAYS or nc < MIN_CTRL_DAYS:
                series_out[s] = dict(s_days[s], eligible=False,
                                     reason=f'n_days < {MIN_WIN_DAYS}')
                continue
            obs = float(np.nanmean(arr[mw]) - np.nanmean(arr[mc]))
            sA_w.append(Aw); sN_w.append(Nw); sA_c.append(Ac); sN_c.append(Nc)
            s_obs.append(obs); s_ids.append(s)
        rng2 = np.random.default_rng(SEED + 5000 + (abs(hash(metric)) % 10000))
        if s_ids:
            s_res = _run_cell_boot(np.vstack(sA_w), np.vstack(sN_w),
                                   np.vstack(sA_c), np.vstack(sN_c), s_obs, rng2)
            pvals = []
            for s, r in zip(s_ids, s_res):
                if r is None:
                    series_out[s] = dict(s_days[s], eligible=False, reason='bootstrap_failed')
                    continue
                series_out[s] = dict(s_days[s], eligible=True, **r)
                pvals.append(r['p'])
            if pvals:
                elig = [s for s in s_ids if series_out.get(s, {}).get('eligible')]
                qbh = bh_adjust([series_out[s]['p'] for s in elig])
                qhl = holm_adjust([series_out[s]['p'] for s in elig])
                for s, a, b in zip(elig, qbh, qhl):
                    series_out[s]['q_bh'] = float(a)
                    series_out[s]['q_holm'] = float(b)
        # combine
        combined = {eid: d for eid, d in ev_detail.items()}
        results[metric] = {'by_event': combined, 'by_series': series_out}
        log(f'  tape metric {metric}: events eligible={sum(1 for v in combined.values() if v.get("eligible"))}, '
            f'series eligible={sum(1 for v in series_out.values() if v.get("eligible"))}')
    return results


# --- 2. Real quote log panel & MA event ------------------------------------
def build_quote_panel(con):
    log('building quote-log daily panel (quote_time_log)')
    con.execute("PRAGMA memory_limit='900MB'")
    q = f"""
    WITH base AS (
      SELECT series, ticker, snapshot_id,
             timezone('America/New_York', CAST(snapshot_ts_pt AS TIMESTAMPTZ))::DATE AS d,
             yes_bid, yes_ask,
             (yes_ask - yes_bid) AS q_spread,
             ln(1.0 + coalesce(yes_bid_size,0) + coalesce(yes_ask_size,0)) AS q_log_depth,
             CASE WHEN ask_valid AND mid > 0 AND ask > 0 AND ask <= 1 THEN ask/mid END AS q_ask_fair,
             coalesce(yes_bid_size,0) + coalesce(yes_ask_size,0) AS q_depth
      FROM read_parquet('{QLOG}')
      WHERE yes_bid > 0 AND yes_ask > 0 AND yes_ask >= yes_bid AND yes_ask <= 1
    )
    SELECT series, d,
           avg(q_spread) AS q_spread,
           avg(q_log_depth) AS q_log_depth,
           avg(q_ask_fair) AS q_ask_fair,
           avg(q_depth) AS q_depth,
           count(*) AS n_rows,
           count(DISTINCT snapshot_id) AS n_snaps
    FROM base
    GROUP BY 1,2
    ORDER BY 1,2
    """
    df = con.execute(q).fetchdf()
    df['d'] = pd.to_datetime(df['d'])
    return df


def quote_event_study(qp, event_date='2026-12-14', metrics=None):
    """Pre vs post MA event on real quote-log panel with date-cluster bootstrap."""
    log(f'quote-log event study for {event_date}')
    d0 = pd.Timestamp(event_date)
    pre_lo = d0 - pd.Timedelta(days=14)
    post_hi = d0 + pd.Timedelta(days=14)
    sub = qp[(qp['d'] >= pre_lo) & (qp['d'] <= post_hi)].copy()
    pre = sub[sub['d'] < d0]
    post = sub[sub['d'] > d0]
    out = {}
    rng = np.random.default_rng(SEED + 101)
    for metric in metrics:
        rows_out = {}
        pvals, s_order = [], []
        for s in sorted(qp['series'].unique()):
            pv = pre[pre['series'] == s][[metric, 'd']].dropna()
            qv = post[post['series'] == s][[metric, 'd']].dropna()
            if pv['d'].nunique() < 5 or qv['d'].nunique() < 5:
                continue
            res = cluster_boot_mean_diff(pv[metric].values, qv[metric].values,
                                         pv['d'].dt.strftime('%Y-%m-%d').values,
                                         qv['d'].dt.strftime('%Y-%m-%d').values, rng)
            if res is None:
                continue
            # empirical placebo p over sliding pre/post splits of the panel
            dates = sorted(qp['d'].unique())
            pvals_placebo = []
            sd = qp[qp['series'] == s][[metric, 'd']].dropna()
            for c in dates:
                c = pd.Timestamp(c)
                if abs((c - d0).days) <= 2:
                    continue
                pp = sd[sd['d'] < c][metric].values
                qq = sd[sd['d'] >= c][metric].values
                if len(pp) < 4 or len(qq) < 4:
                    continue
                dpl = float(np.mean(qq) - np.mean(pp))
                pvals_placebo.append(abs(dpl))
            if pvals_placebo:
                emp_p = float((1 + np.sum(np.array(pvals_placebo) >= abs(res['diff']))) /
                              (1 + len(pvals_placebo)))
            else:
                emp_p = None
            res.update({
                'n_pre_days': int(pv['d'].nunique()),
                'n_post_days': int(qv['d'].nunique()),
                'n_pre_rows': int(len(pv)), 'n_post_rows': int(len(qv)),
                'pre_mean': float(pv[metric].mean()), 'post_mean': float(qv[metric].mean()),
                'placebo_emp_p': emp_p,
                'n_placebo_splits': len(pvals_placebo),
            })
            rows_out[s] = res
            pvals.append(res['p'])
            s_order.append(s)
        if pvals:
            qb = bh_adjust(pvals)
            qh = holm_adjust(pvals)
            for s, a, b in zip(s_order, qb, qh):
                rows_out[s]['q_bh'] = float(a)
                rows_out[s]['q_holm'] = float(b)
        out[metric] = {
            'pre_start': str(pre_lo.date()), 'post_end': str(post_hi.date()),
            'event_date': event_date,
            'note': 'pre = dates < event_date within [-14,0), post = dates > event_date within (0,+14]; event day excluded (partial coverage)',
            'series': rows_out,
        }
        log(f'  quote metric {metric}: {len(rows_out)} series')
    return out


def f3_crosscheck(con):
    log('f3_panel ask/fair cross-check')
    q = f"""
    SELECT series,
           CASE WHEN CAST(date AS DATE) < DATE '2026-12-14' THEN 'pre' ELSE 'post' END AS side,
           avg(ask/fair) AS ask_fair,
           avg(spread) AS spread,
           count(DISTINCT CAST(date AS DATE)) AS n_days,
           count(*) AS n
      FROM read_parquet('{F3}')
      WHERE fair > 0 AND ask > 0 AND CAST(date AS DATE) BETWEEN DATE '2026-11-30' AND DATE '2026-12-28'
        AND CAST(date AS DATE) <> DATE '2026-12-14'
      GROUP BY 1,2
    """
    df = con.execute(q).fetchdf()
    out = {}
    for s, g in df.groupby('series'):
        g = g.set_index('side')
        if 'pre' not in g.index or 'post' not in g.index:
            continue
        out[s] = {
            'ask_fair_pre': float(g.loc['pre', 'ask_fair']),
            'ask_fair_post': float(g.loc['post', 'ask_fair']),
            'diff_ask_fair': float(g.loc['post', 'ask_fair'] - g.loc['pre', 'ask_fair']),
            'spread_pre': float(g.loc['pre', 'spread']),
            'spread_post': float(g.loc['post', 'spread']),
            'n_pre_days': int(g.loc['pre', 'n_days']),
            'n_post_days': int(g.loc['post', 'n_days']),
        }
    return out


# --- 3. Real RFQ fill/fair ratio around Dec-2026 restriction cluster --------
FBQ009_COEF = {
    'const': 0.7613424277997954,
    'max_game': -0.1129603734269403,
    'log_n_legs': 0.13318306204009342,
    'log_posted': -0.27367753140347895,
    'post_rule': 0.3025862114349893,
}
FBQ003_PREFEE_COEF = {
    'const': 0.48465050513414876,
    'conc_max_game': -0.12979434316732705,
    'log_n_legs': 0.34303678503992086,
    'log_posted': -0.33057026266126255,
    'post_rule': 0.2410383800994982,
}


def rfq_event_study():
    log('RFQ fill/fair ratio analysis')
    fbq = pd.read_csv(FBQ)
    rfq = pd.read_csv(RFQ)
    corr = pd.read_csv(CORR)
    cred = dict(zip(rfq['order_id'], rfq['credible']))
    fbq['credible'] = fbq['order_id'].map(cred).fillna(True).astype(bool)
    corr_sel = corr[['order_id', 'conc_max_game', 'conc_games']]
    d = fbq.merge(corr_sel, on='order_id', how='left')
    d['date'] = d['slate_date'].astype(str)
    d['log_n_legs'] = np.log(d['n_legs'].clip(lower=1))
    d['log_posted'] = np.log(d['posted_mult'].clip(lower=1e-9))
    d['post_rule'] = (d['rule'].astype(str).str.lower() == 'post').astype(float)
    d['max_game'] = d['max_legs_per_game']
    d['log_fill_allin'] = np.log(d['fill_fair'].clip(lower=1e-9))
    d['log_fill_prefee'] = np.log(d['fill_fair_prefee'].clip(lower=1e-9))
    d['baseline_allin_log'] = (
        FBQ009_COEF['const'] + FBQ009_COEF['max_game'] * d['max_game']
        + FBQ009_COEF['log_n_legs'] * d['log_n_legs']
        + FBQ009_COEF['log_posted'] * d['log_posted']
        + FBQ009_COEF['post_rule'] * d['post_rule']
    )
    d['baseline_prefee_log'] = (
        FBQ003_PREFEE_COEF['const'] + FBQ003_PREFEE_COEF['conc_max_game'] * d['max_game']
        + FBQ003_PREFEE_COEF['log_n_legs'] * d['log_n_legs']
        + FBQ003_PREFEE_COEF['log_posted'] * d['log_posted']
        + FBQ003_PREFEE_COEF['post_rule'] * d['post_rule']
    )
    d['resid_allin'] = d['log_fill_allin'] - d['baseline_allin_log']
    d['resid_prefee'] = d['log_fill_prefee'] - d['baseline_prefee_log']
    d['fee_ratio'] = d['fill_fair'] / d['fill_fair_prefee']

    base_ok = (
        d['credible']
        & d['fill_fair'].notna() & (d['fill_fair'] > 0)
        & d['fill_fair_prefee'].notna() & (d['fill_fair_prefee'] > 0)
        & d['n_legs'].notna() & (d['n_legs'] >= 2)
        & d['max_game'].notna()
    )
    # Dec-2026 restriction cluster: NY/CA 2026-12-02 + MA 2026-12-14.
    # Pre window Nov 20 - Dec 1, post Dec 2 - Dec 16; exclude Nov 28-29 (known data anomaly).
    pre_dates = ['2026-11-20', '2026-11-21', '2026-11-22', '2026-11-25', '2026-11-26',
                 '2026-11-27', '2026-11-30', '2026-12-01']
    d = d[base_ok].copy()
    d = d[~d['date'].isin(['2026-11-28', '2026-11-29'])]
    pre = d[d['date'].isin(pre_dates)]
    post = d[(d['date'] >= '2026-12-02') & (d['date'] <= '2026-12-16')]
    rng = np.random.default_rng(SEED + 202)
    out = {
        'window': {'pre_start': '2026-11-20', 'pre_end': '2026-12-01',
                   'post_start': '2026-12-02', 'post_end': '2026-12-16',
                   'excluded_dates': ['2026-11-28', '2026-11-29'],
                   'note': 'Dec-2026 restriction cluster (NY/CA 12-02 + MA 12-14); real RFQ fills; credible fills; pre-fee and all-in; residualized against production baseline FBQ-009 (all-in) and FBQ-003 (pre-fee)'},
        'n_pre': int(len(pre)), 'n_post': int(len(post)),
        'n_pre_days': int(pre['date'].nunique()), 'n_post_days': int(post['date'].nunique()),
        'metrics': {},
    }
    for col, label in [('fill_fair', 'fill_fair_allin'), ('fill_fair_prefee', 'fill_fair_prefee'),
                       ('resid_allin', 'resid_vs_FBQ009_baseline_log'),
                       ('resid_prefee', 'resid_vs_FBQ003_baseline_log'),
                       ('fee_ratio', 'allin_over_prefee_ratio')]:
        res = cluster_boot_mean_diff(pre[col].values, post[col].values,
                                     pre['date'].values, post['date'].values, rng)
        if res is not None:
            res['pre_mean'] = float(pre[col].mean())
            res['post_mean'] = float(post[col].mean())
            res['pre_median'] = float(pre[col].median())
            res['post_median'] = float(post[col].median())
            out['metrics'][label] = res
    # Sensitivity: credible-only rfq_fills and longer pre window from Oct 21
    rfq_ids = set(rfq['order_id'])
    d2 = d.copy()
    pre_long = d2[(d2['date'] < '2026-12-02')]
    out['sensitivity_pre_from_2026_10_21'] = {
        'n_pre': int(len(pre_long)), 'n_post': int(len(post)),
        'n_pre_days': int(pre_long['date'].nunique()),
        'n_post_days': int(post['date'].nunique()),
    }
    for col, label in [('fill_fair', 'fill_fair_allin'), ('fill_fair_prefee', 'fill_fair_prefee'),
                       ('resid_allin', 'resid_vs_FBQ009_baseline_log')]:
        res = cluster_boot_mean_diff(pre_long[col].values, post[col].values,
                                     pre_long['date'].values, post['date'].values, rng)
        if res is not None:
            res['pre_mean'] = float(pre_long[col].mean())
            res['post_mean'] = float(post[col].mean())
            out['sensitivity_pre_from_2026_10_21'][label] = res
    # Credible-only decoded subset (rfq_fills order ids)
    d3 = d[d['order_id'].isin(rfq_ids)]
    pre3 = d3[d3['date'] < '2026-12-02']
    post3 = d3[(d3['date'] >= '2026-12-02') & (d3['date'] <= '2026-12-16')]
    out['sensitivity_rfq_fills_credible_only'] = {
        'n_pre': int(len(pre3)), 'n_post': int(len(post3)),
        'n_pre_days': int(pre3['date'].nunique()), 'n_post_days': int(post3['date'].nunique()),
    }
    for col, label in [('fill_fair', 'fill_fair_allin'), ('fill_fair_prefee', 'fill_fair_prefee'),
                       ('resid_allin', 'resid_vs_FBQ009_baseline_log')]:
        res = cluster_boot_mean_diff(pre3[col].values, post3[col].values,
                                     pre3['date'].values, post3['date'].values, rng)
        if res is not None:
            res['pre_mean'] = float(pre3[col].mean())
            res['post_mean'] = float(post3[col].mean())
            out['sensitivity_rfq_fills_credible_only'][label] = res
    return out


def main():
    con = duckdb.connect()
    con.execute("PRAGMA memory_limit='900MB'")
    con.execute("PRAGMA threads=2")
    out = {
        'study': 'DISC-009',
        'generated_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
        'read_only_inputs': {
            'tape': str(TAPE.relative_to(ROOT)),
            'quote_log': 'research/model_continuous/quote_time_log/log/snap_*.parquet',
            'f3_panel': str(F3.relative_to(ROOT)),
            'rfq_fills': 'research/freebuff_runs/fbq005_fills.csv + rfq_fills.csv + corr_rfq_concentration.csv',
        },
        'events': EVENTS,
        'event_clusters_for_pooled_tests': EVENT_CLUSTERS,
        'design': {
            'event_window': f'[-{HALF_WIN}d, +{HALF_WIN}d] around event date (ET date)',
            'matched_control': f'[{CTRL_GAP}d, {CTRL_END}d] before and after event date, excluding +/-{HALF_WIN}d of any event date',
            'min_days': f'win >= {MIN_WIN_DAYS}, ctrl >= {MIN_CTRL_DAYS} active dates per series-event',
            'bootstrap': f'{B_BOOT} date-clustered bootstrap (calendar dates resampled with replacement)',
            'multiple_testing': 'Benjamini-Hochberg and Holm across series per metric',
            'seed': SEED,
        },
    }

    # Tape panel
    tape = build_tape_panel(con)
    out['tape_coverage'] = {
        'rows_daily': int(len(tape)),
        'date_min': str(tape['d'].min().date()),
        'date_max': str(tape['d'].max().date()),
        'n_dates': int(tape['d'].nunique()),
        'series': sorted(tape['series'].unique().tolist()),
        'note': 'ess001 trade tape is a sampled set of markets per series (80-110 markets/series cache), not the full exchange tape; depth proxies are per-active-ticker normalized.',
    }
    tape_metrics = ['log_vol_per_ticker', 'log_trades_per_ticker', 'log_tickers',
                    'spread_proxy', 'log_avg_trade_size', 'block_share']
    out['tape_event_study'] = tape_event_study(tape, tape_metrics)

    # Quote panel
    qp = build_quote_panel(con)
    out['quote_coverage'] = {
        'rows_daily': int(len(qp)),
        'date_min': str(qp['d'].min().date()),
        'date_max': str(qp['d'].max().date()),
        'n_dates': int(qp['d'].nunique()),
        'series': sorted(qp['series'].unique().tolist()),
        'note': 'real Kalshi top-of-book quotes from quote_time_log; q_spread=yes_ask-yes_bid (points); q_log_depth=log1p(top-of-book bid+ask size); q_ask_fair=side ask / mid fair (real ask vs mid, NOT synthetic zero-vig translated_main_fair)',
    }
    out['quote_event_study_MA_2026_12_14'] = quote_event_study(
        qp, '2026-12-14', ['q_spread', 'q_log_depth', 'q_ask_fair'])
    out['quote_event_study_MA_2026_12_14_crosscheck_f3'] = f3_crosscheck(con)

    # RFQ fills
    out['rfq_event_study'] = rfq_event_study()

    # Save compact JSON
    with open(OUT_JSON, 'w') as fh:
        json.dump(out, fh, indent=2, default=str)
    log(f'wrote {OUT_JSON}')

    # concise console summary
    print('\n=== TAPE PER-EVENT POOLED ACROSS SERIES ===')
    for metric in ['log_vol_per_ticker', 'spread_proxy', 'log_tickers', 'log_trades_per_ticker']:
        r = out['tape_event_study'].get(metric, {}).get('by_event', {})
        print(f'-- {metric}')
        for eid, v in r.items():
            if v.get('eligible'):
                print(f"   {eid:18s} diff={v['diff']:+.4f} CI=[{v['ci_lo']:+.4f},{v['ci_hi']:+.4f}] "
                      f"p={v['p']:.3f} qBH={v.get('q_bh', float('nan')):.3f} days={v['n_win_days']}/{v['n_ctrl_days']}")
            else:
                print(f"   {eid:18s} NOT ELIGIBLE days={v.get('n_win_days')}/{v.get('n_ctrl_days')}")
    print('\n=== TAPE PER-SERIES POOLED ACROSS EVENTS ===')
    for metric in ['log_vol_per_ticker', 'spread_proxy', 'log_tickers', 'log_trades_per_ticker']:
        r = out['tape_event_study'].get(metric, {}).get('by_series', {})
        print(f'-- {metric}')
        for s, v in r.items():
            if v.get('eligible'):
                print(f"   {s:14s} diff={v['diff']:+.4f} CI=[{v['ci_lo']:+.4f},{v['ci_hi']:+.4f}] "
                      f"p={v['p']:.3f} qBH={v.get('q_bh', float('nan')):.3f} days={v['n_win_days']}/{v['n_ctrl_days']}")
            else:
                print(f"   {s:14s} NOT ELIGIBLE days={v.get('n_win_days')}/{v.get('n_ctrl_days')}")
    print('\n=== QUOTE LOG MA 2026-12-14 (pre vs post) ===')
    for metric, dct in out['quote_event_study_MA_2026_12_14'].items():
        print(f'-- {metric}')
        for s, v in dct['series'].items():
            print(f"   {s:14s} pre={v['pre_mean']:.4f} post={v['post_mean']:.4f} "
                  f"diff={v['diff']:+.4f} CI=[{v['ci_lo']:+.4f},{v['ci_hi']:+.4f}] "
                  f"p={v['p']:.3f} emp={v['placebo_emp_p']} qBH={v['q_bh']:.3f} "
                  f"days={v['n_pre_days']}/{v['n_post_days']}")
    print('\n=== RFQ FILL/FAIR (Dec-2026 restriction cluster) ===')
    r = out['rfq_event_study']
    print(f"n_pre={r['n_pre']} ({r['n_pre_days']}d) n_post={r['n_post']} ({r['n_post_days']}d)")
    for k, v in r['metrics'].items():
        print(f"   {k:28s} pre={v['pre_mean']:.4f} post={v['post_mean']:.4f} "
              f"diff={v['diff']:+.4f} CI=[{v['ci_lo']:+.4f},{v['ci_hi']:+.4f}] p={v['p']:.3f}")


if __name__ == '__main__':
    main()
