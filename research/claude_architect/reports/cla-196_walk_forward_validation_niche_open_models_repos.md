# CLA-196 — Walk-Forward Validation: Niche open models / repos

Date: 2026-12-27. Author: Claude (Chief Quant & Pre-Live Auditor). Research only: no database opened, no production file edited, no order or RFQ sent, no git state changed.

## Executive summary

1. **Verdict: REJECT for every probability and selection use.** None of the recipes in the "Niche open models / repos" section improves realized hit rate, calibration or Brier score of 90%+ legs, protected floors, NO ceilings, tail-total boosters or Dabble 16-leg slips once the Kalshi mid is the benchmark.
2. **Isotonic + EV (edge-nba / edge-models).** Walk-forward isotonic on the production `cal_p` fixes the *level* of the model's 90%+ set (claimed 94.1% → 92.2%; hit 92.4%; 5,924 legs, 14 dates) but adds no sharpness: Brier 0.0697 against the mid's 0.0669 (difference +0.0028, date-clustered z = 3.7). On legs priced 90c+ it makes the model worse (z = 6.3).
3. **EV selection fails in the direction that matters.** Legs chosen because calibrated p exceeds the ask by 2c+ hit 1.6 pp *below* their ask (1,309 legs); at asks of 90c+ they hit 4.1 pp below (248 legs). A $1,000 bankroll on half-Kelly would have staked the $50 cap on every one of those legs and lost $1,137 on $65,450 staked, before fees.
4. **Top-16 one-leg-per-game slates (12 slates):** ranked by ask 98.0% leg hit and 8.4 perfect slates; by mid 97.5% and 7.4; by model 95.0% and 5.0; by isotonic model 94.6% and 5.0.
5. **Category auto-block (ryanfrigo) is anti-predictive.** Categories blocked for a negative track record then ran *above* price (+1.5 pp, SE 0.4, 9,022 tracked legs); category gaps flip sign between halves of the sample (correlation −0.51, 4 of 14 keep their sign).
6. **CLV tracking (SharpLab) is a valid post-mortem measure, not a pre-bet signal.** The model's edge at first quote predicts 3% of the later move (correlation 0.03); the 577 legs with a claimed edge of 5 pp+ hit 4.1 pp below their entry ask.
7. **Tail boosters and Dabble:** per-source isotonic is worse on 14 of 18 tail tables (significantly on 7) and never significantly better; on Dabble it worsens Brier by 0.011 (z = 3.5) and leaves top-16 accuracy unchanged (70.7% against 70.9%, 0 perfect slips in 26 dates).
8. **Two shadow-only items survive:** a `NEW_CATEGORY` flag (placed legs in a sport-and-class cell with under 30 earlier placed legs hit 2.2 pp below ask excluding `*PROT`, SE 1.3; not significant at 90c+), and Kalshi-leg CLV as a nightly post-mortem field.
9. **Standing price rules are re-confirmed, not changed:** rank by price, price parlays at `min(model, mid)`, keep the `*PROT` YES floor at 96c+ (placed `*PROT` YES at 90–95c hit 84.7% against a 92.3% ask on 215 legs; 49 of 49 at 96c+).

---

## 1. What this topic is

"Niche open models / repos" is a heading of `research/discovery/external_models_gap_audit_2026-12-23.md` (line 52). `research/claude_architect/auto_replenish.py:117-129` turns every level-2 and level-3 heading of that file into a "Walk-Forward Validation: <heading>" brief (the regex is at line 123), so the topic is a list of repositories, not a hypothesis. The section (lines 53–57) names:

| Repo (as listed) | What the audit says it does | The audit's own coverage note |
|---|---|---|
| LeSingh1/edge-nba, LeSingh1/edge-models | isotonic calibration + EV | "we already do isotonic/Platt/Venn-Abers" |
| xpoes123/SharpLab | odds ingestion, CLV tracking, line shopping | "covered by clv_report.py" |
| ayan-goel prediction-market-bot | records Kalshi/Polymarket books, replays a virtual market maker | "covered by FBQ-400 shadow quotes, reference only" |
| braedonsaunders/homerun | L2 backtest + shadow fill | "read-only reference" |
| OctagonAI/kalshi-trading-bot-cli | half-Kelly sizing, 5-gate risk engine | "read-only reference" |
| ryanfrigo/kalshi-ai-trading-bot | forward-only evidence gate, category auto-block | "read-only reference" |
| polbots.com, 0xinsider.com leaderboards (line 57) | Polymarket wallet leaderboards | no testable content; Polymarket sports wallets are dominated by tennis and soccer, which are out of scope |

Other repo notes on disk about the same projects:

- `research/library/MODELING_METHODS.md:64-65`: edge-nba "reports 88% accuracy on *synthesized* lines. Synthetic lines are not prices". `research/STRATEGY_CONCLUSIONS.md:179`: "The accuracy is measured on held-out labels, not against a betting line."
- `research/grok_work/external_models_scan_2026-11-23/EXTERNAL_MODELS.md:35-36`: ryanfrigo's own track record shows no measured edge (55 forward trades, won 58% against 60% implied; whole account 200 settlements, −$156.59; NO side +$32.23, YES side −$188.82), and its blind LLM pricer scored Brier 0.209 against the book's 0.157. Line 101 describes the "forward-only evidence gate & category auto-block".
- `research/discovery/github_scout/2026-12-17.md:53-57` (OctagonAI: LLM probability, edge against the live book, half-Kelly, 5-gate risk engine) and `research/discovery/github_scout/2026-12-21.md:46-50` (Homerun: L2 replay, Cox-PH fill probability, walk-forward analysis).

I converted the section into five testable recipes:

| ID | Recipe | Source repo | Test in this report |
|---|---|---|---|
| A | Isotonic-calibrate the model, then select legs with calibrated p − ask ≥ τ | edge-nba, edge-models | §3.1–3.6, §3.8–3.10 |
| B | Track closing-line value; treat positive CLV as proof of edge | SharpLab | §3.11 |
| C | Forward-only evidence gate; auto-block categories with a negative realized record | ryanfrigo | §3.12 |
| D | Edge-versus-book gate with half-Kelly sizing | OctagonAI | §3.5, §3.7 |
| E | Order-book recording and shadow-fill replay | Homerun, ayan-goel | §3.13 (not testable as a leg-probability model) |

**Not verified.** I did not fetch any of the repositories; every description above is taken from the repo notes cited. The five gates of the OctagonAI risk engine are not listed anywhere on disk, so I tested the two gates that every such engine contains (minimum edge against the book, Kelly sizing) and mapped the rest to earlier briefs (§3.7).

---

## 2. Data and method

All inputs are JSONL extracts written by earlier CLA briefs from `research/forward_tracker/log.jsonl`, `results.jsonl`, the placed-ticket ledger and the research tail tables. No parquet was needed.

| Panel | File | Rows used | Dates | Sports |
|---|---|---:|---|---|
| Tracked Kalshi legs (last pre-game quote, production `cal_p`, result) | `CLA-186_scripts/base.jsonl` | 26,977 | Dec 3–26, 2026 (21 slates) | NBA 12,886; NCAAB 11,919; NHL 2,172 |
| First and last quote per tracked leg | `CLA-090_scripts/legs_fl.jsonl` | 25,712 | Dec 3–25 (20 slates) | same |
| Placed ticket legs (ask at placement, result, `*PROT` flag) | `CLA-103_scripts/panel_plc.jsonl` | 7,628 with ask in [0.50, 1) | Oct 21–Dec 25 (46 dates) | NBA, NFL, NHL, NCAAB, NCAAF |
| Research tail predictions (line-relative tables) | `CLA-183_scripts/tails.jsonl` | 173,003 | 2010–2026 by source | all six |
| Graded Dabble legs with engine probability | `CLA-111_scripts/wf_legs.jsonl` | 962 (780 test) | Oct 21–Dec 25 | NBA, NHL, NFL |

Method, identical for every test:

- **Chronological walk-forward by slate date.** A leg on date *t* is scored by a fit that used only dates before *t*. Tracked legs: first 7 dates train only, 14 test dates (Dec 10–26; Dec 26 is also reported alone as a holdout). Placed legs: first 10 dates train only, the remaining dates (up to 36) test. Tails: each source cut into five chronological blocks, blocks 2–5 tested. Dabble: first 5 dates train only.
- **Isotonic fit:** pool-adjacent-violators, linear interpolation between block ends, clipped outside the training range (the `Iso` class in `CLA-196_scripts/cla196_wf.py`, numpy only). Two variants: pooled (`iso`) and per sport-and-class cell when the cell has 300+ earlier legs, else pooled (`iso_cat`).
- **Quote filter:** tracked-leg price statements use quotes no wider than 5c (18,421 of 18,448 test legs), per the CLA-125 width finding.
- **Metrics:** hit rate, mean claimed probability, gap (hit − claimed, in pp), Brier score, log loss, paired Brier difference against the mid. Standard errors are clustered by slate date (by game for the one-date holdout).
- **Two different "90%+" sets** are kept apart throughout: legs the *model* rates 90%+ and legs *priced* 90c+.
- **Leg classes on the tracked panel:** `PROP_YES` (YES player props; floor-type legs), `PROP_NO` (NO ceilings), `LINE_yes`, `LINE_no` (NCAAB moneyline, spread, total). The tracked panel holds standard tickers only; `*PROT` evidence comes from the placed panel.

Coverage limits: the tracked panel has no NFL, NCAAF or MLB legs (MLB is out of season; football is covered by placed legs and the tail tables). The Dabble "top 16" is drawn from graded legs that were on real slips, not from the full Dabble board.

---

## 3. Results

### 3.1 Recipe A: does isotonic calibration improve the model's 90%+ legs?

Tracked legs, 14 test dates. `c` = production `cal_p`, `iso` = pooled walk-forward isotonic of `c`, `iso_cat` = per-cell isotonic, `mid` = last pre-game mid, `min` = min(`iso_cat`, mid).

| Set | n | Hit | Score | Claimed | Gap pp (SE) | Brier | Brier − mid (SE) |
|---|---:|---:|---|---:|---:|---:|---:|
| Model `c` ≥ 0.90 | 5,924 | 92.42% | `c` | 94.08% | −1.66 (0.33) | 0.0700 | +0.0031 (0.0009) |
| | | | `iso` | 92.24% | +0.18 (0.28) | 0.0697 | +0.0028 (0.0008) |
| | | | `iso_cat` | 92.61% | −0.19 (0.25) | 0.0697 | +0.0028 (0.0008) |
| | | | mid | 92.29% | +0.13 (0.21) | 0.0669 | — |
| | | | `min` | 91.12% | +1.30 (0.23) | 0.0675 | +0.0006 (0.0002) |
| Priced mid ≥ 0.90 | 5,748 | 94.05% | `c` | 92.68% | +1.37 (0.33) | 0.0577 | +0.0023 (0.0006) |
| | | | `iso` | 91.03% | +3.02 (0.38) | 0.0581 | +0.0027 (0.0006) |
| | | | `iso_cat` | 91.68% | +2.37 (0.53) | 0.0580 | +0.0026 (0.0006) |
| | | | mid | 93.76% | +0.29 (0.18) | 0.0555 | — |
| Priced mid ≥ 0.95 | 2,067 | 97.05% | `c` | 94.79% | +2.26 (0.63) | 0.0313 | +0.0027 (0.0005) |
| | | | `iso_cat` | 93.32% | +3.73 (0.85) | 0.0323 | +0.0037 (0.0007) |
| | | | mid | 96.57% | +0.48 (0.44) | 0.0286 | — |
| All test legs | 18,421 | 83.38% | `c` | 84.19% | −0.81 (0.26) | 0.1320 | +0.0040 (0.0009) |
| | | | `iso_cat` | 83.29% | +0.09 (0.28) | 0.1322 | +0.0042 (0.0008) |
| | | | mid | 82.79% | +0.59 (0.23) | 0.1280 | — |

Paired tests (date-clustered):

| Set | Comparison | Brier difference | z | Days first is better |
|---|---|---:|---:|---:|
| Model `c` ≥ 0.90 | `iso` − `c` | −0.0004 | −2.9 | 11 of 14 |
| Model `c` ≥ 0.90 | `iso_cat` − mid | +0.0028 | +3.7 | 4 of 14 |
| Priced mid ≥ 0.90 | `iso` − `c` | +0.0004 | +6.3 | 1 of 14 |
| Priced mid ≥ 0.90 | `iso_cat` − mid | +0.0026 | +4.3 | 2 of 14 |
| All test legs | `iso_cat` − `c` | +0.0002 | +0.9 | 5 of 14 |
| All test legs | `iso_cat` − mid | +0.0042 | +5.3 | 3 of 14 |

Log loss tells the same story: model 90%+ set 0.2714 (`c`), 0.2656 (`iso`), 0.2669 (`iso_cat`), 0.2511 (mid); priced 90c+ set 0.2311, 0.2331, 0.2346, 0.2204.

Reading: isotonic removes the model's 1.7 pp overstatement on its own 90%+ picks (a real but small gain, z = −2.9), and that is all it does. It does not close the gap to the mid, and on legs the market prices at 90c+ it drags a roughly right model down by another 1–1.6 pp. Hit rate by selector: model ≥ 0.90 gives 92.4%, `iso` ≥ 0.90 gives 92.7% (4,705 legs), `iso_cat` ≥ 0.90 gives 92.9% (5,069 legs), mid ≥ 0.90 gives 94.1% (5,748 legs).

### 3.2 Reliability buckets (each score bucketed on itself)

| Bucket | `c`: n / hit / gap pp (SE) | `iso_cat`: n / hit / gap pp (SE) | mid: n / hit / gap pp (SE) |
|---|---|---|---|
| 0.90–0.93 | 2,820 / 90.2% / −1.40 (0.37) | 1,942 / 91.0% / −0.39 (0.65) | 2,645 / 92.3% / +0.75 (0.33) |
| 0.93–0.95 | 878 / 93.6% / −0.32 (0.82) | 2,072 / 94.0% / −0.16 (0.52) | 1,036 / 92.7% / −1.29 (0.75) |
| 0.95–0.97 | 549 / 96.0% / −0.05 (0.85) | 835 / 93.8% / −1.73 (0.89) | 1,167 / 96.4% / +0.59 (0.59) |
| 0.97+ | 1,677 / 94.3% / −3.32 (0.49) | 220 / 95.9% / −3.01 (1.29) | 900 / 97.9% / +0.33 (0.52) |

Walk-forward isotonic still overstates by 1.7–3.0 pp above 95%. The top of an isotonic map is a block fit on earlier dates, and that is where the model's overconfidence drifts most (CLA-100 found the same above 97% in live legs). The mid is within 1.3 pp in every bucket.

### 3.3 By sport and by leg class

| Slice (model `c` ≥ 0.90) | n | Hit | `c` claimed / gap (SE) | `iso_cat` claimed / gap (SE) | mid claimed / gap (SE) | Brier `c` / `iso_cat` / mid |
|---|---:|---:|---|---|---|---|
| NBA | 2,767 | 93.06% | 93.49% / −0.43 (0.47) | 93.43% / −0.37 (0.54) | 92.99% / +0.07 (0.46) | 0.0644 / 0.0645 / 0.0644 |
| NCAAB | 2,802 | 91.51% | 94.84% / −3.33 (0.62) | 91.97% / −0.46 (0.60) | 91.70% / −0.20 (0.50) | 0.0781 / 0.0772 / 0.0714 |
| NHL | 355 | 94.65% | 92.67% / +1.98 (1.75) | 91.32% / +3.32 (1.52) | 91.47% / +3.17 (1.64) | 0.0506 / 0.0513 / 0.0509 |
| `PROP_YES` (YES props) | 679 | 92.34% | 92.72% / −0.37 (0.54) | 92.96% / −0.62 (0.51) | 92.24% / +0.10 (0.54) | 0.0708 / 0.0708 / 0.0707 |
| `PROP_NO` (NO ceilings) | 2,443 | 93.49% | 93.59% / −0.09 (0.73) | 93.25% / +0.24 (0.78) | 92.98% / +0.52 (0.71) | 0.0606 / 0.0609 / 0.0606 |
| `LINE_yes` | 1,064 | 90.70% | 94.81% / −4.11 (0.87) | 90.21% / +0.49 (0.91) | 90.17% / +0.53 (1.16) | 0.0850 / 0.0835 / 0.0778 |
| `LINE_no` | 1,738 | 92.00% | 94.86% / −2.86 (1.25) | 93.05% / −1.05 (1.28) | 92.64% / −0.64 (1.08) | 0.0739 / 0.0733 / 0.0675 |

- **NBA props (floors and NO ceilings):** the production model already sits on the price, so there is nothing for a calibrator to fix (Brier identical to four decimals).
- **NCAAB lines:** the model overstates by 3–4 pp; isotonic repairs the level and recovers about 13% of the Brier gap to the mid (0.0781 → 0.0772 against 0.0714). CLA-183 measured about 9% for a flat cap. Same conclusion: use the price.
- **NHL:** legs ran above every score on 8 dates (+3 pp, SE 1.5–1.8); isotonic pulls the wrong way.

### 3.4 Dec 26 holdout and per-date folds

| Window | Set | n (games) | Hit | Brier `c` | Brier `iso_cat` | Brier mid |
|---|---|---:|---:|---:|---:|---:|
| Dec 10–25 | `iso_cat` ≥ 0.90 | 4,730 (497) | 92.77% | 0.0671 | 0.0669 | 0.0651 |
| Dec 26 | `iso_cat` ≥ 0.90 | 339 (19) | 94.40% | 0.0525 | 0.0528 | 0.0529 |
| Dec 10–25 | mid ≥ 0.90 | 5,418 (507) | 94.02% | 0.0581 | 0.0584 | 0.0557 |
| Dec 26 | mid ≥ 0.90 | 330 (19) | 94.55% | 0.0513 | 0.0515 | 0.0517 |

Dec 26 (NBA and NHL only) ran above price, so all three scores tie there; isotonic gained nothing on the one date it had not been tuned around.

Per-date table for the model 90%+ set (fold = test date; `ncal` = legs available to the fit):

| Date | ncal | n | Hit | `c` | `iso` | `iso_cat` | mid | Brier `c` | Brier `iso_cat` | Brier mid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Dec 10 | 8,529 | 621 | 92.8% | 93.5% | 91.9% | 93.2% | 92.5% | 0.0670 | 0.0674 | 0.0677 |
| Dec 11 | 10,682 | 150 | 88.7% | 94.2% | 92.5% | 92.5% | 91.3% | 0.1036 | 0.1025 | 0.0874 |
| Dec 12 | 11,125 | 1,041 | 92.2% | 94.3% | 92.3% | 92.4% | 92.4% | 0.0718 | 0.0710 | 0.0665 |
| Dec 13 | 14,172 | 366 | 91.5% | 94.5% | 92.5% | 92.6% | 91.6% | 0.0781 | 0.0780 | 0.0697 |
| Dec 14 | 15,204 | 15 | 86.7% | 93.6% | 91.5% | 90.7% | 78.2% | 0.1234 | 0.1175 | 0.1494 |
| Dec 16 | 15,267 | 749 | 92.5% | 94.2% | 92.3% | 92.5% | 92.5% | 0.0691 | 0.0684 | 0.0654 |
| Dec 17 | 17,650 | 250 | 92.0% | 94.1% | 92.3% | 92.5% | 92.2% | 0.0736 | 0.0751 | 0.0723 |
| Dec 18 | 18,465 | 455 | 91.9% | 94.2% | 92.3% | 92.7% | 92.4% | 0.0755 | 0.0745 | 0.0719 |
| Dec 19 | 19,865 | 41 | 85.4% | 94.3% | 92.0% | 90.6% | 88.4% | 0.1236 | 0.1224 | 0.1142 |
| Dec 21 | 19,989 | 442 | 92.5% | 94.0% | 92.2% | 92.6% | 92.0% | 0.0692 | 0.0693 | 0.0650 |
| Dec 22 | 21,448 | 672 | 92.4% | 94.8% | 92.4% | 91.9% | 92.3% | 0.0699 | 0.0691 | 0.0674 |
| Dec 23 | 23,115 | 578 | 92.2% | 93.9% | 92.3% | 93.3% | 92.6% | 0.0715 | 0.0717 | 0.0714 |
| Dec 25 | 25,051 | 182 | 96.2% | 93.3% | 91.9% | 93.0% | 93.0% | 0.0378 | 0.0378 | 0.0380 |
| Dec 26 | 25,712 | 362 | 95.0% | 93.4% | 92.1% | 93.0% | 92.7% | 0.0476 | 0.0479 | 0.0481 |

The mid has the lowest Brier on 10 of 14 dates.

### 3.5 EV selection: legs where the score exceeds the ask

This is the selection step of edge-nba and of any edge-versus-book engine. Tight quotes; gap is hit − ask.

| Ask floor | Score | τ | n | Dates | Hit | Mean ask | Claimed | Hit − ask pp (SE) | P&L per $1 staked (no fee) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 80c | `c` | 0.00 | 3,690 | 14 | 87.51% | 88.02% | 90.26% | −0.51 (0.60) | −$0.006 |
| 80c | `c` | 0.02 | 1,186 | 13 | 87.77% | 88.19% | 93.95% | −0.42 (1.08) | −$0.005 |
| 80c | `c` | 0.05 | 594 | 12 | 84.34% | 86.63% | 94.84% | −2.28 (1.50) | −$0.027 |
| 80c | `iso_cat` | 0.00 | 4,096 | 14 | 87.06% | 88.03% | 89.91% | −0.97 (0.54) | −$0.011 |
| 80c | `iso_cat` | 0.02 | 1,309 | 14 | 84.80% | 86.36% | 90.53% | −1.56 (1.31) | −$0.017 |
| 80c | `iso_cat` | 0.05 | 335 | 13 | 81.49% | 84.06% | 91.27% | −2.56 (1.56) | −$0.030 |
| 80c | rest (`iso_cat` < ask) | — | 8,591 | 14 | 89.58% | 90.57% | 86.90% | −0.99 (0.32) | −$0.011 |
| 90c | `c` | 0.00 | 1,499 | 14 | 93.33% | 93.02% | 94.87% | +0.31 (0.79) | +$0.003 |
| 90c | `c` | 0.02 | 487 | 12 | 93.02% | 93.08% | 97.65% | −0.06 (1.05) | −$0.001 |
| 90c | `c` | 0.05 | 192 | 12 | 90.10% | 91.71% | 98.25% | −1.61 (2.46) | −$0.018 |
| 90c | `iso_cat` | 0.00 | 1,444 | 14 | 91.90% | 92.84% | 94.00% | −0.94 (0.60) | −$0.010 |
| 90c | `iso_cat` | 0.02 | 248 | 13 | 88.71% | 92.85% | 95.83% | −4.14 (3.08) | −$0.045 |
| 90c | `iso_cat` | 0.03 | 108 | 13 | 87.96% | 92.43% | 96.19% | −4.46 (3.13) | −$0.049 |
| 90c | rest (`iso_cat` < ask) | — | 5,258 | 14 | 93.74% | 94.46% | 90.52% | −0.72 (0.31) | −$0.008 |

Raising the edge threshold lowers the realized result. At asks of 90c+ the isotonic-EV picks claim 95.8% and hit 88.7%. The selection finds the legs where the model is most wrong, not the legs where the market is.

By sport and class for `iso_cat` − ask ≥ 0.02, ask ≥ 80c:

| Sport | Class | n | Dates | Hit | Ask | Claimed | Hit − ask pp (SE) |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | `PROP_YES` | 395 | 12 | 86.08% | 87.98% | 91.38% | −1.91 (2.07) |
| NBA | `PROP_NO` | 98 | 10 | 87.76% | 87.34% | 89.82% | +0.42 (4.22) |
| NCAAB | `LINE_yes` | 195 | 12 | 84.10% | 85.35% | 90.09% | −1.25 (2.99) |
| NCAAB | `LINE_no` | 431 | 12 | 82.37% | 85.97% | 91.23% | −3.61 (2.06) |
| NHL | `PROP_NO` | 190 | 8 | 86.84% | 84.36% | 87.99% | +2.48 (1.82) |

The NHL points NO cell is the only positive one; CLA-173 and CLA-184 already carry it as a shadow cell (it ran above price on every score in December), so it is a sport-level run, not an isotonic result.

### 3.6 The production-style edge gate (`scripts/placer_gate.py`, rule 2)

`scripts/placer_gate.py:10-20` refuses a ticket when a leg's calibrated p is below fill ask + exact taker fee + 0.01, and line 10–11 forbids a market price as a stand-in for p. The file states it is not wired into the live scanner or auto-placer (lines 4–6). I emulated rule 2 on the tracked legs with the same fee formula (mean fee $0.0039 per contract at asks of 90c+, $0.0090 at 80–90c).

| Score | Set | Gate | n | Hit | Ask | Claimed | Hit − ask pp (SE) | Net per $1 after fee |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `c` | ask ≥ 90c | pass | 527 | 93.55% | 93.35% | 97.71% | +0.20 (0.97) | −$0.003 |
| `c` | ask ≥ 90c | fail | 6,175 | 93.33% | 94.18% | 91.66% | −0.85 (0.28) | −$0.013 |
| `c` | ask ≥ 90c | pass − fail | | | | | +1.05 (1.11) | |
| `c` | ask ≥ 80c | pass | 1,259 | 88.24% | 88.42% | 93.95% | −0.18 (1.04) | −$0.010 |
| `c` | ask ≥ 80c | fail | 11,428 | 88.83% | 89.90% | 87.90% | −1.07 (0.32) | −$0.019 |
| `c` | ask ≥ 80c | pass − fail | | | | | +0.90 (1.28) | |
| `iso_cat` | ask ≥ 90c | pass | 354 | 90.68% | 92.73% | 95.34% | −2.05 (2.42) | −$0.027 |
| `iso_cat` | ask ≥ 90c | fail | 6,348 | 93.49% | 94.19% | 91.04% | −0.70 (0.26) | −$0.011 |

Three facts for the pre-live audit:

1. With the production `cal_p`, rule 2 passes **no NBA leg at 90c+** (0 of 3,184) and 2 of 338 NHL legs; 525 of the 527 passers are NCAAB lines.
2. Passers claim 97.7% and hit 93.6%: a claimed 4.4 pp edge realized as +0.2 pp before fees and a small loss after.
3. Pass − fail is +1.05 pp (SE 1.11): the model's sign carries a little information, far short of its claim and not significant. As a leg-accuracy filter the gate is neutral.

This does not contradict the gate's purpose (it is an EV gate), but it means **a leg passing the edge gate is not evidence of a higher hit probability**. Parlay math should keep using `min(model, mid)` (CLA-184).

### 3.7 Recipe D: half-Kelly sizing and the risk-gate set

- **Half-Kelly on the EV-selected legs** (`iso_cat` − ask ≥ 0.02, ask ≥ 80c; $1,000 bankroll, non-compounding, $50 per-leg cap): the Kelly fraction (p − ask)/(1 − ask) is at least 10% on every selected leg, so half-Kelly stakes the $50 cap on all 1,309 legs: $65,450 staked, −$1,137.18 before fees (−1.74%), 11 losing days of 14, worst day −$561.65, best day +$639.59. Flat $10 stakes: $13,090 staked, −$227.44. Kelly sizing multiplies whatever error the probability carries; CLA-186 reached the same verdict.
- **Other gates in such an engine**, mapped to what is already measured (the OctagonAI gate list itself is unverified):

| Generic gate | Our measured counterpart | Status |
|---|---|---|
| Minimum edge against the book | §3.5, §3.6 | No hit-rate value |
| Liquidity / quote width | CLA-125: asks 8c+ wide overstate hits; keep under 5c | Already a rule |
| Correlation / same-game concentration | CLA-087 (cross-game dependence zero, same-player not); CLA-106 (61% of misses duplicated across tickets); `placer_gate.py:21-22` caps safe tickets at two legs per game | Already rules |
| Drawdown / daily loss stop | Tickets are placed before games start, so a same-day stop cannot change which legs hit | Bankroll control only |
| Kelly size > 0 | above | Rejected |

### 3.8 Top-16 one-leg-per-game slates (accuracy-slip proxy)

For each of 12 test slates with 16+ games, take the top 16 tracked legs by score, one per game; ties broken at random 300 times.

| Rank by | Slates | Mean leg hit (SD over tie-breaks) | Mean perfect slates (min–max) | Mean claimed joint | Realized all-hit share |
|---|---:|---:|---:|---:|---:|
| Ask | 12 | 98.0% (0.8) | 8.4 (4–12) | 81.6% | 70% |
| Mid | 12 | 97.5% (0.5) | 7.4 (5–9) | 70.3% | 62% |
| min(`iso_cat`, mid) | 12 | 96.7% (0.8) | 6.5 (4–9) | 49.6% | 54% |
| Model `c` | 12 | 95.0% (0.9) | 5.0 (3–8) | 76.7% | 42% |
| `iso_cat` | 12 | 94.6% (1.1) | 5.0 (2–8) | 61.3% | 41% |

Isotonic does not change the ranking quality of the model (a pooled isotonic map is monotone, so it cannot; the per-cell map reshuffles and is slightly worse). Price ranking gives about 2.6–3.4 more hits per 100 legs and 2.4–3.5 more perfect slates per 12. This reproduces CLA-183 and CLA-184 on a panel that now includes Dec 26.

### 3.9 Protected floors and NO ceilings on placed legs

Walk-forward isotonic on the **ask** of placed legs (36 test dates), pooled (`ia`) and per class with 200+ earlier legs (`iac`).

| Class | Ask band | n | Dates | Hit | Ask / gap pp (SE) | `iac` claimed / gap pp (SE) | Brier ask | Brier `iac` − ask (SE) |
|---|---|---:|---:|---:|---|---|---:|---:|
| All | 90c+ | 2,776 | 31 | 92.26% | 92.95% / −0.69 (0.51) | 93.54% / −1.29 (0.46) | 0.0710 | +0.0002 (0.0002) |
| `*PROT` YES | 90–95c | 215 | 5 | 84.65% | 92.32% / −7.67 (0.39) | 89.43% / −4.78 (2.15) | 0.1358 | −0.0021 (0.0017) |
| `*PROT` YES | 96c+ | 49 | 4 | 100.0% | 97.33% / +2.67 (0.40) | 99.20% / +0.80 (0.89) | 0.0008 | −0.0005 (0.0002) |
| Standard YES prop | 90–95c | 465 | 23 | 92.04% | 92.26% / −0.21 (1.22) | 93.34% / −1.30 (1.31) | 0.0726 | +0.0008 (0.0004) |
| Standard YES prop | 96c+ | 56 | 9 | 94.64% | 96.88% / −2.24 (2.68) | 95.62% / −0.97 (2.74) | 0.0514 | −0.0006 (0.0007) |
| NO ceiling | 90–95c | 1,342 | 22 | 92.77% | 92.33% / +0.44 (0.72) | 93.23% / −0.46 (0.81) | 0.0669 | +0.0004 (0.0002) |
| NO ceiling | 96c+ | 247 | 15 | 95.95% | 97.13% / −1.18 (0.91) | 96.97% / −1.02 (0.91) | 0.0387 | −0.0001 (0.0003) |
| Line YES | 90c+ | 159 | 16 | 88.05% | 92.53% / −4.48 (3.11) | 93.90% / −5.85 (2.93) | 0.1071 | +0.0008 (0.0010) |
| Line NO | 90c+ | 243 | 16 | 93.42% | 92.49% / +0.92 (1.31) | 93.94% / −0.53 (1.29) | 0.0614 | +0.0007 (0.0003) |

- **Protected star floors:** `*PROT` YES at 90–95c hit 84.7% against a 92.3% ask. A per-class isotonic learns part of it (claimed 89.4%) but is still 4.8 pp high and its Brier gain is not significant (5 dates). The existing rule (qualify `*PROT` YES only at 96c+, where placed legs are 49 of 49 here and 91 of 91 in CLA-184's later window) is stronger than any calibrator. `*PROT` remains mandatory on every YES player prop; this result says which `*PROT` legs to use, not whether to use the suffix.
- **NO ceilings:** calibrated at the ask (90–95c: +0.44 pp, SE 0.72 on 1,342 legs). Isotonic adds nothing. When a safer ceiling rung is at its exposure cap, the price data give no reason to step to a tighter rung on the same player; switch player.
- CLA-103's caution applies: placed legs are a selected sample, so none of these fits should be deployed as calibrators.

### 3.10 Tail-total and spread boosters

Per-source walk-forward isotonic on the research tail probability `q` (test rows with `q` ≥ 0.90; clusters are dates or weeks).

| Source | n | Clusters | Hit | `q` / gap pp (SE) | iso / gap pp | Brier `q` | Brier iso | Diff (z) |
|---|---:|---:|---:|---|---|---:|---:|---|
| mlb_A | 15,233 | 548 | 93.34% | 93.26% / +0.08 (0.30) | 93.66% / −0.32 | 0.0618 | 0.0619 | +0.0001 (0.9) |
| mlb_D | 17,673 | 548 | 93.24% | 93.70% / −0.46 (0.28) | 93.80% / −0.56 | 0.0626 | 0.0626 | +0.0000 (1.3) |
| mlb_F | 12,576 | 548 | 93.38% | 93.04% / +0.34 (0.30) | 93.40% / −0.03 | 0.0615 | 0.0616 | +0.0001 (1.6) |
| mlb_R | 25,394 | 548 | 93.67% | 93.75% / −0.08 (0.28) | 93.77% / −0.10 | 0.0588 | 0.0588 | +0.0001 (3.2) |
| nba_no_dog | 203 | 10 | 97.54% | 96.55% / +0.99 (1.14) | 95.80% / +1.73 | 0.0241 | 0.0251 | +0.0010 (3.4) |
| nba_no_fav | 206 | 10 | 96.12% | 94.87% / +1.25 (1.32) | 95.67% / +0.45 | 0.0365 | 0.0368 | +0.0003 (0.5) |
| nba_no_over | 221 | 10 | 95.93% | 94.86% / +1.07 (2.08) | 97.34% / −1.41 | 0.0391 | 0.0389 | −0.0001 (−0.1) |
| nba_yes_over | 219 | 10 | 98.63% | 95.29% / +3.34 (0.97) | 97.66% / +0.97 | 0.0149 | 0.0140 | −0.0009 (−1.5) |
| ncaab_no_dog | 3,980 | 32 | 97.81% | 97.44% / +0.37 (0.36) | 95.51% / +2.30 | 0.0207 | 0.0237 | +0.0030 (3.3) |
| ncaab_no_fav | 4,889 | 32 | 95.95% | 96.67% / −0.72 (0.39) | 95.91% / +0.04 | 0.0379 | 0.0381 | +0.0002 (2.5) |
| ncaab_no_over | 4,250 | 32 | 95.04% | 95.41% / −0.37 (0.51) | 94.20% / +0.83 | 0.0468 | 0.0475 | +0.0007 (2.6) |
| ncaab_yes_over | 4,536 | 32 | 95.83% | 95.69% / +0.15 (0.41) | 96.16% / −0.33 | 0.0391 | 0.0393 | +0.0002 (1.8) |
| ncaaf_no_ceiling | 2,637 | 13 | 96.21% | 95.03% / +1.18 (0.30) | 94.35% / +1.86 | 0.0359 | 0.0370 | +0.0012 (2.7) |
| nfl_SD | 13,728 | 286 | 96.43% | 96.46% / −0.03 (0.27) | 96.25% / +0.18 | 0.0338 | 0.0338 | −0.0000 (−0.3) |
| nfl_SF | 11,726 | 286 | 96.29% | 95.64% / +0.65 (0.27) | 95.48% / +0.81 | 0.0354 | 0.0356 | +0.0002 (3.6) |
| nfl_TC | 11,302 | 286 | 95.28% | 94.75% / +0.52 (0.28) | 95.50% / −0.22 | 0.0447 | 0.0447 | −0.0000 (−1.0) |
| nfl_TF | 7,076 | 286 | 93.82% | 93.79% / +0.03 (0.35) | 93.56% / +0.26 | 0.0576 | 0.0577 | +0.0000 (1.5) |
| nhl_no_over | 2,646 | 184 | 93.50% | 94.60% / −1.10 (0.57) | 94.35% / −0.85 | 0.0606 | 0.0608 | +0.0002 (1.0) |

`ncaaf_yes_floor` had too few earlier rows to fit. Isotonic is worse on 14 of 18 sources, significantly worse (z > 2) on 7, and never significantly better (best case NBA YES over, z = −1.5 on 219 rows in 10 date clusters).

Bucket check, raw `q`: MLB within 0.63 pp in every band; NFL within 1.0 pp; NCAAB within 0.48 pp; NCAAF runs 0.5–2.4 pp above claim; NHL NO-over runs 1.5–2.0 pp below claim from 0.93 up (331 rows at 0.97+ hit 95.5% against 97.5%, SE 1.2), and the isotonic version of that band is worse (173 rows claimed 99.97%, hit 94.8%). The line-relative tail tables are already calibrated; an added isotonic layer costs accuracy, as CLA-183 found for clipping and CLA-186 for Venn-Abers. Independent extreme tail-total and spread boosters keep their current tables.

### 3.11 Recipe B: closing-line value

Context: `scripts/clv_report.py:1-6` measures CLV of app-surfaced picks against sportsbook closes and excludes Kalshi from the close; it reads `master.db` (line 11), so I did not run it. The test below is the Kalshi-leg analogue, from files only: CLV = last pre-game mid − first quoted ask for the same leg.

| Set | CLV bucket | n | Hit | First ask | Last mid | Hit − first ask pp (SE) | Hit − last mid pp (SE) |
|---|---|---:|---:|---:|---:|---:|---:|
| All legs | ≤ −2c | 10,062 | 82.32% | 85.07% | 81.55% | −2.75 (0.34) | +0.77 (0.34) |
| All legs | flat | 14,343 | 84.37% | 84.88% | 84.35% | −0.52 (0.24) | +0.02 (0.24) |
| All legs | ≥ +2c | 1,307 | 80.49% | 74.74% | 78.50% | +5.75 (1.63) | +1.99 (1.63) |
| First mid ≥ 0.90 | ≤ −2c | 3,375 | 92.24% | 95.40% | 92.42% | −3.17 (0.38) | −0.18 (0.40) |
| First mid ≥ 0.90 | flat | 4,751 | 94.32% | 95.20% | 94.38% | −0.88 (0.34) | −0.06 (0.33) |
| First mid ≥ 0.90 | ≥ +2c | 27 | 88.89% | 92.07% | 95.43% | −3.19 (4.49) | −6.54 (4.39) |

CLV explains the result against the entry price and leaves nothing against the close: legs that lost 3.5c of price hit 2.8 pp below entry and 0.8 pp above the close. That makes CLV a sound **post-mortem** measure of entry quality (it is known only after the bet).

Does the model earn CLV? Model edge at first quote `e0` = `cal_p` − first ask, legs with first mid ≥ 0.80:

| Edge bucket | n | Mean claimed edge | Later mid move, c (SE) | Hit − first ask pp (SE) |
|---|---:|---:|---:|---:|
| `e0` < −5 pp | 2,988 | −10.2 pp | −0.11 (0.09) | −2.43 (0.53) |
| −5 to 0 | 9,607 | −1.1 pp | −0.07 (0.05) | −1.53 (0.36) |
| 0 to +5 | 3,820 | +1.2 pp | +0.20 (0.07) | −0.08 (0.72) |
| ≥ +5 pp | 577 | +7.7 pp | +0.23 (0.09) | −4.10 (1.69) |

Correlation of `e0` with the later move is 0.031 and with (hit − first mid) 0.006. A claimed edge of 7.7 pp is followed by a 0.23c move (3%) and a result 4.1 pp below the entry ask (all 577 legs are NCAAB). The SharpLab premise, that a model with real edge shows positive CLV, is a fair test and the production model fails it on Kalshi legs.

Walk-forward category CLV (cells with 100+ earlier legs and a mean earlier move of ±0.5c): the positive-CLV set is 109 legs on one date (no SE); the negative-CLV set (1,595 legs) moved −0.28c forward (SE 0.14) and hit −1.42 pp against the close (SE 2.14). No usable persistence. "Line shopping" has no Kalshi-leg analogue (one venue); CLA-188 audited the devig step that maps book lines to a fair price.

### 3.12 Recipe C: forward-only evidence gate and category auto-block

Rule RF1: at each date, block a category whose earlier legs number at least N and whose earlier mean (hit − price) is negative. RF2: block only when the earlier date-clustered z is −1 or lower. Evidence gate: allow only categories with N+ earlier legs and a non-negative earlier gap.

Tracked legs (category = sport × family × side, N = 100, price = last pre-game mid, 14 test dates):

| Price | Rule | n | Hit | Price | Gap pp (SE) |
|---|---|---:|---:|---:|---:|
| All | RF1 blocked | 9,022 | 84.22% | 82.73% | +1.48 (0.39) |
| All | RF1 not blocked | 9,399 | 82.58% | 82.86% | −0.27 (0.32) |
| All | RF2 blocked | 1,932 | 82.82% | 81.15% | +1.67 (0.82) |
| 90c+ | RF1 blocked | 3,069 | 94.72% | 94.11% | +0.61 (0.26) |
| 90c+ | RF1 not blocked | 2,679 | 93.28% | 93.37% | −0.09 (0.28) |
| 90c+ | RF2 blocked | 530 | 94.53% | 92.91% | +1.62 (0.85) |
| 90c+, Dec 26 only | RF1 blocked | 73 (8 games) | 98.63% | 93.14% | +5.49 (1.30) |
| 90c+, Dec 26 only | RF1 not blocked | 257 (19 games) | 93.39% | 93.09% | +0.30 (1.44) |

The block is wrong-way: blocked categories then beat their price, and the categories the evidence gate would allow ran slightly under it. Persistence check across 14 categories with 100+ legs in each half (split at Dec 13): correlation of first-half and second-half gaps −0.51; 4 of 14 keep their sign. Examples: NCAAB total YES −1.8 pp then +2.7; NBA assists NO −1.7 then +2.0; NCAAB spread YES +3.0 then −0.2; NBA points YES +0.1 then −2.7.

Placed legs (36 test dates, N = 30, price = ask at placement):

| Category grain | Price | Rule | n | Hit | Ask | Gap pp (SE) |
|---|---|---|---:|---:|---:|---:|
| Sport × class | all | RF1 blocked | 2,402 | 86.47% | 86.37% | +0.10 (0.78) |
| Sport × class | all | RF1 not blocked | 4,470 | 85.01% | 85.94% | −0.93 (0.56) |
| Sport × class | 90c+ | RF1 blocked | 1,044 | 93.10% | 92.93% | +0.18 (0.72) |
| Sport × class | 90c+ | RF1 not blocked | 1,732 | 91.74% | 92.96% | −1.22 (0.58) |
| Sport × family × side × PROT | 90c+ | RF1 blocked | 815 | 92.02% | 93.23% | −1.21 (0.98) |
| Sport × family × side × PROT | 90c+ | RF1 not blocked | 1,961 | 92.35% | 92.83% | −0.48 (0.53) |
| Sport × family × side × PROT | 90c+ | evidence-gate allow | 1,313 | 92.76% | 92.77% | −0.01 (0.55) |

By class at 90c+ (fine categories): `*PROT` YES blocked −5.31 (SE 1.08, 122 legs) against not blocked −6.13 (1.24, 142 legs), so the block does not separate them; NO ceilings blocked +0.57 (0.82, 500 legs, 94.0% hit) against +0.02 (0.79, 1,089 legs), so the block would have removed good ceilings; line YES blocked −10.5 (6.6, 61 legs on 7 dates) against −0.7 (2.8, 98 legs), suggestive but tiny. **RF1 and RF2 are rejected.** This agrees with CLA-116 (price alerts do not persist) and CLA-173 (cell veto blocks good legs).

**Thin history (the evidence-gate half of the recipe).** Placed legs by the number of earlier placed legs in the same sport × class cell:

| Earlier legs in cell | n | Dates | Hit | Ask | Gap pp (SE) |
|---|---:|---:|---:|---:|---:|
| 0 | 161 | 5 | 76.40% | 87.27% | −10.87 (5.21) |
| 1–9 | 71 | 5 | 80.28% | 80.07% | +0.21 (3.45) |
| 10–29 | 648 | 15 | 81.94% | 85.12% | −3.17 (1.58) |
| 30–99 | 422 | 18 | 82.94% | 83.22% | −0.28 (1.53) |
| 100–299 | 1,613 | 26 | 84.87% | 84.91% | −0.04 (1.24) |
| 300+ | 3,957 | 27 | 87.11% | 87.10% | +0.01 (0.52) |

| Cell grain | N | Subset | Thin n (dates) | Thin gap pp (SE) | Rest n | Rest gap pp (SE) |
|---|---:|---|---:|---:|---:|---:|
| Sport × class | 30 | all | 880 (18) | −4.31 (1.50) | 5,992 | −0.02 (0.53) |
| Sport × class | 30 | excluding `*PROT` YES | 548 (17) | −2.22 (1.25) | 5,744 | +0.17 (0.47) |
| Sport × class | 50 | excluding `*PROT` YES | 695 (20) | −2.54 (0.90) | 5,597 | +0.27 (0.48) |
| Sport × class | 30 | 90c+, excluding `*PROT` YES | 232 (11) | −1.30 (1.83) | 2,280 | −0.05 (0.51) |
| Sport × family × side × PROT | 30 | excluding `*PROT` YES | 1,343 (28) | −1.57 (0.95) | 4,949 | +0.38 (0.56) |
| Sport × family × side × PROT | 30 | 90c+, excluding `*PROT` YES | 523 (20) | −0.27 (1.05) | 1,989 | −0.13 (0.52) |

Of the 880 thin legs, 332 are `*PROT` YES (−7.75 pp), which CLA-171 and CLA-184 already explain by price band. Excluding them, new cells hit about 2 pp below their ask at N = 30 or 50 on the coarse grain (z = −1.8 and −2.8); the six N-and-grain settings I ran span z = −0.9 to −2.8 (N = 15 gives −2.4 pp, SE 2.7 on the coarse grain and −1.2 pp, SE 1.1 on the fine grain; N = 50 on the fine grain gives −0.7 pp, SE 0.8), and the effect is absent at 90c+. Within sport × class × month strata the thin-minus-rest contrast is −1.3 pp (coarse cells) and −2.1 pp (fine cells); I did not compute a standard error for the stratified figure. **Shadow flag only** (`NEW_CATEGORY`): the direction is consistent, the 90c+ evidence is null, and I chose N after seeing the bucket table.

### 3.13 Recipe E: order-book recording and shadow-fill replay

Homerun and the ayan-goel bot are execution simulators (resting-order fill probability, virtual market making). They produce no leg probability, so there is nothing to walk-forward for hit rate or calibration. Their one link to this brief is combo multiplier efficiency, and that is an RFQ process here, not a resting-order book: research workers may not create or accept RFQs, and the fill evidence on disk is already analysed (CLA-175: 235 real fills, same-game haircut model fails on real fills; CLA-176: full 1/ask credit only below 20x posted; CLA-177: add-on break-even `ask^slope`). A shadow-fill replay would need recorded L2 depth for the legs we combine; the files I could read hold top-of-book quotes only. **Not testable; no action.** The audit's own instruction stands: never put keys into third-party code.

### 3.14 Dabble 16-leg slips

780 graded test legs on 34 dates (NBA, NHL, NFL); `p` = the CLA-111 engine probability.

| Set | n | Dates | Hit | `p` claimed / gap pp (SE) | iso pooled gap pp | iso per-league gap pp | Brier `p` | Brier iso per-league − `p` (SE) |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| All test legs | 780 | 34 | 68.46% | 65.37% / +3.10 (1.98) | +4.72 | +4.41 | 0.2050 | +0.0118 (0.0031) |
| Engine `p` ≥ 0.80 | 99 | 11 | 91.92% | 87.99% / +3.93 (1.63) | +1.32 | +1.17 | 0.0737 | +0.0120 (0.0047) |
| Engine `p` ≥ 0.90 | 47 | 9 | 97.87% | 91.61% / +6.27 (2.21) | −2.13 | −0.20 | 0.0242 | +0.0044 (0.0073) |

Top 16 per date (26 dates with 16+ graded legs): ranked by engine `p` 294 of 416 (70.7%), ranked by per-league isotonic 295 of 416 (70.9%); 0 perfect slips either way, best 15 of 16 once. With under 800 legs the isotonic map is noise (Brier worse by 0.011–0.012, z about 3.5–3.8). Slips stay at exactly 16 legs; the lever remains the leg pool (CLA-088: unmodeled legs were the best; engine `p` ≥ 0.90 legs are 46 of 47), not a calibrator.

---

## 4. Verdict table

| Recipe | 90%+ legs | Protected floors (`*PROT` YES) | NO ceilings | Tail boosters | Dabble 16 | Combo multiplier | Pre-bet / post-mortem audit |
|---|---|---|---|---|---|---|---|
| A. Isotonic on `cal_p` | Reject (Brier +0.0028 against mid, z 3.7) | Reject (per-class fit still 4.8 pp high) | Reject (no change) | Reject (worse on 14 of 18) | Reject (Brier +0.012) | n/a | Reject |
| A. EV selection (p − ask ≥ τ) | Reject (−1.6 to −4.1 pp against ask) | Not testable on tracked panel | Reject (−1.7 pp, SE 3.2, 49 legs) | n/a | n/a | n/a | Use as a warning: large model-minus-ask gaps mark model error |
| B. CLV tracking | Not a pre-bet signal | same | same | n/a | n/a | n/a | **Shadow: add Kalshi-leg CLV to the post-mortem** |
| C. Category auto-block | Reject (wrong-way, +1.5 pp for blocked) | Reject (no separation) | Reject (blocks 94.0% ceilings) | n/a | n/a | n/a | Reject |
| C. Thin-history evidence gate | Null at 90c+ | Confounded with `*PROT` band effect | −4.2 pp on 213 thin legs (in the pooled −2.2) | n/a | n/a | n/a | **Shadow flag `NEW_CATEGORY`** |
| D. Edge gate + half-Kelly | Reject as accuracy filter; −$1,137 on $65,450 | n/a | n/a | n/a | n/a | n/a | Note for `placer_gate.py` users (§3.6) |
| E. Shadow-fill replay | n/a | n/a | n/a | n/a | n/a | Not testable from files | No action |

Overall: **REJECT** the section as a source of leg-probability or selection improvements. Two shadow fields and one audit note come out of it.

---

## 5. Implementable output

### 5.1 Feature definitions

| Field | Definition | Known when |
|---|---|---|
| `mid` | (best bid + best ask)/2 at the last quote before placement; valid only if ask − bid ≤ 0.05 | pre-bet |
| `p_price` | `min(cal_p, mid)` for parlay math and floor qualification; rank by `mid` (ties by ask) | pre-bet |
| `model_gap` | `cal_p − ask` | pre-bet |
| `MODEL_GAP_WARN` | `model_gap ≥ 0.02` and ask ≥ 0.80. Meaning: the model disagrees with the price upward; measured result −1.6 pp against ask (−4.1 at 90c+). Never a reason to add a leg | pre-bet |
| `cell` | sport × class, class ∈ {`PROT_YES`, `YES_PROP`, `NO_PROP`, `LINE_yes`, `LINE_no`} | pre-bet |
| `cell_prior_n` | count of our placed, graded legs in `cell` on dates strictly before the slate date | pre-bet |
| `NEW_CATEGORY` | `cell_prior_n < 30` and class ≠ `PROT_YES` | pre-bet |
| `clv_c` | 100 × (last pre-game mid − ask paid) for the leg's side, from the tracker log | post-game |
| `CLV_NEG` | `clv_c ≤ −2` | post-game |
| `cell_track_gap` | earlier mean (hit − ask) in `cell`; **logged only**, must not gate (anti-persistent) | pre-bet |

Thresholds: quote width 5c; `MODEL_GAP_WARN` 2c; `NEW_CATEGORY` 30 legs; `CLV_NEG` 2c. No probability is changed by any of these.

### 5.2 Prototype (Python; the `Iso` and `cs` pieces are the executed code in `CLA-196_scripts/cla196_wf.py`; the shadow writer below was not executed)

```python
import json, math, time

def price_prob(cal_p, bid, ask):
    """Probability used for parlay math: min(model, mid); None if the quote is wider than 5c."""
    if bid is None or ask is None or (ask - bid) > 0.0501:
        return None
    mid = (bid + ask) / 2.0
    return mid if cal_p is None else min(cal_p, mid)

def leg_class(leg):
    if leg["side"] == "yes" and leg.get("is_player_prop") and leg["ticker"].upper().find("PROT") >= 0:
        return "PROT_YES"
    if leg.get("is_player_prop"):
        return "YES_PROP" if leg["side"] == "yes" else "NO_PROP"
    return "LINE_" + leg["side"]

def shadow_row(leg, cell_counts, cell_gaps, slate_date):
    """leg: dict with sport, ticker, side, is_player_prop, cal_p, bid, ask.
    cell_counts / cell_gaps: built from graded placed legs dated strictly before slate_date."""
    cls = leg_class(leg)
    if leg["side"] == "yes" and leg.get("is_player_prop") and cls != "PROT_YES":
        raise ValueError("YES player prop without *PROT: not allowed on any ticket")
    cell = leg["sport"] + "|" + cls
    n_prior = cell_counts.get(cell, 0)
    gap = None if leg["cal_p"] is None else leg["cal_p"] - leg["ask"]
    return {
        "schema": "cla196_repo_recipe_shadow.v1",
        "logged_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "slate_date": slate_date, "ticker": leg["ticker"], "sport": leg["sport"], "side": leg["side"],
        "cls": cls, "cell": cell, "ask": leg["ask"], "bid": leg["bid"],
        "mid": None if leg["bid"] is None else (leg["bid"] + leg["ask"]) / 2.0,
        "cal_p": leg["cal_p"], "p_price": price_prob(leg["cal_p"], leg["bid"], leg["ask"]),
        "model_gap": gap,
        "MODEL_GAP_WARN": bool(gap is not None and gap >= 0.02 and leg["ask"] >= 0.80),
        "cell_prior_n": n_prior,
        "NEW_CATEGORY": bool(n_prior < 30 and cls != "PROT_YES"),
        "cell_track_gap": cell_gaps.get(cell),      # logged only, never a gate
        "prot_floor_ok": (None if cls != "PROT_YES" else bool(leg["ask"] >= 0.96)),
        "clv_c": None, "CLV_NEG": None, "result": None,   # filled by the post-mortem pass
    }

def postmortem_fill(row, last_pregame_mid, result):
    row["clv_c"] = None if last_pregame_mid is None else round(100 * (last_pregame_mid - row["ask"]), 2)
    row["CLV_NEG"] = None if row["clv_c"] is None else bool(row["clv_c"] <= -2)
    row["result"] = result
    return row
```

Pseudocode for the nightly job (shadow only; writes one file, changes no ticket):

```
for each ticket built today (Kalshi tickets keep Protected Picks enabled):
    for each leg: append shadow_row(...) to research/claude_architect/shadow/cla196_repo_recipe_shadow.jsonl
after grading:
    for each logged leg: postmortem_fill(row, last tracker mid before tip, result)
    weekly: table of (hit - ask) by MODEL_GAP_WARN, NEW_CATEGORY, CLV_NEG with date-clustered SE
```

Exposure rule carried into any consumer of these flags: if a flag or a cap removes a ceiling rung, replace it with a ceiling on a different player, never a tighter rung on the same player.

### 5.3 Shadow-output schema (`cla196_repo_recipe_shadow.v1`, one JSON object per placed leg)

| Field | Type | Note |
|---|---|---|
| `schema`, `logged_at`, `slate_date` | string | |
| `ticker`, `sport`, `side`, `cls`, `cell` | string | six core sports only |
| `ask`, `bid`, `mid` | number | dollars per contract |
| `cal_p`, `p_price`, `model_gap` | number or null | |
| `MODEL_GAP_WARN`, `NEW_CATEGORY` | boolean | pre-bet flags |
| `cell_prior_n` | integer | strictly earlier dates |
| `cell_track_gap` | number or null | logged, not a gate |
| `prot_floor_ok` | boolean or null | `*PROT` YES ask ≥ 96c |
| `clv_c`, `CLV_NEG`, `result` | number / boolean / 0–1, null until graded | |

### 5.4 Promotion criteria

Written after seeing the tables above, so they are forward criteria for new data, not pre-registered tests of this sample.

| Item | Promote if (on data after Dec 26, 2026) | Kill if |
|---|---|---|
| Isotonic layer on `cal_p` | 20+ new slate dates and 3,000+ tight legs at score ≥ 0.90; paired Brier (isotonic − mid) ≤ −0.0005 with date-clustered z ≤ −2; mid-ranked top-16 hit not higher than isotonic-ranked | Already failed (+0.0028, z 3.7). Do not re-test before `cal_p` itself changes |
| EV selection | Legs with (score − ask) ≥ 0.02 hit ≥ ask + 1.0 pp with a one-sided 90% lower bound above 0, on 15+ dates and 1,000+ legs, in at least two sports | Already failed |
| `NEW_CATEGORY` as a $ cap (not a veto) | 15+ new dates and 400+ flagged legs excluding `*PROT` YES; gap ≤ −2.0 pp with z ≤ −2; same sign in 3 of 4 sport groups; and a gap ≤ −1.0 pp at 90c+ | Gap above −0.5 pp on 400+ legs |
| Kalshi-leg CLV in the post-mortem | Ratio of (hit − entry ask) to mean CLV between 0.6 and 1.4 in the ≤ −2c bucket on 20+ dates (now 0.78 on 20 dates) | Ratio outside 0.3–1.7 |
| Category auto-block | Do not promote | Rejected: wrong-way on 9,022 legs and on the Dec 26 holdout |

Suggested cap if `NEW_CATEGORY` is promoted: at most $2 of ticket stake per slate on tickets carrying a flagged leg until the cell reaches 30 graded legs. That is a sizing rule in dollars, and it changes no probability.

---

## 6. Standing rules check

- Six core sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). The leaderboard line of the section (Polymarket wallets, mostly tennis and soccer) was not analysed.
- Every Kalshi parlay keeps Protected Picks enabled; `*PROT` stays mandatory on every YES player prop (the prototype raises on a YES player prop without it). §3.9 says which `*PROT` legs qualify (96c+), not whether to use them.
- Dabble slips are exactly 16 legs (§3.14).
- Exposure cap: switch player, never a tighter rung (§3.9, §5.2).
- Hit probability and calibration are the criteria throughout; EV appears only because two of the recipes are EV selectors, and they fail on hit rate.
- Stakes are in dollars.

## 7. Verified facts, hypotheses, and what I could not verify

**Verified in this run (numbers reproduced by the scripts in §8):** every table in §3.

**Verified by reading files:** the section text (`external_models_gap_audit_2026-12-23.md:52-57`); the heading-to-brief generator (`auto_replenish.py:117-129`); the placer gate rules (`scripts/placer_gate.py:1-22`); the CLV report definition and its database dependency (`scripts/clv_report.py:1-11`).

**Hypotheses, not established:**
- That new sport × class cells under-hit their ask by about 2 pp (z from −0.9 to −2.8 across six settings; null at 90c+; thresholds chosen after seeing the data).
- That line YES legs in blocked cells are worse (61 legs).
- That the positive pass-minus-fail of the edge gate (+1.05 pp, SE 1.11) reflects real model information.

**Not verified:**
- The contents of the six repositories (not fetched). The OctagonAI gate list is not on disk.
- `scripts/clv_report.py` output (it reads `master.db`; not run).
- `*PROT` YES legs on the tracked panel (it has none); the `*PROT` evidence is 264 placed legs at 90c+ on 5 test dates.
- NFL, NCAAF and MLB single-leg calibration under these recipes (no tracked legs; MLB off season). Those sports are covered only by tail tables and, for football, placed legs.
- The Dabble top-16 uses graded slip legs, not the full board.
- I cite earlier CLA findings (CLA-088, 100, 103, 106, 116, 125, 171, 173, 175–177, 183, 184, 186, 188) from their reports and extracts; I did not re-derive them here except where a table above repeats the measurement.
- Production files can change during a run; the line numbers refer to the files as read at about 02:13 PST on Dec 27, 2026.

## 8. Reproduction

All in `research/claude_architect/reports/CLA-196_scripts/` (Python 3.13, numpy and pandas only; run with `python3 -I`):

| File | What it is |
|---|---|
| `cla196_wf.py` | Main walk-forward: sections A (isotonic, EV, half-Kelly, top-16), B (CLV), C (auto-block, evidence gate), G (placed legs), E (tails), F (Dabble). Output `results.txt` |
| `cla196_followup.py` | Per-date folds, paired Brier tests, log loss, tie-robust top-16, thin-history breakdown. Output `results_followup.txt` |
| `cla196_gate.py` | Emulation of `placer_gate.py` rule 2. Output `results_gate.txt` |
| `wf_trk_iso.jsonl` | 18,448 tracked test legs with `ip` (pooled isotonic), `ic` (per-cell), `im` (isotonic of mid), `mn`, `ncal`, `cls`, `w` |
| `wf_plc_iso.jsonl` | Placed test legs with `ia`, `iac` |
| `wf_tails_iso.jsonl` | Tail test rows with `iq`, fold `f`, `ncal` |
| `wf_dabble_iso.jsonl` | 780 Dabble test legs with `ipool`, `ilg` |

Run order: `cla196_wf.py`, then the other two. The first script takes under a minute. Runner notes: a shell heredoc containing braces and quotes was refused, so scripts were saved with the file writer; `python3 -I` hides scikit-learn, hence the numpy isotonic class.
