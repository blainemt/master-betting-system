# NBA pre-slate audit — 2026-12-17 (Thu, PT)

Run: 12:47 PM PT (routine "Daily NBA Pre-Slate Audit & Forward Logger"). Paper only. No DB touches (logger audit.db_touches = 0).

## Slate
| Tip (PT) | Game | DK spread (home) / total | Kalshi-implied | Notes |
|---|---|---|---|---|
| 4:00 PM | POR@IND | IND +2.5 / 227.5 | +2.0 / 226.8 | IND 2nd of B2B |
| 4:00 PM | DAL@PHI | PHI -8.5 / 224.5 | -8.2 / 224.7 | DAL 2nd of B2B; moderate blowout risk (spread < 10) |
| 6:00 PM | ATL@DEN | DEN -4.5 / 234.5 | -4.4 / 234.3 | — |

## Forward logger (12:45 PM slot)
`log_pregame.py --date 2026-12-17`: 3 games, injuries 98 rows, lineups 104, lines 6, cond_proj 48, ladder 1,178 legs (172 mid 40-60c, 333 alt 70-95c, 1,146 modeled), errors 0. Flags in this slot: flag_trap_miss_gt15 916, model_below_ask 556, flag_drop_lowalt_yes_miss15 24. Logs are gitignored (logs/2026-12-17/).
Still needed today: the T-90/T-60/T-30/T-5 loop (`--max-minutes-to-tip 100`, every 15 min from ~2:20 PM PT) and `grade_slate.py --date 2026-12-17` after the last final.

## Injury / lineup snapshot (official PDF 3:30 PM ET edition + RotoWire/ESPN)
- OUT: POR Lillard, Sharpe, Krejci, Yang Hansen; IND Haliburton, Sheppard, Furphy, Q. Jackson; DAL Kyrie Irving, P.J. Washington, Lively, Jett Howard, Biberovic; PHI Hukporti; ATL Jalen Johnson, McCollum, Newell, Gueye, Veesaar; DEN Hachimura, Whitmore, Kris Dunn, Derrick Jones Jr., Spencer Jones.
- DOUBTFUL: POR Jrue Holiday; DAL Sergio de Larrea; ATL Rafael Castro.
- QUESTIONABLE/DTD: **PHI Jaylen Brown (Q, official)**, PHI Dean Wade, Jabari Walker, Labaron Philon Jr.; IND T.J. McConnell; DAL Tobi Lawal.
- Expected starters: POR Morant/Avdija/Camara/Kent/Clingan; IND Nembhard/Smith/Nesmith/Siakam/Zubac; DAL Martin/Risacher/Flagg/Morez Johnson/Gafford; PHI Maxey/Edgecombe/Brown/LeBron/Embiid; ATL Flemings/Daniels/Dort/Alexander-Walker/Okongwu; DEN Murray/Braun/Strawther/Cam Johnson/Jokic. All "expected", none confirmed yet.

## Key issue: stale prediction file
data/predictions/nba_2026-12-17.json was generated Dec 16 7:36 AM PT. It carries **Jaylen Brown = Out** (32 ladder rows), but today's official report lists him **Questionable** and he is projected to start. PHI teammate usage (Maxey, Embiid, LeBron, Edgecombe) in the stale file is built on Brown sitting → overstated if he plays. Slate Planner already excludes all NBA legs as stale until the fresh nba_injury_scheduler run at ~2:45 PM PT; that run must pick up Brown's status. No NBA legs are in today's leg pool yet, so nothing placed is affected.

## Model vs market (>10 pts)
- Calibrated cal_p vs ask on high-rated legs (cal_p >= 0.75, player active): **0 gaps > 10 pts** — calibration tracks the market.
- Raw model vs ask: 81 gaps > 10 pts among high-priced or high-raw legs. Pattern is the known raw-model shrink (raw too low on high YES, too high on NO). Most informative where the empirical history agrees with raw:

| Leg | Ask | raw | cal | hist miss (n) | Why | Verdict |
|---|---|---|---|---|---|---|
| Jokic REB 10+ YES | .72 | .44 | .68 | 50% (24) | mean 10.4, coin flip at 10 | DROP |
| Jokic REB 8+ YES | .88 | .66 | .85 | 29% (24) | miss rate well above 12% implied | DROP (or SWAP to PTS/AST alt) |
| Trevon Brazile REB 4+ YES | .80 | .52 | .76 | 42% (24) | bench, ~17 proj min | DROP |
| Morez Johnson REB 4+ YES | .86 | .61 | .83 | 50% (24) | ~19 min; DAL B2B | DROP |
| Morez Johnson PTS 5+ YES | .85 | .62 | .82 | 38% (24) | low usage | DROP |
| Dyson Daniels AST 6+ YES | .70 | .44 | .67 | 60% (24) | mean 5.7 | DROP |
| Dyson Daniels AST 4+ YES | .90 | .73 | .88 | 20% (25) | ATL missing J. Johnson/McCollum → more ball for Daniels | DROP at .90 (miss 20% > 10%) |
| Ja Morant AST 4+ YES | .87 | .59 | .83 | 36% (11) | Lillard out, Holiday doubtful → usage up, but small n | DROP |
| Ja Morant PTS 15+ YES | .81 | .61 | .78 | 55% (11) | mean 17.5 | DROP |
| Naji Marshall AST 2+ YES | .82 | .55 | .79 | 23% (22) | DAL without Kyrie/PJW → more creation; bench | DROP (thin edge) |
| Jamal Murray AST 4+ YES | .78 | .60 | .76 | 30% (23) | — | DROP |
| Nembhard PTS 10+ YES | .78 | .61 | .76 | 27% (22) | Haliburton out; IND B2B | KEEP-ish only if price drops; currently DROP |
| Gafford 3PM 1+ NO | .70 | .49 | .67 | 20% miss (25) | 0.32 3PM/g; history supports NO | KEEP (hist ~80% vs .70 ask) |

## Verdicts / actions
- No verified actionable edge (cal vs market gaps all < 10 pts). No urgent swap: the Brown discrepancy is caught by the planner's stale-file exclusion and the 2:45 PM fresh run.
- After the fresh 2:45 PM run, recheck: Brown final status (if he plays, fade PHI teammate overs from the stale file); Holiday (if he sits, Morant/Avdija usage up); McConnell (IND bench guard minutes).
- Back-to-backs: IND, DAL — shave minutes on DAL bigs and IND starters; DAL@PHI -8.5 gives modest garbage-time risk to PHI starter overs.

Files: forward_logger/logs/2026-12-17/*.jsonl (gitignored), this report.
