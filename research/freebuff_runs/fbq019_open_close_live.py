"""FBQ-019: market timing regimes — pregame open vs morning vs afternoon vs close vs live.

Read-only research. Inputs:
  - data/odds_hist.db opened ONLY via URI 'file:...?mode=ro' (prop_lines, events)
  - research/freebuff_runs/sharp_legs.parquet            (NBA outcomes + p_model)
  - research/freebuff_runs/fbq006_nfl_props_dataset.parquet (NFL outcomes)
  - research/freebuff_runs/fbq013/nhl_legs.parquet       (NHL outcomes; names via odds_hist)
  - research/freebuff_runs/rfq_fills.csv                (Kalshi RFQ fills)
Outputs (this folder only): fbq019_open_close_live_regimes.json, fbq019_panel_summary.csv,
  fbq019_contrasts.csv, fbq019_rfq_timing.csv, fbq019_build.log
"""
import json, math, sqlite3, sys, time
import numpy as np, pandas as pd

OUT = '/workspace/master-betting/research/freebuff_runs/'
DB = 'file:/workspace/master-betting/data/odds_hist.db?mode=ro'
SEED = 20261216
B = 400
HOLDOUT_DATES = {'2026-11-28', '2026-11-29'}
BUCKETS = ['open', 'morn', 'aft', 'close', 'live']
EARLIEST_ORDER = ['open', 'morn', 'aft']  # earliest pregame bucket available
t0 = time.time()
log_lines = []
def log(*a):
    s = ' '.join(str(x) for x in a)
    log_lines.append(s)
    print(s, flush=True)

# ---------------------------------------------------------------- helpers
def imp(x):
    x = np.asarray(x, float)
    with np.errstate(divide='ignore', invalid='ignore'):
        return np.where(x > 0, 100.0 / (x + 100.0), np.where(x < 0, -x / (-x + 100.0), np.nan))

def bucket_of(h):
    if not np.isfinite(h):
        return None
    if h < 0: return 'live'
    if h < 1: return 'close'
    if h < 6: return 'aft'
    if h < 18: return 'morn'
    return 'open'

def bh(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0: return q
    pv = p[ok]; n = len(pv)
    order = np.argsort(pv)
    ranked = pv[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    ranked = np.minimum(ranked, 1.0)
    out = np.empty(n); out[order] = ranked
    q[ok] = out
    return q

def holm(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0: return q
    pv = p[ok]; n = len(pv)
    order = np.argsort(pv)
    adj = np.empty(n)
    running = 0.0
    for i, idx in enumerate(order):
        running = max(running, (n - i) * pv[idx])
        adj[i] = min(running, 1.0)
    out = np.empty(n); out[order] = adj
    q[ok] = out
    return q

def cluster_boot(vals, clusters, B=B, seed=SEED):
    """Mean and 95% percentile CI by resampling clusters with replacement."""
    v = np.asarray(vals, float)
    c = np.asarray(clusters)
    ok = np.isfinite(v)
    v = v[ok]; c = c[ok]
    n = len(v)
    if n == 0:
        return dict(n=0, mean=np.nan, lo=np.nan, hi=np.nan, G=0)
    if n == 1:
        return dict(n=1, mean=float(v[0]), lo=np.nan, hi=np.nan, G=1)
    df = pd.DataFrame({'v': v, 'c': c})
    gs = [g['v'].values for _, g in df.groupby('c', sort=False)]
    G = len(gs)
    if G < 2:
        return dict(n=n, mean=float(v.mean()), lo=np.nan, hi=np.nan, G=G)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    means = np.empty(B)
    lens = np.array([len(x) for x in gs], float)
    tot = lens.sum()
    sums = np.array([x.sum() for x in gs], float)
    for b in range(B):
        sel = idx[b]
        means[b] = sums[sel].sum() / lens[sel].sum()
    return dict(n=n, mean=float(v.mean()), lo=float(np.percentile(means, 2.5)),
                hi=float(np.percentile(means, 97.5)), G=G)

def p_from_ci(m, lo, hi):
    if not (np.isfinite(m) and np.isfinite(lo) and np.isfinite(hi)):
        return np.nan
    se = (hi - lo) / (2 * 1.96)
    if se <= 0:
        return np.nan
    from scipy.stats import norm
    return float(2 * norm.sf(abs(m / se)))

def fee_of(p):
    """Kalshi-style fee dollars per contract: ceil(0.07*p*(1-p)) in cents, /100."""
    if not np.isfinite(p) or p <= 0 or p >= 1:
        return np.nan
    return math.ceil(0.07 * p * (1 - p) * 100) / 100.0

def san(o):
    if isinstance(o, dict):
        return {str(k): san(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [san(v) for v in o]
    if isinstance(o, np.ndarray):
        return san(o.tolist())
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        v = float(o)
        return v if np.isfinite(v) else None
    if isinstance(o, np.str_):
        return str(o)
    return o

def clip01(p, eps=1e-6):
    return np.clip(np.asarray(p, float), eps, 1 - eps)

# ---------------------------------------------------------------- load odds
log('loading odds_hist.db read-only ...')
con = sqlite3.connect(DB, uri=True)
q = pd.read_sql_query(
    "select sport, event_id, commence_time, snapshot_ts, book, market, player, line, over_price, under_price "
    "from prop_lines", con)
ev = pd.read_sql_query("select sport, event_id, commence_time, home, away from events", con)
runs = pd.read_sql_query("select * from runs", con)
con.close()
log('prop_lines', len(q), 'events', len(ev), 'runs', len(runs))

q['ct'] = pd.to_datetime(q.commence_time, utc=True, errors='coerce')
q['st'] = pd.to_datetime(q.snapshot_ts, utc=True, errors='coerce')
q = q.dropna(subset=['ct', 'st'])
q['lead_h'] = (q.ct - q.st).dt.total_seconds() / 3600.0
q['b'] = q.lead_h.map(bucket_of)
q['po'] = imp(q.over_price.values)
q['pu'] = imp(q.under_price.values)
bad = ~(np.isfinite(q.po) & np.isfinite(q.pu)) | (q.po <= 0) | (q.pu <= 0) | (q.po >= 1) | (q.pu >= 1)
log('invalid price rows dropped', int(bad.sum()))
q = q[~bad].copy()
q['nv'] = q.po / (q.po + q.pu)
q['date_et'] = q.ct.dt.tz_convert('America/New_York').dt.tz_localize(None).dt.normalize().dt.strftime('%Y-%m-%d')
q = q[q.line.notna()]
log('quote rows kept', len(q))

inv = {}
inv['n_prop_lines'] = int(len(q))
inv['events_by_sport'] = {k: int(v) for k, v in ev.sport.value_counts().items()}
inv['runs_run_sets'] = sorted(set(runs.run_set)) if 'run_set' in runs else []
inv['tables'] = ['events', 'ledger', 'prop_lines', 'runs']
inv['game_lines_table_in_odds_hist'] = False
inv['lead_h_quantiles'] = {str(k): float(v) for k, v in q.lead_h.quantile([.01, .05, .1, .25, .5, .75, .9, .95, .99]).items()}
inv['rows_by_bucket_sport'] = {f'{s}|{b}': int(n) for (s, b), n in q.groupby(['sport', 'b']).size().items()}
inv['props_by_bucket'] = {b: int(q[q.b == b].groupby(['event_id', 'market', 'player']).ngroups) for b in BUCKETS}
inv['distinct_snap_ts_by_bucket'] = {b: int(q[q.b == b].st.nunique()) for b in BUCKETS}
inv['max_lead_h'] = float(q.lead_h.max())
inv['min_lead_h'] = float(q.lead_h.min())

# paired (prop,line,book) bucket coverage
key_plb = ['event_id', 'market', 'player', 'line', 'book']
pb = q.groupby(key_plb)['b'].agg(lambda s: tuple(sorted(set(s))))
inv['prop_line_book_multi_bucket'] = int((pb.map(len) > 1).sum())

# ---------------------------------------------------------------- legs (outcomes)
log('loading outcome legs ...')
nba = pd.read_parquet(OUT + 'sharp_legs.parquet',
                      columns=['event_id', 'market', 'player', 'line', 'over', 'actual', 'p_model', 'season', 'date'])
nba['sport'] = 'basketball_nba'
nba = nba.rename(columns={'date': 'date_leg', 'season': 'season_leg'})
log('NBA legs', len(nba))

nfl = pd.read_parquet(OUT + 'fbq006_nfl_props_dataset.parquet',
                      columns=['event_id', 'market', 'player', 'line', 'y', 'actual', 'nfl_season', 'date'])
nfl = nfl.dropna(subset=['actual'])
nfl['over'] = nfl.y.astype(float)
nfl['sport'] = 'americanfootball_nfl'
nfl['season_leg'] = nfl.nfl_season.astype(int).astype(str) + '-season'
nfl = nfl.rename(columns={'date': 'date_leg'})
nfl['p_model'] = np.nan
log('NFL legs', len(nfl))

# NHL: outcomes from fbq013 legs; player names recovered from odds_hist via nhl_box id map
import glob, re, unicodedata
def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z ]', '', s).strip()
name_pid = {}
for f in glob.glob('/workspace/master-betting/data/raw/nhl_box/*.json'):
    try:
        d = json.load(open(f))
    except Exception:
        continue
    for side in ('awayTeam', 'homeTeam'):
        pbs = d.get('playerByGameStats', {}).get(side, {})
        for grp in ('forwards', 'defense', 'goalies'):
            for p in pbs.get(grp, []):
                nm = (p.get('name') or {}).get('default', '')
                if nm:
                    parts = nm.split(' ', 1)
                    name_pid.setdefault((norm(parts[0])[:1], norm(parts[-1])), set()).add(str(p['playerId']))
nhl_odds = q[q.sport == 'icehockey_nhl'][['event_id', 'player']].drop_duplicates()
def pid_of(p):
    try:
        k = (norm(p.split(' ', 1)[0])[:1], norm(p.split(' ', 1)[-1]))
    except Exception:
        return None
    s = name_pid.get(k, set())
    return next(iter(s)) if len(s) == 1 else None
nhl_odds['pid'] = nhl_odds.player.map(pid_of)
nhl = pd.read_parquet(OUT + 'fbq013/nhl_legs.parquet').rename(columns={'gid': 'event_id'})
nhl['pid'] = nhl.pid.astype(str)
nhl = nhl.merge(nhl_odds, on=['event_id', 'pid'], how='inner')
nhl['market'] = nhl.stat.map({'pts': 'player_points', 'sog': 'player_shots_on_goal'})
nhl['over'] = nhl.mO_hit.astype(float)
nhl['sport'] = 'icehockey_nhl'
nhl['p_model'] = np.nan
nhl['season_leg'] = nhl.season.astype(str)
nhl = nhl.rename(columns={'date': 'date_leg'})
nhl = nhl[nhl.market.notna() & nhl.player.notna()]
log('NHL legs', len(nhl), 'name-mapped')

legs = pd.concat([
    nba[['sport', 'event_id', 'market', 'player', 'line', 'over', 'actual', 'p_model', 'season_leg', 'date_leg']],
    nfl[['sport', 'event_id', 'market', 'player', 'line', 'over', 'actual', 'p_model', 'season_leg', 'date_leg']],
    nhl[['sport', 'event_id', 'market', 'player', 'line', 'over', 'actual', 'p_model', 'season_leg', 'date_leg']],
], ignore_index=True)
legs = legs.dropna(subset=['event_id', 'market', 'player', 'line', 'over'])
legs = legs[legs.over.isin([0.0, 1.0])]
# season from commence date (walk-forward label)
ev2 = ev[['event_id']].copy()
ev2['commence'] = pd.to_datetime(ev.commence_time, utc=True, errors='coerce')
legs = legs.merge(ev2, on='event_id', how='left')
d = legs.commence.dt.tz_convert('America/New_York').dt.tz_localize(None)
legs['season'] = [f"{int(x.year) if x.month >= 9 else x.year - 1}-{str((int(x.year) if x.month >= 9 else x.year - 1) + 1)[-2:]}"
                  for x in d]
legs['date_et'] = d.dt.normalize().dt.strftime('%Y-%m-%d')
legs['lgkey'] = legs.event_id + '|' + legs.market + '|' + legs.player + '|' + legs.line.round(3).astype(str)
inv['legs_total'] = int(len(legs))
inv['legs_by_sport_season'] = {f'{s}|{se}': int(n) for (s, se), n in legs.groupby(['sport', 'season']).size().items()}

# ---------------------------------------------------------------- framing A: fixed line
log('building fixed-line panel ...')
qa = q.merge(legs[['lgkey', 'event_id', 'market', 'player', 'line']],
             on=['event_id', 'market', 'player', 'line'], how='inner')
qa['lgkey'] = qa.event_id + '|' + qa.market + '|' + qa.player + '|' + qa.line.round(3).astype(str)
A = qa.groupby(['lgkey', 'b']).agg(
    n_books=('book', 'nunique'),
    nv_cons=('nv', 'mean'),
    po_mean=('po', 'mean'), pu_mean=('pu', 'mean'),
    best_po=('po', 'min'), best_pu=('pu', 'min'),
    nv_med=('nv', 'median')).reset_index()
log('fixed-line leg-bucket rows', len(A))

# ---------------------------------------------------------------- framing B: as-listed modal line
log('building as-listed panel ...')
# actual per (event, market, player) — line independent
act = legs.groupby(['event_id', 'market', 'player']).agg(
    actual=('actual', 'first'), over_close=('over', 'first'),
    p_model=('p_model', 'first'), lgkey_close=('lgkey', 'first'),
    season=('season', 'first'), date_et=('date_et', 'first')).reset_index()
qk = ['event_id', 'market', 'player']
lc = q.groupby(qk + ['b', 'line'])['book'].nunique().reset_index(name='nb')
lc = lc.sort_values(qk + ['b', 'nb', 'line'], ascending=[True, True, True, True, False, True])
modal = lc.drop_duplicates(qk + ['b']).rename(columns={'line': 'line_mod'})[qk + ['b', 'line_mod', 'nb']]
Bp = modal.rename(columns={'line_mod': 'line'}).merge(q, on=qk + ['b', 'line'], how='inner')
Bp = Bp.rename(columns={'line': 'line_mod'})
Bp = Bp.merge(act[qk + ['actual']], on=qk, how='inner')
Bp['over_b'] = np.where(Bp.actual > Bp.line_mod, 1.0, np.where(Bp.actual < Bp.line_mod, 0.0, np.nan))
Bp = Bp.dropna(subset=['over_b'])
BL = Bp.groupby(qk + ['b']).agg(
    line_mod=('line_mod', 'first'), n_books=('book', 'nunique'),
    nv_cons=('nv', 'mean'), po_mean=('po', 'mean'), pu_mean=('pu', 'mean'),
    best_po=('po', 'min'), best_pu=('pu', 'min'), over=('over_b', 'first')).reset_index()
log('as-listed leg-bucket rows', len(BL))

# ---------------------------------------------------------------- metric tables
def metric_rows(panel, keycols, framing, sport_col='sport'):
    rows = []
    for (sp, b), g in panel.groupby([sport_col, 'b']):
        n = len(g); G = g.event_id.nunique(); D = g.date_et.nunique()
        hit = float(g.over.mean())
        nv = float(g.nv_cons.mean())
        p = clip01(g.nv_cons.values)
        ov = g.over.values
        brier = float(np.mean((p - ov) ** 2))
        ll = float(np.mean(-(ov * np.log(p) + (1 - ov) * np.log(1 - p))))
        bp = clip01(g.best_po.values); bu = clip01(g.best_pu.values)
        pm = clip01(g.po_mean.values); um = clip01(g.pu_mean.values)
        roi_ob = float(np.mean(ov / bp - 1))
        roi_ub = float(np.mean((1 - ov) / bu - 1))
        roi_oc = float(np.mean(ov / pm - 1))
        roi_uc = float(np.mean((1 - ov) / um - 1))
        fee_o = np.array([fee_of(x) for x in bp])
        fee_u = np.array([fee_of(x) for x in bu])
        roi_obf = float(np.mean((ov - fee_o) / bp - 1))
        roi_uf = float(np.mean(((1 - ov) - fee_u) / bu - 1))
        leg_uf = ((1 - ov) - fee_u) / bu - 1
        leg_of = (ov - fee_o) / bp - 1
        leg_brier = (clip01(g.nv_cons.values) - ov) ** 2
        cu_f = cluster_boot(leg_uf, g.event_id.values, seed=SEED)
        du_f = cluster_boot(leg_uf, g.date_et.values, seed=SEED + 1)
        co_f = cluster_boot(leg_of, g.event_id.values, seed=SEED + 2)
        do_f = cluster_boot(leg_of, g.date_et.values, seed=SEED + 3)
        cb_b = cluster_boot(leg_brier, g.event_id.values, seed=SEED + 4)
        cd_b = cluster_boot(leg_brier, g.date_et.values, seed=SEED + 5)
        rows.append(dict(framing=framing, sport=sp, bucket=b, n=int(n), games=int(G), dates=int(D),
                         hit=round(hit, 4), mkt_nv=round(nv, 4), brier=round(brier, 5),
                         brier_game_ci=[round(cb_b['lo'], 5), round(cb_b['hi'], 5)],
                         brier_date_ci=[round(cd_b['lo'], 5), round(cd_b['hi'], 5)],
                         logloss=round(ll, 5), calib_pp=round(100 * (hit - nv), 2),
                         roi_over_best=round(100 * roi_ob, 2), roi_under_best=round(100 * roi_ub, 2),
                         roi_over_cons=round(100 * roi_oc, 2), roi_under_cons=round(100 * roi_uc, 2),
                         roi_over_best_fee=round(100 * roi_obf, 2), roi_under_best_fee=round(100 * roi_uf, 2),
                         roi_uf_game_ci=[round(100 * cu_f['lo'], 2), round(100 * cu_f['hi'], 2)],
                         roi_uf_date_ci=[round(100 * du_f['lo'], 2), round(100 * du_f['hi'], 2)],
                         roi_of_game_ci=[round(100 * co_f['lo'], 2), round(100 * co_f['hi'], 2)],
                         roi_of_date_ci=[round(100 * do_f['lo'], 2), round(100 * do_f['hi'], 2)],
                         roi_uf_p_game=p_from_ci(cu_f['mean'], cu_f['lo'], cu_f['hi']),
                         roi_uf_p_date=p_from_ci(du_f['mean'], du_f['lo'], du_f['hi']),
                         roi_of_p_game=p_from_ci(co_f['mean'], co_f['lo'], co_f['hi']),
                         roi_of_p_date=p_from_ci(do_f['mean'], do_f['lo'], do_f['hi']),
                         mean_books=round(float(g.n_books.mean()), 2)))
    return rows

# attach sport/season/date to panels
keyinfo = legs[['lgkey', 'sport', 'season', 'date_et', 'over', 'actual', 'p_model', 'event_id']].drop_duplicates('lgkey')
A = A.merge(keyinfo, on='lgkey', how='inner')
BL = BL.merge(act, on=qk, how='inner').rename(columns={'actual': 'actual_b'})
BL['event_id'] = BL.event_id
BL = BL.merge(legs[['event_id', 'sport']].drop_duplicates(), on='event_id', how='left')
BL['lgkey'] = BL.event_id + '|' + BL.market + '|' + BL.player + '|' + BL.line_mod.round(3).astype(str)
# season/date for as-listed from legs act table

met_A = metric_rows(A, ['lgkey'], 'fixed_line')
met_BL = metric_rows(BL, ['lgkey'], 'as_listed')
metrics = pd.DataFrame(met_A + met_BL)
log('metric rows', len(metrics))

# price diagnostics: vig / best-price hurdle vs no-vig consensus, by bucket
def price_diag(panel, framing):
    out = []
    for (sp, b), g in panel.groupby(['sport', 'b']):
        nv = g.nv_cons.values
        out.append(dict(framing=framing, sport=sp, bucket=b, n=int(len(g)),
                        mean_books=round(float(g.n_books.mean()), 2),
                        halfvig_pp=round(float(100 * np.mean((g.po_mean.values + g.pu_mean.values) / 2 - nv)), 2),
                        best_over_hurdle_pp=round(float(100 * np.mean(g.best_po.values - nv)), 2),
                        best_under_hurdle_pp=round(float(100 * np.mean(g.best_pu.values - nv)), 2),
                        nv_mean=round(float(np.mean(nv)), 4)))
    return out
price_diagnostics = price_diag(A, 'fixed_line') + price_diag(BL, 'as_listed')
log('price diagnostics rows', len(price_diagnostics))

# ---------------------------------------------------------------- paired contrasts early vs close
def paired(panel, other_bucket, framing, sport=None, use_earliest=False):
    """Per-leg differences (other_bucket - close) for brier/logloss/roi on legs present in both."""
    want = ['close'] + EARLIEST_ORDER if use_earliest else ['close', other_bucket]
    d = panel[panel.b.isin(want)]
    if use_earliest:
        d = d.copy()
        d['ord'] = d.b.map({b: i for i, b in enumerate(EARLIEST_ORDER)})
        pre = d[d.b.isin(EARLIEST_ORDER)].sort_values('ord').drop_duplicates('lgkey', keep='first')
        pre = pre.assign(b='earliest')
        clo = d[d.b == 'close']
        d = pd.concat([pre, clo])
    if sport:
        d = d[d.sport == sport]
    idx = ['lgkey', 'sport', 'season', 'date_et', 'event_id']
    wide = d.pivot_table(index=idx, columns='b', values=['nv_cons', 'best_po', 'best_pu', 'po_mean', 'pu_mean', 'over'], aggfunc='first')
    ob_check = 'earliest' if use_earliest else other_bucket
    need = [('nv_cons', ob_check), ('nv_cons', 'close')]
    if not all(c in wide.columns for c in need):
        return None
    wide = wide.dropna(subset=need)
    if len(wide) == 0:
        return None
    ob = other_bucket if not use_earliest else 'earliest'
    ov = wide[('over', ob)].values.astype(float)
    cl = wide[('over', 'close')].values.astype(float)
    assert np.allclose(ov, cl)

    def leg_arr(bcol):
        nv = wide[('nv_cons', bcol)].values
        p = clip01(nv)
        bp = clip01(wide[('best_po', bcol)].values)
        bu = clip01(wide[('best_pu', bcol)].values)
        fee_b = np.array([fee_of(x) for x in bp])
        fee_u = np.array([fee_of(x) for x in bu])
        return dict(
            brier=(p - ov) ** 2,
            ll=-(ov * np.log(p) + (1 - ov) * np.log(1 - p)),
            roi_ub=(1 - ov) / bu - 1,
            roi_ob=ov / bp - 1,
            roi_uf=((1 - ov) - fee_u) / bu - 1,
            roi_of=(ov - fee_b) / bp - 1,
            calib=ov - p)

    ea, ec = leg_arr(ob), leg_arr('close')
    out = {}
    for m in ea:
        out[f'{m}_{ob}'] = float(np.mean(ea[m]))
        out[f'{m}_close'] = float(np.mean(ec[m]))
    rec = wide.index.to_frame(index=False)
    res = dict(framing=framing, contrast=('earliest' if use_earliest else ob) + '_vs_close',
               sport=sport or 'ALL', n=int(len(wide)),
               games=int(rec.event_id.nunique()), dates=int(rec.date_et.nunique()),
               seasons=sorted(set(rec.season)))
    for m in ['brier', 'll', 'roi_ub', 'roi_ob', 'roi_uf', 'roi_of', 'calib']:
        diff = ea[m] - ec[m]
        cb = cluster_boot(diff, rec.event_id.values, seed=SEED)
        cd = cluster_boot(diff, rec.date_et.values, seed=SEED + 1)
        scale = 100.0 if m.startswith('roi') or m == 'calib' else 1.0
        nd = 3 if m.startswith('roi') or m == 'calib' else 5
        res[f'd_{m}'] = round(scale * cb['mean'], nd)
        res[f'd_{m}_game_ci'] = [round(scale * cb['lo'], nd), round(scale * cb['hi'], nd)]
        res[f'd_{m}_date_ci'] = [round(scale * cd['lo'], nd), round(scale * cd['hi'], nd)]
        res[f'd_{m}_p_game'] = p_from_ci(cb['mean'], cb['lo'], cb['hi'])
        res[f'd_{m}_p_date'] = p_from_ci(cd['mean'], cd['lo'], cd['hi'])
    res['brier_early'] = round(out[f'brier_{ob}'], 5)
    res['brier_close'] = round(out[f'brier_close'], 5)
    res['roi_uf_early'] = round(100 * out[f'roi_uf_{ob}'], 2)
    res['roi_uf_close'] = round(100 * out[f'roi_uf_close'], 2)
    res['hit'] = round(float(np.mean(ov)), 4)
    return res

contrasts = []
for framing, panel in [('fixed_line', A), ('as_listed', BL)]:
    for sport in ['basketball_nba', 'americanfootball_nfl', 'icehockey_nhl']:
        for ob in EARLIEST_ORDER:
            r = paired(panel, ob, framing, sport=sport)
            if r and r['n'] >= 100 and r['games'] >= 20 and r['dates'] >= 5:
                contrasts.append(r)
        r = paired(panel, 'earliest', framing, sport=sport, use_earliest=True)
        if r and r['n'] >= 100 and r['games'] >= 20 and r['dates'] >= 5:
            contrasts.append(r)
    # pooled across sports
    for ob in EARLIEST_ORDER:
        r = paired(panel, ob, framing, sport=None)
        if r and r['n'] >= 100 and r['games'] >= 20 and r['dates'] >= 5:
            contrasts.append(r)
    r = paired(panel, 'earliest', framing, sport=None, use_earliest=True)
    if r and r['n'] >= 100 and r['games'] >= 20 and r['dates'] >= 5:
        contrasts.append(r)
log('contrast rows', len(contrasts))

# ---------------------------------------------------------------- season walk-forward table
def season_contrasts(panel, framing, use_earliest=True):
    rows = []
    for (sp, se), g in panel.groupby(['sport', 'season']):
        r = paired(g, 'earliest', framing, sport=None, use_earliest=use_earliest)
        if r and r['n'] >= 60 and r['games'] >= 15 and r['dates'] >= 3:
            r['sport'] = sp; r['season'] = se
            rows.append(r)
    return rows

wf_rows = []
for framing, panel in [('fixed_line', A), ('as_listed', BL)]:
    wf_rows += season_contrasts(panel, framing, True)
log('walk-forward season rows', len(wf_rows))

# ---------------------------------------------------------------- per-season bucket metrics
season_metrics = []
for framing, panel in [('fixed_line', A), ('as_listed', BL)]:
    for (sp, se, b), g in panel.groupby(['sport', 'season', 'b']):
        if len(g) < 50:
            continue
        hit = float(g.over.mean()); nv = float(g.nv_cons.mean())
        p = clip01(g.nv_cons.values); ov = g.over.values
        bu = clip01(g.best_pu.values); bp = clip01(g.best_po.values)
        fee_u = np.array([fee_of(x) for x in bu]); fee_o = np.array([fee_of(x) for x in bp])
        season_metrics.append(dict(
            framing=framing, sport=sp, season=se, bucket=b, games=int(g.event_id.nunique()),
            legs=int(len(g)), hit=round(hit, 4), mkt_nv=round(nv, 4),
            brier=round(float(np.mean((p - ov) ** 2)), 5),
            logloss=round(float(np.mean(-(ov * np.log(p) + (1 - ov) * np.log(1 - p)))), 5),
            calib_pp=round(100 * (hit - nv), 2),
            roi_under_best_fee=round(100 * float(np.mean(((1 - ov) - fee_u) / bu - 1)), 2),
            roi_over_best_fee=round(100 * float(np.mean((ov - fee_o) / bp - 1)), 2)))

# ---------------------------------------------------------------- NBA model vs market by bucket
log('NBA model-vs-market ...')
nba_panel = A[A.sport == 'basketball_nba'].copy()
nba_panel = nba_panel.dropna(subset=['p_model'])
model_tests = []
for b in BUCKETS:
    g = nba_panel[nba_panel.b == b]
    if len(g) < 100 or g.event_id.nunique() < 20:
        continue
    ov = g.over.values
    pm = clip01(g.p_model.values)
    pk = clip01(g.nv_cons.values)
    bu = clip01(g.best_pu.values); bp = clip01(g.best_po.values)
    fee_u = np.array([fee_of(x) for x in bu]); fee_o = np.array([fee_of(x) for x in bp])
    brier_m = float(np.mean((pm - ov) ** 2)); brier_k = float(np.mean((pk - ov) ** 2))
    ll_m = float(np.mean(-(ov * np.log(pm) + (1 - ov) * np.log(1 - pm))))
    ll_k = float(np.mean(-(ov * np.log(pk) + (1 - ov) * np.log(1 - pk))))
    side = np.where(pm >= pk, 1, -1)  # +1 over
    price = np.where(side > 0, bp, bu)
    hit_side = np.where(side > 0, ov, 1 - ov)
    fee = np.array([fee_of(x) for x in price])
    roi_leg = (hit_side - fee) / price - 1
    roi_leg_nofee = hit_side / price - 1
    roi_side = float(np.mean(roi_leg))
    roi_side_nofee = float(np.mean(roi_leg_nofee))
    edge_side = float(np.mean(hit_side - np.where(side > 0, pk, 1 - pk)))
    cb = cluster_boot((pm - ov) ** 2 - (pk - ov) ** 2, g.event_id.values, seed=SEED)
    cd = cluster_boot((pm - ov) ** 2 - (pk - ov) ** 2, g.date_et.values, seed=SEED + 1)
    rb = cluster_boot(roi_leg, g.event_id.values, seed=SEED + 2)
    rd = cluster_boot(roi_leg, g.date_et.values, seed=SEED + 3)
    rbn = cluster_boot(roi_leg_nofee, g.event_id.values, seed=SEED + 12)
    rdn = cluster_boot(roi_leg_nofee, g.date_et.values, seed=SEED + 13)
    # consensus-price fee ROI (mean raw implied, with vig)
    pcons = np.where(side > 0, clip01(g.po_mean.values), clip01(g.pu_mean.values))
    fee_c = np.array([fee_of(x) for x in pcons])
    roi_leg_cons = (hit_side - fee_c) / pcons - 1
    rc = cluster_boot(roi_leg_cons, g.event_id.values, seed=SEED + 22)
    rcd = cluster_boot(roi_leg_cons, g.date_et.values, seed=SEED + 23)
    # model edge vs market nv (side-neutral: model picked side vs its market prob)
    eside = hit_side - np.where(side > 0, pk, 1 - pk)
    eb = cluster_boot(eside, g.event_id.values, seed=SEED + 4)
    ed = cluster_boot(eside, g.date_et.values, seed=SEED + 5)
    model_tests.append(dict(
        bucket=b, n=int(len(g)), games=int(g.event_id.nunique()), dates=int(g.date_et.nunique()),
        seasons=sorted(set(g.season)),
        brier_model=round(brier_m, 5), brier_market=round(brier_k, 5),
        brier_diff=round(brier_m - brier_k, 5),
        brier_diff_game_ci=[round(cb['lo'], 5), round(cb['hi'], 5)],
        brier_diff_date_ci=[round(cd['lo'], 5), round(cd['hi'], 5)],
        brier_diff_p_game=p_from_ci(cb['mean'], cb['lo'], cb['hi']),
        brier_diff_p_date=p_from_ci(cd['mean'], cd['lo'], cd['hi']),
        logloss_model=round(ll_m, 5), logloss_market=round(ll_k, 5),
        model_side_roi_fee_pct=round(100 * roi_side, 2),
        model_side_roi_fee_game_ci=[round(100 * rb['lo'], 2), round(100 * rb['hi'], 2)],
        model_side_roi_fee_date_ci=[round(100 * rd['lo'], 2), round(100 * rd['hi'], 2)],
        model_side_roi_nofee_pct=round(100 * roi_side_nofee, 2),
        model_side_roi_nofee_game_ci=[round(100 * rbn['lo'], 2), round(100 * rbn['hi'], 2)],
        model_side_roi_nofee_date_ci=[round(100 * rdn['lo'], 2), round(100 * rdn['hi'], 2)],
        model_side_roi_cons_fee_pct=round(100 * float(np.mean(roi_leg_cons)), 2),
        model_side_roi_cons_fee_game_ci=[round(100 * rc['lo'], 2), round(100 * rc['hi'], 2)],
        model_side_roi_cons_fee_date_ci=[round(100 * rcd['lo'], 2), round(100 * rcd['hi'], 2)],
        model_side_roi_fee_p_game=p_from_ci(rb['mean'], rb['lo'], rb['hi']),
        model_side_roi_fee_p_date=p_from_ci(rd['mean'], rd['lo'], rd['hi']),
        model_side_edge_pp=round(100 * edge_side, 2),
        model_side_edge_game_ci=[round(100 * eb['lo'], 2), round(100 * eb['hi'], 2)],
        model_side_edge_date_ci=[round(100 * ed['lo'], 2), round(100 * ed['hi'], 2)],
        model_side_edge_p_game=p_from_ci(eb['mean'], eb['lo'], eb['hi']),
        model_side_edge_p_date=p_from_ci(ed['mean'], ed['lo'], ed['hi']),
        pick_over_rate=round(float((side > 0).mean()), 3)))

# per-season NBA model tests (walk-forward reporting; no fitting)
model_tests_season = []
for (se, b), g in nba_panel.groupby(['season', 'b']):
    if len(g) < 100 or g.event_id.nunique() < 20:
        continue
    ov = g.over.values
    pm = clip01(g.p_model.values); pk = clip01(g.nv_cons.values)
    bu = clip01(g.best_pu.values); bp = clip01(g.best_po.values)
    fee_u = np.array([fee_of(x) for x in bu]); fee_o = np.array([fee_of(x) for x in bp])
    side = np.where(pm >= pk, 1, -1)
    price = np.where(side > 0, bp, bu)
    hit_side = np.where(side > 0, ov, 1 - ov)
    fee = np.array([fee_of(x) for x in price])
    roi_leg = (hit_side - fee) / price - 1
    eside = hit_side - np.where(side > 0, pk, 1 - pk)
    eb = cluster_boot(eside, g.event_id.values, seed=SEED + 4)
    ed = cluster_boot(eside, g.date_et.values, seed=SEED + 5)
    rb2 = cluster_boot(roi_leg, g.event_id.values, seed=SEED + 2)
    rd2 = cluster_boot(roi_leg, g.date_et.values, seed=SEED + 3)
    bm = (pm - ov) ** 2; bk = (pk - ov) ** 2
    cb2 = cluster_boot(bm - bk, g.event_id.values, seed=SEED)
    cd2 = cluster_boot(bm - bk, g.date_et.values, seed=SEED + 1)
    model_tests_season.append(dict(
        season=se, bucket=b, n=int(len(g)), games=int(g.event_id.nunique()), dates=int(g.date_et.nunique()),
        brier_model=round(float(np.mean(bm)), 5), brier_market=round(float(np.mean(bk)), 5),
        brier_diff=round(float(np.mean(bm - bk)), 5),
        brier_diff_date_ci=[round(cd2['lo'], 5), round(cd2['hi'], 5)],
        model_side_edge_pp=round(100 * float(np.mean(eside)), 2),
        model_side_edge_date_ci=[round(100 * ed['lo'], 2), round(100 * ed['hi'], 2)],
        model_side_roi_fee_pct=round(100 * float(np.mean(roi_leg)), 2),
        model_side_roi_fee_date_ci=[round(100 * rd2['lo'], 2), round(100 * rd2['hi'], 2)],
        pick_over_rate=round(float((side > 0).mean()), 3)))

# ---------------------------------------------------------------- CLV: same prop-book earliest vs close
log('CLV same prop-book ...')
evt_date = q[['event_id', 'date_et']].drop_duplicates('event_id')
clv_rows = []
for ob in ['open', 'morn', 'aft', 'live']:
    sub = q[q.b.isin([ob, 'close'])]
    piv = sub.pivot_table(index=key_plb, columns='b', values=['po', 'pu', 'nv'], aggfunc='mean')
    if ('po', ob) not in piv.columns:
        continue
    p = piv.dropna(subset=[('po', ob), ('po', 'close')])
    if len(p) < 50:
        continue
    rec = p.index.to_frame(index=False)
    rec = rec.merge(evt_date, on='event_id', how='left')
    dpo = p[('po', 'close')].values - p[('po', ob)].values
    dpu = p[('pu', 'close')].values - p[('pu', ob)].values
    dnv = p[('nv', 'close')].values - p[('nv', ob)].values
    for nm, v in [('clv_over_pp', 100 * dpo), ('clv_under_pp', 100 * dpu), ('clv_nv_pp', 100 * dnv)]:
        cb = cluster_boot(v, rec.event_id.values, seed=SEED)
        cd = cluster_boot(v, rec.date_et.values, seed=SEED + 1)
        clv_rows.append(dict(contrast=f'{ob}_vs_close', metric=nm, n=int(len(v)),
                             games=int(rec.event_id.nunique()), dates=int(rec.date_et.nunique()),
                             mean=round(cb['mean'], 3), game_ci=[round(cb['lo'], 3), round(cb['hi'], 3)],
                             date_ci=[round(cd['lo'], 3), round(cd['hi'], 3)],
                             p_game=p_from_ci(cb['mean'], cb['lo'], cb['hi']),
                             p_date=p_from_ci(cd['mean'], cd['lo'], cd['hi']),
                             share_gt0=round(float((v > 0).mean()), 3)))
    # book-mix note
    clv_rows.append(dict(contrast=f'{ob}_vs_close', metric='n_pairs', n=int(len(v)), games=np.nan, dates=np.nan,
                         mean=np.nan, game_ci=[np.nan, np.nan], date_ci=[np.nan, np.nan],
                         p_game=np.nan, p_date=np.nan, share_gt0=np.nan))

# ---------------------------------------------------------------- live vs close on same legs
live_tests = []
for framing, panel in [('fixed_line', A), ('as_listed', BL)]:
    d = panel[panel.b.isin(['live', 'close'])]
    idx = ['lgkey', 'sport', 'season', 'date_et', 'event_id']
    wide = d.pivot_table(index=idx, columns='b', values=['nv_cons', 'best_po', 'best_pu', 'over'], aggfunc='first')
    wide = wide.dropna(subset=[('nv_cons', 'live'), ('nv_cons', 'close')])
    if len(wide) < 30:
        continue
    ov = wide[('over', 'live')].values.astype(float)
    pl = clip01(wide[('nv_cons', 'live')].values); pc = clip01(wide[('nv_cons', 'close')].values)
    bl = (pl - ov) ** 2; bc = (pc - ov) ** 2
    rec = wide.index.to_frame(index=False)
    cb = cluster_boot(bl - bc, rec.event_id.values, seed=SEED)
    cd = cluster_boot(bl - bc, rec.date_et.values, seed=SEED + 1)
    bul = clip01(wide[('best_pu', 'live')].values); buc = clip01(wide[('best_pu', 'close')].values)
    fee_l = np.array([fee_of(x) for x in bul]); fee_c = np.array([fee_of(x) for x in buc])
    roi_l_leg = ((1 - ov) - fee_l) / bul - 1
    roi_c_leg = ((1 - ov) - fee_c) / buc - 1
    roi_l = float(np.mean(roi_l_leg)); roi_c = float(np.mean(roi_c_leg))
    r2 = cluster_boot(roi_l_leg - roi_c_leg, rec.event_id.values, seed=SEED + 2)
    r2d = cluster_boot(roi_l_leg - roi_c_leg, rec.date_et.values, seed=SEED + 22)
    live_tests.append(dict(
        framing=framing, n=int(len(wide)), games=int(rec.event_id.nunique()), dates=int(rec.date_et.nunique()),
        sports=sorted(set(rec.sport)), seasons=sorted(set(rec.season)),
        brier_live=round(float(np.mean(bl)), 5), brier_close=round(float(np.mean(bc)), 5),
        d_brier=round(float(np.mean(bl - bc)), 5),
        d_brier_game_ci=[round(cb['lo'], 5), round(cb['hi'], 5)],
        d_brier_date_ci=[round(cd['lo'], 5), round(cd['hi'], 5)],
        d_brier_p_game=p_from_ci(cb['mean'], cb['lo'], cb['hi']),
        d_brier_p_date=p_from_ci(cd['mean'], cd['lo'], cd['hi']),
        roi_under_fee_live_pct=round(100 * float(roi_l), 2),
        roi_under_fee_close_pct=round(100 * float(roi_c), 2),
        d_roi_under_pct=round(100 * float(roi_l - roi_c), 2),
        d_roi_under_game_ci=[round(100 * r2['lo'], 2), round(100 * r2['hi'], 2)],
        d_roi_under_date_ci=[round(100 * r2d['lo'], 2), round(100 * r2d['hi'], 2)]))

# ---------------------------------------------------------------- RFQ timing
log('RFQ timing ...')
rfq = pd.read_csv(OUT + 'rfq_fills.csv')
rfq['ts'] = pd.to_datetime(rfq.ts_pt, format='ISO8601', errors='coerce', utc=True)
rfq['hour_pt'] = rfq.ts.dt.tz_convert('America/Los_Angeles').dt.hour
rfq['holdout'] = rfq.slate_date.isin(HOLDOUT_DATES)
rfq['ttt_b'] = pd.cut(rfq.time_to_tip_min, [-np.inf, 30, 60, 180, np.inf],
                      labels=['<30m', '30-60m', '60-180m', '>180m'])
rfq['hour_b'] = pd.cut(rfq.hour_pt, [-np.inf, 12, 15, 17, np.inf],
                       labels=['<12h', '12-14h', '15-16h', '>=17h'])
rfq['ff'] = pd.to_numeric(rfq.fill_fair_a, errors='coerce')
rfq_main = rfq[(~rfq.holdout) & rfq.ff.notna() & (rfq.credible == True)]
rfq_hold = rfq[rfq.holdout & rfq.ff.notna()]

def rfq_bucket_table(df, col, order):
    rows = []
    base = cluster_boot(df.ff.values, df.slate_date.values, seed=SEED)
    rows.append(dict(bucket='ALL', n=int(len(df)), dates=int(df.slate_date.nunique()),
                     median=round(float(df.ff.median()), 3), mean=round(float(df.ff.mean()), 3),
                     ci=[round(base['lo'], 3), round(base['hi'], 3)],
                     share_ge_085=round(float((df.ff >= 0.85).mean()), 3),
                     p_vs_all=np.nan))
    for b in order:
        g = df[df[col] == b]
        if len(g) < 5 or g.slate_date.nunique() < 2:
            rows.append(dict(bucket=str(b), n=int(len(g)), dates=int(g.slate_date.nunique()),
                             median=np.nan, mean=np.nan, ci=[np.nan, np.nan], share_ge_085=np.nan, p_vs_all=np.nan))
            continue
        cb = cluster_boot(g.ff.values, g.slate_date.values, seed=SEED + 7)
        # difference vs rest
        rest = df[df[col] != b]
        if len(rest) >= 5:
            rng = np.random.default_rng(SEED + 8)
            gm = g.ff.values; rm = rest.ff.values
            gc = g.slate_date.values; rc = rest.slate_date.values
            gdf = pd.DataFrame({'v': gm, 'c': gc}); rdf = pd.DataFrame({'v': rm, 'c': rc})
            gsl = [x['v'].values for _, x in gdf.groupby('c')]; rsl = [x['v'].values for _, x in rdf.groupby('c')]
            diffs = []
            for _ in range(B):
                gs = np.concatenate([gsl[i] for i in rng.integers(0, len(gsl), len(gsl))]) if gsl else np.array([])
                rs = np.concatenate([rsl[i] for i in rng.integers(0, len(rsl), len(rsl))]) if rsl else np.array([])
                if len(gs) and len(rs):
                    diffs.append(gs.mean() - rs.mean())
            diff = float(g.ff.mean() - rest.ff.mean())
            lo, hi = (np.percentile(diffs, 2.5), np.percentile(diffs, 97.5)) if diffs else (np.nan, np.nan)
            p = p_from_ci(diff, lo, hi)
        else:
            diff, lo, hi, p = np.nan, np.nan, np.nan, np.nan
        rows.append(dict(bucket=str(b), n=int(len(g)), dates=int(g.slate_date.nunique()),
                         median=round(float(g.ff.median()), 3), mean=round(float(g.ff.mean()), 3),
                         ci=[round(cb['lo'], 3), round(cb['hi'], 3)],
                         share_ge_085=round(float((g.ff >= 0.85).mean()), 3),
                         diff_vs_rest=round(diff, 3), diff_ci=[round(lo, 3), round(hi, 3)], p_vs_rest=p))
    return rows

rfq_ttt = rfq_bucket_table(rfq_main, 'ttt_b', ['<30m', '30-60m', '60-180m', '>180m'])
rfq_hour = rfq_bucket_table(rfq_main, 'hour_b', ['<12h', '12-14h', '15-16h', '>=17h'])
from scipy.stats import spearmanr
sp_ttt = spearmanr(rfq_main.time_to_tip_min.fillna(rfq_main.time_to_tip_min.median()), rfq_main.ff, nan_policy='omit')
sp_hour = spearmanr(rfq_main.hour_pt.fillna(rfq_main.hour_pt.median()), rfq_main.ff, nan_policy='omit')
rfq_summary = dict(
    n_all=int(len(rfq)), n_main=int(len(rfq_main)), n_holdout=int(len(rfq_hold)),
    holdout_dates=sorted(HOLDOUT_DATES),
    holdout_median_ff=round(float(rfq_hold.ff.median()), 3) if len(rfq_hold) else None,
    holdout_n=int(len(rfq_hold)),
    main_median_ff=round(float(rfq_main.ff.median()), 3),
    main_dates=int(rfq_main.slate_date.nunique()),
    ttt_range=[float(rfq_main.time_to_tip_min.min()), float(rfq_main.time_to_tip_min.max())] if rfq_main.time_to_tip_min.notna().any() else None,
    spearman_ttt=[float(sp_ttt.statistic), float(sp_ttt.pvalue)],
    spearman_hour=[float(sp_hour.statistic), float(sp_hour.pvalue)],
    won_counts={str(k): int(v) for k, v in rfq.won.value_counts(dropna=False).items()},
    pnl_sum=round(float(rfq.pnl.sum()), 2), n_pnl=int(rfq.pnl.notna().sum()),
    ttt_buckets=rfq_ttt, hour_buckets=rfq_hour)

# ---------------------------------------------------------------- multiplicity
def add_q(rows, pkey_game, pkey_date, family, tag=None):
    tag = tag or family
    pg = [r.get(pkey_game, np.nan) for r in rows]
    pdv = [r.get(pkey_date, np.nan) for r in rows]
    qg = bh(pg); hg = holm(pg); qd = bh(pdv); hd = holm(pdv)
    for i, r in enumerate(rows):
        r['family'] = family
        r[f'q_game_{tag}'] = None if not np.isfinite(qg[i]) else round(float(qg[i]), 4)
        r[f'holm_game_{tag}'] = None if not np.isfinite(hg[i]) else round(float(hg[i]), 4)
        r[f'q_date_{tag}'] = None if not np.isfinite(qd[i]) else round(float(qd[i]), 4)
        r[f'holm_date_{tag}'] = None if not np.isfinite(hd[i]) else round(float(hd[i]), 4)

# Family 0: absolute bucket fee-adjusted ROI (both sides)
metrics['q_uf_game'] = np.nan; metrics['q_uf_date'] = np.nan
metrics['q_of_game'] = np.nan; metrics['q_of_date'] = np.nan
f0u = [i for i, r in enumerate(metrics.to_dict('records')) if np.isfinite(r.get('roi_uf_p_game', np.nan))]
f0o = [i for i, r in enumerate(metrics.to_dict('records')) if np.isfinite(r.get('roi_of_p_game', np.nan))]
_sub_u = [metrics.iloc[i].to_dict() for i in f0u]
_sub_o = [metrics.iloc[i].to_dict() for i in f0o]
add_q(_sub_u, 'roi_uf_p_game', 'roi_uf_p_date', 'F0a_abs_roi_under_fee', tag='F0a')
add_q(_sub_o, 'roi_of_p_game', 'roi_of_p_date', 'F0b_abs_roi_over_fee', tag='F0b')
for i, r in zip(f0u, _sub_u):
    metrics.at[i, 'q_uf_game'] = r.get('q_game_F0a') if r.get('q_game_F0a') is not None else np.nan
    metrics.at[i, 'q_uf_date'] = r.get('q_date_F0a') if r.get('q_date_F0a') is not None else np.nan
for i, r in zip(f0o, _sub_o):
    metrics.at[i, 'q_of_game'] = r.get('q_game_F0b') if r.get('q_game_F0b') is not None else np.nan
    metrics.at[i, 'q_of_date'] = r.get('q_date_F0b') if r.get('q_date_F0b') is not None else np.nan

# Family 1: early-vs-close Brier (fixed-line primary + as-listed), per sport/pooled, per bucket
f1 = [r for r in contrasts if np.isfinite(r.get('d_brier_p_game', np.nan))]
add_q(f1, 'd_brier_p_game', 'd_brier_p_date', 'F1_brier_early_vs_close', tag='F1')
# Family 2: fee ROI under-side difference
f2 = [r for r in contrasts if np.isfinite(r.get('d_roi_uf_p_game', np.nan))]
add_q(f2, 'd_roi_uf_p_game', 'd_roi_uf_p_date', 'F2_roi_under_early_vs_close', tag='F2')
# Family 3: NBA model tests
f3 = [r for r in model_tests if np.isfinite(r.get('brier_diff_p_game', np.nan))]
add_q(f3, 'brier_diff_p_game', 'brier_diff_p_date', 'F3_nba_model_vs_market', tag='F3')
f3b = [r for r in model_tests if np.isfinite(r.get('model_side_edge_p_game', np.nan))]
add_q(f3b, 'model_side_edge_p_game', 'model_side_edge_p_date', 'F3b_nba_model_side_edge', tag='F3b')
# Family 4: CLV
f4 = [r for r in clv_rows if r.get('metric', '').startswith('clv') and np.isfinite(r.get('p_game', np.nan))]
add_q(f4, 'p_game', 'p_date', 'F4_clv_price', tag='F4')
# Family 5: RFQ timing
f5 = [r for r in (rfq_ttt + rfq_hour) if np.isfinite(r.get('p_vs_rest', np.nan))]
add_q(f5, 'p_vs_rest', 'p_vs_rest', 'F5_rfq_timing', tag='F5')

# ---------------------------------------------------------------- verdict
edge_candidates = []
fix_candidates = []
notes = []
# absolute positive fee-adjusted ROI in any pregame bucket (family F0)
for r in metrics.to_dict('records'):
    if r['bucket'] == 'live':
        continue
    for side, qk, pik in [('under', 'q_uf_date', 'roi_uf_date_ci'), ('over', 'q_of_date', 'roi_of_date_ci')]:
        qv = r.get(qk)
        ci = r.get(pik)
        if qv is not None and ci and ci[0] is not None and np.isfinite(ci[0]) and ci[0] > 0 and qv <= 0.05:
            edge_candidates.append(dict(kind=f'abs_roi_{side}', framing=r['framing'], sport=r['sport'],
                                        bucket=r['bucket'], roi=r.get(f'roi_{side[0]}{"_uf" if side=="under" else "_of"}'),
                                        ci=ci, q=qv))
# early-vs-close fee ROI improvement (family F2)
season_sign = {}
for r in wf_rows:
    season_sign.setdefault((r['framing'], r['sport']), []).append(np.sign(r.get('d_roi_uf', np.nan)))
for r in f2:
    qv = r.get('q_date_F2'); qg = r.get('q_game_F2')
    ci_d, ci_g = r.get('d_roi_uf_date_ci'), r.get('d_roi_uf_game_ci')
    if (qv is not None and qv <= 0.05 and qg is not None and qg <= 0.05
            and ci_d and ci_g and ci_d[0] is not None and ci_d[0] > 0 and ci_g[0] > 0):
        signs = season_sign.get((r['framing'], r['sport']), season_sign.get((r['framing'], 'ALL'), []))
        consistent = len([x for x in signs if np.isfinite(x) and x > 0]) >= 2
        rec = dict(kind='early_vs_close_roi', framing=r['framing'], sport=r['sport'], contrast=r['contrast'],
                   n=r['n'], d_roi_uf=r['d_roi_uf'], ci_date=ci_d, ci_game=ci_g, q_date=qv,
                   early_roi=r.get('roi_uf_early'), close_roi=r.get('roi_uf_close'),
                   season_signs=[None if not np.isfinite(x) else float(x) for x in signs], consistent=consistent)
        if r.get('roi_uf_early', 0) > 0:
            edge_candidates.append(rec)
        elif consistent:
            fix_candidates.append(rec)
        else:
            notes.append(dict(kind='roi_improvement_not_season_consistent', **rec))
# CLV materiality gate: require |mean| >= 0.5pp, both cluster CIs same sign, q <= 0.05
for r in f4:
    qv = r.get('q_date_F4'); qg = r.get('q_game_F4')
    ci_d, ci_g = r.get('date_ci'), r.get('game_ci')
    if (qv is not None and qv <= 0.05 and qg is not None and qg <= 0.05
            and ci_d and ci_g and ci_d[0] is not None
            and abs(r.get('mean', 0)) >= 0.5 and ci_d[0] > 0 and ci_g[0] > 0):
        fix_candidates.append(dict(kind='clv', **{k: r[k] for k in ('contrast', 'metric', 'n', 'mean', 'date_ci', 'q_date')}))
    elif qv is not None and qv <= 0.05:
        notes.append(dict(kind='clv_below_materiality', contrast=r.get('contrast'), metric=r.get('metric'),
                          mean=r.get('mean'), q_date=qv))

verdict = 'NO EDGE'
if edge_candidates:
    verdict = 'EDGE'
elif fix_candidates:
    verdict = 'DEPLOYABLE FIX'
verdict_reasons = [f"edge_candidates={len(edge_candidates)}", f"fix_candidates={len(fix_candidates)}",
                   f"subthreshold_notes={len(notes)}"]

# ---------------------------------------------------------------- persist
summary = dict(
    task='FBQ-019 market timing regimes (open vs morning vs afternoon vs close vs live)',
    generated=time.strftime('%Y-%m-%d %H:%M:%S'),
    seed=SEED, bootstrap_reps=B,
    inputs=dict(odds_hist='data/odds_hist.db (read-only URI mode=ro; tables: events, ledger, prop_lines, runs)',
                nba_legs='sharp_legs.parquet', nfl_legs='fbq006_nfl_props_dataset.parquet',
                nhl_legs='fbq013/nhl_legs.parquet + odds_hist name map', rfq='rfq_fills.csv'),
    inventory=inv,
    buckets=dict(open='>=18h pregame', morn='6-18h', aft='1-6h', close='0-1h (reference)', live='post-commence'),
    coverage={f'{r["framing"]}|{r["sport"]}|{r["bucket"]}': dict(n=r['n'], games=r['games'], dates=r['dates'])
              for r in metrics.to_dict('records')},
    bucket_metrics=[{k: (v.tolist() if isinstance(v, np.ndarray) else v) for k, v in r.items()} for r in metrics.to_dict('records')],
    price_diagnostics=price_diagnostics,
    season_metrics=season_metrics,
    contrasts=contrasts,
    season_walkforward=wf_rows,
    nba_model_tests=model_tests,
    nba_model_tests_by_season=model_tests_season,
    clv=clv_rows,
    live_tests=live_tests,
    rfq=rfq_summary,
    multiplicity=dict(
        F1_brier_early_vs_close=len(f1), F2_roi_under_early_vs_close=len(f2),
        F3_nba_model_vs_market=len(f3), F3b_nba_model_side_edge=len(f3b),
        F4_clv_price=len(f4), F5_rfq_timing=len(f5)),
    verdict=verdict,
    verdict_reasons=verdict_reasons,
    edge_candidates=edge_candidates,
    fix_candidates=fix_candidates,
    subthreshold_notes=notes,
)
with open(OUT + 'fbq019_open_close_live_regimes.json', 'w') as f:
    json.dump(san(summary), f, indent=1, default=str)

pd.DataFrame(metrics).to_csv(OUT + 'fbq019_panel_summary.csv', index=False)
pd.DataFrame(contrasts).to_csv(OUT + 'fbq019_contrasts.csv', index=False)
pd.DataFrame(season_metrics).to_csv(OUT + 'fbq019_season_metrics.csv', index=False)
pd.DataFrame([{k: v for k, v in r.items() if not isinstance(v, (list, dict))} for r in clv_rows]).to_csv(OUT + 'fbq019_clv.csv', index=False)
pd.DataFrame(rfq_ttt + rfq_hour).to_csv(OUT + 'fbq019_rfq_timing.csv', index=False)
with open(OUT + 'fbq019_build.log', 'w') as f:
    f.write('\n'.join(log_lines) + f'\n\nelapsed {time.time()-t0:.1f}s\n')
log('done', round(time.time() - t0, 1), 's; verdict', verdict)
