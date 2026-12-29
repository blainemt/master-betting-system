# Round 058 inventory: team totals (read-only, outside protected databases)

| source | series | dates | pregame? | results? | exposed / forward |
|---|---|---|---|---|---|
| research/ncaab/capture/settled_last_pretip.parquet | KXNCAAMBTEAMTOTAL | Dec 1–13 (11 dates) | yes, last quote observed before start | yes, from ESPN finals | exposed |
| quant_eq_r2 capture data/*.jsonl | KXNBATEAMTOTAL, KXNFLTEAMTOTAL, KXNHLTEAMTOTAL, KXNHLSPREAD, KXNCAAMBTEAMTOTAL (Dec 11–12) | Dec 11–16, every 20 min | yes when before tip | via settlements.jsonl | Dec 11–14 exposed; Dec 15+ forward |
| quant_eq_r2 joined/*.csv | same, decision row = last snapshot >= 3 min before tip | Dec 12, Dec 13, Dec 15 (Dec 14 lost) | yes, median 43 min before tip | yes | Dec 12–13 exposed; Dec 15 forward, not scored |

No earlier NBA/NFL/NHL team-total history with pregame asks and results was found in non-protected research files.

Data caveat on quant_eq_r2 joined asks: on overlapping NCAAB team-total contracts on Dec 12, the joined NO ask differs from the NCAAB capture's last pre-tip NO ask by a mean of +0.155 (range −0.96 to +0.86). Example: KXNCAAMBTEAMTOTAL-26DEC12CLEMTCU-TCU64 had NO ask 0.13–0.36 through 23:04 UTC, then 0.72 and 0.89 in the last two snapshots before the decision row. So the secondary pool is reported descriptively only, and not used for parlays.
