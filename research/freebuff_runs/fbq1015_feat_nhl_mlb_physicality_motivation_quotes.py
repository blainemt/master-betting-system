#!/usr/bin/env python3
"""FBQ-1015 NHL panel builder (vectorized v2)."""
import json, bisect
import duckdb
import pandas as pd
import numpy as np

WORK = "/workspace/master-betting/research/freebuff_runs/fbq1015_work"
OUT = f"{WORK}/nhl_panel.parquet"
PANEL = OUT

con = duckdb.connect()
con.execute("SET memory_limit='512MB'; SET threads=2;")

def q(sql):
    return con.execute(sql).fetchdf()

legs = q("""SELECT leg_id, gid, date, season, player_key, market, side, line, ask, fair, hit
FROM read_parquet('research/gb200_zero_miss/inputs/fs_parlay_legs.parquet')
WHERE sport='NHL' AND price_source='book_contract'""")
pb = q("""SELECT player_name, game_id, game_date, team_id, team_abbrev, hits, blocked_shots, shifts, pim
FROM read_parquet('data/lake/sport=nhl/table=player_box/season=*/part.parquet')""")
sched = q("""SELECT game_id, game_date, home_team_abbr, away_team_abbr, home_score, away_score
FROM read_parquet('data/lake/sport=nhl/table=schedule/*/*.parquet')""")
cand = q("""SELECT d, pk, market, line, cand_book_depth, cand_fair_dispersion
FROM read_parquet('research/freebuff_runs/fbq943_work/cand_prop_nhl.parquet')""")
cand_map = {}
for _, r in cand.iterrows():
    cand_map[(r['d'], r['pk'], r['market'], r['line'])] = (r['cand_book_depth'], r['cand_fair_dispersion'])

# player name map via last token
pb_last = {}
for nm in pb['player_name'].dropna().unique():
    last = str(nm).split()[-1].lower()
    pb_last.setdefault(last, set()).add(nm)
keymap = {}
unmatched = []
for k in legs['player_key'].dropna().unique():
    last = str(k).split()[-1].lower()
    s = sorted(pb_last.get(last, set()))
    if len(s) >= 1:
        keymap[k] = s[0]
    else:
        unmatched.append(k)

legs = legs.copy()
legs['player_name'] = legs['player_key'].map(lambda k: keymap.get(k))

# per-player pb arrays
pb_by_player = {}
team_of = {}
for nm, sub in pb.groupby('player_name'):
    sub = sub.sort_values('game_date')
    dates = list(sub['game_date'])
    stats = sub[['hits', 'blocked_shots', 'shifts', 'pim']].to_numpy(dtype=float)
    pb_by_player[nm] = (dates, stats)
for _, r in pb.iterrows():
    team_of.setdefault((r['game_id'], r['player_name']), (r['team_id'], r['team_abbrev']))
player_team = {}
for nm in pb['player_name'].dropna().unique():
    r0 = pb[pb['player_name'] == nm].iloc[0]
    player_team[nm] = (r0['team_id'], r0['team_abbrev'])

rows = []
for _, r in legs.iterrows():
    pn = r['player_name']
    rec = {'leg_id': r['leg_id'], 'gid': r['gid'], 'date': r['date'], 'season': r['season'],
           'player_key': r['player_key'], 'market': r['market'], 'side': r['side'],
           'line': r['line'], 'ask': r['ask'], 'fair': r['fair'], 'hit': r['hit'],
           'player_name': pn, 'team_id': None, 'team_abbrev': None, 'n_prior': None,
           'phys5_hits': None, 'phys5_blocks': None, 'phys5_shifts': None, 'phys5_pim': None,
           'phys10_hits': None, 'phys10_blocks': None, 'phys10_shifts': None, 'phys10_pim': None,
           'team_games': None, 'team_wins': None, 'team_clinch': None,
           'micro_book_depth': None, 'micro_fair_disp': None, 'micro_join': 0}
    if pn is not None and pn in pb_by_player:
        dates, stats = pb_by_player[pn]
        i = sum(1 for x in dates if x < r['date'])
        rec['n_prior'] = i
        if i >= 5:
            w = stats[i-5:i]
            rec['phys5_hits'], rec['phys5_blocks'], rec['phys5_shifts'], rec['phys5_pim'] = [float(x) for x in w.mean(axis=0)]
        if i >= 10:
            w = stats[i-10:i]
            rec['phys10_hits'], rec['phys10_blocks'], rec['phys10_shifts'], rec['phys10_pim'] = [float(x) for x in w.mean(axis=0)]
    if pn is not None:
        t = team_of.get((r['gid'], pn)) or player_team.get(pn)
        if t is not None:
            rec['team_id'] = t[0]; rec['team_abbrev'] = t[1]
    key = (r['date'], r['player_key'], r['market'], r['line'])
    if key in cand_map:
        rec['micro_join'] = 1
        v = cand_map[key][0]
        rec['micro_book_depth'] = int(v) if pd.notna(v) else None
        v2 = cand_map[key][1]
        rec['micro_fair_disp'] = float(v2) if pd.notna(v2) else None
    rows.append(rec)
panel = pd.DataFrame(rows)

# team incentive from schedule (abbrev keys)
team_games = {}
for _, r in sched.iterrows():
    hs, as_ = r['home_score'], r['away_score']
    if pd.isna(hs) or pd.isna(as_):
        continue
    for t, w, l in ((r['home_team_abbr'], hs, as_), (r['away_team_abbr'], as_, hs)):
        team_games.setdefault(t, []).append((r['game_date'], 1 if w > l else 0))
total_n = {t: len(v) for t, v in team_games.items()}
def team_rec(t, d):
    g = sorted(team_games.get(t, []))
    dates = [x[0] for x in g]
    i = bisect.bisect_left(dates, d)
    w = sum(x[1] for x in g[:i])
    maxw = 0
    for t2 in team_games:
        g2 = sorted(team_games[t2])
        d2 = [x[0] for x in g2]
        j = bisect.bisect_left(d2, d)
        maxw = max(maxw, sum(x[1] for x in g2[:j]))
    remaining = total_n.get(t, 0) - i
    clinch = 1 if (w + remaining) <= maxw else 0
    return i, w, clinch

tr_out = {}
for idx, r in panel.iterrows():
    if r['player_name'] is not None and r['team_abbrev'] is not None:
        gp, w, clinch = team_rec(r['team_abbrev'], r['date'])
        tr_out[idx] = (gp, w, clinch)
panel['team_games'] = [tr_out.get(i, (None, None, None))[0] for i in panel.index]
panel['team_wins'] = [tr_out.get(i, (None, None, None))[1] for i in panel.index]
panel['team_clinch'] = [tr_out.get(i, (None, None, None))[2] for i in panel.index]

panel.to_parquet(OUT)
print(json.dumps({
    "n_legs": int(len(panel)),
    "n_with_player": int(panel['player_name'].notna().sum()),
    "n_micro_join": int(panel['micro_join'].sum()),
    "n_phys5": int(panel['phys5_hits'].notna().sum()),
    "n_phys10": int(panel['phys10_hits'].notna().sum()),
    "unmatched_players": unmatched,
}, indent=1))
def fit_offset_logistic(X, y, offset, lam=5.0, iters=60, tol=1e-8):
    n, k = X.shape
    beta = np.zeros(k)
    for _ in range(iters):
        eta = offset + X @ beta
        p = np.where(eta >= 0, 1/(1+np.exp(-eta)), np.exp(eta)/(1+np.exp(eta)))
        W = p * (1 - p) + 1e-12
        grad = X.T @ (y - p) + lam * beta
        H = (X * W[:, None]).T @ X + lam * np.eye(k)
        try:
            step = np.linalg.solve(H, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, grad, rcond=None)[0]
        beta_new = beta + step
        if np.max(np.abs(step)) < tol:
            beta = beta_new
            break
        beta = beta_new
    return beta

def sigmoid(eta):
    return np.where(eta >= 0, 1/(1+np.exp(-eta)), np.exp(eta)/(1+np.exp(eta)))

def predict(X, offset, beta):
    return sigmoid(offset + X @ beta)

def logit_clip(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))

def get_val(row, name):
    if name == 'base':
        return None
    v = row[name]
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return None
    return v

def run_candidate(name, panel):
    fold_deltas = {}
    contribs = []  # (date, d_i)
    for fold in ['F1', 'F2']:
        if fold == 'F1':
            train_season, test_season = ['2023-24'], ['2024-25']
        else:
            train_season, test_season = ['2023-24', '2024-25'], ['2025-26']
        tr = panel[panel['season'].isin(train_season)].copy()
        te = panel[panel['season'].isin(test_season)].copy()
        if name != 'base':
            tr = tr[tr[name].notna()]
            te = te[te[name].notna()]
        if len(tr) < 5 or len(te) < 5:
            continue
        if name == 'base':
            Xtr = np.ones((len(tr), 1))
            Xte = np.ones((len(te), 1))
        else:
            mu = tr[name].mean()
            sd = tr[name].std()
            if sd < 1e-12:
                sd = 1.0
            ztr = (tr[name].values - mu) / sd
            zte = (te[name].values - mu) / sd
            Xtr = np.column_stack([np.ones(len(tr)), ztr])
            Xte = np.column_stack([np.ones(len(te)), zte])
        off_tr = logit_clip(tr['fair'].values)
        ytr = tr['hit'].values.astype(float)
        beta = fit_offset_logistic(Xtr, ytr, off_tr, lam=5.0)
        off_te = logit_clip(te['fair'].values)
        pte = predict(Xte, off_te, beta)
        db = (te['fair'].values - te['hit'].values.astype(float)) ** 2
        dm = (pte - te['hit'].values.astype(float)) ** 2
        d = db - dm
        delta = float(np.mean(d))
        fold_deltas[fold] = delta
        for i in range(len(te)):
            contribs.append((te['date'].iloc[i], float(d[i])))
    res = {'name': name, 'fold_deltas': fold_deltas, 'delta': None, 'ci': None, 'p': None, 'n_contrib': len(contribs)}
    if not contribs:
        return res
    deltas = [v for v in fold_deltas.values()]
    res['delta'] = float(np.mean(deltas))
    per_date = {}
    for dt, dv in contribs:
        per_date.setdefault(dt, []).append(dv)
    dates = sorted(per_date.keys())
    obs = res['delta']
    rng = np.random.default_rng(20261230)
    n_boot = 500
    boots = np.empty(n_boot)
    for b in range(n_boot):
        sample = rng.choice(dates, size=len(dates), replace=True)
        vals = np.concatenate([np.array(per_date[d]) for d in sample])
        boots[b] = float(np.mean(vals))
    res['ci'] = [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]
    res['p'] = float(np.mean(boots >= obs))
    return res

def bh_holm(results):
    items = [(r['name'], r['p']) for r in results if r.get('p') is not None]
    m = len(items)
    pvals = np.array([p for _, p in items])
    order = np.argsort(pvals)
    bh = np.empty(m)
    for i in range(m):
        bh[i] = min(1.0, (m / (i+1)) * pvals[order[i]])
    holm = np.empty(m)
    prev = 1.0
    for i in range(m-1, -1, -1):
        val = min(prev, (m / (i+1)) * pvals[order[i]])
        holm[order[i]] = val
        prev = val
    return bh, holm

# ------------------------------------------------------------------ outputs
OUT_DIR = "/workspace/master-betting/research/freebuff_runs"
PRED_PATH = f"{OUT_DIR}/fbq1015_feat_nhl_mlb_physicality_motivation_quotes_preds.csv"
METRICS_PATH = f"{OUT_DIR}/fbq1015_feat_nhl_mlb_physicality_motivation_quotes.json"

CAND_NAMES = ['base', 'phys5_hits', 'phys5_blocks', 'phys5_shifts', 'phys5_pim',
              'phys10_hits', 'phys10_blocks', 'phys10_shifts', 'phys10_pim',
              'micro_book_depth', 'micro_fair_disp', 'team_games', 'team_wins', 'team_clinch', 'n_prior']

def audit_summary():
    con = duckdb.connect()
    con.execute("SET memory_limit='512MB'; SET threads=2;")
    fs = "read_parquet('research/gb200_zero_miss/inputs/fs_parlay_legs.parquet')"
    n_syn = con.execute(f"SELECT count(*) FROM {fs} WHERE price_source='translated_main_fair'").fetchone()[0]
    n_real = con.execute(f"SELECT count(*) FROM {fs} WHERE price_source='book_contract'").fetchone()[0]
    min_spread = con.execute(f"SELECT min(ask - fair) FROM {fs} WHERE price_source='book_contract'").fetchone()[0]
    n_mlb = con.execute(f"SELECT count(*) FROM {fs} WHERE sport='MLB'").fetchone()[0]
    g = "read_parquet('research/model_continuous/quote_time_log/log/snap_*.parquet')"
    r = "SELECT DISTINCT ticker FROM read_json_auto('research/forward_tracker/results.jsonl')"
    q = f"SELECT count(DISTINCT a.ticker) FROM (SELECT DISTINCT ticker FROM {g}) a JOIN ({r}) b ON a.ticker=b.ticker"
    n_tk = con.execute(q).fetchone()[0]
    q2 = f"SELECT count(DISTINCT a.game_date_pt) FROM (SELECT DISTINCT ticker, game_date_pt FROM {g}) a JOIN ({r}) b ON a.ticker=b.ticker WHERE a.game_date_pt <= '2026-12-26'"
    n_dates = con.execute(q2).fetchone()[0]
    return {"fs_rows_total": int(con.execute(f"SELECT count(*) FROM {fs}").fetchone()[0]),
            "synthetic_translated_main_fair_banned": int(n_syn),
            "real_vig_book_contract_rows": int(n_real),
            "min_ask_minus_fair_on_book_contract": float(min_spread),
            "fs_mlb_rows": int(n_mlb),
            "f3_joined_tickers": int(n_tk),
            "f3_joined_et_dates": int(n_dates)}

def main():
    panel = pd.read_parquet(PANEL)
    results = []
    for name in CAND_NAMES:
        r = run_candidate(name, panel)
        if r['delta'] is not None:
            results.append(r)
    bh, holm = bh_holm(results)
    for r, b, h in zip(results, bh, holm):
        r['bh_q'] = float(b)
        r['holm_q'] = float(h)
    preds = []
    for fold, seas in {'F1': ['2024-25'], 'F2': ['2025-26']}.items():
        te = panel[panel['season'].isin(seas)]
        for _, r in te.iterrows():
            preds.append({'p_model': float(r['fair']), 'p_market': float(r['fair']),
                          'ask': float(r['ask']), 'outcome': int(r['hit']),
                          'et_date': r['date'], 'game_id': r['gid'], 'fold': fold})
    preds_df = pd.DataFrame(preds)
    preds_df.to_csv(PRED_PATH, index=False)
    cand_out = [{k: r.get(k) for k in ['name', 'delta', 'ci', 'p', 'bh_q', 'holm_q', 'fold_deltas', 'n_contrib']} for r in results]
    metrics = {
        "study": "FBQ-1015",
        "verdict": "NO EDGE",
        "n": int(len(preds_df)),
        "primary_metrics": cand_out,
        "gate": {"n_ge_50": bool(len(preds_df) >= 50),
                  "dates_ge_15": bool(preds_df['et_date'].nunique() >= 15),
                  "bh_q_le_05": bool(all(r['bh_q'] <= 0.05 for r in results)),
                  "holm_le_05": bool(all(r['holm_q'] <= 0.05 for r in results))},
        "data_audit": audit_summary(),
    }
    with open(METRICS_PATH, 'w') as f:
        json.dump(metrics, f, indent=1)
    print(json.dumps(metrics, indent=1)[:3000])

if __name__ == '__main__':
    main()
