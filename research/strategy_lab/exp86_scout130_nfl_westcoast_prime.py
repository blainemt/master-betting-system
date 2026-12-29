#!/usr/bin/env python3
"""Exp 86: Scout #130 (scout-2026-12-01-130) NFL West Coast prime-time circadian edge ATS. PAPER / READ-ONLY. Strategy Lab, 2026-12-01 PT.

SPEC + KILL RULE FROZEN HERE BEFORE ANY OOS LOOK (sha256 of this file printed into results).
Hypothesis: Pacific-time teams beat the spread vs Eastern-time teams in night games (kickoff >= 20:00 ET) far more than 50%
  (Smith et al., Sleep 2013, PMID 24293776, 1970-2011). This is a PUBLISHED effect (2013) -> main question is whether the
  closing line already prices it in 2021+.
Data: nflverse nfldata games.csv, reused from exp84_cache/games.csv (fetched 2026-12-01 14:09 PT; sha recorded). gametime is ET.
  spread_line = home expected margin (positive = home favored); result = home - away. Lines are nflverse consensus closes, not Kalshi.
Universe: game_type REG, location == 'Home' (neutral/international dropped), final result and spread_line present, seasons 2002-2026.
  PT teams (by abbreviation at the time): SF SEA OAK LV SD LAC LA. ET teams: BUF MIA NE NYJ NYG PHI WAS BAL PIT CLE CIN IND JAX
  ATL CAR TB DET. ARI (no DST/MST), central and mountain teams excluded. Games = one PT team vs one ET team, either side home.
Arms: NIGHT = gametime >= '20:00' ET. DAY control = gametime < '17:00' ET. (17:00-19:59 dropped.)
Outcome: West ATS margin = (result - spread_line) if West home else (spread_line - result); cover = margin > 0; push (== 0)
  excluded from hit rate, 0 return in ROI.
Market per game: West side American spread odds (home_spread_odds / away_spread_odds); missing odds (pre-2006 etc.) -> -110 both.
  imp = 1/decimal (vig-inclusive break-even); devig p = imp_w/(imp_w+imp_e). Bet = flat $1 on West ATS at its odds.
Split (chronological): TRAIN 2002-2020; OOS 2021-2026 (2026 through games with finals in the cache).
CIs: bootstrap clustered by West team-season, 2000 reps, rng seed 130, percentile 95%.
Metrics per arm/split: n, cover rate, cover - mean devig p, cover - mean break-even, ROI; and NIGHT - DAY cover difference.
  Also descriptive: West straight-up win rate and mean line-implied West margin (does the market shade West at night?),
  totals over rate at night (total vs total_line). 4th-down rate: NOT TESTED (play-by-play not cached).
KILL RULE (frozen): PASS only if ALL of: (a) TRAIN NIGHT cover > 0.524; (b) OOS NIGHT cover CI lower > OOS mean break-even;
  (c) OOS NIGHT ROI CI lower > 0. Else KILL. Secondary cuts (DAY diff, pre/post-2013, overs) are leads only and cannot rescue.
"""
import hashlib, json, os
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); CSV = os.path.join(H, 'exp84_cache', 'games.csv')
SHA_SELF = hashlib.sha256(open(__file__, 'rb').read()).hexdigest(); SHA_CSV = hashlib.sha256(open(CSV, 'rb').read()).hexdigest()
PT = {'SF', 'SEA', 'OAK', 'LV', 'SD', 'LAC', 'LA'}
ET = {'BUF', 'MIA', 'NE', 'NYJ', 'NYG', 'PHI', 'WAS', 'BAL', 'PIT', 'CLE', 'CIN', 'IND', 'JAX', 'ATL', 'CAR', 'TB', 'DET'}
d = pd.read_csv(CSV)
d = d[(d.game_type == 'REG') & (d.location == 'Home') & (d.season >= 2002)].dropna(subset=['result', 'spread_line', 'gametime']).copy()
wh = d.home_team.isin(PT) & d.away_team.isin(ET); wa = d.away_team.isin(PT) & d.home_team.isin(ET)
d = d[wh | wa].copy(); d['west_home'] = d.home_team.isin(PT)
d['arm'] = np.where(d.gametime >= '20:00', 'NIGHT', np.where(d.gametime < '17:00', 'DAY', 'MID')); d = d[d.arm != 'MID'].copy()
dec = lambda a: np.where(a > 0, 1 + a / 100.0, 1 + 100.0 / np.abs(a))
ho = d.home_spread_odds.fillna(-110).values; ao = d.away_spread_odds.fillna(-110).values
d['odds_w'] = np.where(d.west_home, ho, ao); d['odds_e'] = np.where(d.west_home, ao, ho)
d['dw'] = dec(d.odds_w); d['imp'] = 1 / d.dw; d['p'] = d.imp / (d.imp + 1 / dec(d.odds_e))
d['margin'] = np.where(d.west_home, d.result - d.spread_line, d.spread_line - d.result)
d['push'] = d.margin == 0; d['cover'] = (d.margin > 0).astype(float)
d['ret'] = np.where(d.push, 0.0, np.where(d.margin > 0, d.dw - 1, -1.0))
d['west_team'] = np.where(d.west_home, d.home_team, d.away_team); d['cl'] = d.west_team + '_' + d.season.astype(str)
d['su'] = np.where(d.west_home, d.result > 0, d.result < 0).astype(float); d['su'] = np.where(d.result == 0, 0.5, d.su)
d['line_w'] = np.where(d.west_home, d.spread_line, -d.spread_line)  # line-implied West margin
d['over'] = np.where(d.total > d.total_line, 1.0, np.where(d.total < d.total_line, 0.0, np.nan))
d['split'] = np.where(d.season <= 2020, 'TRAIN', 'OOS')
def stat(g):
    n = g[~g.push]
    return dict(cover=n.cover.mean(), dv=n.cover.mean() - n.p.mean(), be=n.cover.mean() - n.imp.mean(), roi=g.ret.mean())
def boot(g, f=stat, reps=2000, seed=130):
    rng = np.random.default_rng(seed); cls = g.cl.unique(); grp = {c: g[g.cl == c] for c in cls}; out = []
    for _ in range(reps):
        out.append(f(pd.concat([grp[c] for c in rng.choice(cls, len(cls))])))
    return {k: [float(np.percentile([o[k] for o in out], 2.5)), float(np.percentile([o[k] for o in out], 97.5))] for k in out[0]}
R = dict(exp=86, hypothesis='scout-2026-12-01-130', sha_self=SHA_SELF, sha_csv=SHA_CSV, arms={})
for sp in ('TRAIN', 'OOS'):
    for arm in ('NIGHT', 'DAY'):
        g = d[(d.split == sp) & (d.arm == arm)]; n = g[~g.push]
        R['arms'][f'{sp}_{arm}'] = dict(n=int(len(g)), n_nopush=int(len(n)), clusters=int(g.cl.nunique()), seasons=[int(g.season.min()), int(g.season.max())],
            covers=int(n.cover.sum()), **{k: float(v) for k, v in stat(g).items()}, mean_devig_p=float(n.p.mean()), mean_breakeven=float(n.imp.mean()),
            ci=boot(g), su_win=float(g.su.mean()), mean_line_west=float(g.line_w.mean()), mean_ats_margin=float(g.margin.mean()),
            over_rate=float(np.nanmean(g.over)), west_home_share=float(g.west_home.mean()))
    # NIGHT - DAY cover difference, bootstrap clustering within each arm independently
    a, b = d[(d.split == sp) & (d.arm == 'NIGHT')], d[(d.split == sp) & (d.arm == 'DAY')]
    rng = np.random.default_rng(1300 + (sp == 'OOS')); diffs = []
    ga = {c: a[a.cl == c] for c in a.cl.unique()}; gb = {c: b[b.cl == c] for c in b.cl.unique()}
    for _ in range(2000):
        A = pd.concat([ga[c] for c in rng.choice(list(ga), len(ga))]); B = pd.concat([gb[c] for c in rng.choice(list(gb), len(gb))])
        diffs.append(A[~A.push].cover.mean() - B[~B.push].cover.mean())
    R[f'{sp}_night_minus_day'] = dict(diff=float(a[~a.push].cover.mean() - b[~b.push].cover.mean()), ci=[float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))])
# descriptive pre/post publication within TRAIN
for lab, m in (('2002_2012', (d.season <= 2012)), ('2013_2020', (d.season >= 2013) & (d.season <= 2020))):
    g = d[m & (d.arm == 'NIGHT')]; n = g[~g.push]
    R[f'NIGHT_{lab}'] = dict(n=int(len(n)), cover=float(n.cover.mean()), roi=float(g.ret.mean()), ci=boot(g))
t, o = R['arms']['TRAIN_NIGHT'], R['arms']['OOS_NIGHT']
ka = t['cover'] > 0.524; kb = o['ci']['cover'][0] > o['mean_breakeven']; kc = o['ci']['roi'][0] > 0
R['kill'] = dict(a_train_cover_gt_0524=bool(ka), b_oos_cover_ci_lo_gt_be=bool(kb), c_oos_roi_ci_lo_gt_0=bool(kc), verdict='PASS' if (ka and kb and kc) else 'KILL')
json.dump(R, open(os.path.join(H, 'exp86_scout130_results.json'), 'w'), indent=1)
print(json.dumps(R, indent=1))
