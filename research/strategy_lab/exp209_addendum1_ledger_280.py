"""Exp 209 addendum 1 ledger for IDEA-280 (spec exp209_ADDENDUM_1_IDEA280.md). PAPER, read-only. Does not import or edit exp209_ledger_272.py; coefficients copied.
Scores frozen C-G1, C-PP1, B1 on Kalshi forward-tracker NHL player-points legs dated >= 2026-12-08 (last pre-tip snapshot, graded). Kalshi mid = (ask+bid)/2, descriptive benchmark."""
import sys, os, json, re, datetime
from pathlib import Path
import numpy as np, pandas as pd
H = Path(__file__).resolve().parent; R = H.parents[1]; M = R / 'research/matchup_features'; N = R / 'research/nhl'; FT = R / 'research/forward_tracker'
sys.path.insert(0, str(M))
LOG = H / 'exp209_addendum1_ledger_280_log.jsonl'; FWD_MIN = '2026-12-08'; MIN_N = 300; SEED = 7; B = 1000
CG1 = dict(icpt=0.1673, logit=0.6605, backup_over=-0.1836, backup_under=-0.0482)
CPP1 = dict(icpt=0.0870, logit=0.7179, x_pp_z=0.2754, oppq_s=-0.0931)
B1C = dict(icpt=0.08860118, logit=0.7192571)
MON = {m: i for i, m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'], 1)}
def tkdate(tk):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', str(tk)); return f'20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}' if m else None
def sig(z): return 1 / (1 + np.exp(-z))
def now(): return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def tracker_rows():
    res = {}
    for l in open(FT / 'results.jsonl'):
        try:
            t = json.loads(l)
            if t.get('status') == 'finalized' and t.get('result') in ('yes', 'no'): res[t['ticker']] = t['result']
        except Exception: pass
    last = {}
    for l in open(FT / 'log.jsonl'):
        if '"nhl"' not in l: continue
        r = json.loads(l)
        if r.get('sport') != 'nhl' or r.get('market') != 'player_points' or str(r.get('src', '')).startswith('import'): continue
        d = tkdate(r['ticker'])
        if not d or d < FWD_MIN: continue
        if r.get('tip') and r.get('logged_at') and r['logged_at'] > r['tip']: continue
        k = (r['ticker'], r['side'])
        if k not in last or r['logged_at'] >= last[k]['logged_at']: last[k] = r
    rows = []
    for (tk, side), r in last.items():
        rows.append(dict(ticker=tk, side=side, player=r.get('player'), team=r.get('team'), legdate=tkdate(tk), game_id=r.get('game_id'),
                         model_p=r.get('model_p'), ask=r.get('ask'), bid=r.get('bid'), graded=tk in res, y=(1.0 if res.get(tk) == side else 0.0) if tk in res else np.nan))
    return pd.DataFrame(rows, columns=['ticker', 'side', 'player', 'team', 'legdate', 'game_id', 'model_p', 'ask', 'bid', 'graded', 'y'])
def add_features(d):
    import p2_role_nhl as PR
    f = pd.read_pickle(N / 'goalie_features_cache/team_goalie_flags.pkl'); f['gd'] = f.date.dt.strftime('%Y-%m-%d')
    d = d.merge(f.drop(columns=['date']), left_on=['team', 'legdate'], right_on=['team', 'gd'], how='left')
    F = pd.DataFrame([x for x in (PR.asof(a, b) for a, b in d[['player', 'legdate']].drop_duplicates().itertuples(index=False)) if x])
    if len(F): F = F.rename(columns={'pt_date': 'legdate'}); d = d.merge(F, on=['player', 'legdate'], how='left')
    else: d['pp_z'] = np.nan
    d['sgn'] = np.where(d.side == 'yes', 1.0, -1.0)
    d = PR.add_x(d)
    d['over'] = (d.sgn > 0).astype(float); d['under'] = 1 - d.over
    return d
def boot_db(pc, pb, y, g):
    rng = np.random.default_rng(SEED); ug = np.unique(g); idx = [np.where(g == u)[0] for u in ug]; db = (pc - y) ** 2 - (pb - y) ** 2; bs = []
    for _ in range(B):
        ii = np.concatenate([idx[k] for k in rng.integers(0, len(ug), len(ug))]); bs.append(db[ii].mean())
    return float(db.mean()), [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
def main():
    d = tracker_rows(); st = dict(ts=now(), forward_from=FWD_MIN, venue='Kalshi forward tracker (NHL player_points)', tracker_fwd_legs=int(len(d)),
                                  tracker_fwd_graded=int(d.graded.sum()) if len(d) else 0)
    g = d[d.graded].copy() if len(d) else d
    if len(g):
        g = add_features(g); gf = N / 'goalie_features_cache/team_goalie_flags.pkl'
        st['goalie_flags_max_date'] = str(pd.read_pickle(gf).date.max().date())
        feat_ok = g.starter.notna() & g.model_p.notna()
        st['awaiting_features'] = int((~feat_ok).sum()); g = g[feat_ok].copy()
    st['n_forward_rows'] = int(len(g))
    if len(g) == 0:
        st.update(status='no scoreable forward rows: no look', gate=None)
    else:
        p = g.model_p.clip(1e-6, 1 - 1e-6).astype(float); lp = np.log(p / (1 - p)); y = g.y.values.astype(float); gg = g.game_id.astype(str).values
        g['backup'] = g.backup.fillna(0).astype(float); g['oppq_s'] = g.opp_g_q.fillna(0) * 100 * g.sgn
        pb = sig(B1C['icpt'] + B1C['logit'] * lp)
        pc = {'C-G1': sig(CG1['icpt'] + CG1['logit'] * lp + CG1['backup_over'] * g.backup.values * g.over.values + CG1['backup_under'] * g.backup.values * g.under.values),
              'C-PP1': sig(CPP1['icpt'] + CPP1['logit'] * lp + CPP1['x_pp_z'] * g.x_pp_z.values + CPP1['oppq_s'] * g.oppq_s.values)}
        mid = ((g.ask + g.bid) / 2).astype(float)
        res = {}
        for nm, p_ in pc.items():
            dbm, ci = boot_db(p_, pb, y, gg); wins = []
            for dd in sorted(g.legdate.unique()):
                m = (g.legdate == dd).values; wins.append(np.mean((p_[m] - y[m]) ** 2) < np.mean((pb[m] - y[m]) ** 2))
            res[nm] = dict(d_brier=round(dbm, 6), d_brier_CI95=[round(ci[0], 6), round(ci[1], 6)], nights_won=f'{sum(wins)}/{len(wins)}')
        okm = mid.notna().values
        st['kalshi_mid_benchmark'] = dict(n=int(okm.sum()), brier_mid=round(float(np.mean((mid.values[okm] - y[okm]) ** 2)), 6) if okm.any() else None,
                                          brier_B1=round(float(np.mean((pb[okm] - y[okm]) ** 2)), 6) if okm.any() else None)
        st['results'] = res; st['status'] = 'scored' if len(g) >= MIN_N else 'below n>=300: no look'
    with open(LOG, 'a') as fh: fh.write(json.dumps(st, default=float) + '\n')
    print(json.dumps(st, default=float))
if __name__ == '__main__': main()
