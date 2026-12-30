historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.

# daexretry1_00-cla-823 — CLA-823 leg-selection rules for protected Kalshi combos and Dabble 16-leg slips (pass 3)

## 1. Verdict and scope

**NO NOMINATION — 21 `KILLED_TEST_NONPOSITIVE`, 14 `NO_NOMINATION_INSUFFICIENT_SAMPLE_OR_SPLIT`, 0 nominated.** This pass follows CLA-771 with new multi-sport, strict-isolation quote-only tests on the verified public Kalshi 85-95c leg ledger and translates the evidence into explicit leg-selection rules, vetoes, exposure caps, independence constraints, worked examples, a shadow-output schema, prototype Python and forward promotion criteria for Kalshi protected-combo ladders (100x/250x/500x/1000x) and Dabble 16-leg slips. No bets, orders, RFQs, production edits, daemon actions, credentials, protected databases, branch changes or git commits were made. The named CLI-771/ticket derived files are absent locally, so the embedded CLA-771 report is the only prior input; no actual ticket, `*PROT` marker, injury/news stamp, sharp-book poll or RFQ quote can be reread.

- **Source used:** full public local dataset `data/kalshi_legs/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz`; **full-file SHA-256 `1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28` verified** before features. Fallback not used; no network retrieval.
- **Derived-input audit:** all six named sources are absent locally (`CLA-771` report markdown, `real_tickets_export.csv`, `real_ticket_legs_export.csv`, `data/real_kalshi_combos.jsonl`, `data/real_bets`, `legs_all.jsonl`); none was used. No SQLite/protected database, WAL/SHM, recorder, port 8787, credentials or live models were touched.
- **Strict sport isolation:** after checksum verification, rows were partitioned by `sport`; each core-six sport was parsed, split, variant-tested, ladder-supply-tested, and Dabble-selected separately. No row, fitted parameter, calibration, ranking or backtest pools sports. **50,022 source rows: NBA 13,615 / NCAAB 17,478 / NCAAF 10,816 / NFL 5,910 / NHL 2,203; MLB absent.** No other sports exist. All retained dates are `2025-11-03..2026-12-26` and `<=2026-12-26`; asks `.85-.95` inclusive.
- **Ticker validation:** per-sport regex `^KX(SPORT)(GAME|SPREAD|TOTAL|PASSYDS|REC|RSHYDS|PTS|3PT|AST|REB)-`; NBA/NHL/NCAAB/NCAAF all valid, 0 mismatches/discards; **NFL 5,910 raw -> 3,650 valid after 2,260 `KXNFLRECYDS-*` mismatches discarded**; MLB absent. No mismatched row enters any feature/statistic/model/test.
- **Splits:** train `<=2026-09-30`; test `2026-10-01..2026-11-30`; historical holdout `2026-12-01..2026-12-26`. Entry=ask; fee per contract `0.07*P*(1-P)` with P=ask dollars, **NOT ×100**; profit=`outcome_hit-ask-fee`; stakes in plain dollars per contract.
- **Per-sport rows:** NBA 13,615 (train 0 / test 4,657 / holdout 8,958; 6,105 player rows all holdout; 2,048 YES props); NFL 3,650 (234 / 2,913 / 503; 3,147 player rows, 438 YES props; train/test player props, holdout game only); NHL 2,203 (0 / 702 / 1,501; 1,059 player rows all holdout, 1 YES prop); NCAAB 17,478 (2,004 / 9,644 / 5,830; 0 player props); NCAAF 10,816 (523 / 10,293 / 0; 0 player props; no holdout). Dates/games as reported in the ledger-era baseline (NCAAB 132/28/19 dates; NBA 0/33/22; NFL 2/27/12; NHL 0/32/19; NCAAF 15/43/0).

## 2. What this pass adds to CLA-771 (new data/tests, no repeat)

CLA-771 already established the live/sharp layer L0–L6 on Dec 3–26 build books: R4 is compliance on the build book, steam/timing/news offsets are null, S730-1 is killed, S771-1 is shadow only, and no December slate supported a compliant 50X+ rung. This pass does **not** re-run those ticket panels. It extends with:

1. **35 new quote-only per-sport variants** (7 per present sport) testing the implementable proxies for protected star floors, right-tail breakouts, extreme tail game boosters, L4 timing window/early veto, tight-book L1/L2 gate, and a unit-capped exact-16 Dabble selector on all five present sports with chronological train/test/holdout.
2. **Quote-only ladder supply table** per sport/split/floor `.85/.90` under one leg per game-line-unit cap, reporting maximum posted gross multiple and date counts clearing 10x/25x/50x/100x/250x/500x/1000x. **This is raw synthetic product-of-1/ask supply, not an executable RFQ or compliant Kalshi ladder**: public data lacks `*PROT`, ticket clocks, sharp polls, NCAAB live exclusion flags and RFQ quotes. The huge raw products arise from many player-stat units and show why strict unit/game caps and R12 `NOT_BUILDABLE` are mandatory; they do not overturn CLA-771's compliant no-50X+ finding.
3. **Explicit rule specification, worked examples, shadow schema and promotion gates** for Kalshi protected combo ladders and Dabble 16, including the CLA-771 pass 2b `AT_PLACE_IS_BUILD_COPY` audit lint.

## 3. New variant design and results

Seven predeclared variants per present sport (`cla823_<sport>_<key>`):
1. `protected_floor_proxy_yes_ge93`: YES player prop, ask `>=0.93` (proxy for `*PROT` star floor; marker unavailable, source asks cap at .95).
2. `right_tail_breakout_proxy_yes_89_93`: YES player prop, `0.89 <= ask < 0.93`.
3. `independent_tail_game_booster_ge93`: game Spread/Total, ask `>=0.93`.
4. `timing_window_10_to_360m`: `10 < quote_minutes <= 360` (L4 window proxy; source is pregame only, so no in-play rows exist to test L5).
5. `tight_quote_le5c`: `bid > 0` and `ask-bid <= 0.05` (tight-book L1/L2 proxy).
6. `veto_early_gt360m`: `quote_minutes > 360` (L4 early-placement veto proxy).
7. `dabble16_exact16_unit_capped`: deterministic per sport/date top-ask exactly 16 legs, max 1 per player, max 3 per game, max 1 per game-line unit; dates with `<16` feasible legs are skipped; synthetic, not actual slips.

Verdict gate: game/date-clustered SEs, larger reported; naive recorded; 95% normal CI. `KILLED_TEST_NONPOSITIVE` if test n>=5 with cluster SE and mean profit <=0; nomination requires train/test/holdout each adequate, positive train/test/holdout means and both test/holdout CI lower >0; otherwise insufficient/killed train/holdout/CI-not-positive. No fitted model, no cross-sport parameters; all rules quote-only.

| Sport | Killed test | Insufficient | Key test/holdout results (hit / ask / mean profit / Brier) |
|---|---:|---:|---|
| NBA | 5 | 2 | Booster test n1,669 .9137/.9401/-.0303/.0794, hold n1,130 .9248/.9412/-.0202/.0698; timing test n4,314 .8913/.9065/-.0211/.0964, hold n8,713 .8933/.9015/-.0144/.0946; tight test n4,657 .8873/.9066/-.0252/.0997, hold n8,725 .8946/.9020/-.0135/.0936; early>360 test n343 .8367/.9072/-.0763/.1402; protected proxy only hold n383 .9138/.9391/-.0293/.0790 (test0); right-tail proxy only hold n873 .9049/.9043/-.0054/.0859 (test0); Dabble test n256 .9102/.9491/-.0423/.0832, hold n176 .9432/.9495/-.0097/.0536. |
| NFL | 4 | 3 | Protected proxy test n24 .9167/.9404/-.0277/.0761; right-tail test n161 .9379/.9039/+.0279/.0592 but hold0; booster hold n153 .9477/.9408/+.0030/.0497 but train/test0; timing test n2,432 .9030/.9061/-.0090/.0866, hold n437 .9016/.9035/-.0080/.0874; tight test n2,907 .9075/.9061/-.0045/.0829, hold n503 .9066/.9039/-.0033/.0836; early>360 hold n38 1.000/.9055/+.0886/.0100 but test0; Dabble test n48 .9167/.9490/-.0357/.0777, hold n32 .9688/.9481/+.0172/.0308. |
| NHL | 2 | 5 | Booster test n134 .9403/.9359/+.0002/.0564, hold n81 .8765/.9367/-.0643/.1122; timing test n659 .8983/.8930/-.0013/.0906, hold n1,498 .8879/.8976/-.0161/.0996; tight test n702 .9017/.8934/+.0017/.0879, hold n1,495 .8883/.8975/-.0156/.0993; early>360 test n43 .9535/.8988/+.0484/.0470, hold0; protected/right-tail empty; Dabble test n208 .8894/.9206/-.0363/.0989, hold n176 .8977/.9360/-.0425/.0940. |
| NCAAB | 5 | 2 | Booster train n37 .7297/.9419/-.2160/.2434, test n3,294 .9153/.9405/-.0291/.0781, hold n1,983 .9259/.9395/-.0176/.0689; timing train n1,979 .8782/.8983/-.0264/.1053, test n9,506 .8832/.9059/-.0286/.1026, hold n5,282 .8917/.9058/-.0200/.0959; tight train n1,709 .8953/.9007/-.0116/.0916, test n8,003 .8879/.9047/-.0227/.0987, hold n5,348 .8925/.9056/-.0190/.0953; early>360 test n114 .9386/.9434/-.0085/.0552, hold n517 .9033/.9062/-.0088/.0873; protected/right-tail empty; Dabble train n352 .8920/.9112/-.0248/.0957, test n432 .9120/.9494/-.0407/.0816, hold n304 .9145/.9485/-.0374/.0793. |
| NCAAF | 5 | 2 | Booster train n81 .9506/.9370/+.0095/.0472, test n2,726 .9160/.9398/-.0277/.0774; timing train n520 .8981/.9037/-.0116/.0904, test n10,178 .8726/.9002/-.0339/.1110; tight train n454 .9119/.9032/+.0026/.0792, test n7,745 .8842/.8981/-.0202/.1015; early>360 test n65 .8769/.9397/-.0667/.1113; protected/right-tail empty; Dabble train n96 .8750/.9357/-.0649/.1114, test n160 .9125/.9489/-.0398/.0811; no holdout. |

**Calibration / sample-size read:** all populated test cells lose after fee; the only positive test cells are sparse/sparse-shift cells (NFL right-tail n161 +.0279, NHL booster n134 +.0002, NHL early>360 n43 +.0484, NCAAF booster train only +.0095) and none is positive with adequate train+test+holdout. Brier-ask ranges `.047-.243` depending on selection; calibration residual hit−ask is negative in nearly every populated test except the small NFL right-tail (+3.40pp), NHL tight test (+.83pp), NHL booster (+.44pp), NHL early (+5.47pp) and NCAAF tight train (+.87pp); no consistent calibration edge. Full 35-row ledger has n/games/dates, asks, hit, residual, Brier, game/date cluster SEs, naive SE, CIs, total profit.

### 3.1 Exact-16 Dabble selector audit

| Sport | Split | Tickets (dates) | All-16 hits / rate | Mean product ask | Residual (pp) | Brier(product ask) | Mean leg hit rate | Selected leg mean profit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | Test | 16 (16) | 4 / .250 | .4335 | -18.35 | .2179 | .9102 | -0.0423 |
| NBA | Holdout | 11 (11) | 3 / .273 | .4368 | -16.41 | .2236 | .9432 | -0.0097 |
| NFL | Train | 1 (1) | 1 / 1.000 | .4170 | +58.30 | .3399 | 1.0000 | +0.0496 |
| NFL | Test | 3 (3) | 0 / .000 | .4324 | -43.24 | .1871 | .9167 | -0.0357 |
| NFL | Holdout | 2 (2) | 1 / .500 | .4264 | +7.36 | .2599 | .9688 | +0.0172 |
| NHL | Test | 13 (13) | 2 / .154 | .2660 | -11.22 | .1499 | .8894 | -0.0363 |
| NHL | Holdout | 11 (11) | 2 / .182 | .3549 | -17.31 | .1699 | .8977 | -0.0425 |
| NCAAB | Train | 22 (22) | 6 / .273 | .2293 | +4.34 | .1889 | .8920 | -0.0248 |
| NCAAB | Test | 27 (27) | 8 / .296 | .4357 | -13.94 | .2256 | .9120 | -0.0407 |
| NCAAB | Holdout | 19 (19) | 2 / .105 | .4291 | -32.38 | .1970 | .9145 | -0.0374 |
| NCAAF | Train | 6 (6) | 1 / .167 | .3508 | -18.42 | .1699 | .8750 | -0.0649 |
| NCAAF | Test | 10 (10) | 3 / .300 | .4322 | -13.22 | .2284 | .9125 | -0.0398 |

Skipped dates (fewer than 16 feasible legs under caps): NBA 28, NFL 35, NHL 27, NCAAB 111, NCAAF 42. Every filled synthetic slip has 16 legs with unique players/games/units; all-16 rates are 0.105-0.500 and frequently below product ask, especially NCAAB holdout (-32.4pp) and NBA test (-18.4pp). Do not treat high-ask 16-leg slips as near-locks; re-pull mids and rank on calibrated probability, not quote EV.

### 3.2 Ladder supply diagnostic (raw quote-only, not compliant RFQ)

Floor `.90`, one leg per game-line-unit cap; table gives median / max posted gross product `prod(1/ask)` over units and count of dates at >=100x (100x/250x/500x/1000x counts follow the same pattern): NBA test 33 dates median `4.28x` max `19.77x` (>=100x 0/0/0/0), hold 22 dates median `1,186x` max `5.7e14` (>=100x 15/14/13/12); NFL test 27 median `7.08x` max `12,672x` (>=100x 9/9/8/6), hold median `1.23x` max `12.9x` (0/0/0/0); NHL test median `1.83x` max `5.10x` (0/0/0/0), hold median `15.38x` max `2.5e3` (>=100x 5/5/3/3); NCAAB test median `1,585x` max `2.4e8` (>=100x 21/18/16/15), hold median `290x` max `3.7e8` (>=100x 11/10/8/8), train 132 dates median `1.39x` with 0 dates >=25x; NCAAF test median `1.86x` max `1.6e9` (>=100x 8/8/8/8), train median `1.77x` max `931x` (>=100x 3/2/1/0), hold absent. **Interpretation:** these raw products use all quote rows and player-stat units, including NCAAB (excluded live) and unverified `*PROT`; they are not executable Kalshi ladders. They show that unbounded same-game/player combinations can manufacture arbitrary paper multiples while adding correlated risk. The standing rule is unit-capped and compliance-filtered supply; CLA-771 measured the compliant December supply at only 18.8x best (F85) and 3.9x (F90), with no 50X+ slate. Use R12 `NOT_BUILDABLE` whenever compliant unit-capped supply cannot clear the requested rung.

## 4. Explicit leg-selection rules for Kalshi protected combos and Dabble16

### 4.1 Kalshi protected combo ladders (100x, 250x, 500x, 1000x)

**Non-negotiable compliance:** Protected Picks enabled on every ticket; `*PROT` mandatory on every YES player prop; NO auto cash-out; research-only/shadow until Blaine approves. Every leg must be in core six sports, ticker-verified, pregame (`lead > 0`), with trusted start and submit-time book ≤60 seconds old (L1). NCAAB is excluded from live Kalshi combos (R0) per CLA-771; MLB has no rows in this source; any sport without an approved model remains shadow.

**Inclusion thresholds (all evaluated at submit on L1 book):**
- `*PROT` YES player floors: require series ends `PROT`, side YES, submit ask `>=0.96`; price at ask (`p_anchor=ASK_PROT96`); require `p_floor = min(2*ask_c, ask_c+bid_c)/200 >= floor` and tight book (`width <=5c`). If ask falls below 96c, **block** (`BLOCK_PROT_UNDER_96C`); switch to a different player's 96c+ floor, never tighten the rung (exposure cap on safer rung -> switch player, not rung).
- Game-line / booster lanes: only Spread, Total, or (if approved) game GAME/ML; require submit ask `>=0.90` for protected-combo ladder core, `p_floor>=floor` at F=.90 (R4), tight book, and R12 supply check. Tail-total NO and alt-spread NO are booster candidates only if pregame, ask>=.85, R4 pass, one booster per game max (R9); no player NO ceilings at all (`BLOCK_PLAYER_NO_CEILING`).
- No unprotected YES player prop (`BLOCK_YES_PROP_WITHOUT_PROT`); no player NO ceiling; no in-play (`now >= tip-60s`, R5/L5); no unverified start (L0 fail-closed); no NCAAB live; no wrong-ticker/wrong-sport.
- Timing window: place only `lead` in `T-6h .. T-10m`; earlier is `L4_DEFER_EARLY` (scheduling, no probability offset); later than T-10m no new legs; at/after tip-60s block.
- Probability input: no steam/timing/news offsets; `p_floor` is the floor/mid compliance value; log `p_ask` shadow. R4A (`ask_c >= F`, tight book, no mid floor) is **shadow only** and would add ~18% supply at no accuracy cost on December books; it is not live until forward evidence and Blaine's yes.
- Ladder rung target: only submit after R12 computes compliant unit-capped posted multiple >= target (100x/250x/500x/1000x). If not, `NOT_BUILDABLE`; do not stack same-game strikes to inflate the multiple. Each ticket must satisfy independence requirements below and fair-fill floor >=60% of fair (no low-quote fills).

**Veto / hold / requote triggers (first reason = primary):**
- `BLOCK_NO_CLOCK`/`BLOCK_START_UNVERIFIED`: no trusted clock/start or start disagrees >30m -> never place.
- `REQUOTE_SUBMIT_BOOK_STALE`: L1 GET older than 60s; `REQUOTE_SUBMIT_BOOK_MOVE`: build-to-submit move >=2c against -> re-rank on new book; no veto/offset.
- `HOLD_NEWS_IN_FLIGHT`: public player/teammate news not yet in snapshot <20 min old -> hold 20m, rerun L1/R3/R4; `INFO_YES` for teammate-news YES floors; no probability offset.
- `L2B_HOLD_REQUOTE_BOOK_MOVE`: for game lines/totals/boosters only, sharp consensus move >=2pp against since build -> hold until Kalshi mid catches up/recheck; if sharp feed stale -> `NOT_EVALUATED`, never PASS. This is the only live gate specifically for extreme tail-total/spread boosters; untested in public history.
- `S730-1` killed; no game-line YES 90-95 veto. `S771-1` in-play extreme tail-total NO is shadow only, blocked by R5 until forward t>=3 and Blaine changes in-play rule.

**Exposure caps (shadow defaults, dollars):** per-ticket max stake by ladder rung: 100x **$1.00**, 250x **$1.00**, 500x **$0.50**, 1000x **$0.25**; total Kalshi ladder exposure per slate <= **$2.50**, per day <= **$5.00**; per-game total <= `$1.50`; same-game-line-unit max 1 leg; same `*PROT` player-stat max 1 leg; no two rungs for same player. Hard bankroll stop: no more than 1.5% of current bankroll on a single ticket and no more than 5% daily; max drawdown stop 25% (L12 spec; backtest in shadow only). If a safer ceiling rung is at its exposure cap, switch to a different player, never step to a tighter rung. Capped fractional Kelly (`f=0.10`, 1.5% cap, max $1.25) may be logged shadow; on the no-edge baseline it takes zero bets (`p_hat*M<1`).

**Independence requirements:** one leg per game-line unit (series+game; `*PROT` per player-stat), at most one booster per game, max 2 legs from any one game per ladder ticket (only if one is a game-line and one is a `*PROT` floor from a different team/stat), zero same-player multi-rung, zero both-sides same market, zero same-team same-stat correlation. Require distinct games count >= `max(2, ceil(0.75*L))`; for 100x+ ladders require at least 4 distinct games and >=3 distinct player/team units; fail `INDEPENDENCE_VETO` if not. Never treat same-game multi-strikes as independent legs for ladder supply.

### 4.2 Dabble 16-leg slips

- **Exactly 16 legs or `NO_SLIP`**; never relax the 16-leg rule and never add a correlated replacement to reach 16.
- Eligibility: core sports only; pregame; ticker verified; no NCAAB live if following Kalshi R0? For Dabble, CLA-771 tested NBA/NHL; if NCAAB/NCAAF/MLB lack calibrated model, mark shadow only/no slip. For each candidate require tight book (<=5c) or documented book, last midpoint pulled <=30 min before finalizing; re-rank by current calibrated probability `p_leg` (current mid or ask for `*PROT` 96c+), not quote EV. Do not exclude legs because they moved >=2c; last mid was calibrated across all move buckets.
- Inclusion: `p_leg` at/above sport-specific calibrated floor (shadow default `p_leg >=0.88` and `ask<=0.97`? But source asks 85-95; in live may higher). Require player props only if `*PROT` for YES; no player NO ceiling; no in-play; news hold 20m for teammates; goalie/injury window re-ranked on NHL after 2:30 PM PT.
- Exposure/independence: max 1 leg per player, max 3 legs per game (CLA-730/797), max 1 per game-line unit, max 1 player floor per team; no both sides same market; at most 2 legs from same game-line family. Exactly 16 feasible otherwise `NO_SLIP`.
- Ranking / selection: greedy descending by calibrated `p_leg` with tie by lower correlation, higher liquidity/tightness, then ticker; not by product EV. Track all-16 hit rate against `prod(p_leg)` and Brier; if product p is high but same-game correlation concentrated, diversify.
- Audit: log `mid_pull_age_min`, `n_movers_2c`, `nhl_goalie_window_done`, `unit_key`, `game_key`, `player_key`, `corr_group`; postmortem every miss code.

## 5. Worked examples (shadow only; stakes in plain dollars)

**E1 — Protected star floor at 96c+ with news in flight.** `KXNBAREBPROT-...` YES 4+ at ask `.97`, submit book 97/96, 2h40m before tip, tight. `p_floor=.965`, R4 passes floor .90; `*PROT`+96c inclusion passes; `p_anchor=ASK_PROT96`. Public teammate-out news arrives but feed snapshot not updated (`news_in_flight=true`, age 8m) -> `HOLD_NEWS_IN_FLIGHT` for 20m, then fresh GET. If ask slips to .95, `BLOCK_PROT_UNDER_96C`; switch to another player's 96c+ rung (never his 3+ rung). Shadow stake cap for a 100x ladder leg is <=$1.00; total slate ladder <=$2.50.

**E2 — Extreme tail-total booster with sharp move.** NHL Total NO Over 9.5 at build 93/91; submit GET 12s old 93/91 -> `p_floor=.92`, R4 passes, one booster per game cap satisfied. Odds API devigged consensus for under 9.5 moves from .935 to .910 (-2.5pp against) -> `L2B_HOLD_REQUOTE_BOOK_MOVE`; wait 1-2 polls (<=10m). If Kalshi reprices 90/88, R4 fails (`m2=178<180`) and drop; swap another game's booster. If Kalshi stays 93/91 after two fresh polls, hold/drop as `BOOK_LAG`; do not buy the lag. Stake cap for 500x rung <=$0.50.

**E3 — Stale tracker vs fresh submit book (CLA-730 trap).** Tracker shows 90/88 from 70 min ago; submit GET shows 92/91. `p_floor=.915`, R4 passes on submit book; tracker only queues re-quote. In audit, if `*_at_place` equals build book on every leg and `ts_pt-pool_built>120s`, emit `AT_PLACE_IS_BUILD_COPY` WARN and record `book_source=BUILD` vs `SUBMIT_GET`.

**E4 — 100x ladder supply and refusal.** Request: 100x ladder, 85c floor, $1.00 stake. Use only compliant legs (Protected Picks on, *PROT YES>=96, no NCAAB, no player NO ceiling, pregame T-6h..T-10m, R4 submit floor, one unit/game, independence caps). Raw public data shows synthetic products above 100x on some slates (e.g. NBA hold 15/22 dates at F90), but those are **not compliant ladder quotes** and include excluded/ correlated units; CLA-771 compliant December supply maxed at 18.8x (F85) / 3.9x (F90). If R12 compliant posted product <100x or independent game count <4, output `NOT_BUILDABLE(100x)` and do not place; offer the compliant posted multiple as unlabeled, or skip. No forcing same-game strikes.

**E5 — Dabble 16-leg slip.** Pull current mids <=30m before finalizing across eligible NBA/NHL (or other approved core sport) legs; require `*PROT` on every YES player prop, max1 per player, max3 per game, max1 per unit, no NCAAB live. If only 15 feasible legs -> `NO_SLIP` (never pad to 16); if 16 -> select by descending `p_leg`, with no exclusion for movers. Log all-16 `prod(p_leg)` vs all-16 outcome; $2.50 slip is within daily cap if total daily <=$5.00. Example: if 16 selected p_legs are .92-.95, expected product ~.28-.44; do not call it a near-lock.

**E6 — Post-mortem audit.** A losing leg gets primary block/hold code plus one L6 code (`MOVED_SINCE_BUILD`, `BOOK_MOVE_HELD`, `NEWS_HELD`, `EARLY_DEFER_IGNORED`, `START_UNVERIFIED`, `STALE_BUILD_BOOK`, `NONE`). If `build_book_age_s_at_submit>3600` and no submit GET, tag `STALE_BUILD_BOOK`; if `AT_PLACE_IS_BUILD_COPY`, WARN and fix receipt source. Report miss rate by code and rule; never use `--skip-audit`.

## 6. Shadow-output schema

| Row schema | Required fields |
|---|---|
| `cla823.leg_rules.v1` (extends `cla771.live_rules.v1`) | `schema, shadow_only, leg, sport, sport_allowed, ticker, side, is_player, is_yes_prop, is_prot (true/false/null), category, book_source (BUILD|SUBMIT_GET), book_fetched_at, submit_book_age_s, build_book_age_s_at_submit, submit_ask_c, submit_bid_c, p_floor, p_ask_arm, r4_pass, r4a_would_pass, tight, floor_c, ladder_rung, ladder_posted_multiple, independence_veto, n_distinct_games_ticket, n_legs_same_player, n_legs_same_unit, n_boosters_same_game, news_in_flight, news_age_min, news_hold, sharp_move_pp, sharp_feed_stale, timing_action, in_play_block, primary_reason, secondary_flags[], stake_cap_usd, daily_exposure_usd, action (NONE|PASS|HOLD|REQUOTE|DEFER|DROP|BLOCK), l6_code, outcome_y` |
| `cla823.ticket_rules.v1` (extends `cla730.ticket_rules.v1`) | `schema, shadow_only, ticket_id, sport, ticket_date, n_legs, posted_multiple, target_rung, fill_fair, ladder_buildable, protected_picks, pp_flag, n_prot_yes_under96, n_unprotected_yes, n_player_no_ceiling, n_ncaab, n_in_play, max_book_age_s, independent_games, independence_veto, stake_usd, daily_exposure_usd, action="NONE", postmortem_codes[]` |
| `cla823.dabble16.v1` (extends `cla730.dabble16.v1`) | `schema, shadow_only, sport, date, n_picked, fill_ok (exactly16), mid_pull_age_min, n_movers_2c, nhl_goalie_window_done, n_prot_yes_under96, n_unprotected_yes, max_per_player, max_per_game, max_per_unit, selected[{leg,p_leg,ask,game,player,unit,is_prot}], product_p, all16_hit, brier_product_p, action="NONE"` |

Prototype logic in `analyze.py` executes the quote-only proxy variants, exact-16 selector, ladder-supply diagnostic, per-sport isolation/ticker validation, clustered metrics and ledger writer. It is not a production placer; no action is emitted beyond shadow labels.

## 7. Promotion criteria (pre-registered)

1. **L1/R4 submit-book compliance:** 14 forward slates, submit GET ≤60s on 100% of placed candidates, `book_source=SUBMIT_GET`, `build_book_age_s_at_submit` logged; PASS legs within ±1.5pp of `p_floor` pooled/per half; `AT_PLACE_IS_BUILD_COPY` zero on submitted tickets.
2. **Protected star floors:** `*PROT` YES >=96c with no news/in-play exception must sustain hit rate at/above ask within ±1.5pp on ≥150 forward legs; any `*PROT` under96 block enforced 100%; switch-player replacement keeps at least 16 Dabble legs or outputs NO_SLIP.
3. **Boosters:** L2b sharp-book hold logs from first readable feed; forward held-then-requoted boosters hit at/above re-quote mid; a veto/offset needs forward t-stat >=3.0. No live boost from steam/timing/news.
4. **Dabble16:** >=20 forward slates; exactly 16 or NO_SLIP 100%; realized all-16 hits within Poisson-binomial 90% band of `prod(p_leg)`; Brier(all16) <= product baseline; leg calibration residual hit−ask not negative beyond -2pp.
5. **Ladders 100x/250x/500x/1000x:** shadow R12 `NOT_BUILDABLE` must fire whenever compliant unit-capped posted product < target or independence veto. Only promote a ladder rung after forward shadow with ≥20 tickets at that rung, fill_fair>=60%, positive net after fee and forward t>=3; until then all ladder outputs are `shadow_only`, action NONE. Exclude NCAAB from live Kalshi; MLB absent until data and approval.
6. **Audit:** postmortem codes on 100% of misses; immutable snapshot with book source/time/stake/daily exposure; zero missing fields; any audit WARN blocks promotion. **No live action without Blaine's approval; historical results can only kill or nominate for forward paper test.**

## 8. Red-team and limitations

- **No derived ticket exports / no *PROT markers:** CLA-771's actual 5,524 unique placed legs and 38 compliant PASS legs cannot be independently reread here; all public-file protected-floor/booster/Dabble numbers are quote-only proxies and cannot prove live-ticket compliance. Any `*PROT` proxy is an upper/lower-bound mixture, not an exact protected class.
- **Split shifts:** NBA/NHL player props are holdout-only while test is game-only; NFL train/test are player props and holdout is game-only; NCAAF lacks holdout; NCAAB has no player props. No cross-sport transfer or pooling. Train0 for NBA/NHL prevents training selection and nomination.
- **Duplicate/correlation:** full public NHL 2,203/373/51 is 100% multi-leg, max19, 365 both-sides; NBA max95; NFL max61; NCAAB max17 with 7 duplicate tickers; NCAAF max18 with 9 duplicate tickers. Synthetic Dabble unit cap at most 1/player, 3/game, 1/unit reduces but cannot remove same-game latent correlation; ladder raw products are inflated by same-game/player units and are not independent.
- **Calibration:** no fitted model; raw ask is not a calibrated probability; Brier-ask and hit−ask reported descriptively. Public asks cap at .95, so `*PROT` 96c+ cannot be tested; R4 floor is a compliance/proxy rule, not a probability model.
- **Ladder supply caveat:** raw public-date products can top 100x/1000x through many player-stat units, but this is synthetic product-of-ask gross not an RFQ quote, includes NCAAB/holdout-only rows and lacks compliance filters; CLA-771's compliant December supply was far below 50x+. Use R12 and independence veto; never cite raw product as a buildable ticket.
- **Multiple testing:** 35 predeclared variants across 5 sports; no adaptation/outcome-based selection; no formal winner survives. All cross-sport administrative counts are not pooled performance estimates.
- **No live action:** all outputs `action="NONE"`; no bets, orders, RFQs, production edits, daemon restarts, protected DBs, credentials, pushes, branch changes or commits. **Research conclusion: historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.**

## 9. Files and reproduction

- `analyze.py` — checksum locator, strict per-sport isolation/ticker validation, 7 quote-only proxy variants × 5 present sports (35 rows), exact-16 unit-capped Dabble selector, quote-only ladder-supply diagnostic, clustered metrics, ledger writer, JSON summary.
- `test_analyze.py` — deterministic tests for SHA/isolation/ticker/fee/splits, helper cluster/verdict/duplicate, coverage/baseline/Dabble/ladder, all 35 variants, report LF/four-file check.
- `report.md` — this report.
- `variant_ledger.csv` — 35 variants × 82 fields, all-split metrics/verdicts.

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -B outputs/daexretry1_00-cla-823/analyze.py
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest discover -s outputs/daexretry1_00-cla-823 -p 'test_*.py' -v
```
