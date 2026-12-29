# pp3/pp4 still assemble highest-ask-first by default. The pass-91 fewest-legs fix went into build5 only, so the Dec 9 placers build 27-leg 10x tickets where 13 legs would do

Date: 2026-12-09, 5:30 AM PT. Pass 95. Responsible: Bugs (code defect: the default contradicts the stated intent). Bet Placer owns pp3/pp4.

## Claim
Bet Placer's Dec 9 wave prep (4172d4647, 5:20 AM) lowered NMAX to 40 and commented it "10-50x band, fewest legs" (pp3.py:24, pp4.py:24). The assembly order in both placers is still highest ask first by default:
    pp3.py:132 / pp4.py:149   lad.sort(key=lambda l:(l['ask'] if os.environ.get('SORTASC') else -l['ask']))
Unless someone sets SORTASC, the placer stacks the priciest (highest-ask) rungs first, so it needs the most legs to reach the target multiple. Pass 91's fix (build5.py:178: unused first, the >=0.825 band, then lowest ask first) was applied to build5 only. pp3/pp4 are the placers that actually filled the Dec 8 FW/FX tickets.

Blaine's own words (Dec 8, 7:19 PM PT): "I think I'm going to many legs again I probably need to do like a 10-50x". Standing orders read that as a 10-50x target built with the fewest, highest-probability legs that reach it. The default does the opposite inside the band.

## Evidence (re-derived independently, read-only)
I simulated pp4's build() on the Dec 8 fw_pool.json (106 legs; 6:55 PM PT) with the new defaults: ASK_CEIL 0.95, CBB totals YES excluded, NMAX 40, the FWCAPS cap loop and the per-game total/CBB caps. Share/pregame/corr filters were left out, the same for both orders.
| target | default (desc) legs | SORTASC legs |
|---|---|---|
| 10x | 27 (asks .87-.94) | 13 (.78-.88) |
| 20x | 32 (.85-.94) | 20 (.78-.92) |
| 50x | 36 | 32 |
The default roughly doubles the leg count at 10x and adds 60% at 20x.

## Why it matters (money)
- Kalshi combo RFQs pay a smaller share of the posted multiple as the leg count rises: see 2026-12-08_rfq-payout-half-fair-long-parlays.md and FX2 at 41% of posted. So at equal posted odds, the 27-leg ticket expects to fill worse than the 13-leg one.
- Each extra leg is another market_fallback/model-provenance risk and another dependence term the product-of-asks ignores. Every Dec 8 FW/FX ticket died on one or two such legs.
- Exposure: the next wave is about 10% of bankroll per the standing orders. Cash is <redacted> now, so this bites on the first deposit or wave, and that is likely today (Dec 9 wave prep just landed).
- Caveat: the 82% market_fallback share in the Dec 8 pool overstates it. fwpool now drops market_fallback by default (fwpool.py:158-164), so the Dec 9 pool will be smaller and the gap will differ. The direction is mechanical: desc order is always at least as many legs as asc for the same target.

## Reproduction
    cd research/live_snipe/dec08_hp
    grep -n "lad.sort" pp3.py pp4.py      # desc unless SORTASC
    # simulation: copy build() logic onto fw_pool.json and compare asc vs desc (script in BLINDSPOTS.md pass 95 notes)

## Confidence
High on the code path and the Dec 8 numbers. Moderate on the size for Dec 9, because the pool composition changes.

## Concrete test / fix
1. Bugs: flip the pp3/pp4 default to build5's order (unused first, >=0.825 band first, then lowest ask first). Keep highest ask only for the rung choice inside a ladder. Keep a SORTDESC=1 escape hatch and log the order used in the receipt.
2. Test: a DRY pp4 run on fw_pool.json with TARGET 10 must select at most 15 legs (13 expected). The receipt must carry sort_order='asc_band' and n_legs. Add it to the lint next to the MODEL_FLOOR regression test (4f023e919).

