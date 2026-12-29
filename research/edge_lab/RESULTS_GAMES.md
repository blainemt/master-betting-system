# Game-market results: frozen 173-test family

Offline snapshot cutoff 2026-10-21; preregistration commit `22c4208e13be8070e0809e51def8ea39e495cf76`. Registry hash `d2e9131669f1797c371f8e3efa9213a8216264d9d143cf2a75addb12f2331d3e`. One global BH pass, q=0.10; 9,999 game-cluster bootstrap draws, PCG64 SeedSequence(20261021).spawn(173), sorted IDs and game keys.

Implementation SHA256 hashes (games*.py and reused stats.py), database SHA256, model quote coverage, per-season splits and retained wager inputs are recorded in results_games.json.

Exclusions precede outcome evaluation: verified regular season, completed by cutoff, three earlier verified seasons, documented closing/settlement/sign, then verified trigger and side price. Counts by reason are in each JSON row (sequential gates, not additive independent reasons). NFL nflverse closes are accepted using cached nflfastR NEWS definitions of result, total and closing lines and nflreadr schedule dictionary. Full-game final scores include OT. nflverse has no book identity or quote timestamps. Mirror settlement is undocumented; NBA/NFL mirror spread sign is converter-inferred. No mirror settlement or ESPN open/close chronology is guessed. NBA lines end in 2021, its independently verified regular-season panel starts in 2021; NHL verified panel starts in 2023, after its lines end. Thus neither has an eligible OOS panel. NFL moneyline timing is unspecified in nflverse; mirrors and cached ESPN odds lack documented settlement. No moneyline panel qualifies for model fitting.

Pregame weather, referee assignments, goalie announcements, travel and complete NBA/NHL schedule rest are unavailable. NFL native rest and regular schedules are used. Prior ratings use only preceding-season scores; schedule counts/rematch order use dates, never outcomes. Pace is unavailable. Half/bench tests have no market-panel overlap; 2022–23/2023–24 bench scoring findings were previously exposed and are not fresh evidence. Assumed -110 results, where possible, are separate report-only diagnostics, p=1; actual/assumed prices are never pooled. Effect is non-push observed win fraction minus matched no-vig probability; pushes remain in the ROI stake denominator. No extra variants or tests were introduced. Partial 2026 and calendar-2025 descriptive splits and season rows are in JSON. Missing values are NA, never zero evidence.

Versions: `{"lightgbm": "4.7.0", "numpy": "2.5.4", "python": "3.13.5", "scikit-learn": "1.9.1", "scipy": "1.18.1", "xgboost": "3.4.1"}`.

| Family | Tests / eligible | Best ID | N | ROI | q | Survivors |
|---|---:|---|---:|---:|---:|---|
| rest/travel | 27 / 9 | G026 | 514 | 0.0140 | 1.0000 | none |
| backup goalies | 6 / 0 | G028 | 0 | NA | 1.0000 | none |
| referee | 8 / 0 | G034 | 0 | NA | 1.0000 | none |
| pace mismatch | 12 / 0 | G042 | 0 | NA | 1.0000 | none |
| early staleness | 12 / 4 | G060 | 731 | 0.0136 | 1.0000 | none |
| NFL spread key | 12 / 12 | G069 | 771 | 0.0566 | 1.0000 | none |
| NFL total key | 6 / 6 | G083 | 199 | 0.1229 | 1.0000 | none |
| weather | 6 / 0 | G084 | 0 | NA | 1.0000 | none |
| line moves | 24 / 0 | G090 | 0 | NA | 1.0000 | none |
| favorite-longshot | 24 / 0 | G114 | 0 | NA | 1.0000 | none |
| home dog/road favorite | 6 / 2 | G141 | 1886 | -0.0250 | 1.0000 | none |
| empty net threshold | 2 / 0 | G144 | 0 | NA | 1.0000 | none |
| altitude second night | 2 / 0 | G146 | 0 | NA | 1.0000 | none |
| division rematch | 2 / 2 | G149 | 953 | -0.0227 | 1.0000 | none |
| east early tip | 2 / 0 | G150 | 0 | NA | 1.0000 | none |
| bench side | 2 / 0 | G152 | 0 | NA | 1.0000 | none |
| bench proxy | 2 / 0 | G153 | 0 | NA | 1.0000 | none |
| market anchored model | 18 / 0 | G156 | 0 | NA | 1.0000 | none |

Best means smallest global q, then p, then ID among actual-price rows; no independent family inference.

| ID | Sport | Market | Side | N bets/games | Effect vs no-vig | Actual ROI [95% CI] | 2025+ N / ROI | p | Global q | Verdict |
|---|---|---|---|---:|---:|---|---|---:|---:|---|
| G001 | NBA | spread | better-rested team; eastward-travel rule pick home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G002 | NBA | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G003 | NBA | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G004 | NBA | spread | better-rested team; eastward-travel rule pick home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G005 | NBA | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G006 | NBA | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G007 | NBA | spread | better-rested team; eastward-travel rule pick home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G008 | NBA | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G009 | NBA | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G010 | NHL | spread | better-rested team; eastward-travel rule pick home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G011 | NHL | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G012 | NHL | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G013 | NHL | spread | better-rested team; eastward-travel rule pick home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G014 | NHL | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G015 | NHL | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G016 | NHL | spread | better-rested team; eastward-travel rule pick home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G017 | NHL | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G018 | NHL | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G019 | NFL | spread | better-rested team; eastward-travel rule pick home | 5/5 | -0.1044 | -0.2058 [-1.0000, 0.5942] | 0 / NA | 1.0000 | 1.0000 | underpowered |
| G020 | NFL | total | under | 5/5 | 0.0904 | 0.1685 [-0.6182, 0.9552] | 0 / NA | 1.0000 | 1.0000 | underpowered |
| G021 | NFL | total | over | 5/5 | -0.0904 | -0.1840 [-1.0000, 0.6320] | 0 / NA | 1.0000 | 1.0000 | underpowered |
| G022 | NFL | spread | better-rested team; eastward-travel rule pick home | 4/4 | -0.2401 | -0.5025 [-1.0000, 0.4926] | 0 / NA | 1.0000 | 1.0000 | underpowered |
| G023 | NFL | total | under | 4/4 | 0.2414 | 0.4413 [-0.5142, 0.9479] | 0 / NA | 1.0000 | 1.0000 | underpowered |
| G024 | NFL | total | over | 4/4 | -0.2414 | -0.5000 [-1.0000, 0.5000] | 0 / NA | 1.0000 | 1.0000 | underpowered |
| G025 | NFL | spread | better-rested team; eastward-travel rule pick home | 514/514 | 0.0122 | -0.0023 [-0.0843, 0.0791] | 24 / 0.1834 | 0.5268 | 1.0000 | rejected |
| G026 | NFL | total | under | 514/514 | 0.0212 | 0.0140 [-0.0688, 0.0976] | 24 / 0.1246 | 0.3784 | 1.0000 | rejected |
| G027 | NFL | total | over | 514/514 | -0.0212 | -0.0673 [-0.1517, 0.0165] | 24 / -0.2042 | 0.9410 | 1.0000 | rejected |
| G028 | NHL | spread | fade backup team | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G029 | NHL | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G030 | NHL | spread | fade backup team | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G031 | NHL | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G032 | NHL | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G033 | NHL | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G034 | NFL | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G035 | NFL | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G036 | NFL | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G037 | NFL | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G038 | NBA | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G039 | NBA | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G040 | NBA | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G041 | NBA | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G042 | NBA | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G043 | NBA | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G044 | NBA | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G045 | NBA | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G046 | NFL | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G047 | NFL | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G048 | NFL | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G049 | NFL | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G050 | NHL | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G051 | NHL | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G052 | NHL | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G053 | NHL | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G054 | NBA | spread | team favored more by frozen prior ratings | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G055 | NBA | total | over if prior-rating total higher, under otherwise | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G056 | NBA | spread | team favored more by frozen prior ratings | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G057 | NBA | total | over if prior-rating total higher, under otherwise | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G058 | NFL | spread | team favored more by frozen prior ratings | 336/336 | 0.0117 | -0.0025 [-0.1066, 0.1008] | 43 / -0.1994 | 0.5272 | 1.0000 | rejected |
| G059 | NFL | total | over if prior-rating total higher, under otherwise | 116/116 | -0.0738 | -0.1715 [-0.3456, 0.0033] | 10 / -0.4345 | 0.9738 | 1.0000 | underpowered |
| G060 | NFL | spread | team favored more by frozen prior ratings | 731/731 | 0.0190 | 0.0136 [-0.0560, 0.0812] | 80 / -0.0796 | 0.3496 | 1.0000 | rejected |
| G061 | NFL | total | over if prior-rating total higher, under otherwise | 279/279 | -0.0088 | -0.0437 [-0.1587, 0.0690] | 26 / -0.2657 | 0.7803 | 1.0000 | underpowered |
| G062 | NHL | spread | team favored more by frozen prior ratings | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G063 | NHL | total | over if prior-rating total higher, under otherwise | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G064 | NHL | spread | team favored more by frozen prior ratings | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G065 | NHL | total | over if prior-rating total higher, under otherwise | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G066 | NFL | spread | favorite | 408/408 | -0.0236 | -0.0726 [-0.1642, 0.0199] | 50 / 0.0836 | 0.9373 | 1.0000 | rejected |
| G067 | NFL | spread | underdog | 408/408 | 0.0236 | 0.0196 [-0.0782, 0.1178] | 50 / -0.1782 | 0.3443 | 1.0000 | rejected |
| G068 | NFL | spread | favorite | 771/771 | -0.0431 | -0.0973 [-0.1636, -0.0313] | 42 / -0.0840 | 0.9982 | 1.0000 | rejected |
| G069 | NFL | spread | underdog | 771/771 | 0.0431 | 0.0566 [-0.0124, 0.1238] | 42 / 0.0094 | 0.0454 | 1.0000 | rejected |
| G070 | NFL | spread | favorite | 513/513 | 0.0152 | 0.0031 [-0.0833, 0.0885] | 51 / -0.0667 | 0.4785 | 1.0000 | rejected |
| G071 | NFL | spread | underdog | 513/513 | -0.0152 | -0.0550 [-0.1413, 0.0261] | 51 / -0.0335 | 0.9029 | 1.0000 | rejected |
| G072 | NFL | spread | favorite | 232/232 | -0.0245 | -0.0730 [-0.1990, 0.0524] | 13 / 0.1593 | 0.8751 | 1.0000 | underpowered |
| G073 | NFL | spread | underdog | 232/232 | 0.0245 | 0.0241 [-0.1009, 0.1508] | 13 / -0.2612 | 0.3532 | 1.0000 | underpowered |
| G074 | NFL | spread | favorite | 329/329 | 0.0157 | 0.0057 [-0.0939, 0.1081] | 26 / -0.0069 | 0.4560 | 1.0000 | rejected |
| G075 | NFL | spread | underdog | 329/329 | -0.0157 | -0.0521 [-0.1521, 0.0464] | 26 / -0.0645 | 0.8462 | 1.0000 | rejected |
| G076 | NFL | spread | favorite | 221/221 | -0.0276 | -0.0806 [-0.2112, 0.0503] | 21 / -0.3574 | 0.8854 | 1.0000 | underpowered |
| G077 | NFL | spread | underdog | 221/221 | 0.0276 | 0.0243 [-0.0984, 0.1513] | 21 / 0.2717 | 0.3528 | 1.0000 | underpowered |
| G078 | NFL | total | over | 232/232 | 0.0114 | -0.0046 [-0.1286, 0.1187] | 0 / NA | 0.5231 | 1.0000 | underpowered |
| G079 | NFL | total | under | 232/232 | -0.0114 | -0.0472 [-0.1712, 0.0746] | 0 / NA | 0.7687 | 1.0000 | underpowered |
| G080 | NFL | total | over | 234/234 | 0.0037 | -0.0171 [-0.1405, 0.1063] | 0 / NA | 0.6044 | 1.0000 | underpowered |
| G081 | NFL | total | under | 234/234 | -0.0037 | -0.0316 [-0.1542, 0.0904] | 0 / NA | 0.6823 | 1.0000 | underpowered |
| G082 | NFL | total | over | 199/199 | -0.0784 | -0.1763 [-0.3079, -0.0468] | 0 / NA | 0.9946 | 1.0000 | underpowered |
| G083 | NFL | total | under | 199/199 | 0.0784 | 0.1229 [-0.0087, 0.2541] | 0 / NA | 0.0329 | 1.0000 | underpowered |
| G084 | NFL | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G085 | NFL | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G086 | NFL | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G087 | NFL | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G088 | NFL | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G089 | NFL | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G090 | NBA | spread | follow move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G091 | NBA | spread | fade move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G092 | NBA | spread | follow move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G093 | NBA | spread | fade move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G094 | NBA | total | follow move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G095 | NBA | total | fade move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G096 | NBA | total | follow move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G097 | NBA | total | fade move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G098 | NFL | spread | follow move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G099 | NFL | spread | fade move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G100 | NFL | spread | follow move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G101 | NFL | spread | fade move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G102 | NFL | total | follow move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G103 | NFL | total | fade move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G104 | NFL | total | follow move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G105 | NFL | total | fade move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G106 | NHL | spread | follow move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G107 | NHL | spread | fade move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G108 | NHL | spread | follow move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G109 | NHL | spread | fade move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G110 | NHL | total | follow move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G111 | NHL | total | fade move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G112 | NHL | total | follow move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G113 | NHL | total | fade move at closing quote | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G114 | NBA | moneyline | home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G115 | NBA | moneyline | away | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G116 | NBA | moneyline | home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G117 | NBA | moneyline | away | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G118 | NBA | moneyline | home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G119 | NBA | moneyline | away | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G120 | NBA | moneyline | home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G121 | NBA | moneyline | away | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G122 | NFL | moneyline | home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G123 | NFL | moneyline | away | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G124 | NFL | moneyline | home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G125 | NFL | moneyline | away | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G126 | NFL | moneyline | home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G127 | NFL | moneyline | away | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G128 | NFL | moneyline | home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G129 | NFL | moneyline | away | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G130 | NHL | moneyline | home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G131 | NHL | moneyline | away | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G132 | NHL | moneyline | home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G133 | NHL | moneyline | away | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G134 | NHL | moneyline | home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G135 | NHL | moneyline | away | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G136 | NHL | moneyline | home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G137 | NHL | moneyline | away | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G138 | NBA | spread | home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G139 | NBA | spread | away | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G140 | NFL | spread | home | 1886/1886 | -0.0003 | -0.0261 [-0.0700, 0.0175] | 151 / -0.0177 | 0.8763 | 1.0000 | rejected |
| G141 | NFL | spread | away | 1886/1886 | 0.0003 | -0.0250 [-0.0680, 0.0187] | 151 / -0.0698 | 0.8759 | 1.0000 | rejected |
| G142 | NHL | spread | home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G143 | NHL | spread | away | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G144 | NHL | total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G145 | NHL | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G146 | NBA | spread | home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G147 | NBA | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G148 | NFL | total | over | 953/953 | -0.0024 | -0.0329 [-0.0936, 0.0282] | 48 / 0.0717 | 0.8549 | 1.0000 | rejected |
| G149 | NFL | total | under | 953/953 | 0.0024 | -0.0227 [-0.0828, 0.0379] | 48 / -0.1670 | 0.7619 | 1.0000 | rejected |
| G150 | NBA | spread | home | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G151 | NBA | total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G152 | NBA | h1_total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G153 | NBA | h1_total | under | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G154 | NBA | h2_total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G155 | NBA | h2_total | over | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G156 | NBA | moneyline | side with largest positive probability edge; home tie-break | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G157 | NBA | moneyline | side with largest positive probability edge; home tie-break | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G158 | NBA | moneyline | side with largest positive probability edge; home tie-break | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G159 | NBA | moneyline | side with largest positive probability edge; home tie-break | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G160 | NBA | moneyline | side with largest positive probability edge; home tie-break | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G161 | NBA | moneyline | side with largest positive probability edge; home tie-break | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G162 | NFL | moneyline | side with largest positive probability edge; home tie-break | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G163 | NFL | moneyline | side with largest positive probability edge; home tie-break | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G164 | NFL | moneyline | side with largest positive probability edge; home tie-break | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G165 | NFL | moneyline | side with largest positive probability edge; home tie-break | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G166 | NFL | moneyline | side with largest positive probability edge; home tie-break | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G167 | NFL | moneyline | side with largest positive probability edge; home tie-break | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G168 | NHL | moneyline | side with largest positive probability edge; home tie-break | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G169 | NHL | moneyline | side with largest positive probability edge; home tie-break | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G170 | NHL | moneyline | side with largest positive probability edge; home tie-break | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G171 | NHL | moneyline | side with largest positive probability edge; home tie-break | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G172 | NHL | moneyline | side with largest positive probability edge; home tie-break | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |
| G173 | NHL | moneyline | side with largest positive probability edge; home tie-break | 0/0 | NA | NA [NA, NA] | 0 / NA | 1.0000 | 1.0000 | untestable |

| Sport | Model | OOS N | Log loss | Brier | ROI edge .03 | ROI edge .05 |
|---|---|---:|---:|---:|---:|---:|
| NBA | market-only | 0 | NA | NA | NA | NA |
| NBA | logistic | 0 | NA | NA | NA | NA |
| NBA | ridge | 0 | NA | NA | NA | NA |
| NBA | XGBoost | 0 | NA | NA | NA | NA |
| NFL | market-only | 0 | NA | NA | NA | NA |
| NFL | logistic | 0 | NA | NA | NA | NA |
| NFL | ridge | 0 | NA | NA | NA | NA |
| NFL | XGBoost | 0 | NA | NA | NA | NA |
| NHL | market-only | 0 | NA | NA | NA | NA |
| NHL | logistic | 0 | NA | NA | NA | NA |
| NHL | ridge | 0 | NA | NA | NA | NA |
| NHL | XGBoost | 0 | NA | NA | NA | NA |

Model quote coverage (quotes are not distinct games): `{"NBA": {"actual_two_sided_close_quotes": 13892, "closing_quotes": 13893, "documented_settlement_close_quotes": 0, "eligible_OOS_games": 0, "stored_quotes": 13893}, "NFL": {"actual_two_sided_close_quotes": 3007, "closing_quotes": 3007, "documented_settlement_close_quotes": 0, "eligible_OOS_games": 0, "stored_quotes": 8484}, "NHL": {"actual_two_sided_close_quotes": 13663, "closing_quotes": 13663, "documented_settlement_close_quotes": 0, "eligible_OOS_games": 0, "stored_quotes": 27325}}`. Unverified timing quotes and missing/partial actual-price pairs are excluded before modeling.

All model metrics are untestable because no documented-settlement closing moneyline training panel passes the frozen gates. No performance numbers are inferred from timing-unverified prices. The frozen offset-logistic, residual-ridge and offset-XGBoost implementation is in games_models.py; no fit is run on an ineligible panel.

No paper wiring is authorized unless the complete frozen survivor rule passes. Reproduce: `OPENBLAS_NUM_THREADS=1 python3 -m edge_lab.games`. JSON includes retained bets for auditing settlement and exact resampling inputs.
