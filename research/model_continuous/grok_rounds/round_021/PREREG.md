# Round 021 PREREG — Kalshi combo markup measured from real fills on disk, then applied to round 020 bands
Written 2026-12-16 ~12:40 AM PT, before any markup value was computed or any round 020 ticket was re-scored. Paper only. No orders, no fetches. Blaine's 50x/100x/250x/500x/1000x and 50x-rollover remarks are ideas to test, not rules.

## Feasibility already checked (counts only, no markup values looked at)
- data/real_kalshi_combos.jsonl: 381 unique KXMVE combo tickers with a real fill (none flagged paper); 270 of them carry a placement-recorded ask on every leg (keys side_ask / ask / live_ask / ask_at_place), Oct 21 – Dec 12.
- Round 015's combo_markup.py repriced legs from forward_tracker and found only 6 usable combos (median 1.62, IQR 1.14–1.80); this round uses the placer-recorded leg asks instead, which cover far more combos.
- Dec 15 held-out (item 3): NOT scoreable from disk. round_017 quotes end at the Dec 14 PT slate (tips up to Dec 15 03:00 UTC); forward_tracker/log.jsonl has 5 rows with 26DEC15 tickers; there is no settled Dec 15 pool file. The only Dec 15 leg results on disk are the legs of Blaine's 5 real Dec 15 combos (a selected set, not a pool, and placement asks were not recorded). Dec 15 is not scored; nothing is fetched.

## Measurement (item 1)
Unit: one unique combo ticker with a real fill and every leg priced at placement.
- Fill price per contract, ex-fee: cost/contracts; else volume-weighted yes_price from fills; else stake/contracts (flagged). All-in: (cost+fee)/contracts or stake_allin/contracts.
- Leg ask: first of side_ask, ask_at_place, ask, live_ask present on the leg (values > 1 divided by 100). Must be in (0, 1).
- Markup M = price_exfee / prod(leg asks). Report n, geometric mean with date-clustered bootstrap 95% CI (4,000 reps, seed 21), median, IQR; same for all-in.
- Dose: OLS log M = a + b * n_legs, and log M = a + c * log(1/prod ask), with date-clustered bootstrap CIs.
- Subgroups: contains >=1 NHL assists NO leg vs not; legs from <=3 games vs >3 games; implied multiple <50x / 50–200x / >200x.
- Sanity: drop combos with M < 0.5 or > 5 as data errors (count reported).

## Application to round 020 (item 2)
round_020/tickets.csv, builds SA, SM1, SX, SL2 x bands 50/100/250/500/1000x. R = sum(hit)/sum(imp) (reproduces round 020). Markup for a cell = exp(a + b * mean legs of that cell) from the n_legs fit (PRIMARY). Secondary: pooled geometric-mean M; for SM1/SX also the NHL-assists-subgroup geometric mean. R_adj = R / M, CI from independent bootstraps (slate-clustered round 020 tickets x date-clustered combos, 4,000 reps). If a cell's mean legs exceeds the largest n_legs in the combo set, it is flagged EXTRAPOLATED.
- Rule per cell: SURVIVES if R_adj CI lower > 1; DEAD if CI upper < 1; else INCONCLUSIVE. Also report break-even markup = R point and R CI lower.
- Primary read: SA and SM1 at 250x, 500x, 1000x.

## Caveats stated up front
Placer-recorded asks may be minutes old at fill time; fills are Blaine's own builds (mostly not game-stacked high-alt NO); Kalshi's $0.001 minimum price tick caps resolution at 1000x; exposed data only. No ticket change from this round. Promotions: 0.
