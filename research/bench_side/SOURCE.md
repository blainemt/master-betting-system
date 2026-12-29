# Source investigation (2026-10-21)

Found: My First Million episode 674, **He made $100m betting on the NBA… here’s how**, February 7, 2025; guest **Haralabos Voulgaris**, with Sam Parr and Shaan Puri.

- [Publisher episode listing on Apple Podcasts](https://podcasts.apple.com/ca/podcast/he-made-%24100m-betting-on-the-nba-heres-how/id1469759170?i=1000689963550) confirms episode identity; [original show video](https://www.youtube.com/watch?v=eQF1oLwdWcM) identified via search/transcript indexes. Video/audio was not independently listened to.
- [Publisher show notes reproduced by Podcast Rex](https://podcastrex.com/shows/my-first-million/he-made-100m-betting-on-the-nba-heres-how): title, date, guest, episode number. Its YouTube link is a general playlist, not verified episode video.
- [Timestamped third-party transcript](https://podscripts.co/podcasts/my-first-million/he-made-100m-betting-on-the-nba-heres-how), approximately 18:16–21:38. Audio/video wording independently verified: **UNKNOWN**. Transcript has obvious recognition errors and an internally inconsistent numerical example; do not use its illustrative scores as measured evidence.

Claim, paraphrased from that transcript: visitors choose the first-half basket. Most preferred offense near their bench first, defense second; a few coaches reversed this. Nearby coaches could direct defense, lowering that half's scoring. Half-total pricing inadequately reflected this, creating first-half unders / especially second-half overs for reverse-choice road teams; late fouls and overtime helped overs. Named: Jerry Sloan/Utah Jazz, Eddie Jordan/Washington Wizards, Byron Scott/New Jersey Nets; Minnesota sometimes switched. Specific arenas, exact seasons, third coach identification beyond these names, verified profit, stakes and closing lines: **UNKNOWN**. This concerns combined game **half totals**, not a verified team-total or full-game-total strategy. Quote (20:23): “the second half over”. Exact era's settle/OT rules: **UNKNOWN**.

[NBA Rule 4, Section I](https://official.nba.com/rule-no-4-definitions/) independently confirms visitor choice, halftime basket switch, and overtime as continuation of the second half. It does not establish scoring effects or bench positions.

## Data sources

- [Shufinskiy NBA archive](https://github.com/shufinskiy/nba_data), [field descriptions](https://github.com/shufinskiy/nba_data/blob/main/description_fields.md), [download index](https://raw.githubusercontent.com/shufinskiy/nba_data/main/list_data.txt). Two regular seasons only: 2022/23 and 2023/24, `cdnnba` full-court events plus `shotdetail` for dates and home/away mapping. Actual download URLs and SHA256 hashes are in manifest.json. This is a third-party mirror of NBA feeds, not independently audited official data.
- Direct NBA CDN PBP and boxscore probes for game 0022300001 returned HTTP 403; no retries.
- ESPN scoreboard monthly API: `https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=YYYYMM&limit=1000`, for venue identity and neutral flags. Long date ranges returned 400; monthly requests used instead.
- `data/master.db` opened SQLite read-only. Historical matching market availability is recorded in results.json. Local NBA events are October 2026, not the studied seasons.

Physical court end labels in PBP are **not bench labels**. Bench-to-end mapping and broadcast orientation stability across games: **UNKNOWN**. No inferred modal end is presented as a verified bench position.

Cached historical ESPN scoreboards: 4,141 events scanned across cached 2022–24 dates, zero with embedded odds. See cached_odds_audit.json. Arena names returned by ESPN are current labels and can differ from their names at game time; venue IDs, not names, define arena groups.
