# Progress (Bet Placer, Dec 3 afternoon PT)

## 3:54 PM PT
- Max legs: Kalshi collection KXMVECROSSCATEGORY-R reports size_max=0 (no cap; docs: size_max is per collection). Real test: 100, 101 and 110-leg combos all created (200) and 101/110 RFQs got 7 quotes each (deleted). Our own earlier RFQs maxed at 58 legs (the "150" was only the NMAX setting). So no enforced 100 cap; using 100 per Blaine.
- FILLED MAa (100x@85, under_target): order 01a23e53-5778-701b-9fac-81cccf72d859, 39 legs, posted 71.5x, all-in 29.27x (29% of target, 44% of posted), stake $1.0589, pays $30.99, cash after <redacted> (<redacted> + $1.40). 85% pool only supports ~71x posted; no credit for the cell.
- MBa (250x@80, 38 legs, posted 1101.8x) RFQ out, quotes pending.

## 4:05 PM PT - fills 3:52-4:04 PM (all pure single-cell tickets, under_target, no cell credit)
| Ticket | Cell | Order id | Legs | Posted | All-in | % of target | Stake | Payout | Cash after (shards) | Flag |
|---|---|---|---|---|---|---|---|---|---|---|
| MAa | 100x@85% | 01a23e53-5778-701b-9fac-81cccf72d859 | 39 | 71.54x | 29.27x | 29.3% | $1.0589 | $30.99 | {'0': 1.4, '1': 4.1281, '2': 0.0, '3': 0.0} | under_target |
| MFa | 250x@85% | 01a23e57-2420-724f-a3d8-ecbc9cd00a35 | 38 | 66.54x | 26.76x | 10.7% | $1.059 | $28.34 | {'0': 1.4, '1': 3.0691, '2': 0.0, '3': 0.0} | under_target |
| MGa | 500x@85% | 01a23e57-acd8-7842-ba04-b29c54ec7188 | 37 | 61.88x | 24.66x | 4.9% | $1.0586 | $26.1 | {'0': 1.4, '1': 2.0105, '2': 0.0, '3': 0.0} | under_target |
| PBa | 1000x@75% | 01a23e5a-3160-7440-bd0d-9c65dca8f943 | 21 | 132.87x | 77.94x | 7.8% | $1.0543 | $82.17 | {'0': 1.4, '1': 0.9562, '2': 0.0, '3': 0.0} | under_target |
| QAa | 1000x@75% | 01a23e5d-1790-7172-abce-db3508dc3f13 | 20 | 144.31x | 85.02x | 8.5% | $1.0566 | $89.83 | {'0': 10.85, '1': 0.2496, '2': 0.0, '3': 0.0} | under_target |

Payouts match what Blaine heard: 30.99 (MAa 100x@85), 28.34 (MFa 250x@85), 26.10 (MGa 500x@85), 82.17 (PBa 1000x@75), plus QAa 1000x@75 89.83.
Cash verified on Kalshi at 4:04 PM PT: shard0 <redacted> + shard1 <redacted> = $11.10 (Blaine's <redacted> deposit applied ~4:02 PM PT; not mine). I moved $6.00 internally shard0->shard1 (no deposit/withdraw); now 4.85 / 6.25.
Dorofeyev leg KXNHLPTS-26DEC03SJNYR-NYRPDOROFEYEV16-2 (2+ pts, NO side) is only on IBa (01a23e1f-9190-77fb-bb2d-ac060e8551d4, NO ask 0.82) and QRa (01a23d2e-e448-7766-8957-0a44497385cd, NO ask 0.79). Kalshi rule: resolves Yes if he records 2+ points; "If a player is active but never enters the game, the market settles to the last fair market price before game start." The rule text does not cover a player ruled out/inactive; the market now shows status inactive (no ask 1.00). Nothing cancelled or moved.

## 4:18 PM PT - FINAL (all 12 fills 3:52-4:16 PM; every ticket a pure single cell, honest floor_rule label, under_target=true, NO cell credit)
| Ticket | Cell | Order id | Legs | Posted | All-in | % of target | Stake | Payout | Flag |
|---|---|---|---|---|---|---|---|---|---|
| MAa | 100x@85 | 01a23e53-5778-701b-9fac-81cccf72d859 | 39 | 71.54x | 29.27x | 29.3% | $1.0589 | $30.99 | under_target |
| MFa | 250x@85 | 01a23e57-2420-724f-a3d8-ecbc9cd00a35 | 38 | 66.54x | 26.76x | 10.7% | $1.059 | $28.34 | under_target |
| MGa | 500x@85 | 01a23e57-acd8-7842-ba04-b29c54ec7188 | 37 | 61.88x | 24.66x | 4.9% | $1.0586 | $26.1 | under_target |
| PBa | 1000x@75 | 01a23e5a-3160-7440-bd0d-9c65dca8f943 | 21 | 132.87x | 77.94x | 7.8% | $1.0543 | $82.17 | under_target |
| QAa | 1000x@75 | 01a23e5d-1790-7172-abce-db3508dc3f13 | 20 | 144.31x | 85.02x | 8.5% | $1.0566 | $89.83 | under_target |
| RBa | 1000x@75 | 01a23e5f-51e0-7282-bcec-aea59e54fde4 | 22 | 241.03x | 124.66x | 12.5% | $1.0497 | $130.86 | under_target |
| RDa | 1000x@75 | 01a23e60-9230-7ba8-a788-540ec10e3360 | 19 | 146.04x | 85.02x | 8.5% | $1.0566 | $89.83 | under_target |
| RFa | 1000x@75 | 01a23e61-ce98-733c-8509-d2a1968aac32 | 22 | 278.11x | 119.87x | 12.0% | $1.0527 | $126.19 | under_target |
| RHa | 1000x@75 | 01a23e63-0ee8-751f-89c0-1e8ade73da31 | 20 | 168.09x | 96.41x | 9.6% | $1.0572 | $101.92 | under_target |
| SAa | 1000x@85 | 01a23e63-7860-77e0-a9fa-1dc13588e255 | 34 | 52.05x | 20.38x | 2.0% | $1.059 | $21.58 | under_target |
| TDa | 1000x@75 | 01a23e67-f0e8-7018-9ea7-e6c11dae8e26 | 20 | 182.53x | 99.48x | 9.9% | $1.055 | $104.95 | under_target |
| TFa | 1000x@75 | 01a23e69-3cf0-711f-b488-b6309025cb10 | 20 | 180.21x | 101.64x | 10.2% | $1.0534 | $107.07 | under_target |

Cash verified on Kalshi 4:17 PM PT: {0: '1.8500', 1: '1.8660', 2: '0.0000', 3: '0.0000'} (about $3.72 total; $1 unbet kept). Internal shard transfers only (0->1: $0.35, $6.00, $3.00). Nothing deposited/withdrawn by me (Blaine's <redacted> deposit applied ~4:02 PM PT).
Best valid multiple reachable is about 100-125x all-in (posted 130-280x, quote ~60% of posted). A 500x-750x all-in quote is not reachable under the 40%-of-posted rule: 500x@80 posted 1355x best quote 153.8x (11% of posted); 1000x@75 posted 1412x best 357.1x (25%); 1000x@80 posted 1614x best 178.6x (11%). Earlier max seen: 769.2x quote on posted 4770x (16%), 555.6x on posted 2702x (21%); both below the 40% rule, so not accepted. Live ESPN game-state gate (livegate.py) now drops any game not pre or tipping within 10 minutes. Kalshi max legs: collection size_max=0 (no cap); 101- and 110-leg combos created and quoted.

## 4:27 PM PT - 40%-of-posted rule WAIVED (Blaine 4:09/4:03/4:21 PM): high-multiple 1000x@75 fills (pure cell, under_target, no credit; livegate on; max_overlap_filled = legs shared with the most-overlapping already-filled ticket)
| Ticket | Cell | Order id | Legs | Posted | All-in | % of target | Quote % of posted | Stake | Payout | Max overlap |
|---|---|---|---|---|---|---|---|---|---|---|
| VAa | 1000x@75 | 01a23e6e-6d10-7e51-8be1-5a936f4e129b | 38 | 5089.14x | 519.25x | 51.9% | 10.9% | $1.0207 | $530.0 | 16 |
| VCa | 1000x@75 | 01a23e70-ca88-76f0-bb33-a6658ff2567a | 36 | 3773.28x | 467.32x | 46.7% | 13.2% | $1.031 | $481.81 | 35 |

Cash verified on Kalshi 4:26 PM PT: {0: '1.0500', 1: '0.6143', 2: '0.0000', 3: '0.0000'} = $1.66; $1 unbet kept; a further ~$1.03 ticket would breach the floor, so I stopped spending. Other tries: UAa 526.3x quote existed but my own placer crashed on a format bug before accepting (no money moved; fixed, re-requested); 1000x@80 best quote 204.1x (VBa, 4% of posted, not taken: below MINQ-150 policy would have passed but quote aged out at 78s). 

- 16:29 PT WAa 01a23e74-9348-7a28-a4ce-5670889b8238 FILLED pure 1000x@75, 38 legs, posted 5014.7x, all-in 549.81x, $1.0147 stake, pays $557.89, under_target, overlap 35. Cash after ~<redacted>. Last dollar spent; stopped. Lock released.
