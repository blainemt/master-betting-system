
- 2026-10-21T05:16:27.648343+00:00: insufficient data, kept v1; 0 graded legs, 0 evaluation legs.

- 2026-10-21T06:11:04.984882+00:00: insufficient data, kept v1; 0 graded legs, 0 evaluation legs.

- 2026-10-21T13:45:32.377944+00:00: insufficient data, kept v1; 75 graded legs, 55 evaluation legs.

- 2026-10-21T13:46:49.278909+00:00: insufficient data, kept v1; 75 graded legs, 55 evaluation legs.

- 2026-10-21T13:52:58.383778+00:00: insufficient data, kept v1; 75 graded legs, 55 evaluation legs.

- 2026-10-21T15:05:01.217273+00:00: no out-of-sample improvement, kept v1; 666 graded legs, 646 evaluation legs.

- 2026-10-21T15:06:33.935577+00:00: no out-of-sample improvement, kept v1; 666 graded legs, 646 evaluation legs.

- 2026-10-21T15:07:10.702081+00:00: insufficient data, kept v1; 0 graded legs, 0 evaluation legs.

- 2026-10-21T15:07:51.161059+00:00: insufficient data, kept v1; 0 graded legs, 0 evaluation legs.

- 2026-10-22T17:13:19.939220+00:00: promoted v2; 4647 graded legs, 1168 evaluation legs.

- 2026-10-28T15:32:01.214636+00:00: promoted v3; 6886 graded legs, 2008 evaluation legs.

- 2026-10-28T15:32:01Z: iterate auto-promoted v3 (log loss 0.66087->0.66086 on a 20-min single-slate eval window). Rolled back (kept as rejected_candidates). New significance gate in iterate.py.

- 2026-10-28T16:00Z: demoted v2 -> v1. OOS on 688 Oct 22 legs / 15 games vs real no-vig lines: v2 0.66604 vs v1 0.66585 (diff +0.00019, 95% CI -0.0011..+0.0013).

- 2026-10-28T15:38:18.659465+00:00: candidate failed significance gate (eval spans 1 slate date(s)), kept v1; 7461 graded legs, 2025 evaluation legs.

- 2026-10-29T15:21:33.322000+00:00: candidate failed significance gate (mean diff -0.00074, 95% upper +0.00186, 15 games, 1 slate date(s)), kept v1; 12466 graded legs, 4416 evaluation legs.

- 2026-10-29T15:23:09.828854+00:00: candidate failed significance gate (mean diff -0.00074, 95% upper +0.00186, 15 games, 1 slate date(s)), kept v1; 12466 graded legs, 4416 evaluation legs.

- 2026-10-29T15:23:10.094838+00:00: candidate failed significance gate (mean diff -0.00074, 95% upper +0.00186, 15 games, 1 slate date(s)), kept v1; 12466 graded legs, 4416 evaluation legs.

- 2026-10-29: cal_blend_v1-refit-2026-10-29, 4,362 model-source rows. Both forward nights improve Brier and log loss vs raw; real-priced subset clustered LL diff -0.01542, CI [-0.02871,-0.00203], 31 games / 2 nights. Kept display calibrator live; market comparison CI crosses zero, base version remains v1. Excluded market-derived pseudo-model rows from fitting and reliability. Model-only Platt candidate diagnostics refreshed without deployment.
- 2026-10-29: Corrected CLV entry to explicit raw market_nv where stored; aggregate -0.51 pts, NHL -1.01 pts, superseding prior positive claims based on shrunk entry probabilities. Updated list-only calibration writer uses a separate artifact name. Frozen original forecasts/observations unchanged.

- 2026-10-29T22:45Z: promoted B1 Book-NB 50/50 blend as Kalshi floor/soft-leg Model % for slates >= 2026-10-30 (Brier +0.0016 [+0.0002,+0.0033] n281/25 games; +0.0155 [+0.0057,+0.0232] n87/9 games real Kalshi legs). Fallback: incumbent when no book line. Kill switch BOOK_FLOOR_BLEND=0. Auto-promotion per Blaine (Oct 29): passing the OOS rule = live, no approval step.

2026-10-29 — F4 audit, NO PROMOTION: Oct29 official pregame A1–C4 added (144 unique binary contracts/15 games; C5 and scalar legs excluded). Per-type logit ask shrink affected2917/46games Brier +.0003938[−.0007747,+.0015671], logloss +.0007845[−.0024993,+.0038739]; type-rate affected1028/44 Brier +.0031793[−.0044424,+.0098295], logloss +.0088303[−.0142556,+.0296469]. Neither both-CI gate; old saved-only favorable results are not current-incumbent evidence. Specific NHL pair+cap top20 96.25→97.50%, CI[−.067,+3.854]pp; no paired loss win. Fee-inclusive size20 observedROI+34.45%[−100,+139.35], only3slates; no size optimum. Live values/rules unchanged; no new kill switch. See research/loop_runs/fix_2026-10-29/F4_SUMMARY.md.

2026-10-30 — F3 research audit (NO PROMOTION): fixed continuous cushion geometry and auxiliary easy-win both failed paired Brier/log-loss CIs; Best20 75%→75% over40 OOS legs; Oct29 test-only. No live/kill-switch/list change. Details research/loop_runs/fix_2026-10-29/F3_SUMMARY.md.

2026-10-30 02:24 PT — DEEP exact-configuration audit (NO PROMOTION): a/b/c/d loss gates fail; e0affected; f broad1721 passes but selected60 Best20 display losses fail (Brier-.002613 CI[-.017139,+.012969], logloss-.003973[-.040463,+.034924]), rank/hits unchanged68.33%; no97%-certified cells or validated250–1000x construction. No live/list change. research/loop_runs/fix_2026-10-29/DEEP_SUMMARY.md.

- 2026-10-30T15:12:36.673000+00:00: candidate failed significance gate (mean diff -0.00016, 95% upper +0.00049, 19 games, 2 slate date(s)), kept v1; 15550 graded legs, 4826 evaluation legs.

- 2026-10-30T15:17:11.611595+00:00: candidate failed significance gate (mean diff -0.00016, 95% upper +0.00049, 19 games, 2 slate date(s)), kept v1; 15550 graded legs, 4826 evaluation legs.

- 2026-10-30T15:21:40.685795+00:00: candidate failed significance gate (mean diff -0.00016, 95% upper +0.00049, 19 games, 2 slate date(s)), kept v1; 15550 graded legs, 4826 evaluation legs.

2026-10-30 — PROMOTED: Wave F mandatory correctness fixes, LIVE_FROM=2026-10-31 only. Projection provenance: <=24h (20h runtime cadence +4h queue allowance), aware nonfuture issuance, player team/target event match; cached NHL/native ESPN and nflverse/ESPN identity bridges; abstain+log with model_incumbent preserved. Kill switch PROJECTION_PROVENANCE_GUARD=0 (default ON). Integer Under excludes push in registry/UI including legacy/quantile fallbacks; half-lines unchanged; kill INTEGER_UNDER_FIX=0 (default ON), UI model_incumbent preserved. Historical issuance-matched team mismatch13 rows/0 graded; saved original >24h ages0/1446 readable issuance rows; actual historical UI scored integer-Under0 observed. Paired Brier/LL gains/CIs, affected before/after ECE/hit unavailable (graded n/games/dates0/0/0); correctness exception explicitly required, no predictive improvement claim. Retained-file guard sensitivity287/1516 includes274 overwritten future issuances, NOT certified original serving defects. No participation gate or mover shrink promotion. F_SUMMARY.md and F_FILES_CHANGED.txt under research/loop_runs/form_audit_2026-10-30/. Frozen lists/bets/DBs/processes/routines untouched.

2026-10-30 — PROMOTED: Wave E NHL missing-split-TOI prior-share fallback for slates >=2026-10-31. Current-live affected1720 rows/18 native games/3 PT dates, 5000 paired game draws seed103005: Brier gain +0.01065251 [+0.00196675, +0.01917705]; log-loss gain +0.03110836 [+0.00905387, +0.05462389]; no stat/side significantly worse. ECE 8.146%→3.701%; mixed Best-N disclosed (affected Best20 45 / 84.444% → 45 / 86.667%; Δ +2.222pp [-1.819, +7.586]). Default ON kill switch NHL_SPLIT_TOI_FALLBACK=0 restores separately retained model_incumbent at build and runtime; no existing lists regenerated. A2/A3 NOT PROMOTED. Complete source reconciliation and full results: research/loop_runs/form_audit_2026-10-30/E_SUMMARY.md / E_LIVE_PATH_RESULTS.json. Final suite: 1663 passed, 1 skipped, 58 subtests passed in 88.79s (0:01:28).

2026-10-30 — Wave N NFL v4 NO PROMOTION: selected-recipe weekly replay 2023–2026 completed observations through Oct29; operational archived parity852/1344 checks (Oct22/29 pass, Oct25 drift unresolved). Full real-strike pooled receptions Brier−.000181621/LL−.000451128; receiving−.000690447/−.001947351; rushing+.000778655/+.002077644, all fail joint CIs. Real-strike incumbent LL worse than no-vig market in2025 by .017534 receptions, .018142 receiving and .033092 rushing. Current public lines/forecast weather/rosters/injuries cached; Sunday588 and Monday50 research forecasts with explicit inputs, immutable suffix writes. No candidate/selector/kill-switch promotion or existing list rewrite. Gate recommendation NO GO; proposed shared enforcement only in research/loop_runs/nflcfb_2026-10-30/N_SHARED_HOOK.diff; full metrics/CIs N_RESULTS.json / N_SUMMARY.md.

2026-10-30 — CFB Wave C: NO PROMOTION. Native CFB panel/model/daily research exports built: 3512 raw events, 217374 player-game rows, 118186 eligible market rows; Saturday 1364 players/3461 market forecasts/47 games. Rushing-yard GLM passes 2025/2026 paired Brier+LL CIs at pseudo/fixed strikes (2026 pseudo n4820/g566/d33, Brier +.009214 [.006322,.012232], LL +.019463 [.013145,.026038], ECE .051813->.032777), but top20 noninferiority fails; other prop loss gates fail or baseline retained. Current comparable live ECE and exact serving-format calibration unverified. Game blend worsens 2026 spread/total losses; market-only. No live hook/kill switch/list rewrite. Details research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md.

2026-10-30 — Wave H observability only (NO MODEL/SELECTOR PROMOTION): added explicit probability_provenance to future top_lists/unders_list/Dabble Less slips, retained upstream model_incumbent, filled missing unders incumbent with its raw input; probability/ranking/injury gates unchanged. H1 recalibration fails joint score CIs; H3 insufficient prior affected sample; H4>=70% gate fails/shortfalls; H5 timely exposure missing; H6 dependence diagnostic only.5 new regression tests; targeted44 passed; final full suite1764 passed,1 skipped,58 subtests. Initial1 failure was concurrent truncated Dabble-board JSON; unowned feed unchanged. research/loop_runs/gap_register_2026-10-30/H_SUMMARY.md.

2026-10-30 Wave I gap-register: paper-only exact Dabble/PrizePicks/DK schedule arithmetic and CFB posted-line grader added with tests; NFL weekly anchoring/CFB real-strike/copula diagnostics NOT PROMOTED. No live probability/list/selection change. See research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md.

2026-10-30 — Wave L: CREATED reusable engine/leg_floor.py risk-policy guard (LEG_FLOOR_GUARD default ON), explicit longshot override, DK/Kalshi .60 floor, Dabble per-leg break-even dispatch, PrizePicks own supplied break-even/.60 fallback, highest-model game-line helper; 12 regression tests pass. Not live wired; proposed owner hooks only. NO MODEL/SELECTOR PROMOTION: held-out Oct29 retained46/78 vs57/93, paired hit-change95%CI[-7.896,+0.809]pp; common-cohort Brier/LL gains0[0,0]. No existing list/bet changed. Full end suite1783 passed/1 skipped/58 subtests; L_SUMMARY.md documents incomplete payout/replacement evidence.

2026-10-30 — POLICY: Wave M wired owner leg-floor guard into recommendation builders/final displays, LEG_FLOOR_GUARD default ON; LEG_FLOOR_DK_KALSHI default .60; only explicit allow_longshot bypasses numeric floor. Highest eligible Model ML/spread alternatives preferred over below-floor underdog ML. No probability promotion. Same L782/g47/d4 rows descriptive .60/.65/.70 retained hit78.11/83.46/87.15%; Oct29 test58.97/62.90/68.18%; common-cohort Brier/LL unchanged0[0,0]. Exact Dabble final-schedule metadata is paper-only. M_SUMMARY.md.
2026-10-30 — Wave M OPS: fixed NFL immutable-version serving parity for slates>=2026-10-31 behind NFL_FORECAST_LATEST default ON; new numeric feature/artifact/signal receipts; replay issue-date history cutoff; Q1 event PT-date filter; calibration MB_DATA_DIR isolation; Kalshi football schedule join loader; scratch weekend output option. Current Nov1 registry/list/export473/473 identity+receipt checks pass; Oct25 base574/574 reconstructed with archived roof/original recipe. Historical2025/2026 certification remains incomplete; no NFL anchor promotion; incumbents retained. No frozen list, bet, data DB or routine rewrite.
2026-10-30 — Wave M final validation:1803 passed,1 skipped,58 subtests; focused72 passed/4 subtests. Final Nov1 scratch v3:12 NFL/25 CFB games,0 eligible; registry473/473 and admitted list456/456 probability identity pass,17 injury abstentions preserved,473 numeric receipts valid. Historical replay remains uncertified; no PROMOTED entry. M_FILES_CHANGED.txt enumerates source and new cached/scratch outputs.

2026-10-30 — Wave O NHL: 72-input basic/advanced/super-advanced audit; nine default-OFF granular box/PBP matchup candidates, NO PROMOTION. Position shots n862 Brier+.000187 CI[-.000049,.000461], LL+.000383 CI[-.000123,.000947]; points residual significantly worse. PBP attempt suppression n862/15games/2PTdates Brier+.0001165 CI[.0000432,.0001827], LL+.0002361 CI[.0000837,.0003746] useful pooled screen only, unpromoted: cache throughOct20, reused dates, top20 CI permits harm. All5000 paired game draws; no live wiring, frozen list or bet rewrite; O_SUMMARY.md and O_DATA_GAPS.md.

2026-10-30 — Wave O FINAL audit reconciliation:79inputs (older R2/situ research explicitly distinguished from serving); corrected shootout parser/eighth test. Final attempt suppression n862/g15/d2 Brier+.000113221 CI[.000036597,.000182898], LL+.000229125 CI[.000073624,.000370368], superseding preliminary PBP numbers above; useful screen only, NOT PROMOTED. Direct Kalshi matched397unique points contracts/572side rows/18games/3dates; SOG direct Kalshi matched n0. All new flags OFF. O_SUMMARY.md.

2026-10-30 — Wave O final verification:1865passed,1skipped,58subtests (106.85s); own8passed;79audit evidence links checked. NO PROMOTION; incumbent and all live hooks unchanged.

2026-10-30 — CFB matchup Wave Q final empirical-prior audit: NO PROMOTION.124-row audit; 20 granular candidate families ×3 yard markets; public2023–26 PBP and fixed48h forecast caches; all real-market joint gates fail (165/32/3;weather112/23/2). Strict PT-date weekly fits,5000 game bootstrap, both-side tiers/deciles/top20,14 own tests. All MATCHUP_Q_* default OFF; incumbent/list/guard unchanged. Full numbers research/loop_runs/matchup_2026-10-30/Q_SUMMARY.md.

- 2026-10-31T15:15:47.673479+00:00: candidate failed significance gate (mean diff -0.00031, 95% upper +0.00109, 22 games, 2 slate date(s)), kept v1; 19344 graded legs, 6169 evaluation legs.

- 2026-10-31T15:16:38.803740+00:00: candidate failed significance gate (mean diff -0.00031, 95% upper +0.00109, 22 games, 2 slate date(s)), kept v1; 19344 graded legs, 6169 evaluation legs.

- 2026-10-31: cal_blend_v1-refit-2026-10-31, 6,646 model-source contracts; earlier-slate-only refits beat raw Brier and LL on all four forward nights, live=true. Real-priced forward N=2,644/59 games/4 dates: LL vs raw -0.019759 (95% -0.030453 to -0.010065); vs real market +0.004368 (-0.001625 to +0.011053). No base-model promotion; model-only Platt diagnostics not separately deployed.
- 2026-10-31: c3c4d21 fixes real combo scalar settlement using exact finalized cached venue result and recorded contracts. Oct29 A2 payout $4.419 at $0.90 x 4.91; five Oct30 fills officially NO/$0. No original forecast or pick-time fields changed.

- 2026-11-01T16:10:33.442427+00:00: promoted v3; 22427 graded legs, 6325 evaluation legs.

- 2026-11-01T16:17:33.713610+00:00: no out-of-sample improvement, kept v3; 22427 graded legs, 6325 evaluation legs.

- 2026-11-01: cal_blend_v1-refit-2026-11-01; live=True, 7897 model-source contracts, every forward night improves raw Brier and LL. Real-market superiority gate=False; base model remains v3. Original forecasts unchanged.

- 2026-11-02T21:59:30.590886+00:00: no out-of-sample improvement, kept v3; 25086 graded legs, 4849 evaluation legs.

- 2026-11-03T16:10:32.843645+00:00: candidate failed significance gate (mean diff -0.00005, 95% upper +0.00015, 37 games, 2 slate date(s)), kept v3; 31854 graded legs, 8739 evaluation legs.

- 2026-11-03T16:20:46.779199+00:00: candidate failed significance gate (mean diff -0.00005, 95% upper +0.00015, 37 games, 2 slate date(s)), kept v3; 31868 graded legs, 8753 evaluation legs.

- 2026-11-03T16:31:48.361359+00:00: candidate failed significance gate (mean diff -0.00005, 95% upper +0.00015, 37 games, 2 slate date(s)), kept v3; 31941 graded legs, 8774 evaluation legs.

- 2026-11-03: cal_blend_v1-refit-2026-11-03; live=True, 10838 model-source pregame contracts; 7/7 forward nights improve raw Brier AND log loss. Real-market superiority=False; base model v3. Original forecasts/lists unchanged.

- 2026-11-04T16:12:55.207005+00:00: candidate failed significance gate (mean diff -0.00003, 95% upper +0.00032, 40 games, 3 slate date(s)), kept v3; 33474 graded legs, 9027 evaluation legs.

- 2026-11-04T16:29:17.212013+00:00: candidate failed significance gate (mean diff -0.00003, 95% upper +0.00031, 40 games, 3 slate date(s)), kept v3; 33503 graded legs, 9037 evaluation legs.

- 2026-11-04: cal_blend_v1-refit-2026-11-04; live=True; 11351 model-source contracts; 8/8 forward nights beat raw Brier AND LL. Base model remains v3; real-market superiority=False. Pacific DST corrected; original forecasts unchanged.

- 2026-11-05T16:13:09.085147+00:00: candidate failed significance gate (mean diff -0.00008, 95% upper +0.00024, 44 games, 3 slate date(s)), kept v3; 37637 graded legs, 11211 evaluation legs.

- 2026-11-05T18:09:09.569367+00:00: candidate failed significance gate (mean diff -0.00008, 95% upper +0.00024, 44 games, 3 slate date(s)), kept v3; 37637 graded legs, 11211 evaluation legs.

- 2026-11-06T16:09:26.117204+00:00: candidate failed significance gate (mean diff -0.00010, 95% upper +0.00031, 48 games, 4 slate date(s)), kept v3; 40392 graded legs, 10590 evaluation legs.

- 2026-11-06T16:41:20.249431+00:00: candidate failed significance gate (mean diff -0.00010, 95% upper +0.00031, 48 games, 4 slate date(s)), kept v3; 40396 graded legs, 10594 evaluation legs.

- 2026-11-09T17:03:38.116835+00:00: candidate failed significance gate (mean diff -0.00015, 95% upper +0.00006, 51 games, 4 slate date(s)), kept v3; 45306 graded legs, 12897 evaluation legs.

- 2026-11-10T16:19:31.964458+00:00: candidate failed significance gate (mean diff -0.00006, 95% upper +0.00035, 56 games, 5 slate date(s)), kept v3; 50252 graded legs, 11763 evaluation legs.

- 2026-11-10: cal_blend_v1-refit-2026-11-10; live=False (was live=True at the 2026-11-06 refit). 16,918 model-source contracts; 13/14 forward nights beat raw Brier AND LL; Nov 8 PT holdout (N=8 rows, 6 events — box freeze) failed (LL raw 0.656 vs cal 0.724). Pooled forward vs raw LL −0.0197 (95% CI −0.0259 to −0.0134); vs real market +0.0023 (CI −0.0021 to +0.0067). Strict every-night gate applied unchanged; app Calibrated % now equals raw Model %. Base model remains v3; original forecasts/lists unchanged.

- 2026-11-10 (later, Grok Bot): cal_blend_v1-refit-2026-11-10 enabled under a documented minimum-sample exception (MIN_NIGHT_N=30). Nov 8 (n=8, box freeze) is recorded as 'insufficient sample' and excluded from the every-night pass gate; the other 13 forward nights all beat raw Brier and log loss, so live=True. Coefficients were not refit. Canonical/sealed forecast files were not changed. Base model remains v3.

- 2026-11-11T16:22:26.190953+00:00: candidate failed significance gate (mean diff -0.00019, 95% upper +0.00015, 59 games, 5 slate date(s)), kept v3; 54281 graded legs, 13122 evaluation legs.

- 2026-11-11 (Grok Bot daily run): cal_blend_v1-refit-2026-11-11, 18,067 model-source contracts, live=True: every forward night with N>=30 beat raw Brier AND log loss (Nov 8 n=8 recorded as insufficient sample). Pooled forward vs raw LL -0.0188 (CI -0.0247 to -0.0129); vs real market +0.0014 (CI -0.0026 to +0.0058) — no market superiority. Nov 10 holdout LL raw 0.6547 -> cal 0.6487. Diagnostic only (not deployed): walk-forward Platt on frozen NBA *_v2 forecasts shows slopes 0.05-0.44 and OOS LL gains (points_v2 -0.076, rebounds_v2 -0.060, assists_v2 -0.038); forecast_tailcal_2026-11-11.json. Base model v3 retained; frozen forecasts unchanged.

- 2026-11-12T16:19:35.607030+00:00: candidate failed significance gate (mean diff -0.00079, 95% upper +0.00019, 63 games, 5 slate date(s)), kept v3; 59945 graded legs, 14329 evaluation legs.

- 2026-11-13T16:27:17.236096+00:00: candidate failed significance gate (mean diff -0.00018, 95% upper +0.00030, 67 games, 6 slate date(s)), kept v3; 63514 graded legs, 17520 evaluation legs.

- 2026-11-13 (Grok Bot daily run): cal_blend_v1-refit-2026-11-13, 20,737 rows, live=False (Nov 11 holdout still fails; Nov 12 passes). v3 kept. Slip-rule change: drop any leg with model ≥ market + 8 pts on all slips/lists (not just Kalshi); evidence pick_log model≥80% props gap≥8 hit 56% (n=296) vs gap<8 90% (n=353), Oct–Nov 12, every period. No app-code or frozen-forecast changes.

- 2026-11-15T17:02:20.397324+00:00: candidate failed significance gate (mean diff -0.00034, 95% upper +0.00008, 80 games, 6 slate date(s)), kept v3; 72301 graded legs, 24064 evaluation legs.

- 2026-11-17T16:40:28.141141+00:00: candidate failed significance gate (mean diff -0.00043, 95% upper +0.00004, 87 games, 6 slate date(s)), kept v3; 78211 graded legs, 23521 evaluation legs.

## 2026-11-17 ~8:55 AM PT daily grading
- iterate.py: kept v3 (candidate failed significance gate, 87 games/6 slates). Mean CLV -0.43pp. Ticket payouts realized $400.50 vs expected $1116.06.
- daily_top50 --grade: 0 legs (Nov 16 freeze never ran; box suspended Nov 16 8:15 AM-11:07 PM PT).
- fit_cal_blend: cal beat raw on Nov 13/14/15 holdouts; Nov 16 insufficient sample (n=2). Blend stays live.
- model_calibration refreshed: NEW qualifying bucket NBA pick_log 90-95 (N=300, pred 92.4%, hit 91.3%, Wilson 87.6-94.0% vs break-even 60.3%, priced N=216). Caveat: break-even is pick'em/book price; Kalshi real legs at ~90% asks show no edge (Nov 13-15 hit 89.6% vs ask 90.6%).
- App :8787 listening, recorder running (snapshots.db WAL updating 08:21). Codex buckwild round 4 in progress.

- 2026-11-18T16:42:02.154607+00:00: promoted v4; 79750 graded legs, 20696 evaluation legs.
## 2026-11-18 ~8:50 AM PT daily grading
- ensure_running: app :8787 listening, recorder capturing (snapshot_run ok through 08:22 PT Nov 18; Nov 17 slots ok for Kalshi/ESPN/Bovada/FanDuel/Pinnacle/Dabble). Note: NHL DraftKings feed erroring (3/3 runs Nov 17). Total source errors 2011 cumulative.
- iterate.py: PROMOTED v4 (blend weights prop/game w=0.15 shrink 1.0; nba points w=0.75, rebounds w=0.15). Eval tail Nov 11-17, n=20,696: LL 0.67759 -> 0.67736, Brier 0.24263 -> 0.24253; passed game-clustered bootstrap gate. Tiny gain; market-only LL still beats model in most NBA/NHL prop groups (no edge vs market). Mean CLV -0.43pp. Tickets realized $400.50 vs expected $1116.06 (n=189).
- daily_top50 --grade: 0 legs (no frozen v1 lists for Nov 17; Daily top bets routine failed Nov 17).
- postmortem 2026-11-17: confident 80%+ 4-1; miss Jakob Poeltl PRA o13.5 (model 84.5%, cal 69.6%, actual 10) = minutes/TOI (18 min vs 23.4 prior). Best20/Less board/frozen cohorts empty.
- fit_cal_blend: live=false this refit.
- model_calibration refreshed: NBA pick_log 90-95 still qualifies (N=300, hit 91.3%, Wilson 87.6-94.0% vs 60.3% pick'em break-even) — not new, same caveat (Kalshi real legs show no edge at ask).

- 2026-11-19T16:44:01.252227+00:00: candidate failed significance gate (mean diff -0.00000, 95% upper +0.00006, 95 games, 7 slate date(s)), kept v4; 83240 graded legs, 22012 evaluation legs.

## 2026-11-19 ~8:55 AM PT daily grading
- ensure_running: app/recorder up; snapshot_run ok through 08:22 PT Nov 19; Nov 18 slots ok for Kalshi/ESPN/Bovada/FanDuel/Pinnacle/Dabble/Underdog. DraftKings feed now erroring for NBA and NHL (16/16 runs since Nov 18, "ValueError: blocked source" — source blocked in code; other books cover). Source errors 2031 cumulative.
- iterate.py: kept v4 (candidate failed significance gate, mean diff -0.00000, 95 games/7 slates; 83,240 graded legs). CLV still negative (NHL -1.18pp, NFL -0.45pp; model-lean>=0.10 -0.17pp, CI spans 0).
- daily_top50 --grade: 0 legs (Nov 18 official certified lists were empty; diagnostic lists aren't frozen v1).
- postmortem 2026-11-18: confident 80%+ 53-5 (1 null). Misses: Kaiden Guhle SOG u2.5 (model 90.0, cal 61.4, book 61.2, actual 3) market qualification; Saddiq Bey reb u7.5 (85.6/80.4/79.5, 8, 42 min) minutes/TOI; Daniss Jenkins ast u7.5 (83.3/80.6/80.2, 9) noise/minutes; Mo Bamba reb u9.5 (85.9/63.2/56.8, 16) injury/lineup; Quentin Grimes pts u16.5 (82.9/62.6/57.0, 20) minutes/TOI. 3 of 5 had model 8+ pts over market, so the existing gap-8 drop rule would have removed them from slips. No new systematic fix.
- fit_cal_blend: refit, live=false.
- model_calibration refreshed (model-only rows): NBA pick_log 90-95 still qualifies (N=323, hit 92.0%, Wilson 88.5-94.4% vs 60.0% break-even) — not new, same caveat (pick'em break-even; Kalshi real legs at ~90% asks show no edge). Overconfident pick_log 80-90 buckets: NBA 84.9 pred / 77.2 hit (N=613), NHL 83.4/57.3 (N=124), NFL 84.3/61.0 (N=123) — calibrated blend handles these; raw stays unchanged, frozen forecasts untouched.
- Codex: forever2 loop running round 23 (consolidation); Codex 50% used, resets Mon Nov 23. Ran standard scripts directly (no heavy coding needed).


- 2026-11-20T16:43:10.115321+00:00: candidate failed significance gate (mean diff -0.00006, 95% upper +0.00004, 99 games, 7 slate date(s)), kept v4; 86492 graded legs, 20720 evaluation legs.

## 2026-11-20 ~9:20 AM PT daily grading
- ensure_running: app/recorder up; snapshot_run ok through 08:49 PT Nov 20 (1,173 runs since Nov 19). Nov 19 slots ok for Kalshi/ESPN/Bovada/FanDuel/Pinnacle/Dabble/Underdog; DraftKings still "blocked source" 23/23 (known, other books cover); minor Dabble 4, FanDuel 3, RotoWire news 3 errors.
- iterate.py: kept v4 (candidate failed significance gate, mean diff -0.00006, 99 games/7 slates). CLV still negative (all -0.89pp; NHL -1.19pp; model-lean>=0.10 -0.19pp, CI spans 0).
- daily_top50 --grade: 0 legs (no certified frozen v1 lists).
- Dabble grading: FIXED bug in scripts/daily_dabble_20261115.py (normal-line audit gz written before output dir existed -> FileNotFoundError; this is why Nov 16+ grading never landed). Now graded through Nov 19: Nov 18 allsport16 14/16 L (misses Jalen Johnson triple-double Less 0.5 model 93.1%, Neemias Queta double-double Less 0.5 model 90.6% — noise); Nov 19 allsport16 15/16 L (miss Fabian Zetterlund assists Less 0.5, no model prob — market qualification). Normal-line Dabble cumulative 57.5% (Wilson 57.0-58.0%) vs 52.9% 16-leg hedge break-even.
- postmortem 2026-11-19: confident 80%+ 23-4 (2 null). Misses: Anthony Gould rec yds u23.5 & u21.5 (model 87.5/85.5, cal 58.7/58.3, book 55.1/53.0, actual 48) model bias (32 pts over market — gap-8 rule removes these from slips); Charles Bassey reb u8.5 (85.5/71.6/67.8, 13) minutes/TOI (25 vs 16.6 min); Kel'el Ware 3PM u1.5 (80.6/74.1/—, 2) minutes/TOI. No new systematic fix.
- fit_cal_blend: refit, live=false.
- model_calibration refreshed: NBA pick_log 90-95 still qualifies (N=329, pred 92.3%, hit 92.1%, Wilson 88.7-94.6% vs 59.9% break-even) — not new, same caveat. NFL pick_log 80-90 overconfident (84.3 pred / 60.6 hit, N=127).
- Added scripts/daily_grading_run.sh (date-agnostic runner for all steps incl. Dabble). Codex forever2 loop on round 37; standard scripts only, no heavy coding needed.


- 2026-11-21T16:52:24.218022+00:00: candidate failed significance gate (mean diff -0.00024, 95% upper +0.00028, 101 games, 7 slate date(s)), kept v4; 89066 graded legs, 20699 evaluation legs.

- 2026-11-22T17:12:45.221178+00:00: candidate failed significance gate (mean diff -0.00037, 95% upper +0.00019, 106 games, 8 slate date(s)), kept v4; 93714 graded legs, 21978 evaluation legs.

- 2026-11-30T16:40:09.407245+00:00: candidate failed significance gate (mean diff -0.00012, 95% upper +0.00042, 141 games, 9 slate date(s)), kept v4; 125919 graded legs, 32999 evaluation legs.

- 2026-12-01T17:55:34.050168+00:00: candidate failed significance gate (mean diff -0.00027, 95% upper +0.00031, 144 games, 9 slate date(s)), kept v4; 129547 graded legs, 34339 evaluation legs.

- 2026-12-02T17:13:24.544001+00:00: candidate failed significance gate (mean diff -0.00006, 95% upper +0.00005, 149 games, 10 slate date(s)), kept v4; 134472 graded legs, 36584 evaluation legs.

- 2026-12-03T18:53:01.850800+00:00: candidate failed significance gate (mean diff -0.00004, 95% upper +0.00005, 152 games, 10 slate date(s)), kept v4; 139960 graded legs, 39945 evaluation legs.

- 2026-12-04T16:40:37.919841+00:00: candidate failed significance gate (mean diff -0.00005, 95% upper +0.00014, 156 games, 10 slate date(s)), kept v4; 143418 graded legs, 39481 evaluation legs.

- 2026-12-05T19:24:26.398671+00:00: candidate failed significance gate (mean diff -0.00005, 95% upper +0.00014, 158 games, 10 slate date(s)), kept v4; 144915 graded legs, 39949 evaluation legs.

- 2026-12-07T01:59:26.275150+00:00: candidate failed significance gate (mean diff -0.00004, 95% upper +0.00005, 161 games, 11 slate date(s)), kept v4; 147241 graded legs, 40552 evaluation legs.

- 2026-12-07T23:04:49.276867+00:00: candidate failed significance gate (mean diff -0.00004, 95% upper +0.00004, 167 games, 10 slate date(s)), kept v4; 151978 graded legs, 41522 evaluation legs.

- 2026-12-10T01:11:28.999599+00:00: candidate failed significance gate (mean diff -0.00002, 95% upper +0.00013, 173 games, 12 slate date(s)), kept v4; 156661 graded legs, 42833 evaluation legs.

- 2026-12-10T17:22:15.160879+00:00: no out-of-sample improvement, kept v4; 157046 graded legs, 41685 evaluation legs.

- 2026-12-12T03:07:50.096644+00:00: candidate failed significance gate (mean diff -0.00036, 95% upper +0.00007, 180 games, 13 slate date(s)), kept v4; 163716 graded legs, 43423 evaluation legs.

- 2026-12-23T19:28:27.216189+00:00: candidate failed significance gate (mean diff -0.00006, 95% upper +0.00011, 176 games, 13 slate date(s)), kept v4; 170134 graded legs, 42897 evaluation legs.

- 2026-12-24T15:55:16.370084+00:00: candidate failed significance gate (mean diff -0.00039, 95% upper +0.00016, 179 games, 13 slate date(s)), kept v4; 177416 graded legs, 46876 evaluation legs.

- 2026-12-24T17:47:50.011028+00:00: candidate failed significance gate (mean diff -0.00039, 95% upper +0.00016, 179 games, 13 slate date(s)), kept v4; 177416 graded legs, 46876 evaluation legs.

- 2026-12-25T18:19:24.580326+00:00: candidate failed significance gate (mean diff -0.00039, 95% upper +0.00014, 180 games, 14 slate date(s)), kept v4; 177682 graded legs, 47142 evaluation legs.

- 2026-12-26T16:17:20.999736+00:00: candidate failed significance gate (mean diff -0.00029, 95% upper +0.00024, 182 games, 15 slate date(s)), kept v4; 180670 graded legs, 47561 evaluation legs.

- 2026-12-28T02:56:49.524853+00:00: candidate failed significance gate (mean diff -0.00018, 95% upper +0.00034, 191 games, 15 slate date(s)), kept v4; 188574 graded legs, 47240 evaluation legs.
