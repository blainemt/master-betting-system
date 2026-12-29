# Round 054 report (paper only)
Prereg ebbf86933, committed after read-only data checks and before any round 054 scoring or build. Twelfth round under EXPONENTIAL_LOOP.md. NHL in-sample branches stay parked. No messages, no live quote, preview or order, no process started or restarted. Nothing on Dec 15 or later was scored, and no frozen rule was scored.

VERDICT_SUMMARY: Nothing is SUPPORTED.
- Capture: no near-tip NBA prop asks were written for Dec 14 or Dec 15. The quote-time log's last snapshot is Dec 15 21:40 PT and holds Dec 16 NBA props only about 18 h early. overconf_fwd plans an NBA capture for Dec 16 at 3:00 PM PT, but it keeps only contracts with a model probability.
- NBA shortfall: ask age cannot separate timing from pricing, because 12,622 of 12,650 NBA NO legs were quoted within 0.5 h of tip. By rung, threes 3+ to 6+ are −2.4 to −4.1 pp in both halves; points 21+ are about 0 (−0.6 to +1.5 pp). The shortfall looks like pricing, concentrated in threes and lower points lines.
- OXWOEE shape: single-game NBA all-NO stacks with assists and rebounds are below 1 after markup: MIX 10x 0.48 [0.26, 0.73], 20x 0.44 [0.15, 0.84], 50x 0.65 [0.11, 1.51]. Points + threes alone reach 10x in only 36% of games.
- NCAAB: a partial style fit. Alt spread/total NO legs are about at the ask (−1.22 pp / −0.01 pp). Slate-wide parlays are below 1 after markup (10x 0.80, 20x 0.67, 50x 0.61) and about 1.05 before markup.
- Cash-out: leg-level 1-minute candles exist only for Dec 15 legs. Combo-level paths in tracker history are model hit percentages, not sell prices. A paper cash-out study is not possible on exposed slates from these files.

## T1 — L29 capture check (read-only, 4:41 AM PT)
- Quote-time log: no new snapshots since Dec 15 21:40 PT, and no snapshot process running. The Dec 16 04:40–05:30 UTC snapshots hold NBA props for the Dec 16 slate about 18 h before tip.
- overconf_fwd: running; forward_captures.jsonl last written Dec 15 20:34 PT; latest NBA prop rows are for the Dec 13 slate. Its log lists the next NBA capture at Dec 16 23:00 UTC (3:00 PM PT). Even then it keeps only contracts with a model probability.
- Forward tracker: log.jsonl last written Dec 15 21:19 PT; NBA props through Dec 13.
Call: no near-tip NBA prop asks exist for Dec 14–15 in non-protected files, and nothing yet guarantees near-tip, unfiltered Dec 16 NBA prop asks.

## T2 — L28 NBA shortfall by ask age and rung (descriptive)
Ask age (NO .80–.97):
| group | age | n | hit − ask |
|---|---|---|---|
| points + threes | ≤ 0.5 h | 12,622 | −2.37 pp [−3.09, −1.66] |
| points + threes | 0.5–2 h | 26 | +3.58 pp [−8.62, +13.43] |
| points | ≤ 0.5 h | 5,959 | −1.41 pp [−2.26, −0.59] |
| threes | ≤ 0.5 h | 6,663 | −3.23 pp [−4.17, −2.32] |
Almost every quote is within minutes of tip, so the shortfall is not stale-quote timing.

By rung:
| rung | n | hit − ask | halves |
|---|---|---|---|
| threes 1+ | 49 | −29.12 pp [−42.49, −14.57] | −30.3 / −27.1 |
| threes 2+ | 292 | −2.08 [−5.93, +1.55] | −5.6 / +1.3 |
| threes 3+ | 1,778 | −3.12 [−4.67, −1.64] | −3.9 / −2.2 |
| threes 4+ | 2,563 | −3.40 [−4.68, −2.13] | −3.3 / −3.5 |
| threes 5+ | 1,781 | −2.36 [−3.73, −1.06] | −2.3 / −2.4 |
| threes 6+ | 219 | −4.08 [−8.79, +0.52] | −5.7 / −1.9 |
| points ≤ 15 | 1,866 | −2.52 [−4.19, −1.01] | −2.9 / −2.1 |
| points 16–20 | 1,924 | −2.04 [−3.62, −0.62] | −2.1 / −1.9 |
| points 21–25 | 1,134 | −0.56 [−2.29, +1.20] | +0.4 / −1.7 |
| points 26–30 | 654 | +1.49 [−1.09, +3.91] | +0.6 / +2.8 |
| points 31+ | 390 | −0.62 [−4.17, +2.87] | −0.5 / −0.8 |
Call: pricing, not capture timing. The shortfall sits in threes at every rung and in points lines up to 20. Points 21+ NO legs are about fairly priced. PKOKQD was all threes.

## T3 — L28 OXWOEE shape: single-game NBA all-NO stacks with assists and rebounds
Data: quote-time log NBA points, threes, assists and rebounds asks, last snapshot before tip within 6 h (median 19.6 min), Dec 4–13, 45–48 games. Settled results joined by ticker from overconf_fwd forward_grades.jsonl (about 87% of eligible tickers graded). This is exposed history; it is not in the round files themselves but is outside the protected databases.

OXWOEE leg mix (from live_tracker/blaine_open_won_learn_2026-12-15.md): 38 NO legs in one game (DEN@POR): 14 points, 10 threes, 9 assists, 3 steals, 1 PRA, 1 stocks. It had no rebounds legs. Mean pre price 90.0%, lowest 83.5%, about 20.6x.
OT736F: 28 NO legs in 3 games: 12 NBA points (DEN@POR) + 16 NHL points 2+/3+, 21.3x.

Leg level (NO .80–.97): threes −2.36 pp [−4.98, +0.10]; assists −2.55 [−5.19, +0.18]; rebounds −1.74 [−3.93, +0.30]; points −0.81 [−4.38, +2.36].

Main seed 54, R_adj after markup:
| arm | band | build | R_adj | hits in games | top game | without top 2 games | halves | seeds |
|---|---|---|---|---|---|---|---|---|
| MIX | 10x | 100% | 0.48 [0.26, 0.73] | 37 of 45 | 18% | 0.35 | 0.65 / 0.37 | 0.46–0.52 |
| MIX | 20x | 100% | 0.44 [0.15, 0.84] | 20 of 45 | 32% | 0.23 | 0.77 / 0.24 | 0.42–0.48 |
| MIX | 50x | 84% | 0.65 [0.11, 1.51] | 6 of 43 | 54% | 0.21 | 1.42 / 0.21 | 0.47–0.65 |
| PT3 | 10x | 36% | 1.25 [0.22, 2.46] | 11 of 34 | 42% | 0.39 | 2.12 / 0.95 | 1.20–1.26 |
| PT3 | 20x | 1% | EMPTY | 1 of 2 | 100% | — | — | — |
| PT3 | 50x | 0% | no builds | — | — | — | — | — |
No markup, MIX: 10x 0.72 [0.46, 1.02], 20x 0.64 [0.28, 1.08], 50x 0.79 [0.18, 1.68]. Adverse markup, MIX: 0.40 / 0.39 / 0.56.
Paired MIX − PT3 at 10x: −$0.35 [−1.05, +0.16] per game over 34 games.
Call: the OXWOEE shape (MIX) is REFUTED as an edge on exposed history. PT3 at 10x is above 1 on point estimates but builds in only 36% of games, its CI includes 1, and it drops to 0.39 without the top 2 games. Adding assists and rebounds makes single-game stacks reach 20x–50x, but it does not improve returns.

## T4 — L29 NCAAB alt spread/total NO parlays
Style fit: partial. NO on an alt spread means the listed team does not win by more than the line; NO on an alt over means the game stays under a high total. These are game lines, not player props.
Data: research/ncaab/capture/settled_last_pretip.parquet, last pre-tip quote, Dec 1–14. Alt = spread strike at least 6.5 above the game's main line, or total strike at least 10 above the main total. NO ask .80–.97.

Leg level:
| group | n | NO hit − ask |
|---|---|---|
| alt spread NO | 1,831 | −1.22 pp [−3.18, +0.73] |
| alt total NO (under high total) | 2,144 | −0.01 pp [−2.63, +2.26] |
| near-main spread NO | 593 | −3.38 pp [−7.19, +0.16] |

Slate-wide parlays, one leg per game, main seed 54:
| band | build | FIT R_adj | ADV | no markup | without top 2 dates | seeds |
|---|---|---|---|---|---|---|
| 10x | 62% | 0.80 [0.45, 1.14] | 0.67 | 1.06 [0.63, 1.47] | 0.62 | 0.72–0.80 |
| 20x | 53% | 0.67 [0.26, 1.10] | 0.58 | 1.04 [0.54, 1.56] | 0.41 | 0.67–0.83 |
| 50x | 40% | 0.61 [0.30, 0.91] | 0.54 | 1.05 [0.45, 1.60] | 0.44 | 0.50–0.84 |
Halves FIT: 0.84/0.75, 0.58/0.78, 0.60/0.62.
Call: not an edge after markup. Before markup the parlays are about 1.05, better than NBA props, but the markup from non-NHL fills (about 1.4) takes them below 1. Build rates of 40–62% reflect slates where one leg per game cannot reach the band. A forward check is possible because NCAAB is captured now, but nothing here justifies one beyond watching.

## T5 — cash-out angle (read-only)
- live_tracker/ot736f_study/candles_1m.json: 1-minute Kalshi leg candles (bid/ask) for 103 legs on Dec 15, including DEN@POR legs from OXWOEE, OT736F and PKOKQD, from about 4:04 PM to 9:29 PM PT. These are Dec 15 legs, which this loop may not score, and they cover legs, not combo contracts.
- live_tracker/history/*.json: 881 tracker snapshots Dec 8–16 with each ticket's hit_pct, won, lost, open and status. This includes OT736F, PKOKQD and OXWOEE on Dec 15. hit_pct is the tracker's model-style chance, not a sell price, and the OT736F study showed it can swing on wide books.
- Combo contract price paths (the price Blaine could sell at) were not found in non-protected files.
Call: a paper cash-out study needs combo bid paths, or leg bid paths that can be combined, for exposed slates before Dec 15. Neither exists here. The Dec 15 leg candles could support a descriptive path study later, but that would be scoring Dec 15, which is not allowed now.

## Who missed
- T3 MIX 20x: Dec 13 Danny Wolf assists 4.0 NO (.81), Jayson Tatum threes 5.0 NO and assists 10.0 NO; Dec 6 Shai Gilgeous-Alexander assists 10.0 NO, De'Andre Hunter points 25.0 NO and rebounds 8.0 NO.
- T3 MIX 50x: Dec 7 Naz Reid rebounds 12.0 NO, Scottie Barnes points 35.0 NO, Jamal Shead assists 8.0 NO.
- T4: Dec 6 Texas A&M spread 67.5 NO, high-total unders on Dec 6 and Dec 13, Dec 9 UTA–SFA total 165.5 NO.
Why: players and games clearing high alternate lines; assists and threes legs bust more than their asks imply. No pregame signal tested.

## Ledger changes
- L28 updated: shortfall is pricing, in threes and points ≤ 20; OXWOEE-shape MIX stacks below 1.
- L29 updated: no near-tip NBA prop asks Dec 14–15; NCAAB alt NO parlays below 1 after markup.
- New L30: cash-out paths.
- NHL parking note unchanged.

## Next tests (tagged)
1. L28 (rung pricing): NBA points 21+ NO legs alone, single-game and slate-wide, since they are about fairly priced at leg level. Only if it is not just another re-slice; otherwise park.
2. L29 (forward): read-only check after Dec 16 3 PM PT whether overconf_fwd wrote Dec 16 NBA prop rows, and whether the quote-time log resumed.
3. L30 (cash-out): look for combo bid histories in non-protected files for exposed slates; if none, record cash-out as untestable.
4. L29 (NCAAB forward): optional watch only; no edge after markup.
