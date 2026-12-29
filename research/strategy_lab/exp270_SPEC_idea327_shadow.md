# Exp 270 SPEC — IDEA-327 forward SHADOW: NO-side far total cushions, AGREE minus SPLIT (exploratory, NOT a formal prereg) — hash-locked 5:01 PM PT Dec 9 2026, before any scoring
Claimed 270 via claim_exp.py at 5:00 PM PT (owner strategy-lab-exec). Origin: Exp 267 (IDEA-326, killed by a flawed pooled YES+NO rule; NO side alone +0.93c [-4.87, +6.46], 9 days) and V-326b. Paper only; read-only on DBs/quotes; public GETs only (SBR page, Kalshi settlement). Forward window = rung events whose tip date (PT) >= 2026-12-10.
## Universe and legs
Kalshi CBB total ladders (KXNCAAMBTOTAL) from the recorder research/ncaab/capture/quotes.jsonl. Per event, the latest recorder run_id with observed_at before tip, lead 0 < lead <= 3h, and >= 3 quotes with 0 < yb < ya < 1; fit = Exp 267's fit_total (P(total > X) = Phi((T - X)/sd), least squares on mids in [.02,.98], >= 3 points, >= 2 distinct X). Tip time = E65.tipmap (event_game_map, then forward_tracker tip); events without a tip, a game_id or a fit are counted and dropped.
FAR RUNGS = tickets with |X - T_fit| >= 8 (Exp 267 definition, both tails). LEG = the NO side of such a ticket: ask = 1 - yb, bid = 1 - ya, needs 0 < bid < ask < 1 and 0.03 < mid < 0.97. Sides lower-cased. e = y - ask - 0.07*ask*(1-ask). y from Kalshi settlement only (yes/no); y None / scalar / unfinalized = excluded and counted, never void.
## Tags (Exp 267 method; scout #259 definition)
SBR (sportsbookreview.com) NCAAB full-game totals page, plain GET, parsed from __NEXT_DATA__. Per game and book, currentLine.total. Tag uses ONLY captures taken BEFORE the SBR start time (capture_utc < start) and, per game, the LATEST such capture with start - capture <= 3h. books = distinct sportsbooks with a non-null total in that capture; need >= 4; AGREE = max - min <= 0.5; SPLIT = max - min >= 1.0; (0.5, 1.0) = MID, excluded from the contrast; < 4 books, no pre-tip capture within 3h, or no join = UNTAGGED (counted). Post-tip captures are flagged in the manifest and are never used for lines (they are used only for final scores to join SBR to ESPN game_id, as in Exp 267: same final score and start within 3h; ambiguous = unjoined). ESPN game_id -> Kalshi event via the tipmap game_id.
SBR's own "current line" timing is unverified, so the capture timestamp is stored with every capture (PT and UTC, filename and manifest). Capture cadence = every routine cycle (2h): the tag therefore reflects books up to ~2h before tip; games with no capture within 3h before tip are UNTAGGED.
## Primary metric
AGREE minus SPLIT mean e of the NO far-rung legs (both tails pooled), game-cluster bootstrap 95% CI (exp225 X.boot_diff, 2000 draws, seed 20261209).
Sensitivity: (S1) ONE LEG PER GAME = the far NO leg with the smallest |X - T_fit| >= 8 (ties: the rung above T_fit); (S2) tail above T_fit only (true under-cushions), (S3) tail below T_fit only. Descriptive: realized sd of (final total - T_fit) by tag with event bootstrap CI; mean e by arm; n, n_games, date_min, date_max, n_days on every cell.
## LOOK GATE (one look, written to exp270_forward/LOOK.json when met)
>= 14 distinct tip dates AND >= 150 AGREE games with a settled far NO leg. PASS iff primary CI lower > 0; KILL iff point <= 0; else INCONCLUSIVE. No extension. A PASS only licenses a V-327a spread-ladder shadow (queued) and a spec-curve check; it is NOT a promotion to live.
## Dry test
A capture/freeze run on Dec 9 (today) is a DRY TEST: written to exp270_dry/, never to exp270_forward/, never scored, labeled dry.
## Cells
2 arms x 1 + diff 1 + S1 1 + S2 1 + S3 1 + sd by tag 1 = 7 cells at the look (0 counted now).
## Commands (cycle routine; run from the repo root; times relative to tip)
1) python3 research/bugs/settle_status.py prewarm   (public GETs)
2) python3 research/strategy_lab/exp270_idea327.py capture   (SBR totals pages for yesterday/today/tomorrow PT; every cycle, any time of day: post-tip captures are flagged and used only for scores)
3) python3 research/strategy_lab/exp270_idea327.py freeze    (stores each event's latest pre-tip Kalshi total ladder; every cycle; a game's snapshot is only valid if a cycle ran within 3h before its tip)
4) python3 research/strategy_lab/exp270_idea327.py score     (read-only except the log; refuses the look until the gate is met)
