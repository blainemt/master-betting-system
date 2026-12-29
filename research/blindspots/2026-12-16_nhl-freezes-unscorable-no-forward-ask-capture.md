# Every frozen NHL grok rule is unscorable: no forward capture of NHL PTS+AST asks exists (Blindspots pass 159, 2026-12-16 ~4:40 AM PT)

## Claim
- Grok rounds 017-050 hold 4 freezes (R028_SEL, R036_PAIR, R037_PAIR_50_100, R038_PAIR_500) and 1 proposal (round 050 G2_50_6PLUS). All are scored on the NHL KXNHLPTS (k>=2) + KXNHLAST NO pool at placement-time asks.
- No running process captures that pool. The only live NHL prop capture (codex_manager/builds/2026-12-04_overconf_fwd) has:
  - never written a KXNHLAST row;
  - written no NHL rows at all after the Dec 12 slate;
  - kept only contracts that have a model probability, which is about 42% of contracts seen.
- So "held-out scored: 0 slates" is not a waiting period. It is permanent until someone builds a capture.
- Each night without one throws away a held-out slate. The next is tonight's Dec 16 slate.

## Evidence (read-only, research/ files only)
- **forward_captures.jsonl** (62.7 MB, last write Dec 15 8:34 PM PT), NHL rows by slate:
  - KXNHLPTS only: Dec 4 372, Dec 5 878, Dec 6 546, Dec 7 276, Dec 8 860, Dec 9 184, Dec 10 976, Dec 11 304, Dec 12 988.
  - 0 KXNHLAST rows ever, even though capture.py lists KXNHLAST and KXNHLASSIST in SERIES.
  - 0 NHL rows for Dec 13, 14 or 15.
- **coverage.jsonl**, NHL attempts:
  - Dec 12 17:00 UTC: captured 988 of 1,712 contracts seen. 1,101 had no valid model probability and 117 had an unmatched player.
  - Dec 13 17:01 UTC: status no_forecast_or_supported_contract_source, 0 rows.
  - Dec 14: no attempt logged.
  - Dec 15: attempt at Dec 16 05:12 UTC (9:12 PM PT), with 10 of 11 games already final. Status missed_decision_window, 0 rows.
- capture.log has repeated "schedule nhl error" lines (SSL EOF and handshake timeouts on Dec 10, Dec 12 and Dec 13) on the ESPN schedule fetch.
- Even on good nights, the filter that drops contracts without a model probability is a selection on legs the model covers. It is not the slate-wide ladder the freezes build from.
- The round 050 proposal says the same: "no full slate-wide placement-ask capture for Dec 15+ NHL props ... quote-time log has no NHL prop rows after the Dec 13 slate". The only Dec 15 asks are 46 legs from one tracked ticket (live_tracker/ot736f_study/recon_legs.json).
- Meanwhile rounds 040-050 ran in about 2 hours on the same exposed Oct 22-Dec 14 slates. That is 11 more rounds and 1 new proposal, against 0 forward slates.

## Money at stake
- Every NHL all-NO stack line (50x-1000x) is unvalidated. It is the main current candidate for Blaine's 10-50x tickets.
- Without forward asks, any promotion would rest only on in-sample mining across 50 rounds, about 130 INCONCLUSIVE, 39 SUPPORTED and 34 REFUTED calls (raw counts from the REPORT.md files).
- Each lost slate pushes the first possible honest result back by a day. The proposal needs at least 10 eligible slates, which is at least 2 weeks of NHL 6+ game nights.

## Confidence
High on the capture facts (direct file counts). High that the freezes can't be scored without a new capture.

## Concrete test / fix
1. Before tonight's first NHL puck drop (Dec 16), start a public read-only Kalshi markets snapshot:
   - Series: KXNHLPTS and KXNHLAST, all strikes, yes_ask and no_ask, with no model-probability filter.
   - Times: about T-60 and T-15 minutes per game.
   - Output: a research/ jsonl, never a protected DB.
2. Acceptance: for every NHL game on the slate, both series are present, with row counts per game of at least the Dec 12 contracts_seen / games ratio.
3. Fix the overconf_fwd NHL path separately. It should log KXNHLAST, and it must not silently skip a slate (Dec 13: no forecast; Dec 14: no attempt; Dec 15: late start).
4. Until the capture exists, grok rounds should stop opening new NHL in-sample branches. Every added round grows the forking-path count with no way to falsify it.

## Responsible bot
- Codex Manager: build the capture; owns the overconf_fwd build.
- Issues: capture freshness, and the Dec 13-15 skips.
- Model Researcher: grok rounds; pause new NHL branches until forward asks exist.
