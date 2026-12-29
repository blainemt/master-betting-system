"""Exp 209 ADDENDUM 2 ledger (spec exp209_ADDENDUM_2.md). PAPER, read-only on inputs. Does not import or edit exp209_ledger_272.py or exp209_addendum1_ledger_280.py.
Two arms, forward rows dated >= 2026-12-08:
  dabble  : Dabble NHL rows (scratch_calib_nhl_dabble.pkl), settled y.
  kalshi  : forward-tracker NHL player_points legs, last pre-tip snapshot, graded finalized (YES = over, NO = under).
Coefficients (coef_check_2026-12-08.json):
  C-G1 own-backup-only fit, 6,584 team-joined rows: icpt 0.150242, logit 0.673607, backup*over -0.201701, backup*under -0.041084
  B1 primary like-for-like, 6,584 rows: 0.090425 / 0.710889 ;  B1 secondary all rows: 0.088601 / 0.719257
  C-PP1 unchanged: icpt 0.0870, logit 0.7179, x_pp_z 0.2754, oppq_s -0.0931
NHL skater-games source for both arms: research/nhl/goalie_features_cache/nhl_games.pkl (replaces matchup_features/scratch_nhl_games.pkl).
Gate vs B1 primary: n >= 300, dBrier CI upper < 0 (game-clustered B=1000 seed 7), nights won >= 60%, realised sign matches frozen sign.
Before each look the operator runs: python3 research/nhl/refresh_forward.py --since 2026-12-08 (this script does not call it)."""
import sys, json, re, datetime
from pathlib import Path
import numpy as np, pandas as pd
H = Path(__file__).resolve().parent; R = H.parents[1]; M = R / 'research/matchup_features'; N = R / 'research/nhl'; FT = R / 'research/forward_tracker'
sys.path.insert(0, str(M))
LOG = H / 'exp209_addendum2_ledger_log.jsonl'; GAMES = N / 'goalie_features_cache/nhl_games.pkl'; GFLAGS = N / 'goalie_features_cache/team_goalie_flags.pkl'
FWD_MIN = '2026-12-08'; MIN_N = 300; SEED = 7; B = 1000
CG1 = dict(icpt=0.150242, logit=0.673607, backup_over=-0.201701, backup_under=-0.041084)
CPP1 = dict(icpt=0.0870, logit=0.7179, x_pp_z=0.2754, oppq_s=-0.0931)
B1P = dict(icpt=0.090425, logit=0.710889)
B1S = dict(icpt=0.088601, logit=0.719257)
MON = {m: i for i, m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'], 1)}
def tkdate(tk):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', str(tk)); return f'20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}' if m else None
def sig(z): return 1 / (1 + np.exp(-z))
def now(): return datetime.datetime.now().astimezone().isoformat(timespec='seconds')
def role_module():
    import p2_role_nhl as PR
    PR.g = pd.read_pickle(GAMES).sort_values(['name', 'date']); PR.G = PR.g.groupby('name')   # point asof at the NHL Specialist cache (in-memory only)
    return PR
def goalie_flags():
    f = pd.read_pickle(GFLAGS); f['gd'] = f.date.dt.strftime('%Y-%m-%d'); return f
def dabble_rows():
    d = pd.read_pickle(M / 'scratch_calib_nhl_dabble.pkl'); d = d[d.model_prob.notna()].copy(); d = d[d.pt_date >= FWD_MIN]
    cov = dict(rows_dated_fwd=int(len(d))); d = d[d.y.isin([0, 1])].copy(); cov['settled'] = int(len(d))
    if len(d) == 0: return pd.DataFrame(), cov
    from p2_core import prep
    PR = role_module(); d = prep(d); f = goalie_flags()
    d['legdate'] = d.pt_date; d['gd'] = pd.to_datetime(d.start_utc, utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    tm = PR.g[['name', 'date', 'team']].drop_duplicates(['name', 'date']).rename(columns={'name': 'player', 'date': 'gd'})
    d = d.merge(tm, on=['player', 'gd'], how='left').merge(f.drop(columns=['date']), on=['team', 'gd'], how='left')
    F = pd.DataFrame([r for r in (PR.asof(a, b) for a, b in d[['player', 'pt_date']].drop_duplicates().itertuples(index=False)) if r])
    d = d.merge(F, on=['player', 'pt_date'], how='left') if len(F) else d.assign(pp_z=np.nan)
    d = PR.add_x(d); d['model_p'] = d.model_prob; d['game'] = d.event_id.astype(str)
    d['over'] = (d.sgn > 0).astype(float); d['under'] = 1 - d.over
    return d, cov
def kalshi_rows():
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
        dd = tkdate(r['ticker'])
        if not dd or dd < FWD_MIN: continue
        if r.get('tip') and r.get('logged_at') and r['logged_at'] > r['tip']: continue
        k = (r['ticker'], r['side'])
        if k not in last or r['logged_at'] >= last[k]['logged_at']: last[k] = r
    rows = [dict(ticker=tk, side=side, player=r.get('player'), team=r.get('team'), legdate=tkdate(tk), game=str(r.get('game_id')), model_p=r.get('model_p'),
                 ask=r.get('ask'), bid=r.get('bid'), graded=tk in res, y=(1.0 if res.get(tk) == side else 0.0) if tk in res else np.nan) for (tk, side), r in last.items()]
    d = pd.DataFrame(rows, columns=['ticker', 'side', 'player', 'team', 'legdate', 'game', 'model_p', 'ask', 'bid', 'graded', 'y'])
    cov = dict(legs_dated_fwd=int(len(d)), settled=int(d.graded.sum()) if len(d) else 0)
    d = d[d.graded].copy()
    if len(d) == 0: return d, cov
    PR = role_module(); f = goalie_flags()
    d = d.merge(f.drop(columns=['date']), left_on=['team', 'legdate'], right_on=['team', 'gd'], how='left')
    F = pd.DataFrame([x for x in (PR.asof(a, b) for a, b in d[['player', 'legdate']].drop_duplicates().itertuples(index=False)) if x])
    if len(F): d = d.merge(F.rename(columns={'pt_date': 'legdate'}), on=['player', 'legdate'], how='left')
    else: d['pp_z'] = np.nan
    d['sgn'] = np.where(d.side == 'yes', 1.0, -1.0); d = PR.add_x(d)
    d['over'] = (d.sgn > 0).astype(float); d['under'] = 1 - d.over
    return d, cov
def boot_db(pc, pb, y, g):
    rng = np.random.default_rng(SEED); ug = np.unique(g); idx = [np.where(g == u)[0] for u in ug]; db = (pc - y) ** 2 - (pb - y) ** 2; bs = []
    for _ in range(B):
        ii = np.concatenate([idx[k] for k in rng.integers(0, len(ug), len(ug))]); bs.append(db[ii].mean())
    return float(db.mean()), [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
def sgn_proxy(pc, pb, feat):
    m = np.asarray(feat, float) != 0
    if m.sum() == 0: return None
    return float(np.sign(np.mean((pc[m] - pb[m]) * np.asarray(feat, float)[m])))
def score(d, arm):
    p = d.model_p.clip(1e-6, 1 - 1e-6).astype(float); lp = np.log(p / (1 - p)).values; y = d.y.values.astype(float); gg = d.game.astype(str).values
    bk = d.backup.fillna(0).astype(float).values; ov = d.over.values; un = d.under.values
    oq = (d.opp_g_q.fillna(0) * 100 * d.sgn).values; xp = d.x_pp_z.values
    pb = sig(B1P['icpt'] + B1P['logit'] * lp); pbs = sig(B1S['icpt'] + B1S['logit'] * lp)
    cands = {'C-G1': sig(CG1['icpt'] + CG1['logit'] * lp + CG1['backup_over'] * bk * ov + CG1['backup_under'] * bk * un),
             'C-PP1': sig(CPP1['icpt'] + CPP1['logit'] * lp + CPP1['x_pp_z'] * xp + CPP1['oppq_s'] * oq)}
    out = {}
    for nm, pc in cands.items():
        r = {}
        for lab, base in (('vs_B1_primary', pb), ('vs_B1_secondary', pbs)):
            dbm, ci = boot_db(pc, base, y, gg); wins = []
            for dd in sorted(d.legdate.unique()):
                m = (d.legdate == dd).values; wins.append(np.mean((pc[m] - y[m]) ** 2) < np.mean((base[m] - y[m]) ** 2))
            r[lab] = dict(d_brier=round(dbm, 6), d_brier_CI95=[round(ci[0], 6), round(ci[1], 6)], nights_won=f'{sum(wins)}/{len(wins)}', nights_won_frac=round(sum(wins) / len(wins), 3))
        if nm == 'C-G1':
            sp = {'backup_x_over': (sgn_proxy(pc, pb, bk * ov), -1), 'backup_x_under': (sgn_proxy(pc, pb, bk * un), -1)}
        else:
            sp = {'x_pp_z': (sgn_proxy(pc, pb, xp), 1), 'oppq_s': (sgn_proxy(pc, pb, oq), -1)}
        r['sign_proxy'] = {k: dict(realised=v[0], frozen=v[1], match=(v[0] == v[1]) if v[0] is not None else None) for k, v in sp.items()}
        pr = r['vs_B1_primary']
        r['gate'] = dict(n_ge_300=len(d) >= MIN_N, ci_upper_lt_0=pr['d_brier_CI95'][1] < 0, nights_won_ge_60pct=pr['nights_won_frac'] >= 0.6,
                         sign_matches=all(v['match'] for v in r['sign_proxy'].values() if v['match'] is not None) and any(v['match'] is not None for v in r['sign_proxy'].values()))
        r['gate']['PASS'] = all(r['gate'].values())
        look = H / f'exp209_LOOK_ADD2_{arm}_{nm}.json'
        if len(d) >= MIN_N and not look.exists(): json.dump(dict(arm=arm, cand=nm, ts=now(), **r), open(look, 'w'), indent=1, default=float); r['look_written'] = True
        elif look.exists(): r['look'] = 'LOOK ALREADY TAKEN'
        out[nm] = r
    if arm == 'kalshi' and 'ask' in d:
        mid = ((d.ask + d.bid) / 2).astype(float).values; ok = ~np.isnan(mid)
        out['kalshi_mid_benchmark_descriptive'] = dict(n=int(ok.sum()), brier_mid=round(float(np.mean((mid[ok] - y[ok]) ** 2)), 6) if ok.any() else None,
                                                       brier_B1_primary=round(float(np.mean((pb[ok] - y[ok]) ** 2)), 6) if ok.any() else None)
    return out
def main():
    st = dict(ts=now(), forward_from=FWD_MIN, games_source=str(GAMES.relative_to(R)), coefs=dict(CG1=CG1, CPP1=CPP1, B1_primary=B1P, B1_secondary=B1S),
              goalie_flags_max_date=str(pd.read_pickle(GFLAGS).date.max().date()), nhl_games_max_date=str(pd.to_datetime(pd.read_pickle(GAMES).date).max().date()))
    for arm, fn in (('dabble', dabble_rows), ('kalshi', kalshi_rows)):
        d, cov = fn(); a = dict(**cov)
        if len(d):
            ok = d.starter.notna() & d.model_p.notna() & d.team.notna(); a['awaiting_features'] = int((~ok).sum()); d = d[ok].copy()
        a['n_forward_rows'] = int(len(d))
        a['results'] = score(d, arm) if len(d) else None
        a['status'] = 'no scoreable forward rows: no look' if len(d) == 0 else ('scored' if len(d) >= MIN_N else 'below n>=300: no look')
        st[arm] = a
    with open(LOG, 'a') as fh: fh.write(json.dumps(st, default=float) + '\n')
    print(json.dumps(st, default=float, indent=1))
if __name__ == '__main__': main()
