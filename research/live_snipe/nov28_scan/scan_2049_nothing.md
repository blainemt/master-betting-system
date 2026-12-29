# Nov 28 8:49 PM PT 90/90 scan — placed nothing

Cash <redacted> (all exchange_index 1), 0 resting, last combo 5:47:40 PM PT. No RFQ sent.
Fresh KXMVECROSSCATEGORY-R collection (8:48 PM PT) added spreads/totals/team totals for all Nov 29 NBA games
(the 7:06 PM copy only had them for MIA@CLE and BOS@SAS; saved as tmrw/mve_collection_1906.json).
scan.py: 52 legs on 8 games pass model>=90, ask>=90, model>ask+fee. All killed by injuries
(game-line model ingests no injuries) or by fee margin:
- ORL@DET (over 187.5 .969/.91, DET o93.5, NOT ORL -11.5): Cunningham OUT today, D.Robinson doubtful/out, Duren out -> every leg adverse.
- DEN@TOR (TOR TT overs, NOT DEN -19.5+, overs): Quickley, Walter, Murray-Boyles Q; Leonard out since 11/24, Barrett since 11/19 -> adverse.
- LAL@MEM (NOT LAL -20.5, MEM o99.5): Edey doubtful, Stewart Q, Boozer/Grant out since 11/23 -> adverse.
- MIN@SAC (MIN TT overs, overs, NOT SAC -7.5): LaMelo Ball OUT today, Gobert Q, LaVine Q -> adverse.
- LAC@GSW (overs, GSW TT): Curry OUT 11/28 (no post-injury data to rebuild) -> adverse. LAC TT o94.5 .925/.90 not adverse but lone leg.
- PHX@UTA over 199.5 .936 vs .93 (+fee .9346): 0.1pp margin; Bamba/Mykhailiuk Q -> killed.
- BOS@SAS NOT SAS -29.5 .957 vs .95 (+fee .9533): Mitchell Robinson out not in model; 0.4pp margin -> killed.
- MIA@CLE NOT MIA -18.5 .954/.91: Mobley out since 11/16 (~4/20 games without him). Sensitivity: a 4-pt margin shift toward MIA
  drops it to .919 vs ask+fee .9172; CLE lost last two by 14 and 19. Not a validated rebuild -> killed.
No 2-game, 90/90 combo survives, so the mandatory base+variant requote could not be built.
