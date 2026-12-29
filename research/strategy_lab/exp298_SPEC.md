# Exp 298 SPEC (IDEA-344: what did buying early cost on our own tickets?) - written before any result was computed
PAPER, read-only. Owner strategy-lab-exec-0300. Hash in exp298_SHA256.txt is taken before exp298_idea344.py is run.

## Sources and universe
- Placed tickets and their legs: exp258_noLG_loader.clean_latest() (receipts / live_snipe placed files / jsonl placed rows; leg_grades rows are NEVER read; sides lower-cased before grading). 335 tickets Sep 26 - Dec 9. NOTE: the Ideas message says "47 scoreable legs" and "266 combo rows have placed_at"; this spec uses ALL leg instances of all tickets with a placement time (not just 47), and reports counts by source.
- Placement time P (ticket level) = earliest of jsonl placed_at / ts_pt / fill_time_utc / accept_ts_utc / fill_ts_utc / executed_ts, receipt ts_pt, hist_fills buy created_time. ledgered_at is excluded. Report how many tickets get P from each field class.
- Leg tip T: (1) most common non-null start_utc of that leg's ticker in snapshots.db kalshi_ladder_snapshot; else (2) forward_tracker/log.jsonl 'tip' for that ticker; else leg unscoreable ("no tip"). (Receipt tip clock strings are NOT needed: both quote sources carry a machine tip. Reported as a deviation from the brief.)
- Quote sources, own side only (YES: yes_ask; NO: no_ask, falling back to 1 - yes_bid if no_ask null; asks must be in (0,1.0]; side bid analog): (a) data/snapshots.db (mode=ro, raw_json never selected) kalshi_ladder_snapshot for NBA/NHL/NFL ladder series (it has NO CBB rows); (b) research/forward_tracker/log.jsonl (side-specific ask/bid, hourly cadence, from 2026-12-02 22:36 PT) for CBB totals/spreads/moneyline and any leg the snapshots lack. Source (a) is preferred when both exist.
- Lead L = (T - P)/3600 hours. L <= 0 = in-play/live (excluded from saving, shown in the share table). Pregame = L > 0.
- Placed ask A_p = latest own-side quote with fetched_at <= P and P - fetched_at <= 2h (same source as the later ask: apples to apples). Receipt ask A_r = receipt/placed-file side_ask when present (reported separately only).
- Later ask A_H (H = 8h, 3h) = the FIRST own-side quote with fetched_at >= T - H, required fetched_at <= T - H + 1h (i.e. you could have bought at about H hours out). Sensitivity A_H_last = the LAST quote with 0.25h <= lead <= H (the scouts' "closest to tip inside the window" rule).
- Saving s_H = A_p - A_H in cents, defined only for legs with L > H (bought earlier than H) and both asks valid. Fee-adjusted saving = [(A_p + f(A_p)) - (A_H + f(A_H))]*100, f(a) = 0.07 a (1-a). Decomposition: saving = mid saving + (half-spread at placement - half-spread later) where bids exist.
- Barred: a leg is barred if its game date (ticker) or placement date (PT) is Nov 28 or Nov 29 2026; barred legs are shown separately only and excluded from every primary number.

## Primary cells (m = 2)
Pool = non-barred pregame legs, any sport. Cell C8 = mean s_8 over legs with L > 8h. Cell C3 = mean s_3 over legs with L > 3h. CI = 95% percentile bootstrap of the mean, clustered by GAME (ticker.split('-')[1]), B = 2000, seed 344; ticket-clustered CI (seed 345) also reported.
Share = (# non-barred pregame legs with tip known and L > 8h) / (# non-barred pregame legs with tip known), among legs that have a placed ask A_p (and a second share over all tip-known legs).
VERDICT RULE ("a lead"): share_8h >= 30% AND C8 mean >= 2.0c with CI lower bound > 0 AND n_days (leg game dates in the C8 pool) >= 14. Else: not supported (and if n_days < 14: TOO SHORT regardless).

## Descriptive (0 extra cells)
- Realized per-leg e by lead bucket (<=3h, 3-8h, 8-18h, 18-36h, >36h, in-play): hit minus A_p (pp) and fee-adjusted e = (y - A_p - f(A_p))*100 cents, y from Kalshi public results (settle_status / E65 results, outcome hit/miss; voids excluded), game-clustered CI. Also restricted to A_p >= 0.80 (the scouts' set).
- Cuts: by sport group (NBA props/NBA game, NHL, NFL, CBB), by side (yes/no), A_p >= 0.80 only, Dec 3+ only (tracker era), unique leg-side (earliest placement per leg-side) instead of leg instances, barred legs separately.
- Ticket-level pass-through bound: for tickets whose repriceable legs are all (>= 1) matched, sum_i ln(A_p/A_H); times IDEA-22 k = 0.365 as an upper-end guess of what reaches the combo YES price. Source check: k = 0.365 first appears in IDEAS.md IDEA-22 testing note and OUTBOX_2026-11-30_run21.md, computed from Exp 35 (IDEA-54 tick analysis) pairs, n = 49 overlapping pairs, one night, asks 0.60-0.89.
- Print date_min/date_max/n_days/n on every cell; n_days < 14 = TOO SHORT.
Counterarguments recorded before running: Exp 77 own-fill CLV -0.20 [-0.55,+0.16]; Exp 80 missed t6; savings in ask may be spread-only and may not reach the combo (k = 0.365); a leg we picked at 0.80+ at a wide-spread early ask would not necessarily be picked later (selection); hit rate itself is unaffected by waiting.
