# SL-2 summary — IDEA-153, IDEA-154, IDEA-155

Written 2026-12-02, America/Los_Angeles. Paper only. No ledger or original result-file edits. No builder/placer change. Do not adopt the 0.90 floor. IDEA-154 was not run (RFQs are barred for this agent).

## IDEA-153 — Exp 115: audit ask_EV > 1.5 or < 0.1 (Exp 85 / 107 / 113, Nov 6–Dec 1)

Files: `exp115_idea153_extreme_ask_ev_audit.py` → `exp115_idea153_results.json` (candles cached in `exp115_cache/`).

Universe: 70 placed tickets in the Exp 107/113/110 sets with a complete ask product and night in 2026-11-06..2026-12-01. Seven tickets have stored or corrected ask_EV > 1.5 or < 0.1. Exp 85 does not compute ask_EV (it uses q_ask = prod of non-duplicate priced legs); no additional official ask_EV extremes come from that set. Dec 1 tickets in Exp 107 carry cal_EV, not extreme ask_EV.

All-in multiples were re-derived from the jsonl order row as `max_payout / stake`. Leg asks were rechecked against the receipt, the legs file, and Exp 73-style 1-min candles in the 30 minutes before fill.

### The seven

**DATA_ERROR (drop these ref_ids from Exp 107 / 113; they are not in the Exp 85 official ask_EV sense):**

- `kalshi_nov28_altgames800_52leg_addon_5000ct_20261128`. Stored allin 145.38506272326993 = parent receipt `payout_if_win` $700 / addon stake $4.8148. Jsonl order is 5000 contracts, allin **1038.4647337376423**. Stored ask_EV **0.04222411568034202** is spurious; corrected ask_EV **0.30160082628815726** (same haircut as the parent ticket’s 0.301588). Combined family settlement pnl −$5.4889 was also joined onto this addon (and onto the parent).
- `kalshi_nov28_GLonly60_63leg_addon_5555ct_20261128`. Stored allin 184.0013458384153 = parent $875 / addon stake $4.7554. Jsonl order is 5555.55 contracts, allin **1168.2613449972664**. Stored ask_EV **0.054149478111936114** is spurious; corrected ask_EV **0.3438058664283048**. Combined family settlement pnl −$5.4108 was joined onto this addon and the parent.

The same allin bug exists on two other Nov 28 addons that do **not** cross the 0.1 / 1.5 cut, so they are not in the drop list but should be fixed if those series are reused: `kalshi_nov28_eve_BIG_47leg_addon_2058ct_20261128` (stored EV 0.1134, corrected 0.5004) and `kalshi_nov28_eve_BIG_47leg_addon_882ct_20261128` (stored EV 0.2646, corrected 0.5004).

**REAL (do not drop):**

- `kalshi_nov27_NBA2DPROT_10leg_20261127`. ask_EV **7.0900916953254**, allin 1557.5337985172262, stake $0.9172, 10 legs, lost −$0.9172. Stake/fee/yes_price/contracts identity holds. Receipt `posted_mult` 219.68 equals 1/prod(asks). `fill_pct_of_posted` 7.587 is the raw 1666.67 / 219.68; all-in / posted is 7.090. Four makers quoted: 1666.67 raw (the fill, maker 91e827a3), 666.67, **208.33 (near posted)**, and a 1.0 junk quote. The 208.33 quote is the ordinary ~0.95 raw PCT; two other makers offered 3–7× posted. Candles: 6/10 found, mean |candle − stored ask| = 0 (the other four had no 1-min candle in the window). This is a real rich maker quote, not a unit error, and it is exactly the “~7× the product of leg asks” Ideas Bot flagged. No Exp 94/109 PCT supports a typical 7× fill; this one is a one-ticket outlier with a fair quote sitting on the same RFQ.
- `kalshi_nov27_T800_20261127`. ask_EV **0.0005045085235501741**, 96 legs, allin 1168.2367784670382, fill / posted 0.000505. Four makers, all short of posted (best 1168.3, others 6.0 / 2.1 / 1.3). Asks in [0.75, 0.96]. Candles 12/12, mean abs diff 0.0017, max 0.02.
- `kalshi_nov27_T400_20261127`. ask_EV **0.004274548336232037**, 68 legs, allin 389.4390441474281, fill / posted 0.00427. Makers 389.5 / 4.2 / 1.3. Candles 13/13, mean abs 0.0023, max 0.01.
- `kalshi_nov27_NBAPRA_highalt_20261127`. ask_EV **0.008368771404049282** from prod(receipt legs)×allin (Exp 113); Exp 107 used stored `market_joint` and reported 0.006525200653634712. Both << 0.1. Receipt prod / stored joint = 1.2825 (~0.37% per leg over 68 NO legs) — a snapshot gap between `market_joint`/`posted_mult` 286440.47 and 1/prod(current legs) 223340, not a unit error. Two makers both quoted 2000 raw / 1869 allin, matching the fill. Candles 15/15 sampled, mean abs diff 0.
- `kalshi_nov21_T5_20261121`. ask_EV **0.04080342868581291**, 52 legs, allin 491.92837465564736, fill / posted 0.0408. Five makers, all short (491.9 / 72 / 10.8 / 6.7 / 1.9). Candles 11/12, mean abs 0.0009, max 0.01.

These four long tickets are the known long-parlay PCT haircut (Exp 94/109 medians well below 1, max ~0.92). Fee identities hold.

### Headlines after dropping the two error addons (labeled; original files untouched)

Exp 113 **confirm does not move** (the errors are on barred Nov 28):

- MKTCAL proxy confirm: still blocked 16 / kept 11, realized blocked −$19.5306, kept −$1.802, 2 wins kept, 0 removed. NBA2DPROT remains a kept HP ticket at proxy 6.515 / ask_EV 7.090.
- ask_EV comparator confirm: still blocked 17 / kept 10, realized blocked −$20.528, kept −$0.8046.

Exp 113 barred Nov 28–29, after the drop:

- MKTCAL: n 29→27, blocked 24→22, stake blocked $34.0676→$24.4974, realized blocked −$55.8057→**−$44.9060**. Kept unchanged (n=5, −$4.6827). The $10.8997 shrink is the two combined-family pnls (−$5.4889 and −$5.4108) that had been double-counted on the addons.
- ask_EV comparator: n 29→27, blocked 25→23, stake blocked $35.0117→$25.4415, realized blocked −$56.7498→**−$45.8501**. Kept unchanged.

Exp 107 confirm also does not move. A floor-only reconstruction (the published Exp 107 arm also has a $0.15 burn cap, so these are labeled) has confirm n=30 unchanged; barred Nov 28 n 19→17, realized blocked −$48.2247→−$37.325 (same combined-pnl effect). Do not treat the floor-only reconstruction as a replacement for the published cap+floor numbers.

**Verdict: ALIVE_ERRORS_FOUND_OTHERS_REAL, high confidence.** Two addon allin_mult values are data errors and should be dropped (or recomputed from the jsonl order). The 7.09 10-leg ticket and the four tiny long tickets are real. Do not adopt the 0.90 floor. Confirm headlines are unchanged.

IDEA-56 on the seven extremes: date_min=2026-11-21, date_max=2026-11-28, n_days=3, n_games=85, TOO SHORT.

## IDEA-155 — Exp 116: RFQ/requote fields + candle backfill of the 30 Exp 114 missing rounds

Files: extension of `exp110_idea148_receipt_field_spec.md`; `exp116_idea155_rfq_candle_backfill.py` → `exp116_idea155_results.json` (new candles in `exp116_cache/`). No live tool change.

The 30 of 98 ex-barred Exp 114 rounds (feature histogram: 26 no_legs, 4 hours_to_first, 1 min_ask) are 29 Market Scout rows plus one Nov 27 c1 declined T400. All 29 MS rfqs already exist in `safe_leg_requote_log.jsonl` with tickers and `ts_pt`; 26 of them store `legs` as a list of ticker strings, which Exp 114’s indexer skipped (`ms_summary_only`). Three later Dec 1 rows have dict legs with `live_ask`, `side`, and tip=`6:00 PM PT`; Exp 114’s kickoff parser required a weekday and month, so hours_to_first was missing even though the tip was present.

Recovery (declared before scoring): (1) same-rfq / neighbor dict legs within 10 minutes, with the tip parser extended to `6:00 PM PT` + the round’s date; (2) a receipt or legs file only when n_legs matches the RFQ; (3) Exp 73 candle rule (last valid 1-min candle in the 30 minutes before quote time; YES ask close, or 1−YES bid for NO), using `exp73_cache` first and writing new GETs only to `exp116_cache/`.

**Counts:**

- 30/30 have a ticker list and a quote timestamp, but one ticker list is the wrong ticket (below).
- **20/30 fully recoverable** on the best path (neighbor / same-rfq dict asks within 10 minutes + extended tip parse).
- **17/30 fully recoverable from Exp 73 candles alone** (every ticker has a candle ask, hours_to_first is known, side is confirmed). 12 more are candle-partial (typically 7–11 of 8–12 tickers found).
- **9/30 partial** on the best path (mostly Dec 1 V- and H250-series rounds whose candles were incomplete and whose tickers did not all appear on a neighbor dict row).
- **1/30 not recoverable:** c1 / declined `96e89da4-ad8d-49fe-a6d5-930036f172d4` (Nov 27 T400, declared 36 legs, posted 710.60). The declined receipt and c1 point at `kalshi_nov27_T400_legs.json`, which is the later **placed** 68-leg T400 (posted 91106, different rfq `d4332786-…`). Per-leg asks for the 36-leg RFQ were not stored.

IDEA-56 on the 30: date_min=2026-11-27, date_max=2026-12-01, n_days=3, n_games=27, TOO SHORT. On the 20 fully recovered: date_min=2026-11-30, date_max=2026-12-01, n_days=2, n_games=13, TOO SHORT.

**Verdict: RECOVERABLE_COUNT_REPORTED, high confidence.** The receipt spec is extended. This does not rerun the Exp 114 regression and does not adopt a mix rule.

## IDEA-154 — not run

News-latency RFQs, Ideas Bot 2/10 confidence. RFQs are barred for this agent. Not started; no Exp number used.

## What was not done

No live/builder/placer change, no construction gate, 0.90 floor not adopted, ledger and original Exp 85/107/113/114 result files not edited, `research/NEGATIVE_RESULTS.md` not touched, no push.
