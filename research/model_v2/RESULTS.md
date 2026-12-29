# Model v2: live estimator grade, refit, and bet construction (NBA, 2026-10-21)

Pre-registration: `PREREG.md`, committed (fad30b1) before 3 of the 4 games were final. Code: `live_eval.py`, `extra_diag.py`, `grade_bets.py`, `live_v2.py`, `params.json`. Raw numbers: `results_2026-10-21.json`, `v2_shipped_scores_2026-10-21.json`, `extra_diag_2026-10-21.json`, `bets_2026-10-21.json`.

**Sample size.** This is one night. Props come from 4 games (DAL@HOU, PHX@POR, GSW@LAL, SAC@LAC): 597 markets and 25,719 scan rows. Game lines come from 3 games: 202 markets and 8,885 rows. Every game-line market resolves on just 3 final margins and 3 final totals, so game-line conclusions are effectively n=3. All three were blowouts: POR +41, LAL +22, LAC +25. Rows from one game are strongly correlated.

## Plain-language findings

1. **The live totals model was broken. It extrapolated short scoring bursts.**
   - Its gap from the market grew steadily with the current pace versus the pregame pace. At pace ratio 1.2 it said 74% where the market said 57%, and those markets hit 24%.
   - It lost to the plain Kalshi mid in log loss: 0.436 vs 0.386. Edge-selected totals legs (est ≥ ask+3¢) hit 4% against a 31¢ average ask, an ROI of −94%. Tonight's 5 live totals legs went 0/5.
   - All three finals landed at or under the pregame total (207 vs 232.5, 232 vs 233.5, 217 vs 226.5). Blowouts slow the game down.
   - Anchoring fully to the pregame total (pace weight 0) was the best in-sample variant at 0.402, but it **still lost to the mid** (0.386).
   - **Shipped: live totals now use the Kalshi mid**, so the model claims no edge on totals. A totals leg can only pass the selector if the market itself prices it at 85%+.
2. **Live props: blending our estimate 50/50 with the Kalshi mid beats both. Out of sample, but one night.**
   - Leave-one-game-out log loss: current est 0.328, mid 0.349, **blend 0.316**. The blend beat the mid in 4/4 held-out games and passed the pre-registered ship rule.
   - **This is not a money edge.** Props where est − ask ≥ 3¢ lost money: ROI −20% on 41 markets. With the blend, ROI was −17% on 12 markets.
   - Most of our accuracy gain is in the cheap tail. The market overprices low-probability YES props: mids of 10–30¢ hit 7%. We buy YES legs, so that knowledge doesn't help our combos.
   - Live threes were the worst leg type: 4/11 hit while priced at about 65%.
3. **Live estimates of "89%+" were overconfident.**
   - Take each prop at the first moment its live est crossed 0.89: those hit 77% (n=75, 95% CI 67–85%). With the ask also ≤90¢: 68% (n=34, CI 51–81%).
   - Props whose Kalshi mid was ≥0.89 hit 93% (n=27).
   - After the v2 blend, legs ≥0.89 with ask ≤90¢ hit 7/10 (CI 40–89%).
   - So **an "89%" leg from our live model did not hit 89% tonight**, but legs the market itself put at 89%+ did.
   - Shipped rule: a live leg also needs a Kalshi mid ≥ 0.85.
4. **Pregame Model % at 89%+ is untested.** Only 1 graded pregame leg exists (it hit), so we can't say. See research/cal89. Pregame freezing is now verified and hardened (053d414), so clean samples start accumulating from today.
   - Tonight's pregame 43-leg combo hit 36/43 legs (84%). Our model averaged 76% on those legs and the asks averaged 85%, so the market was closer.
   - The Dabble unders hit 24/33 unique legs (73%) against a model average of 66%. Unders slightly beat their Model %, and 7 of the 9 misses were threes unders.
5. **Spreads and moneylines: the current live est beat the mid** (log loss 0.311 vs 0.373, and 3/3 games). But all three leaders cruised tonight. On a comeback night this flips, and it's n=3 games. **Not trusted as an edge.**
   - In Q4 with a lead of 20+, est was worse than the mid. LAL by 27.5 at +32 with 11 minutes left lost when the lead fell to 22.
   - Shipped: in that state, margins fall back to the mid. This threshold was picked in-sample. It moves the estimate toward the market, so it's conservative.

## Scores (market-weighted log loss; lower is better)

| Kind | Markets | Current est | Kalshi mid | v2 shipped | Out-of-sample check |
|---|---:|---:|---:|---:|---|
| Props | 597 | 0.328 | 0.349 | **0.316** (LOGO) | beats mid 4/4 games, est 2/4 |
| Totals | 89 | 0.436 | **0.386** | 0.386 (= mid) | nothing beat the mid |
| Spread/ML | 113 | 0.311 | 0.373 | 0.302 (in-sample Q4 rule) | n=3, all blowouts |
| All | 799 | 0.338 | 0.357 | 0.316 | — |

Brier, all markets: est 0.109, mid 0.109, v2 0.101.

## What shipped (local commits; nothing pushed)

- `research/model_v2/params.json` + `live_v2.py`:
  - props: 0.5 logit blend with the mid
  - totals: use the mid
  - margins: v1, except Q4 with a 20+ lead uses the mid
  - The `default` map is v2 for both kinds.
- `research/live_snipe/scan_lines.py`: repo copy of the live game-line scanner. Read-only, public Kalshi GET only, `--est v1|v2`, defaults to v2. Before this, the scanner lived only in /tmp.
- `research/live_snipe/select_combo.py`: live combo selector built on v2 probabilities and `engine.parlay_rules`. It never relaxes rules and replays tonight's scans with `--replay`.
- `engine/parlay_rules.py` (worker commit 3dcee1e, plus the live-mid floor). It enforces on **every** leg:
  - p ≥ 0.89 and ask ≤ 0.90
  - live mid ≥ 0.85
  - props: confirmed starters only, no back-to-backs, fouls < 4
  - no minutes-dependent legs in a live or projected blowout
  - totals need an anchor
  - 1 leg per player, at most 2 per game
  - joint p ≥ 10% and EV ≥ 0 after markup
  It is wired into alt50, app_picks, picks, and parlay_lab tickets. The server must be restarted to pick it up.
- `tests/test_live_v2.py` and `tests/test_parlay_rules.py`: 33 passed.

## Bet construction: what maximizes EV

Kalshi's RFQ markup on tonight's quotes: median ~1.10× the product of leg asks (0.55–4.2×, n≈15 quotes). Fees add about 0.07·q·(1−q) per contract.

**89%/90¢ rule: payout vs leg count.** These are typical 89% legs priced at 90¢, markup 1.10.

| Legs | Joint hit | Payout × | $10 → | EV/$ |
|---:|---:|---:|---:|---:|
| 2 | 79% | 1.12 | $11 | −11% |
| 3 | 70% | 1.25 | $12 | −12% |
| 5 | 56% | 1.54 | $15 | −14% |
| 8 | 39% | 2.11 | $21 | −17% |
| 15 | 17% | 4.41 | $44 | −23% |
| ~45 | ~0.5% | 100 | $1,000 | ≈ −45% |

- **When a leg's true probability equals its price, every combo is negative EV after markup.** More legs means more negative.
- A combo is +EV only if each leg's *calibrated* p beats its ask by more than markup^(1/n), e.g. p ≥ 0.92 at 90¢ for a 4-leg combo.
- Under the 89% rule, **$1k from $10 is impossible at any real confidence.** The selector reports this as infeasible instead of relaxing the rules.
- Replaying tonight's scans, the only rule-passing combo was at 8:22 PM PT: 3 legs (POR by 15.5, LAL win, LAL by 1.5) paying 1.40× ($14 on $10) at about 82% by our estimate (market about 64%). It would have won.

**Ladder simulation.** To turn $10 into $1k (100×) with k steps of m× each, success = (1+EV per step)^k / 100.

| EV per step | Steps of 1.5× (k=11) | 2× (k=7) | 3× (k=4) | One-shot 100× |
|---|---:|---:|---:|---:|
| −20% | 0.08% | 0.23% | 0.39% | 0.8% |
| −10% | 0.30% | 0.50% | 0.64% | 0.9% |
| 0% | 1.0% | 1.0% | 1.0% | 1.0% |
| +10% | 2.95% | 1.88% | 1.49% | 1.1% |

- **Ladders only help if each step has real positive EV. With negative-EV steps they are worse than one shot.**
- Tonight's measured edge on live prop and total legs was negative. The spread "edge" (+76–88% ROI on 3 blowout games) is not trustworthy yet.

**Recommendation**
- 2–4 legs.
- Every leg's v2 p ≥ 0.89, ask ≤ 90¢, and live mid ≥ 0.85.
- Require v2 p − ask ≥ 3¢ per leg, so the combo clears the 1.10× markup.
- Expect $12–15 back on $10 at a 60–80% hit rate. The bet is only worth placing if the selector reports EV ≥ 0.
- Don't chase $1k from $10 with "high confidence". That combination doesn't exist on Kalshi.
- Re-grade after 5+ more nights before trusting any of these weights.
