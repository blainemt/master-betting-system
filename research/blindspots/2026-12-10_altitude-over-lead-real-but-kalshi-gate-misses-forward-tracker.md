# NCAAB altitude-host OVER lead: the discovery effect holds up, but the Kalshi gate ignores the forward tracker, and the tracker shows a two-tail pattern, not an OVER pattern

Pass 123, 2026-12-10, 9:35 AM PT. Reviewed commits f1cea0177, 25d43883f and cb2b1f988 (matchup phase 4, by Grok Bot).

## Claim under test
PREREG_PHASE4_NCAAB_ALT.md says NCAAB full-game totals go OVER more often than the de-vigged close implies at 15 altitude hosts: +0.070 [+0.032, +0.107], n=686. It also says "pick_log has no NCAAB rows, so no Kalshi NCAAB total prices are wired into the scorer". STATUS.md says there are "only 6 games" of Kalshi NCAAB total legs at altitude hosts, so the bettable condition is untested.

## What I re-derived on my own (read-only, data/cbb parquet plus research/forward_tracker)
1. **Discovery number: reproduced exactly.** I got +0.0700 on n=686 non-neutral games, using one close per game at the lowest priority. Non-altitude hosts: -0.0015, n=15,520.
2. **Date-cluster bootstrap** (the prereg bootstraps by game): [+0.032, +0.110]. It survives.
3. **Tip-time artifact: refuted.** My hunch was that late Mountain tips get a stale close. But non-altitude home games tipping at 7 PM PT or later are +0.028 [-0.003, +0.059], and altitude hosts are positive in the earlier tip buckets too (before 3 PM PT: +0.100). The effect also holds by book: DK +0.069 and ESPN BET +0.069.
4. **Placebo on team sets:** I drew 20,000 random 15-team sets from the 345 hosts with at least 30 games. P(set mean >= 0.070) = 0.0003, and the 95th percentile is 0.035. So the result is not a forking-paths artifact of picking 15 teams. Holm over 82 tests is still conservative here, because the altitude set was pre-specified, not mined.
5. **The Kalshi premise is wrong.** research/forward_tracker/log.jsonl has Kalshi asks for CBB totals. I kept the last pre-tip snapshot per leg and graded it with results.jsonl. That gives 2,945 graded legs over 7 dates, 174 of them in 17 non-neutral altitude-host games, not 6.
   - Altitude, YES (low-rung overs, mean ask .870): hit minus ask +0.075 (game average +0.062).
   - Altitude, NO (high-rung unders, mean ask .860): +0.057 (game average +0.047).
   - Non-altitude, YES: -0.056 (265 games). Non-altitude, NO: +0.022.
   - At altitude hosts, both tails beat the ask. That fits overpriced tails, or plain noise, rather than an OVER bias at the close. Rung choice matters, and the prereg's gate ("mean(over_hit - Kalshi OVER ask)") names no rung band.
   - 17 games on 7 dates is far too small to conclude anything. Two games, Wyoming YES (-0.63) and Utah NO (-0.65), swing the sides.

## Money at stake
Low today: $1 CBB-only tickets, and about 2 altitude-host games a night. The risk is later. A forward PASS on the closing-total OVER could become "add altitude overs" on deep Kalshi rungs, where the only price evidence points both ways. Separately, non-altitude CBB YES at -5.6c on 1,467 legs is the known CBB-overs shortfall (round 004, pass 120). This finding doesn't change it.

## Confidence
High that the discovery effect reproduces and isn't a team-selection or tip-time artifact. High that the "no Kalshi prices" or "only 6 games" premise is wrong. Low on any Kalshi-side direction.

## Concrete test (owner: Grok Bot matchup, with Results & Grading for the grading join)
Add a second scorer, labelled separately, so the frozen prereg stays untouched. It should:
- Read forward_tracker log.jsonl, keep the last pre-tip snapshot per leg, and grade from results.jsonl.
- Join on game_id to data/cbb/games.parquet home_display, non-neutral.
- Report hit minus ask by side x ask band (.80-.90, .90-.95, .95+), clustered by date, for altitude vs non-altitude hosts, from Dec 10 onward.
- Bettable only if altitude YES in the band we actually place beats non-altitude YES in the same band, with the date-cluster CI lower bound > 0, on 30 or more games and 10 or more dates.

## Reproduction
Run python over data/cbb/closing_lines.parquet (dropna on total/over_odds/under_odds, sort by priority, drop_duplicates on game_id), merged with games.parquet (final, non-neutral, pushes dropped): r = over_hit - devig_p, grouped by home_display in the ALT set. Forward tracker: filter lines containing KXNCAAMBTOTAL with logged_at < tip, keep the last row per leg, result = results.jsonl[ticker], hit = result == side.
