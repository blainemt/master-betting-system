# Desk check: `CLA-772_scripts/cla772_live_fill_gate.py` (163 lines, unexecuted)

CLA-806 fork of worker 5, Dec 28, 2026. Read only. `python3` is refused in this runner, so nothing was executed. Line numbers refer to the file as it stood at about 11:50 AM PT. I checked the code against the CLA-772 report (§7.2 thresholds, §7.4 pseudocode, §7.5 schema) and against the real row shapes in `CLA-740_scripts/tk740.jsonl` and `CLA-765_scripts/l765.jsonl`. Vocabulary checks were run with inline jq on those two files.

Hand checks of the two asserts (lines 162–163):
- `r_hat(1000, 66)` = exp(0.839 − 0.398·6.9078 + 0.184·4.1897) = exp(−1.1394) = **0.320**. Passes.
- `r_hat(100, 44)` = exp(0.839 − 0.398·4.6052 + 0.184·3.7842) = exp(−0.2976) = **0.743**. Passes.

The fill model, the R1 cents comparison and the `is_prot_yes` suffix test are correct as written. The defects below sit around them.

## A. Wrong verdict or wrong output (fix before any shadow run)

| # | Line | Defect | Fix |
|---|---|---|---|
| A1 | 130–131, 154–156 | `R4_EXPECT_SHORT_FILL` (r_hat < 0.50) and `RFQ_THIN_SHADOW` (line 145) are appended to `acts`, and `or acts` then turns the ticket into REBUILD. In the spec, FH is a **label** (`EXPECT_SHORT_FILL`) and DP is a shadow label. The §7.5 example shows `ticket_actions:["RFQ_THIN_SHADOW"]` with verdict `OK`, which the code cannot produce. In the §3.3 table every ticket of 250x or more has r_hat ≤ 0.53, so nearly every big ticket would REBUILD. | Keep a separate `ticket_labels` list for `EXPECT_SHORT_FILL` and `RFQ_THIN`. REBUILD only on F2′, R5 and W3 (plus the leg actions R1/R2/R7/L1/L2/P1). Rename the code to `FH_EXPECT_SHORT_FILL`: R4 is the post-fill realized-ratio rule. |
| A2 | 133 | The Jaccard is taken over every ticket in `wave`. If the caller passes the full wave including `t`, then `jm` = 1.0 and R5 fires on every ticket. The spec says "earlier wave tickets". | Pass only earlier tickets, or skip `w.tag == t.tag`. Add a test for this. |
| A3 | 84, 93, 149 | If `game_state` is `"in"` but `start_ts` is None, `live_min` is None and **L3 never fires**. With `session_live_request=True` (line 149), a live *PROT YES leg in its first 20 minutes would pass. In `l765`, the lead is null on 2,310 of 10,953 legs. | When the game has started and the live minute is unknown, treat it as inside the block window (fail closed). |
| A4 | 146 | `p_c` can go to 0 or below after the steam reprice (mid + move). Then `p_ticket` goes negative, or 0 for a whole ticket. There is a top clip at 0.999 but no bottom clip. | Clip to [0.01, 0.999], the same as the CLA-772 q8 convention. |
| A5 | 150–157 | The output is missing the schema field `r_realized`. There is no grader hook, and the realized-fill R4 rule (fill/posted < 0.50 → re-quote at most twice) is not implemented. | Add `r_realized: None` and a `post_fill(row, net_fill_mult)` that sets it and adds `R4_REQUOTE` when it is under 0.50. |
| A6 | 110 | `p_leg_c` is a float, because `mid_c` returns (ask+bid)/2, for example 95.5. The spec and schema use integer cents. A 95.5c mid on a *PROT YES leg is correctly < 96, but downstream readers that expect an int will break. | Floor to an int after the memory and steam mins: `p_leg_c = math.floor(p_c)`. Floor, not round, so the price can only go down. |

## B. Crashes and null handling on the real inputs

| # | Line | Defect | Fix |
|---|---|---|---|
| B1 | whole file | **There is no adapter from the on-disk rows.** `Leg` needs `series`, `player_game`, `quote_ts`, `ask_c` (int cents) and `game_state`. The real rows look like this: tk740 has `l` = "TICKER:side", `a` as a probability (0.95), `prot`, `s`, `pt`, `tip`; l765 has `tk`, `sd`, `a`/`b`/`mid`/`p2` as probabilities, `lead` in minutes (negative = live) and `age`. Passing `a` straight in as `ask_c` gives posted = 1/Π(0.0095) and every leg fails R1 and S1. The brief asked for features computed from data on disk, and the port cannot run on any of it. | Add `leg_from_l765(row, now)` and `ticket_from_tk740(row, legs)`. They should: convert `round(a*100)`, set series = `tk.split("-")[0]`, set `start_ts = now − 60·(−lead)` when `lead` exists, set `quote_ts = now − 60·age`, and leave `game_state = "pre"` only when lead > 0. |
| B2 | 85 | `quote_ts` is typed as float, but `age` is null on 6,579 of 10,953 l765 rows. A None `quote_ts` raises a TypeError. | `if leg.quote_ts is None or age > 30: P1`. Label the leg `NO_QUOTE_TS`. |
| B3 | 124–125 | A leg with `ask_c` = 0 raises ZeroDivisionError. Ask is null on 368 of 10,157 tk740 legs and 1,472 l765 rows; an adapter that defaults null to 0 crashes. Eleven legs have `a` = 1.0, which gives 100c. | Validate 1 ≤ ask_c ≤ 99 and refuse the ticket (`MISSING_ASK`) when any ask is null. |
| B4 | 128 | `target_mult` of 0 or None either always fires F2′ or raises a TypeError. tk740 rows have no target field, so a replay has no target unless it is parsed from the label (for example `D26_PROT_250X` → 250). | Make it `Optional[float]`, skip F2′ with label `NO_TARGET` when it is missing, and parse the target from the tag in the adapter. |
| B5 | 87 | L1 fires whenever `inj_feed_ts` is None. In any historical replay that is every leg, so every ticket becomes REBUILD and the verdict carries no information. The same applies to P1 (B2). | Use a three-state result: put missing-timestamp cases under `labels` (`NO_INJ_FEED_TS`) when `replay=True`, and keep fail-closed only for live shadow runs. |

## C. Classification and spec mismatches

| # | Line | Defect | Fix |
|---|---|---|---|
| C1 | 72 | The suffix test is correct (all 12 l765 PROT series end in `PROT`). But nothing derives `series` from the ticker, and a caller that passes the full ticker gets False every time, because tickers end in the strike. **The Protas trap is live in the inputs:** tk740's own `prot` flag is true on 9 legs (8 tickets) of `KXNHLPTS`/`KXNHLAST` for players named Protas. All 9 are NO-side, so CLA-772's `np96` is unaffected, but its `nprot` is inflated by 9. | Derive the series in the adapter. Never use tk740 `prot`. Add a test with `KXNHLPTS-26DEC03WSHEDM-WSHAPROTAS21-2` (YES and NO): it must return False. |
| C2 | 81 | NCAAB is detected only by `sport == "ncaab"`. Spec R2 says series prefix `KXNCAAMB`/`KXNCAAB`. Observed series: KXNCAAMB1H, KXNCAAMB1HTOTAL, KXNCAAMBGAME, KXNCAAMBSPREAD, KXNCAAMBTOTAL. A leg with a missing or mislabelled sport would slip through. | `sport == "ncaab" or series.startswith(("KXNCAAMB", "KXNCAAB"))`. Watch for future women's series (`KXNCAAWB`); flag them as out of scope. |
| C3 | 104 | R1 uses the memory/steam-adjusted **mid**. That matches the evidence class (l765 `r96` is p2 < 0.96, and 203 r96 rows have ask ≥ 0.96). But tk740 `np96`, which CLA-772 used in the fill-state table, is **ask** < 0.96. The two classes differ. This is not a code bug, but the report should say which one the gate uses. | Keep the mid basis. Document that `np96` (ask) is not the gate class. |
| C4 | 108 | S1 tests `ask_c < 95`. The evidence (q7) used placer mid `p2 < 0.95` and excluded NCAAB. In-band asks of 95 with a 94 mid fall out. | Use `mid_c < 95` (or p2) to match the evidence, or note the difference explicitly. |
| C5 | 99–101 | The steam reprice is applied to every leg. §7.3 says SH is an active reprice only on game-line and tail-total legs, and only a label on *PROT legs. No *PROT sharp feed exists today, so this is latent. | Gate the reprice on `cls in {GAME_LINE..., TAIL_TOTAL_NO, ALT_SPREAD_NO, SPREAD_YES, MONEYLINE_*}`. Otherwise label `STEAM_AGAINST` only. |
| C6 | 93 | L3 matches `cls == "ALT_SPREAD_NO"`. That matches l765 vocabulary, but tk740 legs use `line_no`/`line_yes`/`prop_no`/`prop_yes`. A tk740 adapter therefore never flags alt-spread NO. | Classify from the series (`*SPREAD` + side no) in the adapter, not from `cls`. |
| C7 | 136–138 | W3 flags duplicate YES `player_game` but does not say which leg to keep ("keep the safest one"). It also needs `player_game`, which the rows do not carry (tk740 has `pl` plus the game token in the ticker). | Build `player_game` = game token + normalised player in the adapter. Report the leg to keep as `argmax p_leg_c`. |
| C8 | 141–143 | `rfq_quotes` are treated as YES prices in probability units. The CLA-772 receipts (q4) hold gross payout multiples. Passing payouts, or prices in cents, inverts `best_x`. | Accept `rfq_payouts_x` (gross multiples), set best = max, and compute best/second = sorted desc [0]/[1]. |
| C9 | 24 | The comment says thresholds come from "report section 6.2". They come from §7.2 (§6.2 is the class-gap table). | Fix the comment. |
| C10 | 128 | F2′ only labels the ticket. The spec says "trim legs (weakest-calibrated class first)". That is acceptable for shadow use, but the class order is unstated. | Emit `trim_order` = legs sorted by class gap (A, D, then lowest p_leg_c). |

## D. Tests

| # | Line | Defect | Fix |
|---|---|---|---|
| D1 | 160–163 | There are only two asserts, on the fill formula, and they sit under `__main__`. There are no tests of `leg_checks`, the verdict precedence, the Protas trap, the NCAAB prefix, Jaccard self-inclusion, a missing start time while live, or null asks. | Add a unittest file with at least: a Protas YES leg (expect not PROT); a `KXNCAAMBTOTAL` leg with sport blank (expect R2); a *PROT YES at a 95.5 mid (expect R1, `p_leg_c` 95); the same at 96 (no R1); in-play with no start and a session live request (expect BLOCK); a ticket alone in its wave (Jaccard 0); r_hat < 0.5 alone (verdict OK, label only); steam −5 on a 3c mid (p clipped, no negative product); a null ask (MISSING_ASK, no crash). |
