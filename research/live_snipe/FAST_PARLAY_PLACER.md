# fast_parlay_placer.py — fast anti-stall Kalshi ladder placer

Path: research/live_snipe/fast_parlay_placer.py
Tests: research/live_snipe/test_fast_parlay_placer.py

## Why
Ad-hoc placement scripts refreshed 90+ markets one at a time (about 70 s for 122
markets), reran DRY=1 loops, and hit Kalshi duplicated_legs 400s one leg at a
time, re-fetching everything on each retry. This CLI does the whole
100x/250x/500x/1000x ladder in one pass.

## Usage
    # Dry run (DEFAULT, GET-only) from one candidate pool; builds the ladder
    python3 research/live_snipe/fast_parlay_placer.py --pool pool.json --dry-run --label D27 --out run.json

    # Dry run from prebuilt rung files
    python3 research/live_snipe/fast_parlay_placer.py --rungs 100=r100.json 250=r250.json 500=r500.json 1000=r1000.json --dry-run

    # LIVE placement: only on an explicit Blaine request
    python3 research/live_snipe/fast_parlay_placer.py --pool pool.json --live --confirm-live PLACE --stake 5 --label D27

Inputs accept a list of legs, a list of ticker strings, or {"legs": [...]}.
Each leg needs ticker and side (default yes).

## Pipeline
1. Concurrent refresh: every unique ticker is fetched once with a
   ThreadPoolExecutor (default 32 workers, 3 retries with exponential backoff on
   429/5xx/network errors). All rungs share that one refresh.
2. Standing rules (per leg, on fresh data):
   - market status active/open
   - YES player props must be *PROT markets whose rules_secondary says
     "designated as protected" (Protected Picks ALWAYS on player props);
     unprotected YES player props are dropped
   - moneyline YES (`KXNBAGAME` / `KXNFLGAME` / `KXNHLGAME` / `KXNCAAFGAME` /
     `KXMLBGAME`) and team-total YES are allowed on the core sports
   - YES on spread or game-total markets is not a supported YES leg
   - NO legs only on team-level series (game total, team total, spread of
     NBA/NFL/NHL/NCAAF/MLB); player NO ceilings are dropped and never replaced
     by a tighter ceiling rung
   - game-total NO must be a vetted extreme tail: NHL Over 9.5+, NBA Over
     255.5+, NFL Over 58.5+ (BP-88 floors), and not `tail_vetted: false`
     (prewarm_pool.py sets `tail_vetted` from tail_total_boosters)
   - NCAAB / soccer / tennis / UFC / other non-core series dropped
   - side ask within [--min-price 0.80, --max-price 0.99]; spread <= 0.08
   - optional --date-token (e.g. 26DEC26)
3. Pre-flight dedupe: exact duplicate (ticker, side); max 1 total OR team-total
   NO per game; max 1 spread NO per team per game. Keeps the highest side_ask.
4. Wave build (pool mode): safest (highest side_ask) first; rungs grow to posted
   targets 220 / 650 / 1600; the top rung takes every eligible leg. Two wave
   controls apply:
   - Late-slate maker leg caps: when 1-5 games are live (unique `phase ==
     "live"` games in the pool, or `--live-games N`; `--late-slate on|off|auto`)
     rung leg counts are capped at 12 / 17 / 21 / 26 across the 100/250/500/1000
     ladder so makers quote. A capped rung takes the legs with the most payout
     (lowest side_ask inside the price band), because it cannot keep adding legs
     to reach its posted target. With 12 legs at >= 0.80 the posted multiple tops
     out near 14x, so 100x-1000x posted targets are usually not reachable on a
     late slate; `wave_controls.per_rung.posted_target_met` reports this.
   - Shared-leg cap: a leg appears in at most 2 tickets of the wave unless
     `model_p - side_ask >= 0.05` (`--shared-leg-cap`, `--shared-leg-edge`).
     Rungs build low to high and move to unused legs once a leg has 2 tickets;
     when later rungs remain and the legs on their last allowed use cannot reach
     the target anyway, those legs are shared with the later rungs. Reported in
     `wave_controls` (usage, exemptions, violations). Prebuilt `--rungs` files get
     the same caps (safest legs kept for the leg cap; later rungs drop legs
     already in 2 earlier rungs).
5. Pre-bet audit: audit_ticket_prebet (4 pillars) and an immutable
   write_prebet_receipt snapshot, verified by hash. Dry runs write receipts to
   --receipt-dir or a temp dir, never the production receipts dir. A
   standing_rules pillar BLOCK refuses the rung. Other audit BLOCKs (missing
   model_p, live/started games, cross-ticket contradictions) are recorded in the
   summary; --enforce-audit-pass makes live mode refuse on any audit BLOCK.
6. Live only: collections/create -> RFQ -> quote polling -> accept best quote ->
   fills/orders/balance check. Rungs are placed in parallel.
   duplicated_legs / invalid_market_combination / unavailable-leg 400s: the
   conflicting ticker(s) are parsed from error.details, a team-level booster
   (lowest side_ask) is dropped in memory, and create is retried immediately
   with no market re-fetch (max 15 rounds).
7. Live fills are logged with scripts.place_combo.build_combo_fill_row +
   append_combo_row into data/real_kalshi_combos.jsonl and written to
   data/real_bets/<slate_date>_<label>.json.

## Safety
- Dry-run is the default. The transport refuses every non-GET call in dry-run,
  so no collection, RFQ, or order can be created.
- --live also requires --confirm-live PLACE.
- --budget-s (default 90) is a hard wall-clock deadline; calls after it raise
  and the rung is marked budget_exceeded.
- --min-fill-ratio (default 0.5): a quote below that fraction of the rung
  target is not accepted; the RFQ is deleted.

## Benchmark (Dec 26 2026, ~6:50 PM PT, dry run, live markets)
- Pool of 122 markets: total 6.8 s (fetch 4.6 s, rules+dedupe+build 0.002 s,
  audit+receipts for 4 rungs 2.1 s); 122 GET, 0 non-GET.
- Same 122 markets fetched sequentially: 70.3 s.
- Four prebuilt rung files (82 unique markets): total 5.2 s; 0 non-GET.
- data/real_kalshi_combos.jsonl stayed at 1991 lines and data/real_bets at 532
  files before and after.

## LPS upgrades (Dec 26 2026, ~8:45 PM PT)
- Moneyline YES and team-total YES supported; *PROT still mandatory on YES player props.
- Vetted extreme tail-total NO boosters supported; tighter game-total NO rungs dropped.
- Late-slate 12-26 leg caps and wave shared-leg cap (<= 2 tickets unless edge >= 5 pp).
- Default fetch workers raised 16 -> 32 (prewarm_pool.py 12 -> 24).
- Quote acceptance unchanged: every open quote with a price is considered; no new
  narrow range filter; `--min-fill-ratio` stays 0.5.
