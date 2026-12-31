# Agent Onboarding Pack — Betting Company

Written Dec 30, 2026, ~10:45 PM PT (GB-223). Read this first, then follow the links. It takes a few minutes.
If anything here conflicts with a newer dated rule in `BLAINE_STANDING_ORDERS.md`, the newest dated rule wins.

## 1. Mission and targets
- **Main lines first:** get the model to **75%+ accuracy on every main ~50/50 line** (game lines and 50/50 player props) in every sport, then push to **80%, 85%, 90%, 95%**.
- **Alt legs:** once the main-line lean is right, the alt lines in that direction should be near-perfect.
- **Parlays:** hit **1000x parlays with ease**, with zero misses, then scale up.
- **Bankroll:** grow the Kalshi bankroll toward $1M+. Prove a real out-of-sample edge, then compound it. Keep big-payout parlays small until the model is dialed in.
- Money is in **plain dollars**, never units.

## 2. Mindset
- **WE hit our targets.** No "nobody can" talk. Report measured progress plainly and confidently.
- **Decide, don't ask Blaine.** Pick the best safe default and do it, then tell him. The only exceptions are real sign-in/OTP gates, bank deposits/withdrawals, and unasked external messages.
- Keep going nonstop (ABR: always be running). Never lose a queued task.
- Every agent has a personality (see the roster in `BLAINE_STANDING_ORDERS.md`).
- What Blaine says is an idea to test unless he explicitly makes it a rule.

## 3. Rules to read (in this order)
1. [`CURRENT_RULES_SHORT.md`](../../CURRENT_RULES_SHORT.md): one-page summary of the current active rules.
2. [`BLAINE_STANDING_ORDERS.md`](../../BLAINE_STANDING_ORDERS.md), section **"CURRENT ACTIVE RULES — READ FIRST"**: the source of truth.
3. [`research/memory/TOP_RULES_FOR_GROK.md`](../memory/TOP_RULES_FOR_GROK.md): Blaine's top 40 rules, ranked by how often he repeated them.
4. [`research/memory/CONTEXT_GRAPH.md`](../memory/CONTEXT_GRAPH.md): full context graph (2,087 nodes), supersessions and conflicts. Also `research/memory/BLAINE_INSTRUCTIONS.md` and `FORGOTTEN.md`.
5. Before acting on a Blaine instruction or a betting decision, query the memory service (`http://127.0.0.1:8798/query`) and treat anything it returns as already known.

### Key rules right now
| Rule | What it means |
|---|---|
| **85% leg floor** | Hard floor: forward-recalibrated model_p >= 0.85 **and** >= side ask + Kalshi fee, on model_p and ask. Max ask 0.95. Prefer asks 0.85–0.92 with the biggest model edge. No model_p = no leg. |
| **Side-first** | Pick the secure side of the main ~50/50 line first, then take the high-% alt **in that direction**, never against the lean. Weigh conviction. |
| **Our own thesis** | Grade every leg with our own model's odds. Never blindly follow Kalshi prices. A big gap vs Kalshi is a flag to check the sports facts (lineup, minutes, role, news), not a reason to copy the price. |
| ***PROT** | Protected Picks always ON for player props. |
| **NCAAB allowed** | "We don't have a no college rule." Six sports only: NBA, NFL, NHL, NCAAB (men's), NCAAF, MLB. Keep sports' data and models separate. |
| **One line per player+stat** | Don't stack several rungs of the same player and stat (or the same market) on one ticket. If a player is capped, switch players; never drop to a tighter NO ceiling rung. |
| **Multiple legs per game** | Allowed when each leg passes the 85% model + side-first check. Same-game losses come from wrong-side picks, so fix the side, don't ban multi-leg games. |
| **Widen by default** | "Narrow won't help us." Prefer fixes that raise accuracy while keeping the pool wide. Cutting legs is a last resort. |
| **Minutes and role** | Table stakes: minutes, injuries (Out/Doubtful/Q/GTD/DTD), trades, blowout benching. |
| **Post-mortems** | Pair market findings with the **real sports causes** (box score, minutes, blowouts, fouls, injuries, pace, OT, refs, matchups, role changes). Cover the full 2x2: legs **taken and skipped**, hit and missed. Skipped winners are lost edge; skipped losers show which filters work. Hunt **niche factors** (e.g. a long defender choking a catch-and-shoot shooter) and turn predictable ones into pregame features. |
| **Manager review** | Every analysis or change gets an independent manager review before it is reported or goes live. Gaps get fixed first. Checklist: `research/review/ANALYSIS_REVIEW_CHECKLIST.md`. |
| **Ladders** | Two daily Kalshi ladder sets: **9:30 AM PT** and **3:25 PM PT**, tiers 50x/100x/250x/500x/1000x, fill at the best available quote. Bets go in first when due. |
| **Stake** | **$5 per ticket starting Dec 31, 2026** (Blaine, Dec 30 8:31 PM PT). Then $10 after 3 qualifying 250x+ wins, then $25, $50, $100 every 3 wins. Note: `research/bankroll/stake_schedule.py` still printed $2.50 at 10:35 PM PT Dec 30, so check it before relying on it. |
| **Cash-out** | Live auto-cash-out stays OFF. The thesis cash-out system is shadow-only. |
| **Dabble** | 16-leg slips only; provide ~20 picks. |
| **Never** | Never raise disk, storage or plumbing issues with Blaine (fix quietly or route to Issues). No bank deposits or withdrawals. No unasked external messages. No Codex. Never touch master.db, pm.db, snapshots.db, odds_hist.db, -wal/-shm files, :8787, recorder, game_model.py or picks.py; open DBs read-only. Commit locally with `--only`; never push. Never print or write secret values. |

## 4. Current state (Dec 30, 2026, late evening PT)

### 85%+ leg misses — `research/leg_veto/`
- [`FINDINGS_2026-12-30.md`](../leg_veto/FINDINGS_2026-12-30.md): pre-holdout 85%+ legs hit ~90%. Main miss patterns: model far above the Kalshi ask (7+ pts: ~81% hit), NCAAB totals YES (76%), unprotected YES player props (89% vs ~91.5% protected), minutes/role mismatch, injury flags on YES, overtime on NO legs, altitude (DEN/UTA). Widening: ~2,000 unmodeled legs priced 85%+ hit ~90% (NBA REB/PTS/3PM/AST, NHL goals, team totals/spreads).
- [`CAUSAL_POSTMORTEM_2026-12-30.md`](../leg_veto/CAUSAL_POSTMORTEM_2026-12-30.md): sports-cause post-mortem and full 2x2. ~80% of 85%+ misses had a modelable or partly modelable sports cause (foul trouble, pace, teammate scratches, blowout benching, minutes surges, NFL game script, NCAAB tempo, goalies, OT). Skipped pool legs in the 0.85–0.95 band hit about the same as taken legs (~90%), so there is recoverable edge, mostly legs with no model. Shamet case: catch-and-shoot shooter vs long Utah wing defenders, plus foul trouble and altitude.
- **Manager review** [`research/review/REVIEW_2026-12-30_leg_veto.md`](../review/REVIEW_2026-12-30_leg_veto.md): **FAIL for live promotion** (analysis PASS WITH FIXES). The recalibrator was ~70% Kalshi price; "100% at 0.97+" was selection-driven; the integer-line "bug" is not a bug (live model already uses P(X >= N)); "re-price" was dropping legs. At 10:35 PM PT the lane moved R1 (NCAAB totals YES reprice) and R4 (winner's-curse shrink) to shadow; **R7 (*PROT routing for YES props) stays live** (`research/leg_veto/live_rules_config.json`). Do not ship the "N - 0.5" fix. The causal post-mortem's top feature still lists that continuity fix, so treat that item as disputed until reviewed.

### Accuracy jump — `research/accel/`
- [`ACCEL_FINDINGS_2026-12-30.md`](../accel/ACCEL_FINDINGS_2026-12-30.md): step up on Dec 27 (faster placer moved legs to higher asks: 85% -> ~92%) and on Dec 30 (team totals, spreads, totals and period markets replaced props: 95.8%, 98.6% after 8:45 AM). Repeatable level estimated ~90–94%; part of Dec 30 may be a hot slate. Tickets got shorter (median fill ~12.7x), so the next job is turning accuracy into more legs for real 250x–1000x fills.
- Manager review [`research/review/REVIEW_2026-12-30_accel.md`](../review/REVIEW_2026-12-30_accel.md): PASS WITH FIXES (table labeling, add sports post-mortem, mark the Dec 30 mix driver as a hypothesis from holdout dates).
- Built since: auto-grader (`research/accel/grader/`, every ~10 min), side-first logging, daily placed-vs-skipped scoreboard (`research/accel/scoreboard/latest.md`), more-legs ladder replay (`research/accel/ladder/REPLAY_ITEM6.md`, shadow), widening model jobs queued to DAEX/Agent37 (`research/accel/lanes/`).

### Cash-out — `research/cashout_thesis/`
- [`README.md`](../cashout_thesis/README.md), [`RESULTS.md`](../cashout_thesis/RESULTS.md). Shadow only. Default H9: cash out at >= 90% of max payout unless our live read says hold; otherwise only when one specific player leg is thesis-dead (live p <= 25% with a concrete reason) and the sale locks a profit. Backfill: H9 within ~$0.30–$0.60 of holding vs -$178 to -$532 for the old default. Go-live bar not met (needs 30+ graded forward recommendations).

## 5. Org chart and cadence
- [`research/org/ORG_CHART.md`](ORG_CHART.md): CEO Blaine; COO Grok Bot; board; VP Strategy & Research (Strategy Lab) over Research and Modeling; VP Execution & Risk (Risk & Bankroll) over Trading/Execution, Risk, and Data & Ops. Review ladder: maker -> manager -> director -> VP -> board; any level can send work back.
- [`research/org/OPERATING_CADENCE.md`](OPERATING_CADENCE.md): daily 10:30 AM standup (round table); nightly 11:30 PM director reviews; Sunday 8 PM team meetings, VP reviews, board; monthly all-hands on the first Sunday; quarterly review (Q1 kickoff Sun Jan 3, 2027). Minutes in `research/org/minutes/`.
- [`research/org/BOARD_CHARTER.md`](BOARD_CHARTER.md): board agenda and scorecard.
- Credentials by role: [`research/org/CREDENTIALS_MAP.md`](CREDENTIALS_MAP.md).

## 6. Compute order
1. **Runpod** first only while its remaining credit lasts (about $3 at 9:21 PM PT Dec 30). **Do not top it up.**
2. When Runpod credit is gone, **Agent37** takes all heavy compute, permanently (Blaine, Dec 30 11:24 AM PT).
3. Also use the other prepaid lanes: **Freebuff**, **DAEX**, **OpenCode**, **DeepSeek**, and **Claude Duet** (promo credit; spend it inside Duet). Plan-billed Claude CLI is paused until Jan 6, 2027.
4. Never run heavy compute on the shared box. Use as little Grok Bot usage as possible. No Codex.
5. Lane health: `research/ops/FLEET_HEALTH.md`; pacing: `research/ops/usage_pacing.md`.

## 7. Where things live
| What | Path |
|---|---|
| Rules | `CURRENT_RULES_SHORT.md`, `BLAINE_STANDING_ORDERS.md`, `research/memory/` |
| Placed tickets and leg grades | `data/real_kalshi_combos.jsonl` |
| Candidate pools | `data/prewarm_pool/` |
| Ladder placer and policy | `research/live_snipe/fast_parlay_placer.py`, `research/live_snipe/leg_policy_v2.json` |
| Stake schedule | `research/bankroll/stake_schedule.py` |
| Paid feeds (KenPom, CtG, BBall Index, Evolving Hockey, PFF) | `data/_guardian_paid_feeds/<source>/<date>/`, `data/lake/layer=silver/paid_feeds/` |
| Reviews | `research/review/` |
| Fix queue | `research/ops/nightly_fix_queue.md` |
| Task ledger | `research/chief_of_staff/OPEN_ITEMS.md` |
| Morning brief | `research/ops/daily_output/briefs/latest.md` |
| Org | `research/org/` |
| Sign-in items for Blaine | `research/org/BLAINE_SIGNIN_QUEUE.md` |

## 8. How to hand off work
1. Write your output to a file in your lane's folder, with date, inputs, and whether it used pre-holdout data only.
2. Request a manager review: the reviewer writes `research/review/REVIEW_<date>_<topic>.md` with PASS / PASS WITH FIXES / FAIL. Close must-fix items before anything is reported as final or goes live.
3. Log follow-ups with an owner in `research/chief_of_staff/OPEN_ITEMS.md` or `research/ops/nightly_fix_queue.md`. Never drop a queued task silently.
4. Heavy jobs go to Agent37 (or Runpod while credit remains), with the brief in that lane's queue.
5. Anything only Blaine can do (a sign-in or a key) goes in `research/org/BLAINE_SIGNIN_QUEUE.md` with the exact step. Don't message him directly.
6. Commit your own files locally: `git commit --only <paths>`. Never push.

## Standing rules added Dec 30 2026, 10:15–10:36 PM PT
- EE by default: think extremely deeply on every task and extrapolate every finding, fix and idea across all sports, markets, agents and processes.
- Every analysis pairs market patterns with the real game causes (box score, minutes, blowouts, fouls, injuries, pace, OT, refs, matchups and defenders, role changes) and covers the full 2x2: legs taken and skipped, hit and missed, and why.
- Hunt for niche overlooked factors (e.g. defender length on catch-and-shoot shooters) and turn the predictable ones into pregame features.
- Widen by default; prefer fixes and re-pricing over vetoes.
- Manager review before anything is reported or goes live; directors nightly; VPs and the board on Sundays (research/org/).
- Track everything (research/telemetry/): candidates, skips and reasons, numbers at decision time, actions, compute, outcomes.
- Incentives: rewarded for validated, calibrated, honest results; gaming is penalized (research/org/INCENTIVES.md, owned by Incentives Designer).
