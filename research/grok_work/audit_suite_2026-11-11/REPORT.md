# Audit suite — 2026-11-11

Plain-English findings from the three Rusty Bill audit methods we did not already have as standing, runnable checks: the Data Leakage Detective, the Expected Value Inspector, and the Performance Stress Tester.

Source thread: [Rusty_Bill, 2026-11-10](https://x.com/Rusty_Bill/status/2120266980137767335) (1:26 PM PT). The work is research only. The model was not changed. Frozen and sealed files, `data/real_bets` receipts, and the running app/recorder were not touched. No new real bets were placed.

How to rerun, from this folder:

```sh
python3 run_all.py
python3 -m unittest leakage_detective
```

Numbers below are from `results/leakage.json`, `results/ev.json`, and `results/stress.json`.

---

## 1. Data Leakage Detective

The checks look for information that would not have been available when a historical prediction or freeze was made: injury stamps, closing odds, box scores, updated projections, and any timestamp after tip-off.

**Confirmed leak (one).**

1,090 quotes in `master.quotes` are flagged `pregame=1` but were fetched after the game had started. All of them are NHL, all from a short window 2–40 minutes after tip-off (longest delay 40.3 minutes), in games whose ESPN event ids join cleanly. In-game Kalshi prices must not be treated as a pregame line or as the price a historical prediction “saw.” The detector will keep failing a unit test on this until those rows are excluded from any pregame backtest or CLV join. The quotes table itself was not edited.

**What looks clean.**

- All 24,539 locked `forecasts` rows with a start time were locked before tip-off. Realized `actual` / `y` values appear only after `graded_at`, never before the lock.
- No scheduled pregame, freeze-slot, or ranked-list `pick_log` row was shown at or after tip-off (0 of 147,669 timestamped pregame/list rows). 187 legs shown after start are live / in-game ticket receipts and are labeled that way.
- Paper-trial ticket quotes and freeze stamps (41 legs, Nov 6 and Nov 10) are all before tip-off.
- The locked Nov 10 minutes-gap panel (1,441 rows) has quote times before tip-off.
- Sampled NBA/NHL/NFL prediction objects do not carry realized box-score or closing-odds field names in the forecast payload. NBA prediction files that join to `events.start_utc` were generated before tip-off; `blowout_asof` is also before start.
- Dabble delivered slips have board/delivery stamps before each leg’s start when both times exist (561 legs).
- `game_context` feature names do not include final scores or results.

**Warnings, not proven leaks.**

- **NHL/NFL event ids do not join.** 5,556 of 9,717 prediction-file players use a league-native event id (for example NHL `2026020262`) while `events.event_id` is ESPN (`401892539`). Those files cannot be cleared by a timestamp join. One example: `nhl_2026-11-06.json` was generated at 9:22 PM PT on Nov 6, which is after a typical evening start, but the starts could not be matched. An id map is needed before anyone treats those files as audited pregame snapshots.
- **Same-day appearance counts.** 3,298 mapped players have `history_asof` on or after the game’s PT date. If “as of today” includes an earlier box score from the same afternoon, an evening prediction can see intra-day results. This is a risk, not proof that the same game’s box was used.
- **Game-line history is mostly documented closes.** 14,921 of 29,588 `game_lines` rows are closing lines (`is_close=1`, `is_open=0`), largely from nflverse. Betting a close is a CLV-style study, not a score leak, but those prices were not a morning open. Do not treat them as the price a pregame ticket could have gotten earlier in the day.
- 6,228 older `pick_log` rows have no `start_utc`, so a tip-off check cannot be applied to them.
- Closing odds stored later on pregame `pick_log` rows (`close_fair`) were written after tip-off, not before the capture. 1,643 cases where `market_nv` equals `close_fair` are consistent with an unchanged line, not with overwriting the capture using the close.

---

## 4. Expected Value Inspector

EV is expected net per $1 risked: `p_hit * (gross payout / stake) - 1`. Kalshi all-in cost is `contracts * yes_price + taker fee` (July 7, 2026 schedule). Combo tickets compare the posted product of asks with the live RFQ fill after fees. Dabble app multipliers are used only when a slip actually captured them.

**Real Kalshi tickets (the number that matters).**

19 pregame tickets had enough recorded fields to price; 12 of those have both a model joint and an all-in multiple.

- Mean model EV at the *posted* multiple: **−4.0%**.
- Mean model EV at the *actual all-in fill*: **−28.9%**.
- 5 tickets looked +EV at posted; 4 still looked +EV after the fill; **1 posted-plus edge vanished** once the RFQ discount was applied (order `01a18931-…`, 49 legs, posted 1,882x, filled 779x: EV went from +50% to −38%).
- Tonight’s three 18-leg 75%+ tickets (T150, T1_00a, T100b) were already **negative EV at the posted price** (about −66% to −71%), and worse at the fill (about −81% to −83%). Naive joint is about 0.9–1.2%; the all-in price implies 4.8–6.8%. Independence already loses to the price; same-game correlation would make the true joint even lower.
- The three shorter Nov 10 tickets that *did* fill near posted still show +EV under independence: the 8-leg 72x (joint 3.24% vs implied 1.39%, EV +133%), the 9-leg 55x (2.22% vs 1.82%, EV +22%), and the 10-leg 99.5x (1.56% vs 1.01%, EV +56%). Those three are still pending. The +EV here is only as good as the independence assumption and the uncalibrated joint.

Including live tickets, 2 of 9 posted-plus edges vanished at execution; mean exec EV across 17 priced tickets is **−5.8%**.

**Paper trial (Nov 6–10).**

Six paper tickets (three settled on Nov 6, three still pending Nov 10) have *illustrative* multiples only — no executable combo quote. Under independence, those multiples imply enormous EV (+13 to +22 per dollar). That is not a tradable number. The three settled Nov 6 tickets all lost, **−$6.00** on $6.00 modeled stake. A short-stack RFQ haircut (3–4%, taken from how 8–10 leg tickets filled on Nov 10) barely moves the illustrative EV. The honest label remains: unverified, not a fill.

**Dabble.**

Only three slips captured an app multiplier (the Oct 21 entries). Two have no recorded joint, so EV cannot be computed. The third (2,500x, joint 0.065%) has an illustrative EV of +63% under independence, with no later confirmation that the joint was calibrated. The other 34 slips, including every Nov 6 and Nov 10 delivery, have **no captured app multiplier**, so EV was not inferred from public board decimals.

The 188 settled Dabble rows in `ticket_log` are a different object: they carry a builder `ev` against a *standard table*, not an app-captured slip multiplier. 128 of 188 had a positive recorded ev (mean +18.7%). Realized PnL on those same rows is a large loss (see the stress test). Apparent table EV did not show up in results.

**Locked Nov 10 panel (1,441 pregame NBA markets).**

On each market the inspector takes the side with the higher model all-in EV (this is a diagnostic, not a bet list):

- Mean model EV at the raw ask, no fee: **+13.0%**.
- Mean model EV after the Kalshi taker fee: **+9.4%**.
- Mean *no-vig market* EV on that same selected side, after fees: **−7.0%**.
- 1,027 sides look +EV at the ask; 874 still look +EV after the fee; **153 of those 1,027 apparent edges (14.9%) vanish once the fee is included.**

The remaining “+9.4%” is the model’s claim, not a settled result. The no-vig baseline on the same sides is negative, and the log-loss test below says the market is the better probability on the full pregame menu. So most of that panel edge is “the model is more confident than the ask,” not “the price is wrong in a way the market already agrees with.”

---

## 8. Performance Stress Tester

Tickets were resampled by *game* (4,000 bootstrap draws, seed 20261111). A multi-game parlay is included only as often as its least-drawn game, so same-game legs stay together.

**Pregame real Kalshi (settled).**

40 tickets, 113 games, $96.02 staked, **−$91.60** net, ROI **−95.4%**, 1 win and 39 losses, max drawdown $91.60 (the whole bankroll path). The game-clustered 95% interval is **[−100%, −39.7%]**. That interval is entirely below zero. None of the 4,000 bootstrap samples is profitable. This is not a small-sample fluke around a hidden positive edge. It is a losing long-stack combo record.

(The three pending Nov 10 tickets that still show +EV under independence are *not* in this settled ROI.)

**Dabble `ticket_log` (settled).**

188 tickets, only 29 distinct games, $940 staked, **−$539.50** net, ROI **−57.4%**, 23 wins, 156 losses, 9 pushes/returns. The 95% interval is **[−100%, +100%]** because so few game clusters and a heavy-tailed payout table can swing the resample. 29 games is not enough to call this either a durable edge or a proven negative one.

**Combined pregame real-money (Kalshi + Dabble).**

228 tickets, 142 games, $1,036.02 staked, **−$631.10** net, ROI **−60.9%**. 95% interval **[−100%, +49.2%]**, which *does* include zero because the Dabble tail is wide. About 10% of combined bootstrap samples are profitable.

**Paper trial.**

3 settled tickets, $6 staked, **−$6.00**, ROI −100%. Too small for a useful interval.

**Log loss versus the market.**

23,355 graded scheduled-pregame legs in 187 games (shown before tip-off, with a model probability and a no-vig / fair market probability):

- Mean log loss, model: **0.693**
- Mean log loss, market: **0.660**
- Δ (model − market): **+0.033** (the model *loses*)
- Game-clustered 95% interval: **[+0.014, +0.054]**, which excludes zero
- Hit rate 54.2% versus mean model p 53.1% (the *full menu* is slightly conservative, not overconfident)
- Chance the bootstrap has the model beating the market: 0.025%

The selected-leg overconfidence problem (high-p unders, top-k edges) is real and already documented elsewhere. On the *full offered pregame menu*, the market is simply the better probability, and that gap is larger than game-level noise.

**What sample would be needed to claim a durable edge.**

At the current per-game ROI standard deviation (~0.30 on pregame Kalshi):

- About **138 games** for a 95% interval to exclude zero at a true +5% ROI
- About **282 games** for 80% power to detect that +5% edge
- We have **113** pregame Kalshi games in the settled record, and they show a *negative* edge whose interval already excludes zero the wrong way

To confirm a 0.01 log-loss improvement versus the market at the current per-game delta SD (0.073): about **207 games** for a 95% interval, **423 games** for 80% power. We already have 187 games, and the observed delta is a *market* win of 0.033, already excluding zero.

A durable *positive* edge should not be claimed until a prospective, pregame, execution-priced record has a game-clustered interval that excludes zero in the profitable direction and has been stable across more than one slate period. Losing tickets stay in the denominator.

---

## How existing work already covers the other five methods — and the gaps

**2. Backtesting auditor (partial).** The paper trial (Nov 6 to Dec 5) is prospective: missed days (Nov 7–9) were recorded as missed, not filled in after the fact. Losing paper and real tickets stay in the ledger. Live legs are tagged and should stay out of a pregame track record (187 such legs were found). Gap: older research backtests still lean on documented closing lines, and there is no single audit that every historical qualification rule was frozen before kickoff.

**3. Probability calibration (covered, with a known hole).** Calibration buckets, Brier, log loss, reliability-style boards, and out-of-sample dates already exist (`calibration_board`, calibaudit rounds, `tail_calib_2026-11-10`, `under_overconf_2026-11-10`, form C, 50/50 blend, an ECAP attempt). The standing result is that the *full menu* is close to calibrated or slightly conservative, while *selected* high-p legs — especially unders — are overconfident. Operational certificates are still zero, on purpose. Gap: date N is still small for the selected-leg correction; do not refit a haircut on the night you are scoring.

**5. Bias hunter (covered in pieces).** Paper grades already split by league, stat, direction, and main vs alt. Minutes-error work shows misses running long. Nov 10 minutes-gap was confounded by late Outs. Gap: there is no one standing report that breaks error by player, team, opponent, and time period with confidence intervals and a minimum sample, and then holds a change out to later games.

**6. Correlation analyzer (covered in pieces).** Same-team residual correlation, a frozen Gaussian copula, and “joint vs payout-implied” on tickets are already in use. Nov 10 RFQ data made the practical point: long same-slate stacks are heavily discounted by makers (18 legs filled at ~61–64% of posted; 28–30 legs at 11–16%; 36 legs at 5%). Gap: tickets are still built and reported with an independence joint; there is still no portfolio-level exposure number that was routine before this stress test.

**7. Model version tracker (covered in spirit).** The calibration registry (`honest-selected-20261105-v3`), append-only list snapshots, frozen panels, `SEAL.json` folders, and the paper trial’s “no retro tickets” rule already separate prospective selections from later rules. `pick_log` keeps `model_version` and `shown_at`. Gap: there is no single reproducible performance report *by version and by rule effective date* across all tickets, and live fills can still be mixed into a pregame story if someone is careless.

---

## Recommended next model changes

These are proposals to test on **unseen games** (dates after the freeze used to define the rule). None of them is promoted here.

1. **Price tickets at the fill, not at the poster.** A combo is not +EV until a live RFQ (or a conservative fill-fraction by stack length, fit on earlier RFQs only) still leaves the *haircutted* joint ahead of the all-in implied price. Prefer 8–12 liquid legs, which have actually filled near posted. The 18-leg 75%+ stacks tonight failed this test even before correlation.

2. **Drop post-start “pregame” quotes from every pregame join.** Filter `quotes.pregame=1 AND fetched_at >= start_utc` out of CLV, fair-prob, and backtests. Do not rewrite historical rows; exclude them.

3. **Map NHL (and NFL) event ids to ESPN / `events.start_utc`** so prediction-file timestamps can be audited the same way as NBA. Until that exists, do not treat `nhl_*.json` generation time as proof of a pregame freeze.

4. **Keep the market blend / form-C / selected-leg shrink frozen, and test them forward.** The full pregame menu already loses to the market on log loss. Picking the model’s biggest edges without a frozen haircut is the opposite of what that result supports. Do not refit on Nov 10.

5. **Push minutes uncertainty into unders** with a residual SD fit on dates *before* the test date (already planned). Do not promote from the Nov 10 minutes-gap grade, which was confounded by late Outs.

6. **Stop reporting an independence joint as the hit chance.** Same-game and same-team dependence belongs in the ticket probability, even if it is only a conservative haircut until a copula estimated on a longer pre-Nov 7 window is ready.

7. **Freeze appearance counts at the start of the PT day (or at the T-6h slot),** not “as of now,” so an afternoon box cannot leak into an evening card.

8. **Do not claim a durable betting edge on this sample.** The settled pregame Kalshi combo record is a significant loss. A +5% ROI, if it existed, would still want on the order of 140–280 games at current variance before a confident claim.

---

## Files

- This note: `research/grok_work/audit_suite_2026-11-11/REPORT.md`
- Runners: `leakage_detective.py`, `ev_inspector.py`, `stress_tester.py`, `run_all.py`, `common.py`
- Results: `results/leakage.json`, `results/ev.json`, `results/stress.json`, `results/summary.json`
