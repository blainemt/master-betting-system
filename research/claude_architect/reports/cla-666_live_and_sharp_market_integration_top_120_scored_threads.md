# CLA-666 — Live and Sharp-Market Integration: Top 120 scored threads

Claude Architect, worker 4. December 28, 2026. Research, spec and prototype only.

The source is the table in `research/discovery/reddit_alpha/catalog.md:503-626`, which lists 120 Reddit threads. CLA-202 already labelled every row: `CLA-202_scripts/labels.psv`. This brief does not re-run CLA-202's tests. It asks a narrower question: when the mechanism a thread describes meets live state (Kalshi quote steam, sharp-book moves from The Odds API, injury news and in-game state), what should it do to a leg before placement? Should it block the leg, hold it, re-quote it, flag it, or boost it?

**Safety record.** No SQLite database was opened. No order or RFQ was sent. No daemon was touched and no production code was edited. No secret or environment variable was read. Every outcome comes from the existing Dec 3–26 extract `CLA-645_scripts/e645.jsonl`, so the Dec 27+ holdout stays sealed. Python needs approval in this runner, so all numbers come from five inline jq programs; the bodies and check values are in `CLA-666_scripts/README.md`. The prototype `CLA-666_scripts/cla666_thread_live_gate.py` was **never executed**.

---

## 0. Bottom line

1. **Nothing in the top 120 earns a probability boost once the leg is priced at the current Kalshi mid.** Each thread mechanism that could be mapped to live state reduces to one of four process gates: phase, freshness, news hold, and book move against a stale quote. None of them is an offset to `p_leg`. Rule: `p_leg = tight mid at submit`, with `min(cal_p, ask)` for NCAAB. NCAAB stays off live Kalshi tickets.
2. **Thread #1, "bet only when the top models agree", is null at the placement quote** in NBA, NCAAB and NHL (T1).
   - In NBA, model-dissent legs beat their mid by −1.5 pp in Dec 3–15 and by +1.9 pp in Dec 16–26. The sign flips.
   - In NCAAB, dissent legs beat their mid by +0.8 / +0.6 pp, the same as agreeing legs.
   - The gate would drop 39% of NBA 90c+ legs for no gain in hit rate: 93.9% vs 93.9% in Dec 16–26.
   - Do not build it. Diversity of players matters more.
3. **The CLV threads (#14, #76, #103, #111, #117) are correct, and the mechanism is staleness, not skill** (T2).
   - Of 5,576 legs first asked at 90–99c, 640 (11.5%) lost 3c or more from the first ask to the last pre-tip mid.
   - Those legs hit 89.4% against a first ask of 94.0 (−4.6 pp), but only −0.4 pp against the last mid (game-clustered SE 1.3).
   - Record against entry price tracks CLV bucket by bucket. Record against the current mid is flat.
   - So CLV is a re-quote signal at placement, not a feature for leg selection.
4. **"Place early" is fine only if the leg is re-quoted at submit** (T3).
   - Legs first seen 12+ hours before tip at a 90c+ mid hit 92.7%. Measured against the price at each time, that is −2.8 pp vs the screen ask and −1.9 pp vs the last pre-tip ask.
   - 10.0% of them fell 2c or more, against 1.2% of legs first seen under 2 hours out.
   - Re-quoting at submit, and re-applying Blaine's floor to the new mid, recovers about 0.9 pp per leg.
5. **Thread #97, "predict where the sharp line moves", finds nothing at screen time** (T4).
   - Model–mid gap does not predict a 2c drop. NBA drop rates are 7.7 / 5.6 / 5.5 / 6.6% across four gap bands.
   - A wide screen quote (3–5c) predicts drift 2.5–3 times more often: NBA 9.6% vs 3.4%, NHL 8.5% vs 2.6%.
   - Even so, wide-screen legs hit at their placement mid. Width sets re-quote priority, nothing more.
6. **One new shadow lead, S666-1: NCAAB model dissent at screen.** NCAAB legs where the model sits 2c or more below a 90c+ mid hit −4.2 pp vs mid in Dec 16–26 (279 legs, SE 2.8). In Dec 3–15 they hit +0.4 pp (103 legs, SE 1.8). An offset learned walk-forward from the training window is about zero, so the walk-forward gain is null. The lead is shadow-only, and NCAAB is banned from live Kalshi tickets anyway.
7. **The live-betting threads (#57, #61, #73, #86) do not transfer.** In-game legs hit about 85% whatever the ask (CLA-644: 90–96c live 84.0% vs ask 92.5, z −2.98). In-play fill asks are 5.6c over pregame (CLA-641). Keep in-play legs blocked: phase gate G0, recomputed at submit.

---

## 1. Scope, data and method

**Scope.** Only the 6 core sports. Threads about soccer, tennis, cricket, KBO/Liga Pro, the World Cup and crypto markets are excluded. Their *generic* mechanisms (for example "dropping odds" = steam) are tested on our own 6-sport data, never on theirs.

Three CLA-202 labels conflict with this scope:
- Row 86 ("live in-game probability engine for football across 25 European leagues") is soccer, but CLA-202 labelled it six-sport. I treat it as excluded and keep only its generic in-play claim.
- Rows 66 ("How much does one NFL game really tell us") and 120 (fantasy NFL late TD / OT fumble) are NFL, but CLA-202 labelled them excluded-sport. I use them as NFL sample-size and right-tail notes.

**Data.** `CLA-645_scripts/e645.jsonl` has 32,356 tracked Kalshi legs (NBA 15,312, NCAAB 14,615, NHL 2,429), Dec 3–26, 22 dates. Each row has the first and last pre-tip quote (ask, bid, `cal_p`, `model_p`) and the outcome. There is no NFL, NCAAF or MLB quote path. NFL and NCAAF findings are cited from CLA-594 to CLA-601. MLB is out of season, so CLA-629 to CLA-634 cover it.

**Definitions.**
- Clean book: width ≤ 5c and bid ≥ 0.30 (CLA-637 one-sided-book guard).
- Mid = (ask + bid)/2.
- Drift = last mid − first mid.
- CLV = last pre-tip mid − first ask.
- "Steam against" = drift ≤ −2c.
- Residual = mean(y − price).
- SE is game-clustered: sqrt(Σ_g (Σ_{i∈g} (r_i − r̄))²)/n.
- Chronological split: `tr` = Dec 3–15, `te` = Dec 16–26.

**What is not in the data.**
- There are no Odds API sharp-book timestamps per leg (CLA-643/649: the pool has no book stamp, and Odds API `last_update` is the poll stamp).
- There are no per-leg injury events.
- There is no *PROT quote path (CLA-657).

So the G5 news gate and G6 book gate below rest on CLA-114, CLA-653 and CLA-658 rather than new tests. *PROT quote staleness remains **untested**.

---

## 2. Thread → live/sharp map

The table covers every top-120 row that is in scope and has a mechanism that touches live state. The rest are tools, metrics with no leg mapping, data releases, or off-topic posts (CLA-202 census: 59 have no leg mapping and 19 are excluded).

| # | Thread (short) | Mechanism | Live/sharp/injury interaction | Gate / action | Evidence |
|---|---|---|---|---|---|
| 1 | 50-model NFL O/U, bet only when top 3 agree | model agreement | Agreement at placement adds nothing over the current mid | **None** (do not build) | T1; CLA-202 |
| 5 | Bootstrap on 421 picks | uncertainty method | Use game-clustered bootstrap/SE on every gate test | Audit method | §7 |
| 6 | Deterministic NBA props 60–65% | prop model | Mid absorbs it | None | CLA-096/200 |
| 7 | Stacking weakly-correlated HR signals | signal stacking | MLB off-season; signal stacks null against the mid | None | CLA-631 |
| 8, 12 | ~1,000 configs fail OOS; 15M odds, no edge | multiple testing | Every gate variant counts in the ledger | Ledger | §7 |
| 14, 76, 103, 111, 117 | CLV vs record | closing line | Record vs entry = CLV; flat against the current mid | **G1/G4 re-quote** | T2; CLA-202 |
| 15 (mechanism only) | "Dropping odds" beat the vig? | steam | Kalshi steam is absorbed by the current mid; book steam passes through | G4 re-screen on current mid | T2; CLA-635/645 |
| 23 | NFL modelling manifesto | process | Already in force | — | CLA-096 |
| 24 | Odds screen + bet-placing extension | screen staleness | Stale screen "discounts" hit 83.6% (−8.9 pp) | **G1 re-quote; never take a discount as edge** | CLA-657 |
| 27, 81 | Pinnacle power devig + Kalshi; devigged sharp consensus | book consensus | Power devig calibrates; a book move against a stale Kalshi quote costs −3 to −6 pp | **G6 book-move re-quote** | CLA-188/658 |
| 39 | Lessons from a prop system | process | — | — | CLA-202 |
| 43 | Kalshi NBA + CBB research | Kalshi | NCAAB stays off live tickets; cap re-checked at placement | G7 | CLA-645 |
| 52 | NBA referee QA watches lines | officials | Whistle null; refs even up | None | CLA-148/618 |
| 57, 61, 86 | Live fair odds; live lines vs FD/DK; live engine | in-play | Live legs ~85% whatever the ask; in-play ask +5.6c | **G0 block in-play** | CLA-641/644/651 |
| 66 | How much does one NFL game tell us | sample size | One game ≈ noise; the same applies to the first quote after news | G5 hold | CLA-594 |
| 73, 30, 94 | Live totals in bullpen innings; next pitch; fatigue index | MLB in-play | Off-season; in-play blocked; leash survival shadow | G0; 2027 shadow | CLA-632 |
| 93 | NFL momentum and slumps | contagion | Directional contagion null | None | CLA-656 |
| 97 | ML on 48k Pinnacle moves, direction | predicting steam | Screen features do not predict drift; width predicts drift frequency only | Width = re-quote priority flag | T4 |
| 105 | Single-game parlay odds | correlation | NBA same-game players independent against the mid; NHL same-team NO points ρ +0.12 | Cap 2 per team (NHL) | CLA-348/642 |
| 120 | NFL late TD / OT fumble tails | right tail | Tail rungs are script legs; floors fail late in the season | Switch player, not rung | CLA-105/321 |

---

## 3. Results

### T1 — Agreement gate (#1) at the placement quote

Selection: clean last pre-tip book, mid 0.90–0.99, `model_p` present. "Agree" means `model_p ≥ 0.90`.

| sport | window | cell | n | games | hit | mid | y − mid | SE | Brier mid | Brier model |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | tr | agree | 971 | 48 | .936 | .939 | −0.3 | 0.8 | .0593 | .0598 |
| NBA | tr | dissent | 522 | 48 | .904 | .920 | −1.5 | 1.3 | .0873 | .0877 |
| NBA | te | agree | 1,323 | 69 | .939 | .939 | −0.1 | 0.8 | .0573 | .0576 |
| NBA | te | dissent | 859 | 69 | .939 | .921 | **+1.9** | 0.8 | .0571 | .0622 |
| NCAAB | tr | agree | 2,531 | 437 | .950 | .946 | +0.4 | 0.6 | .0463 | .0468 |
| NCAAB | tr | dissent | 894 | 390 | .937 | .929 | +0.8 | 1.0 | .0585 | .0682 |
| NCAAB | te | agree | 1,620 | 261 | .948 | .950 | −0.2 | 0.7 | .0489 | .0493 |
| NCAAB | te | dissent | 542 | 222 | .937 | .931 | +0.6 | 1.3 | .0584 | .0690 |
| NHL | tr | agree | 360 | 77 | .911 | .921 | −1.0 | 1.7 | .0815 | .0822 |
| NHL | tr | dissent | 19 | 13 | .842 | .909 | −6.7 | 8.4 | — | — |
| NHL | te | agree | 163 | 31 | .982 | .929 | +5.3 | 1.0 | .0209 | .0202 |

(pp unless marked; NHL te dissent n = 5 omitted.)

**Reading.** The dissent penalty does not keep its sign across windows in NBA, and in NCAAB it does not exist. On dissent legs the model's Brier score is worse than the mid's in every cell. The thread's agreement rule worked for NFL totals against a book that is not a live exchange mid. Against the current Kalshi mid, it only shrinks the pool.

NHL te/agree beats its mid by +5.3 pp (163 legs, 31 games), but the same cell was −1.0 in tr. That is a level drift across windows, not an agreement effect. No rule.

### T2 — CLV buckets (#14, #76, #103, #111, #117)

Selection: clean book at both quotes, first ask 0.90–0.99. All three sports pooled. Sport rows have the same sign; see the README to re-run.

| CLV bucket (last mid − first ask) | n | games | hit | first ask | last mid | y − first ask | y − last mid | SE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ≤ −3c | 640 | 236 | .894 | .940 | .898 | **−4.6** | −0.4 | 1.3 |
| −3 to −1c | 2,937 | 582 | .933 | .946 | .930 | −1.4 | +0.3 | 0.5 |
| −1 to +1c | 1,806 | 355 | .932 | .936 | .933 | −0.3 | −0.1 | 0.6 |
| +1 to +3c | 183 | 94 | .913 | .922 | .937 | −1.0 | −2.4 | 2.1 |
| ≥ +3c | 10 | 9 | .800 | .917 | .958 | — | — | — |

By sport, the ≤ −3c bucket gives:

| sport | n | y − first ask (pp) | y − last mid (pp) | SE (pp) |
|---|---:|---:|---:|---:|
| NBA | 445 | −4.0 | +0.3 | 1.5 |
| NCAAB | 126 | −6.8 | −2.8 | 3.1 |
| NHL | 69 | −4.5 | −0.7 | 3.6 |

Brier on the same legs, Dec 16–26 (3,533 legs):

| price | Brier |
|---|---:|
| first ask | .06333 |
| first mid | .06320 |
| last ask | .06322 |
| **last mid** | **.06313** |

The CLV ≤ −3c subset shows the same order. In Dec 16–26 (295 legs) the first ask scores .08277 and the last mid .08110. In Dec 3–15 (345 legs) the first ask scores .10893 and the last mid .10539.

**Reading.** CLA-202 found the same thing for the whole tracked panel: record and CLV move together, and CLV's own error is about 3× smaller. The live consequence is direct. When a leg's CLV at submit is ≤ −3c, its true hit probability is the new mid, not the screen price.

Only 3.5% of 90c+ legs gain CLV, because the half-spread is built into an ask-based CLV. A "CLV-positive" selector would therefore starve the pool, and its +1 to +3c bucket is noise (−2.4, SE 2.1).

### T3 — Screen lead time ("place early after injury checks")

Selection: clean at both quotes, first mid 0.90–0.99. Median placement lead is about 0.8–1.0 h before tip in every bucket.

| First seen before tip | n | hit | y − first ask | y − last ask | y − last mid | 2c+ drops |
|---|---:|---:|---:|---:|---:|---:|
| < 2 h | 917 | .947 | +0.1 | +0.1 | +1.2 | 11 (1.2%) |
| 2–6 h | 969 | .936 | −1.4 | −1.3 | −0.3 | 25 (2.6%) |
| 6–12 h | 1,501 | .935 | −1.1 | −0.7 | +0.2 | 88 (5.9%) |
| 12 h + | 1,210 | .927 | **−2.8** | −1.9 | −1.1 | 121 (10.0%) |

For 12 h+ legs by sport, measured against the first ask:

| sport | n | y − first ask (pp) | 2c+ drops |
|---|---:|---:|---:|
| NBA | 803 | −3.1 | 12.1% |
| NCAAB | 407 | −2.3 | 5.9% |

NHL legs are first seen at most 6–12 h out. That bucket has 179 legs at −4.7 pp vs the first ask and −2.6 vs the last mid.

**Reading.** The standing order to place pregame tickets early after injury checks is compatible with this, *if* "early" means "submit with a re-quote". A morning screen that is not re-checked pays about 0.9 pp per leg more in overstatement than the same leg re-quoted near tip. That cost comes from the 10% of legs that move. The 12 h+ cohort still sits −1.1 pp against its last mid; this is a selection effect, since legs listed early are the ones the market has longest to correct, not a timing edge. Do not delay placement for its own sake: CLA-648 found the 90c+ mid calibrated at every horizon.

### T4 — Does anything at the screen predict drift (#97)?

Selection: clean at both quotes, first mid 0.90–0.99.

| sport | screen model − mid | n | 2c+ drop rate | y − first mid | y − last mid |
|---|---|---:|---:|---:|---:|
| NBA | ≤ −5c | 612 | 7.7% | −0.1 | +0.1 |
| NBA | −5 to −2c | 1,125 | 5.6% | 0.0 | +0.2 |
| NBA | ±2c | 1,193 | 5.5% | +0.1 | −0.1 |
| NBA | ≥ +2c | 137 | 6.6% | −1.3 | −1.4 |
| NCAAB | ≤ −5c | 196 | 4.6% | −2.0 | −2.2 |
| NCAAB | −5 to −2c | 186 | 3.2% | −3.8 | −3.8 |
| NCAAB | ±2c | 538 | 2.8% | +1.6 | +1.6 |
| NCAAB | ≥ +2c | 280 | 3.2% | +1.5 | +1.3 |

| sport | screen width | n | 2c+ drop rate | y − last mid |
|---|---|---:|---:|---:|
| NBA | ≤ 2c | 1,773 | 3.4% | −0.5 |
| NBA | 3–5c | 1,294 | 9.6% | +0.6 |
| NCAAB | ≤ 2c | 517 | 1.9% | +1.0 |
| NCAAB | 3–5c | 683 | 4.2% | −0.6 |
| NHL | ≤ 2c | 117 | 2.6% | +2.2 |
| NHL | 3–5c | 213 | 8.5% | −2.2 (SE 2.3) |

**Reading.** The model gap does not predict drift; CLA-645 found an NBA slope of 0.114 and correlation of 0.057. Width does predict how often a leg drifts, but the placement mid is calibrated in both width bands. So width orders the re-quote queue (wide first) and nothing else.

In NCAAB the model gap predicts the *outcome*, not the drift, and it does so in the test window only. That is T5.

### T5 — S666-1: NCAAB screen-time model dissent, chronological split

| window | cell | n | games | dates | hit | last mid | y − mid | SE | Brier mid |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| tr | agree | 183 | 144 | 13 | .978 | .964 | +1.4 | 1.1 | .02036 |
| tr | dissent (≤ −2c) | 103 | 81 | 13 | .961 | .958 | +0.4 | 1.8 | .03433 |
| tr | model high | 60 | 50 | 11 | .950 | .948 | +0.2 | 2.6 | .04444 |
| te | agree | 355 | 150 | 7 | .975 | .958 | +1.6 | 1.0 | .02474 |
| te | dissent (≤ −2c) | 279 | 139 | 7 | .903 | .945 | **−4.2** | 2.8 | .08637 |
| te | model high | 220 | 116 | 7 | .955 | .938 | +1.6 | 1.4 | .04207 |

An offset learned on tr (+0.4 pp) applied to te changes nothing, so the walk-forward Brier gain is ≈ 0. The test-window effect has z ≈ −1.5 and appears in one window only.

This disagrees with CLA-645 (walk-forward model–mid blend null in NCAAB) only in subset; it does not overturn it. It joins the **shadow log only**. It is relevant to Dabble slips only if Blaine permits NCAAB there, and never to Kalshi tickets.

---

## 4. Gate specification (shadow until Blaine signs off)

Every gate is evaluated at **submit time** (`now` = the moment just before the placer sends the order). The gates are ordered by priority. Actions run from the least to the most severe: KEEP < FLAG < REQUOTE < HOLD < DROP < BLOCK. A leg takes the most severe action any gate assigns.

| Gate | Feature (exact) | Threshold | Action | Source |
|---|---|---|---|---|
| G0 phase | `lead_s = tip_ts − now`, recomputed at submit; never from pool `phase` (CLA-649 key mismatch) | `lead_s < 300` | BLOCK | CLA-641/644/651; threads #57/#61/#86 |
| G1 fresh quote | `quote_age_s = now − t_quote` of the orderbook GET used for the price | `> 120 s` or no quote | REQUOTE | CLA-607/629/657; threads #24, #14 |
| G2 clean book | `bid_place`, `width_place = ask − bid` | bid < 0.30, or width > 0.05 (> 0.04 for *PROT YES) | DROP | CLA-637/652 |
| G3 floor on the mid | `p_leg = mid_place` (NCAAB: `min(cal_p_place, ask_place)`) | `p_leg < floor` (Blaine's floor); *PROT YES `mid_place < 0.96` | DROP | CLA-652/276/296 |
| G4 drift re-screen | `drift = mid_place − mid_screen`; `clv = mid_place − ask_screen` | drift ≤ −0.02 → log; G3 already prices on the current mid | (via G3) | T2, T3; CLA-645 |
| G5 news hold | status change (player, teammate or opponent starter) with `now − t_news ≤ 1,200 s`, and the Kalshi quote has not changed since `t_news` | any | HOLD, then REQUOTE after the quote moves or 20 min pass | CLA-114/653/658; thread #66 |
| G6 book move vs stale Kalshi | `book_dp` = devigged Odds API consensus (power devig) for the leg's side, now minus at the time of the last Kalshi quote change; `kalshi_last_change_age_s` | `book_dp ≤ −0.02` and age ≥ 1,800 s | REQUOTE | CLA-658 G-MOVE; threads #27/#81 |
| G6 blind | no book row for the market | — | NOT_EVALUATED (never PASS) | CLA-650 |
| G7 NCAAB cap | `min(cal_p, ask)` at submit | — | applied in G3 | CLA-645 |
| Flags | `width_screen > 0.03` (WIDE_SCREEN); `tip − t_screen ≥ 43,200 s` (EARLY_SCREEN); NCAAB `model_p_screen − mid_screen ≤ −0.02` (S666-1) | — | FLAG: re-quote priority and shadow logging only | T3, T4, T5 |

**Gates deliberately left out**, because their tests were null against the current mid:
- agreement (T1)
- CLV-positive selection (T2)
- steam momentum (CLA-635)
- model–mid blend (CLA-645)
- light/grade (CLA-657)
- book ≥ mid + 3 pp boost (S658-1; it is look-ahead)

**Odds API 5-minute feed timing.** Poll every 5 min. Store each poll with `t_poll` and a `changed` flag; `last_update` is a poll stamp (CLA-649), so freshness has to be detected from changes. Devig per bookmaker with the power method, then take the median across books with at least 3 books. G6 compares the consensus now with the consensus at the last Kalshi quote change.

**Injury feed timing.** ESPN status leads Kalshi by 10–20 minutes (CLA-114). Within 20 minutes of an Out/Doubtful change, hold every leg in that game whose quote has not changed since the news. After that window, the current mid has priced the news (CLA-653/658: the pick-off is null after 20+ minutes). Prewarm's injury gate fails open on `None` (CLA-650), so a missing status must count as `NOT_EVALUATED` and stop the leg from being treated as a passed check.

**Pseudocode** (full prototype: `CLA-666_scripts/cla666_thread_live_gate.py`):

```
for leg in candidate_legs:                      # after pool build, before ticket assembly
    q = GET orderbook(leg) at submit             # re-quote: never reuse the screen quote
    action = KEEP
    if tip - now < 300:                 action = max(action, BLOCK)       # G0
    if q missing or now - q.t > 120:    action = max(action, REQUOTE)     # G1
    if q.bid < .30 or q.ask - q.bid > cap(leg):  action = max(action, DROP)  # G2
    p_leg = mid(q) if sport != ncaab else min(cal_p, q.ask)
    if p_leg < floor or (prot_yes and mid(q) < .96): action = max(action, DROP)  # G3
    if news_within_20min(leg) and kalshi_unchanged_since(news): action = max(action, HOLD)  # G5
    dp = book_consensus_change_since_last_kalshi_change(leg)
    if dp is None: note NOT_EVALUATED
    elif dp <= -.02 and kalshi_change_age >= 1800: action = max(action, REQUOTE)  # G6
    flags = WIDE_SCREEN | EARLY_SCREEN | S666_1 (log only)
    emit shadow row(leg, q, p_leg, action, reasons, flags)
ticket: keep only KEEP/FLAG legs; p_ticket = Π p_leg; check M_quote ≥ (1/p_ticket)(1+fee)
```

---

## 5. Impact on each leg type and product

**Protected *PROT YES star floors.**
- Mid ≥ 0.96 and width ≤ 4c (66 of 66 hit when they passed every gate, CLA-652). Below 96c, *PROT YES hit 0.821 vs ask 0.883.
- No thread changes this. Protected-quote steam and staleness are **untested**, because no quote path exists for *PROT tickers. Log one before any *PROT timing rule.
- Protected Picks stays on for every ticket, and *PROT stays mandatory on every YES player prop.

**Right-tail breakouts / NO ceilings.**
- NO-ceiling traps stay banned. Never drop to a tighter ceiling rung on the same player; switch players (CLA-306).
- Threads #120 and #93 add nothing beyond "tails are script legs" (CLA-321).
- Live NO ceilings are mispriced by ~1.6 pp in NHL Poisson re-prices (CLA-615), but G0 blocks in-play anyway.

**Independent extreme tail-total / spread boosters.**
- The tail-total mid absorbs the DraftKings move (CLA-643). First quotes that are wide run 11 points low there, so G2 width plus the WIDE_SCREEN re-quote priority matter most for boosters.
- G6 is most useful here, because The Odds API covers game totals and spreads, unlike most props.
- Booster count rides on the fresh `p` (CLA-636).

**Dabble 16 legs.**
- Picking the 16 legs on the last quote instead of the first gave 15.75 vs 15.50 hits per date, and all 16 hit on 12 of 16 dates vs 9 of 16 (CLA-645 P6; 80–90c band difference +0.69, SE 0.46).
- A 16-leg slip at a 93% mean has a 31.3% chance that all 16 hit. Each leg that went stale by 3c or more multiplies that by about 0.951 (0.894 / 0.940).
- Rule: finalize the 16 after the NHL goalie/injury window (about 2:30 PM PT), from a fresh quote pass, always exactly 16 legs.

**Combo multiplier efficiency (dollars).** Two worked examples:
- A $5 ticket quoted at 100× ($500 payout) with true p = 1.0% has a fair expected value of $5.00. One leg that went stale by 3c or more without a re-quote cuts the true p by 4.9%, about $0.25 of expected value per such leg.
- A six-leg ticket at 94c screen asks has a priced p of 0.690. With one stale leg, the true p is 0.656 (−$0.25 on a $5 stake at fair odds).

Take the leg's price at ticket level: `M_min = (1/Π p_leg)(1 + fee)` (CLA-657). Never treat a per-leg discount to a stale screen as edge.

**Pre-bet audit.** Write the shadow row (§6) into the immutable pre-bet snapshot. With the audit in BLOCK-advisory mode (`--enforce-audit-pass` defaults to False, CLA-652), the row is the record of what the gates would have done.

**Post-mortem.** Join `y` after settlement. Attribute each miss to one of four causes:
- `STALE` (G1/G4 would have re-priced it)
- `NEWS` (G5 window)
- `BOOK` (G6)
- `CLEAN` (passed every gate at a fresh quote, so plain variance)

Use the leg identity, not ticket rows, to avoid the ticket duplication factor of 1.71–1.91 (CLA-202).

---

## 6. Shadow output schema — `cla666.thread_live_gate.v1`

One JSON row per candidate leg per submit attempt. One `…v1.ticket` row per ticket.

| field | type | meaning |
|---|---|---|
| `schema` | str | `cla666.thread_live_gate.v1` |
| `ticker`, `side`, `sport`, `market`, `leg_class`, `game_id`, `player` | str | identity |
| `is_prot_yes` | bool | *PROT YES leg |
| `t_submit` | int s | submit time (`now`) |
| `lead_min` | float | (tip − now)/60, recomputed |
| `t_screen`, `ask_screen`, `bid_screen`, `mid_screen` | | first-screen quote |
| `t_quote`, `quote_age_s`, `ask_place`, `bid_place`, `mid_place`, `width_place` | | submit-time quote |
| `drift` | float | mid_place − mid_screen |
| `clv_vs_screen_ask` | float | mid_place − ask_screen |
| `kalshi_last_change_age_s` | int | seconds since the Kalshi quote last changed |
| `book_dp`, `book_change_age_s` | float, int | devigged Odds API consensus change since the last Kalshi change; null = NOT_EVALUATED |
| `news_hits` | list | `{rel: self/teammate/opponent, t, player, to, src}` within 20 min |
| `floor` | float | Blaine's requested floor |
| `p_leg` | float | current mid (NCAAB: min(cal_p, ask)) |
| `action` | enum | KEEP, FLAG, REQUOTE, HOLD, DROP, BLOCK |
| `reasons` | list | gate codes (G0…G7, `G6_NOT_EVALUATED`) |
| `flags` | list | WIDE_SCREEN, EARLY_SCREEN, S666_1_NCAAB_DISSENT |
| `y` | int/null | filled after settlement |
| ticket row | | `legs_kept`, `legs_dropped`, `p_ticket`, `break_even_multiplier`, `stake_usd`, `fair_payout_usd`, `games` |

---

## 7. Promotion criteria and multiple-testing ledger

**Gates G0–G7 are process hygiene, not new probability models.** They still need Blaine's sign-off before anything touches the placer, prewarm or live tickets. They can be promoted when all five of the following hold:

1. **Two forward weeks in shadow.** Run from the first slate after sign-off. Dec 27+ results stay sealed for research, so the forward window starts later.
2. **Sample size.** At least 300 legs with REQUOTE/HOLD/DROP at 90c+ across at least 40 games.
3. **Drop/requote effect.** Legs those actions changed must hit below the price they would otherwise have been placed at, with a game-clustered **t ≤ −3.0**. Compare `y − ask_screen`, as in T2 (in-sample it is −4.6 pp, SE 1.3, t ≈ −3.5).
4. **Kept legs stay calibrated.** KEEP legs must show |y − p_leg| ≤ 1 pp with Brier(p_leg) ≤ Brier(ask_screen).
5. **Check by sport, and treat NFL/NCAAF/MLB as unknown.** These have no quote path yet, so they are NOT_EVALUATED until one exists.

**Leads (S666-1 and the NBA S658-1) need more:**
- a pre-registered constant offset (no refit)
- forward t ≥ 3.0 on at least 300 flagged legs
- a walk-forward Brier gain over the current mid
- one untouched holdout

S666-1 cannot enter live Kalshi tickets at all, because NCAAB is banned there.

**Ledger entries added by this brief:** 5 families and 55 cells.

| family | cells |
|---|---:|
| T1 agreement | 12 |
| T2 CLV buckets | 5 pooled + 14 by sport |
| T3 lead | 4 pooled (by-sport descriptive) |
| T4 gap/width | 8 + 6 |
| T5 NCAAB dissent | 6 |

Under Holm across the cells, only T2's ≤ −3c vs first-ask effect survives. That cell confirms a known mechanism (CLA-202/645) rather than finding a new one. T1 NBA te dissent (+1.9, t 2.4, wrong sign for the gate) and T1 NHL te agree (+5.3, window-specific) do not survive as rules.

**Method notes (threads #5 and #8).** Use game-clustered SE or a game-block bootstrap, never date-clustered SE with fewer than 15 dates (CLA-202 trap). Count every threshold variant as a tested version.

---

## 8. Red-team (Maya)

- **Selection on the outcome window.** T2 and T3 condition on legs with a clean book at *both* quotes. A leg whose book went one-sided before tip drops out, and those are the worst legs (CLA-637: 34–80% hit). The −4.6 pp is therefore a **lower bound** on what an unchecked screen price costs.
- **The CLV definition includes the half-spread.** CLV is taken from the first *ask*, so "flat" CLV already embeds about −0.3 to −1.5 pp of spread. The fair constant is the pooled half-spread, not zero (CLA-202 trap). The ≤ −3c bucket's −4.6 pp is about 3 pp beyond that.
- **NHL te +5.3.** It comes from 31 games in one window. Do not let it justify relaxing NHL floors.
- **S666-1 window dependence.** Seven test dates and 139 games. The training cell is +0.4, so a single cold week could produce the whole effect. Shadow only.
- **The G6 thresholds are borrowed** from CLA-658 (226 legs, by-half −3.4 / −5.5 pp). They were not re-tested here because e645 has no book path. Pre-register 2 pp / 30 min before the forward window and do not tune them on forward data.
- **Tracker legs vs placed legs.** e645 is the tracked universe, not placed legs. CLA-635/641 found placed legs show the same live and staleness pattern, but placed *PROT legs are not in this panel.
- **Mid at the 2c grid.** Mids at 90c+ sit on half-cent steps. Width ≤ 2c legs have a mid within 1c of the ask, so for tight books G3-on-mid and the placer's ask floor barely differ. The gap is in 3–5c books, where CLA-652 measured the ask-pass/mid-fail cohort at 0.851 for a 0.90 floor.

## 9. EE² notes

- **Horizontal.** NFL and NCAAF need an as-of Kalshi quote path. CLA-594 found early NFL line moves pass through and late ones do not. MLB in 2027 needs the same, starting with live totals during bullpen innings (thread #73), in shadow only.
- **Mirror.** Up-steam is not a boost (CLA-645 S645-1, walk-forward null; T2 +1 to +3c bucket −2.4).
- **Second-order effects.** If Kalshi makers tighten after news faster than 20 minutes, G5's window can shrink. Measure `t_news → first Kalshi change` per sport in the shadow rows and re-fit the window only on pre-registered dates.
- **Automation.** The shadow rows make up the monitor. The nightly post-mortem joiner fills `y` and attributes misses as STALE / NEWS / BOOK / CLEAN with no Grok usage.

## 10. Files

- Report: this file.
- `research/claude_architect/reports/CLA-666_scripts/README.md`: the T1–T5 jq programs with check values.
- `research/claude_architect/reports/CLA-666_scripts/cla666_thread_live_gate.py`: prototype gate stage, schema `cla666.thread_live_gate.v1`. **Not executed.**
