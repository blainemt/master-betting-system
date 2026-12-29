# /workspace/scratch restore manifest (Backup Bot, 2026-12-11 ~10:15 PM PT)

Grok Bot approved trimming the rest of /workspace/scratch at 10:13 PM PT. The whole tree was archived and verified first.

## Archive

- Drive folder: offload_20261211T1100, id `175j3uQKoBurICIAaSKtLa1wEief0AN5O` (inside "Master Betting - Cold archive").
- Chunk c000: `S1_scratch.tar.zst.c000`, 95,000,000 B, Drive id `1kQffDQvkpGaEEa3p88oZ7z7OO_gE8WA3`.
- Chunk c001: `S1_scratch.tar.zst.c001`, 75,193,669 B, Drive id `1bTh6xpdV4UQOqRD11q6Shpohh2sQypHK`.
- Joined tar.zst: 170,193,669 B, sha256 `47e8fa8298760fc99a3563d033b8cd5bae2c339a658b7d434606fc8a983958c0`.
- Archive holds all 91 original scratch files (1,392,555,304 B). Members are stored with paths like `workspace/scratch/<folder>/<file>` (leading slash stripped).
- Manifests bundle (members list with sha256): Drive id `1nVAUyIkKlt72qcPH9gCFh51zx99HijFa`.

## Restore steps

1. Download both chunks from Drive (ids above) into one folder.
2. `cat S1_scratch.tar.zst.c000 S1_scratch.tar.zst.c001 > S1_scratch.tar.zst`
3. Check: `sha256sum S1_scratch.tar.zst` must equal `47e8fa8298760fc99a3563d033b8cd5bae2c339a658b7d434606fc8a983958c0`.
4. `zstd -d S1_scratch.tar.zst -o S1_scratch.tar`
5. Restore one member (paths are relative to /): `tar -x -f S1_scratch.tar -C / workspace/scratch/<folder>/<file>`
6. Restore a whole folder: `tar -x -f S1_scratch.tar -C / workspace/scratch/<folder>`
7. Restore everything: `tar -x -f S1_scratch.tar -C /`
8. Check each restored file size and sha256 against the table below.

## Scripts that read each folder (paths relative to /workspace/master-betting)

- `market_scout_2026-12-01`: research/market_scout/sweep1_analyze.py, sweep1_pm_flb.py, sweep2_analyze.py, sweep2_fetch_legs.py, sweep3_H5_devig_correction.py, sweep5_h3b_pairs.py, sweep5_h3b_tagjoin.py, large_parlay/an5.py, large_parlay/codex_report.py, large_parlay/codex_score.py; research/strategy_lab/exp69_scout_sweep2_totals_and_clustering.py, exp71_samegame_allhit_verify.py, exp130_idea166_win_autopsy.py, exp147_struct_build.py, exp153_idea186_chain.py
- `market_scout_2026-12-02`: research/market_scout/sweep7_H10_stale.py, sweep8_H11_prop_flb.py, sweep8b_H11_tip.py; research/strategy_lab/exp119_scout141_model_vs_price.py
- `market_scout_2026-12-07`: research/market_scout/sweep14_H19_score.py (plus /workspace/scratch/market_scout_2026-12-07/peek.py and nw_backup.py, archived)
- `market_scout_2026-12-08`: research/market_scout/sweep4_interim_look.py
- `blindspots_2026-12-01`: scripts/real_kalshi_leg_loader.py; research/risk/pull_live.py, recompute_legp_calibration.py, same_game_model.py; research/model_continuous/round_228/verify.py, round_231/check.py, round_232/verify.py, round_232/analyze.py; research/blindspots/2026-12-04_risk-D-nested-rungs.py; research/live_snipe/build_placer_legs_table_2026-12-01.py; research/strategy_lab/exp130_idea166_win_autopsy.py, exp147_struct_build.py

Note: empty directories were left in place under /workspace/scratch so scripts that expect a directory still find it.

## Files trimmed (44 files, 1390196061 B)

| path | bytes | sha256 | tar member path |
|---|---|---|---|
| `/workspace/scratch/blindspots_2026-12-01/NOTES_2026-11-30.md` | 7118 | `8628ec8204af858f1c4cae58ed253ef8480941aa40c00ef64933338cca4bca15` | `workspace/scratch/blindspots_2026-12-01/NOTES_2026-11-30.md` |
| `/workspace/scratch/blindspots_2026-12-01/analysis_summary.json` | 777 | `27ae29285cf50fd6f1a2e32003c03d275b67df338a7bd8cf58665df30c3427a7` | `workspace/scratch/blindspots_2026-12-01/analysis_summary.json` |
| `/workspace/scratch/blindspots_2026-12-01/analyze.py` | 23791 | `5199683c1048be00ddbb1b3075663925f4fde7494e4c669e55b8a06a153f7295` | `workspace/scratch/blindspots_2026-12-01/analyze.py` |
| `/workspace/scratch/blindspots_2026-12-01/clock_emp_v1_diagnostic_metrics.json` | 10752 | `e8d5525582efe459669cbb1cf98e9efc6cf7d1613247d9a0f66cd6c1cddf1611` | `workspace/scratch/blindspots_2026-12-01/clock_emp_v1_diagnostic_metrics.json` |
| `/workspace/scratch/blindspots_2026-12-01/d_recompute.json` | 8500 | `840cd8f4f73c7ead0830e1b819964d21ad4514fe298dcc3687848021571bc8cc` | `workspace/scratch/blindspots_2026-12-01/d_recompute.json` |
| `/workspace/scratch/blindspots_2026-12-01/exp45_nba_7080_results.json` | 23359 | `f6d06ebf89c79296fdedec62ab926bf9ced17462ce1d979674b2a6383abf6816` | `workspace/scratch/blindspots_2026-12-01/exp45_nba_7080_results.json` |
| `/workspace/scratch/blindspots_2026-12-01/exp45c_nov6_27_correction.json` | 13179 | `462196444ebb7b63bb500d5f5e11da6954a2ced29cacb09c5bd9cbd2c6423fcc` | `workspace/scratch/blindspots_2026-12-01/exp45c_nov6_27_correction.json` |
| `/workspace/scratch/blindspots_2026-12-01/exp47_results.json` | 10465 | `0797e582af88392f33beb8c4290df9f4f2524a1d0200595db7d7868e7d5127b7` | `workspace/scratch/blindspots_2026-12-01/exp47_results.json` |
| `/workspace/scratch/blindspots_2026-12-01/exp47c_primary_1106_1127.json` | 10444 | `c2b2498684fd4e95bfa3297a0e0571a66e6c91112f2fbf3214fd97f5a7289a66` | `workspace/scratch/blindspots_2026-12-01/exp47c_primary_1106_1127.json` |
| `/workspace/scratch/blindspots_2026-12-01/grader_queue.json` | 2577 | `6c12b18fd441b1d62fe3829911dd27424a185cc4562542fa497b94d6288b55b5` | `workspace/scratch/blindspots_2026-12-01/grader_queue.json` |
| `/workspace/scratch/blindspots_2026-12-01/live_game_summary.json` | 6144 | `3a0f9f5f338c2101f10aa90de3f354730bbe8e9a74910d33319937853774cb21` | `workspace/scratch/blindspots_2026-12-01/live_game_summary.json` |
| `/workspace/scratch/blindspots_2026-12-01/p10sec.md` | 2233 | `21f31b200349e7b6c6170f8da0d22e6e8623d1635468b431fd149b069bac6c07` | `workspace/scratch/blindspots_2026-12-01/p10sec.md` |
| `/workspace/scratch/blindspots_2026-12-01/p11sec.md` | 1617 | `f22b4d32b6af3863a3259d5c23abb7dc4a719a4f3073889a860f38dccb34ed7e` | `workspace/scratch/blindspots_2026-12-01/p11sec.md` |
| `/workspace/scratch/blindspots_2026-12-01/p12sec.md` | 1690 | `fced15cbdbbae6f2b5e605ee768f55b6d72291a25fcdbbf6884ae55ff270951d` | `workspace/scratch/blindspots_2026-12-01/p12sec.md` |
| `/workspace/scratch/blindspots_2026-12-01/p2/hist_positions.json` | 116546 | `7fe905895185f3088b88513dc2a51fe1cbe8d6073b853d1f516c1139e514c5b3` | `workspace/scratch/blindspots_2026-12-01/p2/hist_positions.json` |
| `/workspace/scratch/blindspots_2026-12-01/p4/cache/kalshi_markets.json` | 125856 | `460f76a84acbe29ab1c2c0569d540e79843a037d75875647c58796a9055326af` | `workspace/scratch/blindspots_2026-12-01/p4/cache/kalshi_markets.json` |
| `/workspace/scratch/blindspots_2026-12-01/p4/exp66_cache/markets.json` | 48644 | `cde81ba301fc7912bc3dc1d2eca1d57358015a2e6040eefdd5b3d0e668de0d93` | `workspace/scratch/blindspots_2026-12-01/p4/exp66_cache/markets.json` |
| `/workspace/scratch/blindspots_2026-12-01/p4/exp66_copy.py` | 7641 | `6699903a700a39d14f3899c6dfccb4d7fa21ccfd0910b2d40377a24b25624168` | `workspace/scratch/blindspots_2026-12-01/p4/exp66_copy.py` |
| `/workspace/scratch/blindspots_2026-12-01/p4/ticket_level.csv` | 6179 | `1f60968d75fd1be04c56f7838f94d03e76c4ffd4002b233e06ce05ae0ff07b50` | `workspace/scratch/blindspots_2026-12-01/p4/ticket_level.csv` |
| `/workspace/scratch/blindspots_2026-12-01/p4/typed_join.pkl` | 47078 | `9b29c1f0fcb9c5cf1e9227313b59b64e3ba62c27e19294a3aa31436de3544ebf` | `workspace/scratch/blindspots_2026-12-01/p4/typed_join.pkl` |
| `/workspace/scratch/blindspots_2026-12-01/p5/coverage_out.txt` | 4411 | `04a27a843c7f7e2f139e3d5bd184605cfd7bdfbef1d72a3fd5582cffb9990590` | `workspace/scratch/blindspots_2026-12-01/p5/coverage_out.txt` |
| `/workspace/scratch/blindspots_2026-12-01/p5/h5h6_copy.out` | 12499 | `99da68c7f8f79d94c8e8dbb82b2ddc1ec47cc8cfd553d6443b3f0af4cd9b97a4` | `workspace/scratch/blindspots_2026-12-01/p5/h5h6_copy.out` |
| `/workspace/scratch/blindspots_2026-12-01/p5/h5h6_copy.py` | 39143 | `b8dfa8d0dd645c0f28bb4921f606abcfce1e307383c8dbfe84eb1355b4ed7c67` | `workspace/scratch/blindspots_2026-12-01/p5/h5h6_copy.py` |
| `/workspace/scratch/blindspots_2026-12-01/p5/h5h6_power_results.json` | 79267 | `52174281873371f5d99959253a9ccbc39d3580d3cdc16de88baf680bef6e5dd8` | `workspace/scratch/blindspots_2026-12-01/p5/h5h6_power_results.json` |
| `/workspace/scratch/blindspots_2026-12-01/p9/gate.py` | 1957 | `94fcfbb83cc5d055f89ec587a9d026edcbceb94802c566a2902cba96181954b7` | `workspace/scratch/blindspots_2026-12-01/p9/gate.py` |
| `/workspace/scratch/blindspots_2026-12-01/p9/load.py` | 1278 | `779421372f8c1dd69a1115f24471617cc9cf438ce66df7ff737fff1f747a4b6f` | `workspace/scratch/blindspots_2026-12-01/p9/load.py` |
| `/workspace/scratch/blindspots_2026-12-01/p9/logsec.md` | 1723 | `277225e516d9ddf29f83afeca5eab6231b7d3f382b83f5b2a663ac8d70bafd28` | `workspace/scratch/blindspots_2026-12-01/p9/logsec.md` |
| `/workspace/scratch/blindspots_2026-12-01/p9/mirror.py` | 764 | `de37d2b0f1466bec20d22b8ae5cf1874b0c1e285f95f40c6b8cd0c5c45098e28` | `workspace/scratch/blindspots_2026-12-01/p9/mirror.py` |
| `/workspace/scratch/blindspots_2026-12-01/r119_REFUSED_SEALED_20261201T055322Z.json` | 259 | `9ddd62b6a6e7dacc188db3870d2597dd18d1816a8905c59c41ae861a6f2938e2` | `workspace/scratch/blindspots_2026-12-01/r119_REFUSED_SEALED_20261201T055322Z.json` |
| `/workspace/scratch/blindspots_2026-12-01/real_ticket_dependence_pass1.json` | 7066 | `19e7cfef47449817a8edf12844b692bfc358dd99c762c15b7de2a399e4365a61` | `workspace/scratch/blindspots_2026-12-01/real_ticket_dependence_pass1.json` |
| `/workspace/scratch/blindspots_2026-12-01/ticket_pnl_corrected.json` | 166261 | `d14cbffd4d5f560be0fd78c10066aab80c0f46da4ba3644c8b664c6480c1baca` | `workspace/scratch/blindspots_2026-12-01/ticket_pnl_corrected.json` |
| `/workspace/scratch/blindspots_2026-12-01/ticket_recompute.json` | 51709 | `c387d340eec571941371128e11cc49f46fb1d5ff808516af4b05316ab0360347` | `workspace/scratch/blindspots_2026-12-01/ticket_recompute.json` |
| `/workspace/scratch/blindspots_2026-12-01/type_summary.json` | 2419 | `611618dd5aae53b19f78339c98d144b39c609566b7e5f1c1c65350c288104774` | `workspace/scratch/blindspots_2026-12-01/type_summary.json` |
| `/workspace/scratch/market_scout_2026-12-01/codex_h1h2/ms_extract.db` | 223051776 | `a95c9412cd9ffdbf9faf6bc3dd55400cda05107b4e120a1389e772bdcc8f56e4` | `workspace/scratch/market_scout_2026-12-01/codex_h1h2/ms_extract.db` |
| `/workspace/scratch/market_scout_2026-12-01/codex_h5h6/pinn_props.db` | 61448192 | `19ceea1a0005b4c8aa8f3d42e83ea3464cf08a445719371e1c02b54eb8391904` | `workspace/scratch/market_scout_2026-12-01/codex_h5h6/pinn_props.db` |
| `/workspace/scratch/market_scout_2026-12-01/large_parlay/codex.pid` | 7 | `79fe0c90b94de74908c92fcaa910201e64698f8510b3559641867586bac9f447` | `workspace/scratch/market_scout_2026-12-01/large_parlay/codex.pid` |
| `/workspace/scratch/market_scout_2026-12-01/pm_kalshi_slim.db` | 156737536 | `c15b993ff768b17826b6cdc48aad1b29e40bfb9ec73e916946b01babe3f0520e` | `workspace/scratch/market_scout_2026-12-01/pm_kalshi_slim.db` |
| `/workspace/scratch/market_scout_2026-12-02/nw.db` | 387039232 | `d601c50f74cb0a8f58aaa0d527db117ab5614e7c1d0c1a11ddef4fcb3340aa7d` | `workspace/scratch/market_scout_2026-12-02/nw.db` |
| `/workspace/scratch/market_scout_2026-12-07/espn_tips.json` | 3544 | `ca85c097147be377bb1f9e13da727dcef945ed10f9639a594d779283b7866569` | `workspace/scratch/market_scout_2026-12-07/espn_tips.json` |
| `/workspace/scratch/market_scout_2026-12-07/nw.db` | 560488448 | `37941aa2d83c584e7a8a0b6c90a206dc754122aeca6d1792365b36ba59dc2099` | `workspace/scratch/market_scout_2026-12-07/nw.db` |
| `/workspace/scratch/market_scout_2026-12-07/nw_backup.py` | 366 | `2a035488fac5a67083e1adc98ccd196a874d666a4af533210d775d9010da739f` | `workspace/scratch/market_scout_2026-12-07/nw_backup.py` |
| `/workspace/scratch/market_scout_2026-12-07/peek.py` | 550 | `2f28c2a5807e81506aa168d6d09165b8ccb4209ff5cb71bc6cfbe5b6bb6a276b` | `workspace/scratch/market_scout_2026-12-07/peek.py` |
| `/workspace/scratch/market_scout_2026-12-07/settle_cache.json` | 479481 | `26d0b91bab7c833c4893ed9c5c5110d7ad07e3c639af95564b9a19568d783ead` | `workspace/scratch/market_scout_2026-12-07/settle_cache.json` |
| `/workspace/scratch/market_scout_2026-12-08/event_game_map_rebuilt.json` | 103583 | `af7e87bec0fb2e67ad3fb867b9f7768593184b857f5dc8598bbcce0fe52b0492` | `workspace/scratch/market_scout_2026-12-08/event_game_map_rebuilt.json` |
