# 2026-11-14 overnight (Grok Bot, no Codex): Nov 13 real-ticket forensics + Kalshi-settled rule-pool calibration

Run ~01:15–02:10 PT Sat Nov 14 2026. Paper only. No orders, no Codex, nothing deleted, frozen lists / data/real_bets untouched.
The Nov 13 props panel was already graded at 22:10 PT (T1 fail, big-gap overconfidence confirmed, H_role and H-CEIL null),
so tonight covers what that panel can't: **game lines, and the actual tickets, graded by Kalshi's own settlements.**

## Method
- `settle.py` / `settle_missing.py`: read-only public Kalshi API (`/markets?event_ticker=`, `/markets/{ticker}`). 3,049 markets were settled, plus all 5 combo markets (all `finalized`, result `no`). `scalar` results count as void.
- `analyze.py`: grades the 5 placed tickets' legs (placed.json). Two-sided universe built from the 15:53 PT pregame capture (scored.json + markets_raw.json); the rule-eligible filter mirrors pool13.py (p≥.75, ask≥.75, gap<.08, game gap≤.05, ask−bid≤.06, no PRA/ML, no hard rejects). Game-cluster bootstrap (seed 14, 4,000 reps). No refits.
- `replicate.py` / `pooled.py`: the same grading on the Nov 10 and Nov 12 one-off captures, pooled over 36 games. This is exploratory, not pre-registered.

## 1. Nov 13 real tickets: all 5 LOST ($4.44 staked)
| ticket | legs | misses | exp. misses @ask | exp. @model | joint @ask | missed legs |
|---|---|---|---|---|---|---|
| T50 58.5x | 29 | **2** | 3.8 | 5.9 | 1.62% | Myles Turner NOT 4+ threes (hit 4), Davion Mitchell NOT 12+ ast (CLE@MIA) |
| T100 102.8x | 40 | 9 | 4.6 | 7.8 | 0.69% | MEM@NOP ×4 (MEM blowout: spread 13.5, MEM TT 129.5, Bey reb, Coward ast), GSW@SAS ×4 (SAS by >24.5, GSW TT>88.5, Castle 25+ pts, Champagnie 8+ reb), Lillard 6+ threes |
| T250 18.75x | 41 | **2** | 3.8 | 7.6 | 1.76% | Giddey NOT 10+ reb, Derrick Jones Jr. NOT 4+ threes |
| T500 519x | 55 | 6 | 6.0 | 10.0 | 0.15% | MEM by >15.5, SAS by >26.5, MIA TT>128.5, GSW TT>86.5, Wiggins 4+ ast, Castle 4+ threes |
| T1000 779x | 73 | 6 | 7.0 | 13.9 | 0.056% | the same 6 as T500 (T1000 ⊃ T500; all 18 extra legs hit) |

- Leg level: 213/238 hit (89.5%). Expected misses at Kalshi asks were 25.3 and we got 25. **The legs were priced correctly. The tickets lost because 29–73 legs at ~90% each should produce 4–7 misses.** The joint chance at the ask was 0.06–1.8%, as reported at placement.
- T50 and T250 were 2-leg near misses. Neither miss repeats a pattern (one threes leg, one assists, one rebounds).
- Problem: T500/T1000 reused games from T50/T100/T250, and T1000 is a superset of T500. That breaks the one-game-per-night rule (prep noted that no distinct games were left after Blaine asked for 5 tickets). The MEM@NOP and GSW@SAS blowouts and CLE@MIA busted 3–4 tickets at once.

## 2. Rule-eligible pool, Kalshi-settled (Nov 13, 9 games, n=482)
- Hit 90.7% vs mean ask 90.6% (hit−ask +0.001 [−0.063, +0.058]), model mean 84.9%. **The ask is calibrated.** LL model 0.338 vs mid 0.305; model−mid +0.033 [+0.020, +0.053], so the market beats the model.
- Props (n=163): hit 91.4% vs ask 92.7% vs model 79.4%. In this selected region the model is far *under*-confident (hit−p +0.120 [+0.082, +0.163]). That is a regression-to-market selection effect, so it confirms "price legs at the ask".
- H-CEIL on Kalshi settlements: ask≥.85 hit−ask −0.010 [−0.065, +0.040] (n=418) vs <.85 +0.068 [−0.060, +0.193] (n=64). Null, so no 0.85 ceiling (agrees with the 22:10 panel grade).
- H_role: 0 rule-eligible NBA props had proj_min<24 (pool filters already exclude them), so it isn't testable here.
- Gap-8 dropped set (all game lines, n=11, 3 games): hit 63.6% vs ask 79.1% vs model 89.1%. Directionally supports the drop rule, but n is too small to read.
- Side split: YES 98.7% vs ask 89.8% (n=156); NO 86.8% vs 91.0% (n=326, −4.2pp [−12.9, +3.5]). This did not hold on other days (Nov 10 NO −0.0pp; Nov 11's prior under-side finding was the opposite). Read as noise.

## 3. Pooled Nov 10 + 12 + 13 (36 games, n=988): alt-SPREAD legs are the weak class
| class | n | hit | ask | hit−ask [95% CI] | days negative |
|---|---|---|---|---|---|
| all rule legs | 988 | 88.3% | 90.1% | −0.019 [−0.062, +0.021] | — |
| **SPREAD (≈all NO "X wins by over N")** | 221 | **82.4%** | 89.7% | **−0.073 [−0.174, +0.020]** | 3/3 (−10.8, −6.8, −5.4pp) |
| SPREAD NO side | 212 | 81.6% | 90.0% | −0.084 [−0.191, +0.013] | |
| TOTAL | 274 | 91.6% | 88.9% | +0.027 [−0.035, +0.082] | 1/3 |
| TEAM_TOTAL | 230 | 86.5% | 88.7% | −0.022 [−0.103, +0.049] | 1/3 (Nov 12 −15pp) |
| PROP (Nov 12–13) | 263 | 91.3% | 93.0% | −0.017 [−0.050, +0.016] | |
| GAME ex-SPREAD | 504 | 89.3% | 88.8% | +0.005 [−0.061, +0.059] | |
- Over all rule legs, model−mid LL is +0.015 [+0.0003, +0.030]: the market beats the model again.
- Alt-spread "NOT wins by over N" legs (blowout insurance) underran their asks on every day, by about 7pp. The CI still crosses 0 because blowouts cluster within a game (many rungs fail together). The Kalshi ask on these looks rich, the same "agreement legs ~1.6pp rich" pattern but stronger.

## Decision
**NOT PROMOTED. No rule or model change.** Nothing here passed a pre-registered test. The spread finding is retrospective and its CI includes 0.
Kept: 75% floor, gap-8 drop, joint at Kalshi asks with fill haircut, no 0.85 ceiling, no minutes<24 exclusion.

## Next test (pre-registered: research/grok_work/daily_panel/PREREG_SPREAD_2026-11-14.md)
H_SPREAD: on pooled Nov 14–16 Kalshi-settled rule-eligible NO-side SPREAD legs (15:30–16:00 PT pregame capture, same filter), hit−ask < 0 with game-cluster 95% CI upper < 0, minimum 30 games. If it passes, cap at 1 spread leg per game and require spread ask ≤ 0.88 on tickets. Also re-grade any one-game reuse across tickets.
