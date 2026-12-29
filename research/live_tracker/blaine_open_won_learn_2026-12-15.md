# Blaine's open Kalshi bets and the one he won: what to learn (Dec 15 2026)

Paper only. Nothing was placed, sold, or changed. Written about 10:30 PM PT from the live tracker (latest.json, 10:23 PM PT), a read-only Kalshi pull at 10:24:54 PM PT (markets, /portfolio/positions, /portfolio/fills, /portfolio/settlements), the 5:26 PM PT leg reconstruction in research/live_tracker/ot736f_study/recon_legs.json, ESPN box scores, and NHL box scores. Blaine's request ("See my current kalshi bet that's open and the one I won and learn off of that") is treated as an idea to test.

## 1. Which tickets

| Ticket | State | Legs | Games | Stake (all-in) | Payout | Multiple | Bought (PT) |
|---|---|---|---|---|---|---|---|
| U15_EF3OT736F | open, live | 28 | 3 | $1.50 | $31.91 | 21.3x | 5:26 PM |
| U15_W2OOXWOEE | open, live, 2 copies | 38 | 1 | $4.68 | $96.44 | 20.6x | 7:33 PM |
| U15_352PKOKQD | sold early at 10:11 PM | 22 | 2 | $1.00 | $14.00 if held | 14.0x | 5:33 PM |
| U15_XBAD4OJFS | lost, settled 8:53 PM | 34 | 9 | $1.00 | $32.25 | 32.3x | 5:36 PM |
| U15_VMKJSAQWU | lost, settled 8:53 PM | 24 | 3 | $1.64 | $300.00 | 183.3x | 5:41 PM |

- **The one he won is PKOKQD, and it was sold, not settled.** All 14 contracts were sold at 10:11:26 PM PT for $0.876 each, $12.16 back after the $0.11 sell fee, so **+$11.16**. At the 10:10 PM tracker snapshot it showed 81.6%, with 11 legs won and 11 open. No ticket settled as a win today: the only settlements were the two losses.
- **Would PKOKQD have won if held?** Not settled yet. At about 10:28 PM PT, DEN@POR was 6:00 left in the 4th, DEN 105-92. All 11 SAS@CLE legs are settled won. All 11 DEN@POR legs (3+ made threes NO) were still alive. The closest were Scoot Henderson 4+ (2 threes, market NO about 92.5%) and Christian Braun 3+ (1 three). My leg-price product at 10:25 PM PT was about 83%. So it is on track, but it is not a win yet. Selling at 87.6% locked in $12.16 against a $14.00 full payout.
- **Open now:** OT736F had 16 legs won, 0 lost, 12 open, and the tracker showed 43.7% at 10:23 PM PT (my leg-price product at 10:25 PM PT was about 46%). OXWOEE had all 38 legs open and the tracker showed 27.0% (mine about 30%). Neither has a lost leg. The weak legs on both are DeMar DeRozan 20+ points NO (17 points, market NO about 75%) and Julian Strawther 15+ points NO (10 points, about 83%).

## 2. How each ticket was built

"Pre" is the NO-side mid price at 5:26 PM PT, before tip. "Season" is the player's 2026-27 rate of finishing under the line before tonight.

| Ticket | Leg types (all NO) | Sides | Games / legs per game | Mean pre leg price | Lowest pre leg | Pre joint (mid product) | Season-rate joint | Fill price implied |
|---|---|---|---|---|---|---|---|---|
| OT736F | 12 NBA points + 16 NHL points (2+/3+) | 28 NO | 3 / 12, 9, 7 | 88.4% | 83.5% | 3.26% (study, all 28) | 3.08% | 4.4% (4.7% all-in) |
| PKOKQD | 22 NBA made threes (3+ to 6+) | 22 NO | 2 / 11, 11 | 87.2% | 79.5% | 4.80% | 3.75% | 6.7% (7.1% all-in) |
| OXWOEE | 14 NBA points, 10 threes, 9 assists, 3 steals, 1 PRA, 1 stocks | 38 NO | 1 / 38 | 90.0% | 83.5% | about 1.6% (36 of 38 priced: 2.15%) | 1.88% | 4.5% |
| D4OJFS (lost) | 22 NBA threes + 12 NHL assists (2+) | 34 NO | 9 / 11, 11, 1-3 each | 88.1% | 71.5% | about 1.3% (33 of 34 priced: 1.44%) | 1.06% | 2.9% |
| JSAQWU (lost) | 19 NHL assists (1+) + 5 NBA steals | 24 NO | 3 / 5, 9, 10 | 74.8% | 64.5% | 0.086% | 0.035% | 0.51% |

**Lines relative to typical output (mean line minus season average):**
- OT736F: NBA points lines sit about 9.2 points above the player's average. NHL points lines sit about 1.6 points above.
- PKOKQD: made-threes lines sit about 2.2 threes above the player's average.
- OXWOEE: points about 9.2 above, assists about 4.2 above, threes about 2.6 above, steals about 1.7 above.
- D4OJFS: threes about 2.2 above. NHL 2+ assists lines sit about 1.4 assists above.
- JSAQWU: NHL 1+ assists lines sit only about 0.7 assists above. The season rate of staying at 0 assists averages about 70%, and the legs were priced 64.5-79.5%.

**Overlap between tickets (same leg ticker):**
- D4OJFS contains all 22 legs of PKOKQD. It is PKOKQD plus 12 NHL 2+ assists NO legs.
- OXWOEE contains all 12 NBA points legs of OT736F, plus 26 more DEN@POR legs.
- OT736F and PKOKQD share no legs.

## 3. What the open tickets and the winner share, and how the losses differ

What OT736F, OXWOEE and PKOKQD share:
- Every leg is NO.
- Every leg is an NBA or NHL stat line set well above the player's usual output, priced 80% or higher before tip. None of the three had a leg priced under 79.5%.
- They are stacked in 1 to 3 games.
- They pay 14x to 21x, with a starting chance of about 2-5%.
- None has an NHL assists leg.

How the losses differ:
- **D4OJFS** had the same core as the winner, all 22 PKOKQD legs, and those legs were all alive or won. It added 12 NHL 2+ assists NO legs across 7 NHL games. It lost on exactly one leg: Matthew Schaefer 2+ assists NO. Schaefer had 2 assists in 27:09. His pre price was 86.5%, and he had stayed under 2 assists in 23 of 25 games (92%). Nothing in the price or the season rate flagged him.
- **JSAQWU** was 19 NHL 1+ assists NO legs priced 64.5-79.5%, a low bar where one assist kills the leg, plus 5 NBA steals NO. It lost on Victor Eklund 1+ assists NO (1 assist in 11:54, pre price 73.5%). Aliaksei Protas 1+ assists NO also lost later (1 assist), so two of its NHL assists legs missed.
- The losses also paid more: 32x and 183x, with starting chances of about 0.7% and 0.09%.

## 4. Lesson for tomorrow's tickets

**Pattern from tonight (few tickets, not tested):** Blaine's three surviving or cashed tickets were all-NO tickets on stat lines well above normal output (NBA points, NBA made threes, NHL 2+/3+ points, and on OXWOEE also NBA assists), with every leg priced about 80% or higher, stacked in 1-3 games, at 14-21x. Both losses carried NHL assists NO legs, and each died on one. The cleanest comparison is D4OJFS against PKOKQD: the same 22 NBA threes NO legs, and the only difference is the 12 NHL assists legs that killed D4OJFS.

**Candidate rule to paper-test:** for tickets in the 10-50x range, build all-NO from high stat lines (NBA points, NBA made threes, NHL points 2+/3+, NBA assists) with each leg at 80% or higher, stacked in a few games, and leave out NHL assists NO, especially 1+ assists.

**How far the evidence goes:**
- It is one night, with 3 surviving or sold tickets and 2 losses. It is not a tested edge.
- Round 014 found high-line NBA points NO legs hit about at the ask (87.5% vs 88.6%), with no cushion edge.
- Round 015 found same-game stacks of points NO legs hit about like independent legs. The 12-leg stacks showed 1.22, with a range of 0.84-1.71.
- No settled combo priced under 10% has won yet (346 tickets).
- So the prices look about fair. The lesson is about which leg types failed tonight, not about a mispricing.
- The NHL assists part is testable: compare the hit rate of NHL assists NO legs (1+ vs 2+) with their asks, against NBA points, threes and NHL points NO at the same price, over the season's settled legs.

**Early sale, for the record:** PKOKQD was sold at 87.6% with about 6 minutes left in DEN@POR. Whether selling beat holding depends on how it finishes. This is not a recommendation either way.

## 5. Loss analysis (selection failures)

- **D4OJFS** missed on Matthew Schaefer 2+ assists NO. He is a high-minute Islanders defenseman who played 27:09 and picked up 2 assists, landing exactly on the line. The leg looked safe (86.5% pre, 92% season). A signal that would have avoided it: treat NHL assists NO as a separate, riskier leg type than points or threes NO, and do not add them to a core that is already working. A power-play or ice-time check on defensemen who run the power play would be the next thing to test. I did not check his power-play role tonight.
- **JSAQWU** missed on Victor Eklund 1+ assists NO (1 assist), and Aliaksei Protas 1+ assists NO also missed (1 assist). A 1+ assists NO leg dies on a single assist, and these legs were priced only 64.5-79.5%. A signal that would have avoided them: drop NHL 1+ assists NO legs, and keep every leg at 80% or higher, as on the three surviving tickets.

## Appendix: legs

## OT736F
- Aaron Gordon: 20+ NO (NBAPTS, DENPOR): pre 95.0%; season avg 10.1, under 95% (22g); live 2
- Christian Braun: 20+ NO (NBAPTS, DENPOR): pre 89.5%; season avg 13.4, under 86% (22g); live 8
- Cameron Johnson: 20+ NO (NBAPTS, DENPOR): pre 90.5%; season avg 12.4, under 95% (20g); live 7
- DeMar DeRozan: 20+ NO (NBAPTS, DENPOR): pre 93.5%; season avg 10.1, under 95% (21g); live 17
- Jamal Murray: 35+ NO (NBAPTS, DENPOR): pre 85.5%; season avg 25.9, under 68% (22g); live 17
- Julian Strawther: 15+ NO (NBAPTS, DENPOR): pre 84.0%; season avg 11.1, under 57% (7g); live 10
- Nikola Jokić: 35+ NO (NBAPTS, DENPOR): pre 86.5%; season avg 23.8, under 91% (23g); live 27
- Deni Avdija: 35+ NO (NBAPTS, DENPOR): pre 85.5%; season avg 24.0, under 100% (23g); live 22
- Donovan Clingan: 20+ NO (NBAPTS, DENPOR): pre 86.0%; season avg 11.3, under 92% (25g); live 13
- Ja Morant: 30+ NO (NBAPTS, DENPOR): pre 88.0%; season avg 17.1, under 100% (10g); live 19
- Sidy Cissoko: 15+ NO (NBAPTS, DENPOR): pre 86.5%; season avg 7.9, under 80% (25g); live 3
- Scoot Henderson: 25+ NO (NBAPTS, DENPOR): pre 87.5%; season avg 11.9, under 92% (25g); live 11
- Bo Horvat: 3+ NO (NHLPTS, NYIUTA): pre n/a; season avg 0.8, under 100% (25g); won
- Brayden Schenn: 2+ NO (NHLPTS, NYIUTA): pre n/a; season avg 0.6, under 92% (25g); won
- Matias Maccelli: 2+ NO (NHLPTS, NYIUTA): pre 88.5%; season avg 0.5, under 94% (16g); won
- Simon Holmstrom: 2+ NO (NHLPTS, NYIUTA): pre 84.5%; season avg 0.8, under 80% (25g); won
- Anders Lee: 2+ NO (NHLPTS, NYIUTA): pre 90.5%; season avg 0.5, under 93% (27g); won
- Dylan Guenther: 3+ NO (NHLPTS, NYIUTA): pre 93.5%; season avg 0.7, under 100% (21g); won
- Dmitri Simashev: 2+ NO (NHLPTS, NYIUTA): pre 86.5%; season avg 0.4, under 93% (27g); won
- Nick Schmaltz: 3+ NO (NHLPTS, NYIUTA): pre 95.0%; season avg 0.9, under 93% (14g); won
- Vincent Trocheck: 2+ NO (NHLPTS, NYIUTA): pre 83.5%; season avg 0.7, under 89% (27g); won
- Justin Hryckowian: 2+ NO (NHLPTS, WSHDAL): pre 92.0%; season avg 0.5, under 92% (24g); won
- Mikko Rantanen: 3+ NO (NHLPTS, WSHDAL): pre 88.5%; season avg 1.4, under 83% (24g); won
- Tyler Seguin: 2+ NO (NHLPTS, WSHDAL): pre 91.5%; season avg 0.4, under 92% (24g); won
- Dylan Strome: 2+ NO (NHLPTS, WSHDAL): pre n/a; season avg 0.9, under 78% (23g); won
- Ilya Protas: 2+ NO (NHLPTS, WSHDAL): pre 88.5%; season avg 0.5, under 96% (23g); won
- Pierre-Luc Dubois: 2+ NO (NHLPTS, WSHDAL): pre 84.5%; season avg 0.6, under 90% (21g); won
- Ryan Leonard: 2+ NO (NHLPTS, WSHDAL): pre 86.0%; season avg 1.0, under 74% (23g); won
## PKOKQD
- Aaron Gordon: 3+ NO (NBA3PT, DENPOR): pre 89.5%; season avg 0.9, under 95% (22g); live 0
- Christian Braun: 3+ NO (NBA3PT, DENPOR): pre 82.5%; season avg 1.7, under 73% (22g); live 1
- Cameron Johnson: 4+ NO (NBA3PT, DENPOR): pre 86.5%; season avg 2.0, under 80% (20g); live 1
- Jamal Murray: 5+ NO (NBA3PT, DENPOR): pre 83.5%; season avg 3.1, under 68% (22g); live 1
- Julian Strawther: 4+ NO (NBA3PT, DENPOR): pre 92.0%; season avg 1.9, under 86% (7g); live 0
- Nikola Jokić: 4+ NO (NBA3PT, DENPOR): pre 89.5%; season avg 1.3, under 100% (23g); live 1
- Deni Avdija: 5+ NO (NBA3PT, DENPOR): pre 90.5%; season avg 2.3, under 91% (23g); live 1
- Donovan Clingan: 3+ NO (NBA3PT, DENPOR): pre 88.5%; season avg 0.9, under 92% (25g); live 0
- Ja Morant: 4+ NO (NBA3PT, DENPOR): pre 87.5%; season avg 1.7, under 90% (10g); live 1
- Sidy Cissoko: 4+ NO (NBA3PT, DENPOR): pre 91.5%; season avg 1.4, under 88% (25g); live 1
- Scoot Henderson: 4+ NO (NBA3PT, DENPOR): pre 79.5%; season avg 1.5, under 88% (25g); live 2
- Donovan Mitchell: 4+ NO (NBA3PT, SASCLE): pre 83.5%; season avg 2.6, under 71% (24g); won
- Evan Mobley: 3+ NO (NBA3PT, SASCLE): pre 91.5%; season avg 1.7, under 71% (14g); won
- James Harden: 6+ NO (NBA3PT, SASCLE): pre 83.5%; season avg 2.8, under 96% (23g); won
- Peyton Watson: 4+ NO (NBA3PT, SASCLE): pre 93.5%; season avg 1.2, under 95% (21g); won
- Carter Bryant: 3+ NO (NBA3PT, SASCLE): pre 82.0%; season avg 1.0, under 92% (26g); won
- Devin Vassell: 4+ NO (NBA3PT, SASCLE): pre 85.5%; season avg 1.9, under 84% (25g); won
- Harrison Barnes: 3+ NO (NBA3PT, SASCLE): pre 89.0%; season avg 0.8, under 92% (24g); won
- Julian Champagnie: 5+ NO (NBA3PT, SASCLE): pre 81.5%; season avg 2.6, under 89% (27g); won
- Stephon Castle: 5+ NO (NBA3PT, SASCLE): pre 93.5%; season avg 2.5, under 85% (26g); won
- Tobias Harris: 3+ NO (NBA3PT, SASCLE): pre 90.5%; season avg 1.0, under 100% (1g); won
- Victor Wembanyama: 4+ NO (NBA3PT, SASCLE): pre 83.5%; season avg 2.2, under 80% (25g); won
## OXWOEE
- Aaron Gordon: 3+ NO (NBA3PT, DENPOR): pre 89.5%; season avg 0.9, under 95% (22g); live 0
- Christian Braun: 4+ NO (NBA3PT, DENPOR): pre 93.5%; season avg 1.7, under 95% (22g); live 1
- Cameron Johnson: 5+ NO (NBA3PT, DENPOR): pre 94.5%; season avg 2.0, under 100% (20g); live 1
- Julian Strawther: 4+ NO (NBA3PT, DENPOR): pre 92.0%; season avg 1.9, under 86% (7g); live 0
- Nikola Jokić: 4+ NO (NBA3PT, DENPOR): pre 89.5%; season avg 1.3, under 100% (23g); live 1
- Deni Avdija: 5+ NO (NBA3PT, DENPOR): pre 90.5%; season avg 2.3, under 91% (23g); live 1
- Donovan Clingan: 3+ NO (NBA3PT, DENPOR): pre 88.5%; season avg 0.9, under 92% (25g); live 0
- Ja Morant: 5+ NO (NBA3PT, DENPOR): pre 95.5%; season avg 1.7, under 100% (10g); live 1
- Sidy Cissoko: 4+ NO (NBA3PT, DENPOR): pre 91.5%; season avg 1.4, under 88% (25g); live 1
- Scoot Henderson: 5+ NO (NBA3PT, DENPOR): pre 91.0%; season avg 1.5, under 92% (25g); live 2
- Aaron Gordon: 6+ NO (NBAAST, DENPOR): pre 95.5%; season avg 2.4, under 100% (22g); live 2
- Cameron Johnson: 6+ NO (NBAAST, DENPOR): pre 96.0%; season avg 2.5, under 90% (20g); live 2
- Jamal Murray: 8+ NO (NBAAST, DENPOR): pre 83.5%; season avg 5.3, under 82% (22g); live 1
- Nikola Jokić: 14+ NO (NBAAST, DENPOR): pre 92.0%; season avg 8.9, under 96% (23g); live 6
- Deni Avdija: 12+ NO (NBAAST, DENPOR): pre 93.5%; season avg 6.2, under 96% (23g); live 6
- Donovan Clingan: 6+ NO (NBAAST, DENPOR): pre 95.5%; season avg 2.2, under 100% (25g); live 3
- Ja Morant: 10+ NO (NBAAST, DENPOR): pre 85.5%; season avg 4.7, under 90% (10g); live 5
- Sidy Cissoko: 6+ NO (NBAAST, DENPOR): pre 95.5%; season avg 2.0, under 100% (25g); live 0
- Scoot Henderson: 6+ NO (NBAAST, DENPOR): pre 89.5%; season avg 2.0, under 96% (25g); live 1
- Cameron Johnson: 25+ NO (NBAPRA, DENPOR): pre 86.5%; season avg 18.3, under 80% (20g); live 12
- Aaron Gordon: 20+ NO (NBAPTS, DENPOR): pre 95.0%; season avg 10.1, under 95% (22g); live 2
- Christian Braun: 20+ NO (NBAPTS, DENPOR): pre 89.5%; season avg 13.4, under 86% (22g); live 8
- Cameron Johnson: 20+ NO (NBAPTS, DENPOR): pre 90.5%; season avg 12.4, under 95% (20g); live 7
- DeMar DeRozan: 20+ NO (NBAPTS, DENPOR): pre 93.5%; season avg 10.1, under 95% (21g); live 17
- Jamal Murray: 35+ NO (NBAPTS, DENPOR): pre 85.5%; season avg 25.9, under 68% (22g); live 17
- Julian Strawther: 15+ NO (NBAPTS, DENPOR): pre 84.0%; season avg 11.1, under 57% (7g); live 10
- Nikola Jokić: 35+ NO (NBAPTS, DENPOR): pre 86.5%; season avg 23.8, under 91% (23g); live 27
- Trevon Brazile: 15+ NO (NBAPTS, DENPOR): pre n/a; season avg 6.1, under 91% (23g); live 2
- Deni Avdija: 35+ NO (NBAPTS, DENPOR): pre 85.5%; season avg 24.0, under 100% (23g); live 22
- Donovan Clingan: 20+ NO (NBAPTS, DENPOR): pre 86.0%; season avg 11.3, under 92% (25g); live 13
- Ja Morant: 30+ NO (NBAPTS, DENPOR): pre 88.0%; season avg 17.1, under 100% (10g); live 19
- Robert Williams III: 15+ NO (NBAPTS, DENPOR): pre n/a; season avg 5.6, under 100% (19g); live 0
- Sidy Cissoko: 15+ NO (NBAPTS, DENPOR): pre 86.5%; season avg 7.9, under 80% (25g); live 3
- Scoot Henderson: 25+ NO (NBAPTS, DENPOR): pre 87.5%; season avg 11.9, under 92% (25g); live 11
- Christian Braun: 3+ NO (NBASTL, DENPOR): pre 87.0%; season avg 1.7, under 73% (22g); live 2
- Jamal Murray: 3+ NO (NBASTL, DENPOR): pre 88.5%; season avg 1.3, under 82% (22g); live 1
- Ja Morant: 3+ NO (NBASTL, DENPOR): pre 89.0%; season avg 0.9, under 90% (10g); live 1
- Jamal Murray: 4+ NO (NBASTOCK, DENPOR): pre 87.0%; season avg 2.3, under 86% (22g); live 2
## D4OJFS
- Aaron Gordon: 3+ NO (NBA3PT, DENPOR): pre 89.5%; season avg 0.9, under 95% (22g); live 0
- Christian Braun: 3+ NO (NBA3PT, DENPOR): pre 82.5%; season avg 1.7, under 73% (22g); live 1
- Cameron Johnson: 4+ NO (NBA3PT, DENPOR): pre 86.5%; season avg 2.0, under 80% (20g); live 1
- Jamal Murray: 5+ NO (NBA3PT, DENPOR): pre 83.5%; season avg 3.1, under 68% (22g); live 1
- Julian Strawther: 4+ NO (NBA3PT, DENPOR): pre 92.0%; season avg 1.9, under 86% (7g); live 0
- Nikola Jokić: 4+ NO (NBA3PT, DENPOR): pre 89.5%; season avg 1.3, under 100% (23g); live 1
- Deni Avdija: 5+ NO (NBA3PT, DENPOR): pre 90.5%; season avg 2.3, under 91% (23g); live 1
- Donovan Clingan: 3+ NO (NBA3PT, DENPOR): pre 88.5%; season avg 0.9, under 92% (25g); live 0
- Ja Morant: 4+ NO (NBA3PT, DENPOR): pre 87.5%; season avg 1.7, under 90% (10g); live 1
- Sidy Cissoko: 4+ NO (NBA3PT, DENPOR): pre 91.5%; season avg 1.4, under 88% (25g); live 1
- Scoot Henderson: 4+ NO (NBA3PT, DENPOR): pre 79.5%; season avg 1.5, under 88% (25g); live 2
- Donovan Mitchell: 4+ NO (NBA3PT, SASCLE): pre 83.5%; season avg 2.6, under 71% (24g); won
- Evan Mobley: 3+ NO (NBA3PT, SASCLE): pre 91.5%; season avg 1.7, under 71% (14g); won
- James Harden: 6+ NO (NBA3PT, SASCLE): pre 83.5%; season avg 2.8, under 96% (23g); won
- Peyton Watson: 4+ NO (NBA3PT, SASCLE): pre 93.5%; season avg 1.2, under 95% (21g); won
- Carter Bryant: 3+ NO (NBA3PT, SASCLE): pre 82.0%; season avg 1.0, under 92% (26g); won
- Devin Vassell: 4+ NO (NBA3PT, SASCLE): pre 85.5%; season avg 1.9, under 84% (25g); won
- Harrison Barnes: 3+ NO (NBA3PT, SASCLE): pre 89.0%; season avg 0.8, under 92% (24g); won
- Julian Champagnie: 5+ NO (NBA3PT, SASCLE): pre 81.5%; season avg 2.6, under 89% (27g); won
- Stephon Castle: 5+ NO (NBA3PT, SASCLE): pre 93.5%; season avg 2.5, under 85% (26g); won
- Tobias Harris: 3+ NO (NBA3PT, SASCLE): pre 90.5%; season avg 1.0, under 100% (1g); won
- Victor Wembanyama: 4+ NO (NBA3PT, SASCLE): pre 83.5%; season avg 2.2, under 80% (25g); won
- Charlie McAvoy: 2+ NO (NHLAST, FLABOS): pre 96.0%; season avg 0.6, under 88% (25g); won
- Pavel Zacha: 2+ NO (NHLAST, FLABOS): pre 97.0%; season avg 0.6, under 88% (24g); won
- Mathew Barzal: 2+ NO (NHLAST, NYIUTA): pre 87.5%; season avg 0.4, under 93% (14g); won
- Matthew Schaefer: 2+ NO (NHLAST, NYIUTA): pre 86.5%; season avg 0.4, under 92% (25g); LOST
- Dmitri Simashev: 2+ NO (NHLAST, NYIUTA): pre 92.5%; season avg 0.1, under 100% (27g); won
- Luke Hughes: 2+ NO (NHLAST, NYRNJ): pre 71.5%; season no hist; won
- Ryan O'Reilly: 2+ NO (NHLAST, SEANSH): pre 93.5%; season avg 0.7, under 81% (26g); won
- Matt Boldy: 2+ NO (NHLAST, TORMIN): pre 90.0%; season avg 0.7, under 89% (27g); won
- Kyle Connor: 2+ NO (NHLAST, WPGSTL): pre 93.5%; season avg 0.6, under 86% (28g); won
- Mark Scheifele: 2+ NO (NHLAST, WPGSTL): pre 91.5%; season avg 0.8, under 86% (28g); won
- Miro Heiskanen: 2+ NO (NHLAST, WSHDAL): pre 89.5%; season avg 0.5, under 89% (19g); won
- Cole Hutson: 2+ NO (NHLAST, WSHDAL): pre n/a; season avg 0.7, under 91% (23g); won
## JSAQWU
- Aaron Gordon: 2+ NO (NBASTL, DENPOR): pre 83.0%; season avg 0.8, under 82% (22g); live 1
- Christian Braun: 3+ NO (NBASTL, DENPOR): pre 87.0%; season avg 1.7, under 73% (22g); live 2
- Jamal Murray: 3+ NO (NBASTL, DENPOR): pre 88.5%; season avg 1.3, under 82% (22g); live 1
- Ja Morant: 3+ NO (NBASTL, DENPOR): pre 89.0%; season avg 0.9, under 90% (10g); live 1
- Sidy Cissoko: 2+ NO (NBASTL, DENPOR): pre 78.0%; season avg 0.8, under 88% (25g); live 1
- Brayden Schenn: 1+ NO (NHLAST, NYIUTA): pre 71.5%; season avg 0.4, under 64% (25g); won
- Matias Maccelli: 1+ NO (NHLAST, NYIUTA): pre 69.5%; season avg 0.4, under 62% (16g); won
- Simon Holmstrom: 1+ NO (NHLAST, NYIUTA): pre 69.5%; season avg 0.4, under 64% (25g); won
- Tony DeAngelo: 1+ NO (NHLAST, NYIUTA): pre 70.5%; season avg 0.2, under 76% (25g); won
- Victor Eklund: 1+ NO (NHLAST, NYIUTA): pre 73.5%; season avg 0.2, under 84% (25g); LOST
- Anders Lee: 1+ NO (NHLAST, NYIUTA): pre 77.5%; season avg 0.4, under 63% (27g); won
- Dylan Guenther: 1+ NO (NHLAST, NYIUTA): pre 64.5%; season avg 0.4, under 62% (21g); won
- Dmitri Simashev: 1+ NO (NHLAST, NYIUTA): pre 67.5%; season avg 0.1, under 93% (27g); won
- Vincent Trocheck: 1+ NO (NHLAST, NYIUTA): pre 64.5%; season avg 0.4, under 67% (27g); won
- Jamie Benn: 1+ NO (NHLAST, WSHDAL): pre 78.5%; season avg 0.2, under 79% (24g); won
- Justin Hryckowian: 1+ NO (NHLAST, WSHDAL): pre 74.5%; season avg 0.3, under 71% (24g); won
- Tyler Seguin: 1+ NO (NHLAST, WSHDAL): pre 78.5%; season avg 0.3, under 71% (24g); won
- Alex Ovechkin: 1+ NO (NHLAST, WSHDAL): pre 79.5%; season avg 0.3, under 74% (23g); won
- Aliaksei Protas: 1+ NO (NHLAST, WSHDAL): pre 72.5%; season avg 0.5, under 57% (23g); LOST
- Alex Tuch: 1+ NO (NHLAST, WSHDAL): pre 69.5%; season avg 0.3, under 74% (23g); won
- Ilya Protas: 1+ NO (NHLAST, WSHDAL): pre 70.5%; season avg 0.3, under 70% (23g); won
- Ryan Leonard: 1+ NO (NHLAST, WSHDAL): pre 70.5%; season avg 0.5, under 52% (23g); won
- Rasmus Sandin: 1+ NO (NHLAST, WSHDAL): pre 74.5%; season avg 0.3, under 67% (3g); won
- Tom Wilson: 1+ NO (NHLAST, WSHDAL): pre 73.5%; season avg 0.2, under 78% (23g); won
