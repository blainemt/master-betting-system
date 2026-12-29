# Large-parlay (MVE combo) pricing vs the product of single-leg asks

**Written:** Tuesday, December 1, 2026, ~8:15 PM PT. **Author:** Kalshi Market Scout, for Blaine ("a way to win large Kalshi parlays").
**Prereg (frozen and committed 7:35 PM PT, before any new ratio):** `prereg_2026-12-01_large_parlay.md`.
**Two samples (read this first).** The prereg did not say how to treat legacy log rows. 
- **Broad sample = every RFQ round that has a posted multiple, legs and a best quote: 188 rounds, Nov 29–Dec 1** (Codex's first pass had 192 incl. 4 Nov 28 rounds and agreed on the headline numbers; Codex then overwrote it). Reproducible from `large_parlay/build.py` + `an*.py` (+ `rounds_dataset.json`). Numbers marked **[Broad]**.
- **Strict sample = Codex's final rerun: 94 rounds** that have a verifiable RFQ clock time and quote age (it dropped legacy "best quote only" summary rows, which include nearly all of the Nov 29 1 AM NFL 750x–1,000x quotes). `large_parlay/codex_REPORT.md`, `codex_results.json`, `codex_score.py`. Numbers marked **[Strict]**.
Where the two disagree I say so. Heavy scoring was done by Codex (queue entry in `research/codex_manager/CODEX_WORK_QUEUE.md`); my cross-check and POST-HOC cuts are `large_parlay/an*.py`. 
**Data:** `research/bankroll_scaling/safe_leg_requote_log.jsonl` (280 lines, last write Dec 1 5:44 PM PT), `data/real_kalshi_combos.jsonl`, leg files, `fills.json`. No other RFQ log with per-RFQ legs plus maker quotes exists under `research/`. Sweep 2 finding 7 (withdrawn) not used.

## Bottom line

1. **No tradeable gap.** Of 188 broad / 94 strict RFQ rounds, no cell passes the LP6 gate (maker pays at least the ask-product payout after fee, CI lower bound ≥ 1, ≥ 20 rounds, ≥ 2 days, no dominant tag). Confidence: moderate that none exists in this data; **low** for the market as a whole (3–4 calendar days of real RFQs; Nov 29 holds 157 of 188 broad rounds).
2. **What a $1 ticket at 750x–1000x must beat.** At a 750x quote ($1 all-in): 700.99 contracts, fee $0.0653, break-even true probability 0.001427 = **1.070x the maker's price**. At 1000x: 934.64 contracts, fee $0.0654, break-even 0.001070 = 1.070x. The fee is ~6.5% of a $1 stake at any quote from 50x to 1500x (it is 7% of premium on the low-price curve). $5 stake gives the same ratios.
3. **Versus the product of leg asks** (the best available "fair"), observed quotes of ≥ 750x pay a median **41% of the ask-product payout after fee** [Broad: 43 rounds, all Nov 29, CI 0.385–0.451, best single round 0.946; 41 of the 43 are the Nov 29 1 AM NFL session]. The true joint probability must be **2.44x the product of asks** to break even (≥ 1000x: 25 rounds, net 0.392, 2.55x). [Strict: only 2 rounds ≥ 750x, net 0.744, 1.45x, insufficient.] Confidence: low (one day, one session).
4. **The markup tracks the ask-product payout size, not leg count, in this data (POST-HOC, Broad sample only [Scout]).** Spearman(posted payout, PCT) = −0.67 (95% CI −0.76 to −0.55). Inside posted-payout buckets, leg count has a *positive* relation with PCT (+0.21, CI 0.04–0.36). Leg count and payout size co-move, so sweep 1 finding 3 ("markup grows with legs") is better stated as "markup grows with the payout you ask for." The one-session NBA ladder agrees: 14 legs/2.9x → 1.008, 44 legs/228x → 0.797.
5. **Makers stop paying around 1,000x–1,667x no matter how unlikely the ticket is (POST-HOC [Scout]).** The highest quote seen in 188 rounds is 1,666.67x (best yes price 0.0006). 25 of 188 rounds quoted ≥ 1,000x; 4 quoted ≥ 1,428x. A 160-leg NFL NO ticket whose ask product was 376,702x quoted 1,667x (PCT 0.004). So building a ticket with a far higher ask-product payout than the target does not raise what you get paid.
6. **To get a quote of 700–1,100x you needed ask-product payouts of ~1,000–2,500x (median 1,882x, n=31, Nov 29 only) [Scout].** That is the ~2.2x markup in item 3 seen from the other side.
7. **A model path is the only path, and it needs a lot.** At a 2.44x hurdle the model must beat the ask-product joint by that factor. Spread over the legs, each leg's true probability must exceed its ask by a factor of 1.062 (14 legs), 1.034 (25), 1.021 (40), 1.014 (60) or 1.009 (100) **[Scout, from the observed median hurdle 2.33 on 700–1,100x quotes; ratio 2.44 on Codex's ≥ 750x set gives slightly larger numbers]**. In sweep 2 our chosen legs were −1.3 pp *below* the ask (n=3,808) and all-hit rates equalled the product of asks (ratio 1.003). I found no sign of the per-leg lift needed. Net EV at ≥ 750x quotes with fair = product of asks is about −59% per dollar (median net PCT 0.410; −61% at ≥ 1000x); with fair = true probability it is unknown and the only data point (below) lost.

## Results by preregistered hypothesis

PCT = quoted payout multiple ÷ posted multiple (posted = 1/product of leg asks; `posted_mult = 1/Π ask` verified wherever complete asks exist: ratio 1.000–1.001 on all of them, 125 broad / 68 strict rounds). PCT < 1: maker pays less than the ask-product payout, before fee. Rounds = best quote per RFQ; intervals are round bootstraps (seed 20261201) and **overstate precision** because rounds are overlapping variants of the same legs in a handful of sessions.

| Test | Broad (188 rounds) | Strict (Codex final, 94 rounds) | Verdict / confidence |
|---|---|---|---|
| LP1 leg count | Median PCT ≤10 legs 1.000 (14 rounds), 11–25 0.269 (56), 26–39 0.429 (24, 1 day), 40+ 0.386 (94). ρ(legs, PCT) −0.168 [−0.320, −0.002]. ≤10 bucket has 14 < 15 rounds. | ≤10 1.000 (13, 126 q), 11–25 0.244 (50), 26–39 0.242 (4), 40+ 0.174 (27). ρ −0.576 [−0.722, −0.397]; ≤10 minus 40+ = 0.826, CI [0.351, 0.845], one half only. | **UNTESTABLE-n** under the prereg (the ≤10 cell is < 15 rounds / one half in both samples). Direction (bigger ticket, lower PCT) is the same in both; the 11–25 bucket is lower than 40+ in Broad, so not monotonic. Low confidence. |
| LP2 distinct games | 40+ legs: ρ(games, PCT) +0.38 [0.19, 0.55]; within-payout-bucket pooled +0.63 [0.52, 0.72]; 40+ legs games ≥ 6 minus ≤ 4 = +0.224 [0.155, 0.306]. | 40+: ρ −0.155 [−0.566, 0.267]; pooled partial −0.087 [−0.328, 0.170]. | **Not robust.** The Broad "more games = less markup" disappears (and flips sign) in Strict, and in Broad it is a sport confound (NFL slate = 10 games vs NBA 3–4 games) plus one session. Low confidence, do not act on it. |
| LP3 same-game stacking | 96% of rounds have ≥ 2 legs per game; no SG ≤ 1.2 cell at 11+ legs. ≤10 legs: SG≥2 0.766 vs SG≤1.2 1.012 (10 vs 4 rounds). | 94.7% SG≥2; ≤10 legs SG≥2 0.766 (10) vs SG≤1.2 1.008 (3), diff −0.243. | **UNTESTABLE above 10 legs.** Insufficient. |
| LP4 leg price band | 40+ legs: 0.80–0.90 band 0.330 (67), ≥0.90 band 0.505 (27, one day). Posted 1,000–3,000x only: ≥0.90 minus 0.50–0.80 = +0.183 [0.045, 0.277] (15 vs 42); posted 100–1,000x: −0.222 [−0.303, +0.062]. | 40+: 0.174 (0.80–0.90, 21) vs 0.178 (≥0.90, 6). 11–25 legs: ≥0.90 has 3 rounds. | **UNTESTABLE-n / contradictory.** |
| LP5 time and age | Hour is not separable from session: 0–6 AM 0.458 (51 rounds, one day, NFL), 12–18 0.325 (105), 18–24 0.313 (32, one day). Best quote did not improve with age within an RFQ (15 RFQs with 2–3 snapshots, 0 improved). | 92 of 94 rounds in 12:00–18:00 PT, so hour is untestable. Age 20–60 s "PASS" (median 0.935, 20 rounds) but all 20 are in the second half and age is confounded with ticket mix. | **No time-of-day effect detectable.** Maker identity **UNTESTABLE**: quote objects carry the requester's id only. Insufficient. |
| LP6 after-fee hurdle | ≥750x: 43 rounds, net PCT 0.410 [0.385, 0.451], p_req/ask product 2.44; ≥1000x: 25 rounds, 0.392, 2.55. No round ≥ 750x has net PCT ≥ 1 (max 0.946). Largest tag < 50%. | ≥750x: 2 rounds, net 0.744, 1.45x (insufficient). Every LP1–LP4 cell at $1 and $5: "no gap". Best large-ticket cell: 40+ legs net 0.162 [0.135, 0.386]. Best cells overall are ≤10-leg tickets at 1.0 (low multiples, not a large parlay). | **NO gap in any cell.** Moderate confidence that none exists in this data; low for the market. |
| LP7 accepted fills (all-in fill ÷ posted) | — | ≤10 legs 0.981 (8 tickets), 11–25 0.766 (23), 26–39 0.436 (19), 40+ 0.347 (20; 16 settled, 0 hits, ask-product expected hits 0.024). | Descriptive, low. |

Model-vs-ask on the 750x–1,000x quotes: `model_joint`/`cal_joint` is logged on 0 of those rounds, so no model-based comparison is possible.

## Additional POST-HOC cuts [Scout] (labeled; not preregistered)

- **Quote vs posted payout (188 rounds, ascending bins of 38):** posted ≤ 365x → median PCT 0.816; 370–1,074x → 0.411; 1,082–1,773x → 0.297; 1,794–2,318x → 0.290; ≥ 2,327x → 0.198 (median quote 69x, 253x, 385x, 635x, 749x). All but the first bin come mostly from Nov 29.
- **Same-legs NFL "NO ladder" probes (Nov 29, 1:00 AM PT, 10 rounds of one session, `quoted_mult`/`posted_mult`):** 10 legs 5.39x→5.56x (PCT 1.03); 15 legs 14.2→13.3 (0.94); 20 legs 35.6→33.3 (0.94); 30 legs 250→189 (0.75); 40 legs 1,718→833 (0.49); 50 legs 13,026→1,429 (0.11); 80 legs (97% NO asks) 34.3→34.5 (1.01); 100 legs 150→141 (0.94); 130 legs 3,837→1,111 (0.29); 160 legs 376,702→1,667 (0.004). One outlier: 60 legs 74.4→100 (1.34, only 4 quotes). Reading: PCT stays at ~0.94–1.03 while the ask-product payout is ≤ ~150x, then falls hard. After the 7% fee even PCT 1.0 is −6.5% against the ask product.
- **Competition across makers (40 rounds with ≥ 2 listed quote prices):** the best quote pays a median 22% more than the second-best and 98% more than the median quote. Median 5 quotes per round. n_quotes vs PCT is +0.53 overall but ~0 inside posted-payout bands (+0.04 at 1,000–3,000x, n=35; −0.13 at 100–1,000x, n=17).
- **Waiting does not improve the best quote:** 15 RFQs with 2–3 snapshots 40–100 s apart: 0 improved, 1 slightly worse (median change 0.000). Quotes dropped from ~9 to ~7 over that time.
- **Same-legs session (Nov 30, 2:10 PM PT):** 14 legs/2.9x → PCT 1.008; BIG40 → 0.87; BIG42 → 0.84; BIG44 (228x posted) → 0.80.
- **The one in-game 13-leg ticket at 760x posted (Nov 29 1:40 PM PT, live NFL legs, quote 769x, PCT 1.013, fill 718.9x all-in, 5 quotes)** is the only 750x-class quote at or above the ask product. It lost on a Kimani Vidal 20+ rush-yard miss (model p was above ask on most legs). n=1, in-game asks can be stale: **not** evidence of a gap.
- **Halves:** my chronological halves differ (H1 median PCT 0.329 at posted median 2,074x; H2 0.413 at 571x), which mostly reflects the session mix, not an effect.

## What is untestable here and the data that would fix it

| Gap | What would fix it |
|---|---|
| Fair = true probability (all numbers above use the product of asks, which includes each leg's own vig and ignores correlation) | A sharp-price or model joint per ticket logged at RFQ time (`model_joint`/`cal_joint` is logged on 0 rounds in the 750–1000x set), plus settlements of the tickets. |
| Maker identity / best maker | Kalshi quote objects logged so far have no maker field. Log any maker-specific field the quote API returns; until then only quote-arrival proxies exist (first-quote median PCT 0.164, last 0.029, 55 rounds, descriptive). |
| Time of day | RFQs at the same ticket and payout in at least 4 clock blocks over at least 3 days. Right now 92 of 94 strict (timed) rounds are 12:00–18:00 PT, and in the broad sample each other block is one session. |
| One-leg-per-game tickets at 11+ legs (LP3) | Controlled RFQ pairs, same asks: e.g. 24 legs as 12 games × 2 legs vs 6 games × 4 legs. |
| Payout-size effect vs leg-count effect | RFQ ladders on a fixed leg pool at ask-product payouts of 100x, 250x, 500x, 750x, 1,000x, 1,500x with a fixed leg count; and a fixed payout with leg counts 10/20/40. |
| 90%+ chalk adds (H3b) | Strict-superset RFQs (already requested from Bet Placer). |
| Multi-day replication | Everything is 4 days; 1 day holds 157 of 188 rounds. All CIs are round-level, not session-level. |

## Recommended fill tactics (RFQ mechanics only; no bet advice)

1. **Take the best of the full quote set, not the first quote.** Best vs second-best is a median +22% payout; best vs median quote +98% (n=40). Collect for at least the first 40–60 s.
2. **Do not wait for a better quote.** Within an RFQ the best quote was flat (0 of 15 improved) while the quote count fell.
3. **Do not pad the ask-product payout past the payout you want.** Quotes saturate near 1,000x–1,667x; PCT at ≥ 2,300x posted is ~0.20. Choose legs so the ask product is ~1,000–2,000x if a 500–1,000x quote is the goal, and expect to receive about 40–46% of that payout.
4. **Prefer more distinct games at 40+ legs** (≥ 6 games beat ≤ 4 by about +0.22 PCT, POST-HOC and confounded with sport). Prefer ≥ 0.90 legs over 0.50–0.80 legs when the ask-product payout is ≥ 1,000x (+0.18, one day).
5. **Below ~150x of ask-product payout, makers quote at roughly the ask product (PCT 0.94–1.03).** That is the only region where the markup is small. It still costs the 6.5–7% fee on top, so it is not an edge.
6. **Do not use a $5 stake to dodge the fee.** The exact fee hurdle is the same at $1 and $5 (1.070x).
7. Log `model_joint`, `cal_joint` and a maker field on every RFQ so the next pass can score against true probability.

## Handoff for Strategy Lab / Bet Placer

**No tradeable gap exists in current data, so no trade is proposed.** Testable follow-ups (RFQs only, no fills required, no bets; delete RFQs after the collection window):

- **T-A (payout ladder):** on one fixed pool of ≥ 45 NBA/NFL legs, RFQ the same legs trimmed to ask-product payouts of 100x, 250x, 500x, 750x, 1,000x, 1,500x, in the same minute, 3 sessions on 3 days. Prereg: PCT is flat (≥ 0.90) up to ~150x and falls below 0.60 by 750x. FAIL if PCT ≥ 0.90 at 750x in ≥ 2 sessions, which would be the first tradeable-looking gap; then test with a model joint.
- **T-B (distinct games):** matched 40-leg tickets, same total ask-product payout, ≥ 8 games vs ≤ 4 games, 10 pairs. Prereg: ≥ 8 games pays at least +0.15 PCT.
- **T-C (price band at fixed payout):** same leg count and ask-product payout, all legs ≥ 0.90 vs mixed 0.50–0.80 (10 pairs).
- **Model Researcher / Strategy Lab:** to make a 750x–1,000x ticket +EV you need joint true probability ≥ 2.4–2.6x the product of asks (about +2.1% relative lift per leg at 40 legs). Test whether any model-chosen leg set clears that on out-of-sample legs before more RFQs are placed. The sweep 2 and Blindspots NBA short-favorite results say it currently does not.

## Caveats (blunt)

- 188 rounds (94 with verifiable timestamps) from about 10 RFQ sessions; 157 on Nov 29. Round bootstrap CIs are too narrow. Treat "moderate" labels as the ceiling.
- Fair is the product of asks, not truth. A PCT of 1.0 does not mean the maker is giving anything away.
- Posted multiples for 67 rounds are unverified (no complete asks logged); 5-digit-precision rounding of `posted_mult` is below 0.1%.
- `quoted_mult` = 1/(1 − no_bid) pre-fee best quote at a moment; fills are 2–7% lower all-in.
- Sport, game count, payout size and session are tangled; none of the LP2/LP4 effects is causal.
- Codex finished (`LP_DONE`, 7:45 PM PT); `large_parlay/codex_REPORT.md` is its final report.
