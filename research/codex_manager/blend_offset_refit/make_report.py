#!/usr/bin/env python3
import json
from pathlib import Path
HERE = Path(__file__).resolve().parent
R = json.load(open(HERE / 'fit.json'))
f3 = lambda x: f'{x:+.3f}'; f4 = lambda x: f'{x:.4f}'
ci = lambda c, fm=f3: '[' + ', '.join(fm(x) for x in c) + ']'

def fit_table(key):
    L = ['| cell | train legs/games | hit / ask / model | a [95% CI] | b [95% CI] | b CI excl 0 |', '|---|---|---|---|---|---|']
    for c, o in R[key].items():
        if 'skipped' in o: L.append(f"| {c} | {o['n_train']}/{o['games_train']} | skipped ({o['skipped']}) | | | |"); continue
        L.append(f"| {c} | {o['n_train']}/{o['games_train']} | {o['train_hit']:.3f} / {o['train_ask']:.3f} / {o['train_model']:.3f} | {f3(o['a'])} {ci(o['a_ci'])} | {f3(o['b'])} {ci(o['b_ci'])} | {'YES' if o['b_ci_excludes_0'] else 'no'} |")
    return '\n'.join(L)

def test_table(key):
    L = ['| cell | test legs/games | Brier ask | Brier offset | Brier cur blend | LL ask | LL offset | LL cur blend | Brier offset-ask [95% CI] | nightly WF Brier ask→offset [CI of diff] |', '|---|---|---|---|---|---|---|---|---|---|']
    for c, o in R[key].items():
        t = o.get('test')
        if not t: L.append(f"| {c} | {o['n_test']}/{o['games_test']} | no test fit | | | | | | | |"); continue
        b, l = t['brier'], t['logloss']; nw = o.get('nightly_wf')
        nws = f"{nw['brier_ask']:.4f}→{nw['brier_offset']:.4f} {ci(nw['brier_diff_ci'], lambda x: f'{x:+.4f}')} (n={nw['n']}/{nw['games']}g)" if nw else ''
        L.append(f"| {c} | {o['n_test']}/{o['games_test']} | {f4(b['ask'])} | {f4(b['offset'])} | {f4(b.get('cur_blend', float('nan')))} | {f4(l['ask'])} | {f4(l['offset'])} | {f4(l.get('cur_blend', float('nan')))} | {t['brier_diff_offset_minus_ask']:+.4f} {ci(t['brier_diff_offset_minus_ask_ci'], lambda x: f'{x:+.4f}')} | {nws} |")
    return '\n'.join(L)

def cross_table(key):
    L = ['| cell | fit legs/games (real) | a | b | test legs/games (tracker Dec 6-7) | Brier ask | Brier offset | Brier cur blend | Brier offset-ask CI | LL ask | LL offset | LL cur blend |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
    for c, o in R[key].items():
        if not o: continue
        L.append(f"| {c} | {o['n_fit']}/{o['games_fit']} | {f3(o['a'])} | {f3(o['b'])} | {o['n_test']}/{o['games_test']} | {f4(o['brier']['ask'])} | {f4(o['brier']['offset'])} | {f4(o['brier'].get('cur_blend', float('nan')))} | {ci(o['brier_diff_ci'], lambda x: f'{x:+.4f}')} | {f4(o['logloss']['ask'])} | {f4(o['logloss']['offset'])} | {f4(o['logloss'].get('cur_blend', float('nan')))} |")
    return '\n'.join(L)

def gate_table(key):
    L = ['| gate | subset | pass share | PASS n/games hit, hit-ask [CI] | FAIL n/games hit, hit-ask [CI] |', '|---|---|---|---|---|']
    for k, v in R[key].items():
        g, s = k.split('|', 1) if k.count('|') == 1 else (k.rsplit('|', 1)[0], k.rsplit('|', 1)[1])
        cell = lambda d: f"{d['n']}/{d['games']}g {d['hit']:.3f}, {d['hit_minus_ask']*100:+.1f}pp {ci([x*100 for x in d['ci']], lambda x: f'{x:+.1f}')}" if d.get('n') else 'none'
        L.append(f"| {g} | {s} | {v['pass_share']:.0%} | {cell(v['pass'])} | {cell(v['fail'])} |")
    return '\n'.join(L)

T = f"""# BLEND offset refit: logit(p) = logit(ask) + a + b*(logit(model_p) - logit(ask))  (Dec 8 2026, ~4:45 PM PT)

Codex Manager, task from Grok Bot relaying Blindspots pass 82. Paper/analysis only: nothing placed, no live DB touched, no placement code edited.

## VERDICT: NO-SHIP

The shipping rule was: b > 0 with a CI excluding 0 AND walk-forward Brier beating the ask. It is not met on the primary dataset (real graded tickets). On the secondary dataset (forward tracker) exactly one cell, under|nba, has b > 0 with a CI above 0 and a better walk-forward Brier POINT estimate than the ask; I do not treat that as a ship because the Brier-difference CI touches zero, it rests on 7 training games, the real-ticket fit for the same cell does not exclude 0, and about a dozen cell fits were run. It is logged as a candidate with a pre-registered re-test. Details below.

- **Primary (real-ticket graded legs, 631 NBA/NHL legs, 38 games, game dates Dec 1-4):** pooled NBA+NHL **a = {f3(R['real_raw_model_p']['ALL_NBA_NHL']['a'])} {ci(R['real_raw_model_p']['ALL_NBA_NHL']['a_ci'])}, b = {f3(R['real_raw_model_p']['ALL_NBA_NHL']['b'])} {ci(R['real_raw_model_p']['ALL_NBA_NHL']['b_ci'])}**: the model adds nothing beyond the ask. over|nba (the YES cell the gate favors): **b = {f3(R['real_raw_model_p']['over|nba']['b'])} {ci(R['real_raw_model_p']['over|nba']['b_ci'])}**, a significantly NEGATIVE model coefficient (16 games), i.e. among NBA YES legs the higher raw model p was associated with a worse result relative to the ask. under|nba b = {f3(R['real_raw_model_p']['under|nba']['b'])} {ci(R['real_raw_model_p']['under|nba']['b_ci'])}; under|nhl b = {f3(R['real_raw_model_p']['under|nhl']['b'])} {ci(R['real_raw_model_p']['under|nhl']['b_ci'])}. No cell has b>0 with CI excluding 0.
- **There are no graded real legs for Dec 5-8.** Real tickets exist only through Dec 4 for graded legs (the Dec 8 tickets, including HAa, are ungraded; Dec 5-7 had no leg-level real-ticket fills in the ledger). So the "train through Dec 5, test Dec 6-8" real-leg walk-forward cannot be run. I used the forward tracker (all logged pre-tip candidate legs, graded from Kalshi results; Dec 3-5 train, Dec 6-7 test, Dec 8 not yet graded) as the out-of-sample set, and a real-fit -> tracker-test cross check.
- **Secondary (forward tracker, raw model_p, 1,636 train legs / 35 games, test 1,636 legs / 21 games Dec 6-7):** pooled b = {f3(R['tracker_raw_model_p']['ALL_NBA_NHL']['b'])} {ci(R['tracker_raw_model_p']['ALL_NBA_NHL']['b_ci'])} (CI includes 0). Only under|nba is positive with a CI above 0: b = {f3(R['tracker_raw_model_p']['under|nba']['b'])} {ci(R['tracker_raw_model_p']['under|nba']['b_ci'])} (7 train games), and its test Brier is {f4(R['tracker_raw_model_p']['under|nba']['test']['brier']['offset'])} vs ask {f4(R['tracker_raw_model_p']['under|nba']['test']['brier']['ask'])} but the clustered CI of the difference {ci(R['tracker_raw_model_p']['under|nba']['test']['brier_diff_offset_minus_ask_ci'], lambda x: f'{x:+.4f}')} touches zero; the real-ticket under|nba fit is b = {f3(R['real_raw_model_p']['under|nba']['b'])} with a CI including 0. This is a lead to re-test on Dec 8+ nights (11 test games, 12+ cell tests were run here), not a ship. See "under|nba candidate" below.
- The current cal_blend_v1 should not be trusted as a model filter: its model weight is 0.10 and in the real-ticket data the model term has no demonstrated positive value. Its test-window Brier edge over the ask (e.g. pooled {f4(R['tracker_raw_model_p']['ALL_NBA_NHL']['test']['brier']['cur_blend'])} vs ask {f4(R['tracker_raw_model_p']['ALL_NBA_NHL']['test']['brier']['ask'])}) is NOT out-of-sample: the file was refit at 2:15 PM PT Dec 8 on pick_log slates through Dec 7 (fitted_at 2026-12-08T22:15Z; it is also an uncommitted modification, the last committed version is Nov 22), so it has seen the Dec 6-7 results.

## Data

- **D1 real legs** (`legs_real.csv`, 886 legs of which 631 NBA/NHL): `data/real_kalshi_combos.jsonl` accept_fill / accept_fill_reconstructed legs joined to the latest `missed_legs_final_regrade` row with `graded_complete=true` (join on the combo MVE ticker; 58 graded tickets, 9 ungraded tickets skipped, 6 voided legs dropped). A leg hits unless (ticker, side) is in `missed_legs_final`. Deduplicated on (ticker, side), first fill kept (597 duplicate leg rows dropped). Fields: ask = side ask (`ask`, else `live_ask`, which equals the side ask), model_p = raw `model_p`, p_pre = `p_adj_preblend`, else `p_adj` when no blend was applied, else `cal_p` (Dec 1-2 rows, where cal_p = raw model_p). Game = event code from the ticker, date from the ticker.
- **D2 tracker legs** (`legs_tracker.csv`, 7,134 graded legs across all sports; 56 NBA/NHL games Dec 3-7): `research/forward_tracker/log.jsonl` last pre-tip snapshot per leg joined to cached `results.jsonl` (no network). model_p = raw P(stat>=k); p_pre = tracker `cal_p` (alt_ladder leg_prob). Selection: logger keeps max(model_p, cal_p) >= 0.70 and drops raw >= .95, so this is a candidate pool, not placed bets. Includes every leg of a game (heavily correlated within game), so read game counts.
- Split: train = game date <= 2026-12-05, test = 2026-12-06..08 (tracker has graded Dec 6-7 only). Nightly walk-forward: expanding window, each night predicted from earlier nights only (ask used until >=40 legs and >=5 games of training exist).
- Model: Newton logistic with offset logit(ask), 2 free params (a, b), ridge 0.1 toward (0,0) = toward the ask, probabilities clipped at [0.001, 0.999]. CIs: 2,000-draw bootstrap resampling games (game-clustered), seed 1. Brier / log-loss differences: test games resampled, 2,000 draws.
- Current blend: params read from `data/iteration/cal_blend_v1.json` as of 4:25 PM PT Dec 8, applied to raw model_p and the Kalshi side ask exactly as build5 does (over|nba etc.; no params for ncaab).

## 1. Real legs (D1), fit through Dec 4, raw model_p (what cal_blend_v1 consumes)
{fit_table('real_raw_model_p')}

Same with p_pre (the model's calibrated pre-blend p, which the interim gate uses):
{fit_table('real_p_pre')}

In-sample/nightly numbers for D1 are in fit.json (`real_*`.test absent: no graded real legs after Dec 4; `nightly_wf` rows show the nightly expanding fit is WORSE than the ask on real legs: pooled Brier {R['real_raw_model_p']['ALL_NBA_NHL']['nightly_wf']['brier_ask']:.4f} ask vs {R['real_raw_model_p']['ALL_NBA_NHL']['nightly_wf']['brier_offset']:.4f} offset, n={R['real_raw_model_p']['ALL_NBA_NHL']['nightly_wf']['n']} legs / {R['real_raw_model_p']['ALL_NBA_NHL']['nightly_wf']['games']} games, nights Dec 3-4).

## 2. Tracker legs (D2): fit Dec 3-5, test Dec 6-7, raw model_p
{fit_table('tracker_raw_model_p')}

{test_table('tracker_raw_model_p')}

Tracker with the calibrated p (alt_ladder cal_p):
{fit_table('tracker_cal_p')}

{test_table('tracker_cal_p')}

## 3. Cross check: fit on real legs, test on tracker Dec 6-7 (no overlap: real legs are dated <= Dec 4)
Raw model_p:
{cross_table('cross_real_fit_to_tracker_test_raw')}

Calibrated pre-blend p:
{cross_table('cross_real_fit_to_tracker_test_prepre')}

The over|nba real-leg fit (b = -1.0) hurts out of sample (Brier +0.0066, CI excludes 0 on raw), so the real-leg over|nba negative b is not a quirk of the training fit. Pooled NBA+NHL fit from real legs is flat vs the ask on the calibrated p ({f4(R['cross_real_fit_to_tracker_test_prepre']['ALL_NBA_NHL']['brier']['offset'])} vs {f4(R['cross_real_fit_to_tracker_test_prepre']['ALL_NBA_NHL']['brier']['ask'])}).

## 4. What the interim gate (model p > ask + fee) does historically
Does a leg that passes the gate hit above its ask more than a leg that fails? (hit minus mean ask, game-clustered CI, percentage points)

Real legs, p_pre (the exact patch quantity):
{gate_table('gate_diag_real_p_pre')}

Tracker legs, calibrated p:
{gate_table('gate_diag_tracker_cal_p')}

Reading: the model-view gate does not select legs that beat their ask (pass minus fail is within noise in every row), and the current blend>ask gate passes 78% (real legs) to 99% (tracker) of NBA/NHL YES legs and only 9-13% of NO legs (an ask filter, as Blindspots said). The model-view gate is not evidence of edge either; it is the conservative choice: it stops the gate from being driven by the ask and cuts the pool (about 30% of real NBA/NHL legs and 14% of tracker candidates pass), which is the intended effect of "only legs where our own number clears the price".

## under|nba candidate (not shipped)
Tracker under|nba: b = {f3(R['tracker_raw_model_p']['under|nba']['b'])} {ci(R['tracker_raw_model_p']['under|nba']['b_ci'])} (raw) or {f3(R['tracker_cal_p']['under|nba']['b'])} {ci(R['tracker_cal_p']['under|nba']['b_ci'])} (cal_p), Brier {f4(R['tracker_raw_model_p']['under|nba']['test']['brier']['offset'])} vs ask {f4(R['tracker_raw_model_p']['under|nba']['test']['brier']['ask'])} on 932 test legs / 11 games, difference CI {ci(R['tracker_raw_model_p']['under|nba']['test']['brier_diff_offset_minus_ask_ci'], lambda x: f'{x:+.4f}')}. Why not ship: train is 7 games; the test CI includes zero; the real-ticket under|nba fit does not exclude zero (b {f3(R['real_raw_model_p']['under|nba']['b'])} {ci(R['real_raw_model_p']['under|nba']['b_ci'])}); about a dozen cell/variant fits were run here, so a single marginal cell is expected by chance; and NO legs are the cell the old blend>ask gate was already dropping. Pre-registered re-test: refit on all graded tracker legs through Dec 11 and test Dec 12+; ship under|nba only if b CI excludes 0 on >=15 train games AND test Brier beats the ask with a CI excluding 0. Rerun: `python3 build_dataset.py && python3 refit.py && python3 make_report.py` (about 2.5 min).

## Caveats
- Tiny samples: 38 real games, 35 train games / 21 test games in the tracker; a bootstrap over so few games is wide and wobbly. Absence of a CI excluding 0 is not proof the model has no information.
- D1 is the bettor's selection (legs chosen near floors and high asks), D2 is a >=.70 candidate pool; neither is the full market.
- Real-leg dedup keeps the first fill's ask. Tickets before Dec 3 have p_pre = raw model_p (cal_p bug logged in the ledger).
- Rows of the same game are correlated; CIs are clustered by game, point estimates are not.
- Dec 8 evening games are not graded yet; tracker results cache stops at Dec 7. Rerun after Dec 9 grading to add the Dec 8 night.
- No Dec 6-8 real graded legs exist, so the requested real-leg test window is empty.

## Interim gate patch (not applied)
- `build5_blend_gate_preblend.patch`: against committed HEAD (`git apply --check --cached` OK). Replaces `if bp<=u['ask']` (blend>ask) with `if u['p_adj_preblend']<=u['ask']+u['fee']` and tags each kept leg `blend_gate='p_adj_preblend>ask+fee'`; the `bp<F` floor and NBA YES 0.90 rule are left alone.
- `build5_blend_gate_preblend_on_worktree_gate2.patch`: same change against the CURRENT uncommitted working-tree build5 (sha256 ec5a90b987e35949..., which already has Bet Placer's opt-in GATE2 env flag that applies the same preblend>ask+fee test). `git apply --check` OK. If Bet Placer prefers no code change, running with GATE2=1 is equivalent for NBA/NHL except the old `blend<=ask` line still runs first and still drops NO legs. The patch removes that line.
- Both patches compile (py_compile on the patched copies). Bet Placer owns applying.
- Expect the pool to shrink a lot: on HAa 4 of 31 legs clear it (Blindspots), on real legs ~30% and tracker ~14%.

## Files
legs_real.csv, legs_tracker.csv, fit.json, build_dataset.py, refit.py, make_report.py, the two .patch files.
"""
open(HERE / 'REPORT.md', 'w').write(T)
print(len(T))
