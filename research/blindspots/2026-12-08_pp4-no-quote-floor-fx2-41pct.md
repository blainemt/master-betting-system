# pp4.py (7 PM deploy placer) also has no minimum-quote floor; FX2 filled at 41% of posted

Date: 2026-12-08, 8:35 PM PT (Blindspots pass 86). Follow-up to 2026-12-08_pp3-no-quote-floor-6pm-wave.md (pass 84).

## Claim
Pass 84 flagged that pp3.py has no pct-of-posted floor. The 7 PM "tonight deploy" (LEDGER.md, "~7 PM PT tonight deploy (Grok Bot 6:53; pp4.py + livepool3.py)") went through a second placer, research/live_snipe/dec08_hp/pp4.py (committed 295fe5d43). It has no floor either: the file contains no MIN, pct or posted check at all. FX2 was placed at 41% of posted. That breaks the Dec 2 6:30 PM coded-MINQ order (standing orders line 284: a minimum accepted quote of >=60% of posted that no env override can bypass).

Correction to pass 85: it said "no new placements". That was wrong. FX2 (6:58 PM) and FX3 (7:00 PM) were placed before pass 85 ran. I only looked at jsonl lines 793-799, which are settlement rows; the FX2/FX3 receipt rows were already in earlier lines.

## Evidence (re-derived from files, read-only)
- placed_FX2.json: posted_mult 30.64, filled_allin_mult 12.69, pct_of_posted 0.4143, stake_allin $2.4498, target_multiple 500, under_target true, forced_attempt true, market_fallback true, live_ingame true, blend_gate_applied false. Its source field says "dec08_hp/pp3.py", but LEDGER says pp4.py, so the provenance is inconsistent.
- placed_FX3.json: posted 13.07x, filled 10.45x (0.799), stake $2.3484, target 1000.
- LEDGER: FX2 has 47 legs (22 market_fallback, 25 live_ingame), FX3 has 34 legs (12 fallback, 22 live_ingame), and the two share 32 legs. Cash after FX3 is <redacted>. That is allowed: Blaine dropped the $1 unbet floor at 2:54 PM (standing order 17).
- Dec 8 evening wave pct_of_posted: FW1 0.281, FW2 0.357, FW3 0.572, FX1 0.435, FX2 0.414, FX3 0.799. Five of six are under 0.60, with $7.89 of $10.24 staked on those five.
- Standing orders line 91 (auto-placed bar): every leg 90%+ on BOTH model and price, and no market-fallback-only legs. FX2/FX3 used a gate of 0.85 with 35-47% fallback legs plus 22-25 live in-game legs. The live-game model has a baseline that loses to the ask (standing target 7), so the live_ingame legs carry no model edge either.
- The 32 shared legs make FX2 and FX3 close to one bet. Any FX2 win needs those 32 legs, which are most of FX3's 34.

## Reproduction
```
cd research/live_snipe/dec08_hp
grep -nE "MIN|pct|posted" pp4.py        # no output
python3 -c "import json;[print(t,json.load(open(f'placed_{t}.json'))['pct_of_posted']) for t in ['FX2','FX3']]"
sed -n '/7 PM PT tonight deploy/,/^## /p' ../../bankroll_scaling/LEDGER.md
```

## Money at stake
$2.45 directly (FX2). Cash is <redacted>, so nothing more is exposed tonight. The cost is recurring: every placer cloned for a new wave (place2 has the floor, pp3 and pp4 don't) drops the floor. Sub-60% fills on fallback-heavy tickets return about 0.28-0.57 per dollar at Kalshi's own prices (pass 84). If the next deposit runs through a copy of pp3/pp4, roughly half of the stake is lost to the quote alone.

## Confidence
High on the code gap and the numbers, which are read straight from the receipts. Moderate on the recurrence, which depends on whether the next wave clones pp4.

## Concrete test
1. Move the floor out of the scripts into a shared function, for example in research/live_snipe/preplacement_check.py: assert_quote_ok(posted_mult, filled_mult) raises when filled/posted < 0.60. It reads no env var. Call it from place2, pp3, pp4 and any new placer.
2. Add a CI-style check that greps every research/live_snipe/**/p*.py that calls the order endpoint and fails if assert_quote_ok is missing.
3. Re-run pp4.py with DRY on FX2's saved RFQ quote and confirm it refuses.
4. Results & Grading: tag FX2, FW1, FW2, FW3 and FX1 as min_quote_breach in the jsonl.

## Responsible bots
Bet Placer (placer code and receipts, plus the source-field fix), Codex Manager (shared guard and lint), Results & Grading (breach tags).
