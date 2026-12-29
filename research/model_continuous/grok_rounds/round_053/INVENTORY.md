# Round 053 inventory: non-NHL pregame asks outside the protected databases
Read-only, Dec 16 2026 ~4:30–4:40 AM PT. No protected database opened (shadow_quotes.db and offfeed.db not opened either, since they are *.db). Nothing started or restarted.

| source | series | dates covered | pregame? | running now? | files |
|---|---|---|---|---|---|
| quote-time log | NBA props KXNBAPTS, KXNBA3PT, KXNBAAST, KXNBAREB | game dates Dec 3–13, plus Dec 14 and Dec 16 captured only ~18–21 h before tip | yes (pregame flag always True); near-tip (≤3 h) only for Dec 3–13 | no: last snapshot Dec 15 21:40 PT; no snapshots Dec 13 08:08 PT → Dec 15 20:44 PT | research/model_continuous/quote_time_log/log/snap_*.parquet |
| quote-time log | NBA game/spread/total KXNBAGAME, KXNBASPREAD, KXNBATOTAL | same as above; Dec 14 and Dec 16 ~18–35 h before tip | yes, early for Dec 14/16 | no | same |
| quote-time log | NCAAB game/spread/total | Dec 3–13 near-tip; Dec 14 and Dec 16 early; Dec 15 only 4 moneyline games | yes | no | same |
| quote-time log | NFL game/spread/total | Dec 3–14 (6 dates), early for Dec 14 | yes | no | same |
| overconf_fwd capture | NBA props PTS, AST, REB, 3PT, PRA | Dec 4–13 only | yes (decision time) | process running; next NBA capture planned Dec 16 3:00 PM PT; keeps only contracts with a model p | research/codex_manager/builds/2026-12-04_overconf_fwd/forward_captures.jsonl |
| forward tracker log | NBA props PTS, AST, REB, 3PT | slates Dec 3–13 | yes, median ~7.7 h before tip | log last written Dec 15 21:19 PT | research/forward_tracker/log.jsonl |
| forward tracker log | NCAAB game/spread/total | Dec 3–16 (Dec 15: 5 moneyline rows) | yes, median 12–23 h before tip | same | same |
| NCAAB capture | KXNCAAMBGAME, SPREAD, TOTAL, 1H series; TEAMTOTAL to Dec 13 | observed Dec 1–16, every 30 min | yes when observed before tip | yes: last run Dec 16 04:09 PT | research/ncaab/capture/quotes.jsonl, settled_last_pretip.parquet |
| quant_eq_r2 capture | team totals KXNBATEAMTOTAL, KXNFLTEAMTOTAL, KXNHLTEAMTOTAL, KXNHLSPREAD; NCAAB team total Dec 11–12 | Dec 11–16, every 20 min | yes when before tip | yes: data/2026-12-16.jsonl written 04:15 PT | research/codex_manager/builds/2026-12-11_quant_eq_r2_capture/data/*.jsonl |
| round files (history) | NBA points and threes, placement-time (~3 h before tip) | Oct 20 – Dec 14, 53 dates, with results | yes | n/a | grok_rounds/round_017/rows_exposed.csv |

Findings:
- NBA props (points, threes, assists, rebounds) have near-tip pregame asks only through Dec 13 in every file source. Dec 14 and Dec 16 exist only as early (~18 h) snapshots. The quote-time log is not writing now.
- NCAAB game lines and team totals are being captured now, including Dec 15–16.
- as-of capture (codex_manager/builds/2026-12-03_asof_capture) stores features, not asks.
