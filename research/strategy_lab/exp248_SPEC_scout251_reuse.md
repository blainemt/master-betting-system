# Exp 248 SPEC — Scout #251 leg reuse (winner's curse) back-OOS on independent legs
Written 11:55 AM PT Dec 9 2026 (claimed 11:55 AM PT, owner routine-2026-12-09-1152). Exploratory, hash-locked before any outcome of the slice below was read. No new formal prereg. Paper only.

Hypothesis (scout-2026-12-09-251): legs reused on many of our real Kalshi tickets underperform their ask, esp. sub-0.80 asks (scout: ask<.80 on 4-7 tickets -5.6pp, n 53; 8+ tickets -12.4pp, n 20), single-use legs on price.

Independence: the scout used only legs on the 247 tickets whose combos rows carry outcome + side_ask. 103 further tickets (leg_grades rows only, no side_ask) carry 1,363 legs that appear on NO scout ticket; 1,209 of them are priced (first-fill 1-min candle ask) and settled by Kalshi public GET in research/strategy_lab/exp237_backfill/legs_table.json (Exp 237). Slice = those 1,209 legs, leg dates Oct 3 - Dec 1 2026 (earlier than / disjoint from the scout's legs). Counts of n by cell were looked at (no outcomes) before locking: ask<.80 reuse>=3 n 61, reuse>=4 n 13.

Reuse count = number of distinct tickets (all 350 combos tickets with a leg list in data/real_kalshi_combos.jsonl, any row type) containing (market_ticker, side).
Metrics: hit - ask (pp) and e at ask after fees e = y - a - 0.07 a(1-a) (c). CIs: 95% game-cluster bootstrap (event key = ticker part 2), B=4000, seed 248; date-cluster as secondary.

PRIMARY (A): ask<0.80, reuse>=3: hit-ask. (B) contrast = hit-ask(reuse>=3, ask<.80) - hit-ask(reuse=1, ask<.80), game-cluster bootstrap.
Scout cell (C, descriptive): ask<.80, reuse>=4.
Rule: SUPPORTED iff B < 0 with CI upper < 0 AND A < 0. KILLED iff A >= 0 (scout's kill: they hit >= ask). Else INCONCLUSIVE. Below 14 dates or <150 legs in A -> also labelled UNDERPOWERED.
V-308a spec curve (18 specs): reuse threshold {>=2, >=3, >=4} x ask cut {<.75, <.80, <.85} x sports {all, excl NFL+CFB}; statistic = contrast vs reuse=1 under same cut/sports. Freeze-worthy only if >=75% negative and >=25% CI upper < 0.
Forward (spec only, no new ledger): at the first cycle with >=150 settled placed legs (exp233 collect, leg date >= Dec 10) with ask<.80 on 4+ tickets, compute the same A and B; kill if A >= 0.
m cells: A, B, C + 18 spec = 21.
