# FBQ-780: Adding a safe leg on requote, payout jump and fee-adjusted growth

## Strongest counterargument first
- Archived receipts rarely link an original RFQ to a requote with one added leg. I found only **3 same-slate one-leg pairs with archived quotes on both sides**, all on **2026-12-03** (1 ET date).
- Market moves between quotes can mimic a payout change. In pair RDa->TFa one shared NHL leg moved 0.77->0.78; that move explains the entire -1.28% deviation from 1/ask. After adjustment, all 3 pairs have payout ratio ~= 1/added-leg ask.
- Two same-slate one-leg pairs (U16_TEIRXGR6S/D16_LIVE_HI, U17_WX5MU5Y62/D17_NFLTD15) have one side as a graded public leg list with **no archived quote**, so no payout ratio exists.
- With N=3 on a single date, I cannot test dependence on leg count or sport mix, run walk-forward folds, or report clustered CIs. Verdict: **INCONCLUSIVE**.

## Verdict and gates
- Verdict: **INCONCLUSIVE**; `EDGE=False`, `DEPLOYABLE_FIX=False`.
- No predictive model is claimed, so the dual-baseline Brier/log-loss and fee-adjusted positive-ROI gates do not pass; no EDGE or DEPLOYABLE FIX claim.
- F3 general `quote_time_log` + `results.jsonl` coverage: **56,700** legs, 28,490 tickers, 760 games, **18 ET dates** (Dec 2026, Nov 28-29 excluded; full F3 gate=True).
- F3 requote-pair date gate: **1 ET dates** (<15 required) => fail; INCONCLUSIVE.
- F1/F2 fixed split: no archived combo RFQ receipts exist before Oct/Nov 2026; F1/F2 linked requote pairs = 0. Historical real-vig `consensus_main` at ask>=0.90 has n=15 (<50); `translated_main_fair` (fair==ask synthetic) is banned and excluded (n=203,342 at >=0.90).

## Data and method
- Receipts read-only from `data/real_kalshi_combos.jsonl`: 2,131 lines parsed; 1,087 leg-bearing records; 300 records with archived `posted_mult` and leg list.
- Pair rule: same slate date, one leg-set is a strict subset of the other with exactly one added leg, both sides have archived `posted_mult`. Payout ratio = modified posted_mult / base posted_mult, compared with 1 / added-leg `side_ask`.
- Shared-leg drift adjustment multiplies expected ratio by product(base_ask/big_ask) over shared legs whose receipts show a price change.
- Exact Kalshi taker fee per $1-face contract: `ceil(7*p*(1-p))/100`. Expected log growth uses bankroll fraction b=0.01 per ticket, archived combo ask_joint as p_ask (not a naive leg product), and settled leg-grade outcomes for realized growth.

## Linked requote pairs (N=3, single date)
| date | pair (base->big) | legs | base posted -> big posted | added leg | ask | raw ratio | 1/ask | raw/(1/ask) | shared-drift adj | adj ratio/(1/ask) |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 2026-12-03 | MFa->MAa | 38->39 | 66.54->71.54 | KXNCAAMBTOTAL-26DEC03UCDNDSU-121 (yes) | 0.93 | 1.0751 | 1.0753 | 0.9999 | 1.0000 | 0.9999 |
| 2026-12-03 | MGa->MFa | 37->38 | 61.88->66.54 | KXNCAAMBTOTAL-26DEC03NIUGB-121 (yes) | 0.93 | 1.0753 | 1.0753 | 1.0000 | 1.0000 | 1.0000 |
| 2026-12-03 | RDa->TFa | 19->20 | 146.04->180.21 | KXNBAREB-26DEC03UTAPOR-UTAABAILEY19-8 (no) | 0.80 | 1.2340 | 1.2500 | 0.9872 | 0.9872 | 1.0000 |

### Buckets
- **leg count bucket:**
  - `10-19`: n=1, mean ratio/(1/ask)=0.9872, adjusted=1.0000, mean log-growth diff (big-base)=-0.00043885004763609924
  - `30-39`: n=2, mean ratio/(1/ask)=1.0000, adjusted=1.0000, mean log-growth diff (big-base)=-0.00018137445881041825
- **added-leg ask bucket:**
  - `0.90-0.95`: n=2, mean ratio/(1/ask)=1.0000, adjusted=1.0000, mean log-growth diff (big-base)=-0.00018137445881041825
  - `<0.85`: n=1, mean ratio/(1/ask)=0.9872, adjusted=1.0000, mean log-growth diff (big-base)=-0.00043885004763609924
- **sport mix:**
  - `mixed`: n=3, mean ratio/(1/ask)=0.9957, adjusted=1.0000, mean log-growth diff (big-base)=-0.00026719965508564526

## Expected log growth and settled outcomes
All 5 linked receipts were placed and lost on other legs (2 misses for 37-39 leg tickets; 6-7 misses for 20-leg tickets). The added safe leg hit in 2 of 3 pairs and missed in 1; in all 3 pairs the base ticket also lost, so adding the leg did not flip a winner.

| pair | base ask | big ask | fee(base/big) | quote all-in mult base->big | EV/$ at ask base->big | E[log g] base->big (b=1%) | settled y base/big | realized log g diff | base/big stake $ | base/big P&L $ |
|---|---:|---:|---|---:|---|---:|---|---:|---|---|
| MFa->MAa | 0.01503 | 0.01398 | 0.01/0.01 | 40.0->41.7 | -0.400->-0.417 | -0.00496->-0.00514 | 0/0 | 0.0 | 1.059/1.0589 | -1.059/-1.0589 |
| MGa->MFa | 0.01616 | 0.01503 | 0.01/0.01 | 38.2->40.0 | -0.382->-0.400 | -0.00477->-0.00496 | 0/0 | 0.0 | 1.0586/1.059 | -1.0586/-1.059 |
| RDa->TFa | 0.00685 | 0.00555 | 0.01/0.01 | 59.4->64.3 | -0.594->-0.643 | -0.00683->-0.00727 | 0/0 | 0.0 | 1.0566/1.0534 | -1.0566/-1.0534 |

- Unique linked tickets with stake: 5; total unique stake: **$5.29**; realized P&L: **$-5.29** (all tickets lost). Pair-row stake including the ticket repeated across two pairs: $6.35.
- Mean quote-level log-growth change (modified minus base, b=1%): **-0.00027**. Adding a safe leg at exactly 1/ask keeps gross probability/payout fair, but the 1-cent fee floor makes the lower-priced combo slightly worse: EV/$ and expected log growth fall.
- H2 result in this sample: where payout ratio equals 1/ask, the modified ticket has **lower** expected log growth after exact fees and only adds a failure point; no payout jump beyond 1/ask is observed.

## Multi-quote and requote inventory
- Records with `quotes_seen >= 2`: **33**; distribution: {'2': 1, '3': 10, '4': 11, '5': 2, '7': 1, '10': 1, '11': 4, '13': 2, '19': 1}.
- Receipts with multiple maker quote lists: `all_quotes`=2, `quotes`=3, `rfq_attempts`=15, `skipped_quotes`=8.
- RFQ ids with multiple archived record rows: **1** (same 14-leg set, not a leg addition); ticket_ids with multiple rows: 5 (none differ by one leg with both quotes).
- Multiple quotes mostly sit on the same RFQ/leg set and measure maker quote dispersion, not an added-leg requote; they cannot answer H1.

## F3 secondary check: do 90c+ single legs pay for their own risk?
- Source: real Kalshi quotes in `quote_time_log` joined to settled `results.jsonl`; real-vig Kalshi asks only; spread <=0.05; NBA DNP scalar rows excluded; Nov 28-29 excluded. Safe subset: 10,619 legs across 18 ET dates.
- This is a descriptive single-leg calibration check, not a combo-requote payout claim and not an EDGE claim.
| group | n | mean ask | hit rate | hit-ask | ROI (95% date-cluster CI) | E[log g] at ask | realized log g |
|---|---:|---:|---:|---:|---|---:|---:|
| overall | 10,619 | 0.9417 | 0.9297 | -0.0120 | -0.0231 (-0.0274, -0.0182) | -0.00011 | -0.00024 |
| ask bucket: 0.90-0.92 | 2,365 | 0.9050 | 0.8879 | -0.0170 | -0.0295 (-0.0414, -0.0174) | -0.00011 | -0.00030 |
| ask bucket: 0.92-0.95 | 3,589 | 0.9297 | 0.9206 | -0.0091 | -0.0204 (-0.0280, -0.0107) | -0.00011 | -0.00021 |
| ask bucket: 0.95-0.98 | 2,798 | 0.9595 | 0.9485 | -0.0109 | -0.0216 (-0.0290, -0.0131) | -0.00011 | -0.00022 |
| ask bucket: 0.98-1.00 | 1,867 | 0.9848 | 0.9721 | -0.0126 | -0.0228 (-0.0315, -0.0151) | -0.00010 | -0.00023 |
| sport: NBA | 4,222 | 0.9354 | 0.9237 | -0.0116 | -0.0229 (-0.0296, -0.0143) | -0.00011 | -0.00023 |
| sport: NCAAB | 5,760 | 0.9481 | 0.9359 | -0.0122 | -0.0232 (-0.0318, -0.0144) | -0.00011 | -0.00024 |
| sport: NHL | 637 | 0.9258 | 0.9137 | -0.0122 | -0.0237 (-0.0436, -0.0027) | -0.00011 | -0.00024 |
| chronological half: first_half | 4,333 | 0.9407 | 0.9271 | -0.0136 | -0.0248 (-0.0313, -0.0171) | -0.00011 | -0.00025 |
| chronological half: second_half | 6,286 | 0.9424 | 0.9316 | -0.0109 | -0.0219 (-0.0280, -0.0155) | -0.00011 | -0.00022 |
- Result: 90c+ legs at real Kalshi asks realize hit rates slightly **below** the ask, and exact 1c fees make expected and realized ROI negative. A safe leg priced at 0.90+ does not pay for itself as a standalone taker buy, consistent with H2's caution.

## F1/F2 historical coverage
- `fs_parlay_legs.parquet` real-vig `consensus_main` at ask>=0.90 (excluding Nov 28-29): n=15 only; not enough for an F1/F2 ROI claim. `translated_main_fair` (fair==ask synthetic) rows=203,342 at >=0.90 are excluded per CoS-064 Guardrail 1.
- No historical RFQ requote receipts exist, so fixed F1/F2 chronological walk-forward is not populated; verdict remains INCONCLUSIVE.

## Feature discovery
- Candidate variables defined: leg-count bucket, added-leg price bucket, sport mix, same-event overlap, shared-leg quote drift.
- Walk-forward OOS and BH/Holm correction are **not possible** with 3 pairs on 1 ET date; reported INCONCLUSIVE rather than a null/no-edge claim.

## Guardrails
- Read-only replay; no RFQs sent; no orders or trading APIs; no DB writes; no credentials read.
- No maker-ROI claim (no fill-conditional maker simulation used).
- Real Kalshi asks / archived RFQ combo ask used; synthetic `translated_main_fair` excluded; no naive independent leg-product combo baseline.
- Per FBQ-667 hygiene, no large raw OOS prediction dump is retained (verdict INCONCLUSIVE); only the compact 6-ticket linked-pair CSV is kept.

## Artifacts
- Script: `research/freebuff_runs/fbq780_strat_safe_leg_requote_payout_jump.py`
- JSON: `research/freebuff_runs/fbq780_strat_safe_leg_requote_payout_jump.json`
- Markdown: `research/freebuff_runs/fbq780_strat_safe_leg_requote_payout_jump.md`
- Linked-pair predictions: `research/freebuff_runs/fbq780_strat_safe_leg_requote_payout_jump_preds.csv`
