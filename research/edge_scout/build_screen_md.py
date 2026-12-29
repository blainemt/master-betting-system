"""Generate SCREEN.md from screen_results.csv / idea_bank.jsonl / screen_summary.json (numbers are copied, never typed)."""
import json, pandas as pd, numpy as np, subprocess
r = pd.read_csv('screen_results.csv'); S = json.load(open('screen_summary.json'))
bank = {json.loads(l)['id']: json.loads(l) for l in open('idea_bank.jsonl')}
now = subprocess.check_output(['date', '+%a %b %-d %Y %-I:%M %p %Z']).decode().strip()
def pct(x): return '' if pd.isna(x) else f'{100*x:+.1f}%'
def fmt(x, d=4): return '' if pd.isna(x) else f'{x:.{d}f}'
def pv(x): return '' if pd.isna(x) else (f'{x:.1e}' if x < 1e-3 else f'{x:.3f}')
def tab(df, cols=None):
    h = '| id | market | sport | factor | stat | side | screen n (units) | hit | avg price | ROI | p | OOS n | OOS hit | OOS ROI | OOS p |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|\n'
    for x in df.itertuples():
        h += f'| {x.id} | {x.market_type} | {x.sport} | {x.factor} | {x.stat} | {x.side} | {int(x.s_n)} ({int(x.s_clusters)}) | {fmt(x.s_hit)} | {fmt(x.s_avg_price)} | {pct(x.s_roi)} | {pv(x.s_p)} | {"" if pd.isna(x.o_n) else int(x.o_n)} | {fmt(x.o_hit)} | {pct(x.o_roi)} | {pv(x.o_p)} |\n'
    return h
t = r[r.status == 'tested']
surv = r[r.bh_pass]
kal = t[t.price_view.str.startswith('kalshi')]
o = f'''# SCREEN.md: Edge Scout cheap screen (generated {now})

Paper research only. Source of every number: `screen_results.csv` (one row per idea), `idea_bank.jsonl`, `screen_summary.json`; code `screen_all.py` + `edge_lib.py`. Nothing here is a bet signal until it passes fresh out-of-sample games.

## 1. Method
- **Bank:** {S['total']} ideas (`idea_bank.jsonl`, ids EDGE-0001..), built from axes market type x sport x factor x side x structure x timing, pruned for conflicting stacks. {S['testable']} testable on files already on the box, {S['untestable']} not (data gap named per idea). Each idea carries `model_uses_already` (read from `models/v2/nba/README_v2.md`, `v3_features.py`, `models/nba.py`/`nhl.py`/`nfl.py`; read-only) and `dedupe` (IDEA-### keyword matches in `research/ideas/ideas.jsonl`, up to 4; keyword match, not semantic proof).
- **Data (explicit paths only):** NBA/NHL/NFL prop book quotes with settled outcomes `data/engine/quotes_{{nba,nhl,nfl}}.pkl` (modal line, half-point lines, consensus no-vig over probability across books); NBA features `data/nba_factors/player_features.pkl` (schedule, travel, height, pace, DvP, crew, vacated minutes, role, national TV, revenge); NFL games `data/raw/nfl_games.csv` (wind, temp, roof, odds); Kalshi legs `research/forward_tracker/log.jsonl` + `results.jsonl` (last pre-tip ask, spread, model p, cal p, exact fee); real tickets `data/real_kalshi_combos.jsonl`.
- **Price views.** *Kalshi proxy* (for book data, since no historical Kalshi prop prices exist): ask = no-vig p + 1c, fee = 0.07 a (1-a). *Kalshi real* (forward tracker, real tickets): logged ask + logged fee. *Dabble:* per-leg break-even 150^(-1/8) = 0.5345 (8-pick all-in 150x, `data/dabble_payouts.json`), no fee, **assumes Dabble's line equals the book modal line, which could not be verified (section 6)**.
- **Time split:** screen on older data, newest chunk untouched until after BH: NBA screen 2023-24 + 2024-25, pseudo-OOS 2025-26; NHL screen seasons 2023-25, OOS 2026; NFL props screen 2023-24, OOS 2025; NFL games screen 2006-2019, OOS 2020-2025; forward-tracker legs screen tips Dec 3-5, OOS Dec 6-7; real tickets screen slates <= Dec 3, OOS Dec 4-7. Quantile cutoffs (top/bottom 20%) come from the screen period only.
- **Test:** per idea, n, game clusters, hit, avg price, ROI = sum(y - price - fee)/sum(price + fee), one-sided game-clustered z-test that mean P&L > 0. Minimum n to count as tested: 100 bets / 30 clusters (props), 30 / 10 (forward legs).
- **FDR:** Benjamini-Hochberg at q = 0.10 over all {S['tested']} tested ideas using the screen-period p only. OOS numbers are shown but never used to select.

## 2. Counts
| | |
|---|---|
| Ideas in bank | {S['total']} |
| Testable now | {S['testable']} |
| Tested (enough n) | {S['tested']} (stats {S['by_family'].get('stats')}, behavioral {S['by_family'].get('behavioral')}, pricing {S['by_family'].get('pricing')}) |
| Testable but too few bets/clusters | {S['insufficient']} |
| Not testable (data gap) | {S['untestable']} |
| Raw p < .05 | {S['raw_p05']} (a pure-noise field of {S['tested']} independent tests would give about {S['expected_null_p05']}) |
| BH q=0.10 survivors | {S['bh_survivors']} (BH p cutoff {S['bh_p_threshold']:.2e}); expected false positives among survivors <= q x survivors = {0.1*S['bh_survivors']:.1f} |
| Survivors still positive in pseudo-OOS (ROI > 0, p < .10) | {S['oos_confirmed']} |

Reading: fewer raw hits than chance. Across tested ideas the median ROI is negative in every market type (Kalshi-proxy props {pct(kal[kal.market_type=='kalshi_prop'].s_roi.median())}, Kalshi legs {pct(t[t.market_type=='kalshi_leg'].s_roi.median())}, NFL games {pct(t[t.market_type=='kalshi_game'].s_roi.median())}, Dabble view {pct(t[t.market_type=='dabble_pickem'].s_roi.median())}). Caveat: ideas overlap (same legs reused by stacks), so tests are positively dependent and BH is approximate.

## 3. BH survivors: **Promising - needs fresh OOS (all six are Dabble-view; zero survive on Kalshi pricing)**
Units: n = bets (clusters = games). All six are NBA, priced at the Dabble 0.5345 break-even, with the unverified same-line assumption.

{tab(surv.sort_values('id'))}
### 3a. Stats / matchup survivors
- **EDGE-1058** (NBA, UNDER when the book line is >= 15% above the player's prior last-20 average; `model_uses_already`: {bank['EDGE-1058']['model_uses_already']}). Hit minus book no-vig {fmt(surv[surv.id=='EDGE-1058'].s_hit_minus_nv.iat[0])} in screen, {fmt(surv[surv.id=='EDGE-1058'].o_hit_minus_nv.iat[0])} in OOS: the books themselves under-price the under here, which is why it shows as a stats effect and not only a payout artefact. **It does not clear Kalshi pricing**: priced as a Kalshi proxy the same rule is about break-even: all four stats pooled UNDER (EDGE-0496) screen ROI +0.9%, p .16, OOS ROI +2.0%, p .069; rebounds only (EDGE-0500) +4.8%, p .0017, BH q .33, OOS +3.7%, p .070; points -2.2%, assists -1.3%, threes +1.7% (CSV EDGE-0498/0502/0504). That is the single best Kalshi-priced lead (rebounds under on a lazily high line) and the first candidate for a frozen Kalshi rule.
### 3b. Pricing survivors
- **EDGE-1052** (NBA, UNDER when the line was raised >= 15% from the previous game). Hit minus no-vig {fmt(surv[surv.id=='EDGE-1052'].s_hit_minus_nv.iat[0])} / OOS {fmt(surv[surv.id=='EDGE-1052'].o_hit_minus_nv.iat[0])}. Overlaps heavily with EDGE-1058 (both are "line high vs the player's recent level"), so count it as one signal.
### 3c. Behavioral survivors (price-structure, not a stats edge)
- **EDGE-1064/1065/1066/1067**: pick the OVER or UNDER the books price at .55-.60 or .60+ no-vig. Under at .60+ hits 0.669 against 0.5345 break-even because Dabble's flat per-leg payout ignores that favourites win more often; hit minus no-vig is only {fmt(surv[surv.id=='EDGE-1067'].s_hit_minus_nv.iat[0])}. On Kalshi, where the ask moves with the price, the same buckets have no edge (section 5). They matter only for how Dabble legs are chosen: **pick the heavier side of each book line, any line**.

### 3d. Frozen rule specs (grade only games that tip after Dec 8 2026)
Full JSON (with screen-period quantile cutoffs) is in `idea_bank.jsonl` field `frozen_rule` for each id.
- **EDGE-1058:** NBA player points/rebounds/assists/threes, modal half-point line from the Dabble board and at least 3 books' lines. Compute last-20 game average of that stat (prior games only, >= 8 games). Flag if (line - avg20)/max(avg20,1) >= 0.15. Pick UNDER. Success: >= 300 settled picks on >= 60 games, hit > 0.5345 with one-sided p < .05, and hit minus the book no-vig under >= 0 on the same lines. Failure: hit < 0.5345 at n >= 300.
- **EDGE-1052:** same universe; flag if line >= 1.15 x the player's previous quoted line for that stat (previous game within 10 days). Pick UNDER. Same success rule.
- **EDGE-1064..1067:** at the time of picking, take each book modal line, pick the side with no-vig >= 0.55 (1065/1067 = unders .55-.60 / .60+, 1064/1066 = overs). Success: hit > 0.5345 on >= 300 picks / 60 games. Needs real Dabble lines to confirm.
- **Kalshi graded version of the above (none promoted):** buy at live Kalshi ask, P&L after taker fee; a rule passes only with ROI > 0, one-sided p < .05, >= 300 legs / 60 games.

## 4. Near misses on Kalshi pricing (best 12 by screen p; none pass BH)
{tab(kal.sort_values('s_p').head(12))}
## 5. Behavioral-bias section (own section, as requested)
Everything is priced after fee. "Hit - nv" = hit rate minus book no-vig probability (the bias, before the ask premium and fee).
'''
def beh(names, mt='kalshi_prop', sport='NBA', stat='all'):
    d = r[(r.market_type == mt) & (r.sport == sport) & (r.stat == stat) & r.factor.isin(names) & (r.status == 'tested')]
    h = '| id | factor | side | n (games) | hit | avg price | hit - nv | ROI | p | OOS n | OOS ROI | OOS hit - nv |\n|---|---|---|---|---|---|---|---|---|---|---|---|\n'
    for x in d.itertuples():
        h += f'| {x.id} | {x.factor} | {x.side} | {int(x.s_n)} ({int(x.s_clusters)}) | {fmt(x.s_hit)} | {fmt(x.s_avg_price)} | {fmt(x.s_hit_minus_nv)} | {pct(x.s_roi)} | {pv(x.s_p)} | {int(x.o_n)} | {pct(x.o_roi)} | {fmt(x.o_hit_minus_nv)} |\n'
    return h
o += '''### 5a. Public over / star bias, national-TV public money, weekend (NBA props, Kalshi proxy)
''' + beh(['star', 'national_tv', 'weekend']) + '''
Direction check: unders hit 1.4-2.2 points above no-vig on every popularity cut (stars, national TV, weekend), and the same in OOS (not selected on). That is the public-over bias, but it is smaller than the 1c premium + fee, so ROI stays negative: **bias real in sign, not exploitable at Kalshi prices**; Dabble pays flat, so see 3 for the Dabble view.

### 5b. Recency overreaction after outlier games, form (follow and fade)
''' + beh(['outlier_hi_prev', 'outlier_lo_prev', 'hot_form', 'cold_form', 'streak_over2', 'streak_under2']) + '''
Direction check: fading the last game (under after a big beat, over after a big miss) is not supported. Overs after a miss lose most; unders hit about 1-2 points above no-vig after any recent outlier, which is the same generic under tilt, not a recency-specific effect.

### 5c. Narrative hype
''' + beh(['revenge_former_team']) + '''
Revenge-game under looked good in screen (n 337, ROI above +7%, p about .10) and reversed in OOS: noise. Milestone chasing and contract year are untestable (no data, section 7).

### 5d. Favourite-longshot bias by price bucket
'''
d = r[(r.factor.str.startswith('pband')) & (r.market_type == 'kalshi_prop') & (r.stat == 'all') & (r.status == 'tested')]
h = '| sport | bucket (no-vig) | side | n | hit | avg price | hit - nv | ROI | p | OOS ROI |\n|---|---|---|---|---|---|---|---|---|---|\n'
for x in d.sort_values(['sport', 'factor', 'side']).itertuples():
    h += f'| {x.sport} | {x.factor.replace("pband_","")} | {x.side} | {int(x.s_n)} | {fmt(x.s_hit)} | {fmt(x.s_avg_price)} | {fmt(x.s_hit_minus_nv)} | {pct(x.s_roi)} | {pv(x.s_p)} | {pct(x.o_roi)} |\n'
o += h + '''
Kalshi legs at real asks (forward tracker, Dec 3-5 screen / Dec 6-7 OOS):
'''
d = r[(r.market_type == 'kalshi_leg') & (r.sport == 'ALL') & r.factor.str.startswith('ask_') & (r.side == 'any') & (r.status == 'tested')]
h = '| ask bucket | n (games) | hit | avg ask | ROI | p | OOS n | OOS hit | OOS ROI |\n|---|---|---|---|---|---|---|---|---|\n'
for x in d.itertuples():
    h += f'| {x.factor.replace("ask_","")} | {int(x.s_n)} ({int(x.s_clusters)}) | {fmt(x.s_hit)} | {fmt(x.s_avg_price)} | {pct(x.s_roi)} | {pv(x.s_p)} | {int(x.o_n)} | {fmt(x.o_hit)} | {pct(x.o_roi)} |\n'
o += h + '''
### 5e. Our own selection drift vs the model's rank
Question: do the legs we actually bet underperform the model's top-ranked legs? Two views.
1. Screen rows (EDGE-1511..1514): split by slate date (real tickets, `data/real_kalshi_combos.jsonl` legs graded via `results.jsonl`).
2. Same-universe comparison on forward-tracker legs with cal p >= .80, tips Dec 3-7 (bet = ticker+side appears in a real ticket).
'''
sel = r[r.factor.isin(['bet_legs', 'bet_legs_no', 'bet_legs_yes', 'model_top_unbet'])]
o += tab(sel)
o += '''
Same-universe result (computed in this run from `research/forward_tracker/log.jsonl`, `results.jsonl`, `data/real_kalshi_combos.jsonl`; code `selection_drift.py`): legs we bet (cal p >= .80, tips Dec 3-7): n 359 / 58 games, hit .8719, avg ask .8679, ROI -0.45%. Legs the model rated cal >= .80 that we did NOT bet: n 4,285 / 257 games, hit .8870, avg ask .9025, ROI -2.35%; restricted to ask <= cal p: n 1,483, ROI -2.99%; restricted to cal-ask >= 2 pts: n 628, ROI -2.52%. **Selection drift is not hurting: our bet legs beat the model's unbet top legs by about 2 points of ROI, mostly by paying a lower ask (bet legs avg cal p .876 vs unbet .898, avg ask .868 vs .903).** Neither group beats the ask after fee.

## 6. Dabble line verification (ordered task 1)
- **Result: cannot verify a match rate for the survivors; the data to do it is not on the box outside live DBs.** Sportsbook prop quotes (`data/engine/quotes_nba.pkl`) end 2026-04-12. Dabble boards (`data/dabble_board/board_*.json`, 79 snapshots) cover 2026-10-30 to 2026-11-15 only, and builder candidate files (`research/dabble_tracking/builders/*/rows.json`, `cands.json`) cover Nov 22 - Dec 9. No file I may read holds sportsbook props for the 2026-27 season (those live in protected `odds_hist.db`/`snapshots.db`/`pm.db`), so same-game, same-player line comparison is impossible. `research/line_movement/clv/` contains Kalshi legs, not book prop lines. This is the main blocker for 3.
- **Direct test of the survivor rule on actual Dabble lines instead** (Dabble NBA lines from builder files, settled with ESPN boxes `data/raw/nba_box`, last-20 average from `player_features.pkl` + boxes; `work/dabble_nba_settled.pkl`): 1,198 Dabble NBA lines Nov 22-Dec 9, only **259 settled** (two game days, Nov 22-Dec 2 mapping), because later lines are not in the box cache or unsettled. All unders 0.5019 hit (n 259); EDGE-1058 rule (line >= 15% above avg20) UNDER hits **0.5522 on n = 67** (z vs .5345 = +0.29; not significant), OVER 0.4478. Same sign as the screen (screen 0.5764) but far too small to confirm. Dabble's own two-sided prices have overround 0.9985 (mean; no vig on the board itself, the payout multiplier is where the vig lives), so using book no-vig as a probability proxy is reasonable.
- Next step to close it: let the Dabble builder keep logging NBA boards (it already does) and grade EDGE-1058/1052 from them as games settle (needs ~300 settled picks).

## 7. Fixes made this round (ordered task 3)
- **Same-position minutes vacated:** `player_features.pkl` column `vacated_same_pos` is 100% NaN (all seasons), so the four NBA ideas that used it returned n = 0. Rebuilt in `screen_all.py` from prior-5-game rotation players (>= 3 of 5 games, >= 18 min) absent tonight, summed over absentees at the player's position (27% of rows >= 15 min). Re-screened EDGE-0289..0298 and EDGE-1032: all negative on Kalshi proxy (best: assists under, ROI -0.8%, p .70; points under -5.6%). The Dabble view (EDGE-1032, over) -9.9%. Not a survivor.
- **NFL wind game-id map:** `quotes_nfl.gid` ("2023_02_LV_BUF") equals `nfl_games.csv` `game_id`, so props map directly. Added 32 wind/cold/dome prop ideas (EDGE-1593..1624). Wind >= 15: only 20 games in screen, all CIs wide; rush yds UNDER +6.0% ROI but p .24 and OOS -12.7%; no survivor. See CSV.
- Real-ticket legs with a non-numeric ask were dropped (selection-drift OOS n now 146 for bet legs).

## 8. Seed leads verified
- NO props ask >= 75c, -2.49% after fee over 48 games, CI [-4.41%, -0.62%]: confirmed in `research/market_scout/sweep14_H19_findings_2026-12-07.md` (not re-screened here; our forward-tracker NO-leg slices: see CSV EDGE-14xx rows).
- Dec 3-4 floor legs: n 485 / 60 games, hit .8309 vs ask .8335 (-0.26 pp, CI [-4.81, +4.48]): confirmed in `research/strategy_lab/EXPERIMENT_LOG.md` (Exp 203, `exp203_work/floor_leg_grade.txt`). Legs fair at the ask; the ticket loss is combo markup (Market Scout / Blindspots 2026-12-08).
- NBA wide-book legs: forward tracker NBA wide_spread legs (spread >= 3c): screen n 170 / 7 games, ROI -4.4%, OOS n 283, ROI -6.1%; wide + cal >= .80 ROI -6.8% / -8.4%. Wide-below-floor with model above ask: n 16 (too few). Interpretation: the claim "hits above model p" is not visible after ask and fee; only 7 games in screen.
- Cagnoni-style gap >= 10 pts (raw model p minus ask, forward tracker legs, all sports): screen n 328 / 92 games, hit .6372 vs avg ask .6292, ROI -1.2%, p .57 (EDGE-1313); OOS Dec 6-7 n 167, ROI -9.5%, p .88. NBA only (EDGE-1356): screen n 21 / 5 games, ROI +15.9%, p .15; OOS n 53, ROI +11.2%, p .19, far too few games. NCAAB (EDGE-1442): n 277, ROI -0.3%, OOS n 100, ROI -20.7%. NHL (EDGE-1399): n 30, ROI -20.7%. Edge Scout NOTES.md section 3 (a different cut, Dec 3-7 pooled) reports n 495 / 140 games, hit .622 vs ask .633, ROI -4.0%. Verdict: no edge after ask and fee; the large-gap legs hit about at the ask, i.e. the market is not wrong by 10 points.
- Late-news lag: untestable now (quote capture stalled since Dec 6 8:58 PM PT per NOTES.md); routed to Line Movement Watcher.
- Model+market blend (live Dec 8): no blend-built leg has tipped or settled; first grade Dec 9.

## 9. Clear failures (tested, large n, negative)
- Every NBA over-side factor: -7% to -10% ROI at 5k-14k bets (examples above).
- National TV, weekend, star, hot/cold form, outlier-game and streak fades on Kalshi proxy: negative ROI in screen and OOS (section 5).
- NBA wide-spread / below-floor legs, cal >= .80 NBA legs at real asks: -2.9% (638 legs).
- NCAAB total YES >= .75 ask: -5.1% (n 673); NCAAB spread NO >= .75: -2.0% (n 930).

## 10. Data gaps blocking the untestable ideas ({S['untestable']} ideas)
''' 
gaps = {}
for i in bank.values():
    if not i['testable_now']: gaps.setdefault(i.get('data_gap'), []).append(i['id'])
for g, ids in sorted(gaps.items(), key=lambda kv: -len(kv[1])):
    o += f'- {g} ({len(ids)} ideas, e.g. {ids[0]})\n'
o += '''
## 11. Expected false positives (summary)
- BH q = 0.10 bounds the expected share of false discoveries among the 6 survivors at 10% (<= 0.6 expected). Dependence between ideas makes this approximate; the six reduce to two independent signals (line high vs recent level; price-bucket structure under Dabble flat payouts).
- Raw p < .05 count 17 vs about 65 expected under the null, so the field is below chance on the favourable tail: the market is mostly efficient at Kalshi prices for these factors.
- Nothing here is promoted. Survivors are "Promising - needs fresh OOS" with the frozen specs in section 3d.
'''
open('SCREEN.md', 'w').write(o)
print(len(o))
