# Live X Alpha List Hits

Automated triage log from Blaine's private X List "AI & Betting Alpha" (`2135956042349482404`).

## 2026-12-25 06:15 PT — @betashop (`2136465547822838217`)
- **URL:** https://x.com/betashop/status/2136465547822838217
- **Author:** Jason Goldberg (`@betashop`, Founder & CEO @senpi_ai)
- **Summary:** Follow-up to his "38 Lessons on Agentic Trading" & "Learning Loops" (previously triaged into `XRES-033`). Shows a live daily agentic trading supervisor ("Dot") comparing live strategies vs paper/shadow variants across 291 owned + 2,390 public simulations (366 with >=20 closes) using **paired same-period control-vs-variant tests with repeated-look (sequential) and multi-variant corrections** before issuing a statistical **"stick or switch"** decision. Even with a +21.2pp raw paired advantage (95% CI -9.1 to +54.9), the loop held firm: *"No statistically established replacement yet. Nothing was changed."*
- **Why worthy:** Extends `XRES-033` (static start-date noise floor + Holm-Bonferroni trial deflation) into a **daily sequential / anytime-valid "stick-or-switch" promotion gate** for our continuous betting-model learning loop so nightly peeking across shadow/paper variants never promotes noisy short-sample winners.
- **Queued task:** `XRES-LIVE-2136465547822838217` (`research/freebuff_runs/queue/XRES-LIVE-2136465547822838217.txt`)

## 2026-12-26 14:05 PT — author_id 1774195640240947200 (`2136944352773779512` + thread)
- **URL:** https://x.com/i/status/2136944352773779512
- **Summary:** Sim-vs-market prop/game outputs for Commanders vs Vikings: Diggs o41.5 rec yds 62% vs 50% market; Jayden Daniels o17.5 completions 78% vs 52%; Vikings 70% win, avg 27-19; conditional swings (Cousins 2+ INT -> MIN 70%->43%).
- **Why worthy:** Concrete published probabilities give a gradable external sim source; worth testing as a consensus/disagreement feature and leg veto for NFL props, plus a correlation input for SGP legs. Large gaps (26pp) are suspect — calibration audit decides.
- **Queued task:** `XRES-LIVE-2136944352773779512` (`research/freebuff_runs/queue/XRES-LIVE-2136944352773779512.txt`)

## 2026-12-26 14:35 PT — author_id 2103106161549422592 (`2136952075145838812`)
- **URL:** https://x.com/i/status/2136952075145838812
- **Summary:** Minute-level Kalshi vs Polymarket pull for Rams vs Seahawks: books within 1c most of the game; widest gaps occurred when Kalshi repriced first and Polymarket followed ~1 min later, never the reverse.
- **Why worthy:** Concrete cross-venue price-discovery/lead-lag claim; testing which venue (Kalshi, Polymarket, sharp books) leads live markets tells us whether stale Kalshi quotes are exploitable and gives a live stale-quote input for leg selection and cash-out logic. Single-game anecdote — the audit decides.
- **Queued task:** `XRES-LIVE-2136952075145838812` (`research/freebuff_runs/queue/XRES-LIVE-2136952075145838812.txt`)


## 2026-12-27 03:15 PT — author_id 1660169589903294464 (`2137144555770396715` + `2137144558911987927`)
- **URL:** https://x.com/i/status/2137144555770396715
- **Summary:** Polymarket two-sided 1c-99c bid bot: $61,743 in July vs $578 Dec-to-date; in a July week, >=90c fills returned 0.7% while <=30c fills made 63% of profit (author's math from public trades).
- **Why worthy:** Concrete price-band P&L decomposition — tests longshot-panic maker edge, regime dependence, and whether 90%+ legs carry thin edge (relevant to *PROT YES floors and maker execution). Single-wallet anecdote — the audit decides.
- **Queued task:** `XRES-LIVE-2137144555770396715` (`research/freebuff_runs/queue/XRES-LIVE-2137144555770396715.txt`)

