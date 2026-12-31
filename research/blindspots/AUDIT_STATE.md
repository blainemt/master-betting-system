# Blindspots audit state (cursor)

- last_quality_pass_id: QA-2026-12-30-1354
- last_quality_pass_started_pt: 2026-12-30 1:54 PM PT
- last_commit_covered: 629565fdf (2026-12-30 1:48 PM PT)
- open: gate min(builder,gate)>=ask+fee NOT built, 186 sub-ask leg slots on 19 D30 tickets ($49.97), GB214/TRUEMAX 15-19 sub-ask (-> Bugs/Bet Placer); no fill/fair reject floor, TRUEMAX f2f 0.48, GB214 0.70 (-> Bet Placer); GB-214 multi-leg-per-game vs Dec 29 single-game wipeout (-> SL); GB-209 leak test not started (MR); exec audit lacks MAX/GB214/TRUEMAX; :8787 3rd restart ~1:20 PM; disk 96% (Backup Bot urgent run).
- prev: QA-2026-12-30-0757 (737d25605)
- prev: QA-2026-12-28-0759 (e701c3c25)
- prev: QA-2026-12-27-1350 (803867e53)
- pass_94: 2026-12-09 04:25 AM PT; last_commit_covered: f4e67a8ca (04:15 AM PT); finding: IDEA-295 duplicate Strategy Lab arms (Exp 225/226) + exp179 KeyError; open: NMAX 70, pp3/pp4 floor log-only.
- pass_95: 2026-12-09 05:30 AM PT; last_commit_covered: 4172d4647 (05:20 AM PT); finding: pp3/pp4 desc-ask assembly default (10x 27 vs 13 legs on Dec 8 pool); pass-94 claim lock + Exp 225 log entry still open.

- pass_96: 2026-12-09 06:30 AM PT; last_commit_covered: f9d288eb5 (06:22 AM PT); BUG-016 re-check PASS; BUG-017 patch unapplied (Bet Placer); pass-94 items open.

- pass_97: 2026-12-09 07:26 AM PT; last_commit_covered: f5e9a94e9 (07:24 AM PT); finding: Exp 231 Veto A = GATE3 gap bucket (Strategy Lab); open: BUG-017 unapplied, exp-number lock, Exp 225 log.

- pass_98: 2026-12-09 08:23 AM PT; last_commit_covered: bea092681 (08:10 AM PT); finding: scalar=fair-price not void (BUG-018 follow-up, Bugs); open: BUG-017, exp-number lock.

- pass_99: 2026-12-09 09:20 AM PT; last_commit_covered: 938c662b7 (09:14 AM PT); BUG-019 PASS; BUG-020 mechanism PASS, adoption pending; open: BUG-017.

- pass_100: 2026-12-09 10:27 AM PT; last_commit_covered: 4db838395 (10:22 AM PT); BUG-020 adoption PASS; Exp 240 PASS is hit-mid only (e<0), forward KILL-MONEY rule ok; open: BUG-017, m fork.

- pass_101: 2026-12-09 11:25 AM PT; last_commit_covered: e19d841ce (~11:2x AM PT); Issues Bot 284 Dabble voids re-check PASS (no alias/wrong-event misses, none in real slips); open: BUG-017, m fork.

- pass QA-2026-12-09-1153: 2026-12-09 11:53 AM PT; last_commit_covered: 0c2fd9ce1 (11:52 AM PT); finding: Dabble 1-per-team-stat cap forces assists-More legs on 3-game slate (cap=2 joint 4.75x); open: BUG-017, m fork, :8787 down, dup stall_watchdog.

- pass_102: 2026-12-09 12:21 PM PT; last_commit_covered: 070c4d7fd (12:20 PM PT); BUG-017 applied 034f3e237, re-check PASS; bankroll 9.91 after deposit; provenance override d85081b63 noted; open: verify first Dec 9 pp3/pp4 receipt sort_order/n_legs, m fork reconciled by SL (4,605).

- pass_103: 2026-12-09 1:26 PM PT; last_commit_covered: 5f5d936e5 (1:26 PM PT); finding: side-case sweep (9 Nov 29 receipts; same_game_model drops them) + Risk same-game D input missing since Dec 1 (Bugs, Risk); open: check whether Risk sizing cites stale D; first Dec 9 pp3/pp4 receipt sort_order.
- pass QA-2026-12-09-1353: 2026-12-09 1:53 PM PT; last_commit_covered: a59d3a5ad (1:51 PM PT); finding: alt_line_coeffs rounds 151-159 still unpriced, NCAAB forward factor scoring not started (Codex Manager); :8787 back (200); open: dup stall_watchdog, Slate Planner grid vs sizing rule, Exp 262 shadow look.

- pass_104: 2026-12-09 2:21 PM PT; last_commit_covered: 44c5ede82 (2:08 PM PT); stale D not in sizing path (low); no Dec 9 Kalshi wave yet; open: first Dec 9 pp3/pp4 receipt sort_order/n_legs, Bugs side normalisation, Risk D rebuild.

- pass_105: 2026-12-09 3:19 PM PT; last_commit_covered: 773bdfc1c (3:15 PM PT); DEC09A (order 01a25ce6) reviewed: BUG-017 receipt PASS; finding: MINPOSTED override unlogged + placer stamp dec08 + preflight 0/7 (Bugs, Bet Placer, R&G, SL); open: Bugs side normalisation, Risk D rebuild.
- pass QA-2026-12-09-1549: 2026-12-09 3:49 PM PT; last_commit_covered: 67235a0ea (3:40 PM PT); finding: DEC09A edge is all 90c+ uncalibrated CBB spread NO, model_floor unset (SL/Bet Placer); disk 3.7 GB (Backup Bot); alt_line_coeffs redirect acted on (re-check round 160+); open: dup stall_watchdog, BUG-021 independent re-run, grade DEC09A legs vs ask.

- pass_106: 2026-12-09 4:27 PM PT; last_commit_covered: 0c6a8cd48 (4:26 PM PT); finding: CBB isotonic bin edge = within-bin adverse selection (MR, SL, Bet Placer); open: grade DEC09A vs ask, BUG-021 re-run, dup stall_watchdog, disk 3.4 GB.

- pass_107: 2026-12-09 5:19 PM PT; last_commit_covered: 2048cc476 (5:03 PM PT); no material finding; DEC09A unsettled (MARQ50/XAV49 NO bids down in-game); open: grade DEC09A vs ask, BUG-021 re-run, dup stall_watchdog.
- pass QA-2026-12-09-1752: 2026-12-09 5:52 PM PT; last_commit_covered: d3e3a2009 (5:42 PM PT); finding: Dec 8 realized CBB overs 47 legs hit .66 vs ask .85 (exclude confirmed), spread NO >=.90 beat ask (+2.5c, n24), so QA-1549's ASK_CEIL 0.90 is retracted pending a banded test; E4 should split by market type x side; disk 3.4 GB; open: alt_line_coeffs 160+, BUG-021 re-run, grade DEC09A, dup stall_watchdog.

- pass_108: 2026-12-09 6:22 PM PT; last_commit_covered: 5ceeea8a1 (6:13 PM PT); BUG-024 re-check PASS; DEC09A effectively lost (MARQ50 NO missed); open: full DEC09A vs-ask grade, BUG-021 re-run, dup stall_watchdog, disk 3.3 GB.

- pass_109: 2026-12-09 7:19 PM PT; last_commit_covered: be72a0860 (7:16 PM PT); R&G DEC09A settlement re-check PASS (MARQ50 miss, final 51); open: full vs-ask leg grade, BUG-021 re-run, dup stall_watchdog.
- pass QA-2026-12-09-1951: 2026-12-09 7:51 PM PT; last_commit_covered: 102711510 (7:49 PM PT); finding: Codex usage limit until Dec 15 9:53 PM, undocumented; forever2 empty rounds ~5/min (~0.29 GB/day) with disk at 2.7 GB; MARQ50 book also above ask; open: banded spread-NO test (no-Codex), alt_line preregs blocked, dup stall_watchdog.

- pass_110: 2026-12-09 8:24 PM PT; last_commit_covered: f7a8ed4b6 (8:23 PM PT); Exp 277 control (-3.01c, CI excl 0) corroborates pass-106; DEC09A 6/7 final (5 hit, MARQ50 miss), BYU21 pending; open: BUG-021 re-run, dup stall_watchdog.
- pass QA-2026-12-09-2146: 2026-12-09 9:46 PM PT; last_commit_covered: 49f9766d2 (9:46 PM PT); finding: freeze_calibration_v2 fits w on ~20h-stale health_tracker asks (MR); AMENDMENT timestamp wrong; disk 20 GB; open: forever2 churn (Issues), dup stall_watchdog, check round 002 ask-band split.
- pass QA-2026-12-09-2346: 2026-12-09 11:46 PM PT; last_commit_covered: a2be93918 (11:29 PM PT); round 002: model p worse than ask on Brier at .90-.95 (skip model_p>ask legs there); SL 182 m-cells in 3h (low); :8787 5s/000 intermittent (Issues); forever2 ~5/min churn; open: CBB spread-NO band split, dup stall_watchdog.
- pass QA-2026-12-10-0151: 2026-12-10 1:51 AM PT; last_commit_covered: 4c9680355 (1:28 AM PT); finding: round 003 held-out bootstraps by game while effect is date-level (MR/Grok rounds); timestamp nit repeat; scout 280/281 id drift; :8787 intermittent; dup stall_watchdog.

- pass_116: 2026-12-10 2:20 AM PT; last_commit_covered: 24f2c5da5 (2:07 AM PT); BUG-021 re-check PASS (dec09 pp3 guarded, 2 tests pass; dec08 copies unguarded); no material finding; open: round 003 date-block gate, first dec10 receipt check.


- pass_117: 2026-12-10 3:26 AM PT; last_commit_covered: 4bd49406d (3:26 AM PT); BUG-029 re-check PASS (4 tests; other date literals gated on SLATE==2026-12-08); no material finding; open: round 003 date-block gate, first dec10 receipt check.
- pass QA-2026-12-10-0350: 2026-12-10 3:50 AM PT; last_commit_covered: 7d33170e6 (3:27 AM PT); finding: MR-52 Jan-Mar CBB fav p>=.75 overconfident -5.8pp unused (MR/SL); round 003 amendment still missing; :8787 slow; forever2 churn ~4.6/min.

- pass_118: 2026-12-10 4:25 AM PT; last_commit_covered: 01f4f7d99 (4:05 AM PT); DEC09A strikes verified live (suffix-0.5, cbbpool parses subtitle, OK); expiration_value not team-relative; no material finding; open: round 003 date-block gate, first dec10 receipt check.


- pass_119: 2026-12-10 5:19 AM PT; last_commit_covered: d3cee2de1 (5:05 AM PT); finding (low): NHL predictions day-ahead, goalie .900 default, training_cutoff 2026-10-19, model_incumbent degenerate; open: round 003 date-block gate, first dec10 receipt check.
- pass QA-2026-12-10-0551: 2026-12-10 5:51 AM PT; last_commit_covered: fc1e8795b (5:28 AM PT); finding: scout 288 1.6x combo markup has 13.7% tickets <1x (side_ask timing unknown); r004 acted on QA-0151 but wrongly says no codex exec running; disk 4.7 GB.

- pass_120: 2026-12-10 6:35 AM PT; last_commit_covered: fb87f5cf7 (6:13 AM PT); finding (low): forward tracker 0.95+ REAL neg = CBB overs + Dec 7 (date-level n=7; R&G); CBB spread NO .90-.975 -1.6c date CI incl 0; open: BUG-030 re-check, first dec10 receipt check.

- pass_121: 2026-12-10 7:30 AM PT; last_commit_covered: 48565852d (~7:0x AM PT); scout 291 re-check: same-game pair-share markup coef holds under date-cluster boot [0.16, 2.76] (7 dates), pure-cost claim conditional on #237 vs pass 79; no material finding.

- pass QA-2026-12-10-0747: 2026-12-10 7:47 AM PT; last_commit_covered: 91b54c230 (7:41 AM PT); findings: scout 290 lead-markup likely side_ask drift artifact (14% tip match, t -1.7); scout 292 NHL ENG not scored vs ask; R&G NCAAB total YES REAL survives date-cluster [-9.5,-0.6]; open: DEC09A floor_tier/model_floor unset (Bet Placer), BUG-030 apply, dup stall_watchdog, :8787 slow.


- pass_122: 2026-12-10 8:30 AM PT; last_commit_covered: 7857232e4 (8:16 AM PT); autopsy tracker-set growth = late Dec 8 results (no retro logging); MR-53 prereg timestamp nit; no material finding.

- pass_123: 2026-12-10 9:35 AM PT; last_commit_covered: a12e013d3 (9:26 AM PT); finding (low): NCAAB altitude OVER lead reproduces (+0.070, placebo p .0003) but its Kalshi gate claims no prices; forward tracker has 17 alt games/174 legs, both tails beat ask; open: first dec10 receipt check.
- pass QA-2026-12-10-0953: 2026-12-10 9:53 AM PT; last_commit_covered: 30983a1e0 (9:47 AM PT); finding: dec10_hp CBB legs (CAL8, UST, RICE) have no certified edge (V3 w ml 0.0, spread 0.01) and screen ignores fee (2/3 net negative raw) (Bet Placer/SL); r005 timestamp nit #4; open: dup stall_watchdog, :8787 slow, first dec10 receipt check.

- pass_124: 2026-12-10 10:30 AM PT; last_commit_covered: 21626d049 (10:02 AM PT); finding (low): outcome-free test of r005: Kalshi CBB total rungs ask-bookfair YES +0.7c / NO +2.0c (each side ~1-2c, sign split depends on residual mean); overs shortfall mostly outcome; open: first dec10 receipt check.

- pass_125: 2026-12-10 11:25 AM PT; last_commit_covered: 029c182e4 (10:56 AM PT); no material finding; disk 5.2 GB (recurring dip, Backup/Issues); open: first dec10 Kalshi receipt check.
- pass QA-2026-12-10-1150: 2026-12-10 11:50 AM PT; last_commit_covered: 005e75b7d (11:34 AM PT); finding: Dabble Dec 10 slip all-shield est 0.22x all-hit (EV -99.97%), ranks on p_est only, 5 NBA threes More 0.5 legs (2/7, z -2.02) (Dabble Picks); QA-0953 dec10_hp fix pending (Bet Placer); open: dup stall_watchdog, :8787 6 s.

- pass_126: 2026-12-10 12:30 PM PT; last_commit_covered: 3fbb8ad48 (12:21 PM PT); altcoef_fwd_dec9 scorer leakage check PASS; provenance 0-allowed 8/8 waves (known override); no material finding; open: first dec10 receipt check, altcoef A2/A3 look ~Dec 12-14.

- pass_127: 2026-12-10 1:25 PM PT; last_commit_covered: 69c352557 (1:00 PM PT); Dabble 1256 still 0.221x all-hit after QA-1150 (held, $0); MR-54 DROP; no material finding.

- pass QA-2026-12-10-1346: 2026-12-10 1:47 PM PT; last_commit_covered: eda039c83 (1:32 PM PT); finding: Dabble EV-ranked 1240 still -97.9% EV, 16-leg format compounds vig (Dabble); dec10_hp fee/cert fix still pending before 2:45 PM NBA run (Bet Placer); disk 2.7 GB + 22 Kalshi low-disk skips (Backup Bot); r006 null verified.
- pass_128: 2026-12-10 2:25 PM PT; last_commit_covered: 0adf44ef4 (2:18 PM PT); dec10_hp fee screen + V3 cert re-check PASS (12 tests); _V3_PATH date literal noted; no material finding; open: first dec10 receipt check.

- pass_129: 2026-12-10 3:30 PM PT; last_commit_covered: d9aa42eab (3:24 PM PT); DEC10B (01a26233) receipt OK, fee screen PASS on all 15 legs; NBA raw-edge band not adverse (n234, +3.1c, 6 dates, low); open: DEC10B grade vs ask.

- pass QA-2026-12-10-1550: 2026-12-10 3:50 PM PT; last_commit_covered: fc626811e (3:32 PM PT); finding: DEC10B/DEC09A model_floor null on all legs (MODEL_FLOOR env unset; Bet Placer/Bugs); Dabble 1530 held at 0.221x with no no-slip record (repeat); BUG-031 PASS; open: dup stall_watchdog, :8787 4.8 s, DEC10B grade vs raw p and ask.
- pass_130: 2026-12-10 4:25 PM PT; last_commit_covered: a18af2f0d (4:16 PM PT); finding: GB ladder repeat orders (GB250 4 fills, GB500 3, GB1000 2; $4.77 over $1/ticket, on EV<1 tickets; receipts first order only) -> Bugs/Risk/Bet Placer; open: Bugs re-check.

- pass QA-2026-12-10-1746: 2026-12-10 5:46 PM PT; last_commit_covered: e3725a172 (5:32 PM PT); finding: BUG-034 floor helper not wired into pp3/pp4/GB place.py, patches unapplied before Dec 11 (Bet Placer); Dabble Dec 10 no slip and no NO-SLIP record (repeat); open: dup stall_watchdog, :8787 5.3 s.
- pass QA-2026-12-10-1952: 2026-12-10 7:52 PM PT; last_commit_covered: 14e7fc6be (7:50 PM PT); findings: :8787 app DOWN since ~6:01 PM (no listener, no app.py; pregame freezes missing; Issues/Bugs sqlite3.Row tick-error); scout loss analysis omits Tre Jones 7th miss and calls Simons variance (raw p, no p_cal); 3PT 1+ YES 217/258 vs ask .798 not adverse; open: BUG-034 unwired, Dabble STATUS stale, dup stall_watchdog.

- pass_135: 2026-12-10 9:25 PM PT; last_commit_covered: 2fd84f0cf (9:26 PM PT); finding (moderate): off/on-game YES drop rule real-Kalshi support = 14 legs in 0.80-0.88 band, flagged legs beat ask in >=0.88 band (MR/SL); McDavid hit verified via NHL API; open: GB100, BUG-034, :8787.

- pass QA-2026-12-10-2156: 2026-12-10 9:56 PM PT; last_commit_covered: f6e131ac1 (9:56 PM PT); findings: H23 model_p>=ask gate wrong sign (p<ask +1.1pp vs p>=ask -0.7pp, n 3359; r008 EDGE -2.6pp) (Market Scout/SL/Bet Placer); NO integer-threshold point mass 5/9 misses (MR); open: :8787 down ~4h, BUG-034 unwired, dup stall_watchdog, disk 13 GB.

- pass_136: 2026-12-10 10:20 PM PT; last_commit_covered: 5467a2ce0 (10:19 PM PT); GB final neg-edge test closed (284 legs .919 vs ask .899; model_p<ask .917 vs .909, not adverse); GB250 1 unfinalized leg; no material finding.


- pass_137: 2026-12-10 11:26 PM PT; last_commit_covered: e9e54aa9d (11:26 PM PT); live-game ladder adapter checked: v1 loses to ask (TOTAL), SPREAD tie; B_all look-ahead already flagged by author; no material finding.

- pass QA-2026-12-10-2352: 2026-12-10 11:52 PM PT; last_commit_covered: a89dbd636 (11:27 PM PT); low findings: scout 321-323 newcomer over lean is conf games 7+ only, close-relative not ask; rebuild_freezes serial-block timing test; open: :8787 down ~6h, H23 response, BUG-034, dup stall_watchdog.

- pass_138: 2026-12-11 12:25 AM PT; last_commit_covered: 1722e1222 (12:24 AM PT); NCAAB fatigue fit checked (no leakage, null); no material finding.


- pass_139: 2026-12-11 1:19 AM PT; last_commit_covered: e2fedab5e (1:08 AM PT); finding (moderate): nightly NBA-beats-ask edge is stale-quote rows (<=3h -0.0005 CI crosses 0; >3h -0.0058; 494/1013 stale on Dec 10) (MR/Codex Mgr; Data Guardian capture gap).

- pass QA-2026-12-11-0152: 2026-12-11 1:52 AM PT; last_commit_covered: 445e06035 (1:52 AM PT); closed: point-mass (MR-55 DROP), rebuild_freezes (BUG-037 confirmed); finding (moderate): MR-55 3PT NO X=3,4 overrated +0.9-2.2pp all 3 seasons, PTS mean -0.48 high 2026-27 (MR); open: :8787 down ~8h, BUG-037 apply, BUG-034, dup stall_watchdog.

- pass QA-2026-12-11-0351: 2026-12-11 3:51 AM PT; last_commit_covered: 9e8c65b03 (3:31 AM PT); finding (moderate): live_gauss_ncaab_v1 has no team-strength term (home offset +7.6 pts; first-half home ML +6.1pp overrated; late totals -4 to -6pp) (Live-Game/Codex Mgr); scout 332 low (leg-count confound); open: :8787 down ~10h, BUG-034, dup stall_watchdog, disk 14 GB.


- pass QA-2026-12-11-0547: 2026-12-11 5:47 AM PT; last_commit_covered: 6b91d3eb5 (5:35 AM PT); no material finding; low: run_cycle.sh unversioned/rebuilt; open: live_gauss team-strength response, :8787 down ~12h, BUG-034, dup stall_watchdog, disk 13 GB.


- pass QA-2026-12-11-0755: 2026-12-11 7:55 AM PT; last_commit_covered: 56d4852c1 (7:55 AM PT); R&G Dec 10 joint math verified (8 of 13 model-scored Dec 8-10 tickets model joint < ask joint; place_combo ticket gate exists but unwired); finding (low): lists pipeline 0 picks since <=Dec 1, props50 Dec 10 "no scheduled events" (Bugs); open: live_gauss team-strength, :8787 down ~14h, BUG-034, dup stall_watchdog, disk 13 GB.

- pass QA-2026-12-11-1354: 2026-12-11 1:54 PM PT; last_commit_covered: 8e454853f (1:54 PM PT); finding (moderate): Dec 11 wave fill-EV $10.48 on $18.78 (-44%) by own p_best, 14/21 model-scored legs pre<ask, model_floor/p_cal 0/876, gate logged-only (Grok Bot); closed: BUG-039 PASS (registry expired Nov 7), :8787 back 200; open: no certified registry 34 days, BUG-034, dup stall_watchdog, disk 11 GB.

- pass QA-2026-12-11-2149: 2026-12-11 9:49 PM PT; last_commit_covered: fddb256ac (9:35 PM PT); nothing new and material (passes 148-150, Coaching and CoS covered the window); verified the Dec 11 $18.78 all-in; open: Strategy Lab has no post-settlement cycle, BUG-040/R-43 unexercised, 3PT NO decision (CoS), Dabble recheck (Coaching), BUG-028, disk 12 GB.

- pass QA-2026-12-12-1351: 2026-12-12 1:51 PM PT; last_commit_covered: 122d19b1c (1:50 PM PT); finding (high): Dec 12 wave placed 2 tickets with cal quote_ev 0.96/0.91 (gate logged-only), 29/51 and 31/57 legs p_best<ask (EV drag x0.74/x0.71), model_floor 0/108, leg provenance never rerun (Grok Bot); :8787 down; ~16h silence across specialist bots (Issues); disk 9.1 GB (Backup Bot).

- pass QA-2026-12-15-1949: 2026-12-15 7:49 PM PT; FAILED (root disk 100% full, git writes failed); nothing covered.
- pass QA-2026-12-15-2151: 2026-12-15 9:51 PM PT; last_commit_covered: 33abe33e7 (9:50 PM PT); post-restore pass; finding (moderate): snapshots.db 51.9 GB -> 27.6 GB, master.db -0.83 GB after the restore, lost date range unquantified (Data Guardian); open: forever2/lanes/recorder/stall_watchdog/:8787 not running (already flagged by CM), SL/MR/Dabble idle since Dec 11, Dec 14-15 fills untracked.

- pass_154: 2026-12-15 11:35 PM PT; last_commit_covered: ac53cfded; findings: live tracker books cash-outs as losses (high, Bugs); Dec 15 cash-outs all settled YES, $74.03 forgone, seller unknown (R&B/R&G).

- pass QA-2026-12-15-2349: 2026-12-15 11:49 PM PT; last_commit_covered: 84b1e087e (11:30 PM PT); findings: SBR capture empty oddsTables regionCode ca, exp270/280 0 games Dec 14-16 (Bugs); recorder + kalshi_refresh down 3h20m post-restore, DBs unwritten since 20:30 (Issues, escalated); open: snapshots.db -24 GB range (Data Guardian), :8787/forever2/lanes/stall_watchdog down.

- pass_155: 2026-12-16 12:30 AM PT; last_commit_covered: 5e4e3957e; no material finding; BUG-047 patch pending (tracker still shows losses); r021 markup slope survives tick-floor exclusion; low: settlement won-flag convention drift on closed tickets.

- pass_156: 2026-12-16 1:30 AM PT; last_commit_covered: 075e06265; finding (moderate): 2-game NHL all-NO stack edge priced off-support (MR/SL); BUG-047 still unapplied.
- pass QA-2026-12-16-0153: 2026-12-16 1:53 AM PT; last_commit_covered: 6183bd2f7 (1:32 AM PT); findings: high-p bands leak + safe-stack joint 4/154 vs 8.71 (SL/Bet Placer, same-game joint pricing); SBR 0-game + exp217 gap8 FileNotFound 2nd cycle, no bug entry (Bugs); recorder/kalshi_refresh down 5h23m, DBs unwritten since 20:30, no Issues entry (Issues, escalated 2nd pass); open: snapshots.db -24 GB range (Data Guardian), :8787/forever2/lanes/stall_watchdog down.
- pass QA-2026-12-16-0346: 2026-12-16 3:46 AM PT; last_commit_covered: c51427011 (3:30 AM PT); SBR region is California (Bugs), no fix owner; gap8 accept_fill filter; snapshots.db restored copy ends Nov 27; recorder down 7h16m, 3rd pass, no Issues entry; /workspace 80%.
- pass QA-2026-12-16-0550: 2026-12-16 5:50 AM PT; last_commit_covered: 87b2f98eb (5:30 AM PT); finding (high): /workspace 20 GB free, -5 GB/2h, grok round CSV outputs 0.15-0.58 GB/round (Backup Bot + grok-rounds owner); recorder down 9h20m, 4th pass, no Issues entry (Issues); SL third idle cycle (coach owns).

- pass QA-2026-12-16-0753: 2026-12-16 7:53 AM PT; last_commit_covered: 3794dc872 (7:52 AM PT); findings: /workspace 6.7 GB free, 18 GB sand-host box-store-snap of master.db at 07:50 + 3.7 GB git pack (Backup Bot); iterate crash "database disk image is malformed" on snapshots.db, unrouted, recorder writing WAL (Data Guardian + Issues); Dabble grader unknown market 'shots' (Bugs); open: forever2/lanes/stall_watchdog absent, MR idle, untracked leg pricing.


- pass QA-2026-12-16-0948: 2026-12-16 9:48 AM PT; last_commit_covered: e9ab290f2 (9:41 AM PT); closed: BUG-050 shots PASS; findings: snapshots.db WAL 694 MB, no checkpoint since Dec 15 20:31 (Data Guardian/Bugs); box-store-snap recurs, 19 GB free leaves ~1 GB at peak (Backup Bot); open: CoS-033 malformed, CoS-035, stall_watchdog/forever2 absent.

- pass QA-2026-12-16-1148: 2026-12-16 11:48 AM PT; last_commit_covered: dfc42503c (11:26 AM PT); findings: Dabble Less legs -4.5pp (n=186), Dec 16 slip 14/16 Less (Dabble/MR); snapshots.db WAL 2.10 GB ~700 MB/h no checkpoint 2nd pass (Data Guardian/Issues); :8787 unresponsive 25s, 5.25 GB RSS (Issues); open: forever2/lanes/stall_watchdog absent, SL/MR/Ideas idle.
- pass QA-2026-12-16-1348: 2026-12-16 1:48 PM PT; last_commit_covered: aeab6a6e8 (1:26 PM PT); findings: disk trough 3.2 GB at 13:48 in box-store-snap cycle (now copies snapshots WAL + shadow_quotes.db), CoS-036 resolved prematurely (Backup Bot); snapshots WAL 3.24 GB 3rd pass (Data Guardian/Issues); closed: QA-1148 Dabble Less (p_est gap -2.1pp, accepted), :8787 200 in 4.5s; open: forever2/lanes/stall_watchdog absent.
- pass QA-2026-12-16-1551: 2026-12-16 3:51 PM PT; last_commit_covered: cc4aad0db (3:51 PM PT); findings (high): NO3PT500/NO3PT1000 placed+topped up at own p_cal EV 0.016/0.006, 55/56 & 65/66 legs p_cal<ask, ~$12 after pass-170 flag (Bet Placer/SL/Risk); Pre-Flight PASSes below-ask legs (Bugs); snapshots WAL 5.28 GB 4th pass; open: forever2/lanes/stall_watchdog absent, BUG-052/053 re-check.

- QA-2026-12-17-0757: 2026-12-17 7:57 AM PT; last_commit_covered: 6e280c128; findings: model-over-ask gate anti-predictive on 3,856 placed legs (CBB -6.2pp); no fill/fair floor in live placer (Dec 16 -67.46); P&L -52.38 vs -67.46 mismatch; 4 untracked fills; snapshots WAL 9.90 GB.

- pass_172: 2026-12-17 9:23 AM PT; last_commit_covered: 871ff820a; finding (high): NCAAB paper-model legs on 60 real tickets, 55 over the 2-leg cap, raw p +5.2pp/+10.1pp overconfident vs live results, Dec 16 FAILED calibrator used as p_cal (Bugs/MR/Bet Placer); f_tempo leak not in served CBB path.

- pass QA-2026-12-23-0750: 2026-12-23 7:50 AM PT; last_commit_covered: a7017658c (7:51 AM PT); findings (high): Dec 22 ad-hoc scripts bypassed Bet Placer schema (0% model_p/model_floor on 16+ tickets, $20.99; 4+1 untracked fills; 24 banned NCAAB legs on 3 tickets, $7.38, 0/3 won; CoS-039/041 unpatched -> Bugs/Bet Placer); FBQ-296 EDGE/PROMOTE_OK has 0 live Kalshi NFL asks (Model Researcher); SLQ-017 vs MR-65 FBQ-237 framing contradiction (SL/MR); Web Research Scout & Dabble Picks idle 5.7d + dabble_1q_capture suspected 403 no-op (Bugs/Grok Bot); research/ops/watchdog.py DOWN (Issues); closed: CoS-054 (0871b477e), disk 33G free & snapshots.db rotated.

- pass QA-2026-12-24-0751: 2026-12-24 07:51 AM PT; last_commit_covered: 9f67cb7d7 (06:50 AM PT); Bugs re-check PASS (fed2e0c1a/ba69736a6 250/250 pytest, 4fead0b00 py_compile); SL retracted FBQ-402 (SLQ-040) & Exp 320-326 clean; BP-59 fixed pre-fill stubs but D23N_100 lost model_p/side_ask; :8787 healthy (200 in 3.2s); open: FBQ-335/336 headers, /workspace 77%, live_snipe quarantine, MR-52 prereg, stall_watchdog.

- pass QA-2026-12-24-1357: 2026-12-24 01:57 PM PT; last_commit_covered: 08c12b2d7 (01:51 PM PT); closed: FBQ-335/336 headers downgraded (44795ca00), /workspace disk 77%->65% (43G avail), BP-54 framing (8190db212); SL Exp 327 killed FBQ-435 (23/215 sub-1.00 cuts verified); new findings: orphaned freebuff PID 3908450 (66% CPU since 10:45 AM PT, no tmux -> Issues/Bugs), stale FBQ-435/457/416 headers in MASTER_FINDINGS.md, Bugs stalled ~11h + clv_ledger post-Dec-8 grading gap (12,582 blank); :8787 healthy (200 in 3.55s, restarted ~1:13 PM PT); open: MR CoS-068 & MR-52 (7d left), live_snipe quarantine, stall_watchdog.


- pass QA-2026-12-30-0757: 2026-12-30 07:57 AM PT; last_commit_covered: 737d25605; findings: gate swaps in higher model_p, legs below own model_p pass (D30 8/17, 3/4, 4/5; recal inactive on raw-null legs) -> Bugs/Bet Placer; GB-209 ncaab_ml_ens_v1 LL -0.014 at equal accuracy = leak suspect -> MR/Bugs; rung collapse + Princeton-SMC 10-ticket kill -> SL/BP; 27/51 D29 fills lack fill_to_fair -> Bugs.
