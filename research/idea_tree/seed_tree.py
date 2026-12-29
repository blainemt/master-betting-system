#!/usr/bin/env python3
"""Seed research/idea_tree/tree.jsonl (one node per line). Re-running refuses to overwrite an existing
tree unless --force is given, so later growth is never wiped. No network, no paid API."""
import json, os, sys, datetime
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'tree.jsonl')
if os.path.exists(OUT) and '--force' not in sys.argv:
    sys.exit('tree.jsonl exists; not overwriting (use --force only to reseed)')
NOW = datetime.datetime.now().astimezone().isoformat(timespec='seconds')
Q = 'research/idea_tree/checks/quick_checks.json'
OT = 'research/live_tracker/ot736f_study/REPORT.md'
EX = 'research/ideas/EXTRAPOLATION_2026-12-15_layered.md'
ID = 'research/ideas/IDEAS.md'
D11 = 'research/execution_audit/2026-12-11_loss_analysis.md'
D12 = 'research/results_grading/preflight_audit_2026-12-12.md'
D14 = 'research/results_grading/preflight_audit_2026-12-14.md'
OO = 'research/off_on_game/FINDINGS.md'

N = []
def add(id, parent, kind, title, idea, why, test, status='untested', evidence='hint', result='',
        sources=(), feeds=False, sibling='', metric=None, anchor=None):
    N.append(dict(id=id, parent=parent, depth=None, kind=kind, title=title, idea=idea, why=why, test=test,
                  status=status, evidence=evidence, result=result, sources=list(sources), feeds_build=feeds,
                  sibling_angle=sibling, metric=metric, anchor=anchor, open=True, created=NOW, updated=NOW,
                  history=[]))

add('GOAL', None, 'goal', 'Hit big parlays for a lot of money',
    'Overall goal: build parlays that actually win, then scale stakes and payouts.',
    'Every branch is judged by whether it raises the chance a real ticket wins.',
    'Settled ticket record: wins vs payout-implied chance, in dollars.', 'testing', 'partly',
    'Checked tonight: 378 unique settled Kalshi combos, 5 full wins (plus 1 scalar partial settle, which explains the 5-vs-6 win-count gap). All 5 full wins were priced 23%+ implied (1.5x-4.3x). 0 full wins in 342 combos priced under 10% implied (about 4.2 expected at the price).',
    [Q, OT, EX])

# ---------------- T1 Blaine's ideas and builds ----------------
add('T1', 'GOAL', 'topic', "Blaine's ideas and builds", "Blaine's own ideas and the tickets he builds himself.",
    'His self-built OT736F is the starting point of tonight\'s question.', 'See children.')
add('T1.1', 'T1', 'person', 'Blaine: "a parlay that starts near 0.7% might really be 60%+, or 40%, or another number above 0.7%"',
    'Test whether some parlays have a true chance far above their starting price.',
    'If true, big-payout tickets could be much safer than they look.',
    'Estimate each low-priced ticket\'s chance from independent sources (season rates, model, live box scores) and compare with settled outcomes.',
    'lost', 'supported',
    'OT736F did not start at 0.7%: payout-implied 4.7%, leg-mid product 3.26%, first tracker reading 4.57%. Season-rate product 3.08%. The 0.71% was a 9:13 PM PT live tracker reading caused by wide quotes. Recomputed live chance then: 6.4-8.0%. Nothing supports 40% or 60%.',
    [OT, EX], sibling='Sibling: look for tickets where an independent estimate beats the price by a measured margin, not by a factor of 10.')
add('T1.1.1', 'T1.1', 'idea', 'Price-implied chance is roughly calibrated for combos under 10%',
    'Treat the payout-implied chance as the honest starting estimate unless a tested signal says otherwise.',
    'Stops us from building on a misread starting number.',
    'Wins vs expected wins by implied bucket on settled combos, updated after every slate.',
    'won', 'supported',
    'Unique settled combos: <0.5% 181 tickets 0 wins (0.37 expected); 0.5-1% 59 tickets 0 wins (0.43); 1-2% 47 0 (0.68); 2-5% 33 0 (1.10); 5-10% 22 0 (1.59); 10-25% 17 2 (2.98); 25%+ 14 3 full + 1 scalar (6.71). Under 10%: 0 of 342 vs ~4.2 expected, so long shots hit no more often than priced, possibly less.',
    [Q])
add('T1.1.2', 'T1.1', 'idea', 'Model-vs-market gap on low-priced parlays',
    'Compare our model joint with the market joint on parlays priced 1-5%.',
    'Would show if the model sees safety the price misses.',
    'Model joint / market joint vs outcome, tickets with logged model_p.',
    'lost', 'partly', 'Dropped by Ideas as a duplicate: scouts #354/#285 and playbook C2 show model-favored legs hit at the market rate. Dec 12 model-favored legs: 7 misses vs 5.49 at mid (n=37).',
    [EX, ID], sibling='Sibling: use player-level season distributions instead of the model where the model falls back to the ask (NBA cal_p = ask on Dec 12).')
add('T1.1.3', 'T1.1', 'idea', 'Find tickets whose independent estimate beats the price by 2x or more, and measure how often they win',
    'Instead of assuming 60%, rank candidate tickets by (independent estimate / price) and track outcomes.',
    'Turns the idea into a measurable quantity that can grow over time.',
    'For each paper ticket, compute season-rate joint and model joint; bucket by ratio to price; compare hit rate with price after 50+ tickets.',
    'untested', 'hint', '', [OT])
add('T1.1.3.1', 'T1.1.3', 'idea', 'Use each player\'s full season distribution, not just the under-rate, and shrink small samples',
    'Estimate P(under line) from the empirical distribution with shrinkage toward the position/role mean.',
    'OT736F had legs where the raw season rate was far worse than the market (Strawther 15+ NO 57% vs 84%, only 7 games).',
    'Backtest shrunk vs raw season-rate estimates against outcomes on graded NO legs.', 'untested', 'hint', '', [OT, OO])
add('T1.2', 'T1', 'idea', 'Parlays whose live chance climbs (0.7% to 8.4%)',
    'Blaine noticed OT736F climbing and asked if such climbs can be found in advance.',
    'A climb that is predictable before tip would be a selection signal.',
    'Classify each live climb as real (legs won, time decay) or artifact (wide quotes), then compare outcomes.',
    'lost', 'partly',
    'OT736F\'s climb back to 8.4% was the quotes tightening after a wide-book artifact. Past climbs did not predict wins: Dec 8 FW2 0.6%->16.1%, FW3 0.7%->8.1%, Dec 10 GB100 0.6%->18.7%, Dec 11 K30 2.2%->18.5%, all lost.',
    [OT], sibling='Sibling: study real climbs driven by NO legs surviving as time runs out, priced from box scores.')
add('T1.2.1', 'T1.2', 'idea', 'Separate real climbs from quote-artifact climbs before learning from them',
    'Label every climb by cause.', 'Only real climbs carry information.',
    'Replay live_tracker/history; flag minutes where a leg spread > 0.25.', 'untested', 'hint', '', [EX])
add('T1.2.2', 'T1.2', 'idea', 'Live entry after early legs resolve',
    'Buy a combo live once some legs have already won.', 'Could raise hit chance, but live prices move too.',
    'Compare live combo prices with outcomes.', 'lost', 'hint', 'Dropped by Ideas as a duplicate of IDEA-193/47.', [EX])
add('T1.3', 'T1', 'build', "Blaine's OT736F build: all 28 legs NO on points, lines well above season norms, only 3 games",
    'Paper-test this build style against the bot tickets that lost.',
    'It is a different construction: one side, one stat family, few games, high bars.',
    'Paper tickets built this way each slate; grade legs and tickets vs price.',
    'testing', 'partly',
    'OT736F still live at seeding. Leg-level check C1: NHL points NO 3+ hit 93.9% vs ask 89.0% (n=98, +5.3pp); NHL points NO 2+ 85.6% vs 83.9% (n=555, +1.4pp); NBA points NO 20+ 88.4% vs 87.7% (n=206, +0.9pp). NHL assists NO 2+ 83.8% vs 92.1% (n=37, -8.4pp). Direction favors high points-NO bars, but gaps are small and not game-cluster tested.',
    [OT, Q], feeds=True)
add('T1.3.1', 'T1.3', 'idea', 'NHL points 3+ NO as a core leg type',
    'Prefer NHL 3+ points NO over 2+ points NO and assists NO.', 'Highest hit-minus-ask in check C1.',
    'Game-clustered bootstrap of hit-minus-ask for NHL pts 3+ NO; then paper tickets.',
    'testing', 'partly', 'C1: 92/98 hit (93.9%) vs mean ask 89.0%; ask>=0.85 subset 75/78 (96.2%) vs 90.1%. Small n.', [Q], feeds=True)
add('T1.3.1.1', 'T1.3.1', 'idea', 'NHL 3+ points NO only for players whose season points-per-game is well below 3',
    'Add a player-level cushion filter to the 3+ NO leg.', 'Filters out stars who reach 3 points often.',
    'Split NHL pts 3+ NO legs by season points average; compare hit-minus-ask.', 'untested', 'hint')
add('T1.3.2', 'T1.3', 'idea', 'Few games per ticket (3) vs many (7-16)',
    'Test whether concentrating legs in few games changes ticket outcomes.',
    'Fewer games means fewer independent chances to fail, but more same-game correlation.',
    'Tickets by games spanned vs outcome; plus synthetic tickets from graded legs.',
    'inconclusive', 'hint', 'Only 32 graded tickets carry a ticket_won flag and none span 1-3 games, so real tickets cannot answer this yet; needs synthetic tickets.', [Q])
add('T1.3.3', 'T1.3', 'idea', 'All-NO, same-stat-family tickets',
    'Keep every leg on the same side and stat family.', 'Removes mixed failure modes (YES low lines, assists).',
    'Paper arm: all-NO points tickets vs mixed tickets, same payout band.', 'untested', 'hint', '', [OT])
add('T1.4', 'T1', 'idea', 'Blaine: "extrapolate from ideas" and keep a never-ending tree',
    'Every idea branches into more ideas; results update evidence.', 'Keeps idea generation from restarting.',
    'Count tested nodes and supported nodes per growth pass.', 'testing', 'hint', 'This tree is the implementation.', [])

# ---------------- T2 Leg selection ----------------
add('T2', 'GOAL', 'topic', 'Leg selection and construction', 'Which legs and leg types go into a ticket.', 'Most losses trace to specific leg types.', 'See children.')
add('T2.1', 'T2', 'idea', 'NO legs that lose by landing exactly on the line: move one rung safer',
    'A NO on "X+" loses when the player finishes with exactly X. Taking NO on "(X+1)+" survives that.',
    'Dec 12 losses included many NO legs landing on or just over the line.',
    'Share of NO misses exactly on the line; hit-rate gain from the next rung; then price cost of the next rung.',
    'testing', 'partly',
    'C3: of 288 NO player-prop misses, 188 (65%) landed exactly on the line; NHL points/assists/goals 136 of 174 (78%); NBA assists/rebounds 25 of 55 (45%); NBA points 8 of 33 (24%). C3b: one rung safer lifts NO hit rate from 86.2% to 95.2% overall (+9.0pp), NHL points +11.1pp, NHL goals +12.4pp, NBA points +3.0pp (n=2,093). The price of the safer rung is not yet measured, so this is not an EV result.',
    [Q, ID], feeds=True)
add('T2.1.1', 'T2.1', 'idea', 'Measure the price cost of the safer rung',
    'Compare NO ask at X vs NO ask at X+1 on the same player.', 'A 9pp hit gain is worthless if the price rises more than 9pp.',
    'Use graded adjacent rungs where the next rung was bought NO; otherwise pull public Kalshi candles for adjacent rungs.',
    'untested', 'hint', 'Only 43 adjacent-rung pairs exist in graded legs, too few; needs candle pull.')
add('T2.1.2', 'T2.1', 'idea', 'Apply the safer rung only where the boundary mass is largest (NHL count stats)',
    'NHL goals/assists/points are small integers, so P(exactly X) is large.', 'Biggest gain per rung in C3b.',
    'Per-series gain vs per-series price step.', 'untested', 'partly', 'C3b gain: NHL assists +15.8pp (n=57), NHL goals +12.4pp, NHL points +11.1pp.', [Q])
add('T2.1.3', 'T2.1', 'idea', 'Integer point mass implied by adjacent rungs (Ideas V-106a)',
    'Estimate P(final = X) from adjacent rung prices and compare with box scores.', 'Shows whether the market misprices the boundary.',
    'Adjacent rung prices vs observed frequency of landing exactly on X.', 'untested', 'hint', 'Ideas queued V-106a: 7 of 22 Dec 12 NO misses landed exactly on the threshold.', [ID])
add('T2.1.2.1', 'T2.1.2', 'idea', 'Two rungs safer on NHL 1+ goals/points NO',
    'For 1+ NO legs, a 2+ or 3+ NO may be much safer.', 'Boundary mass is largest at low counts.',
    'Hit rate and price by rung for NHL NO.', 'untested', 'hint')
add('T2.2', 'T2', 'idea', 'Leg cushion: how far a NO line sits above the player\'s season average (IDEA-356)',
    'Bigger cushion means the player needs a bigger outlier game to break the NO.',
    'OT736F legs were high-cushion points NO.',
    'Hit-minus-ask by cushion tercile, controlling for ask band.',
    'testing', 'partly',
    'C8 (NBA points NO, n=188 with >=5 prior games): low cushion (1.5-7.3 pts) hit 77.4% vs ask 81.4% (-4.0pp); mid (7.4-9.5) 87.1% vs 88.3% (-1.2pp); high (9.5-14.0) 93.8% vs 90.4% (+3.4pp). Monotone, but ~62 legs per tercile and ask already rises with cushion. NHL not covered (name matching found no NHL averages).',
    [Q, EX])
add('T2.2.1', 'T2.2', 'idea', 'Cushion relative to the player\'s spread, not just the average',
    'Use (line - mean) / sd so volatile scorers are penalized.', 'A 10-point cushion means less for a streaky scorer.',
    'Same tercile test with z-cushion.', 'untested', 'hint')
add('T2.2.2', 'T2.2', 'idea', 'Cushion using minutes-adjusted per-minute rates',
    'Adjust season average for expected minutes tonight.', 'Minutes changes move scoring more than form.',
    'Compare cushion vs minutes-adjusted cushion on graded legs.', 'untested', 'hint')
add('T2.2.3', 'T2.2', 'idea', 'Extend cushion test to NHL points NO',
    'Match NHL legs to players via box-score names.', 'OT736F had 16 NHL points NO legs.',
    'Build NHL ticker-to-player map, rerun C8.', 'untested', 'hint')
add('T2.3', 'T2', 'idea', 'Avoid low-bar NO legs (NHL assists NO, NHL 1+ points NO)',
    'Low bars break easily.', 'D4OJFS and JSAQWU lost on NHL assists NO.',
    'Hit-minus-ask by bar height.', 'testing', 'partly',
    'C1: NHL assists NO 2+ 83.8% vs ask 92.1% (n=37); NHL points NO 1+ 55.4% vs 66.9% (n=17 with ask). Ideas dropped the assists angle as a duplicate of IDEA-19/200.', [Q, OT])
add('T2.4', 'T2', 'idea', 'YES low lines and off games (Dec 14 style)',
    'Dec 14 ticket was 33 of 35 YES and lost on 3 YES legs.', 'YES legs fail when a player has an off game.',
    'YES legs hit-minus-ask, split by off-game flags.', 'inconclusive', 'hint',
    'C2: NBA YES legs hit at or above ask (rebounds YES +1.5pp, assists YES +2.6pp, points YES +1.0pp). Dec 14 misses: Podziemski 10+ pts YES (4), Herro 15+ pts YES (8), Strange 10+ rec yds YES (0), none pre-checked.', [Q, D14])
add('T2.5', 'T2', 'idea', 'Market-fallback legs (no model, p = ask) in combos',
    'Without a model edge, fallback legs cannot beat the price.', 'Dec 11: ~90% of leg instances were market_fallback.',
    'Fallback vs model legs hit-minus-ask.', 'lost', 'partly', 'Dec 11 fallback legs hit 90.2% vs ask 90.0%: priced right, no edge. Proposed fix F1.', [D11],
    sibling='Sibling: only use fallback legs in leg types with a scored positive hit-minus-ask record (e.g. NHL pts 3+ NO if confirmed).')

# ---------------- T3 Player on/off ----------------
add('T3', 'GOAL', 'topic', 'Player on/off-game signals', 'Player-level signals for who has an off or on game.', 'Lines get hit by individual player games.', 'See children.')
add('T3.1', 'T3', 'idea', 'Role and minutes flags for YES low-line busts',
    'Bench player, demoted tonight, low minutes recently, own rate below price.', 'Market under-prices off-game risk on low YES lines.',
    'Flagged vs unflagged YES legs hit vs ask.', 'won', 'partly',
    'off_on_game: flagged YES legs hit 72.8% vs ask 76.3% (n=114); unflagged 86.9% vs 84.3% (n=199), Dec 1-10 Kalshi legs.', [OO], feeds=True)
add('T3.1.1', 'T3.1', 'idea', 'Apply the YES off-game flags to the Dec 14 YES misses',
    'Check whether Podziemski, Herro or Strange carried a flag.', 'Would show if the flags catch this loss type.',
    'Look up pregame flags for the 3 missed legs.', 'untested', 'hint', '', [D14])
add('T3.2', 'T3', 'idea', 'On-game flags for high NO lines',
    'Own reach rate above implied, promoted to starter, hot last 3, key teammate out.', 'Would catch NO legs broken by big games.',
    'Flagged vs unflagged NO legs.', 'lost', 'partly',
    'off_on_game: weak separation; unflagged NO 90.3% vs ask 86.9% (n=226), flagged 86.4% vs ~85.7% (n=110); ~13 winners dropped per miss caught.', [OO],
    sibling='Sibling: use live in-game state instead of pregame flags to detect an on game early.')
add('T3.3', 'T3', 'person', 'DeMar DeRozan (DEN @ POR)',
    'His 20+ points NO leg was OT736F\'s weak leg after 17 points in the 2nd quarter; he also missed a Dec 12 NO (4+ assists, final on/over line).',
    'A single player can cap a whole ticket.',
    'Track players who appear in multiple misses across nights.',
    'testing', 'hint', 'DeRozan 20+ NO fell from ~93% pregame to ~19.5% live.', [OT, D12])
add('T3.3.1', 'T3.3', 'idea', 'Repeat-miss players: players who break NO legs on several nights',
    'Flag players with repeated NO misses relative to price.', 'Some players may be systematically mispriced on high lines.',
    'Per-player NO misses vs ask-expected across graded legs; check persistence out of sample.', 'untested', 'hint')
add('T3.3.2', 'T3.3', 'idea', 'Quarter-burst risk: players with a history of huge single quarters',
    'DeRozan scored 17 in one quarter.', 'Burst scorers can break a high NO line quickly.',
    'From play-by-play, measure variance of max-quarter points; relate to NO misses.', 'untested', 'hint')
add('T3.4', 'T3', 'idea', 'NHL season rates overstate "he always scores"',
    'Shrink NHL season point rates heavily.', 'Overstated rates make NHL NO/YES legs look safer than they are.',
    'Calibration of season rate vs outcome.', 'won', 'partly', 'off_on_game: NHL players at 80% season rate hit 67%; at 90% hit 75%.', [OO])

# ---------------- T4 Live-game state ----------------
add('T4', 'GOAL', 'topic', 'Live-game state', 'Using the live box score, clock and pace.', 'Live state tells the true chance when quotes are bad.', 'See children.')
add('T4.1', 'T4', 'idea', 'Price open legs from live stats plus time left',
    'Poisson/empirical remaining-production model for NO legs.', 'Gave 92% for the WSH@DAL legs when the tracker said ~51-60%.',
    'Backtest live-state probability vs later outcome on captured live legs.', 'untested', 'partly',
    'OT736F 9:13 PM: simple Poisson on season rate and ~3 min left gave 92% for the 7 WSH@DAL NO legs; all 7 won.', [OT])
add('T4.1.1', 'T4.1', 'idea', 'Weakest-open-leg ceiling',
    'A ticket\'s live chance cannot exceed its weakest open leg.', 'DeRozan NO at ~19.5% capped OT736F below 20%.',
    'Report weakest leg alongside ticket chance.', 'won', 'supported', 'OT736F: DeRozan NO ~19.5% ruled out 40-60%.', [OT])
add('T4.2', 'T4', 'idea', 'Early pace warning: a player far ahead of pace by halftime',
    'Flag NO legs where the player already has most of the line early.', 'Could guide live hedges or future leg choice.',
    'Halftime share of line vs final NO outcome.', 'untested', 'hint')
add('T4.3', 'T4', 'idea', 'Blowout minutes cuts',
    'Blowouts cut starters\' minutes, which helps high NO lines and hurts YES lines.', 'Changes both sides late.',
    'Live margin at end of 3rd vs leg outcomes.', 'untested', 'hint')

# ---------------- T5 Pricing and tracker artifacts ----------------
add('T5', 'GOAL', 'topic', 'Pricing and tracker artifacts', 'Quote problems and displayed-chance errors.', 'A wrong displayed chance leads to wrong conclusions.', 'See children.')
add('T5.1', 'T5', 'idea', 'Wide-book midpoint artifact (IDEA-353)',
    'When a leg book is wide late, the bid/ask mid misprices the leg.', 'Caused OT736F to read 0.71%.',
    'Label wide/pulled books at big live swings with no new lost leg; recompute with last tight quote or box score.',
    'testing', 'partly', 'Ideas preliminary: 147 drops of 50%+ or jumps of 2x+ with no new lost leg, 47 bounced back within 6 snapshots. Fixes a displayed number; creates no edge by itself.', [EX, OT])
add('T5.1.1', 'T5.1', 'idea', 'Simultaneous drops across tickets point to a quote artifact',
    'If many tickets drop at the same snapshot, suspect quotes.', 'Real game events hit fewer tickets at once.',
    'Count snapshots where many tickets drop together.', 'untested', 'partly', 'Dec 11: 16/20 and 17/20 live tickets dropped 50%+ at the same snapshot.', [EX])
add('T5.1.2', 'T5.1', 'idea', 'Price decided-but-unsettled legs from the box score',
    'Markets can be inactive before settlement.', 'Avoids stale quotes on finished legs.',
    'Compare inactive-market quotes with final box.', 'untested', 'hint', 'OT736F: 7 WSH@DAL legs decided at 9:19 PM stayed "open".', [OT])
add('T5.2', 'T5', 'idea', 'Is the tracker\'s live chance calibrated? (IDEA-354)',
    'Bin displayed live chance and compare with outcomes.', 'Needed before trusting any live number.',
    'Calibration by progress point, raw and corrected.', 'untested', 'hint', 'Too short: only 8 tracker dates. Also check false 100% snapshots (Dec 8 BSF2ZU, 2DK4L5).', [EX])
add('T5.3', 'T5', 'idea', 'Fill price vs fair product (combo markup)',
    'Combos can fill well above the product of leg prices.', 'Markup lowers EV directly.',
    'Price paid / prod(mid) and / prod(ask) per ticket.', 'won', 'supported', 'Dec 12: price/prod(mid) 1.38-3.06; all six failed the logged-only 1.05 EV gate and were placed.', [ID])
add('T5.3.1', 'T5.3', 'idea', 'Honest EV at prod(mid) as a paper refusal (V-173b)',
    'Count placed tickets with EV_mid >= 1.', 'Shows how often markup sank tickets.', 'Count over all placed tickets.', 'untested', 'hint', '', [ID])

# ---------------- T6 Correlation ----------------
add('T6', 'GOAL', 'topic', 'Correlation', 'Legs that win or lose together.', 'Correlated misses kill many legs at once.', 'See children.')
add('T6.1', 'T6', 'idea', 'Same-game NO player-prop misses cluster (H24)',
    'Same-game NO legs are partly one bet on a quiet game.', 'Dec 11: one NYR@DET game sank 7 NO legs.',
    'Dispersion ratio of per-game misses vs independence.', 'testing', 'partly',
    'C4: 168 games with 2+ NO player legs; dispersion ratio 1.61 (NBA 1.40 over 81 games, NHL 1.81 over 87 games); 54 games had 2+ misses. Above 1 means clustering; no CI yet.', [Q, D11], feeds=True)
add('T6.1.1', 'T6.1', 'idea', 'Cap same-game NO legs per ticket (F2: 3 per game)',
    'Limit exposure to one game.', 'Reduces clustered-miss damage.', 'Synthetic tickets with and without cap.', 'untested', 'hint', '', [D11])
add('T6.1.2', 'T6.1', 'idea', 'Game-script driver: high-scoring games break many NO scoring legs together',
    'Use game total / pace as a shared factor.', 'Explains why clustering happens.', 'Per-game misses vs final total relative to line.', 'untested', 'hint')
add('T6.2', 'T6', 'idea', 'Same-game same-side NO stacks on high lines (IDEA-355)',
    'High-line NO stacks might have joint above the product.', 'Would help few-game builds like OT736F.',
    'Synthetic stacks from box scores, observed vs independent all-hit.', 'untested', 'hint',
    'Low confidence. OT736F same-team stacks: DEN 7 legs joint 43.5% vs 42.0% independent; POR 5 legs 64.0% vs 67.7%. No boost.', [EX, OT])
add('T6.3', 'T6', 'idea', 'Shared legs across tickets on one night',
    'A reused leg can sink many tickets.', 'Dec 12: Dosunmu 8+ ast NO killed 3 tickets.',
    'Reused vs single-ticket legs hit rate.', 'inconclusive', 'hint', 'C6: legs reused in 3+ tickets hit 87.0% (n=368), in 2 tickets 87.3% (n=268), single-ticket 80.2% (n=5,654). Reused legs are not worse, but the groups differ in leg type and price.', [Q, ID])
add('T6.4', 'T6', 'idea', 'Market-type night shocks (IDEA-352)',
    'One stat type misses more on some nights.', 'Dec 12 assists missed 12 of 50 vs 6.76 expected.',
    'Night x market-type ICC of hit - mid.', 'untested', 'hint', 'Held by parent check: one night; cross-game same-day correlation ~0.', [ID])

# ---------------- T7 Timing ----------------
add('T7', 'GOAL', 'topic', 'Timing', 'When tickets are built and priced.', 'Timing changes prices and information.', 'See children.')
add('T7.1', 'T7', 'idea', 'Entry timing (IDEA-344)',
    'Buying earlier or later changes price.', 'Small savings possible.', 'Price by lead time.', 'lost', 'hint', 'Ideas: lost; 6.4% of legs bought >8h out; +0.41c saving at 8h.', [EX])
add('T7.2', 'T7', 'idea', 'Late injury/lineup news before tip',
    'Recheck injuries close to tip.', 'Role changes drive off games.', 'Legs whose player had a late status change vs outcome.', 'untested', 'hint')
add('T7.3', 'T7', 'idea', 'Pregame-only vs in-game builds',
    'Building after some games start uses live info.', 'Live info is strong but priced.', 'Compare pregame and in-game paper tickets.', 'untested', 'hint')

# ---------------- T8 Loss lessons ----------------
add('T8', 'GOAL', 'topic', 'Loss lessons', 'What killed recent tickets.', 'Each loss names legs to avoid next time.', 'See children.')
add('T8.1', 'T8', 'idea', 'Dec 11: 0 for 18',
    'Mostly NHL goals/assists NO plus CBB unders; NYR@DET and repeated CBB unders killed tickets.', 'Shows correlation and fallback legs.',
    'See children.', 'lost', 'supported', 'All 18 lost; 16 unique missed legs; 7 in NYR@DET; 2 CBB NO totals on the line.', [D11])
add('T8.1.1', 'T8.1', 'idea', 'CBB totals NO landing on or over the line',
    'CBB under/NO totals lost on exact lines.', 'Same boundary issue as player props.', 'CBB total NO misses on the line share.', 'untested', 'hint', '', [D11])
add('T8.2', 'T8', 'idea', 'Dec 12: six losses, NO legs on or just over the line',
    'Six tickets, 5-9 misses each; assists missed more than expected.', 'Motivates safer rungs.',
    'See children.', 'lost', 'supported', 'Misses per ticket 5/6/6/6/7/9 vs 4.42-6.98 expected; CBB legs below 0.80 floor all hit.', [ID, D12])
add('T8.2.1', 'T8.2', 'idea', 'Model-favored legs missed more than expected',
    'Legs where model_p - mid >= 3pp.', 'Model disagreement may flag risk, not value.', 'Misses vs expected on model-favored legs.',
    'testing', 'partly', 'Dec 12: n=37, 7 misses vs 3.99 model-expected and 5.49 at mid.', [ID])
add('T8.3', 'T8', 'idea', 'Dec 14: YES-heavy ticket lost on 3 YES legs',
    'Untracked fill, 35 legs, 33 YES.', 'YES legs fail differently from NO legs.', 'See children.', 'lost', 'supported',
    'Missed: Podziemski 10+ pts YES (4), Herro 15+ pts YES (8), Strange 10+ rec yds YES (0); no Pre-Flight check.', [D14])

# ---------------- T9 Tonight's tickets, teams and situations ----------------
add('T9', 'GOAL', 'topic', "Tonight's tickets, teams and situations", 'The tickets and games behind tonight\'s question.', 'Concrete cases to learn from.', 'See children.')
add('T9.1', 'T9', 'idea', 'OT736F (Blaine, 28 legs, 3 games)',
    'Track to settlement and grade every leg.', 'Direct test of the build style.', 'Record final result and missed legs.', 'testing', 'hint', 'Alive at 9:33 PM PT, 16 of 28 won.', [OT])
add('T9.2', 'T9', 'idea', 'WSH @ DAL wide late-game books',
    'Case study of the midpoint artifact.', 'Shows how displayed chance can be wrong.', 'Replay candles.', 'won', 'supported', 'YES asks 0.78-0.96 with bids 0.00-0.02; all 7 NO legs won.', [OT])
add('T9.3', 'T9', 'idea', 'D4OJFS and JSAQWU (Blaine, Dec 15) lost on NHL assists NO',
    'D4OJFS started near 0.7% and lost on Schaefer 2+ assists NO; JSAQWU lost on Eklund 1+ assist NO.', 'Contrast with OT736F.',
    'Compare leg types.', 'lost', 'hint', '', [OT])
add('T9.4', 'T9', 'idea', 'NYI @ UTA legs all won early',
    '9 NHL points NO legs won by 8:54 PM.', 'Early resolution lifts live chance.', 'Not a pregame signal.', 'inconclusive', 'hint', '', [OT])

byid = {n['id']: n for n in N}
for n in N:
    d = 0; p = n['parent']
    while p: d += 1; p = byid[p]['parent']
    n['depth'] = d
with open(OUT, 'w') as f:
    for n in N: f.write(json.dumps(n) + '\n')
print('wrote', len(N), 'nodes')
