# CLA-005: Live-factor, option-value Kalshi cash-out redesign (spec only)

## Executive summary

1. **Research only. Live auto-cash-out stays locked off.** This is a design spec. No production file was edited, no service started, no trading API called. The shadow design below cannot sell by construction (§11).
2. **Continuation value alone does not deliver Blaine's requirement.** With a calibrated probability, a 5% bid haircut and log utility on a $558 bankroll, an exact dynamic program still sells at every step, and the $35.60 case is a knife edge (sell beats the best "wait for a better quote" plan by 0.0001 nats). The HOLD has to come from an explicit protection rule plus corrected inputs, not from the option-value math by itself (§1.2).
3. **The redesign ("OV-1") has three zones, set by how much of the full payout the offer captures.** Below 25% of the payout (the ticket can still pay 4× the offer or more): always HOLD. Above that, and only when the offer is real money: a Kelly-sized partial sale using live game state, a joint probability and the value of waiting. While the ticket can still at least double the offer, at least 25% of it keeps riding unless a leg is actually failing (§2, §5).
4. **Live game state enters per leg and per game.** Each open leg gets a live probability that blends the Kalshi leg price with a state model (score, clock, pace, fouls, blowout, injuries, sport clock). The repo's own live models have lost to the Kalshi price so far, so the market stays the anchor and the state model supplies timing, fragility flags and a fallback (§3). Same-game legs are priced jointly with the CLA-002 copula; the old downward "correlation penalty" is removed (§4).
5. **Dec 25 replay (one slate, illustrative).** The frozen rule R3 at a $558 bankroll sells the $1,044.88 ticket for $35.60 at 7:29 PM PT (reproduced). OV-1 holds there, holds again at $225, then recommends selling 75% at a $362 offer and keeping 261 contracts. All three tickets later lost on one leg, so Blaine's manual $549.71 remains the hindsight best; OV-1 locks $272 on its CASH OUT labels ($340 if its CONSIDER labels are also followed), R3 $35.60, the 10×-stake rule $331, hold-everything $0 (§9).
6. **The data to test this properly does not exist yet.** Per-leg live prices, player box lines and real sell quotes are not logged at decision time. Phase 1 is a read-only shadow tape (§8, §12).
7. **Promotion gates G0–G8 must all pass before live could even be proposed**, including zero premature sales of big-upside tickets and the test R3 failed against the 10×-stake rule. Even then the first step would be one-tap human confirmation, not automation (§8.5).

---

- **Author:** Claude (Chief Quant & Pre-Live Auditor), spec only, 2026-12-26 (PT).
- **Method:** source and report review with line citations; read-only use of derived JSON/JSONL files (`research/live_tracker/history/`, `research/live_game/capture/2026-12-25.jsonl`, single-file reads of `data/real_kalshi_combos.jsonl`); inline Python arithmetic and a read-only run of the frozen R3 module on the Dec 25 trajectories. No database, recorder, service, process, trading API, secret or environment variable was touched.
- **Labels:** **[V]** verified in code or a file in this repo; **[C]** computed in this session from stated inputs; **[H]** design proposal or hypothesis; **[P]** unverified prior.
- **Times** are PT unless marked. "Slate date" for evaluation is the ET slate date defined in CLA-002 §0.

## 0. Terms used

| Term | Meaning |
|---|---|
| N | Contracts held, which is also the dollars paid if every leg hits |
| S | All-in stake (cost plus fees) |
| b, C | Executable YES bid per contract, and net proceeds after the Kalshi fee for the contracts being sold |
| Capture ratio κ | C for the whole position ÷ N. The share of the full payout the offer captures |
| Upside multiple U | N ÷ C = 1/κ. How many times the offer the ticket can still pay |
| p̂, [p_lo, p_hi] | Live joint probability that every open leg hits, with its uncertainty band |
| W | Reference bankroll, excluding the tickets being evaluated (§2.6) |
| nats | Units of log wealth. 0.01 nats is about 1% of total wealth |
| CE | Certainty equivalent: the sure dollar amount with the same expected log wealth |
| Runner | The part of a ticket kept riding after a partial sale |

## 1. What the evidence says

### 1.1 The $35.60 sale is real under R3, and it happened before one of the three games had started [V][C]

- Running the frozen rule (`cashout_trigger_rule.py`, config `R3_CONSERVATIVE_KELLY_VOL_PENALTY`) on the Dec 25 history snapshots with the backtest's own quote convention (bid = tracker probability × 0.95, `backtest_cashout.py:226-240`) at W = $558 gives a first trigger on `D25W4_45_PROT` at the 7:29 PM snapshot: tracker probability 3.85%, net proceeds **$35.60**. This matches `REPORT.md:19-21`.
- The same ticket was sold by hand at 8:50:01 PM for **$375.71** (1,044.88 contracts at $0.376; ledger row `rg_dec25night_MZNGRATHN_cashout`).
- Point-in-time game state at 7:29 PM, from `research/live_game/capture/2026-12-25.jsonl`: OKC@MIN had 52.5 seconds left (OKC 112–104); LAR@SEA was tied 10–10 at the start of the fourth quarter; **DEN@GSW had not tipped** (start 03:30Z, first live row 03:44Z). The ticket had 42 of 45 legs open, 10 of them in a game that had not started. R3 sold a ticket whose price was rising (0.57% at 7:08 PM, 2.4% at 7:22 PM, 3.85% at 7:29 PM) with nothing failing.
- At the manual sale, DEN@GSW was at halftime (GS 59, DEN 55) with 10 legs in that game not final.
- **All three cashed-out tickets would have lost if held.** The final regrade shows one miss on each: Derrick Jones Jr. 3+ steals NO (he finished with 3). So holding paid $0 and the manual sales ($375.71 + $99.74 + $74.26 = $549.71) were the hindsight best. Any honest redesign has to protect big upside *and* still lock a large win when it is on the table.

### 1.2 Option value alone does not flip the decision [C]

CLA-001 §3.4 is correct that R3 compares the offer with hold-to-settlement value H instead of continuation value K, and K ≥ H. The size of K − H is the question. For a ticket whose probability is a martingale, a risk-averse seller gains nothing from waiting unless costs fall, quotes improve or the probability is understated.

The $35.60 case (N = 1,044.88, p = 3.8456%, offer = 0.95p less fee), comparing sell now, hold to settlement, and the best "sell later at a higher price" plan (§2.4 Layer 1, future quotes also at 0.95p):

| Bankroll W | Sell now, ln(W+C) | Hold to settlement | Best wait-and-sell plan | Sell minus wait | Log-utility verdict |
|---:|---:|---:|---:|---:|---|
| $8.28 | 3.78142 | 2.30019 | 3.73000 | +0.05142 | Sell |
| $182.28 | 5.38394 | 5.27888 | 5.38303 | +0.00090 | Sell |
| $558 | 6.38620 | 6.36494 | 6.38610 | +0.00011 | Sell, by a hair |
| $2,000 | 7.61855 | 7.61707 | 7.61854 | +0.00001 | Sell, by a hair |
| $5,000 | 8.52429 | 8.52449 | 8.52449 | −0.00020 | Hold |

An exact backward-induction check on a ticket of equal 90% legs resolving one at a time (W = $558, N = $1,044.88, 5% haircut) gives the same answer: the unconstrained optimum **sells at every state with two or more legs left**, including 31 legs left (p = 3.8%, offer $35.32). Partial sales do not rescue it: the Kelly holding at 3.85% is about 79 of 1,045 contracts.

What does flip it at W = $558:

| Change | Result |
|---|---|
| Today's quote is 10% below the tracker probability instead of 5% (future quotes at 5%) | Hold (−0.0031 nats) |
| True probability is 10% higher than the tracker's independence product (3.85% → 4.23%) | Hold (−0.0059) |
| True probability is 1.5× the product | Hold (−0.0295) |

**Consequences for the design:**

1. Blaine's requirement is a preference, not a by-product of log utility on a Kalshi-sized bankroll. It is encoded as a hard constraint (§5), and its cost is reported, not hidden. In the exact check above, forbidding sales in the protected zone costs **$5.15 of certainty equivalent** on a $35.32 offer.
2. The two inputs that push the wrong way must be fixed: the probability (independence product, no correlation, stale; CLA-001 H2, H4) and the quote model (a flat 5% haircut is optimistic where 18 of 21 RFQs got no quote at all; `cos093a_cashout_api_spec.md:34`).
3. Continuation value is still part of the rule (§2.4). It matters most when today's quote is poor relative to fair value, and it sizes what to keep.

### 1.3 What the tracker's probability is today [V]

- `hit_pct` is the product of open-leg probabilities, independence assumed (`compute.py:12-13`, `1032-1040`).
- Each leg probability is a Kalshi mid, or last trade, or half the ask on an empty bid (`compute.py:311-336`), with a Protected Pick fallback to the plain market (`compute.py:711-735`).
- A leg is marked won or lost early from the ESPN box score only for NBA and NHL player props and NCAAB totals and spreads (`compute.py:63-66`, `139-144`, `199-201`, `636-697`). NFL legs get no live stat check: on Dec 25, 24 of the 45 legs on `D25W4_45_PROT` were LAR@SEA legs priced from Kalshi quotes only.
- No clock, margin, pace, minutes or foul information enters any probability. The scoreboard fields (period, clock, score) are fetched (`compute.py:87-93`) and used only for display text.
- CoS-093B then multiplies the product down for same-game and "volatile" legs (`cashout_trigger_rule.py:244-256`), the wrong direction for positively dependent legs (CLA-001 H4).

### 1.4 What a sell quote is today [V]

- Cash-outs execute through an RFQ. Custom combo books usually have no bid (`cos093a_cashout_api_spec.md:141`). A price exists only after a sell RFQ is created, which is a Kalshi write even when it is cancelled (`cashout_combo.py:892-1005`).
- 18 of 21 Dec 25 cash-out RFQs got no maker quote; accept-to-fill took about 3.55 s (`cos093a_cashout_api_spec.md:34`, `:39`).
- The helper already supports selling part of a position (`contracts` argument, `cashout_combo.py:498-507`).
- No quote log exists (`quote_probe_log.jsonl` absent, CLA-001 §6). The only real sell prices on record are the three Dec 25 fills. At those fills the maker bid was close to the tracker's product (0.376 against 37.7–38.2% for `D25W4_45_PROT`).

### 1.5 Live game state that already exists, and the gaps [V]

| Source | What it has | Gap for cash-out replay |
|---|---|---|
| `research/live_game/capture/YYYY-MM-DD.jsonl` (schema `live_state_v1`, every 45 s while live; `capture/README.md:11-20`) | Period, clock, seconds remaining, score, margin, total, ESPN win probability; NBA team fouls by period, penalty estimate, technical/flagrant counts, possession estimate, injury/ejection play-text flags; NFL down/distance/possession | No per-player lines (minutes, fouls, stat counts). NCAAB is scoreboard only. No MLB |
| `research/live_tracker/history/*.json` | Ticket-level `hit_pct`, won/lost/open counts, status (`compute.py:1299-1301`) | No per-leg price, no leg state, no game state, no quote |
| `latest.json` `open_legs` (`compute.py:1066-1087`) | Per open leg: ticker, series, game, side, `live_p`, title | Overwritten every run; not archived; no book bid/ask/age |
| `research/live_snipe/live_state.py` (`LIVE_STATE.md:1-31`) | Free ESPN summary per event; pace from box possessions; garbage-time flag (five late plays, margin ≥ 20, Q4+, ≤ 6 minutes); `estimate_live_prop` from rotation minutes and per-minute production | Described in its own doc as "a heuristic, not new calibration" |
| `research/live_game/clock_model.py`, rule `clock_emp_v1` | NBA moneyline/spread/total from time bin, margin and total (`FROZEN_RULE_clock_emp_v1.md:18-26`) | Lost to the Kalshi ask on 33 forward games (`LIVE_LEG_STATUS.md:18`); uses no fouls, possessions or injuries |
| `engine/blowout.py` | Pregame NBA blowout probability from spread and total | Minutes adjustment disabled; "the preregistered replay did not pass" (`engine/blowout.py:4`, `:13`) |

### 1.6 Standing position of the repo's live models [V]

`LIVE_LEG_STATUS.md:7-9`: every in-game leg is UNMODELED until a registered live rule beats the Kalshi side ask out of sample; no cell has passed, and props are out of scope for the clock models (`:18-23`). This spec respects that: the Kalshi leg price is the anchor, and a state model may move a leg only within a capped band until it passes the existing gate (§3.3).

## 2. Objective and decision rule

### 2.1 Money and fees

- Fee for selling n contracts at bid b: f(n, b) = 0.07·n·b·(1 − b). Net proceeds C(n, b) = floor to $0.0001 of (n·b − f) (`cashout_combo.py:85-109`, verified on the three fills in CLA-001 §3.1).
- Net price per contract b̃ = C/n. Fee as a share of proceeds is 0.07·(1 − b): 6.7% at b = 0.04, 4.4% at 0.376, 0.7% at 0.90 [C].

### 2.2 Objective [H]

Maximise expected log of terminal wealth, subject to the protection rules of §5:

  max over policies π in Π_protected of E[ ln( W + Σ sale proceeds + Σ_j n_j^kept · 1{ticket j wins} ) ]

Π_protected is the set of policies that never sell in a protected state. Log utility governs *how much* to lock once selling is allowed. The protection rules govern *whether* selling is allowed. They are a stated owner preference, and §1.2 shows they cannot be derived from the utility.

### 2.3 Bellman equation with partial sales [H]

State x_t = live state of every open leg and game; n = contracts held; w = wealth outside the ticket. Action a = fraction of the current holding sold now.

  V_t(x, n, w) = max over a in A(x) of E[ V_{t+1}( x', (1 − a)·n, w + C(a·n, b_t) ) | x ]
  V_T = ln( w + n·1{all legs hit} )

A(x) = {0} when the state is protected or there is no executable quote; otherwise a ≤ a_max(x) (the runner cap, §5). With A = {0, 1} this is the brief's V_t = max( ln(W + C_t), E_t[V_{t+1}] ).

### 2.4 Continuation value: three computations

**Bounds.** Hold-to-settlement H_t = p̂·ln(w + n) + (1 − p̂)·ln(w) is a lower bound on continuation value K_t, because "never sell" is always available.

**Layer 1, analytic ladder (fast, model-light) [H][C].** For a binary-payoff ticket the plan "sell the kept part the first time the probability reaches u" succeeds with probability p̂/u when the path moves up continuously (optional stopping). So, with w_a = W + a·C_t and r the assumed ratio of a future quote to the model probability:

  K^L(a) = max over u in (p̂, 1] of { (p̂/u)·ln( w_a + C((1 − a)·N, u·r) ) + (1 − p̂/u)·ln(w_a) }

u = 1 is hold-to-settlement (payout (1 − a)·N, no fee). For tickets that move in jumps (one leg decided at the buzzer), reaching u is less likely and the exit overshoots, so Layer 1 overstates the value of that plan. True continuation value lies between H and K^L.

**Layer 2, simulated receding-horizon plan [H].** One forward simulation per game (§3, §4) produces paths of leg outcomes and, at each future checkpoint, the path's joint probability. Apply a candidate exit rule along each path (first checkpoint where the state is unprotected, a quote is available under the quote model of §6.2, and the probability is at least u), and estimate V(a, u) = mean of ln(W_T) with common random numbers. Choose (a, u) on a grid: a in {0, 0.25, 0.5, 0.75, 1}, u in a grid plus "never". Re-solve every cycle. This is optimal stopping restricted to first-passage rules. A full least-squares Monte Carlo (regressing continuation on p̂, legs left and time left) is a later upgrade and must reproduce Layer 2 within Monte Carlo error on the test fixtures.

**Exact reference.** For equal legs resolving one at a time, V_k = max( ln(W + C(q^k)), q·V_{k−1} + (1 − q)·ln W ) is exact. Reference values are in Appendix B and are an acceptance test for Layer 2.

**Future-quote assumption r.** Default r = min(0.95, b_now/p), i.e. today's gap between the quote and the model persists. Replace with the fitted quote model once a quote tape exists (§6.2).

### 2.5 The decision [H]

Per ticket, each cycle:

1. **Data checks.** Any failure gives "NO DECISION (data)", which is treated as HOLD: state snapshot older than 60 s in-game, quote older than 20 s, quote and state more than 60 s apart, unpriced leg, `hit_pct` disagreeing with the product of leg prices, quote not for the size being sold (CLA-001 H2, H7, M2).
2. **Zone.** κ = C/N.
   - κ < 0.25: **Lottery zone** → HOLD (rule P1).
   - Offer below max($25, 5% of W): not a "nice" offer → HOLD (P2).
   - Otherwise: **Payday zone** → steps 3–5.
3. **Sell fraction on the central view.** a_mid = the cumulative fraction of the original contracts, on the 25% grid, that maximises V(a, u) at p̂, subject to the runner rule. Ties go to the smaller sale. Fractions are cumulative: a = 75% after 50% is already sold means selling another 25%.
4. **Sell fraction giving the ticket the benefit of the doubt.** a_hi = the same at p_hi, where p_hi = max(upper end of the model band, b/(1 − h_min)) with h_min = 0.05. The second term means the ticket is never assumed worth less than the market itself is paying.
5. **Label.**
   - a_hi is above the fraction already sold and the gain over selling nothing more is at least max($5, 0.5% of W) in certainty-equivalent dollars at p_hi → **CASH OUT a_hi** (and "consider up to a_mid" if larger).
   - Otherwise a_mid is above the fraction already sold → **CONSIDER a_mid**.
   - Otherwise → **HOLD**.
   - If the quote is indicative (no executable RFQ quote), the strongest label is CONSIDER.
6. **Hysteresis.** A CASH OUT label needs the same label on two consecutive evaluations at least 60 s apart, the second on a fresh quote. If the two recommended fractions differ, the smaller one is used.
7. **Ratchet.** After a partial sale, no further sale of that ticket until κ has risen by at least 0.10 or a leg is failing (§5).

In shadow mode all three labels are text for Blaine. Nothing is sold.

### 2.6 Reference bankroll and other open tickets [H]

- W = max( live Kalshi cash + conservative value of open tickets in *other* clusters, B_floor ). Conservative value = p_lo × N × 0.9. B_floor is an owner-set number for "what I treat as my betting bankroll"; with no value set, cash is used.
- Why it matters: on Dec 25 cash was <redacted> while the open tickets were quoted near $550. Log utility on $8.28 sells nearly everything at any price. The zone rules do not depend on W, so the big-upside lock holds at any bankroll; W only changes how much is locked in the payday zone.
- **Cluster evaluation.** Tickets that share an open leg or game are one risk. For a cluster, choose the fractions together: maximise E ln( W + Σ_j [ a_j·C_j + (1 − a_j)·N_j·X_j ] ) with the X_j drawn from the same game simulation. The objective is concave in a, so coordinate ascent on the 25% grid converges. Protections apply per ticket. On Dec 25 the three sold tickets shared the leg that later missed; treated separately, each understates the total exposure.
- W is re-read every cycle and after every sale (CLA-001 M4).

## 3. Live-factor features

### 3.1 Leg models

**A. Counting props** (points, rebounds, assists, threes, steals, blocks; NHL shots and points; NFL receptions, yards, touchdowns; MLB hits and strikeouts). The leg is "final stat ≥ k" (YES) or "< k" (NO).

- Current count x_t; r = k − x_t more events decide it. YES needs at least r more. NO busts when r more occur.
- Remaining production R has mean μ_rem = λ_i × M_i × g_pace, where
  - λ_i = per-minute rate, a Gamma-posterior blend of the pregame projection and tonight's observed rate: λ_i = (λ_0·m_0 + x_t)/(m_0 + minutes played), with m_0 the prior strength in minutes (fitted walk-forward per stat; start m_0 = 60 [P]);
  - M_i = expected remaining minutes (§3.2);
  - g_pace = live pace ÷ baseline pace for the remaining time.
- R is negative binomial with mean μ_rem and a per-stat dispersion (Poisson for rare events). YES probability = P(R ≥ r); NO probability = P(R ≤ r − 1).
- Example [C]: a NO leg with μ_rem = 0.47 events left has a bust chance of 37.5% if one more event kills it, 8.1% if two are needed, 1.2% if three. Distance to bust matters more than anything else for low-count NO legs. This is the Dec 25 killer-leg class.

**B. Game lines** (moneyline, spread, total, team total). Remaining home and away points are bivariate normal with mean = pace × remaining time × efficiency and variance proportional to remaining time, then the leg is a function of the simulated final score. Example [C] (NBA, 12.5-point full-game standard deviation, no team-strength term): a 4-point lead at halftime wins 67.5% of the time, 8 points with a quarter left 90%, 5 points with 2 minutes left 97.5%. Football uses an empirical margin distribution with key numbers (CLA-002 §4.7). Hockey and baseball use Poisson scoring rates. `clock_emp_v1` supplies the NBA tables that already exist.

### 3.2 Factor table

"Mean" is the effect on the leg's hit probability. "Timing/variance" is the effect on when the leg resolves and how wide its band is, which feeds continuation value and fragility.

| Factor | Feature definition | Source today | Effect on mean | Effect on timing/variance | Status |
|---|---|---|---|---|---|
| Score margin and clock | margin d_t; fraction of game left τ; sport clock (§3.4) | capture `live_state_v1`; ESPN scoreboard | Game lines directly; props through blowout and script | Variance of remaining margin and total scales with τ | Tables exist for NBA game lines; other sports [H] |
| Pace, remaining possessions | NBA: possessions so far (FGA + 0.44·FTA − OREB + TOV) ÷ minutes, blended with baseline; remaining possessions = pace × minutes left + overtime allowance | capture `poss_est_total` (NBA) | Scales μ_rem for every counting stat and the total | Higher pace widens count distributions | [H]; NCAAB has no possession data |
| Foul trouble, foul-out risk | NBA: personal fouls ≥ period + 1 (2 in Q1, 3 in Q2, 4 in Q3, 5 in Q4). NCAAB: 2 in the first half, 3 early second half, 4 any time. Foul-out chance = P(Poisson(foul rate × M_i) ≥ limit − fouls) | Needs per-player box (not logged; §1.5) | Cuts M_i for the player: lowers overs/YES, raises NO legs | Mixture (benched or not) widens the band | [P] until fitted |
| Blowout, bench/garbage time | Chance that \|margin\| stays ≥ 20 inside the last 6 minutes (repo garbage-time definition) from the margin model; starter minutes multiplier in that state | capture margin and clock; `live_state.py` garbage flag | Lowers starters' overs, raises their NO legs, raises bench overs | Adds a bust mode for "needs 2 more" legs | [P]; the pregame version failed its replay (`engine/blowout.py:4`), so v1 applies it as a **band widening and fragility flag only**, no mean shift, until validated |
| Live injuries, ejections | Player leaves and is ruled out, or ejected; capture play-text flags; missing from on-floor unit | capture flags (regex heuristic); ESPN summary | M_i → 0: YES legs fall to "already have it or not"; NO legs rise. Protected Pick YES legs follow Kalshi's settlement rule (`compute.py:262-285`) | Immediate jump | Flags [V]; settlement handling [H] |
| Momentum, run context | Points in the last N possessions, lead changes | Play-by-play | **None by default** | Optional band widening | Not validated. Blaine's run idea is a research target (`BLAINE_STANDING_ORDERS.md:502`); it needs its own preregistered test before it moves any probability |
| Overtime | Chance of overtime from margin model (tie at end) | margin model | Raises overs, lowers NO legs on counts | Adds a fat right tail to counts | [H] |
| Role, minutes baseline | Rotation minutes so far versus pregame expectation | Needs per-player box | Sets M_i baseline | — | Heuristic exists (`LIVE_STATE.md:28-31`) |
| Book quality | Leg bid-ask width, one-sidedness, age of last update | Kalshi market GET (already made by the tracker) | Sets the blend weight (§3.3) | Sets the leg's uncertainty σ_i | [H] |

### 3.3 Blend with the Kalshi leg price [H]

- q_mkt = leg mid when the book is two-sided, no wider than $0.06 and under 60 s old; otherwise the tracker's existing fallbacks, marked low quality.
- logit(q_i) = w_i·logit(q_mkt) + (1 − w_i)·logit(q_state), with w_i = 0.9 for a good book, 0.5 for a wide or one-sided book, 0 with no book. With a good book the result may not differ from the market by more than 0.4 in logit. Weights are refit walk-forward on leg-level log loss once the tape exists.
- A leg already decided by the box score is 1 or 0, as now.
- Leg uncertainty σ_i (logit) = function of book width, |model − market| gap and data age. The joint band shifts every leg by ±1σ_i and uses the copula band (§4).

### 3.4 Sport clocks

| Sport | Regulation | Opportunity unit | Late-game specifics the model must carry |
|---|---|---|---|
| NBA | 4 × 12 min, overtime 5 | Possessions | Intentional fouling when trailing late raises both totals; starters rest in blowouts; foul limit 6 |
| NCAAB | 2 × 20 min, overtime 5 | Possessions (not captured today) | Bonus free throws; long fouling sequences; foul limit 5; scoreboard-only capture |
| NFL / NCAAF | 4 × 15 min | Drives and plays | Two-minute situations stop the clock and raise pass volume; a leading team runs and kneels (helps rush attempts, hurts pass yards, can take quarterback rush yards negative); NCAAF late-half first-down clock stops add plays |
| NHL | 3 × 20 min, overtime and shootout | Shots | Empty net when trailing by 1–2 late raises scoring for both sides (leading team's empty-net goals, trailing team's extra attacker); affects totals, puck line, points and shots |
| MLB | 9 innings, 27 outs a side | Plate appearances, outs | Home half of the ninth not played when ahead; pitcher removal caps strikeouts; extra-inning runner rule |

Kalshi's settlement treatment of overtime, shootouts and did-not-play cases for each series was not verified here and must be read from the market rules before any series is modelled (§13).

### 3.5 Fragility measures [H]

For each open leg i: bust chance 1 − q_i; distance to bust r_i (counting legs); share of the ticket's remaining risk s_i = ln(q_i) ÷ Σ_j ln(q_j); change since entry Δ_i = logit(q_i) − logit(q_i at entry). Definitions of "fragile" and "failing" built from these are in §5.1.

## 4. Correlation handling

1. **Remove the downward penalty.** R3's 0.985^k and volatility factors are deleted. The joint is computed, not haircut.
2. **Structural dependence first.** Legs that are functions of the same physical quantity are simulated from that quantity, not given a ρ: game total, team totals, spread and moneyline from one simulated final score; nested rungs on one stat from one count (CLA-002 §5.5). On Dec 25 the open DEN@GSW legs included a game total over, a team total over and a spread NO on the same score.
3. **Statistical dependence from the CLA-002 table.** Same-player and teammate cells in hit orientation with their bands, from `parlay_corr_v2.json` when it exists and the v1 values until then (same player, different stat: 0.257 NBA, 0.583 NFL, 0.223 NHL; NHL teammates same stat +0.105; NBA teammates same stat −0.039; NFL game total with player overs +0.094; opponents and cross-game about 0; CLA-002 §5.1). Unestimated cells take the fail-closed priors whose bands contain zero (CLA-002 §6.5, Appendix C).
4. **Game script as the shared factor.** Player minutes and production are driven by the simulated pace, margin, blowout and overtime of their game (§3), so legs in one game are dependent through the script even where the pair table says zero. Marginals are then matched to the blended q_i by thresholding each leg's simulated rank, so the simulation supplies dependence and the blend supplies levels.
5. **Engine.** Reuse the CLA-002 interfaces: `joint.p_win_conditional` for the joint (block-conditional estimator, no rare-event problem) and `joint.simulate_slate` for cross-ticket draws and paths (CLA-002 §7.1, §12).
6. **Which band end is the safe one.** The all-hit probability rises with every pairwise hit correlation (CLA-002 §6.5). CLA-002 uses the low end as the conservative number for *buying*. For *selling* the conservative end is the high one: a sale must be justified even at p_hi (§2.5 step 4).
7. **Open assumption [H].** Pair correlations were estimated on full-game outcomes. Using them for the remaining part of a game is untested. Phase 2 tests it on second-half increments.
8. **Diagnostic to log.** Maker bid ÷ independence product, by ticket type and legs open (CLA-001 H4). At placement `D25W4_45_PROT` filled at $0.0097–$0.011 while the product 12 minutes later was 0.37%; at the halftime sale the bid was about equal to the product. The first figure is an offer-side price that includes maker margin, so it does not by itself measure dependence [V for the numbers; interpretation open].

## 5. Big-upside protection rules

### 5.1 Definitions [H]

| Term | Quantitative definition | Default |
|---|---|---|
| Big upside | κ < κ_big: the offer is under a quarter of the full payout, so the ticket can still pay at least U_big times the offer | κ_big = 0.25, U_big = 4× |
| Nice offer | C ≥ max(C_min, m_W × W) | C_min = $25, m_W = 5% |
| Fragile leg | Any of: q_i ≤ 0.80; a counting leg one event from bust with bust chance ≥ 15%; a minutes shock (foul trouble, injury, blowout flag) cutting expected remaining minutes by ≥ 25% on a leg that needs production; s_i ≥ 40% of the ticket's remaining risk | as stated |
| Failing leg | q_i ≤ 0.60, or the leg's odds have fallen at least 4× since entry (Δ_i ≤ −1.39), confirmed by two consecutive fresh reads or by the state model | as stated |
| Normal variance | Any move in p̂ with no failing leg | — |

### 5.2 Rules [H]

| Rule | Statement |
|---|---|
| **P1 Lottery lock** | While κ < κ_big: HOLD. No sale of any size at any bankroll. If a leg is failing and a nice offer exceeds p_hi × N, a "SALVAGE: your call" note may be shown (CONSIDER at most). It can never be a CASH OUT |
| **P2 Small-money lock** | No nice offer: HOLD |
| **P3 Keep a runner** | While U ≥ 2 (κ ≤ 0.50) and no leg is failing, cumulative sales may not exceed 75% of the original contracts |
| **P4 Hold through normal variance** | A fall in p̂ never triggers a sale by itself. A sale needs a nice offer in the payday zone and a positive sell fraction (§2.5) |
| **P5 Benefit of the doubt** | A CASH OUT label and its size are computed at p_hi. A sale justified only at the central estimate is CONSIDER |
| **P6 Failing-leg release** | With a failing leg and a nice offer in the payday zone, the runner cap lifts and up to 100% may be recommended |
| **P7 Ratchet** | After a sale, no further sale until κ has risen ≥ 0.10 or a leg is failing |
| **P8 Execution floor** | Never accept less than the floor of §6.3 |

### 5.3 What the protections cost [C]

- Lottery lock, exact check of §1.2 (31 legs left, offer $35.32, W = $558): certainty equivalent $30.17 with the lock against $35.32 without, a cost of $5.15.
- Runner, Dec 25 halftime (offer $375.71, p = 38%, W = $558): selling 92% is the log-utility optimum (CE $376.55). Selling 75% costs $3.73 of CE and keeps $261 of payout alive. Selling 50% costs $21.97. Selling nothing costs $101.30.
- Sensitivity of the Dec 25 replay to κ_big at W = $558 (§9 setup): 0.20 sells 75% of `D25W4_45_PROT` at 8:28 PM for $159.62; 0.25 at 8:39 PM for $271.70; 0.333 at 8:46 PM for $268.14.

κ_big, the runner size and the nice-offer floor are preference settings. They should be confirmed by Blaine and then frozen in a preregistration with {3×, 4×, 5×} reported as sensitivity, not tuned on results.

## 6. Execution reality

### 6.1 Requirements carried over from CLA-001

No live proposal is possible until these are fixed and tested: floor tied to the triggering quote (C1), kill switch checked every cycle and before every action (C3), post-accept uncertainty is blocking (H1), fresh and aligned data (H2), decisions on an executable price (H3), dry-run that records decisions (H5), fail-closed state stores (H6), probability cross-check (H7), dry-run never calls execute (M1), required quote timestamps (M2).

### 6.2 Quote model [H]

- **Executable** means an RFQ maker quote for the exact size, under 20 s old (`evaluate_sell_quote` default, `cashout_combo.py:184`). A book bid is indicative. A model quote (p̂ × r) is indicative.
- RFQ probes are Kalshi writes (POST then DELETE) and are off by default. Turning them on for the shadow tape is an owner decision. Without them the shadow can only issue HOLD or CONSIDER.
- Fit walk-forward from the tape: availability α = P(at least one maker quote) and ratio r = bid ÷ p̂, each as a function of p̂, legs open, games open, time to settlement and size. Until fitted: α unknown, r = min(0.95, b_now/p̂).
- A quote more than 25% above p̂ × N, or less than half of it, is a disagreement, not an opportunity: re-read both sides; no label stronger than HOLD until two fresh reads agree (CLA-001 H2, H7). After that, p_hi already includes the market's own level (§2.5 step 4).

### 6.3 Floor [H]

floor = max( C_trigger × (1 − 0.03), C_gate ), where C_trigger is the net of the quote that produced the label for the fraction being sold and C_gate is the smallest net at which the policy, re-run at the execution quote, still returns a sale of that fraction. The policy is re-evaluated on the actual quote before any accept. At the Dec 25 numbers the floor for the full `D25W4_45_PROT` position would have been $364.44, not the $30.63 passed by the current plug-in (CLA-001 C1).

### 6.4 Partial sales [H]

- Request a quote for exactly a × N contracts; price can depend on size.
- Minimum lot: at least $10 net and at least 10% of the position. Contracts floor to two decimals (`cashout_combo.py:67-71`).
- Receipts and the ledger pro-rate the stake; the remainder stays managed under a new idempotency key (CLA-001 L1, L2, L4).

### 6.5 Staleness limits

State snapshot ≤ 60 s while any leg's game is live; leg book ≤ 60 s for full blend weight; quote ≤ 20 s; quote and state within 60 s of each other; all re-checked per ticket immediately before any action (CLA-001 M8).

## 7. Plain-English decision card

One card per ticket per change of label. Dollars, not units. Fields:

1. Ticket and label: HOLD, CONSIDER x%, or CASH OUT x%.
2. The offer: dollars for all of it, as a multiple of stake and a share of bankroll; whether it is executable or indicative.
3. Why, in one or two sentences, naming the rule or the trade-off.
4. Live picture: legs open by game with score and clock; the two or three legs carrying the most risk, each with its live fact.
5. Chance to hit with its range.
6. What would change the decision.
7. Both outcomes in dollars: what you end with if it hits and if it busts, under the recommendation and under holding.

Example A, the $35.60 moment (7:29 PM, built from the verified state in §1.1; the range is illustrative because per-leg data was not logged):

```
D25W4_45_PROT: HOLD
Offer: about $36 (indicative) on a ticket that pays $1,044.88. You paid $11.45.
Why: the offer is 3% of the full payout. The ticket can still pay 29x the offer.
     Lottery lock: nothing is sold here.
Live: 42 legs open in 3 games. OKC@MIN 0:52 left, OKC +8. LAR@SEA tied 10-10,
      start of Q4. DEN@GSW has not started. No leg is failing.
Chance to hit: 3.8% by leg prices; higher if same-game legs move together.
What would change this: a sale is not considered until the offer reaches about
     $261 (25% of the payout). If a leg starts failing you get a heads-up, not a sale.
If you sold now: $36 either way. If you hold: $1,044.88 if it hits, $0 if it busts.
```

Example B, 8:39 PM (W = $558; numbers from the §9 prototype):

```
D25W4_45_PROT: CASH OUT 75%, keep a runner
Sell 783.66 of 1,044.88 contracts for about $272. Keep 261.22 contracts riding.
Offer for all of it: $362 = 32x your $11.45 stake, 65% of your $558 balance.
Why: this is already a big win and the rest rides on one game. Even giving the
     ticket the benefit of the doubt, it is too large for the bankroll to leave
     fully exposed.
Live: 8 legs open, all DEN@GSW, 1:44 left in Q2, GS 56-50.
      Most risk: [top three legs with count, line and minutes left]
Chance to hit: 38% (range shown when the band is available).
What would change this: no more selling unless a leg is actually failing or the
     offer for all of it passes half the payout (about $522). Below a $261
     offer: HOLD.
If it hits: $533 with this sale ($272 + $261) vs $1,045 holding everything.
If it busts: $272 with this sale vs $0 holding everything.
```

Example C, failing leg (hypothetical state): "CASH OUT 100%: Derrick Jones Jr. needs to stay under 3 steals, has 2, about 20 minutes of game left. That one leg is now about 55% and carries most of the risk. Offer $330. If it busts you keep $330 instead of $0; if it hits you give up $715."

## 8. Shadow-mode and replay evaluation protocol

### 8.1 The shadow tape (must be built first) [H]

Append-only JSONL, one file per ET slate date, written by a read-only logger beside the tracker. One record per ticket per cycle:

```
ts_utc, slate_date_et, policy_version, ticket {ticker, tag, N, S, contracts_sold_so_far},
bankroll {cash, source_ts},
legs[] {ticker, side, state, book {yes_bid, yes_ask, last, read_ts}, q_mkt, q_state, q_blend, sigma,
        features {stat_now, line, r, minutes_played, fouls, mu_rem, flags[]}},
games[] {event_id, league, period, clock_sec, sec_remaining, home, away, margin, total, pace, state_ts},
quote {source: rfq_probe | market_book | model, executable, bid, contracts, n_quotes, quoted_at},
joint {p_indep, p_mid, p_lo, p_hi, corr_version},
decision {zone, label, a_mid, a_hi, exit_level_u, ce_gain_usd, reasons[], card_text}
```

Outcomes (leg results, ticket result, later quotes) live in a separate file keyed by ticket and are joined only at scoring time.

### 8.2 Leak rules

1. A decision at time t may read only tape records with `ts_utc` ≤ t, in file order. The replay reads the prefix, never the whole file.
2. Every fitted quantity (blend weights, rates, dispersions, quote model, calibration maps, correlation table) used on slate D is fit on slates before D whose outcomes were final before D's first decision. Walk-forward by ET slate date, expanding window.
3. No settlement, final box score or later quote appears in any feature.
4. Quotes used at t are those observed at t. Simulated quotes come from a model fit under rule 2 and are labelled simulated.
5. The preregistration (policy parameters, metrics, gates) is hashed and committed before scoring; one look at the test set.
6. Dec 8–26 history is development data. R3 was built on it and this report inspected Dec 25. The confirmatory sample is slates after the freeze.

### 8.3 Tracks and comparison policies

- **Track A, realized replay.** What each policy would have banked on what actually happened. Underpowered by nature: one ticket in 198 won on a pure hold (`REPORT.md:18`).
- **Track B, martingale-consistent Monte Carlo.** Conditional on each decision state, draw the ticket outcome from the live joint under three calibration worlds: p_true = p̂, 0.85·p̂ and 1.15·p̂. Both directions are required, because overconfidence hurts holding and underconfidence hurts selling. Quotes follow the fitted availability and ratio model, not a flat haircut.
- **Track C, scenario suite.** The cases in §10.
- **Policies:** hold everything; R3 (frozen); R4 (sell at 10× stake); OV-1; OV-1 without protections (pure DP); OV-1 with all-or-nothing sales; hindsight best (per ticket, the larger of the best executable net quote on its path and its final payout).

### 8.4 Metrics

| Group | Metric |
|---|---|
| Value | Dollars banked and Δ expected log wealth versus hold, per policy, at W in {$250, $558, $1,000}; slate-clustered bootstrap intervals |
| Regret | Hindsight-best dollars minus policy dollars, mean and worst ticket |
| Premature cash-outs | Count and dollars of sales where the ticket later won, or a later executable quote for the same contracts was at least 2× the sale price. Reported separately for CASH OUT and CONSIDER, and for the lottery zone (must be zero) |
| The opposite regret | Count and dollars of nice offers declined on tickets that later lost |
| Runner | What the kept fractions paid |
| Joint calibration | Predicted versus realized all-hit rate by p̂ bucket, first observation per ticket per bucket; calibration ratio Σy/Σp̂ with slate-clustered interval |
| Leg calibration | Brier and log loss of q_blend and q_state minus q_mkt on first-observation legs; reliability of bust-distance probabilities for counting legs |
| Dependence | Predicted versus realized both-hit and both-miss rates for same-game pairs among open legs |
| Quotes | Availability and bid ÷ p̂ by bucket; floor-to-fill slippage once any real fills exist |
| Stability | Label flips per ticket; share of cycles with "NO DECISION (data)" |

### 8.5 Promotion gates

All must pass before a live step may be *proposed*. Passing them does not enable anything.

| Gate | Requirement |
|---|---|
| G0 Safety | The CLA-001 items listed in §6.1 are fixed, with tests; CLA-001 §5 test gaps 1–8 closed |
| G1 Data | Shadow tape on at least 30 ET slates and 150 tickets, at least 40 payday-zone episodes, and at least 100 executable RFQ quotes observed (needs the owner's decision on probes; without it the system stays in shadow) |
| G2 Leg probabilities | q_blend is not worse than the Kalshi mid: Brier difference with a slate-clustered 90% upper bound ≤ +0.002 on at least 1,000 first-observation legs. The state model alone is not required to beat the market |
| G3 Joint probabilities | Calibration ratio inside [0.85, 1.15] with an interval covering 1 in each p̂ bucket (0.05–0.25, 0.25–0.60, 0.60–1); same-game pair both-hit rates inside their predicted band |
| G4 No premature sale of a big-upside ticket | Zero CASH OUT labels in the lottery zone (by construction, verified on the tape). Zero CASH OUT sales later classed premature. CONSIDER labels later classed premature ≤ 5% of their count. Any violation restarts the soak |
| G5 Value | Δ expected log wealth versus hold > 0 with the 95% slate-clustered lower bound > 0 at W = $250, $558 and $1,000, in all three calibration worlds; not below R4 or R3 at any of those bankrolls (the test R3 failed, CLA-001 C2); mean regret no worse than R4 |
| G6 Two-sided regret, owner-reviewed | Premature dollars and declined-then-lost dollars shown side by side; Blaine confirms the trade-off and the three preference settings |
| G7 Tests | Every case in §10 passes; Layer 2 matches the exact reference; same seed gives the same output |
| G8 Staging | After G0–G7 the only step that may be proposed is one-tap confirmation by Blaine of each recommended sale. Automation is not discussed before at least 20 confirmed decisions have been reviewed. Live stays locked until Blaine unlocks it in writing |

### 8.6 Power

Ticket wins are rare, so ticket-level value metrics will have wide intervals for months. The gates therefore lean on leg-level calibration (thousands of legs), pair-level dependence and Track B. Track A is reported, never used alone.

## 9. Counterfactual replay of the Dec 25 tickets

### 9.1 Setup and limits

- **Inputs [V]:** ticket-level tracker probabilities from `research/live_tracker/history/20261225_*.json`; contracts, stakes, sale prices and final regrades from `data/real_kalshi_combos.jsonl`; game states from `research/live_game/capture/2026-12-25.jsonl`.
- **Quotes are simulated** at tracker probability × 0.95 less the fee (the backtest's convention), except the last row per ticket, which uses the actual RFQ fill price (starred below).
- **The probability is the tracker's independence product.** Per-leg prices, player box lines and the redesigned joint were not logged, so the band is a stand-in: p_hi = max(1.15·p, b/0.95). Live-factor fragility could not be replayed.
- **Policy prototype:** §2.5 with Layer 1 continuation, κ_big = 0.25, nice offer max($25, 5% of W), runner 25%, minimum gain max($5, 0.5% of W), ratchet 0.10, sell fraction on the 25% grid, tickets evaluated separately. Hysteresis is the same label on two consecutive history snapshots, including for the starred actual-fill rows. No leg could be marked failing (no per-leg data), so the runner cap never lifts in this replay.
- **W = $558** is the Dec 26 balance, used so the result is comparable with `REPORT.md` §1.3. Actual cash at the time was <redacted>. At $8.28 the lottery lock is unchanged, and at the halftime fill the Kelly holding is 34 to 129 contracts depending on the probability, which the runner rule raises to 261 (sell 75%) [C].
- One slate, three tickets sharing the leg that missed. This illustrates the rule. It is not evidence that the rule is profitable.

### 9.2 `D25W4_45_PROT` (1,044.88 contracts, $11.45 stake) at W = $558 [C]

| Time | Tracker p | Offer for all (net) | κ | Game state | R3 | R4 | OV-1 |
|---|---:|---:|---:|---|---|---|---|
| 7:08 PM | 0.57% | $5.29 | 0.005 | DEN@GSW not started | Hold | Hold | HOLD (lottery lock) |
| 7:29 PM | 3.85% | **$35.60** | 0.034 | OKC@MIN 0:52 left; LAR@SEA tied, Q4 start; DEN@GSW not started | **Sells all** | Hold | **HOLD (lottery lock)** |
| 8:01 PM | 8.68% | $80.63 | 0.077 | DEN@GSW Q1; LAR@SEA 3:09 left | — | Hold | HOLD |
| 8:18 PM | 23.99% | $225.25 | 0.216 | LAR@SEA final; DEN@GSW Q2 9:06 | — | **Sells all** | HOLD (lottery lock) |
| 8:29 PM | 31.56% | $297.93 | 0.285 | DEN@GSW Q2 5:36 | — | — | CASH OUT 75%, first read |
| 8:39 PM | 38.20% | $362.27 | 0.347 | DEN@GSW Q2 1:44 | — | — | **CASH OUT 75% confirmed: $271.70, keep 261.22** |
| 8:50 PM* | 37.71% | $375.71 | 0.360 | Halftime, GS 59–55 | — | — | HOLD the runner (runner cap and ratchet); the runner alone was worth $93.93 at the actual fill price |
| Final | — | — | — | DEN 116, GS 108; steals leg missed | $35.60 | $225.25 | $271.70; runner $0 |

Blaine's manual sale: $375.71. Hold: $0.

### 9.3 All three sold tickets [C]

| Policy | `D25W4_45_PROT` | `D25W4_45` | `D25W5_90PLUS` | Total | Regret vs $549.71 |
|---|---:|---:|---:|---:|---:|
| Manual sales (actual; hindsight best) | $375.71 | $99.74 | $74.26 | $549.71 | $0 |
| OV-1, CASH OUT and CONSIDER both followed, W = $558 | $271.70 | $42.91 | $25.56 | $340.17 | $209.54 |
| R4 (10× stake), simulated quotes | $225.25 | $53.36 | $52.78 | $331.39 | $218.32 |
| OV-1, CASH OUT labels only, W = $558 | $271.70 | $0 | $0 | $271.70 | $278.01 |
| R3, W = $558 | $35.60 | $0 | $0 | $35.60 | $514.11 |
| Hold everything | $0 | $0 | $0 | $0 | $549.71 |

In the "both followed" row the CONSIDER sales are 50% of `D25W4_45` at 8:39 PM and 50% of `D25W5_90PLUS` at 8:28 PM, each on the second consecutive CONSIDER.

OV-1 totals at other bankrolls (CASH OUT only / with CONSIDER): $8.28 and $250: $271.70 / $374.40; $1,000: $181.13 / $202.58; $2,000: $0 / $271.70. The CASH OUT amount falls as the bankroll grows, as it should. The with-CONSIDER totals are not monotone in the bankroll because of the 25% grid and the ratchet.

Sensitivity to the fraction rule: if the sell fraction were the continuous optimum rounded down to a 25% step instead of the best grid point, the 8:39 PM sale at W = $558 would be 50% ($181.13) and the with-CONSIDER total $236.82. The choice between the two is a design decision to freeze in the preregistration.

Readings:

- The must-hold case holds: OV-1 never sells below a 25% capture, at any bankroll.
- R3's $35.60 sale is premature by the §8.4 definition (a later executable quote was 10.6× the sale price), although the ticket eventually lost.
- On `D25W4_45` and `D25W5_90PLUS` at W = $558 the offers were about equal to fair value and the tickets were small against the bankroll. The gain from selling, giving the ticket the benefit of the doubt, was under the $5 minimum, so OV-1 says CONSIDER, not CASH OUT. Blaine's manual sales were better in hindsight. That is the opposite regret, and it is reported rather than tuned away.
- The other four Dec 25 wave-4 tickets in the history (`D25W4_35`, `_35_PROT`, `_50`, `_50_PROT`) never left the lottery zone and all lost. Their best simulated offers were $1.35 to $4.94. Protection cost there was a few dollars.

## 10. Test cases

Fixtures under `tests/` with `tmp_path`, no network, no credentials, fixed seeds. "Label" is the policy output.

| # | Case | Inputs | Expected |
|---|---|---|---|
| T1 | **The $35.60 case must HOLD** | N 1,044.88; S 11.4466; offer net $35.60; p̂ 0.0385; 42 legs open; none failing; W in {8.28, 50, 250, 558, 1,000, 5,000}; also with p_lo 0.02 and with p_hi 0.10 | HOLD at every W, reason "lottery lock"; sell fraction 0 |
| T2 | Same ticket, $225.25 offer | κ 0.216, p̂ 0.24 | HOLD (lottery lock). R4 fixture sells here |
| T3 | Same ticket, $362.27 offer | κ 0.347, p̂ 0.382, W 558, two consecutive reads | CASH OUT 75%; proceeds $271.70; 261.22 contracts kept; never 100% |
| T4 | Actual fill, small bankroll | bid 0.376, C $375.7141, W 8.28, no failing leg | CASH OUT 75% (runner cap binds) |
| T5 | Failing leg releases the runner | T4 plus a NO count leg one event from bust with μ_rem 0.8 (q = 0.449) | Up to 100% permitted; card names the leg |
| T6 | Small ladder ticket | N 13.50, S 5, p̂ 0.60, W 558 | HOLD (not a nice offer) |
| T7 | Would-have-won path | T1 state, then every leg hits | OV-1 ends with $1,044.88; R3 fixture ends with $35.60 |
| T8 | Normal variance | Payday zone, p̂ falls 0.45 → 0.36 with no failing leg and an offer below the sell threshold | HOLD; no label change from the fall alone |
| T9 | Stale state, fresh quote (CLA-001 H2) | Snapshot 600 s old, bid well above p̂ × N | NO DECISION (data) → HOLD |
| T10 | Quote disagrees with p̂ by > 25% | p̂ 0.30, bid 0.55 | HOLD until two fresh aligned reads; then p_hi ≥ 0.579 |
| T11 | Units regression | `hit_pct` 0.30 where the product of leg prices is 30% | HOLD (cross-check fails) |
| T12 | Lowball at execution | Label on $362 quote; execution quote nets $300 | Refused: below floor $351.40 |
| T13 | Indicative quote only | Book or model price, no RFQ quote | At most CONSIDER |
| T14 | Hysteresis | One-cycle spike into CASH OUT territory | No CASH OUT label |
| T15 | Ratchet | After selling 75%, same state next cycle | No further sale |
| T16 | Correlation sign | Two same-game legs at 0.60, ρ = +0.3 | p̂ = 0.432, not 0.36 and not below it (CLA-001 §3.5) |
| T17 | Structural legs | Total over, team total over, spread NO on one game | Joint from one simulated score; equals the direct count on that score distribution within Monte Carlo error |
| T18 | Cluster | Three tickets sharing one leg | Joint solution never sells less in total than the separate solutions; each ticket still keeps its runner |
| T19 | Layer 2 vs exact | Equal 90% legs, one at a time, W 558, N 1,044.88, 5% haircut | Values of Appendix B within tolerance; without protections sells at every k ≥ 2; with P1–P2 sells only for k ≤ 12 |
| T20 | Layer 1 bound | Random states | K^L ≥ H always; equal when the best exit is settlement |
| T21 | Monotonicity | Vary one input | Sell fraction does not rise with W, does not rise with p̂, does not fall with the offer |
| T22 | Partial-sale accounting | Sell 75% | Stake pro-rated; remainder tracked under a new key; contracts floored to 0.01 |
| T23 | Protected Pick | PROT YES leg final below the line | Not treated as lost (`compute.py:281-284`); band widened; no CASH OUT on that basis alone |
| T24 | Kill switch | Switch file removed between cycles | No action; logged |
| T25 | Shadow cannot sell | Any state | Plug-in returns `cash_out=False`; `execute_cashout` call count is 0 |
| T26 | Small ticket near fair value | `D25W4_45` at 8:39 PM: N 247.52, p̂ 0.382, offer $85.82 (κ 0.347), W 558, second consecutive read | CONSIDER 50% ($42.91 if followed), not CASH OUT: the certainty-equivalent gain at p_hi is under $5 |

## 11. Interfaces

Proposed location [H]: a new, additive package `research/live_tracker/cashout_shadow/`. It imports existing modules and edits none. The shadow plug-in always returns `cash_out=False`; the monitor acts only on `cash_out is True` (`monitor.py:625`), so shadow mode cannot reach the sell path.

```python
# cashout_shadow/types.py
@dataclass(frozen=True)
class LegLive:
    ticker: str; side: str; state: str              # open | won | lost | unknown
    sport: str; game_id: str; leg_type: str          # count_prop | spread | total | team_total | moneyline
    line: float | None; stat_now: float | None; need: float | None
    q_mkt: float | None; q_state: float | None; q: float | None; sigma_logit: float
    book_bid: float | None; book_ask: float | None; book_age_s: float | None
    flags: tuple[str, ...]                           # foul_trouble, blowout, injury, one_from_bust, ...
    fragile: bool; failing: bool; risk_share: float

@dataclass(frozen=True)
class GameLive:
    game_id: str; league: str; period: int; clock_sec: float; sec_remaining: float
    margin_home: int; total: int; pace: float | None; state_age_s: float

@dataclass(frozen=True)
class Quote:
    contracts: float; bid: float; net_usd: float; fee_usd: float
    source: str; executable: bool; quoted_at: datetime; n_quotes: int

@dataclass(frozen=True)
class JointLive:
    p_indep: float; p_mid: float; p_lo: float; p_hi: float; corr_version: str; missing_cells: int

@dataclass(frozen=True)
class Decision:
    label: str                                       # HOLD | CONSIDER | CASH_OUT | NO_DECISION
    zone: str                                        # lottery | payday | data
    sell_fraction: float; sell_fraction_central: float
    proceeds_usd: float; kept_contracts: float; exit_level: float | None
    ce_gain_usd: float; floor_usd: float | None
    reasons: tuple[str, ...]; card_text: str; policy_version: str

# cashout_shadow/fees.py
def net_proceeds(contracts: float, yes_bid: float) -> tuple[float, float, float]   # gross, fee, net; parity with scripts/cashout_combo.py

# cashout_shadow/leg_live.py
def remaining_minutes(player_state: Mapping, game: GameLive, params: Mapping) -> tuple[float, float]   # mean, sd
def count_leg_prob(need: int, mu_rem: float, dispersion: float, side: str) -> float
def game_line_prob(leg: Mapping, game: GameLive, tables: Mapping) -> float
def blend(q_mkt: float | None, q_state: float | None, book_quality: str, cap_logit: float = 0.4) -> tuple[float, float]
def classify_fragility(leg: LegLive, entry_q: float | None, params: Mapping) -> tuple[bool, bool]      # fragile, failing

# cashout_shadow/joint_live.py
def joint_open_legs(legs: Sequence[LegLive], games: Mapping[str, GameLive], corr: Mapping, seed: int) -> JointLive
def simulate_cluster(tickets: Sequence[Mapping], legs: Sequence[LegLive], games: Mapping[str, GameLive],
                     corr: Mapping, n: int = 50_000, seed: int = 0, checkpoints: Sequence[float] = ()) -> dict
                     # wins (n, tickets) bool; p_path (n, checkpoints, tickets) float

# cashout_shadow/quote_model.py
def fit_quote_model(tape_rows: Iterable[Mapping], through_slate_et: date) -> dict
def expected_quote(p: float, features: Mapping, model: Mapping | None, ratio_now: float | None) -> tuple[float, float]   # ratio, availability

# cashout_shadow/continuation.py
def hold_value(w: float, n: float, p: float) -> float
def ladder_value(w: float, n: float, p: float, a: float, c_now: float, ratio: float, grid: int = 80) -> tuple[float, float]
def simulated_value(sim: Mapping, w: float, tickets: Sequence[Mapping], a: Sequence[float], u: Sequence[float],
                    quote_model: Mapping | None) -> float
def exact_sequential_dp(w: float, n: float, q: float, legs: int, haircut: float, sell_allowed: Callable | None = None) -> list[float]

# cashout_shadow/policy.py
def zone(c_net: float, n: float, w: float, params: Mapping) -> str
def sell_fraction(w: float, n: float, p: float, c_net: float, a_max: float, ratio: float, layer: int = 1, sim: Mapping | None = None) -> tuple[float, float]
def decide_ticket(ticket: Mapping, legs: Sequence[LegLive], games: Mapping[str, GameLive], quote: Quote | None,
                  joint: JointLive, w: float, history: Sequence[Decision], params: Mapping) -> Decision
def decide_cluster(tickets: Sequence[Mapping], ...) -> list[Decision]
def execution_floor(decision: Decision, trigger_quote: Quote, params: Mapping) -> float

# cashout_shadow/explain.py
def render_card(ticket: Mapping, decision: Decision, legs: Sequence[LegLive], games: Mapping[str, GameLive],
                joint: JointLive, quote: Quote | None, w: float) -> str

# cashout_shadow/tape.py
def append_cycle(path: Path, record: Mapping) -> None        # flock + fsync, append-only
def read_prefix(path: Path, until_utc: datetime) -> Iterator[Mapping]

# cashout_shadow/replay.py
def replay_slate(tape_path: Path, outcomes_path: Path, policy: Callable, params: Mapping, w0: float) -> dict
def run_walk_forward(prereg_path: Path) -> dict
def classify_premature(sales: Sequence[Mapping], later_quotes: Sequence[Mapping], outcome: Mapping, mult: float = 2.0) -> list[dict]

# cashout_monitor/plugins/ov1_shadow_rule.py
class OV1ShadowRule:
    is_stub = True                                    # keeps the monitor's live guard refusing
    def evaluate(self, ticket, quote, bankroll_usd) -> TriggerDecision   # always cash_out=False; card and Decision in metrics
```

## 12. Phased implementation plan

Tiers per `research/claude_architect/README.md`: Freebuff for data and backtests, OpenCode for implementation. Every phase is additive, has no database access, no Kalshi writes, and no change to the recorder, the monitor's live path or any running process.

| Phase | Tier | Deliverable | Acceptance tests |
|---|---|---|---|
| **P0** Numeric core | OpenCode | `fees`, `continuation` (hold, ladder, exact DP), `policy.zone`, `policy.sell_fraction` (Layer 1), `explain` | Fee parity with `scripts/cashout_combo.py` on the three Dec 25 fills. Appendix B values. T1–T8, T12–T15, T19–T22, T25. Dec 25 replay table of §9.2 reproduced from the history files |
| **P1** Shadow tape | OpenCode build, Freebuff run | Read-only logger writing §8.1 records each tracker cycle: per-leg book fields, ESPN player lines (minutes, fouls, stat), game state joined from `live_state_v1`, the tracker's `open_legs`; quote source = model only | Append-only under flock; no Kalshi write in any code path (test asserts the method list is GET only); survives a missing ESPN response; one full slate recorded with no "NO DECISION" rate above 10% |
| **P2** Leg live models | Freebuff | Walk-forward fits for rates, dispersions, minutes model, blend weights; fragility classifier; per-series settlement rules read from market rules | Leg metrics of §8.4. Bust-distance reliability within sampling error. No fold uses a slate at or after its test slate (assert). Report where the state model loses to the market |
| **P3** Joint engine | OpenCode | `joint_live` on top of the CLA-002 `cx` package (or its v1 priors if `cx` is not built yet); structural score simulation; cluster simulation | T16–T18. Simulated marginals within 3 standard errors of blended q. Second-half correlation stability report |
| **P4** Layer 2 and full policy | OpenCode | `simulated_value`, `decide_cluster`, hysteresis, ratchet, floor; `ov1_shadow_rule` plug-in | T19 parity with the exact DP. All §10 cases. Monitor dry-run with the plug-in produces cards and zero `execute_cashout` calls |
| **P5** Replay and preregistration | Freebuff | PREREG (parameters, metrics, gates, hash), `replay`, Tracks A/B/C, results report | Hash recorded before scoring. Leak assertions pass. Every policy of §8.3 and every gate of §8.5 reported with slate-clustered intervals. Failures logged to `research/NEGATIVE_RESULTS.md` by the owning bot |
| **P6** Shadow soak | Freebuff | Daily shadow report and cards to Blaine's alert queue (`pending_notifications.jsonl`), labelled SHADOW | At least 30 ET slates. Gate table filled. Owner review of every payday-zone card against what he actually did |
| **Not in this plan** | — | Any live step | Separate brief and separate written approval after G0–G8 |

Owner decisions needed before P5 freezes: the big-upside multiple (default 4×), the runner size (default 25%), the nice-offer floor (default $25 and 5% of bankroll), the bankroll floor B_floor, and whether quote-only RFQ probes (Kalshi writes) are allowed during the soak.

## 13. Risks, open questions, and what was not verified

1. **Blaine's Dec 26 statements** (3:02, 3:08 and 3:09 AM PT) are quoted from this brief as queued in `research/claude_architect/queue.json`. A search of `BLAINE_STANDING_ORDERS.md` did not find them recorded there yet.
2. **No real quote history.** Every replay quote except the three fills is simulated. Whether a maker would have quoted anything at 7:29 PM is unknown.
3. **No point-in-time leg or player data.** Derrick Jones Jr.'s steal count at the time of the halftime sale, and every per-leg price at decision times, are not in any derived file read here. The fragility logic is therefore untested on real data.
4. **Parameters are defaults, not estimates.** κ_big, the runner, the nice-offer floor, fragility thresholds, blend weights and the p_hi stand-in are proposals to be preregistered. The first three are preferences for Blaine to confirm.
5. **Layer 1 overstates waiting value for jumpy tickets.** Layer 2 is required before any CASH OUT label is trusted in the payday zone with few legs left.
6. **The state models may add nothing.** The repo's clock model lost to the Kalshi ask, the pregame blowout adjustment failed its replay, and the live prop estimator is a heuristic. The design survives that outcome (market-anchored blend), but the "live factor" contribution would then be limited to timing, flags and thin-book fallback.
7. **Correlation within the remaining part of a game** is assumed equal to full-game correlation until tested.
8. **Kalshi settlement rules** for overtime, shootouts, did-not-play and Protected Picks were not read for any series. ESPN box labels for minutes and fouls were not checked against a live response.
9. **Protection has a cost in the other direction.** On Dec 25 it would have meant holding four small tickets to zero (a few dollars) and, at W = $558, only a CONSIDER on two offers ($99.74 and $74.26) that Blaine took and was right to take.
10. **Bankroll definition.** Results in the payday zone move a lot with W. An owner-set bankroll floor is needed for stable advice.
11. **What was run.** The frozen R3 module (pure Python, no network) was imported read-only to reproduce its trigger. Unit tests were not run. No file other than this report was written.
12. **Session limits.** Two shell commands were refused by the runner's permission rules (a compound listing that used `awk` and `sed`, and inline Python containing a `#` comment). Each was redone another way; nothing was skipped.

## Appendix A: formulas

- Fee and net: f = 0.07·n·b·(1 − b); C = floor_0.0001(n·b − f); b̃ = C/n.
- Capture ratio κ = C(N, b)/N; upside multiple U = 1/κ.
- Hold to settlement: H = p·ln(w + n) + (1 − p)·ln(w). Certainty equivalent: CE = e^V − w.
- Static Kelly holding when selling at b̃ with total T = w + n·b̃: f* = (p − b̃)/(1 − b̃); n* = clamp(f*·T/b̃, 0, n); sell fraction a = 1 − n*/n (CLA-001 §3.3).
- Ladder: K^L(a) = max over u of (p/u)·ln(w_a + C((1 − a)N, u·r)) + (1 − p/u)·ln(w_a), with w_a = w + a·C_now.
- Exact sequential DP: V_0 = ln(w + N); V_k = max( ln(w + C(q^k·(1 − h))), q·V_{k−1} + (1 − q)·ln w ).
- Counting leg: μ_rem = λ·M·g_pace; YES = P(R ≥ r); NO = P(R ≤ r − 1); risk share s_i = ln q_i / Σ ln q_j.
- Two-leg joint: P = p_A·p_B + ρ_φ·√(p_A(1 − p_A)p_B(1 − p_B)) for a binary correlation ρ_φ; Gaussian-copula form in CLA-002 Appendix A.
- Floor: max(0.97·C_trigger, C_gate).

## Appendix B: numeric reference values for acceptance tests [C]

| Quantity | Value | Tolerance |
|---|---:|---:|
| Net for 1,044.88 contracts at 0.376 | $375.7141 | exact |
| Net at bid 0.95 × 0.038456 on 1,044.88 contracts | $35.60 | $0.01 |
| Fee share at b = 0.04 / 0.20 / 0.376 / 0.60 / 0.90 | 6.72% / 5.60% / 4.37% / 2.80% / 0.70% | 0.01 pt |
| $35.60 case, W = 558: sell / hold / ladder | 6.38620 / 6.36494 / 6.38610 | 1e-4 |
| Same, W = 5,000: sell / hold | 8.52429 / 8.52449 | 1e-4 |
| Exact DP, q = 0.9, W = 558, N = 1,044.88, h = 5%: k = 1 | hold, V = 7.27404 | 1e-4 |
| Same, k = 9 (p = 0.3874, C = $367.56) | sell, V = 6.83039 | 1e-4 |
| Same, k = 13: unconstrained / with P1–P2 | sell 6.68075 / hold 6.67518 (CE $238.92 / $234.49) | 1e-4 |
| Same, k = 31: unconstrained / with P1–P2 | sell 6.38573 / hold 6.37702 (CE $35.32 / $30.17) | 1e-4 |
| Constrained DP sells only for k in | 2 … 12 | exact |
| Kelly holding, C = 375.7141, N = 1,044.88, p = 0.38: W = 8.28 / 558 / 2,000 | 34.1 / 82.8 / 210.7 contracts | 0.5 |
| Same, p = 0.45: W = 558 | 366.6 contracts | 0.5 |
| E ln W at W = 558, p = 0.38, sell 100% / 92% / 75% / 50% / 0% | 6.83917 / 6.84007 / 6.83606 / 6.81627 / 6.72533 | 1e-4 |
| Poisson bust chance, μ = 0.47, need 1 / 2 / 3 more | 0.375 / 0.081 / 0.012 | 1e-3 |
| Poisson bust chance, μ = 0.8, need 1 more | 0.551 | 1e-3 |
| NBA lead 4 at half / 8 with a quarter left (σ = 12.5) | 0.675 / 0.900 | 2e-3 |
| Dec 25 replay, W = 558, `D25W4_45_PROT` | First non-HOLD at 8:29 PM; sale 75% at 8:39 PM for $271.70 | $0.05 |
| Same, certainty-equivalent gain at p_hi at 8:29 PM / 8:39 PM | $13.09 / $16.85 | $0.05 |
| Dec 25 replay, W = 558, `D25W4_45` at 8:39 PM | CONSIDER 50% ($42.91 if followed); gain at p_hi under $5 | $0.05 |
| Dec 25 replay, W = 558, totals: CASH OUT only / with CONSIDER | $271.70 / $340.17 | $0.05 |
| R3 on the same trajectory, W = 558 | CASH_OUT at 7:29 PM, $35.60 | $0.01 |

## Appendix C: default parameters (candidates for preregistration) [H]

| Parameter | Default | Type |
|---|---|---|
| κ_big (lottery lock below this capture ratio) | 0.25 (4× upside) | Owner preference |
| Runner while U ≥ 2 | Keep ≥ 25% | Owner preference |
| Nice offer | ≥ $25 and ≥ 5% of W | Owner preference |
| Bankroll floor B_floor | None (cash) until set | Owner input |
| Sell-fraction grid | 0, 25, 50, 75, 100% cumulative (best grid point; ties to the smaller sale) | Design; round-down is the reported alternative (§9.3) |
| Minimum CE gain for CASH OUT | max($5, 0.5% of W) | Design |
| h_min in p_hi | 0.05 | Design; refit from quote tape |
| Hysteresis | 2 reads ≥ 60 s apart; smaller of the two fractions | Design |
| Ratchet | κ up ≥ 0.10 or failing leg | Design |
| Fragile / failing thresholds | q ≤ 0.80 / q ≤ 0.60 or odds down 4× | Design; validate in P2 |
| Blend weight, good / poor / no book | 0.9 / 0.5 / 0 ; cap 0.4 logit | Prior; refit walk-forward |
| Staleness: state / leg book / quote / alignment | 60 s / 60 s / 20 s / 60 s | Design |
| Execution slippage cap | 3% below the triggering quote | Design |
| Premature-sale multiple | Later quote ≥ 2× sale price | Metric definition |
