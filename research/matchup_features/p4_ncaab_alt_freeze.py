"""Builds phase4_ncaab_alt_frozen.json (pre-registration constants). Uses only graded NCAAB totals with PT game date < 2026-12-10.
Run once; the output is the frozen reference and must not be regenerated with later data."""
import json, hashlib, numpy as np, pandas as pd, p4_data
from p4_sched import NCAAB_ALT
D = '/workspace/master-betting/research/matchup_features'
sig = lambda z: 1 / (1 + np.exp(-z))
from numpy.linalg import solve
def fit(X, y, l2=1.0):
    X = np.c_[np.ones(len(X)), X]; w = np.zeros(X.shape[1])
    for _ in range(50):
        p = sig(X @ w); H = X.T @ (X * (p * (1 - p))[:, None]); pen = np.diag([0] + [l2] * (X.shape[1] - 1))
        w = w + solve(H + pen, X.T @ (y - p) - pen @ w)
    return w
d = p4_data.ncaab(); t = d[(d.kind == 'total') & (d.pt_date < '2026-12-10')].copy()
g = pd.read_parquet('/workspace/master-betting/data/cbb/games.parquet')[['game_id', 'home_display', 'away_display']]
t = t.merge(g, on='game_id', how='left')
lp = np.log(t.p0.clip(.01, .99) / (1 - t.p0.clip(.01, .99))).values
b1 = fit(lp.reshape(-1, 1), t.y.values, 1.0)
fa = fit(np.c_[lp, t.h_alt_home.values], t.y.values, 1.0)
a = t[t.h_alt_home == 1]
teams = sorted(NCAAB_ALT)
per_team = {k: dict(n=int(len(v)), over_rate=round(float(v.y.mean()), 4), close_p=round(float(v.p0.mean()), 4), over_minus_close=round(float((v.y - v.p0).mean()), 4)) for k, v in a.groupby('home_display')}
r = (a.y - a.p0).values; rng = np.random.default_rng(11)
ci = [float(x) for x in np.percentile([rng.choice(r, len(r)).mean() for _ in range(4000)], [2.5, 97.5])]
out = dict(
    name='phase4_ncaab_altitude_total_over_forward_watch', registered_at=pd.Timestamp.now(tz='America/Los_Angeles').strftime('%Y-%m-%d %H:%M %Z'),
    status='PRE-REGISTERED: rule fixed at registration; no changes to teams, market, close source, statistic, thresholds or model coefficients',
    forward_start_date_pt='2026-12-10',
    altitude_host_teams=teams, n_teams=len(teams),
    inclusion=dict(league='NCAAB (men)', market='full-game total, OVER side', venue='home team (ESPN home label) is one of the 15 altitude hosts and the game is NOT at a neutral site',
                   closing_line_source='data/cbb/closing_lines.parquet: one row per game, lowest priority number wins (0 DraftKings, 1 ESPN BET, then Caesars etc.); explicit two-sided total close required',
                   devig='p_close_over = imp(over_odds) / (imp(over_odds) + imp(under_odds)), American-odds implied probability',
                   results_source='data/cbb/games.parquet final == True, total points = home_score + away_score; pushes (total points == line) excluded',
                   date_basis='PT calendar date of start_utc; forward games are those with PT date >= 2026-12-10'),
    statistics=dict(
        primary='S1 = mean(over_hit - p_close_over) over forward altitude-host games (over rate minus de-vigged close), with bootstrap 95% CI over games, 4000 draws, seed 11',
        secondary_brier='S2 = Brier(p_adj) - Brier(p_B1) on forward altitude-host games; p_B1 and p_adj use the frozen coefficients below (no refit); bootstrap 95% CI over games',
        descriptive='per-night and per-team S1, number of settled games, nights, and (if available) Kalshi-price comparison'),
    frozen_models=dict(
        note='ridge logistic (l2=1 on slopes), fitted on graded NCAAB totals with PT date < 2026-12-10 (all seasons in data/cbb)',
        training_rows=int(len(t)), training_altitude_games=int(len(a)), training_pt_range=[t.pt_date.min(), t.pt_date.max()],
        B1=dict(form='logit(p_B1) = b0 + b_lp * logit(p_close_over)', b0=round(float(b1[0]), 6), b_lp=round(float(b1[1]), 6)),
        adjusted=dict(form='logit(p_adj) = b0 + b_lp * logit(p_close_over) + b_alt * 1[altitude host game]', b0=round(float(fa[0]), 6), b_lp=round(float(fa[1]), 6), b_alt=round(float(fa[2]), 6))),
    discovery_evidence=dict(note='in-sample / post-hoc; NOT forward evidence', n_altitude_games=int(len(a)), over_minus_close=round(float(r.mean()), 4), ci95=[round(x, 4) for x in ci], per_team=per_team),
    evaluation_rule=dict(
        checkpoints='interim looks are descriptive only; the single confirmatory look is when >= 150 settled forward altitude-host games AND >= 25 distinct PT game dates are available; if not reached by 2027-03-31, take the look on the data then (still requires the minimums below, else INCONCLUSIVE)',
        minimum='>= 150 settled forward altitude-host games and >= 25 distinct PT game dates',
        forward_pass='S1 bootstrap 95% CI lower bound > 0 AND S2 bootstrap 95% CI upper bound < 0',
        forward_fail='S1 bootstrap 95% CI upper bound <= 0, or S2 bootstrap 95% CI lower bound >= 0',
        otherwise='INCONCLUSIVE (continue collecting only if minimums not met; otherwise stop)',
        bettable='never on this test alone: even a forward pass only makes it a candidate; it is bettable only if it also beats our own Kalshi prices on the same games (mean(over_hit - Kalshi OVER ask) > 0 with bootstrap 95% CI lower bound > 0, >= 30 games with a usable Kalshi ask); if no Kalshi asks exist, it is not bettable',
        multiplicity='single pre-registered hypothesis; no Holm needed, no other factors are added to this watch'),
)
js = json.dumps(out, indent=1, sort_keys=True)
out['sha256_of_content_without_hash'] = hashlib.sha256(js.encode()).hexdigest()
json.dump(out, open(f'{D}/phase4_ncaab_alt_frozen.json', 'w'), indent=1, sort_keys=True)
print(json.dumps({k: out[k] for k in ('frozen_models', 'discovery_evidence')}, indent=1)[:1500]); print(out['sha256_of_content_without_hash'])
