# Dec 2 tickets audit (4:10 PM PT): traps for next tickets
Source: data/real_bets/dec02_hp_*_receipt.json (7 tickets, 96 legs, 66 distinct), research/live_snipe/dec02_hp/pool.json (rebuilt 4:08 PM), codex_manager/game_market_legs/legs_latest.json, Bet Placer transcript.
1. Duplicates: 250x, 250x_dup1, 250x_dup3 are the same 14 legs (same RFQ combo): ~$3.18 on one 0.33% event. Eb/Fa/Cb share 18+ assist legs; 96 legs but 66 distinct.
2. Towns OUT (official 7:00 PM ET, posted ~4:00 PM PT, per Web Research Scout) is in all three Cb tickets (KXNBAAST-26DEC02NYKMIL-NYKKTOWNS32-4). Placed 3:55-3:56 PM on a 3:45 PM snapshot; MEM-DET and DEN-PHI tipped 4:00 PM PT.
3. Near-tip: 4 tickets placed 3:51-3:57 PM PT against a 4:00 PM first tip; injury data 6-15 min old.
4. Zero NO legs in any ticket although pool.py builds 350 NO legs (144 with NO ask >= 0.80). NO-side cal_p = model_p (no calibrator) and fam_off for NO is just -YES offset (assumed, never measured).
5. Blowout: SAS 0.90, BOS 0.84, OKC 0.82 favorites (game_ml asks); TOR missing Kawhi, Barrett, Barnes. 500x holds Wembanyama/Vassell; 250x x3 holds SGA 6+ ast (ask 0.51) and Stirtz; 500x holds Tatum 6+ ast.
6. Maker cap: 500x (18 legs, posted 1333.77) and 1000x (15 legs, posted 1291.38) both filled at 667.61x (53.6% and 55.3% of posted). Legs added past ~670x buy nothing.
7. Per-game cap removed: same-game D was 1.5165 (Risk report); product-of-asks and product-of-cal_p overstate joint probability as legs per game rise.
8. Model < ask on 60 of 96 legs; Ab/Bb carry 11 NHL points YES (see pass 38).
