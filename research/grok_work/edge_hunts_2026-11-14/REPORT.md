# Edge hunts (2026-11-14, Grok Bot, no Codex). Paper only, nothing placed, nothing deleted, recorder/watchdog/:8787 untouched.

## Hunt A: news latency (historical, Oct 21–Nov 14, recorded data)
Sources: `news_event` (ESPN injuries, NBA official PDF, RotoWire lineups) and `kalshi_ladder_snapshot` (Kalshi refreshes about every 20–30 min),
settled via the public Kalshi API (`hunt_a_extract.py`, `hunt_a_analyze.py`, `hunt_a_team.py`).
- 1,112 deduped NBA/NHL news events. Only **25 were genuine surprises**: the player still had a live Kalshi ladder before the news (14 out/scratch, 11 questionable/doubtful). Most "outs" are long-term injuries that Kalshi never listed.
- **Kalshi voids own-player props when the player doesn't play.** All 155/155 tickets settled "scalar" at a fair price. Buying NO on a scratched player's overs is not a trade.
- Our detection is slow. The median news window between ESPN polls is 42 min, and the first Kalshi snapshot comes a median 10 min after detection. With that lag, Kalshi reached half of its eventual move a median **+3.7 min** after we saw the news, and in 48% of cases it had moved *before* we did. On out/scratch news, teammates' ladders had already made their whole move (+2.2c of +2.1c) by the first snapshot after detection.
- Paper taker at the first post-detection ask, held to settlement with the fee:
  - teammate overs after an out: −6.1c/leg [−12.5, +1.0] (677 legs, 12 events); stale-only −2.0c [−8.6, +5.4]
  - injured-team spreads: +5.7c [−20, +26] (246 legs, 14 events), pure noise
  - own-player NO after questionable/doubtful: +3.5c [−5.2, +13.3] (161 legs, 10 events)
- **Verdict:** no measurable latency edge with the data we have. The recorder is too slow to measure lags under about 20 min, so I built a 3-minute watcher (`news_latency_watch.py`, own DB `data/edge_watch/news_watch.db`, changed quotes only, about 13 s/run, skips the Kalshi poll if free disk is under 8 GB). The forward test is pre-registered in `PREREG_HUNT_A_2026-11-14.md`.

## Hunt B: category scan (`hunt_b_scan.py`, results in `hunt_b_results.json`)
Kalshi: 120,379 settled legs from the last pregame quotes (NBA 76k / NHL 26k / NFL 19k), both sides of 68k tickers.
- Discovery (to Nov 7): 81k legs, 195 games. Holdout (Nov 8–13): 39k legs, 87 games.
- 281 non-redundant cells (sport × market × side × one of: price bucket, ladder rung, role, favorite/underdog, quote age, book width).
- BH q=.10: 153 pass (BY: 95). Holdout-confirmed (same sign, one-sided p<.05, |effect| ≥ 2pp): **45 cells, every one negative.**
**No category is profitable to buy at Kalshi's ask, after fees or before.** The confirmed findings are all "this costs more than it's worth":
- Wide books (ask−bid > .06): −7.8pp (discovery) / −8.2pp (holdout). Our existing ≤.06 rule is right.
- Across NBA/NHL legs with ask ≥ .75, hit runs 3.3pp / 2.5pp below the ask. In tight books only, NBA prop NO .85–.95 is −1.2 / −1.4pp (p≈.10 each). That is small per leg, but across 40 legs it roughly halves the true joint chance compared with the joint chance at the asks.
- NBA PRA legs are rich on both sides (−5 to −11pp). That supports the existing no-PRA rule.
- NBA low-rung NO ("won't get 2+ reb/ast") is rich by 8–13pp.
Dabble: 21,855 legs vs sharp no-vig. 80 cells, BH 11, BY 0. **One survivor:** NBA Points+Rebounds **More** hits 45.7% vs 52.1% no-vig (−6.5pp, n=775) and −8.6pp in the holdout (n=360).
H_SPREAD (kept separate, not counted): in independent pre-lead data (Oct 21–Nov 9, all alt-spread NO with ask ≥ .75), the favorite "won't cover by N" ran −6.0pp (n=1,147, 185 games, p=.02) and the underdog +1.1pp. It is still governed by its own Nov 14–16 pre-registration.
Pre-registered for Nov 14–20: `PREREG_HUNT_B_2026-11-14.md` (B1–B4); evaluator `hunt_b_forward_eval.py`.

## Bottom line
Neither hunt found a way to make money by *buying* mispriced Kalshi legs. What survived is defensive:
- wide books, PRA legs, low-rung NOs and favorite alt-spread NOs are overpriced
- Dabble PR More underperforms
- joint chances computed at Kalshi asks overstate long tickets
