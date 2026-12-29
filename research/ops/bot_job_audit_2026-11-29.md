# Bot job audit — Sun Nov 29 2026, ~7:30–7:40 PM PT (read-only)

Method: agent transcripts, repo git log (all commits are authored "Grok Bot", so attribution is by commit-message prefix/path), data/ops heartbeats, research/model_continuous/supervisor.log, the process list, and read-only Kalshi API calls (/tmp/kq.py). No bets placed or cancelled, no bot messaged, no routines changed.

## Kalshi (live API, ~7:35 PM PT)
- Newest fills are B2 6YZ3ODCEJ (02:05Z = 6:05 PM PT) and B1 OT4EU24RG (01:51Z = 5:51 PM PT). There are **no fills after B2**.
- Open positions are only B1 (exposure $0.88) and B2 ($1.20). Both are unsettled. Cash is <redacted>.

## Per bot
| Bot | Status | Last real work | Evidence |
|---|---|---|---|
| Web Research Scout | WORKING, but in short bursts and not continuous; light on Firecrawl | 7:30 PM commit `scout: #48 NHL travel goalie, #44 addendum`; one commit about every 30 min all day (#19–#48) | It answered Blaine at 7:27–7:28 PM: "the last several scout runs were web search and direct page fetches only, with no Firecrawl." Literature lane spent 40 FC credits today (276 on Nov 24). FC remaining is 56,000 of 100k, far above the 15k floor. Many entries are re-logs (#40, #41, #46 flagged as re-logs by the parent). |
| Model Researcher | WORKING-ON-WRONG-THING / partly STALLED | supervisor round 118 started 7:30 PM. Rounds 111–117 (6:31–7:30 PM) **all WAITING: 0 new held-out comparisons**. The last productive held-out round was about 6:16–6:20 PM (round 103: 48 OOS) | IDEA_QUEUE `CURRENT 4` (held-out score of the frozen rule on Nov 29) is OPEN and outranks P1–P5, so every round re-checks settlements and exits WAITING. Separate codex lanes (historical_trends, nfl_props, playbook_claims, quirky_edges, mass_ext, …) produce the "Preregister …" factor commits. calibration_board.md was last updated **Nov 5**. CURRENT 3 already measured NBA p≥0.95 hitting 60.3% (n=179) and NFL 0.80–0.90 hitting 71.7% (n=407), but MODEL_CAP 0.95 is unchanged. I found no lane doing live clock/possessions-remaining. |
| Bet Placer | WORKING (scan-only), no unasked placement seen | Last placement B2 at 6:05 PM PT. Last transcript activity is the 6:07 PM fill report | No new Kalshi fill after 6:05 PM. 7:07 routine left no transcript or ledger trace. Grok Bot told it earlier that "scans are fine if they place nothing." Risk remains: I could not confirm from here that the routine code cannot place. |
| Results & Grading | IDLE-BY-DESIGN (correct no-op) | 6:11 PM commit 39a465a8c (graded 4 losses, cash <redacted> / 2 open); recap sent 6:12 PM | Nothing settled since then (B1/B2 still open on the API), so a silent 7:07 run is expected. The next useful run is after MIN@SAC / the B1/B2 legs settle. |
| Ideas Bot | WORKING (on request) | 6:21 PM commits (IDEA-48 corrections). Afterwards Blaine asked "Any new ideas based on this weekend"; it launched a background subagent "Weekend ideas from real tickets" and told him so | No new file in research/ideas after 6:21 PM yet. Subagent completion time is unknown. |
| Strategy Lab | IDLE-BY-DESIGN (between 2h cycles) | 6:16 / 6:19 PM Cycle 16 Exp 24 + correction (34054a862, a7f9efe31) | SL-2 is queued, waiting on the remaining legs to settle. The next cycle is expected around 8:12 PM. Scout #43–#45 are parked, not tested. |
| Dabble Picks | IDLE-BY-DESIGN | 10:55 AM, Nov 29 slip delivered | Daily job only. |
| Freebuff | IDLE (no job) | Transcript's last activity is Oct 28 2026 (confident-picks wave23) | No wave process running. Whether it has a routine is unknown. |

## Why Scout's routine reported success but Blaine still had to prod it
The routine fires every 30 min. Each run does one short pass (web search plus direct fetch), logs about one hypothesis, commits, and ends. "Succeeded" means that one pass finished. Between runs nothing is researching. The passes skipped Firecrawl and often re-logged known papers. From Blaine's side that looks like it isn't really researching. It is not stalled, auth-broken, or out of credits (56k remaining).

## Not done
- Did not change any routine, queue, or model, and did not message any bot.
- Draft keep-working / refocus messages are in the parent report, not sent.
