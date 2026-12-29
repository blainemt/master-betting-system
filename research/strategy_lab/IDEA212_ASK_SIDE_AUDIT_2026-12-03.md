# IDEA-212 NO-side ask audit — addendum (Exp 156), written Dec 3 2026 ~12:25 AM PT
Paper / offline / read-only. No frozen script and no old result file was edited; reruns were done in memory with a text patch and written to /tmp (rerun.py logic is described below). Numbers: exp156_idea212_audit_results.json (script exp156_idea212_askside_audit.py).

## Strongest counterargument first
The bug is real but narrow: it only touches the 18 Dec 2 `dec02_hp` placed tickets (10 of them contain NO legs, 131 NO legs in total), and of every script that reads `ask_at_place` only ONE (Exp 135) printed numbers that were wrong, plus the frozen Exp 151 scorer, which has not scored a single ticket yet. No leg-level conclusion (Exps 87-153 grids, leads, floors, pair lifts, drift, maker-tax curves) used Dec 2 receipt quotes, so none changes. The audit therefore changes **one log sentence (Exp 135)** and **one forward-test risk (Exp 151)**, not any edge estimate.

## Root cause and field facts (recomputed, 131 NO legs on 10 tickets: AAa BBa LLa Ma Sa Ta Va Xa Ya Za; 285 YES legs)
- research/live_snipe/dec02_hp/place2.py line 113 (and place.py line 95) store `yes_ask_dollars` / `yes_bid_dollars` into `ask_at_place` / `bid_at_place` for EVERY leg, NO legs included. Earlier receipts (Nov 29-Dec 1: list/str legs, or dict legs without that field) carry no `ask_at_place` at all.
- NO legs: mean |ask_at_place - live_ask| = **0.6276** (confirmed; 0 of 131 within 1c; mean ask_at_place .194 vs live_ask .822). `ask`, `bid`, `live_ask`, `live_bid` are side-correct and `ask` == `live_ask` exactly on 131 of 131.
- 1 - bid_at_place (the exact NO ask at placement time) is within 1c of live_ask on **127 of 131** (mean abs gap .00107); the other 4 are 2-3c apart because the market moved between build and placement (AAa x3: DALNMARSHALL3-20, INDKOUBRE10-8, OKCSGILGEOUSALEXANDER2-8; BBa INDKOUBRE10-4). So `ask` = build-time NO ask; `1 - bid_at_place` = place-time NO ask. Both are side-correct; they are not identical.
- YES legs: mean |ask_at_place - live_ask| .00084 (max .03). `ask_at_place` is fine on YES legs. In placed_*.json, 96 YES legs have no `ask` field (they fall back to `ask_at_place`, which is correct for YES); all 131 NO legs have `ask`.
- The Exp 154 addendum results JSON (exp154_exp151_addendum_results.json) was never written: the addendum was only dry-run (--start 2026-12-02, output /tmp) because the real window starts Dec 3 and there are 0 Dec 3+ tickets. The 0.628 figure was recomputed here from the receipts, not copied.

## Per-script audit
| Script (line) | Reads | Status | Effect on published numbers |
|---|---|---|---|
| exp131_nhl_points_yes_check.py (123, 130) | placed_Ab.json, placed_Bb.json `ask_at_place` | **OK** | Both files are YES-only (9 and 12 legs, 0 NO), so `ask_at_place` is the right side. Unchanged. |
| exp132_samegame_corr_check.py (192) | Dec 2 forced tickets `ask_at_place` | **BROKEN but inert** (not edited) | NO legs get the YES price in the `a`/`p` columns of the DEC02 rows, but `pair_counts` uses side/player/team only and the D-test excludes DEC02 rows. Rerun with `a = ask` for NO legs: **0 numbers differ** from an unpatched rerun. (Stored JSON differs from today's rerun only because more Dec 2 tickets existed later; unrelated to this bug.) |
| exp135_idea171_offset_ev_receipts.py (64) | placed_*.json + receipts, `ask_at_place` FIRST | **BROKEN** (not edited; published fix below) | Every ticket with NO legs printed a wrong ask EV and offset EV. See table. |
| exp137_idea173_highask_band_ev.py (72) | `ask` first | **OK** | `ask` is side-correct on 131/131 NO legs; YES-only fallbacks use a YES-correct field. |
| exp138_idea174_ab_bb_swap_illustration.py (35-36) | `live_ask`, `live_bid` first | **OK** | Side-correct; Ab/Bb are YES-only anyway. |
| exp143_idea178_tickets.py (49) | `ask` then `ask_at_place` then `live_ask` | **OK** | `ask` present on all NO legs. |
| exp145_idea180_dec02_legs.py (12) | `ask` first | **OK** | Same. |
| exp147_struct_build/analyze/addendum/addendum2 | candle asks of the leg's own side; exp147_ticket_legs.json (settled book, nights through Nov 30) | **OK** | No receipt quote is read; the book predates the Dec 2 tickets. |
| exp151_floor_tier_score.py (171-176) | `ask_at_place` first for NO and YES | **BROKEN, hash-locked** (not edited) | n_scoreable_in_window = 0, so no published number is wrong. On the 18 Dec 2 tickets: 131/131 NO legs get the wrong ask; `implied_floor_and` (min ask >= .80 test) changes class on **2 of 18** tickets (AAa fails_ask_ge_080 -> .85; BBa fails -> .75) under the build-time `ask` and the place-time rule alike. Every Dec 3+ ticket with a NO leg would be corrupted if the placer keeps writing a YES quote into `ask_at_place`. |
| exp152_idea176_factor_joint.py (283-284) | `1 - bid_at_place` for NO | **FIXED in-script** | Rerun using `ask` (build-time) instead of `1 - bid_at_place` (place-time): 95 numbers move; the largest are expected hits 278.7 to 278.6 (-0.1) and a ratio bound 2.3812 to 2.3885 (+0.007). No conclusion changes. |
| exp153_* (idea184_receipts, rungs_h2h, maker_sameplayer_rfq, idea188_requote, idea185_pairpack, idea186_chain, pairtype) | `posted_mult`, `filled_pct_of_posted`, `n_legs`, exp147_ticket_legs.json; Ideas `quotes_norm.json` tickers and sides only | **OK** | No leg ask comes from `ask_at_place`. |
| exp154_idea208_regime.py, exp154_idea208_scorer.py, exp154_variants_arith.py, exp154_v185b_sameteam.py | posted/fill fields, exp147_ticket_legs.json, k_legs | **OK** | Sport is read from the ticker prefix. |
| exp154_exp151_addendum.py | wrapper over the frozen scorer | **FIXED wrapper** | NO leg ask = `1 - bid_at_place` (place-time NO ask), else `ask`/`live_ask`. Mean error vs live_ask .0011. Sensitivity: V-147a tags 16 of 207 chalk legs (8%) with the place-time rule vs 11 (5.5%) with the build-time `ask`; both on 5 of 18 tickets. The tag is 1c-sensitive near the 2c threshold, so choose one rule before the Dec 17 look (place-time is the more accurate "ask now"). |

## Exp 135: old vs new (ask EV = prod(asks) x payout / all-in stake; offset EV adds the frozen family x side offsets; arithmetic, no sampling interval)
| Ticket | NO legs / legs | Old ask EV | New ask EV | Old offset EV | New offset EV |
|---|---|---|---|---|---|
| AAa | 18 / 50 | 2.5e-19 | **0.868** | 9.9e-21 | **0.620** |
| BBa | 16 / 60 | 4.9e-15 | **0.587** | 4.9e-16 | **0.330** |
| LLa | 35 / 51 | 9.0e-30 | **0.134** | 8.0e-31 | **0.094** |
| Ma | 16 / 40 | 6.3e-13 | **0.692** | 9.1e-14 | **0.405** |
| Sa | 11 / 29 | 9.3e-7 | **0.476** | 3.9e-7 | **0.331** |
| Ta | 12 / 18 | 2.0e-4 | **0.517** | 1.3e-4 | **0.407** |
| Va | 8 / 24 | 4.1e-4 | **0.184** | 2.9e-4 | **0.140** |
| Xa | 7 / 13 | 2.2e-4 | **0.864** | 1.5e-4 | **0.720** |
| Ya | 3 / 10 | 0.183 | **0.860** | 0.165 | **0.792** |
| Za | 5 / 9 | 0.104 | **0.878** | 0.083 | **0.748** |
Unchanged (YES-only): Ab .909/.555, Bb .821/.471, Cb .718/.860 (C1 reconstruction .657/.787), CCa .916/.799, Eb .500/.626, Fa .507/.605. The corrected NO-ticket ask EVs sit 0.006-0.061 below each receipt's `filled_pct_of_posted`, the same band as the YES-only tickets (0.035-0.057), which is the expected fee gap; the old values were impossible. The stored exp135_idea171_results.json / SUMMARY (10 receipts, 4:20 PM PT) only contain Ma, Sa, Ta, Va among the NO tickets.

## Which prior conclusions change
1. **Exp 135 log entry, one sentence:** "Longshot tickets with many legs have near-zero joint EV: Ma 40 legs 6.34e-13 ..." is an artifact. Ma/Sa/Ta/Va ask EV are .69/.48/.52/.18 (see table), i.e. the ordinary maker-priced range; the near-zero EV came from reading the YES price on NO legs. The Exp 135 verdict (PRINTED_IN_SAMPLE, no grading) stands. Any downstream note quoting those four tiny EVs (Ideas and blindspots files mention Exp 135 or ask EV; I did not check whether they quote the tiny values) should be read against this table.
2. **Exp 151:** no result changes (0 scoreable tickets). The forward test is at risk: use exp154_exp151_addendum.py, or the owner re-freezes the scorer with a side-correct `ask_of`, or the placer starts writing the NO price. Until one of these happens, Dec 3+ ask/EV/tier outputs for NO-leg tickets from the frozen scorer are wrong.
3. **Exp 154 text:** "all 131 wrong, mean error $0.628, 10 of 18 tickets" is confirmed. The statement that the addendum is exact needs a footnote: place-time vs build-time differ by 2-3c on 4 of 131 legs.
4. Nothing else changes: Exp 131, 132, 137, 138, 143, 145, 147, 152, 153, 154 numbers stand.

## Not audited (outside strategy_lab; read-only look, nothing edited)
- research/market_scout/sweep9_H13_legs.py line 18 reads `ask_at_place` first with the leg's side: **BROKEN for NO legs** (Market Scout's lane; the owner should read `ask`/`live_ask`).
- research/live_snipe/dec02_hp/guards.py line 65 takes max(ask, live_ask, ask_at_place), so it errs on the safe side for NO legs.
- research/live_snipe/dec02_hp/place.py / place2.py are the writers (root cause). The cleanest fix is in the placer (store the side-correct ask/bid, or add `ask_at_place_side`); that is a live-file change and is NOT made here.
- grok_work audit_suite/ev_inspector.py and nov10_ticket_forensics/build_legs.py use `ask_at_placement`, a different (older) field.
