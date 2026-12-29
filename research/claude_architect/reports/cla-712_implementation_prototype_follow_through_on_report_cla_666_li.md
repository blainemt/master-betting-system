# CLA-712 — Implementation prototype, pass 2 on CLA-666 (Live and Sharp-Market Integration: Top 120 scored threads)

Claude Architect, worker 7. December 28, 2026, 07:59–08:45 PT. Research, spec and prototype only.

**Safety record.** No SQLite database was opened. No order, RFQ or quote request was sent. No daemon was touched and no production code was edited. No secret or environment variable was read. Every outcome comes from the Dec 3–26 extract `CLA-645_scripts/e645.jsonl`, so the Dec 27+ holdout stays sealed. `python3` needs approval in this runner, so **every number here comes from inline jq programs that were executed**. Their bodies are in `CLA-712_scripts/README.md` and `CLA-712_scripts/programs/`. The Python port `CLA-712_scripts/cla712_thread_live_gate_v2.py` and its tests were written against the jq outputs and **were not executed**.

---

## 0. Bottom line

1. **The CLA-666 headline numbers reproduce.** Its README was never saved; the `CLA-666_scripts/` folder holds only the unexecuted `.py`. I rebuilt T2 and T5 from e645.
   - T2, CLV ≤ −3c: 676 legs, hit 0.895, −4.48 pp vs first ask, −0.39 pp vs last mid (SE 1.28). CLA-666 reported 640 legs, −4.6 and −0.4.
   - The 36-leg gap is the exact −3c boundary. A raw `<= -0.03` on float mids misses some of those legs; a float-safe edge keeps them. The conclusion is the same either way.
   - T5 NCAAB test-window dissent: 279 legs, −4.17 pp (SE 2.75). That is an exact match.
2. **S666-1 (NCAAB screen-time model dissent) is retired.**
   - Weighted per game instead of per leg, the test-window cell falls from −4.2 pp to **−1.7 pp (SE 2.0, 139 games)**.
   - 26 of its 27 misses fall on three dates: Dec 16, 21 and 22.
   - Totals carry it: 103 legs at −8.7 pp. Without totals the test-window cell is −1.9 pp.
   - One game alone contributes 8 legs and 4 misses. This is a ladder-cluster artefact, not a signal.
3. **New: drift risk can be predicted at screen time, but it does not predict the outcome against the screen mid.**
   - A walk-forward logistic (trained Dec 3–15, tested Dec 16–26) predicts "needs action by submit" with **AUC 0.758**. Needs action means the mid fell ≥ 2c or the book went one-sided or wide. Width alone scores AUC 0.651, and the Brier score is 6% better than a constant.
   - Yet top-quartile legs hit **−0.6 pp against their screen mid, vs +0.8 pp for the rest (difference −1.4, z ≈ −1.1)**.
   - So drift risk sets the **re-quote schedule**, not a haircut or a hold on early placement.
   - The two-flag rule WIDE_SCREEN (> 3c) or EARLY_SCREEN (≥ 12 h) does almost as well as the model: it catches 54% of events on 28% of legs, against 56% for the model's top 25%. It is adopted as `rq_priority`, with no fitted parameters.
4. **Executed v2 gate replay (16,639 legs with a 90–99c screen ask).** At the last pre-tip quote, 42% DROP. They hit **0.843 against a screen ask of 0.955 (−11.2 pp, SE 0.65)** but +0.5 pp against their own mid. The 9,676 KEEP/FLAG legs hit 0.940 against p_leg 0.937. The gate is calibrated on both sides; its whole value is not paying the stale screen price.
5. **Production finding: *PROT detection.**
   - `research/live_snipe/preplacement_gate.py:943` (`leg_is_prot`) returns PROT when "PROT" appears anywhere in the full ticker. It should check only the series.
   - So standard tickers for **Aliaksei Protas** (WSH: `…-WSHAPROTAS21-…`, `…-WSHIPROTAS62-…`) are labelled Protected. That label feeds the calibration-cell key (l.1219–1220), the OOS hard checks (l.1432) and strategy class 0 = `prot_yes` (l.4137).
   - The receipt field `combo_prot` in `fast_parlay_placer.py:830` counts the same way.
   - The placer's own *PROT rule, `leg_kind` (l.189), uses the series, so it is correct.
   - Protas tickers appear in 27 lines of `data/real_kalshi_combos.jsonl`.
   - Fix (for Blaine to approve): `series_of(ticker).endswith("PROT")`. Not edited here.
6. **Scope finding.** Under the standing orders, **0% of the 32,356 tracker legs could go on a live Kalshi ticket**:
   - NCAAB: 14,615 legs (G8)
   - unprotected YES player props: 5,492 (G9)
   - player NO ceilings: 12,249 (G10)

   Every tracker-based live/sharp result, CLA-666's included, is therefore a **proxy**. The legs that are actually eligible (*PROT YES floors, NBA/NHL/NFL game-line YES legs, tail-total NO boosters) have no quote path on disk.
7. **Prototype v2** (`cla712.thread_live_gate.v2`):
   - The executed jq stage fixes 20+ v1 defects (§6): NCAAB cap, float traps, stale-quote DROPs, a None crash, missing scope/*PROT/NO-ceiling blocks, the news vocabulary, and the book fallback.
   - It ships with fixtures, expected outputs for three products (research, kalshi, dabble), a Python port and unit tests.
   - The 22 fixture legs × 3 products gave 66 jq rows. Every action and reason matched the hand expectation, including the Protas STD case, the 3c-not-wide case, the exact −2c drift, and *PROT YES at 4c/5c and at 95.5c/96c.
   - Against the same boundary books, the v1 float tests mis-flag 12 of 17 exact 3c books as wide and miss 4 of 16 exact −2c drifts.

---

## 1. What pass 1 left, and what this pass adds

CLA-666 mapped the top-120 Reddit threads to four process gates: phase, freshness, news hold, and book move against a stale quote. It also proposed shadow lead S666-1 and an unexecuted gate prototype. It found no probability boost.

This pass does not repeat its thread map. It adds:

| # | New work | Data | Executed |
|---|---|---|---|
| N0 | Rebuild CLA-666 T2/T5 check values (README missing) | e645 | jq |
| N1, N4 | S666-1 robustness: by date, market, side and game; game-weighted; date-clustered | e645 NCAAB | jq |
| N2 | Walk-forward re-quote priority model vs two-flag rule; outcome check against the screen mid | e645, 4,631 clean 90–99c screens | jq (Newton logistic, 9 params) |
| N3 | v2 gate stage replay with calibration by action and reason; Kalshi-scope census | e645, 32,356 legs | jq stage |
| N5 | *PROT detection audit of the production gate | `preplacement_gate.py`, `fast_parlay_placer.py`, real combos | grep/read |
| P | Prototype v2: jq stage, Python port, fixtures, tests, desk check of v1 | — | jq yes; Python no |

**Definitions** (unchanged from CLA-666):
- clean book: width ≤ 5c and bid ≥ 0.30
- mid = (ask + bid)/2
- drift = mid at submit − mid at screen
- screen = first tracker quote; submit = last pre-tip quote
- `tr` = Dec 3–15, `te` = Dec 16–26
- SE is game-clustered unless marked

All price comparisons in v2 use **integer cents**: mids are half-cents, and drift is compared at −1.9c so that an exact −2c is caught. This avoids the 5c/2c float traps (CLA-680, CLA-699).

---

## 2. N0 — CLA-666 check values rebuilt

| Cell | CLA-666 | CLA-712 rebuild | Note |
|---|---|---|---|
| T2 CLV ≤ −3c: n | 640 | 676 | +36 legs at exactly −3c (float edge) |
| T2 hit | .894 | .895 | |
| T2 y − first ask | −4.6 | −4.48 | |
| T2 y − last mid (SE) | −0.4 (1.3) | −0.39 (1.28) | |
| T5 te dissent n, y − mid (SE) | 279, −4.2 (2.8) | 279, −4.17 (2.75) | exact |
| T5 te agree / high n | 355 / 220 | 352 / 223 | ±2c boundary |
| T5 tr agree / dissent / high n | 183 / 103 / 60 | 182 / 103 / 61 | ±2c boundary |

Verdict: the CLA-666 conclusions stand. Boundary counts shift by 1–5% depending on how the float edge is written. v2 pins every edge in cents.

---

## 3. N1/N4 — S666-1 robustness → retired

All rows: NCAAB, clean at both quotes, screen mid 0.90–0.99, model 2c+ below the screen mid.

**By date (te window):**

| date | legs | games | misses | expected misses (Σ 1 − mid) | y − mid (pp) |
|---|---:|---:|---:|---:|---:|
| Dec 16 | 60 | 31 | 9 | 3.40 | −9.3 |
| Dec 17 | 7 | 5 | 1 | 0.23 | −11.1 |
| Dec 18 | 9 | 8 | 0 | 0.53 | +5.8 |
| Dec 19 | 20 | 13 | 0 | 1.08 | +5.4 |
| Dec 21 | 99 | 36 | 11 | 5.88 | −5.2 |
| Dec 22 | 68 | 40 | 6 | 3.36 | −3.9 |
| Dec 23 | 16 | 6 | 0 | 0.89 | +5.6 |

- 26 of 27 test-window misses sit on Dec 16, 21 and 22.
- In tr, 10 of 13 dates are positive. The exceptions are Dec 3 (−5.9), Dec 5 (−0.7) and Dec 6 (−14.0, 6 legs).

**By market (both windows):**

| market | legs | y − mid (pp) |
|---|---:|---:|
| total | 103 | **−8.7** |
| spread | 224 | −1.2 |
| moneyline | 55 | +0.7 |

- The te cell without totals: 180 legs, −1.9 pp.
- The tr window holds only 4 dissent totals, so the totals cell is effectively one window.

**Weighting each game once** (mean over games of the per-game mean residual):

| window | cell | games | y − mid (pp) | SE |
|---|---|---:|---:|---:|
| tr | agree | 143 | +0.7 | 1.3 |
| tr | dissent | 81 | −0.7 | 2.3 |
| tr | high | 51 | +0.7 | 2.7 |
| te | agree | 149 | +0.9 | 1.3 |
| te | dissent | 139 | **−1.7** | 2.0 |
| te | high | 117 | +1.3 | 1.7 |

The date-clustered SE of the te dissent cell is 1.5 pp, but it rests on only 7 clusters, below the 15-date floor (CLA-202 trap), so it is not usable. The two worst games put 8 legs / 4 misses and 4 legs / 4 misses into the cell. These are correlated ladder rungs of one total.

**Verdict.** S666-1 is retired. The flag is removed from the v2 stage. It agrees with CLA-654 (model dissent absorbed by the last mid) and CLA-691 (NCAAB mid calibrated; mid-vs-model veto wrong). NCAAB is off live Kalshi tickets regardless.

---

## 4. N2 — Re-quote priority: walk-forward model vs two-flag rule

**Question.** CLA-666 used WIDE_SCREEN and EARLY_SCREEN as untested re-quote priority flags. Can drift be predicted at screen time? And if a leg is likely to drift, should it be held or haircut when Blaine places early?

**Sample.** 4,631 legs with a clean screen quote and a screen mid of 0.90–0.99. No condition is placed on the last book; conditioning on it would select on the outcome window (CLA-666 red-team note).
- tr: 1,658 legs, 138 events (8.3%)
- te: 2,973 legs, 152 events (5.1%)

**Event** `needs_action` = mid drop ≥ 2c by the last pre-tip quote, or the last book is not clean.

**Model.** Logistic regression by Newton's method on tr, then scored on te. Screen-time features only:

| feature | coef | z (tr) |
|---|---:|---:|
| intercept | −3.70 | −5.7 |
| screen width (c) | +0.374 | 4.7 |
| ln(1 + hours to tip at screen) | −1.22 | −2.0 |
| ln(1 + hours from screen to submit) | +1.39 | 2.6 |
| screen mid − 90c (c) | −0.104 | −2.3 |
| model − mid at screen (c, clipped ±10) | −0.109 | −3.8 |
| NO side | −0.38 | −1.5 |
| NBA | +0.35 | 1.1 |
| NHL | +0.85 | 2.1 |

Lead time and screen age are collinear. Together they say what CLA-675/680 found: the hazard grows with the time the quote is left alone.

The model-gap term is new. Conditional on width and timing, a model below the mid raises drift odds by about 11% per cent of gap. CLA-666 T4 saw no marginal effect.

**Test window (Dec 16–26):**

| selector | legs | share | events | precision | recall | hit | y − screen ask | y − screen mid | y − last mid | SE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| model top 25% | 743 | 25.0% | 85 | 11.4% | **55.9%** | .922 | −2.32 | **−0.59** | −0.53 | 1.14 |
| model rest | 2,230 | 75.0% | 67 | 3.0% | — | .946 | −0.24 | +0.78 | +0.67 | 0.56 |
| flags: wide > 3c or early ≥ 12 h | 826 | 27.8% | 82 | 9.9% | **54.0%** | .935 | −2.26 | −0.41 | −0.45 | 1.11 |
| no flag | 2,147 | 72.2% | 70 | 3.3% | — | .942 | −0.18 | +0.76 | +0.68 | 0.56 |
| wide > 3c only | 582 | 19.6% | 61 | 10.5% | 40.1% | .940 | −1.97 | +0.23 | +0.21 | 1.13 |

- AUC on te: model 0.758, width alone 0.651.
- Brier on the event: model 0.0465, constant (train base rate) 0.0495.

**Stability of the flag rule.**

| window | share flagged | event rate, flagged | event rate, not flagged | lift |
|---|---:|---:|---:|---:|
| tr | 59% | 10.7% | 5.0% | 2.2× |
| te | 28% | 9.9% | 3.3% | 3.0× |

Recall by sport in te: NBA 48%, NCAAB 80%, NHL 71%.

The flagged share halves between windows because the tracker screened more legs 12 h+ out in early December. The lift is stable.

**Reading.**
1. Drift risk is predictable. The free two-flag rule captures nearly all the ranking value of a 9-parameter model. Adopt the flags and leave the model in shadow, because it would add a fitted object for 2 points of recall.
2. Drift risk does **not** make the screen mid wrong ex ante. High-risk legs sit −0.6 pp against their screen mid (SE 1.1), against +0.8 for the rest.
   - The large y − screen-ask gaps (−2.3 vs −0.2) are the half-spread of wide books, not staleness.
   - This matches CLA-648, which found the 90c+ mid calibrated at every horizon.
   - **Early placement remains fine at the mid.** Taking the ask on a wide screen costs about 2 pp per leg.
3. Action: `rq_priority` (0/1/2 = number of flags) orders re-quotes in the morning pool and before each wave. It never changes `p_leg` and never blocks. CLA-703 found a full re-quote beats a targeted one for Dabble 16, so re-quote everything when time allows and use the flags only to order the queue.

---

## 5. N3 — v2 gate replay on e645 (executed jq stage)

Submit = last pre-tip quote, so quote age is 0 and G1 never fires. Screen = first quote. Floor 0.90 on the mid. Product = `research`: the scope gates G8–G10 are recorded but do not block, so calibration can be measured. Population: legs with a screen ask of 0.90–0.99 (16,639). This is roughly what an ask-floored screen would have taken.

| action at submit | legs | games | hit | screen ask | p_leg (submit mid) | y − screen ask | y − p_leg | SE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| KEEP | 2,815 | 384 | .941 | .944 | .936 | −0.26 | +0.52 | 0.47 |
| FLAG (rq ≥ 1) | 6,861 | 880 | .940 | .973 | .939 | −3.25 | +0.13 | 0.36 |
| DROP | 6,926 | 934 | .843 | .955 | .838 | **−11.17** | +0.51 | 0.60 |
| BLOCK (G0) | 37 | 5 | .865 | .966 | .862 | −10.1 | +0.2 | 9.3 |

Legs by reason (a leg can carry several reasons):

| reason | legs | hit | y − screen ask | y − p_leg (SE) |
|---|---:|---:|---:|---:|
| G2 one-sided (bid < 0.30) | 135 | .533 | −43.9 | +1.4 (6.0) |
| G2 wide (> 5c; > 4c *PROT YES) | 1,253 | .894 | −7.8 | +2.0 (1.4) |
| G3 below floor on mid | 6,317 | .835 | −11.7 | +0.7 (0.6) |
| G4 drift ≥ 2c against (log only) | 1,767 | .844 | −11.1 | +0.6 (1.1) |

KEEP/FLAG legs by sport and window (y − p_leg, pp):

| sport | tr | te |
|---|---|---|
| NBA | 1,472 legs, −0.7 (0.6) | 2,117 legs, +0.7 (0.6) |
| NCAAB | 3,408 legs, +0.5 (0.5) | 2,135 legs, −0.1 (0.7) |
| NHL | 376 legs, −1.4 (1.7) | 168 legs, **+5.4 (1.0)** |

The NHL te cell is the CLA-666 window-level drift (31 games). It is not a gate effect.

KEEP/FLAG legs by `rq_priority`:

| rq_priority | legs | y − screen ask | y − p_leg |
|---|---:|---:|---:|
| 0 | 2,815 | −0.3 | +0.5 |
| 1 | 1,871 | −2.2 | +0.4 |
| 2 | 4,990 | −3.6 | +0.0 |

The flags sort out the legs whose screen price is wrong. Once re-quoted, every tier is calibrated.

**Reading.**
- The gate is calibrated on both sides of the cut.
- Its whole effect is to stop the builder paying the screen ask: 11 pp per dropped leg, 3 pp per flagged kept leg.
- This replicates CLA-688/702 on the same universe with the v2 code path, so the jq stage is now validated as the parity reference for the port.

**BLOCK caveat.** 52 e645 rows (37 in this population) have a last "pre-tip" quote 9 to 2,100 minutes *after* the e645 tip. This is the e645 clock trap (CLA-654: e645 times = epoch − 28,800 s vs ESPN). The v2 G0 catches them. Any consumer of e645 should drop rows with t1 > tip.

**Kalshi product census.** Run in `kalshi` mode, every e645 leg is BLOCK:

| sport | class | legs | gate |
|---|---|---:|---|
| NBA | player NO | 9,881 | G10 |
| NBA | player YES (standard) | 5,431 | G9 |
| NCAAB | all | 14,615 | G8 |
| NHL | player NO | 2,368 | G10 |
| NHL | player YES (standard) | 61 | G9 |

The tracker holds no *PROT twins, no NBA/NHL game lines and no NFL. Live/sharp results built on it (CLA-645 to CLA-712) describe the market mechanism, not the legs Blaine can place. The first gap to close is a quote path for *PROT YES floors and tail-total NO boosters (§9).

---

## 6. N5 + desk check — defects found

### 6a. Production code (read only, not edited)

| file:line | code | defect | impact |
|---|---|---|---|
| `research/live_snipe/preplacement_gate.py:943` | `if s.endswith("PROT") or "PROT" in tk:` | full-ticker substring; matches player names containing PROT | standard Aliaksei Protas legs → "PROT": wrong calibration cell for NO legs (l.1220 keeps PROT for non-YES); YES legs ranked class 0 `prot_yes` in `strategy_leg_class` (l.4137) and given *PROT OOS hard checks (l.1432) |
| `research/live_snipe/fast_parlay_placer.py:830` | `sum("PROT" in str(x.get("market_ticker")) …)` | same substring test | receipt `combo_prot` over-counts on any ticket with a Protas leg |
| `research/live_snipe/fast_parlay_placer.py:189` | `if "PROT" in s` with `s = series_of(ticker)` | correct (series only) | the placer's "YES prop must be *PROT" rule (l.364) is safe |

Protas tickers appear in 27 lines of `data/real_kalshi_combos.jsonl`. Among them, `KXNHLPTS-26DEC03WSHEDM-WSHIPROTAS62-2` is named 17 times and `KXNHLAST-26DEC15WSHDAL-*PROTAS*` 13 times; I did not open their outcomes.

Proposed fix, after Blaine's sign-off: `leg_is_prot = series_of(ticker).endswith("PROT") or explicit flag`. Acceptance test: the fixture `KXNHLPTS-26DEC03WSHEDM-WSHAPROTAS21-2` must return STD.

### 6b. CLA-666 v1 prototype (`CLA-666_scripts/cla666_thread_live_gate.py`)

The full list with line numbers is in `CLA-712_scripts/desk_check_cla666_v1.md`. The ones that change behaviour:

1. **G7 NCAAB cap** (l.165–167). It uses `p_leg = min(cal_p, ask)` and appends the reason even when the cap does not bind. CLA-702 found the cap drops 93%-hitting legs, and CLA-691 found the NCAAB mid calibrated. v2 uses the mid for every sport, plus an NCAAB **BLOCK** for live products (G8).
2. **Stale quote still DROPs** (l.142–174). G1 REQUOTE is followed by G2/G3 on the same stale quote, so a stale bid can DROP a leg. v2 skips G2/G3 unless the quote is fresh.
3. **Crash** (l.172). On the NCAAB path with a missing bid, `m_place < 0.96` raises a TypeError (`None < float`).
4. **Trusted tip** (l.136). The pool `start_utc` +3 h fallback (CLA-649/704) leaks in-play legs. v2 adds `G0_START_UNVERIFIED` → BLOCK when the caller cannot verify the start from min(ESPN, Odds API).
5. **No standing-order scope.**
   - *PROT is taken from a caller flag.
   - Nothing enforces *PROT on YES player props.
   - Player NO ceilings are not blocked.
   - Non-core sports are not blocked.
   - v2 adds G8 (sport scope, NCAAB), G9 (YES prop not *PROT) and G10 (player NO ceiling), all derived from the **series**.
6. **News vocabulary** (l.50, l.113). `ACTIVE_STATUSES` is lower-case and does not include the tracker's "Not listed" or "Day-To-Day", so every status row counts as news and G5 over-holds. The port normalises case and counts only transitions into or out of Doubtful/Out.
7. **Book fallback** (l.100). With no poll before the last Kalshi change, v1 measures the move from a *later* poll. v2 returns NOT_EVALUATED in that case.
8. **Float traps.**
   - `> 0.03` (l.206) flags 3c-wide screens, because 0.94 − 0.91 = 0.030000000000000027.
   - `<= -0.02` (l.180, l.211) misses exact 2c drops.
   - v2 uses integer cents.
9. **Ticket summary has no fee** (l.254–271), although the report formula carries `(1 + fee)`. It also has no duplicate check, no one-rung-per-player check and no Dabble 16 count. The port adds all four.
10. **S666-1 flag** (l.210–212) is removed, because the lead is retired (§3).

---

## 7. Gate specification v2 (shadow until Blaine signs off)

Order: KEEP < FLAG < REQUOTE < HOLD < DROP < BLOCK. A leg takes the most severe action any gate assigns. Prices are compared in integer cents. `product` ∈ {`kalshi`, `dabble`, `research`}.

| Gate | Feature (exact) | Threshold | Action | Change vs v1 |
|---|---|---|---|---|
| G0 phase | `lead_s = tip_verified − now` at submit | `lead_s < 300` | BLOCK | — |
| G0′ start unverified | `start_verified == false` (tip not confirmed by min(ESPN, Odds API) start, CLA-700/704) | — | BLOCK | new |
| G1 fresh quote | `quote_age_s = now − t_quote`; ask and bid present | `age > 120 s` or missing | REQUOTE; **G2/G3 skipped** | G2/G3 no longer run on a stale quote |
| G2 clean book | `bid_c`, `width_c = ask_c − bid_c` | bid < 30c → DROP `G2_ONE_SIDED`; width > 5c (> 4c *PROT YES) → DROP `G2_WIDE` | DROP | cents |
| G3 floor on mid | `mid_c = (ask_c + bid_c)/2`; `p_leg = mid_c/100` for **every** sport | `mid_c < round(100·floor)`; *PROT YES `mid_c < 96` | DROP | no NCAAB cal_p cap |
| G4 drift | `drift_c = mid_c − mid_screen_c` | `drift_c ≤ −2` | log (`G4_DRIFT_AGAINST_LOGGED`) | cents |
| G5 news hold | Doubtful/Out transition (self, teammate on same team, or opponent in same game) within 1,200 s, and the Kalshi quote has not changed since | any | HOLD | vocabulary fixed; absent input → `G5_NOT_EVALUATED` |
| G6 book move | power-devig consensus change since the last Kalshi quote change, ≥ 3 books | `≤ −2 pp` and Kalshi unchanged ≥ 1,800 s | REQUOTE | no later-poll fallback; absent → `G6_NOT_EVALUATED` |
| G8 scope | sport ∉ {nba, nfl, nhl, ncaab, ncaaf, mlb} → BLOCK; NCAAB on `kalshi`/`dabble` → BLOCK | — | BLOCK | new |
| G9 *PROT mandate | `kalshi` and YES player prop and `series` does not end in PROT | — | BLOCK | new |
| G10 NO-ceiling trap | `kalshi` and player NO | — | BLOCK (switch, default on) | new |
| flags | `WIDE_SCREEN`: screen width > 3c; `EARLY_SCREEN`: tip − t_screen ≥ 43,200 s | — | FLAG; `rq_priority` = number of flags | S666-1 removed; now WF-validated (§4) |

**Pseudocode** (the executed stage is `programs/stage_gate_v2.jq`; the port is `cla712_thread_live_gate_v2.py`):

```
for leg in candidates:                                  # after pool build, before ticket assembly
    series = ticker.split("-")[0]; is_prot = series.endswith("PROT")
    cls = prop_yes_floor | prop_no_ceiling | total_yes | total_no | game_yes | game_no
    q = orderbook GET at submit
    R = []
    if tip_verified - now < 300 or not start_verified: R += BLOCK(G0)
    fresh = q and now - q.t <= 120 and q.ask and q.bid
    if not fresh: R += REQUOTE(G1)
    else:
        a, b = cents(q.ask), cents(q.bid); m = (a + b) / 2
        if b < 30: R += DROP(G2_ONE_SIDED)
        elif a - b > (4 if is_prot and yes else 5): R += DROP(G2_WIDE)
        if m < round(100 * floor): R += DROP(G3)
        if is_prot and yes and m < 96: R += DROP(G3_PROT)
    scope gates G8/G9/G10 by product
    G4 log; G5/G6 if inputs else NOT_EVALUATED
    flags = WIDE_SCREEN, EARLY_SCREEN; action = worst(R); if action == KEEP and flags: FLAG
    emit cla712.thread_live_gate.v2 row
ticket: KEEP/FLAG only; protected_picks must be True; no duplicate ticker; one rung per player+market
        (switch player, never a tighter rung); Dabble: exactly 16 legs
        p_ticket = Π p_leg; break_even_multiplier = (1/p_ticket)(1 + fee)
```

---

## 8. Shadow-output schema `cla712.thread_live_gate.v2`

One row per candidate leg per submit attempt, plus one `…v2.ticket` row per ticket. The schema is a superset of v1 with these changes: S666-1 removed; `series`, `is_prot`, `product`, `start_verified`, `rq_priority` added; widths and drifts in cents.

| field | type | meaning |
|---|---|---|
| `schema` | str | `cla712.thread_live_gate.v2` |
| `ticker`, `side`, `sport`, `market`, `leg_class`, `series`, `game_id` | str | identity; `leg_class` ∈ prop_yes_floor, prop_no_ceiling, total_yes, total_no, game_yes, game_no |
| `is_prot`, `is_prot_yes` | bool | from the **series** suffix only |
| `product` | str | kalshi / dabble / research |
| `t_submit`, `lead_min`, `start_verified` | int, float, bool | submit clock; lead recomputed at submit |
| `t_screen`, `ask_screen`, `bid_screen`, `mid_screen`, `width_screen_c` | | screen quote |
| `t_quote`, `quote_age_s`, `ask_place`, `bid_place`, `mid_place`, `width_place_c` | | submit quote (null unless fresh) |
| `drift_c`, `clv_vs_screen_ask_c` | float | cents |
| `floor`, `p_leg` | float | Blaine's floor; current mid (null unless fresh) |
| `action` | enum | KEEP, FLAG, REQUOTE, HOLD, DROP, BLOCK |
| `reasons` | list | G0…G10 codes, including `G5_NOT_EVALUATED`, `G6_NOT_EVALUATED`, `G8_NCAAB_INFO` (research only) |
| `flags`, `rq_priority` | list, int | WIDE_SCREEN, EARLY_SCREEN; 0–2 |
| `y` | int/null | post-settlement join |
| ticket row | | `legs_kept`, `legs_dropped`, `p_ticket`, `fee`, `break_even_multiplier`, `stake_usd`, `fair_payout_usd`, `games`, `protected_picks`, `dup_tickers`, `same_player_rungs`, `dabble_16_ok` |

**Consumers.**
- **Parlay builder:** reads `action ∈ {KEEP, FLAG}` and `p_leg`, and orders re-quotes by `rq_priority`.
- **Dabble 16 builder:** `product = dabble`. Picks 16 legs by `p_leg` after the 2:30 PM PT NHL goalie/injury window, and requires `dabble_16_ok`.
- **Pre-bet audit:** writes the leg rows and the ticket row into the immutable snapshot. `G6_NOT_EVALUATED` is never read as PASS.
- **Post-mortem:** attributes each miss as STALE (G1/G4), NEWS (G5), BOOK (G6) or CLEAN, by leg identity.

---

## 9. Impact by leg type and product

**Protected *PROT YES star floors.**
- Rule unchanged: mid ≥ 96c and width ≤ 4c (CLA-652/696/702: 96c+ 130/130 placed).
- The new risk is mislabelling (§6a). A standard Protas YES leg could pass as a *PROT YES star floor in `preplacement_gate` ranking.
- Protected Picks stays on for every ticket, and *PROT stays mandatory on every YES player prop: G9 enforces this from the series.
- *PROT quote staleness is still **untested**, because there is no *PROT quote path (§5 census).

**Right-tail breakouts / NO ceilings.**
- G10 blocks player NO ceilings on Kalshi by default (standing order).
- Never drop to a tighter rung on the same player; the ticket check flags two rungs of one player+market, and the builder must switch players.

**Independent tail-total / spread boosters.**
- These are eligible legs, but e645 holds none on Kalshi-eligible sports (NCAAB only).
- Wide first quotes run 11 points low on tail totals (CLA-643), so `rq_priority` and G2 matter most here. G6 is the gate with real book coverage for game totals.

**Dabble 16 legs.** Illustration on the tracker universe (it includes NCAAB, so it is not a live slip):
- A gated leg averages a hit of 0.940, so 16 all-hit has probability 0.940^16 = 0.374.
- Picking the same pool by screen ask alone averages 0.900 per leg (all 16,639 screen-pass legs), so 16 all-hit has probability 0.900^16 = 0.184.
- A fresh re-quote pass roughly doubles the chance that all 16 hit. Always exactly 16 legs.

**Combo multiplier efficiency (dollars).**
- A leg that DROPs at submit was priced at a 0.955 screen ask but hits 0.843, which multiplies the true ticket p by 0.883.
- On a $5 ticket at a fair 100× ($500 payout), that is $5.00 → $4.42 of expected value: **−$0.58 per stale leg left in**.
- A FLAG leg kept at its screen ask instead of its fresh mid costs about 3.2 pp, or −$0.17 per leg on the same ticket.
- Price the ticket on `p_leg` with `break_even_multiplier = (1/Π p_leg)(1 + fee)`.

---

## 10. Promotion criteria and multiple-testing ledger

**v2 gate (process hygiene).** It needs Blaine's sign-off before touching the placer, prewarm or live tickets. Promote when all of these hold:
1. Two forward weeks in shadow, starting with the first slate after sign-off (Dec 27+ stays sealed for research).
2. At least 300 legs at 90c+ changed by REQUOTE/HOLD/DROP, across at least 40 games, **on Kalshi-eligible legs**. That requires the *PROT and booster quote path; tracker legs do not count.
3. DROP legs hit below their screen ask with a game-clustered t ≤ −3.0 (in-sample: −11.2 pp, SE 0.65).
4. KEEP/FLAG legs have |y − p_leg| ≤ 1 pp and Brier(p_leg) ≤ Brier(screen ask).
5. Port parity: the Python port reproduces `fixtures/expected_*.jsonl` (v2b) exactly, and the jq stage replayed on e645 reproduces §5's action counts. Both must run once Python is approved.
6. The `leg_is_prot` series fix lands and the Protas fixture returns STD.

**`rq_priority`.** Scheduling only. It needs no t-stat because it never changes `p_leg`. Keep the fitted model in shadow; promote it over the flags only if forward recall exceeds the flags by ≥ 10 points at equal share.

**Retired:** S666-1.

**Ledger (this brief): 5 families, 63 cells.**

| family | cells | survives Holm? |
|---|---:|---|
| N0 reproduction | 7 | n/a (replication) |
| N1 S666-1 slices (20 dates, 3 markets, 2 sides) | 25 | no |
| N2 priority (model, flags, wide-only, by-window stability) | 6 | discrimination yes (AUC), outcome effect no |
| N3 replay (4 actions, 4 reasons, 6 sport-window, 3 rq) | 17 | DROP vs screen ask only (known mechanism) |
| N4 S666-1 game-level and clustered | 8 | no |

---

## 11. Red team (Maya)

- **Proxy universe.** Every number in §3–§5 is on tracker legs that the standing orders would block (§5 census). The mechanisms (staleness, half-spread, ladder clustering) are general, but the magnitudes for *PROT YES and boosters are unmeasured.
- **The N2 event mixes two things.** "Book went bad" and "mid fell 2c" have different costs. In te, 24 of 152 events are book-only. Both lead to a re-quote, so the rule is unaffected, but the logistic coefficients are not causal.
- **The N2 split favours the flags.** The tr flagged share (59%) differs from te (28%), so the model's intercept is mis-scaled on te. Its AUC is unaffected; its calibrated probability is not. That is one more reason to keep it in shadow.
- **N3 has no G1 test.** Submit equals the last tracker quote, so quote age is 0. The tracker cadence (91–137 min, CLA-668) cannot test the 120-second rule. G1 stays compliance-only (CLA-692).
- **The S666-1 game weighting** gives a single-leg game as much weight as an 8-leg ladder. The alternative, leg weighting with game-clustered SE, gives −4.2 (SE 2.75, z −1.5). Neither reaches t 3.
- **Production finding scope.** I read code; I did not run it. The Protas mislabel follows from the code text at l.943. How often it changed a live decision is unknown, because Protas YES legs would still be stopped by the placer's series-based rule (l.364).

## 12. EE² notes

- **Horizontal.** NFL/NCAAF game lines and *PROT props need an as-of Kalshi quote path. This is the highest-value data gap for every live/sharp brief. MLB starts in 2027 in shadow.
- **Vertical.** Pool build (`rq_priority`), then the placer (G0–G3 at submit), then the audit snapshot (v2 rows), then the post-mortem (STALE / NEWS / BOOK / CLEAN).
- **Mirror.** Up-drift is not a boost (CLA-689/693). High-risk legs that did not drift hit at their mid.
- **Second-order effects.** If Kalshi makers narrow wide early quotes faster, WIDE_SCREEN recall will fall. Track its lift weekly in the shadow rows.
- **Automation.** A nightly jq stage over the day's pool and fills writes the v2 rows and the miss attribution, with no Grok usage.

## 13. Files

All under `research/claude_architect/reports/`:

| file | contents | executed? |
|---|---|---|
| this report | — | — |
| `CLA-712_scripts/programs/stage_gate_v2.jq` | executed v2 gate stage | yes |
| `CLA-712_scripts/programs/stage_gate_v2b.jq` | v2 plus three guards found by the packaging check: null tip → G0 BLOCK; negative quote age is not fresh; empty `book` list → `G6_NOT_EVALUATED`. Its e645 output is byte-identical to v2 (`cmp`), so no number changes. This is the reference for the port | yes |
| `CLA-712_scripts/r712.jsonl` | 4,631 screen-time feature rows | yes |
| `CLA-712_scripts/shadow_v2_research.jsonl` | 32,356 v2 shadow rows | yes |
| `CLA-712_scripts/n2_requote_priority_wf.json` | priority model | yes |
| `CLA-712_scripts/n2b_flag_rule_stability.json` | flag rule by window | yes |
| `CLA-712_scripts/n3_gate_v2_replay.json` | replay summary | yes |
| `CLA-712_scripts/n4_s666_1_robustness.json` | S666-1 robustness | yes |
| `CLA-712_scripts/README.md` | verbatim jq programs and check values | — |
| `CLA-712_scripts/fixtures/` | fixture legs and expected outputs for research/kalshi/dabble | jq stage yes |
| `CLA-712_scripts/cla712_thread_live_gate_v2.py`, `test_cla712_thread_live_gate_v2.py` | port and unittests | **no** |
| `CLA-712_scripts/desk_check_cla666_v1.md` | v1 defect list with line numbers, plus the production *PROT finding | — |
