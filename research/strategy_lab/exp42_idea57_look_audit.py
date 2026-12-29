#!/usr/bin/env python3
"""Exp 42 = Ideas Bot IDEA-57 (run 25): look-type audit of past promotions/adoptions + declared look-schedule arithmetic.
Nov 30 2026 ~18:40 PT. PAPER ONLY, read-only, no network. Changes no gate.
(1) AUDIT: hand-built table (sources cited per row) of every promotion/adoption found in research/strategy_lab/EXPERIMENT_LOG.md,
    research/playbook/PLAYBOOK.md + MODEL_INTEGRATION.md (LIVE rows), research/calib_replication_2026-11-28/REPORT.md and
    BLAINE_STANDING_ORDERS.md. Tag = single-look / repeated-look / owner-rule (no statistical gate) / none-promoted.
    "Re-score at first preregistered n" is only possible where a prereg n exists AND the data on disk reach it; that is checked per row.
(2) DESCRIPTIVE re-checks on fresh-ish data (k_legs NBA Nov 6-28 + SL-graded 11-29 NBA legs; same filters as exp41; game-cluster
    B=2000 seed 57). These are NOT re-scores at a preregistered n (none of these rules had one):
    C2.2 gap >= 8 pts -> FADE/drop; Nov 28 bar "no NBA model >= .95 with far lower ask"; C5.5 risk rule "drop threes rung if model >= 5 pts below ask".
(3) Two-look false-alarm arithmetic (normal approx, Brownian info fractions): interim at half n with a stricter one-sided bar + final at the
    current bar (one-sided alpha .10 = '90% LCB > 0' as simulated in Exp 39: single look 10.45%/11.25%).
"""
import os, json, gzip, numpy as np, pandas as pd
from scipy.stats import norm, multivariate_normal
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
AUDIT = [
 dict(item='alt_ladder_v1 leg_prob (nba|prop w=.13, nhl|prop w=.35, others ask-only, model>=.95 -> ask)', when='2026-11-28', src='research/calib_replication_2026-11-28/REPORT.md',
      tag='single-look (one replication pass: expanding window + one 70/30 chrono split + Codex rebuild, all on data <= Nov 27)',
      direction='toward the ask (hygiene, stated "not an edge")', prereg_n=None, rescore='not possible (no preregistered n); forward re-score already done in Exp 39 C: leg_prob ~ ask, no harm'),
 dict(item='haircut model ln(ratio)=1.035-0.329 ln(posted)', when='2026-11-28', src='same REPORT', tag='single pass but several split points tried (50-80% cuts) = mild forking, not nightly re-reads',
      direction='lowers expected fills (defensive)', prereg_n=None, rescore='not possible (no prereg n)'),
 dict(item='alt_ladder cell gate (ROI>0 at ask+fee+1c, Bonferroni p<.0083, Brier beats ask, >=20 games)', when='2026-11-23', src='MODEL_INTEGRATION.md line 11; commit 64f60d121',
      tag='none-promoted (promoted list is [] in alt_ladder_v1.json)', direction='n/a', prereg_n=20, rescore='nothing to re-score'),
 dict(item='forward sizing gate (>=40 games, 90% LCB>0) = Exp 39 Gate A', when='GROWTH_PLAN', src='MODEL_INTEGRATION.md line 11', tag='repeated-look BY DESIGN but never passed for any cell',
      direction='would add stake', prereg_n=40, rescore='nothing passed, so no false promotion has happened yet; future reads need a declared schedule'),
 dict(item='MIN_P .75 / leg floor 75% (80% preferred)', when='Oct 29 owner order; builder constant since 2026-11-23', src='BLAINE_STANDING_ORDERS.md line 35; engine/alt_ladder.py line 15',
      tag='owner-rule (no statistical gate)', direction='risk preference', prereg_n=None, rescore='n/a; Exp 38/39 D: >=.80 legs lose ~1-3c after fees'),
 dict(item='C2.2 gap >= 8 pts above market -> FADE/drop (gap_trust)', when='before 11-23', src='PLAYBOOK line 82 / MODEL_INTEGRATION line 30 [HYPLEDGER: 286 legs/24 games, 4/4 dates]',
      tag='repeated-look (accumulated over dates, "same direction on 4/4 dates")', direction='defensive (drops legs)', prereg_n=None, rescore='no prereg n; descriptive re-check below'),
 dict(item='C2.1/C2.4/C1.1 market-anchored, model weight ~0', when='various', src='MODEL_INTEGRATION lines 21, 29, 32', tag='multiple analyses (repeated) but all point to "trust the ask"',
      direction='defensive', prereg_n=None, rescore='n/a; consistent with Exp 39 C and Exp 41'),
 dict(item='C5.5 risk rule: drop threes rung if model >= 5 pts below ask', when='?', src='MODEL_INTEGRATION line 56', tag='unknown look history (claim still OPEN; rule LIVE as risk control)',
      direction='defensive', prereg_n=None, rescore='descriptive re-check below'),
 dict(item='AUTO-PLACE 90/90 bar incl. "no NBA model >= .95 with far lower ask" (that bucket hits ~60%)', when='2026-11-28 7:00 PM', src='BLAINE_STANDING_ORDERS.md line 44; calib REPORT (n=179, 14 nights)',
      tag='owner-rule built on one analysis (single look)', direction='defensive', prereg_n=None, rescore='descriptive re-check below'),
 dict(item='Nov 25 early-entry order', when='2026-11-25', src='BLAINE_STANDING_ORDERS.md line 22', tag='owner-rule ("test whether early entry helps"; no gate declared)', direction='timing',
      prereg_n=None, rescore='n/a (Exp 29: no evidence for a time-to-start wedge at 1-9 h)'),
 dict(item='Nov 28 safe-leg requote rule', when='2026-11-28 3:08 PM', src='BLAINE_STANDING_ORDERS.md line 29; IDEA-2026-11-28-01', tag='owner-rule; IDEA-01 bar (>=40 safe variants, >=10 nights) = single declared look',
      direction='construction', prereg_n=40, rescore='bar not reached (Exp 31/35: 0 controlled safe-leg pairs)'),
 dict(item='P5 NFL prop NO 15-60c (T-C6.4)', when='R127 db2e401a', src='PLAYBOOK line 258', tag='single-look (sealed until Dec 22 8:00 AM PT)', direction='would add a cell', prereg_n=40,
      rescore='sealed; not looked at'),
 dict(item='Strategy Lab Cycles 1-25 (EXPERIMENT_LOG.md)', when='Nov 28-30', src='EXPERIMENT_LOG.md (grep promot/adopt)', tag='none-promoted (every cycle: "nothing changes how real bets are built")',
      direction='n/a', prereg_n=None, rescore='interim reads of IDEA-35 / EXP21 / IDEA-28 / IDEA-44 were printed as "no verdict"'),
]
k = pd.read_parquet(os.path.join(R, 'research/mass_search/data/k_legs.parquet')); k = k[k.league == 'nba'][['day', 'ticker', 'family', 'ask', 'model_p', 'y']]
g = json.load(gzip.open(os.path.join(H, 'exp39_cache/leg_grades_2026-11-29.json.gz')))
g = pd.DataFrame([dict(day='2026-11-29', ticker=x['ticker'], family=x['market'].split(':')[-1], ask=x['ask'], model_p=x['model_p'], y={'win': 1, 'loss': 0}.get(x['grade'])) for x in g if x.get('league') == 'nba'])
D = pd.concat([k, g]); D = D[D.ask.between(0.0300001, 0.9699999) & D.model_p.notna() & D.y.isin([0, 1])].copy()
D['y'] = D.y.astype(float); D['d'] = (D.model_p - D.ask) * 100; D['gm'] = D.ticker.str.split('-').str[1]
def cb(v, cl):
    df = pd.DataFrame(dict(v=v, c=cl)).groupby('c').v.agg(['sum', 'count']); S, N = df['sum'].values, df['count'].values; rng = np.random.default_rng(57)
    o = np.sort([(lambda i: S[i].sum() / N[i].sum())(rng.integers(0, len(S), len(S))) for _ in range(2000)]); return [round(float(o[50]), 2), round(float(o[1949]), 2)]
def cell(x):
    dd = pd.to_datetime(x.day); nd = int(dd.dt.date.nunique())
    return dict(n=len(x), n_games=int(x.gm.nunique()), hit=round(float(x.y.mean()), 4), mean_ask=round(float(x.ask.mean()), 4), mean_model=round(float(x.model_p.mean()), 4),
                hit_minus_ask_pts=round(float((x.y - x.ask).mean() * 100), 2), ci_vs_ask=cb(((x.y - x.ask) * 100).values, x.gm.values),
                hit_minus_model_pts=round(float((x.y - x.model_p).mean() * 100), 2), ci_vs_model=cb(((x.y - x.model_p) * 100).values, x.gm.values),
                date_min=str(dd.min().date()), date_max=str(dd.max().date()), n_days=nd, flag='TOO SHORT (n_days<14)' if nd < 14 else 'ok')
CHK = dict(C22_gap_ge_8=cell(D[(D.d >= 8) & (D.model_p < .95)]), bar_model_ge_095=cell(D[D.model_p >= .95]),
           C55_threes_model_5_below=cell(D[(D.family.str.contains('threes')) & (D.d <= -5)]), all_nba=cell(D))
# two-look arithmetic (one-sided)
def two_look(z1, z2, rho=np.sqrt(.5)):
    return float(1 - multivariate_normal(mean=[0, 0], cov=[[1, rho], [rho, 1]]).cdf([z1, z2]))
LOOK = dict(single_final_alpha10=round(float(1 - norm.cdf(norm.ppf(.9))), 4),
            interim_99LCB_final_90LCB=round(two_look(norm.ppf(.99), norm.ppf(.90)), 4),
            interim_995LCB_final_90LCB=round(two_look(norm.ppf(.995), norm.ppf(.90)), 4),
            interim_90LCB_final_90LCB=round(two_look(norm.ppf(.90), norm.ppf(.90)), 4),
            power_note='power cost of a 99% interim is small at the final look (final bar unchanged); exact power not simulated here')
OUT = dict(audit=AUDIT, descriptive_rechecks=CHK, two_look_false_alarm=LOOK)
json.dump(OUT, open(os.path.join(H, 'exp42_idea57_results.json'), 'w'), indent=1, default=str)
print(json.dumps(dict(descriptive_rechecks=CHK, two_look_false_alarm=LOOK), indent=1))
