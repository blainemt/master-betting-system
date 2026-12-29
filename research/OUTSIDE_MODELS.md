# Outside models — 2026-10-21

Cappers are candidate inputs scored against results, never followed. Both sources are **NO-GO**: historical results cannot meet the forward preregistered rule. See [PREREG.md](outside_models/PREREG.md).

## Sources and proof

Public boards: [Sam NFL](https://samthemodelman.smmodel.workers.dev/nfl/index.html), [Sam NBA](https://samthemodelman.smmodel.workers.dev/nba/index.html), [Sasser NFL](https://davidsasser.com/nfl). Juke and publisher histories are evaluated from the supplied frozen HTML/CSV, without refetching. ESPN request URLs are preserved verbatim inside each cached response envelope.

Frozen inputs: `research/outside_models/raw/MANIFEST.json`; Sam graded records and current boards; Sasser NFL/CFB Google sheets and boards; Juke third-party captures. X timelines were read; only the supplied `announcements.json` proof table is used. ESPN public scoreboard supplies schedule and authoritative final scores; core odds supplies all returned providers. No Odds API calls.

Primary A = third-party capture strictly before game local date, or visible timestamped self-post before kickoff. A+B is sensitivity only: week announcements do not freeze contents. Same-day Juke dates without resolved capture time are excluded. Board update stamps alone are not proof.

Canonical tiers: {"B_week_announced": 499, "A_self_post": 10, "excluded": 293, "A_third_party": 91}. Input observations: 999, canonical rows: 893. Deduplication uses capper/event/side and strongest evidence. All observations, including superseded evidence and exclusions, are preserved in `outside_models/source_observations.csv`.

Excluded reasons: {"Only candidate is 2026-09-27T00:33:36Z 'Week 4 NFL and week 5 NCAAF' (id 2104006508996653241), posted BEFORE his 'Week 3 NFL Model' post and before the week-3 games; label is ambiguous (likely mislabelled week 3). The 15-1 week was first publicised after the fact. Not provable -> excluded.": 16, "no unambiguous pregame evidence in announcements.json": 226, "no pregame announcement in the retrievable timeline (oldest post 2026-08-16; only a post-hoc 'Solid Week 1' recap)": 51}.

Tier counts by capper/league: {"sam/nfl": {"B_week_announced": 55, "A_self_post": 3, "excluded": 17}, "sam/cfb": {"B_week_announced": 112, "A_self_post": 7, "excluded": 168}, "sam/nba": {"excluded": 11}, "sasser/nfl": {"B_week_announced": 32, "A_third_party": 29, "excluded": 14}, "sasser/cfb": {"excluded": 83, "B_week_announced": 300, "A_third_party": 62}, "sasser/nba": {}}.

## Results

ROI and rates are fractions; intervals are event-clustered percentile 95% bootstrap, 5000 draws, seed 20261021. Pushes excluded from hit rate. ROI -110 is assumed, not an available historical price. Real ROI uses the exact Juke priced line; posted hit rate uses the publisher reveal. Missing prices/closing lines stay missing.

| Capper / league / tier set | N W-L-P | Hit rate [CI] | Break-even | ROI real [CI] | ROI -110 [CI] | ROI close [CI] | CLV beat [CI] | Mean CLV probability | n close / real |
|---|---|---|---|---|---|---|---|---|---|
| sam/nfl/A | 3 3-0-0 | 1.000 [1.000, 1.000] | 0.524 | NA | 0.909 [0.909, 0.909] | 0.894 [0.833, 0.980] | 0.667 [0.000, 1.000] | 0.512 [0.485, 0.530] | 3 / 0 |
| sam/nfl/A+B | 44 21-20-3 | 0.512 [0.364, 0.667] | 0.524 | NA | -0.021 [-0.281, 0.242] | -0.043 [-0.308, 0.226] | 0.636 [0.500, 0.773] | 0.516 [0.504, 0.530] | 44 / 0 |
| sam/cfb/A | 7 3-4-0 | 0.429 [0.143, 0.857] | 0.524 | NA | -0.182 [-0.727, 0.636] | -0.171 [-0.725, 0.651] | 0.714 [0.429, 1.000] | 0.534 [0.506, 0.567] | 7 / 0 |
| sam/cfb/A+B | 66 31-33-2 | 0.484 [0.364, 0.609] | 0.524 | NA | -0.073 [-0.291, 0.158] | -0.047 [-0.274, 0.184] | 0.545 [0.424, 0.667] | 0.503 [0.494, 0.512] | 66 / 0 |
| sam/all/A | 10 6-4-0 | 0.600 [0.300, 0.900] | 0.524 | NA | 0.145 [-0.427, 0.718] | 0.149 [-0.429, 0.727] | 0.700 [0.400, 1.000] | 0.528 [0.506, 0.553] | 10 / 0 |
| sam/all/A+B | 110 52-53-5 | 0.495 [0.396, 0.590] | 0.524 | NA | -0.052 [-0.232, 0.121] | -0.045 [-0.218, 0.126] | 0.582 [0.491, 0.673] | 0.508 [0.501, 0.516] | 110 / 0 |
| sasser/nfl/A | 29 11-17-1 | 0.393 [0.214, 0.571] | 0.504 | -0.245 [-0.591, 0.110] | -0.241 [-0.571, 0.088] | -0.207 [-0.540, 0.128] | 0.310 [0.138, 0.483] | 0.488 [0.478, 0.498] | 29 / 29 |
| sasser/nfl/A+B | 61 32-27-2 | 0.542 [0.410, 0.667] | 0.515 | -0.245 [-0.601, 0.125] | 0.034 [-0.215, 0.268] | 0.051 [-0.185, 0.283] | 0.443 [0.328, 0.574] | 0.499 [0.491, 0.507] | 61 / 29 |
| sasser/cfb/A | 38 20-16-2 | 0.556 [0.389, 0.714] | 0.509 | 0.041 [-0.273, 0.358] | 0.057 [-0.244, 0.356] | -0.042 [-0.345, 0.261] | 0.553 [0.395, 0.711] | 0.512 [0.499, 0.524] | 38 / 38 |
| sasser/cfb/A+B | 338 178-150-10 | 0.543 [0.488, 0.598] | 0.522 | 0.041 [-0.281, 0.352] | 0.035 [-0.067, 0.136] | 0.002 [-0.101, 0.104] | 0.515 [0.462, 0.568] | 0.502 [0.498, 0.505] | 338 / 38 |
| sasser/all/A | 67 31-33-3 | 0.484 [0.361, 0.609] | 0.507 | -0.082 [-0.320, 0.156] | -0.072 [-0.300, 0.156] | -0.114 [-0.342, 0.116] | 0.448 [0.328, 0.567] | 0.502 [0.493, 0.510] | 67 / 67 |
| sasser/all/A+B | 399 210-177-12 | 0.543 [0.494, 0.592] | 0.521 | -0.082 [-0.328, 0.156] | 0.035 [-0.056, 0.126] | 0.009 [-0.081, 0.101] | 0.504 [0.455, 0.552] | 0.501 [0.498, 0.504] | 399 / 67 |
| pooled/nfl/A | 29 11-17-1 | 0.393 [0.214, 0.571] | 0.504 | -0.245 [-0.591, 0.110] | -0.241 [-0.571, 0.088] | -0.207 [-0.540, 0.128] | 0.310 [0.138, 0.483] | 0.488 [0.478, 0.498] | 29 / 29 |
| pooled/nfl/A+B | 73 39-31-3 | 0.557 [0.461, 0.652] | 0.516 | -0.245 [-0.584, 0.116] | 0.061 [-0.117, 0.234] | 0.062 [-0.114, 0.234] | 0.507 [0.405, 0.606] | 0.505 [0.497, 0.514] | 73 / 29 |
| pooled/cfb/A | 43 22-19-2 | 0.537 [0.386, 0.684] | 0.511 | 0.041 [-0.275, 0.353] | 0.023 [-0.249, 0.297] | -0.064 [-0.334, 0.226] | 0.581 [0.432, 0.721] | 0.516 [0.503, 0.529] | 43 / 38 |
| pooled/cfb/A+B | 371 194-166-11 | 0.539 [0.492, 0.586] | 0.522 | 0.041 [-0.289, 0.355] | 0.028 [-0.059, 0.116] | 0.003 [-0.085, 0.092] | 0.531 [0.485, 0.578] | 0.503 [0.499, 0.506] | 371 / 38 |
| pooled/all/A | 72 33-36-3 | 0.478 [0.362, 0.597] | 0.508 | -0.082 [-0.324, 0.160] | -0.083 [-0.298, 0.131] | -0.121 [-0.342, 0.101] | 0.472 [0.352, 0.589] | 0.505 [0.496, 0.514] | 72 / 67 |
| pooled/all/A+B | 444 233-197-14 | 0.542 [0.500, 0.583] | 0.521 | -0.082 [-0.317, 0.153] | 0.033 [-0.044, 0.109] | 0.013 [-0.065, 0.089] | 0.527 [0.483, 0.572] | 0.503 [0.500, 0.506] | 444 / 67 |

Additional CLV metrics (points and Juke probability movement; 95% clustered CIs):

- sam/nfl/A: points 0.167 [-0.500, 1.000]; Juke kickoff minus entry NA.
- sam/nfl/A+B: points 0.545 [0.114, 1.023]; Juke kickoff minus entry NA.
- sam/cfb/A: points 1.286 [0.143, 2.571]; Juke kickoff minus entry NA.
- sam/cfb/A+B: points 0.114 [-0.239, 0.462]; Juke kickoff minus entry NA.
- sam/all/A: points 0.950 [0.100, 2.000]; Juke kickoff minus entry NA.
- sam/all/A+B: points 0.286 [0.011, 0.559]; Juke kickoff minus entry NA.
- sasser/nfl/A: points -0.362 [-0.707, -0.052]; Juke kickoff minus entry -0.017 [-0.030, -0.005].
- sasser/nfl/A+B: points -0.016 [-0.279, 0.254]; Juke kickoff minus entry -0.017 [-0.030, -0.004].
- sasser/cfb/A: points 0.487 [-0.039, 0.987]; Juke kickoff minus entry 0.015 [-0.000, 0.029].
- sasser/cfb/A+B: points 0.065 [-0.072, 0.201]; Juke kickoff minus entry 0.015 [-0.001, 0.029].
- sasser/all/A: points 0.119 [-0.209, 0.448]; Juke kickoff minus entry 0.001 [-0.010, 0.011].
- sasser/all/A+B: points 0.053 [-0.071, 0.173]; Juke kickoff minus entry 0.001 [-0.010, 0.011].
- pooled/nfl/A: points -0.362 [-0.707, -0.052]; Juke kickoff minus entry -0.017 [-0.030, -0.005].
- pooled/nfl/A+B: points 0.199 [-0.064, 0.493]; Juke kickoff minus entry -0.017 [-0.030, -0.004].
- pooled/cfb/A: points 0.628 [0.119, 1.131]; Juke kickoff minus entry 0.015 [-0.000, 0.029].
- pooled/cfb/A+B: points 0.093 [-0.026, 0.214]; Juke kickoff minus entry 0.015 [-0.000, 0.029].
- pooled/all/A: points 0.229 [-0.118, 0.570]; Juke kickoff minus entry 0.001 [-0.010, 0.011].
- pooled/all/A+B: points 0.110 [-0.001, 0.218]; Juke kickoff minus entry 0.001 [-0.009, 0.012].

## Value-add holdout

Positive delta log loss/Brier means worse than market. Chronological event-date halves; beta fitted on earlier dates only. Underpowered for small samples. Primary A value-add requires the model projection itself to have tier-A evidence; a later sheet projection cannot inherit proof from a Juke pick. A+B allows announced projections. Model signal toward pick is close selected-side spread minus model selected-side spread.

| Group | Train / test | Method | Delta log loss [CI] | Delta Brier |
|---|---|---|---|---|
| sam/nfl/A | 1 / 2 | Recalibration unavailable: no finite beta estimate (separated training sample) | NA | NA |
| sam/nfl/A | 1 / 2 (underpowered) | shrink_0.1 | -0.013 [-0.022401839509538113, -0.0037583244084680167] | -0.007 |
| sam/nfl/A | 1 / 2 (underpowered) | shrink_0.25 | -0.032 [-0.05509085628317023, -0.00936945862928773] | -0.016 |
| sam/nfl/A | 1 / 2 (underpowered) | shrink_0.5 | -0.063 [-0.10730452714388927, -0.01865194475846732] | -0.031 |
| sam/nfl/A+B | 26 / 15 (underpowered) | recalibrated | -0.008 [-0.037632000885962386, 0.02172579962789926] | -0.003 |
| sam/nfl/A+B | 26 / 15 (underpowered) | shrink_0.1 | -0.003 [-0.011638807431744162, 0.006147634542857465] | -0.001 |
| sam/nfl/A+B | 26 / 15 (underpowered) | shrink_0.25 | -0.006 [-0.028207483413500028, 0.01577812785714523] | -0.003 |
| sam/nfl/A+B | 26 / 15 (underpowered) | shrink_0.5 | -0.009 [-0.05369200388570317, 0.0335239350401634] | -0.004 |
| sam/cfb/A | 0 eligible projection rows | underpowered; no chronological holdout | NA | NA |
| sam/cfb/A+B | 5 / 55 (underpowered) | recalibrated | 0.064 [-0.025849040472118886, 0.1558985166950891] | 0.030 |
| sam/cfb/A+B | 5 / 55 (underpowered) | shrink_0.1 | 0.001 [-0.0065693618976598945, 0.008360785428630394] | 0.001 |
| sam/cfb/A+B | 5 / 55 (underpowered) | shrink_0.25 | 0.004 [-0.014685988567569691, 0.022302478362353422] | 0.002 |
| sam/cfb/A+B | 5 / 55 (underpowered) | shrink_0.5 | 0.013 [-0.024473923829092272, 0.050118667396610056] | 0.006 |
| sam/all/A | 1 / 2 | Recalibration unavailable: no finite beta estimate (separated training sample) | NA | NA |
| sam/all/A | 1 / 2 (underpowered) | shrink_0.1 | -0.013 [-0.022401839509538113, -0.0037583244084680167] | -0.007 |
| sam/all/A | 1 / 2 (underpowered) | shrink_0.25 | -0.032 [-0.05509085628317023, -0.00936945862928773] | -0.016 |
| sam/all/A | 1 / 2 (underpowered) | shrink_0.5 | -0.063 [-0.10730452714388927, -0.01865194475846732] | -0.031 |
| sam/all/A+B | 29 / 72 (underpowered) | recalibrated | 0.015 [-0.02376733303657879, 0.05517737453371248] | 0.007 |
| sam/all/A+B | 29 / 72 (underpowered) | shrink_0.1 | 0.000 [-0.005539855702382085, 0.006459836645212926] | 0.000 |
| sam/all/A+B | 29 / 72 (underpowered) | shrink_0.25 | 0.002 [-0.012408571102790344, 0.017338971190813877] | 0.001 |
| sam/all/A+B | 29 / 72 (underpowered) | shrink_0.5 | 0.009 [-0.020849488846868977, 0.038835436829875065] | 0.004 |
| sasser/nfl/A | 0 eligible projection rows | underpowered; no chronological holdout | NA | NA |
| sasser/nfl/A+B | 31 / 28 (underpowered) | recalibrated | 0.113 [-0.015029780390305834, 0.23898677264075713] | 0.053 |
| sasser/nfl/A+B | 31 / 28 (underpowered) | shrink_0.1 | 0.003 [-0.004029070252418074, 0.00994929032737829] | 0.002 |
| sasser/nfl/A+B | 31 / 28 (underpowered) | shrink_0.25 | 0.008 [-0.009249310384964146, 0.025631101472835465] | 0.004 |
| sasser/nfl/A+B | 31 / 28 (underpowered) | shrink_0.5 | 0.019 [-0.01628560073956638, 0.05359468492762981] | 0.010 |
| sasser/cfb/A | 0 eligible projection rows | underpowered; no chronological holdout | NA | NA |
| sasser/cfb/A+B | 164 / 163 (underpowered) | recalibrated | 0.002 [-0.004123803301592665, 0.0072472083040350755] | 0.001 |
| sasser/cfb/A+B | 164 / 163 (underpowered) | shrink_0.1 | -0.000 [-0.003735533632675184, 0.003078412263107912] | -0.000 |
| sasser/cfb/A+B | 164 / 163 (underpowered) | shrink_0.25 | 0.000 [-0.008412177238414056, 0.008615988448807035] | 0.000 |
| sasser/cfb/A+B | 164 / 163 (underpowered) | shrink_0.5 | 0.004 [-0.013805240165840983, 0.020689851623956715] | 0.002 |
| sasser/all/A | 0 eligible projection rows | underpowered; no chronological holdout | NA | NA |
| sasser/all/A+B | 244 / 142 (underpowered) | recalibrated | 0.000 [-0.0018767599395677853, 0.002424500422560788] | 0.000 |
| sasser/all/A+B | 244 / 142 (underpowered) | shrink_0.1 | 0.001 [-0.003094619485225483, 0.004104571481381527] | 0.000 |
| sasser/all/A+B | 244 / 142 (underpowered) | shrink_0.25 | 0.002 [-0.006844786499925324, 0.011113272618772716] | 0.001 |
| sasser/all/A+B | 244 / 142 (underpowered) | shrink_0.5 | 0.008 [-0.010580011921284285, 0.025445563212894592] | 0.004 |
| pooled/nfl/A | 0 eligible projection rows | underpowered; no chronological holdout | NA | NA |
| pooled/nfl/A+B | 35 / 35 (underpowered) | recalibrated | 0.095 [-0.020092206377762767, 0.21169760557264827] | 0.045 |
| pooled/nfl/A+B | 35 / 35 (underpowered) | shrink_0.1 | 0.002 [-0.004169081854866076, 0.008220818300839023] | 0.001 |
| pooled/nfl/A+B | 35 / 35 (underpowered) | shrink_0.25 | 0.006 [-0.009624063800446898, 0.02115175879829911] | 0.003 |
| pooled/nfl/A+B | 35 / 35 (underpowered) | shrink_0.5 | 0.014 [-0.017092025630302782, 0.0444733576076869] | 0.007 |
| pooled/cfb/A | 0 eligible projection rows | underpowered; no chronological holdout | NA | NA |
| pooled/cfb/A+B | 208 / 148 (underpowered) | recalibrated | 0.000 [-0.0033429389871679114, 0.0037872299826157193] | 0.000 |
| pooled/cfb/A+B | 208 / 148 (underpowered) | shrink_0.1 | 0.000 [-0.0032801010880080315, 0.003832767904426349] | 0.000 |
| pooled/cfb/A+B | 208 / 148 (underpowered) | shrink_0.25 | 0.002 [-0.007083827790260325, 0.01070363182297804] | 0.001 |
| pooled/cfb/A+B | 208 / 148 (underpowered) | shrink_0.5 | 0.008 [-0.010406149687343592, 0.025473594680889732] | 0.004 |
| pooled/all/A | 0 eligible projection rows | underpowered; no chronological holdout | NA | NA |
| pooled/all/A+B | 248 / 178 (underpowered) | recalibrated | 0.001 [-0.0023193088828970896, 0.004236964306031076] | 0.000 |
| pooled/all/A+B | 248 / 178 (underpowered) | shrink_0.1 | 0.001 [-0.002236260150187289, 0.0039774534506516225] | 0.000 |
| pooled/all/A+B | 248 / 178 (underpowered) | shrink_0.25 | 0.003 [-0.004557883607721036, 0.01096821907478105] | 0.002 |
| pooled/all/A+B | 248 / 178 (underpowered) | shrink_0.5 | 0.010 [-0.005659098900797399, 0.0256422483127572] | 0.005 |

## Source disagreements

| Capper | ESPN event | Observations (source, side, line, tier) |
|---|---|---|
| sasser | 401871052 | sascfb_Week6.csv: home +2 (B_week_announced); jukecfb.html: away +2.5 (A_third_party) |
| sasser | 401871070 | jukecfb.html: home +2.5 (A_third_party); sas_cfb.html: home +3 (excluded) |
| sasser | 401858272 | jukecfb.html: away -6.5 (A_third_party); sas_cfb.html: away -7 (excluded) |
| sasser | 401866450 | jukecfb.html: away +3.5 (A_third_party); sas_cfb.html: away +3 (excluded) |
| sasser | 401856834 | jukecfb.html: home +2.5 (A_third_party); sas_cfb.html: home +3 (excluded) |
| sasser | 401858273 | jukecfb.html: home -4.5 (A_third_party); sas_cfb.html: home -4 (excluded) |
| sasser | 401856727 | jukecfb.html: home -13.5 (A_third_party); sas_cfb.html: home -14 (excluded) |
| sasser | 401873004 | juke.html reveal: away +12.5 (A_third_party); juke.html priced ticket: away +13.5 (A_third_party) |
| sasser | 401873003 | juke.html reveal: home -7 (A_third_party); juke.html priced ticket: home -6.5 (A_third_party) |
| sasser | 401872982 | juke.html reveal: home +7 (A_third_party); juke.html priced ticket: home +6.5 (A_third_party) |
| sasser | 401872990 | juke.html reveal: away -3 (A_third_party); juke.html priced ticket: away -3.5 (A_third_party) |
| sasser | 401872981 | juke.html reveal: home -7 (A_third_party); juke.html priced ticket: home -6.5 (A_third_party) |
| sasser | 401864521 | jukecfb.html reveal: away -14 (A_third_party); jukecfb.html priced ticket: away -14.5 (A_third_party) |
| sasser | 401869934 | jukecfb.html reveal: away -7 (A_third_party); jukecfb.html priced ticket: away -6.5 (A_third_party) |
| sasser | 401862805 | jukecfb.html reveal: away -4 (A_third_party); jukecfb.html priced ticket: away -4.5 (A_third_party) |
| sasser | 401858489 | jukecfb.html reveal: home -6 (A_third_party); jukecfb.html priced ticket: home -5.5 (A_third_party) |
| sasser | 401858493 | jukecfb.html reveal: away +3 (A_third_party); jukecfb.html priced ticket: away +3.5 (A_third_party) |
| sasser | 401862801 | jukecfb.html reveal: away -7 (A_third_party); jukecfb.html priced ticket: away -6.5 (A_third_party) |
| sasser | 401860923 | jukecfb.html reveal: away +14 (A_third_party); jukecfb.html priced ticket: away +14.5 (A_third_party) |
| sasser | 401869950 | jukecfb.html reveal: home +4 (A_third_party); jukecfb.html priced ticket: home +3.5 (A_third_party) |
| sasser | 401871054 | jukecfb.html reveal: away -3 (excluded); jukecfb.html priced ticket: away -3.5 (excluded) |
| sasser | 401871053 | jukecfb.html reveal: home -3 (excluded); jukecfb.html priced ticket: home -3.5 (excluded) |
| sasser | 401869965 | jukecfb.html reveal: away +3 (A_third_party); jukecfb.html priced ticket: away +3.5 (A_third_party) |
| sasser | 401860902 | jukecfb.html reveal: away +14 (A_third_party); jukecfb.html priced ticket: away +14.5 (A_third_party) |
| sasser | 401866435 | jukecfb.html reveal: home +7 (A_third_party); jukecfb.html priced ticket: home +7.5 (A_third_party) |
| sasser | 401858255 | jukecfb.html reveal: home +7 (A_third_party); jukecfb.html priced ticket: home +6.5 (A_third_party) |
| sasser | 401866438 | jukecfb.html reveal: home -3 (A_third_party); jukecfb.html priced ticket: home -2.5 (A_third_party) |
| sasser | 401858256 | jukecfb.html reveal: home -4 (A_third_party); jukecfb.html priced ticket: home -3.5 (A_third_party) |
| sasser | 401862795 | jukecfb.html reveal: home -3 (A_third_party); jukecfb.html priced ticket: home -3.5 (A_third_party) |
| sasser | 401862794 | jukecfb.html reveal: away +7 (A_third_party); jukecfb.html priced ticket: away +6.5 (A_third_party) |
| sasser | 401871066 | jukecfb.html reveal: home -6 (excluded); jukecfb.html priced ticket: home -5.5 (excluded) |
| sasser | 401871051 | jukecfb.html reveal: away -3 (excluded); jukecfb.html priced ticket: away -3.5 (excluded) |

## Limits and operational status

Single-provider closing coverage: 509 rows. Every provider/open/close/juice is retained in history.csv; median selected-side closing spread, provider-specific closing juice/regrade for close ROI. Missing paired closing juice is flagged. Publisher-vs-independent mismatches (canonical, graded): 0. ESPN retrieval errors: 0 (details in JSON).

Normal-margin CLV is an approximation, not measured ticket win probability. Integer pushes use half-point continuity mass and conditional win/(win+lose). Same-line CLV uses no-vig closing juice. Juke kickoff minus entry probability is a separate same-ticket price metric; see JSON. Sam record dates are matched on the named date and preceding local date (late games cross UTC midnight), requiring both team names and a unique event. Quarter lines are treated as the literal published threshold, not Asian split stakes. Shared inputs != independent confirmation: pooled groups count agreeing event/side once; all CIs cluster by event. Exclusions can create selection bias. Historical records can be edited and cannot establish forward value. No historical source qualifies for GO.

Collector freezes our first-seen UTC time and versions changed lines/sides. It never fetches members-only props. Stored exact-line pregame quotes provide optional market probability; no offered price means no real-price ROI qualification.
