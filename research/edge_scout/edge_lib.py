"""Edge Scout screening library (read-only inputs, paper only).

Datasets (all read by explicit path; no live DBs, no data/ scans):
  nba_props  : data/engine/quotes_nba.pkl (book prop quotes + settled y) joined to data/nba_factors/player_features.pkl
  nhl_props  : data/engine/quotes_nhl.pkl
  nfl_props  : data/engine/quotes_nfl.pkl
  ft_legs    : research/forward_tracker/log.jsonl (pre-tip Kalshi ask/bid + model p) + research/forward_tracker/results.jsonl
  real_legs  : legs of real tickets in data/real_kalshi_combos.jsonl graded via research/forward_tracker/results.jsonl
Pricing views:
  kalshi_proxy (book data): ask = consensus no-vig p(side) + 0.01, fee = 0.07*ask*(1-ask) (Kalshi taker formula, unrounded)
  kalshi_real (ft/real legs): logged Kalshi ask + logged exact fee
  dabble: per-leg break-even 0.5345 (8-pick all-in 150x -> 150**(-1/8)); assumes Dabble line == book modal line (UNVERIFIED)
"""
import json, os, math
import numpy as np, pandas as pd

ROOT = '/workspace/master-betting'
WORK = os.path.join(ROOT, 'research/edge_scout/work')
DABBLE_BE = 150 ** (-1 / 8)
STAT = {'player_points': 'pts', 'player_rebounds': 'reb', 'player_assists': 'ast', 'player_threes': 'tpm'}


def _cache(name, fn):
    p = os.path.join(WORK, name + '.pkl')
    if os.path.exists(p):
        return pd.read_pickle(p)
    d = fn(); d.to_pickle(p); return d


def consensus(qfile):
    q = pd.read_pickle(os.path.join(ROOT, qfile))
    q = q[q.modal & q.p_over_nv.notna()]
    q = q[(q.line % 1) == 0.5]
    key = ['gid', 'pid', 'market', 'line', 'season', 'date', 'player', 'actual', 'y']
    g = q.groupby(key, sort=False)
    out = g.agg(p_nv=('p_over_nv', 'mean'), n_books=('book', 'nunique'), over_med=('over_dec', 'median'),
                under_med=('under_dec', 'median'), commence=('commence', 'first')).reset_index()
    sharp = q[q.book == 'betonlineag'].groupby(key[:4]).p_over_nv.mean().rename('p_sharp')
    soft = q[q.book.isin(['fanduel', 'draftkings', 'betmgm'])].groupby(key[:4]).p_over_nv.mean().rename('p_soft')
    out = out.join(sharp, on=key[:4]).join(soft, on=key[:4])
    out['sharp_gap'] = out.p_sharp - out.p_nv          # >0: sharp book likes OVER more than consensus
    out['sharp_soft'] = out.p_sharp - out.p_soft
    # recency: previous quoted game for same player+market
    out = out.sort_values(['pid', 'market', 'date'])
    grp = out.groupby(['pid', 'market'])
    out['prev_line'] = grp.line.shift(1); out['prev_actual'] = grp.actual.shift(1); out['prev_date'] = grp.date.shift(1)
    out['prev_y'] = grp.y.shift(1)
    gap_days = (pd.to_datetime(out.date) - pd.to_datetime(out.prev_date)).dt.days
    rel = (out.prev_actual - out.prev_line) / out.prev_line.clip(lower=1)
    out['prev_rel'] = rel.where(gap_days <= 10)
    out['line_move_vs_prev'] = (out.line - out.prev_line).where(gap_days <= 10)
    out['streak_over2'] = ((grp.y.shift(1) == 1) & (grp.y.shift(2) == 1)).astype(int)
    out['streak_under2'] = ((grp.y.shift(1) == 0) & (grp.y.shift(2) == 0)).astype(int)
    out['dow'] = pd.to_datetime(out.commence).dt.tz_convert('America/Los_Angeles').dt.dayofweek
    out['month'] = pd.to_datetime(out.date).dt.month
    return out.reset_index(drop=True)


def nba_props():
    def f():
        c = consensus('data/engine/quotes_nba.pkl')
        pf = pd.read_pickle(os.path.join(ROOT, 'data/nba_factors/player_features.pkl'))
        pf = pf.sort_values(['pid', 'date'])
        g = pf.groupby('pid')
        for s in ['pts', 'reb', 'ast', 'tpm']:
            sh = g[s].shift(1)
            pf[s + '_l3'] = sh.groupby(pf.pid).rolling(3, min_periods=3).mean().reset_index(level=0, drop=True)
            pf[s + '_l20'] = sh.groupby(pf.pid).rolling(20, min_periods=8).mean().reset_index(level=0, drop=True)
        drop_outcomes = ['min', 'pts', 'reb', 'ast', 'tov', 'stl', 'blk', 'oreb', 'dreb', 'pf', 'pm', 'fgm', 'fga', 'tpm', 'tpa',
                         'ftm', 'fta', 'margin', 'starter', 'dnp', 'periods', 'player', 'date', 'season']
        keep = [x for x in pf.columns if x not in drop_outcomes]
        d = c.merge(pf[keep], on=['gid', 'pid'], how='inner')
        st = d.market.map(STAT)
        l3 = np.select([st == s for s in ['pts', 'reb', 'ast', 'tpm']], [d[s + '_l3'] for s in ['pts', 'reb', 'ast', 'tpm']], np.nan)
        l20 = np.select([st == s for s in ['pts', 'reb', 'ast', 'tpm']], [d[s + '_l20'] for s in ['pts', 'reb', 'ast', 'tpm']], np.nan)
        d['form_ratio'] = l3 / np.maximum(l20, 0.5)
        d['line_gap_rel'] = (d.line - l20) / np.maximum(l20, 1)
        dvp = np.select([st == s for s in ['pts', 'reb', 'ast', 'tpm']], [d['dvp_posg_' + s] for s in ['pts', 'reb', 'ast', 'tpm']], np.nan)
        d['dvp_stat'] = dvp
        d['pace_sum'] = d.t_pace + d.ot_pace
        return d
    return _cache('nba_props', f)


def nhl_props():
    return _cache('nhl_props', lambda: consensus('data/engine/quotes_nhl.pkl'))


def nfl_props():
    return _cache('nfl_props', lambda: consensus('data/engine/quotes_nfl.pkl'))


def _pt(ts):
    return pd.to_datetime(ts, utc=True).dt.tz_convert('America/Los_Angeles')


def ft_legs():
    def f():
        rows = [json.loads(l) for l in open(os.path.join(ROOT, 'research/forward_tracker/log.jsonl'))]
        d = pd.DataFrame(rows)
        d['logged'] = _pt(d.logged_at); d['tip_pt'] = _pt(d.tip)
        d = d[d.logged < d.tip_pt].sort_values('logged')
        g = d.groupby('leg')
        first = g.first()[['ask', 'logged']].rename(columns={'ask': 'ask_first', 'logged': 'logged_first'})
        nsnap = g.size().rename('n_snap')
        last = g.last()
        last = last.join(first).join(nsnap).reset_index()
        res = {}
        for l in open(os.path.join(ROOT, 'research/forward_tracker/results.jsonl')):
            r = json.loads(l)
            if r.get('result') in ('yes', 'no'):
                res[r['ticker']] = r['result']
        last['result'] = last.ticker.map(res)
        last = last[last.result.notna()].copy()
        last['y'] = (last.result == last.side).astype(int)
        last['hrs_to_tip'] = (last.tip_pt - last.logged).dt.total_seconds() / 3600
        last['move'] = last.ask - last.ask_first
        last['tip_date'] = last.tip_pt.dt.strftime('%Y-%m-%d')
        last['dow'] = last.tip_pt.dt.dayofweek
        last['tip_hour'] = last.tip_pt.dt.hour
        last['gap_model'] = last.model_p - last.ask
        last['gap_cal'] = last.cal_p - last.ask
        last['fee'] = last.fee.fillna(0.07 * last.ask * (1 - last.ask))
        last['cluster'] = last.game_id.astype(str)
        last = last.drop(columns=['logged', 'tip_pt', 'logged_first'])
        return last.reset_index(drop=True)
    return _cache('ft_legs', f)


def real_legs():
    def f():
        res = {}
        for l in open(os.path.join(ROOT, 'research/forward_tracker/results.jsonl')):
            r = json.loads(l)
            if r.get('result') in ('yes', 'no'):
                res[r['ticker']] = r['result']
        out = []
        for l in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl')):
            if not l.strip(): continue
            r = json.loads(l)
            if not isinstance(r.get('legs'), list): continue
            for lg in r['legs']:
                if not isinstance(lg, dict) or 'ticker' not in lg: continue
                out.append(dict(ticket=r.get('tag') or r.get('order_id') or r.get('ref_id'), slate_date=r.get('slate_date'),
                                n_legs=r.get('n_legs'), ticker=lg['ticker'], side=lg.get('side'), ask=lg.get('ask'),
                                fee=lg.get('fee'), model_p=lg.get('model_p'), cal_p=lg.get('cal_p') or lg.get('p_adj'),
                                sport=lg.get('sport'), cluster=str(lg.get('ev') or lg.get('game'))))
        d = pd.DataFrame(out)
        d['result'] = d.ticker.map(res)
        return d
    return _cache('real_legs', f)


def stats(y, price, fee, cluster):
    """Per-contract P&L = y - price - fee. Returns n, clusters, hit, avg price, ROI, one-sided cluster-robust p (H1: mean pnl > 0)."""
    y = np.asarray(y, float); price = np.asarray(price, float); fee = np.asarray(fee, float)
    pnl = y - price - fee
    n = len(pnl)
    if n == 0:
        return dict(n=0)
    cl = pd.Series(pnl).groupby(np.asarray(cluster)).agg(['sum', 'count'])
    m = pnl.mean()
    se = math.sqrt(((cl['sum'] - cl['count'] * m) ** 2).sum()) / n if len(cl) > 1 else float('nan')
    z = m / se if se and se > 0 else float('nan')
    p = 0.5 * math.erfc(z / math.sqrt(2)) if z == z else float('nan')
    return dict(n=n, clusters=len(cl), hit=y.mean(), avg_price=price.mean(), avg_fee=fee.mean(),
                roi=pnl.sum() / (price + fee).sum(), mean_pnl=m, z=z, p=p)


def bh(pvals, q=0.10):
    p = np.asarray(pvals, float); n = len(p)
    order = np.argsort(p); ranked = p[order]
    thr = q * (np.arange(1, n + 1)) / n
    ok = ranked <= thr
    k = np.max(np.where(ok)[0]) + 1 if ok.any() else 0
    passed = np.zeros(n, bool); passed[order[:k]] = True
    qv = np.minimum.accumulate((ranked * n / np.arange(1, n + 1))[::-1])[::-1]
    qvals = np.empty(n); qvals[order] = np.minimum(qv, 1)
    return passed, qvals, (ranked[k - 1] if k else None)
