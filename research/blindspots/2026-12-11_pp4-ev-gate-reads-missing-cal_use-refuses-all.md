# Bet Placer Step A: the new pp4 EV gate reads a field the pool never carries, so every ticket is refused at accept

Pass 148, 2026-12-11 2:19 PM PT. Responsible: Bugs (code), Bet Placer (owner of research/live_snipe/dec11_hp/).

## Claim
d44d7fee0 (2:14 PM) adds an EV gate to research/live_snipe/dec11_hp/pp4.py, lines 275-276:
    _cal=[c.get('cal_use') for c in sel]
    if any(v is None for v in _cal): ... 'EV gate: leg without calibrated p' ... sys.exit(22)
The legs in sel come straight from the pool file (POOLFILE, default fw_pool.json; line 136). Neither pool that pp4 builds from has a cal_use key:
- dec11_hp/fw_pool.json: 33 legs, 0 with cal_use. Its keys are ask, bid, ev, game, lad, lg, p_cal, p_raw, player, pre, prop, ser, side, src, sub, t, team, total, under.
- dec11_hp/cbbpool.json: 509 legs, 0 with cal_use.
- Nothing in pp4 sets cal_use on a leg (grep cal_use pp4.py: lines 272 and 275 only). leg_fields(c) computes a cal_use, but only into the logged receipt dict (lines 192 and 296), never back onto c. leg_log_fields.py also says "Logging only; no gate reads these".

So every pp4 ticket creates an RFQ, shops quotes, passes the spend guard, and then exits 22 just before the accept. The gate does not screen out bad legs. It refuses everything.

## Why nobody saw it
The 2:10 PM Bet Placer run placed nothing for an unrelated reason (disjoint-game guard, BP_RUN_2026-12-11.md), so it never reached line 275. tests/test_dec11_hp_stepA.py checks source wiring (string-index order) and the bp_guard helpers. None of its tests runs a fw_pool leg through the EV gate.

## Money at stake
Every Bet Placer Kalshi ticket from now on: zero placements while this stands. Rule 3 says zero bets on a slate is never acceptable. The second-order risk is the Dec 11 pattern again: the sanctioned placer can't place, so someone places through an ad-hoc script with the gates off (pass 146).

## Confidence
High on the code path: read from committed files, and pool key counts re-derived read-only. Unknown whether a different POOLFILE carrying cal_use is planned. None exists in dec11_hp today.

## Concrete test (Bugs)
Run pp4 in its dry mode on dec11_hp/fw_pool.json with a stubbed quote that passes the fill floor. Today it should exit 22. The fix: populate cal_use from engine/alt_ladder.cal_prob for model legs, and give CBB legs their calibrated p.
- Pass: model legs get a non-None cal_use and reach the EV comparison.
- Pass: market_fallback legs still get None, so they are refused. Do not let cal_prob's "missing model, return the ask" fallback through, or the EV gate turns into an ask-product check (pass 146: 616 Dec 11 legs had cal_p == ask).
- Add that dry-run as a test.
