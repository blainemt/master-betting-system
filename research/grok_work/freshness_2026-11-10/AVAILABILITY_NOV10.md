# Nov 10 availability note (for the 11 AM PT routines)

Written 2026-11-10 ~7:55 AM PT by Grok Bot. Sources are only what is already in the repo; nothing invented.

Saved forecast: `data/predictions/nba_2026-11-10.json`, generated 2026-11-09 12:36 PM PT, injuries as of 12:36 PM PT Nov 9. 207 players, 6 games.

Sources checked:
1. ESPN injuries capture, 5:23 AM PT Nov 10 (`research/overnight_nov3/dabble16_round_93/capture_v1/injuries.*`)
2. Official NBA injury report, 8:15 AM ET (5:15 AM PT) Nov 10 (same folder, `official.*`). 11 of 12 teams had submitted; one had not.
3. RotoWire lineups page, recorder receipt id 19066 in `data/snapshots.db`, fetched 7:42 AM PT Nov 10. It only lists depth-chart and injury-tagged players (89 of the 207 saved players).

## Now Out, but not Out in the saved forecast (11)

| Player | Team (as saved) | Saved status | ESPN 5:23 AM | Official 5:15 AM PT | RotoWire 7:42 AM | Saved projected minutes |
|---|---|---|---|---|---|---:|
| Keyonte George | UTAH | Day-To-Day | Out | Out | Out | 31.1 |
| Devin Carter | BOS | Not listed | — | Out | not listed | 25.0 |
| Nikola Topic | OKC | Not listed | — | Out | not listed | 18.5 |
| Adem Bona | PHI | Day-To-Day | Out | Out | Out | 15.9 |
| Trey Alexander | UTAH | Not listed | — | Out | not listed | 10.4 |
| Jonathan Mogbo | SAC | Not listed | — | Out | not listed | 9.9 |
| John Tonje | POR | Not listed | — | Out | not listed | 8.5 |
| Kobe Bufkin | UTAH | Not listed | — | Out | not listed | 7.7 |
| Amari Williams | BOS | Not listed | — | Out | not listed | 6.5 |
| Harrison Ingram | UTAH | Not listed | — | Out | not listed | 4.8 |
| Sean Pedulla | SAC | Not listed | — | Out | not listed | 4.1 |

RotoWire at 7:42 AM PT shows no extra Outs among the saved players beyond these. It confirms George and Bona; the other nine are bench players RotoWire doesn't list.

## Status got worse but not Out (still affects minutes)
- Tyler Herro (MIL as saved): Not listed → Questionable (official), Ques (RotoWire)
- Keegan Murray (SAC): Not listed → Questionable / Ques
- Cam Christie (LAC): Not listed → Questionable / Ques
- Giannis Antetokounmpo (MIA as saved): Not listed → Probable / Prob
- Lauri Markkanen (UTAH), Domantas Sabonis (SAC), Josh Hart (NY): Day-To-Day → Questionable

## Status got better
- Jordan Goodwin (PHX): saved as Out, and ESPN still said Out at 5:23 AM. RotoWire said Ques at 7:42 AM. PHX was not on the 8:15 AM ET official report. This is unresolved; don't treat him as either status until a fresh source settles it.

## What the 11 AM routines should do
The saved file is stale for availability (forecast made about 26 h before tip, 11 new Outs, 7 downgrades, Utah's rotation especially changed). Rebuild before using it. See REPORT.md, "11 AM rebuild".
