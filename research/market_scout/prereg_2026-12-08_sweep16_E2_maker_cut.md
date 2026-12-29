# Prereg — sweep 16 / Edge Scout E2: RFQ maker cut on combos (frozen 2026-12-08 ~15:25 PT)

Written before any Dec 5+ quote value was read. What I had looked at before freezing: the schema of
`research/bankroll_scaling/safe_leg_requote_log.jsonl` (event types and keys, counts by source/date), one Dec 3
rfq_variant (to confirm `posted_mult == 1 / prod(side ask)`; it matched to 0.01), one Dec 3 skip row and one Dec 3
accept_fill. No Dec 5+ quote, pct or fill value has been read.

## Source of the claim being tested
Edge Scout's ".831 vs .834 on 485 legs" comes from Blindspots pass 80,
`research/blindspots/2026-12-08_rfq-payout-half-fair-long-parlays.md` (485 graded legs from real fills, Dec 3: 389,
Dec 4: 96; hit .831 vs ask .833, CI [−4.3, +4.4]pp, 60 games). No file in research/edge_scout/ holds the number
(that dir has only edge_lib.py and work/ pickles at read time). In-sample dates = **Dec 3 and Dec 4 2026 slates**.

## Definitions (fixed)
- Round = one posted RFQ leg set, keyed (source, tag); legs from the latest `rfq_variant` (or accept_fill) row for that
  key at or before the quote time.
- Leg ask = side-specific ask from the rfq_variant leg (`ask`, which is the side's ask; verified against posted_mult),
  else `side_ask`, else `live_ask`, else 1 − opposite bid. **Never `ask_at_place` for NO legs.** Mid = (side bid + side ask)/2.
- askprod = Π leg ask; midprod = Π leg mid.
- Best quote per round = max pct_of_posted over all logged quotes for the key (accept_fill `pct_of_posted_quote`,
  skip `best[].pct`, quotes-event `pct_of_posted`). Quote YES price P = 1 / (posted_mult × pct).
- Fee per contract on the quote: Kalshi taker fee, total = ceil_to_centicent(0.07·C·P·(1−P)) with C = target cost / P
  (C=1/P if no tc); fee/contract = total / C. Filled tickets use the logged actual fee.
- **Maker cut (primary)** = (P + fee/contract) / askprod. 1.0 = we pay exactly the ask product after fees; 2.0 = we pay
  2x the ask product (payout is half "fair at the ask").
- Secondary: gross cut = P / askprod; mid cut = (P + fee/contract) / midprod.
- Minutes to start = (earliest known leg tip − quote time) in minutes. Tips from fill legs `tip`, then
  research/forward_tracker/log.jsonl by event_ticker, then same game key (sport, event_ticker.split('-')[1]).
  Rounds with no known tip are dropped from that stratum only.

## Strata (fixed bins)
- Minutes to start: <60, 60–180, 180–480, ≥480.
- Leg count: 1–9, 10–19, 20–34, 35+.
- Leg mix: sport mix (dominant sport share ≥ 0.8 → that sport, else "mixed"); same-game share (share of legs whose
  game key appears ≥2 times in the round; bins 0, (0,0.3], >0.3); prop share (player-stat markets: PTS, REB, AST, 3PT,
  GOAL, SOG, NHLPTS, etc. vs GAME/SPREAD/TOTAL/TEAMTOTAL; bins <0.25, 0.25–0.75, >0.75); NO share (bins <0.25, 0.25–0.75, >0.75).

## Tests
- E2-1 (level): median primary cut per split with round-bootstrap 95% CI (2,000 draws, seed 20261208, clustered by
  (source, base letter of tag) since rounds sharing a base share most legs). Prior from sweep 13 / Blindspots: cut > 1.3
  at 20+ legs. Pass ("makers take a cut") if the cluster CI lower bound > 1.0.
- E2-2 (strata): median cut and CI per bin, IS and OOS separately.
- E2-3 (regression): OLS of log(cut) on log(n_legs), minutes-to-start bin dummies, same-game share, prop share, NO share,
  sport-share dummies; cluster bootstrap CI per coefficient. Because cut = posted/q and posted grows with n_legs, I also
  report a **permutation null**: shuffle best quote multiples q across rounds (2,000 perms), recompute cut, refit; report
  the null median and 95% band for the log(n_legs) slope beside the observed slope. A leg-count effect counts only if it
  lies outside the null band.
- E2-4 (realized): for filled tickets with settlement, wins vs Σ askprod (expected wins if the ask is fair) vs Σ P_allin
  (expected wins if the maker price were fair). Poisson-binomial tail prob.
- Split: **IS = rounds with ts_pt on Dec 3–4 2026**; **OOS = rounds with ts_pt ≥ 2026-12-05 PT**, read once at scoring.
  Dec 1–2 rounds (same schema, already used in sweeps 6/13) reported as a labeled "prior history" stratum only.
- Expected n: OOS is small (Dec 8 only, ≈10–20 rounds at freeze). Any OOS stratum with < 8 rounds is reported as
  descriptive, no verdict.

## Decision rule
- If OOS median cut CI lower bound > 1.0 and the IS result agrees in sign: "maker cut confirmed OOS" (confidence by n).
- Net edge after fees is reported only as cut-implied EV = 1/cut − 1 at the ask (assumes legs priced fairly at ask,
  supported by the 485-leg .831 vs .833 result). No bet recommendation follows from this sweep.
