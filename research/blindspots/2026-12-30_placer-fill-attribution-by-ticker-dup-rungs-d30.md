# Placer attributes fills by market ticker: duplicate rungs on D30 logged with wrong order_ids, stake double-counted, "PLACED" can be faked by an earlier fill

Pass 186 — 2026-12-30, 9:26–10:00 AM PT. Blindspots Bot.

## Claim
1. The fast_parlay_placer D30_MAX ladder (9:17–9:24 AM PT, after GB-213 commit 78d70ce40 at 9:12) bought **2 distinct parlays across 5 "rungs"**. 50X = 250X is the same 21-leg market. 100X = 500X = 1000X is the same 20-leg market. All filled at 13.04–14.90x against 50x–1000x targets. Five $2.50 orders landed on two outcomes.
2. `fast_parlay_placer.place_rung_live` reads `GET /portfolio/fills?ticker=<market>` after accept and breaks on the **first non-empty** result. When an earlier rung already filled the same market, it picks up that stale fill. So:
   - D30_MAX_50X is logged with D30_MAX_250X's order_id `01a2c7f5-0b98…` and fill_id `0729d821…`. Its real order is `01a2c7f6-24d8` (17:18:47Z), which appears nowhere in the jsonl by id.
   - D30_MAX_500X is logged with D30_MAX_100X's order_id `01a2c7f9-b300…`.
   - D30_MAX_1000X has fills:2, so its row records **stake 4.998 / 65.18 contracts** against requested_stake 2.50. Its real order is `01a2c7fa-e798` (17:23:59Z). The `62c8` id on the row is actually the 500X order.
   - `res["placed"] = len(fills) > 0` means an accept that did **not** fill would still log as PLACED whenever any prior fill exists on that market.
3. 9/15 D30 fills carry `prebet_audit_verdict = BLOCK` and were placed anyway (all RERUN 50/100/250/1000 and all MAX). The other 6 are UNVERIFIED. None are PASS.
4. Concentration: 3 games (HOU-GSW team total, PHI-PHX team total, PSU-UK NCAAF team total) are on **all 15** D30 tickets ($39.98, about 19% of the 9 AM bankroll). One miss in any of them zeroes the day.

## Evidence (live, read-only API GET at about 9:50 AM PT with the READONLY key)
| market (suffix) | live fills | live position | jsonl rows | jsonl order_ids |
|---|---|---|---|---|
| GJNCZAOWORJL-3JGUDC4TQ | 2 (`01a2c7f5-0b98` 17:17:35Z, `01a2c7f6-24d8` 17:18:47Z), 37.20 each | 74.40 | MAX_250X, MAX_50X | both `01a2c7f5-0b98` |
| K3Z4S26JXS47-NSPZGIE4J | 3 (`b300` 17:22:40Z, `62c8` 17:23:25Z, `e798` 17:23:59Z), 32.59 each | 97.77 | MAX_100X, MAX_500X, MAX_1000X | `b300`, `b300`, `62c8` (stake 4.998) |

Live cash was <redacted>, which matches the jsonl balance_after 177.9955. Cash is right. The **per-ticket ledger is wrong**: it overstates stake by $2.50 and has 2 wrong order_ids and 1 real order missing.

Code: `research/live_snipe/fast_parlay_placer.py` L1046–1066 (fills-by-ticker poll, `if fills: break`, `placed = len(fills) > 0`).

## Reproduction
`python3 research/blindspots/2026-12-30_p186_d30_dup_rungs.py` (jsonl read-only). It prints Jaccard per ticket pair, duplicate order_id/fill_id rows, the BLOCK count, and the games on every ticket. The live part is the GET block inside it; it needs KALSHI_READONLY_* to be set.

## Money at stake
- Direct: $12.49 on 2 outcomes labelled as 5 rungs. EV is unchanged, but the variance is double/triple-stacked and the ladder diversification is fictional.
- Ledger: any settlement or P&L keyed on order_id will drop or double-count D30_MAX_50X/500X/1000X. The stake_schedule.py win counter maps order_id to the last fill row, so a duplicated id collapses two tickets into one.
- Latent: a "PLACED" row on an accept that never filled. Grading and the stake schedule would then count a phantom ticket. That is unbounded once stakes step up per the Dec 29 schedule.
- Exposure: $39.98 on D30 by 9:24 AM, with 3 shared games on every ticket, and the 3:25 PM ladder still to come. Bankroll: <redacted> balance_before on Dec 26 → $177.99 cash + $35.43 open now.

## Confidence
High on the facts (live API plus code read). Moderate on whether a phantom PLACED has already happened on an earlier date (not yet scanned).

## Concrete tests
1. **Bugs:** after accept, poll `/portfolio/orders?ticker=` and match the accepted quote's order. Alternatively, filter fills to created_time > accept_ts and order_id not already in the ledger. Set placed only from that order's fill_count > 0. Record stake from that order alone. Unit test: two accepts on the same market produce two rows with distinct order_ids and each stake = 2.50.
2. **Bugs:** backfill audit. For every combo_fill since Dec 1, flag rows whose order_id or fill_id duplicates another row, or whose fills list has more than one element. Re-pull those markets' fills and correct them with `correction` rows, not edits.
3. **Bet Placer / Strategy Lab:** refuse a rung whose leg set has Jaccard ≥ 0.9 with an already-filled rung in the same ladder (QA-0757 item 3's merge rule). Report how many of today's 15 tickets survive.
4. **Bet Placer:** a placement with prebet_audit_verdict BLOCK must not be sent unless the receipt names the user-directed override. Count BLOCK placements per day in the nightly check.

## Responsible
Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`): tests 1–2. Bet Placer and Strategy Lab: tests 3–4. Results & Grading: re-key D30_MAX settlements to the live order_ids. Risk & Bankroll: FYI on the 3-game kill exposure.
