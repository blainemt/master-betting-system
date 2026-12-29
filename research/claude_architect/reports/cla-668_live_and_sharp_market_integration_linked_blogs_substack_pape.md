# CLA-668 — Live and sharp-market integration: linked blogs / Substack / papers / datasets

**Worker 6, Claude Architect. Written December 28, 2026 (Pacific).** Research, spec and prototype only. No bet placed, no RFQ created or accepted, no SQLite database or `-wal`/`-shm` file opened, no production code edited, no daemon touched, no commit, no push. Every outcome comes from slates of Dec 3–26; no result for a game on Dec 27 or later was opened. Scope is the six core sports. The executed panels cover NBA, NHL and NCAAB, because the forward tracker logs no NFL, NCAAF or MLB legs (section 8).

Personas: **Devon** built the stage, **Maya** red-teamed each claim (section 7), and **Sora** picked the linked pages worth testing (section 2).

---

## 0. Bottom line

1. **The useful idea in this catalogue heading is closing-line value (CLV) as a fast audit metric, not as a leg selector.** Three linked pages push it: the buildwithallen +EV post-mortem, baseballpredictions.net ("CLV +0.83%") and the Lakeshore Edge "close is sharper" post. On 8,616 clean 85–99c Kalshi tracker legs, CLV is defined as the last pre-tip mid minus the screen ask. CLV explains the leg's shortfall against the screen ask: the slope is 0.81 (SE 0.23, game-clustered). It adds nothing once you score against the last mid: the slope there is −0.19 (SE 0.23). Measured at the same precision, CLV needs **about 78 times fewer legs** than hit-minus-ask (game-clustered; about 300 times on an iid basis). The blog claimed about 7 times. So CLV tells us within one slate whether our screen-to-placement timing is leaking cents. It cannot tell us which leg to take, because the last mid has already absorbed that information.
2. **Leg probability = last pre-tip mid, and the floor is applied to that mid.** In a walk-forward over 15 test dates and 7,020 legs, Brier was 0.08275 at the screen ask, 0.08259 at the screen mid and 0.08235 at the last mid. Adding a walk-forward offset to the last mid gave 0.08237, which is no gain. This replicates CLA-645, CLA-648 and CLA-652 with a different framing.
3. **"MODEL ALERT = the model is missing news; never a discount" (picks-chat board): the second half holds and the first half fails.** On NBA, raw-model gaps of 5–10+ pp against the mid were no more likely to sit on legs with injury news (news share 19–22% in every gap class, against 18.7% where the model agrees). In every gap class the mid was calibrated (for example, gap −10 pp or more: hit 89.4% against a mid of 88.8%, n 282). The model was off by about its own gap. A big gap is model error, not hidden news. The rule stays *hold and never discount*, and a gap must never be used to boost a leg.
4. **Placed legs: in-play fills lose about 4.7c of CLV and pregame fills about 0.8c.** Over 2,614 unique placed legs, the 194 placed after tip hit 86.6% against a fill ask of 90.4 (−3.8 pp, SE 2.2), and their last pre-tip mid had already fallen to 85.6. Pregame legs were calibrated to the fill ask (−0.3 pp, SE 0.8). This matches CLA-641 and CLA-644 and gives a one-number post-mortem alarm: ticket mean leg CLV of −3c or worse.
5. **Executed shadow gate (schema `cla668.linked_live_gate.v1`).** It applies the floor on the last mid, re-quotes on fresh news or a CLV slide of 3c or more, holds on a model alert and blocks in-play legs. Of 5,620 legs that screened at 90–99c, 4,539 pass. The passed legs hit **93.8% against p_leg 93.8%** (screen ask 94.9). The 1,031 legs dropped because the last mid fell below 0.90 hit **88.0% against a screen ask of 90.9%**. The result holds in both halves of December (passed legs −1.0 and +0.5 pp against p_leg). Nothing is fitted. For a five-leg ticket at $2.50 under independence, this moves the expected hit from 68.5% to 72.6%. **Both remain below the price paid** (about −$0.14 EV per $2.50 ticket on passed legs). The gate fixes calibration, not edge.
6. **Two claims cannot be tested at the tracker's resolution, and both matter for staleness.** The first is buildwithallen's "a Kalshi edge lives about 10 minutes, a sportsbook prop edge 51". The second is its gate "price moved twice in ten minutes". The tracker's median gap between quotes is 115 min for NBA, 137 for NCAAB and 91 for NHL, with a 10th percentile of 60–84 min. Both therefore become **submit-time checks** in the spec: re-quote if the last quote is more than 10 minutes old, and hold if the mid moved twice in the last 10 minutes. They are shadow-logged until a fine-grained tape exists.
7. **Boosters (NCAAB game lines only in this tracker):** game-line legs whose mid slid 3c or more below the screen ask hit 84.0% against a last mid of 87.9 (−3.9 pp, SE 3.1, n 188; H1 −6.6, H2 −2.0). This is consistent with CLA-636's "NCAAB spread NO drift under-reacts". It stays **shadow only**: z is about 1.3, and NCAAB is excluded from live tickets anyway.
8. **No promotion. Nothing goes live.** The CLV audit (post-mortem metric) and the floor-on-last-mid rule are ready for Blaine's review as audit and spec items. Every gating idea from these pages is either already covered by a sibling brief or below our data's resolution.

---

## 1. Data, method and runner constraints

| Input | Rows | Window | What it gives |
|---|---:|---|---|
| `CLA-645_scripts/e645.jsonl` | 32,356 legs | Dec 3–26 | First and last pre-tip Kalshi quote per tracker leg (ask, bid, production cal_p `c`, raw model `mp`), tip time, outcome |
| `CLA-653_scripts/n653.jsonl` | 15,312 NBA legs | Dec 3–26 | ESPN Out-news counts between quotes, before the first quote, and minutes from the latest same-team Out event to the last quote |
| `CLA-638_scripts/placed_drift.jsonl` | 2,614 placed legs (178 tickets) | Dec 3–26 | Fill ask, last pre-tip tracker mid, placement lead time |
| `research/discovery/reddit_alpha/raw/links/*.md` | 41 saved pages | — | The linked pages themselves |

- **Clean book**: width (ask − bid) at most 5c and bid at least 0.30 (CLA-637 one-sided trap), at the quote used.
- **CLV** (this brief): `clv = mid_last − ask_screen` for tracker legs, and `mid_last − fill_ask` for placed legs. It is measured mid-to-ask, so a leg whose price never moves has CLV of minus half the spread (about −0.5c).
- **Standard errors** are clustered by game throughout. Walk-forward offsets use only dates before the test date.
- **Runner**: `python3 -c` needed approval, so every number was computed in inline single-line jq. Programs and check values are in `CLA-668_scripts/README.md`. The Python port `cla668_linked_live_gate.py` was **not executed**.
- **Information timing**: every feature uses only quotes logged before tip, plus ESPN news stamped before the last quote. `y` is used only for scoring.

---

## 2. What the linked pages claim (Sora's triage)

The catalogue heading (`catalog.md` lines 693–795) is a list of 100 URLs with no hypothesis. CLA-204 already ran the walk-forward checks on its pre-game claims: model alert, edge rank, dueness, close-vs-open, NFL wind and MLB favourites. This brief takes only the claims that touch **timing, steam, injury news, staleness or in-game state**.

| # | Page (saved file) | Claim relevant to live/sharp/injury | Testable here? | Section |
|---|---|---|---|---|
| L1 | buildwithallen "+EV app, why I shut it down" (`link_3e5b5624fb18.md`) | "Closing line value tells you whether you got a good price; one result tells you almost nothing." Promotion gate: a model gets weight only if it beats the top-down price on CLV over 300+ graded replay bets | Yes | 3.1–3.2, 6 |
| L2 | same | "Median bettable sportsbook prop edge lasted 51 minutes … on Kalshi, 10 minutes" | No: tracker cadence 91–137 min | 3.0 |
| L3 | same | Gates: stale data; game already started; quote not re-confirmed; price moved twice in ten minutes; price more than 10 points better than fair | Partly: started, not re-confirmed (re-quote), >10 pts | 3.3, 3.5, 5 |
| L4 | same | "Kalshi's CLV was negative … guess: Kalshi's book reacts to injury news faster than my polled Pinnacle anchor" | Indirectly (CLA-114 says Kalshi lags ESPN by 10–20 min) | 3.4 |
| L5 | same | LLM critic "no-bet" calls averaged −3.2 pts CLV, half of them NBA Kalshi lines with unresolved injury news | Yes (NBA news join) | 3.3 |
| L6 | same | "Missed bets had higher CLV than filled; the best prices disappear first" | Partly (CLV bins) | 3.1 |
| L7 | baseballpredictions.net (`link_082e6fa3cf6a.md`) | "CLV +0.83%. Markets moved toward our picks after placement" | Method only (MLB is out of season; CLA-204 showed its win rate is the favourite's) | 3.2 |
| L8 | Lakeshore Edge (`link_e7fcb01d8c17.md`) | Close sharper than open; side the line moved toward wins at the close | Done in CLA-204/CLA-113; re-checked on Kalshi legs | 3.2 |
| L9 | picks-chat "The Fixer" board (`link_83ec2d28819a.md`, via CLA-204) | "MODEL ALERT — the gap is too big to trust; usually the model missing news. Never a discount." | Yes | 3.3 |
| L10 | Signal & Noise "Can you beat Polymarket?" (`link_0209b7d5a7e1.md`) | Ten approaches lose to the price, including momentum and "borrow a sharp sportsbook's closing line" | Consistent with CLA-635 (momentum null) and CLA-284 (book loses to mid) | 4 |
| L11 | Forecast-Dojo, arXiv 2609.28876 (`link_72efe1316f1a.md`) | Better capture of new evidence improves LLM forecasts, but every model trails the market | Design note only | 4 |
| L12 | Bloomberg "insider traders" (`link_855427a8db77.md`) | Informed flow moves prediction-market prices before public news | Already measured: CLA-653 (no-news down-moves −4.3 pp vs mid, shadow) | 4 |
| L13 | OddsQuant CLV kit (`link_4c726ed1a3f0.md`) | Open-to-close de-vigged CLV dataset | Soccer, out of scope; method only | — |

Out of scope and ignored: tennis datasets, soccer kits, political-forecast pages, and the BTC 15-minute market page.

---

## 3. Results

### 3.0 Tracker resolution (T0): the 10-minute claims are below it

| Sport | Legs (2+ quotes) | Median gap between quotes | 10th pct gap | Median quotes per leg | Median last-quote lead before tip | 10th pct lead |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 13,069 | 115 min | 60 min | 6 | 49 min | 17 min |
| NCAAB | 13,997 | 137 min | 84 min | 9 | 60 min | 30 min |
| NHL | 2,191 | 91 min | 60 min | 5 | 60 min | 46 min |

A 10-minute edge life (L2) and "moved twice in ten minutes" (L3) cannot be seen on a tape sampled about every two hours. Nothing here confirms or refutes them. In the spec they become submit-time checks, and the replay cannot score them (section 5.3).

### 3.1 CLV bins (T1): CLV explains the screen-ask shortfall, and the last mid is calibrated

Clean 85–99c screen ask, clean last book: 8,616 legs, 697 games.

| CLV bin (last mid − screen ask) | n | Games | Hit | Screen ask | Last mid | Mean CLV | Hit − screen ask (SE) | Hit − last mid (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| −3c or worse | 1,085 | 292 | 87.8 | 91.3 | 87.1 | −4.2 | **−3.5 (1.1)** | +0.7 (1.1) |
| −3c to −1c | 4,077 | 604 | 91.1 | 92.5 | 90.8 | −1.6 | −1.3 (0.5) | +0.3 (0.5) |
| flat (±1c) | 2,888 | 403 | 91.1 | 91.1 | 90.9 | −0.2 | +0.1 (0.5) | +0.3 (0.5) |
| +1c to +3c | 502 | 157 | 90.6 | 89.1 | 90.6 | +1.5 | +1.5 (1.2) | +0.1 (1.2) |
| +3c or better | 64 | 47 | 87.5 | 87.7 | 91.7 | +4.0 | −0.2 (5.2) | −4.2 (5.2) |
| **All** | 8,616 | 697 | 90.7 | 91.6 | 90.4 | −1.3 | −1.0 (0.4) | +0.3 (0.4) |

By half, for the "−3c or worse" bin: H1 (Dec 3–13) −4.6 against the screen ask and −0.4 against the last mid; H2 (Dec 14–26) −2.2 and +2.0. By sport for the same bin: NBA −3.2 / +1.1 (n 767); NCAAB −7.9 / −3.9 (n 188); NHL +1.2 / +5.1 (n 130). So the "price moved against you" effect is real against the screen price in NBA and NCAAB. It is fully absorbed by the last mid in NBA, partly in NCAAB (section 3.6), and not visible in NHL.

**L6, "the best prices disappear first":** the 566 legs whose mid rose 1c or more above the screen ask hit at their last mid (+0.1 and −4.2 against it). Buying at the screen ask would have earned +1.5 pp on the larger bin, but these legs are only 6.6% of the panel, and chasing them is the "live-ask chase" CLA-640 found pays nothing extra. No rule.

### 3.2 CLV as an audit metric (T2): about 78 times faster than hit rate, with no selection value

| Statistic | Value |
|---|---|
| Legs, games, dates | 8,616 / 697 / 22 |
| Slope of (y − screen ask) on CLV | **0.811 (SE 0.232)**: one cent of adverse CLV costs about 0.8 pp of hit rate against the screen ask |
| Slope of (y − last mid) on CLV | **−0.189 (SE 0.232)**: null; the last mid already holds the move |
| Leg-level SD: CLV / hit − screen ask | 0.016 / 0.288 |
| Legs needed for equal SE (iid) | about 307 times more for hit-minus-ask |
| Same, game-clustered | **about 78 times** more for hit-minus-ask |
| Day-level correlation, mean CLV vs mean (hit − screen ask), 22 dates | 0.46 |

The blog said CLV "stabilises about 7 times faster". On Kalshi 85–99c legs it is roughly an order of magnitude better than that, because a 90c leg's outcome is a rare-miss Bernoulli while its CLV is a small continuous number. Two cautions from Maya:

- CLV measures **timing and price slippage**, not leg skill. A slate's mean CLV of −1.3c is half-spread plus mild adverse drift. A positive mean CLV would say we screen early on legs that firm up. It would not say the legs are good bets. CLV does not replace hit-rate calibration in promotion (section 6).
- The day-level correlation of 0.46 means CLV tracks a meaningful part of daily hit-minus-ask swings, but most of the daily variance is outcome noise. CLV can confirm a leak within a day; it cannot certify a winning day.

**Walk-forward (T6), 15 test dates from Dec 10, 7,020 legs:**

| Leg probability used | Brier |
|---|---:|
| Screen ask | 0.08275 |
| Screen ask + WF offset | 0.08272 |
| Screen mid | 0.08259 |
| **Last pre-tip mid** | **0.08235** |
| Last mid + WF offset | 0.08237 |

The last mid beats every screen-time price. A walk-forward calibration offset on top of it adds nothing.

### 3.3 Model alert × injury news (T3, T4): big gaps are model error, not hidden news

**T3 (production cal_p) is untestable on NBA.** cal_p is anchored to the ask (CLA-586): only 90 of 5,568 NBA legs had a cal_p gap of 2 pp or more against the mid, and none reached 5 pp. Any "alert" built on cal_p is silent by construction.

**T4 (raw model `mp1` against the last mid), clean 85–99c last mid:**

| Sport | Gap class (model − mid) | n | Games | Hit | Last mid | Raw model | Hit − mid (SE) | Hit − model |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | +5 to +10 pp | 102 | 60 | 86.3 | 86.8 | 93.2 | −0.5 (4.1) | −6.9 |
| NBA | agree (±5) | 4,177 | 117 | 91.5 | 90.9 | 89.7 | +0.6 (0.4) | +1.8 |
| NBA | −5 to −10 | 1,007 | 115 | 90.3 | 90.7 | 83.8 | −0.4 (1.0) | +6.5 |
| NBA | −10 or more | 282 | 98 | 89.4 | 88.8 | 75.4 | +0.6 (1.8) | +14.0 |
| NCAAB | +10 or more | 12 | 11 | 91.7 | 86.3 | 97.2 | +5.4 (8.2) | −5.5 |
| NCAAB | +5 to +10 | 105 | 77 | 93.3 | 89.1 | 95.7 | +4.3 (2.4) | −2.4 |
| NCAAB | agree | 1,142 | 414 | 95.0 | 94.2 | 94.4 | +0.8 (0.8) | +0.6 |
| NCAAB | −5 to −10 | 178 | 130 | 92.7 | 92.9 | 85.8 | −0.2 (2.4) | +6.9 |
| NCAAB | −10 or more | 141 | 95 | 93.6 | 92.1 | 78.1 | +1.5 (2.6) | +15.6 |
| NHL | +5 to +10 | 59 | 40 | 89.8 | 86.9 | 93.2 | +2.9 (4.1) | −3.3 |
| NHL | agree | 586 | 103 | 89.2 | 90.2 | 91.6 | −0.9 (1.6) | −2.3 |

**News share by NBA gap class** (a same-team or opposing Out event between quotes): +5 to +10: 21.6% (fresh within 60 min: 10.8%); agree 18.7% (7.6%); −5 to −10: 19.4% (7.5%); −10 or more: 19.1% (8.9%). Model gaps are not concentrated on news legs.

**Cross by news state (NBA):** the mid stays calibrated within about 2 SE in every gap × news cell with more than 25 legs. The one eye-catching cell is a gap of −10 pp or more with same-team news between quotes: n 16, 7 games, hit 68.8% against a mid of 88.3 (−19.6, SE 11.7, z about −1.7). It is one of 28 cells, it does not survive any multiplicity correction, and it is logged in the ledger as exploratory.

**L5 (critic no-bet on unresolved injury news, −3.2 pts CLV):** on NBA 85–99c legs, mean CLV is −1.0c with a same-team Out event within 60 min of the last quote, −0.9c with one between quotes, and −0.8c with no news. Hit against the last mid is +1.0 (SE 1.6), +1.1 (1.5) and +0.9 (0.5). Once the leg is re-quoted after the news, unresolved news costs nothing. The blog's −3.2 most likely reflects its polled Pinnacle anchor being stale (its own guess, L4), not Kalshi mispricing. On our side the equivalent risk is pricing off a stale **screen** quote, which the gate's re-quote handles.

### 3.4 Kalshi vs book reaction speed (L4)

This is not re-tested here. CLA-114 measured Kalshi lagging ESPN injury posts by 10–20 minutes, and CLA-651 found Odds API lines fresh at fetch. CLA-635 found the pool's `sharp_age_min` is the cache file's age, not the book's update time, and CLA-650 found steam gates blind on about half of NBA/NHL legs and all NFL legs. The blog's guess that Kalshi beats the book to news is the opposite of what we measured. Either way the operational rule is the same: **re-quote Kalshi at submit, and treat a book anchor older than 30 minutes as NOT_EVALUATED, never PASS**.

### 3.5 Placed legs (T5): in-play CLV is the loud alarm

2,614 unique placed legs, 302 games, 178 tickets.

| Slice | n | Tickets | Hit | Fill ask | Last pre-tip mid | Mean CLV | Hit − fill ask (SE) | Hit − last mid (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 2,614 | 178 | 86.5 | 87.1 | 86.0 | −1.1 | −0.6 (0.8) | +0.5 (0.8) |
| **In-play fills** | 194 | 33 | 86.6 | 90.4 | 85.6 | **−4.7** | **−3.8 (2.2)** | +1.0 (2.0) |
| Pregame fills | 2,420 | 165 | 86.5 | 86.8 | 86.0 | −0.8 | −0.3 (0.8) | +0.5 (0.8) |
| Pregame, 6 h+ before tip | 274 | 42 | 85.0 | 83.2 | 81.9 | −1.3 | +1.8 (2.5) | +3.1 (2.5) |
| Pregame, 2–6 h | 1,021 | 125 | 83.9 | 86.0 | 85.4 | −0.6 | −2.0 (1.3) | −1.4 (1.3) |
| Pregame, 30–120 min | 860 | 99 | 89.2 | 88.2 | 87.5 | −0.8 | +1.0 (1.3) | +1.7 (1.3) |
| Pregame, 0–30 min | 265 | 40 | 89.4 | 89.3 | 88.2 | −1.1 | +0.1 (2.3) | +1.2 (2.3) |
| Pregame, CLV −3c or worse | 92 | 56 | 82.6 | 85.1 | 80.8 | −4.3 | −2.5 (4.3) | +1.8 (4.3) |
| Pregame 90c+, CLV −3c or worse | 25 | 22 | 84.0 | 92.5 | 88.7 | −3.8 | −8.5 (7.2) | −4.7 (7.1) |

In-play fills paid a 90.4c ask on legs whose pregame mid was already 85.6. This matches CLA-641 (−4.1 pp against the ask, −10 in the first 20 minutes) and CLA-644 (in-game legs hit about 85% whatever the ask). Per series, every pregame series is within 2 SE of its fill ask. The weakest are NBA assists (−3.2, SE 2.2) and NCAAB totals (−4.2, SE 3.9).

### 3.6 Booster drift (T7): NCAAB game lines under-react, shadow only

Every game-line leg in the tracker is NCAAB (no NBA or NHL game lines are logged).

| NCAAB game legs | n | Games | Hit | Screen ask | Last mid | Hit − last mid (SE) |
|---|---:|---:|---:|---:|---:|---:|
| CLV −3c or worse | 188 | 130 | 84.0 | 92.0 | 87.9 | −3.9 (3.1) |
| Rest | 1,471 | 454 | 94.8 | 94.6 | 93.5 | +1.3 (0.8) |
| Spreads, CLV −3c or worse | 77 | 63 | 81.8 | 92.7 | 89.0 | −7.2 (4.9) |
| Totals, CLV −3c or worse | 97 | 69 | 86.6 | 91.8 | 87.6 | −1.0 (4.3) |
| H1 / H2 (CLV −3c or worse) | 78 / 110 | 65 / 65 | 82.1 / 85.5 | — | 88.7 / 87.4 | −6.6 (4.8) / −2.0 (4.0) |

The direction matches CLA-636: NCAAB spread NO drift under-reacts. It is not significant (z about 1.3), it shrinks in H2, and NCAAB legs are excluded from live tickets. It is logged as shadow lead `S668-1`, research only. For the live booster family (NHL NO Over tail totals and similar), the tracker has no game-line quotes, so no drift test was possible here. CLA-643 found the tail-total mid absorbs the DK move.

### 3.7 Executed shadow gate (T8, T9)

Universe: 5,620 legs with a clean 90–99c screen quote. The stage runs per leg, with no fitted parameter.

| Action | n | Games | Hit | Screen ask | p_leg (last mid) | Hit − screen ask | Hit − p_leg (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| PASS | 3,843 | 604 | 94.1 | 94.8 | 93.9 | −0.7 | +0.2 (0.4) |
| PASS_REPRICED (mid 3c+ below screen ask, still ≥ 0.90) | 301 | 150 | 91.0 | 96.3 | 92.8 | −5.3 | −1.8 (1.8) |
| PASS_REQUOTED_NEWS (NBA, same-team Out within 60 min) | 221 | 27 | 91.9 | 94.1 | 93.0 | −2.2 | −1.1 (2.0) |
| PASS_ALERT_HOLD (raw model ±10 pp from mid) | 174 | 116 | 93.1 | 94.2 | 93.4 | −1.1 | −0.2 (2.0) |
| **All passes** | **4,539** | 652 | **93.8** | 94.9 | **93.8** | −1.1 | **0.0 (0.4)** |
| DROP_FLOOR_ON_MID (last mid < 0.90) | 1,031 | 301 | 88.0 | 90.9 | 88.3 | −2.9 | −0.4 (1.2) |
| DROP_BOOK (last book wide or one-sided) | 44 | 25 | 90.9 | 93.2 | 92.0 | −2.3 | −1.1 (5.6) |
| BLOCK_INPLAY | 6 | 2 | 100 | 94.7 | 93.1 | — | — |
| Screen universe (no gate) | 5,620 | 669 | 92.7 | 94.1 | 92.8 | −1.4 | −0.1 (0.4) |

BLOCK_INPLAY has only 6 rows because `e645` keeps pre-tip quotes only. Those 6 are two NCAAB games whose tip time changed between rows. The in-play evidence is in section 3.5.

**Chronological halves (T9):**

| Half | Group | n | Hit | Screen ask | p_leg | Hit − p_leg (SE) | Brier screen ask / p_leg |
|---|---|---:|---:|---:|---:|---:|---|
| Dec 3–13 | All passes | 1,587 | 92.8 | 95.1 | 93.8 | −1.0 (0.6) | 0.06634 / 0.06555 |
| Dec 3–13 | Drop floor on mid | 448 | 89.1 | 91.1 | 88.2 | +0.9 (1.7) | 0.09769 / 0.09696 |
| Dec 14–26 | All passes | 2,952 | 94.3 | 94.7 | 93.8 | +0.5 (0.5) | 0.05331 / 0.05337 |
| Dec 14–26 | Drop floor on mid | 583 | 87.1 | 90.7 | 88.5 | −1.3 (1.6) | 0.11383 / 0.11230 |

By sport, the passes are calibrated in NBA (PASS +0.0, SE 0.5), NCAAB (+0.7, SE 0.7) and NHL (+0.1, SE 1.6). NHL PASS_REPRICED is the weakest cell: n 39, −8.2 (SE 5.8). It is noted, with no rule.

**What this does for a ticket (illustrative; assumes independent legs; stake $2.50):**

| Five-leg ticket built from | Price (product of mean asks) | Expected hit (product of leg hit rates) | Payout if it hits | Expected return |
|---|---:|---:|---:|---:|
| Screen universe, no gate | 0.738 | 0.685 | $3.39 | $2.32 |
| Gate passes | 0.770 | 0.726 | $3.25 | $2.36 |
| Legs the gate drops | 0.621 | 0.528 | $4.03 | $2.13 |

The gate raises ticket hit probability by about 4 points, which is Blaine's stated priority. It does not make the ticket +EV at posted asks. The RFQ multiplier and Protected Picks economics are outside this panel.

---

## 4. Claims checked against sibling work, not re-run

| Claim | Sibling evidence | Verdict |
|---|---|---|
| Momentum and "follow the move" (Polymarket series, Part 2) | CLA-635: Kalshi steam absorbed by current mid, WF momentum null in NBA/NCAAB/NHL | Agrees: no momentum boost |
| "Borrow a sharp book's close as a signal" (Part 4) | CLA-284: book prop prices lose to the Kalshi mid; CLA-658: NBA book at or above mid + 3 pp is a look-ahead-tainted lead | Agrees: the book is a staleness check, not a probability |
| Informed flow ahead of news (Bloomberg) | CLA-653: no-news down-moves −4.3 pp vs mid (WF thin, shadow); CLA-661: no game-level news on X; listener lag 1–8 min | Possible insider-like drift, already shadowed; no new test |
| Evidence capture improves forecasts, but markets win (Forecast-Dojo) | CLA-654: model dissent absorbed by last mid; CLA-648: 90c+ mid calibrated at every horizon | Agrees: capture news to trigger re-quotes, not to override the mid |
| Power de-vig of the sharp book (buildwithallen) | CLA-188: power de-vig calibrates | Already adopted for book anchors |
| "Missed bets had higher CLV" (adverse selection on fills) | CLA-658: maker fills after a drop are adverse; CLA-640: live-ask chase hits at pregame mid | Agrees: never chase a firming price, never rest maker orders through news |

---

## 5. Specification: how the topic gates or boosts a leg before placement

### 5.1 Feature definitions (exact)

| Feature | Definition | Source at placement | Staleness rule |
|---|---|---|---|
| `ask_screen`, `bid_screen` | Kalshi best ask/bid when the leg entered the candidate pool | prewarm pool row | — |
| `ask_last`, `bid_last` | Kalshi best ask/bid fetched **at submit** (GET orderbook) | placer | refetch if older than **10 min** (L2) |
| `clean_last` | `ask_last − bid_last ≤ 0.05` and `bid_last ≥ 0.30` | derived | — |
| `mid_last` | `(ask_last + bid_last)/2` if `clean_last`, else undefined | derived | — |
| `p_leg` | `mid_last` (all sports). NCAAB research arms use `min(cal_p, ask)` per CLA-181/645 | derived | — |
| `clv_c` | `100·(mid_last − ask_screen)` | derived | — |
| `model_gap` | `model_p_raw − mid_last` (raw model, not cal_p) | model file | model snapshot older than 720 min: display only (CLA-654) |
| `model_alert` | `abs(model_gap) ≥ 0.10` | derived | — |
| `news_state` | `FRESH60` if a same-team ESPN Out/Doubtful event is stamped within 60 min before the submit-time quote; `BETWEEN_SAME`/`BETWEEN_OPP` if one landed since the screen; else `QUIET`; `NA` if no feed | ESPN injuries / prewarm injury gate | feed older than 30 min means `NA`, which is NOT_EVALUATED (CLA-650: the injury gate fails open on None) |
| `sharp_age_min` | Minutes since the **book's** `last_update` for the matched Odds API market (not the cache file mtime; CLA-635) | Odds API cache | over 30 min means NOT_EVALUATED |
| `mid_moves_10m` | Count of mid changes of 1c or more in the 10 minutes before submit (needs two or more orderbook snapshots) | placer re-poll | — |
| `in_play` | `now ≥ game start` recomputed at submit (not the pool's `phase` key; CLA-649/651) | ESPN scoreboard + Kalshi | — |

### 5.2 Gate logic (pre-placement, per leg)

```
def cla668_gate(leg, floor):                      # floor = Blaine's probability floor, e.g. 0.90
    q = fetch_orderbook(leg.ticker)               # GET only
    if q.age_min > 10:          q = fetch_orderbook(leg.ticker)        # re-confirm (L2/L3)
    if now() >= leg.game_start: return BLOCK("INPLAY")                  # L3 "game already started"; T5 in-play CLV -4.7c
    if not clean(q):            return DROP("BOOK")                     # width > 5c or bid < 0.30
    p = mid(q)                                                         # T6: last mid is the leg probability
    if p < floor:               return DROP("FLOOR_ON_MID")             # T8: dropped legs hit 88.0 vs screen ask 90.9
    flags = []
    if abs(leg.model_p_raw - p) >= 0.10: flags += ["ALERT_HOLD"]        # T4: model error, never discount or boost
    if news_state(leg) == "FRESH60":     flags += ["REQUOTED_NEWS"]     # T3/L5: priced once re-quoted
    if news_state(leg) == "NA":          flags += ["NEWS_NOT_EVALUATED"]
    if p - leg.ask_screen <= -0.03:      flags += ["REPRICED"]          # T1: screen ask overstated by ~3.5 pp
    if sharp_age_min(leg) is None or sharp_age_min(leg) > 30: flags += ["SHARP_NOT_EVALUATED"]
    if mid_moves_10m(leg) >= 2:          flags += ["HOLD_TWO_MOVES_10MIN"]   # shadow only: untested (T0)
    return PASS(p_leg=p, flags=flags)
```

**Boosts.** None. Every "boost" tested here (up-steam, positive CLV, model above mid, sharp book above mid) is absorbed by the last mid or tainted by look-ahead. The topic only gates and re-prices.

**Holds.** `ALERT_HOLD` and `HOLD_TWO_MOVES_10MIN` are shadow-only flags. They do not change `p_leg` or drop the leg, and they are logged for the forward test (section 6).

### 5.3 Timing (Pacific)

| When | Action |
|---|---|
| Pool build (prewarm, every 15 min) | Record `ask_screen`, `bid_screen`, `t_screen`, `model_p_raw`, the book's `last_update` |
| Injury checks (NBA about 90 and 30 min before tip; NHL goalie window about 2:30 PM PT) | Recompute `news_state`; any FRESH60 leg must be re-quoted before it can be used |
| Submit (placer) | Orderbook GET; refetch if older than 10 min; recompute `in_play`; apply the floor on `mid_last`; write the shadow row |
| After tip (post-mortem) | Fetch the last pre-tip mid per leg; compute `clv_c` per leg and the ticket's mean CLV; alarm on ticket mean CLV of −3c or worse, or any leg filled in-play |

### 5.4 By leg type and format

| Leg type / format | Effect of this topic | Evidence |
|---|---|---|
| **Protected star floors (`*PROT` YES)** | Floor on `mid_last`, and keep the 96c+ rule for `*PROT` YES (CLA-276/296). A `*PROT` leg whose mid slid below 96c since the screen is dropped. Switch players rather than move to a tighter rung when the safer rung is capped | T1 slope 0.81; sibling *PROT 96c+ rule. Only 2 `*PROT` placed legs in T5, so no direct test |
| **Right-tail breakouts** | Not a placement leg class here (YES ceilings sit below 85c). For any breakout used as a booster: `p_leg = mid_last`, never boosted by model gap | T4: model +5 pp above mid hit at the mid |
| **Independent extreme tail-total/spread boosters** | Same gate. NCAAB game lines with CLV −3c or worse are a shadow veto lead (S668-1); NCAAB is excluded live anyway | T7 |
| **Dabble 16** | Build all 16 legs from the last Kalshi mid at slip time, not the morning screen: CLA-645 P6 shows top-16-by-last-mid slips perfect on 12 of 16 dates against 9 of 16 at the first quote. Exactly 16 legs; on NHL slates finalise after the 2:30 PM PT goalie/injury window | CLA-645 P6 |
| **Combo multiplier efficiency** | Fixing `p_leg` raises five-leg hit probability from 68.5% to 72.6% at a $2.50 stake, but expected return stays below stake at posted asks ($2.36). Multiplier gains must come from RFQ pricing, not this gate | §3.7 |
| **Pre-bet audit** | Shadow row per leg (schema 5.5) written **before** the order; immutable | — |
| **Post-mortem audit** | Leg and ticket CLV; in-play fill count; FRESH60 and REPRICED counts against their realised hit | T2, T5 |

### 5.5 Shadow-output schema `cla668.linked_live_gate.v1`

One JSON object per evaluated leg (replay file: `CLA-668_scripts/shadow_cla668_dec03_26.jsonl`, 5,620 rows).

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `"cla668.linked_live_gate.v1"` |
| `leg`, `sport`, `market`, `side`, `game`, `date` | str | Kalshi ticker:side, sport, market family, yes/no, game id, slate date (PT) |
| `tip_ts`, `t_screen`, `t_last` | int (epoch s, PT clock as in e645) | Game start, pool screen time, last quote time |
| `lead_last_min`, `screen_to_last_min`, `n_quotes` | int | Minutes from last quote to tip, screen to last quote, quote count |
| `ask_screen`, `bid_screen`, `ask_last`, `bid_last` | float | Quotes |
| `clean_last` | bool | Width ≤ 5c and bid ≥ 0.30 at the last quote |
| `mid_screen`, `mid_last` | float | Mids |
| `clv_c`, `drift_c` | float (cents) | `mid_last − ask_screen`; `mid_last − mid_screen` |
| `model_p_last`, `model_gap`, `model_alert` | float, float, bool | Raw model, its gap to the mid, gap of 10 pp or more |
| `news_state` | enum | `FRESH60`, `BETWEEN_SAME`, `BETWEEN_OPP`, `QUIET`, `NA` |
| `in_play` | bool | Last quote at or after tip |
| `floor`, `p_leg` | float | Floor applied; leg probability (= `mid_last`) |
| `action` | enum | `PASS`, `PASS_REPRICED`, `PASS_REQUOTED_NEWS`, `PASS_ALERT_HOLD`, `DROP_FLOOR_ON_MID`, `DROP_BOOK`, `BLOCK_INPLAY` |
| `y` | int or null | Outcome (replay only; null in live shadow) |

The live version adds `quote_age_min`, `sharp_age_min`, `mid_moves_10m` and `flags[]` (section 5.2).

---

## 6. Promotion criteria (nothing is promoted by this brief)

| Item | Status | What it needs before Blaine sees it as a live change |
|---|---|---|
| **A. CLV post-mortem metric** (leg and ticket mean CLV, in-play fill count) | Ready for review as an audit report item. It changes no bet | Blaine's yes. It reads results only after settlement and needs no t-stat |
| **B. Floor on last mid at submit** (placer currently floors on the ask, CLA-652) | Spec | Paper test on single contracts: 2+ weeks of shadow rows after Dec 28 in the untouched holdout; the passed-leg calibration residual stays within ±1 pp; dropped legs hit at least 2 pp below their screen ask with forward t ≥ 3.0; counted in the ledger |
| **C. Submit-time re-quote (10 min) and in-play block** | Spec | Same paper test. In-play block evidence already sits at t of about 1.7 here and about 3 in CLA-644; needs forward t ≥ 3.0 on post-Dec 28 data |
| **D. ALERT_HOLD, HOLD_TWO_MOVES_10MIN** | Shadow only | No action until a fine-grained tape exists (two or more snapshots per 10 min) and a forward t ≥ 3.0 shows held legs hit below their mid |
| **E. S668-1 (NCAAB game-line CLV −3c veto)** | Shadow lead, research only | NCAAB stays off live tickets; forward t ≥ 3.0 on a later season-to-date sample |
| **F. Any model-based boost** | Rejected | Following L1's own rule, a model gets weight only if it beats the last mid on CLV **and** on Brier over 300+ graded forward legs, at forward t ≥ 3.0 |

---

## 7. Maya's red team

- **Leakage.** `mid_last` is the last **pre-tip** quote. In the replay it is also later than the screen, which is the point: at submit the placer sees it. CLV against the post-tip close was not used anywhere. `y` enters only the scoring.
- **Selection.** T1/T2 condition on a clean book at **both** quotes. A leg whose book went one-sided is dropped (DROP_BOOK, 44 legs), so CLV statistics are for legs a placer could still buy.
- **Clustering.** All SEs are game-clustered. Same-game NBA props share game-level shocks, and iid SEs would be about 2 times too small (T2's 307 against 78 shows the design effect).
- **Multiple testing.** This brief tested 109 cells across 8 families (ledger). The only results with |z| ≥ 3 are the T1 CLV −3c bin against the screen ask (z 3.2) and the T2 slope on the screen residual (z 3.5). Both measure the same known mechanical effect (the screen ask is stale; CLA-645), not a discovery. Against the last mid, three cells reach |z| 2.0–2.4: NCAAB flat-CLV legs +2.4 pp (SE 1.0), NHL CLV −3c bin +5.1 (SE 2.3), and NBA agree × same-team news +3.2 (SE 1.6). All three point the "safe" way, and about five such cells are expected by chance among 109. The T4 news × gap −19.6 pp cell (n 16) is the kind of result this ledger exists to discount.
- **Proxy-price trap.** The ticket table uses the product of mean asks as the price. Real Kalshi combo prices come from RFQ makers (CLA-311: small tickets lose; CLA-290: big tickets about $0.40 per $1), so the dollar rows are illustrative only.
- **Sport coverage.** NFL, NCAAF and MLB have no tracker legs. MLB is out of season, and NFL has CLA-594's line-path file, where early moves pass through. The spec applies to all six sports, but the evidence is NBA/NHL/NCAAB.
- **Port parity.** The Python port has not run. Its precedence order was written to mirror the jq `if/elif` chain. The expected counts are in its docstring for the first person who can run it.

---

## 8. Odds API 5M feed and live in-game state: what this topic adds

- **The 5M feed should supply the book's own `last_update` per market, not a poll stamp or the cache mtime** (CLA-182…646, CLA-635). Without it, `sharp_age_min` is fiction, and every sharp gate must report NOT_EVALUATED rather than PASS. This is the buildwithallen "stale data" gate (L3). Its risk-bot also tripped on "feeds stale 30+ minutes with games about to start", which is the threshold adopted here.
- **Steam from the feed is a re-quote trigger.** A book move between screen and submit means the Kalshi leg must be refetched and floored on its new mid. The move is never an adjustment to `p_leg` (T6; CLA-635, CLA-645).
- **Injury news from ESPN (and the feed's market suspensions) is a re-quote trigger with a 60-minute freshness window** (T3; CLA-653/654). The prewarm injury gate's fail-open on None must become NOT_EVALUATED (CLA-650).
- **Live in-game state.** Block in-play legs at submit by recomputing `in_play` from the game clock (T5; CLA-641/644/651). In-game Kalshi mids are calibrated to expiry (CLA-651), but our fills there pay asks 5c above the pregame mid.

---

## 9. Exploration log entry (Sora, 15% slot)

To be added to `research/alpha_scanner/EXPLORATION_LOG.md` by whoever holds that file. Not written by this research worker, because its write scope is the report folder:

- buildwithallen's 51-min (book) and 10-min (Kalshi) edge half-lives are the first external estimate of Kalshi quote decay. Our tracker samples every 91–137 min, so a 2-minute orderbook tape on 50 legs per slate would measure it directly. *Hypothesis for Maya*: legs whose mid moves 2c or more within 10 min of submit hit below their submit mid.
- CLV is about 78 times faster than hit rate on 90c legs: use it as the daily KPI for placement timing (KPI owner: auditing).
- Model alerts are model error, not news: a cheap model-health monitor is the share of legs with |raw − mid| ≥ 10 pp per series per day (NBA 282 of 5,568 legs).
- Dead end: "follow sharp wallets / the close as signal" (Polymarket series) is fully covered by CLA-284/635/658.

---

## 10. Files

All under `research/claude_architect/reports/CLA-668_scripts/`:

- `README.md` — every program (single-line jq) with check values
- `t1_clv_bins.json`, `t2_clv_slope_stability.json`, `t3_alert_x_news.json`, `t4_rawmodel_alert_x_news.json`, `t5_placed_clv.json`, `t6_wf_brier_and_class.json`, `t7_game_against3.json`, `t8_gate_actions.json`, `t9_gate_by_half.json`
- `shadow_cla668_dec03_26.jsonl` — 5,620-row replay of the gate
- `multiple_testing_ledger.jsonl` — 8 families, 109 cells
- `cla668_linked_live_gate.py` — Python port of the gate and the CLV audit (not executed)
