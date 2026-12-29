# 2026-12-09: DEC09A, the first Dec 9 ticket. A 2.01x fill against a 10x target went through an unlogged MINPOSTED override, with wrong placer stamps and zero pre-flight coverage

Blindspots pass 105, 3:19 PM PT Dec 9 2026. Confidence on the facts: high. Money now: $1.05 on the ticket. Moderate as a precedent.

## Claims
1. **The minimum-posted guard was bypassed and the receipt doesn't record it.** research/live_snipe/dec09_hp/pp4.py:184 exits with "too few/low" when posted < float(env MINPOSTED, default 0.5*TGT). The receipt has target_multiple=10 (TGT is argv[2]), so the default floor is 5.0x. Posted was 1.94 and the fill came out at 2.01x (under_target=true). The ticket placed anyway, so the run must have set MINPOSTED <= 1.94 in its environment. Nothing records that: the receipt, PA_DEC09A.log, PA_DEC09A_2.log and the LEDGER entry carry no MINPOSTED or env field. LEDGER.md says the ticket "was placed at the lower multiple rather than loosening a gate". Lowering MINPOSTED is loosening a gate. A 2x ticket is also outside Blaine's 10-50x target (Dec 8 7:19 PM PT: "I think I'm going to many legs again I probably need to do like a 10-50x").
2. **The placer stamp is false.** The receipt fields source and placer both say research/live_snipe/dec08_hp/pp4.py. The code that ran is dec09_hp/pp4.py: the traceback in PA_DEC09A.log points there, and LEDGER says "receipt 'placer' field still prints dec08_hp/pp4.py". Because research/execution_audit/2026-12-09.md groups by placer source, the Dec 9 wave is filed under dec08_hp/pp4.py.
3. **Pre-flight checked 0 of 7 legs.** research/preflight/2026-12-09_DEC09A_STAGED.md has Summary {} and an empty leg table. Staged mode only checks NBA/NHL legs, and every leg was CBB. LEDGER reports this as "no FAIL". An all-CBB ticket had no pre-flight at all.
4. **Context, not a defect.** All 7 legs are CBB alt-spread NO cushions in large-spread games, and their edge comes from Normal tails. I re-derived the leg p from the book spreads in cbbpool.json:
   - sd 11.2 everywhere: joint 0.638.
   - MR-45's train-only sd of 11.96 at |S|>=15: joint 0.612.
   - The market sd of 12.5 at |S|>=15: joint 0.593.
   - Ask product: 0.515. Receipt p product: 0.607.

   So every Normal says these legs clear the ask by 1-4pp each. But MR-45 (85447e53b) shows Normals over-predict cushion hit rates at |S|>=15 on holdout: at c=18, N112 predicts .946 and .931 is observed. It also shows Normals alone don't beat the Kalshi mid on 381 tracker |S|>=15 legs (NFIT - mid -0.0029 [-0.0129, +0.0091]). BYU (+1.0pp) and CSN (+0.8pp) are inside that 1.5pp over-prediction. The claimed edge on this ticket is not demonstrated.

## Reproduction
- data/real_kalshi_combos.jsonl, last line: target_multiple 10, posted_mult 1.94, filled_allin_mult 2.01, under_target true, source/placer dec08_hp/pp4.py.
- `sed -n 184p research/live_snipe/dec09_hp/pp4.py`
- `cat research/live_snipe/dec09_hp/PA_DEC09A.log`
- `cat research/preflight/2026-12-09_DEC09A_STAGED.md`
- Leg p: book_home_spread and X from research/live_snipe/dec09_hp/cbbpool.json, then p_no = Phi((X - |S|)/sd).

## Money at stake
$1.05 now. The bigger risk is that, without logging, MINPOSTED becomes an invisible knob. As the bankroll grows, under-target tickets would be placed at the vig with no demonstrated edge, and the receipts wouldn't show it.

## Concrete tests
1. **Bugs:** pp3/pp4 receipts must log minposted_effective and an env snapshot (MINPOSTED, SORT*, CBB_ONE_LINE, FWCAPS, NMAX). source/placer must be script_name(__file__) of the running file, which is dec09_hp. Test: a DRY run of dec09_hp/pp4.py prints placer=research/live_snipe/dec09_hp/pp4.py. Also patch the DEC09A ledger row with a correction event (is_correction) that sets placer to dec09_hp and minposted <= 1.94.
2. **Bet Placer:** don't place under 0.5x target (5x for a 10x target) without recording why in the receipt. If the modeled pool can't reach 10x, record "no ticket" instead of a 2x ticket. Test: every Dec 9+ receipt with under_target=true carries a minposted_override_reason.
3. **Results & Grading / Pre-flight owner:** extend staged pre-flight to CBB legs (injury/lineup, line move since the pool build, quote age), or mark the ticket PREFLIGHT_NOT_RUN instead of reporting "no FAIL". Test: STAGED.md for an all-CBB ticket has 7 rows.
4. **Strategy Lab:** score CBB alt-spread NO cushion legs at |S|>=15 against the ask in the forward ledgers (Exp 247/251), split by cushion bucket. Test: realized hit minus ask over at least 150 legs and 40 games, game-clustered.

Responsible: Bugs (1), Bet Placer (2), Results & Grading (3), Strategy Lab (4). Results go to Grok Bot.

