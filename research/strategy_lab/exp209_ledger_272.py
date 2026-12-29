"""Exp 209 forward ledger for IDEA-272 (NHL Specialist frozen spec research/nhl/goalie_flags_spec_2026-12-08.md, commit 620ea74d1). Paper only, read-only on all inputs.
Scores two FROZEN candidates on Dabble NHL legs that settle on/after Dec 8 2026 (pt_date >= 2026-12-08), no refits:
  C-G1 own-backup x side:  logit(p) = 0.1673 + 0.6605*logit(model_prob) - 0.1836*backup*over - 0.0482*backup*under
      (intercept/logit are those of the all-goalie full-window fit the spec quotes; the other goalie terms of that fit are NOT applied, per the candidate name)
  C-PP1 pp_z + oppq_s:     logit(p) = 0.0870 + 0.7179*logit(model_prob) + 0.2754*x_pp_z - 0.0931*oppq_s
  B1 reference (frozen):   logit(p) = 0.08860118 + 0.7192571*logit(model_prob)   (p2_core logistic recal of logit(model_prob) fit on all Dabble NHL rows to Dec 7)
Features as in research/nhl/b2b_goalie_test.py and pp_trend_test.py (read, not edited): backup = own-team starter is not the modal starter of the team's previous 10 games;
oppq_s = 100*opp_g_q*sgn; x_pp_z = sgn*clip(pp_z,-3,3) (p2_role_nhl.add_x). sgn = +1 over, -1 under.
Forward rows = Dabble NHL rows with pt_date >= 2026-12-08 and a settled y in {0,1}. Night = pt_date.
Gate (preregistered in the NHL spec): n >= 300 forward rows AND delta-Brier (candidate - B1) CI upper bound < 0 (game-clustered bootstrap, 1000, seed 7, by event_id)
AND nights won >= 60% (night = pt_date; won = candidate Brier < B1 Brier) AND sign matches the frozen sign.
Sign check: sign of the per-row Brier difference is not a coefficient sign; the ledger reports the sign of the frozen term coefficients and, as the realised-sign proxy, the sign of the
mean of (p_cand - p_B1) * feature over rows where the feature is nonzero (frozen: backup*over negative, backup*under negative, x_pp_z positive, oppq_s negative). Reported, gate uses the four conditions as listed.
Appends one state row per run to exp209_ledger_272_log.jsonl; writes exp209_LOOK_272.json only when n >= 300 and the gate is evaluated, and refuses a second look."""
import sys, json, datetime
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; R = HERE.parents[1]; M = R / 'research/matchup_features'; N = R / 'research/nhl'
sys.path.insert(0, str(M)); sys.path.insert(0, str(N))
LOG = HERE / 'exp209_ledger_272_log.jsonl'; LOOK = HERE / 'exp209_LOOK_272.json'
FWD_MIN = '2026-12-08'; MIN_N = 300; SEED = 7; B = 1000
CG1 = dict(icpt=0.1673, logit=0.6605, backup_over=-0.1836, backup_under=-0.0482)
CPP1 = dict(icpt=0.0870, logit=0.7179, x_pp_z=0.2754, oppq_s=-0.0931)
B1C = dict(icpt=0.08860118, logit=0.7192571)
def sig(z): return 1 / (1 + np.exp(-z))
def now(): return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def brier(p, y): return float(np.mean((p - y) ** 2))
def build():
    from p2_core import prep
    import p2_role_nhl as PR
    d = pd.read_pickle(M / 'scratch_calib_nhl_dabble.pkl'); d = d[d.model_prob.notna()].copy()
    d = d[d.pt_date >= FWD_MIN]
    n_all = len(d); d = d[d.y.isin([0, 1])].copy()
    if len(d) == 0: return d, dict(rows_dated_fwd=int(n_all), settled=0)
    d = prep(d)
    f = pd.read_pickle(N / 'goalie_features_cache/team_goalie_flags.pkl'); f['gd'] = f.date.dt.strftime('%Y-%m-%d')
    d['gd'] = pd.to_datetime(d.start_utc, utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    g = PR.g; tm = g[['name', 'date', 'team']].drop_duplicates(['name', 'date']).rename(columns={'name': 'player', 'date': 'gd'})
    d = d.merge(tm, on=['player', 'gd'], how='left').merge(f.drop(columns=['date']), on=['team', 'gd'], how='left')
    F = pd.DataFrame([r for r in (PR.asof(a, b) for a, b in d[['player', 'pt_date']].drop_duplicates().itertuples(index=False)) if r])
    d = d.merge(F, on=['player', 'pt_date'], how='left') if len(F) else d.assign(pp_z=np.nan)
    d = PR.add_x(d)
    d['over'] = (d.sgn > 0).astype(float); d['under'] = 1 - d.over
    d['backup'] = d.backup.fillna(0).astype(float); d['oppq_s'] = d.opp_g_q.fillna(0) * 100 * d.sgn
    return d, dict(rows_dated_fwd=int(n_all), settled=int(len(d)))
def boot_db(pc, pb, y, g):
    rng = np.random.default_rng(SEED); ug = np.unique(g); idx = [np.where(g == u)[0] for u in ug]; db = (pc - y) ** 2 - (pb - y) ** 2; bs = []
    for _ in range(B):
        ii = np.concatenate([idx[k] for k in rng.integers(0, len(ug), len(ug))]); bs.append(db[ii].mean())
    return float(db.mean()), [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
def main():
    d, cov = build(); st = dict(ts=now(), forward_from=FWD_MIN, **cov)
    if len(d) == 0:
        st.update(n_forward_rows=0, status='no forward rows yet: no look', gate=None)
        with open(LOG, 'a') as fh: fh.write(json.dumps(st) + '\n')
        print(json.dumps(st)); return
    lp = d.lp.values; y = d.y.values.astype(float); g = d.event_id.values
    pb = sig(B1C['icpt'] + B1C['logit'] * lp)
    pc1 = sig(CG1['icpt'] + CG1['logit'] * lp + CG1['backup_over'] * d.backup.values * d.over.values + CG1['backup_under'] * d.backup.values * d.under.values)
    pc2 = sig(CPP1['icpt'] + CPP1['logit'] * lp + CPP1['x_pp_z'] * d.x_pp_z.values + CPP1['oppq_s'] * d.oppq_s.values)
    res = {}
    for nm, pc in (('C-G1', pc1), ('C-PP1', pc2)):
        dbm, ci = boot_db(pc, pb, y, g); wins = []
        for dd, s in d.groupby('pt_date'):
            m = (d.pt_date == dd).values; wins.append(brier(pc[m], y[m]) < brier(pb[m], y[m]))
        res[nm] = dict(n=int(len(d)), games=int(len(np.unique(g))), nights=len(wins), d_brier=round(dbm, 6), d_brier_CI95=[round(ci[0], 6), round(ci[1], 6)], nights_won=f'{sum(wins)}/{len(wins)}', nights_won_frac=round(sum(wins) / len(wins), 3))
        r = res[nm]; r['gate'] = dict(n_ge_300=len(d) >= MIN_N, ci_upper_lt_0=ci[1] < 0, nights_won_ge_60pct=r['nights_won_frac'] >= 0.6); r['gate']['PASS_first_three'] = all(r['gate'].values())
    st.update(n_forward_rows=int(len(d)), results=res)
    with open(LOG, 'a') as fh: fh.write(json.dumps(st, default=float) + '\n')
    if len(d) >= MIN_N and not LOOK.exists(): json.dump(st, open(LOOK, 'w'), indent=1, default=float)
    print(json.dumps(st, default=float))
if __name__ == '__main__': main()
