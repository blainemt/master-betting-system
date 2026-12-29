# data/raw archive manifest (2026-11-15)

Cold `data/raw` files were archived to Google Drive and removed locally at Blaine's request (Nov 15 2026, 9:15 AM PT).

- Drive folder: [master-betting archive/data_raw_2026-11-15](https://drive.google.com/drive/folders/1F1gEAcxxhtj0q-ZwL1PfIFhtO2z783It)
- 7 archives, 56 parts (Drive upload limit is 100 MB, so archives are split), 32,072 files
- Uploaded 5.13 GB; freed 6.26 GB of originals
- Verification: each part uploaded, re-downloaded from Drive and md5-compared to the local part; concatenated parts sha256 == archive sha256; originals re-hashed (sha256) before unlink
- Restore: download all parts of an archive, cat <archive>.part* > <archive>, then from repo root: tar -xf <archive> (paths are data/raw/...)
- Full per-file list (path, size, sha256, archive): `data/raw_ARCHIVE_MEMBERS.jsonl.gz`; part ids/md5: `data/raw_ARCHIVE_MANIFEST.json`
- Tool: `research/ops/archive_raw_drive.py` (selection: mtime and ctime older than 3 days, not open by any process, no locks/sqlite)

| Archive | Source dirs | Files | Original GB | Archive GB | Parts | sha256 |
|---|---|---|---|---|---|---|
| data_raw_game_lines_capture-p00.tar.gz | game_lines_capture | 3136 | 0.48 | 0.05 | 1 | `849f6bc67b7d5589…` |
| data_raw_matchup-p00.tar.gz | matchup_E, matchup_N, matchup_O2, matchup_P, matchup_P2, matchup_q | 498 | 0.49 | 0.35 | 4 | `2507aecd62214751…` |
| data_raw_ops_archives-p00.tar | .ops_archives | 36 | 1.74 | 1.74 | 19 | `318181ec2c45d0c7…` |
| data_raw_ops_archives-p01.tar | .ops_archives | 52 | 1.78 | 1.78 | 18 | `981fb2dfe91abe1b…` |
| data_raw_ops_archives-p02.tar | .ops_archives | 20 | 0.45 | 0.45 | 5 | `b331745aa880fee1…` |
| data_raw_pm-p00.tar | pm | 26901 | 0.69 | 0.74 | 8 | `04219242be03ee95…` |
| data_raw_weekend_football_oct-p00.tar.gz | weekend_football | 1429 | 0.64 | 0.04 | 1 | `fc1e1a105cec65fa…` |

## Parts (Drive file ids)

**data_raw_game_lines_capture-p00.tar.gz**
- [data_raw_game_lines_capture-p00.tar.gz.part000](https://drive.google.com/file/d/1I7E0SvSU_6eot3e4LEn8BEAxU5aIgIUj/view) 48,172,912 B md5 `8af6a433ce6a11e465dd4c71c73f0ef9`

**data_raw_matchup-p00.tar.gz**
- [data_raw_matchup-p00.tar.gz.part000](https://drive.google.com/file/d/1KC_QdjeQzexuydhDM476ehymrCTVy3f5/view) 104,000,000 B md5 `121c30ac47ccd93700fdd31bb70547c0`
- [data_raw_matchup-p00.tar.gz.part001](https://drive.google.com/file/d/1W3WVfZ114w7biaOi2iDRXxSwDrW-QEFX/view) 104,000,000 B md5 `92de384d52269b06ae41bd04fe8cd838`
- [data_raw_matchup-p00.tar.gz.part002](https://drive.google.com/file/d/1lYbupN_KrVXh0F8tOxb1Xjx0WFVoXuOu/view) 104,000,000 B md5 `80e9fedf00b498f1e72efc255c570f37`
- [data_raw_matchup-p00.tar.gz.part003](https://drive.google.com/file/d/1rcaUcFFTg2vUquWitVnrpyTTpeG7931g/view) 34,661,499 B md5 `60dd02827b30f1d06dfef589910cf5c3`

**data_raw_ops_archives-p00.tar**
- [data_raw_ops_archives-p00.tar.part000](https://drive.google.com/file/d/1X8ZnZ0F6CMKCq8XLUKHN8m2Sau9GOVdY/view) 95,000,000 B md5 `dc70bc05e722fbead8f8b616c6cf09bb`
- [data_raw_ops_archives-p00.tar.part001](https://drive.google.com/file/d/19dZCa__nuTzHv1CmXPyMjewqT5GqctWD/view) 95,000,000 B md5 `84c8482a588a33eca7929e30c3b7037e`
- [data_raw_ops_archives-p00.tar.part002](https://drive.google.com/file/d/1IY77hwNdEs4HPRavgSO2XvNEYO5ws00x/view) 95,000,000 B md5 `f8c1b6d6f5d84456c365a5f0940cc062`
- [data_raw_ops_archives-p00.tar.part003](https://drive.google.com/file/d/1YnfWPKB_jWmgzkJgpgziFMSxmUAbVL0F/view) 95,000,000 B md5 `cc6a5068a18040739a45498afda81894`
- [data_raw_ops_archives-p00.tar.part004](https://drive.google.com/file/d/1VKtjaKy8zp25U6Jn6MQgxpM6RvmWhY56/view) 95,000,000 B md5 `654b6618b70cd8a6fdf882d0fb9a6284`
- [data_raw_ops_archives-p00.tar.part005](https://drive.google.com/file/d/1kdoyCQwJMZEM1k-aLOx2IGQ4I9cEv0qW/view) 95,000,000 B md5 `69adc9d9bdef6a5db6fd65ac8e0fa544`
- [data_raw_ops_archives-p00.tar.part006](https://drive.google.com/file/d/1nXQ_3KTm_jqSP0MyqLkEaUWA04q1JaLq/view) 95,000,000 B md5 `79916fab379057fdb85659862146fe68`
- [data_raw_ops_archives-p00.tar.part007](https://drive.google.com/file/d/1E_xP-rUEIwmtJurm4k2ADphmWm3oeX9J/view) 95,000,000 B md5 `fad29edad22a93eccad9dde707848659`
- [data_raw_ops_archives-p00.tar.part008](https://drive.google.com/file/d/18p4i1lXwPA8koGMgegPQy_D3Z073Ylra/view) 95,000,000 B md5 `285d11386785d584d20cebb6663fa020`
- [data_raw_ops_archives-p00.tar.part009](https://drive.google.com/file/d/1j-7UGkpwHACQzAEVJ-ZSeHOvALmoCgrk/view) 95,000,000 B md5 `16de5555072bc6f61255f767fccea008`
- [data_raw_ops_archives-p00.tar.part010](https://drive.google.com/file/d/1VNMIbQ3QTgOzqR_W1BKdiDEquffjoim3/view) 95,000,000 B md5 `7650e58c0750f20b4404846a4b0181d8`
- [data_raw_ops_archives-p00.tar.part011](https://drive.google.com/file/d/14n7FYisUWddqkzx_nKJk4rDWPdHrjDEM/view) 95,000,000 B md5 `b0d356fef30635268b3d14545240b9fa`
- [data_raw_ops_archives-p00.tar.part012](https://drive.google.com/file/d/1TWNwriQfP_C9vRgIZsbMlBHUgd9MP_SR/view) 95,000,000 B md5 `1559ef870c82d2ef3b4e00f25b301a39`
- [data_raw_ops_archives-p00.tar.part013](https://drive.google.com/file/d/1YB1cY7qnqhIBBuLXKWQ8Q23KSRaLwejM/view) 95,000,000 B md5 `844b044edb037f27a343885212d9e0d0`
- [data_raw_ops_archives-p00.tar.part014](https://drive.google.com/file/d/1kBmpjdKLiIUX8k5q95TC75Yjq5TH2bwr/view) 95,000,000 B md5 `a680b80046402ab0bbf4e8cec4e05c27`
- [data_raw_ops_archives-p00.tar.part015](https://drive.google.com/file/d/1ykVpfVEeOlQgPmQIo0JYoOUphp__ZDMj/view) 95,000,000 B md5 `839d4fbc368fa1bfbcbf4e8ed1368814`
- [data_raw_ops_archives-p00.tar.part016](https://drive.google.com/file/d/1kZqpAS6jhxaeeWZBUnbwDeN3H4VPkyPT/view) 95,000,000 B md5 `e1e619092e4991089772341585169ad8`
- [data_raw_ops_archives-p00.tar.part017](https://drive.google.com/file/d/1YSprO-Z30MagEyDfvveatKiaQJS-Ge46/view) 95,000,000 B md5 `e0f01efb686731310b0ddc3c77f3fcfe`
- [data_raw_ops_archives-p00.tar.part018](https://drive.google.com/file/d/1W35iMStH8kXaVPRYGnsY_Rqtgy9pzS2A/view) 27,349,120 B md5 `63c208cd940c8b23e24d3b8b8b3ce88e`

**data_raw_ops_archives-p01.tar**
- [data_raw_ops_archives-p01.tar.part000](https://drive.google.com/file/d/1AU8DLjjLA5lCiXFB3pn09D048ADObKiD/view) 104,000,000 B md5 `b35b41e5f215c48fa4cfae5e9aef0f23`
- [data_raw_ops_archives-p01.tar.part001](https://drive.google.com/file/d/1CD5s0cHqa0uX4rdHqPY0UaQGuf1YlEav/view) 104,000,000 B md5 `956955c39e421e97b752dc670108815e`
- [data_raw_ops_archives-p01.tar.part002](https://drive.google.com/file/d/1yYPXyz7-SdiYGDespf63ImgXpbNtI_tp/view) 104,000,000 B md5 `87d723bb900aa9b786c6031d91773b2b`
- [data_raw_ops_archives-p01.tar.part003](https://drive.google.com/file/d/1Ctx260EejENwj_53MlJ8cXFcMkX_LYBn/view) 104,000,000 B md5 `4e2d3565d879ba0e475ceecaad5b55f0`
- [data_raw_ops_archives-p01.tar.part004](https://drive.google.com/file/d/1M8NX3GHlyOCDPn0BNkZVYC1UNpnfx0QB/view) 104,000,000 B md5 `14d4b689cc65be33544b235dda3a72dd`
- [data_raw_ops_archives-p01.tar.part005](https://drive.google.com/file/d/1eIZZ8TwMsJZpDAvCCx6bW-EXLOtkFiJJ/view) 104,000,000 B md5 `661ff204f5cf398185a8f5d3a609dc0a`
- [data_raw_ops_archives-p01.tar.part006](https://drive.google.com/file/d/16vEdYFiv4ORo3qHyMHTlQYWqOjFJIlf0/view) 104,000,000 B md5 `c419893a374c480a49a2d1bd625991fa`
- [data_raw_ops_archives-p01.tar.part007](https://drive.google.com/file/d/1s6E5LHvCU-y0RedzmWjGlcRaQoU47XPt/view) 104,000,000 B md5 `0c12558e42db1e635c03bd4af62aa7d1`
- [data_raw_ops_archives-p01.tar.part008](https://drive.google.com/file/d/1Cs1DT8FUT4l30tpXACAkjPw68U_NKcpN/view) 104,000,000 B md5 `c8fd5d8152f5534867907def398bad1a`
- [data_raw_ops_archives-p01.tar.part009](https://drive.google.com/file/d/105UK1eEuwBt48M7-xRftYEekmH1tJMRP/view) 104,000,000 B md5 `e9d16cd6703b7daa104a85bb65eaf70f`
- [data_raw_ops_archives-p01.tar.part010](https://drive.google.com/file/d/1_KYF-voMm3hLDsD_xu2AclPcaLSKXon8/view) 104,000,000 B md5 `ae72a72ed3f43cec3051736ba7ec1303`
- [data_raw_ops_archives-p01.tar.part011](https://drive.google.com/file/d/1S3-VFIe0NjpY23DuXMKr0XZpyNTGp4rj/view) 104,000,000 B md5 `b618baf903760f0e0623d4db83c792e3`
- [data_raw_ops_archives-p01.tar.part012](https://drive.google.com/file/d/10_RKbB0F0MHgncELNpAuNSZtEwmtfeO7/view) 104,000,000 B md5 `720e783cfa79e1f6256ad91b82cdc00a`
- [data_raw_ops_archives-p01.tar.part013](https://drive.google.com/file/d/1aPuOqI7_rEgpsF0-i1N5dI62xzs6pWOE/view) 104,000,000 B md5 `1e53e43721a6cfe34ee6184a0181eaa2`
- [data_raw_ops_archives-p01.tar.part014](https://drive.google.com/file/d/1K-Pp5ZUR9uFFBnyOwD_BH2KYa_cjoR9u/view) 104,000,000 B md5 `cf3a2bcd87faac47f80b960b555f0c08`
- [data_raw_ops_archives-p01.tar.part015](https://drive.google.com/file/d/1C2usnADWfBSBWO4g42teCBIFf4zTv8NK/view) 104,000,000 B md5 `d0e3948e83bb8964cf1fa58e4e51991a`
- [data_raw_ops_archives-p01.tar.part016](https://drive.google.com/file/d/1hiP3ff2OeH83Xwdss9mXmF4B-4_B05Vt/view) 104,000,000 B md5 `bd4a6c3ec534478b892c210eae351301`
- [data_raw_ops_archives-p01.tar.part017](https://drive.google.com/file/d/12kOv2m965iPy7sWACjNcIu-0_KD533ir/view) 7,861,760 B md5 `99669777a0d12cc14eb7c71863e2dd35`

**data_raw_ops_archives-p02.tar**
- [data_raw_ops_archives-p02.tar.part000](https://drive.google.com/file/d/1bTT98Q1Uwh2ag-E3annzNzG9GNnLutpA/view) 104,000,000 B md5 `03c5765eb25c6288ca19cd368061f90a`
- [data_raw_ops_archives-p02.tar.part001](https://drive.google.com/file/d/17oncVdbAvVXWS11hcuMz8g7LRj5Snrum/view) 104,000,000 B md5 `53ae3ba7b6ee5b4c6ad6edf5fade1b3f`
- [data_raw_ops_archives-p02.tar.part002](https://drive.google.com/file/d/1g0c0g6XcufwSvNrzN2m4FRhtZvFB9H2a/view) 104,000,000 B md5 `886d565218a4d0c80cc315102c37945f`
- [data_raw_ops_archives-p02.tar.part003](https://drive.google.com/file/d/1a8NfO1ZbhRkqNBm7Wecrx1ViKeF9Ty2g/view) 104,000,000 B md5 `9847077532f022f45e6cf64894623c31`
- [data_raw_ops_archives-p02.tar.part004](https://drive.google.com/file/d/1RmdkA_s2kRy4NRjGUvtOYDGoZ0oW6VJm/view) 33,945,600 B md5 `09affb0cbb0ea53bc87e3d4e54575288`

**data_raw_pm-p00.tar**
- [data_raw_pm-p00.tar.part000](https://drive.google.com/file/d/1uSs_optwcDhqHdi_92ZOBNAeDtKBmrr6/view) 104,000,000 B md5 `bfa1e07e871ba1c005ae52e2a3080e2f`
- [data_raw_pm-p00.tar.part001](https://drive.google.com/file/d/1DO4IXmm_KYL8hh8peAKqBOKB8SlgTSFs/view) 104,000,000 B md5 `f6bb1475a2ffa894bebe47f162fd53a6`
- [data_raw_pm-p00.tar.part002](https://drive.google.com/file/d/1WKitmKMPiL2LT-FQQYBOH2zGUlkS-z-Z/view) 104,000,000 B md5 `ec5e4bf3a4ed6de58fcc391a780f396a`
- [data_raw_pm-p00.tar.part003](https://drive.google.com/file/d/1QWqbd67_Wm-87g23FzGpLcyuLI5rECjW/view) 104,000,000 B md5 `16caca2fd7a08691199c872687c37e5f`
- [data_raw_pm-p00.tar.part004](https://drive.google.com/file/d/1Fiz1aRLl4AjgOCJDpQQoBgBkrF8BSJ2k/view) 104,000,000 B md5 `74d0626a2b9d89343bc6a1d6f9c706cd`
- [data_raw_pm-p00.tar.part005](https://drive.google.com/file/d/10amzGIZpuafVm9IdzgcmpUqv4TxAVpTF/view) 104,000,000 B md5 `feca5c063bfa58b15ceeec49de98b458`
- [data_raw_pm-p00.tar.part006](https://drive.google.com/file/d/1MXRgcuiCjsnA9ojO9RGVLanBGSzjL5l7/view) 104,000,000 B md5 `f120ada089b3e3322ef119b3074bfc9a`
- [data_raw_pm-p00.tar.part007](https://drive.google.com/file/d/1iiWsmCGepHFZ23af7CWf5HJYb9BJ5bzM/view) 9,402,880 B md5 `cad8ef9a4311c2063d82ee733c36ef57`

**data_raw_weekend_football_oct-p00.tar.gz**
- [data_raw_weekend_football_oct-p00.tar.gz.part000](https://drive.google.com/file/d/1YLOrclFaNgAhyGKVom6zH0_YKXd7P1lP/view) 39,576,457 B md5 `2ca30ddd13c1e238a538ed2bbbec57b2`

## Kept locally (not archived)

- Active model inputs per research/ops/README.md (Nov 4 removal broke these): cfb/, nba_v2/, nba_box/, nhl_*/, nfl_week_*.csv, nfl_games.csv, games_v2/, nfl_v2/, nfl_v4/, nfl_factors/, odds_hist/, grading/, lineups/, outside_models/, etc.
- gap_capture/ (3.1 GB): live capture loop (scripts/capture_game_lines.py) writes it now; game_lines.sqlite3 is open.
- Files modified in the last 3 days: 881 in game_lines_capture/, 12 recent compaction archives in .ops_archives/, 2 in matchup_*, weekend_football/20261114T1820.
- Small research/live-referenced dirs and loose files (kalshi_http.lock, published-model json, etc.).
