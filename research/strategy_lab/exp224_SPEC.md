# Exp 224 SPEC — IDEA-294 two-regime arm (H vs R vs P). Written 3:01 AM PT Dec 9 2026, before any exp224 code ran. PAPER ONLY, read-only.

## Question
Does a builder that uses the model only in wide (ask - bid >= 4c), early (>= 18h before tip) books, and only where cal_p - ask >= +3pp, beat random same-stratum legs on fee-adjusted return at the ask? Ideas prior about 25%. Confidence the arm passes: low.

## Strongest counterargument first
1. The wide-early subset may be tiny, so H is roughly R. 2. Paying a 4c spread (ask is >= 2c above mid) may eat the #232 drift. 3. Scout #233 is one week in-sample, its n counts snapshot rows not unique tickers (se inflated), and it tests against the mid, not the ask. 4. MR-42: within-band AUC of model_p is .512 [.481, .542] against .535 for the ask, so model_p has no skill inside a price band. 5. Kalshi CLV is not a proxy for selection skill (Market Scout H22), so this spec scores outcomes only. 6. H legs are chosen by ask-bid and edge, the twins by price only, so any H - R gap can be book-width or timing rather than model skill. Sensitivity R_we (twins also restricted to wide-early books) isolates that. 7. Alt-ladder legs (many strikes of one game) are heavily correlated; clustering is by game and by date.

## Data (read-only)
- research/forward_tracker/log.jsonl (hourly cron 6 AM-7 PM PT plus 9:05 PM) for snapshots; results.jsonl and public unauthenticated GET /markets/{ticker} (cached in pools/results_public_cache.jsonl) for outcomes.
- cal_p: the tracker's logged cal_p is used as logged. State of record: the pick_log cal_p equals raw model_prob since Nov 30 (cal_blend_v1 off). The tracker's cal_p is NOT raw model_p (retro prints the equality count). So the +3pp edge uses the tracker's reliability-calibrated cal_p.

## Definitions (frozen)
- Leg = (ticker, side). Early snapshot = the EARLIEST tracker row for the leg, kept only if tip - logged_at >= 18.0 h. One row per leg (deduped). Entry ask a = that row's ask.
- wide = ask - bid >= 0.04 (tolerance 1e-9). edge = cal_p - ask. H = wide and edge >= 0.03. WE_other = wide and not H.
- Fee-adjusted leg return e = y - a - 0.07 a (1 - a); y = 1 if the market resolved to the leg side.
- Stratum = legdate | series | side | floor(ask/.05), using the early ask.
- R (primary) = for each H leg, up to 20 seeded distinct draws (min(20, n)) from early-pool legs of the same legdate and stratum, not H, not the same leg, game different from the H leg's game; need >= 3 candidates, else the H leg has no twins. Seed = sha256(ticker|side|tag|0|20261209|IDEA294). Twin e uses the twin's early ask. R_we = same, candidates also wide. Forward: candidate tip > freeze time + 10 min, so no outcome is known at freeze. Retro: no tip filter (outcomes known, descriptive).
- R_np (retro and score sensitivity) = R drawn excluding legs on any real ticket (picks are unknown at an early freeze, so primary R does not exclude them).
- P = real picked unique legs (real_kalshi_combos, non-paper, non-leg_grades rows), scored at the last tracker ask at or before the ticket time, settled legs only. P is a two-sample comparison (unmatched).
- Unit = unique H leg. H - R = per-H-leg d = e_H - mean e of its twins (a leg scores only when its H outcome and all its twins are settled). H - P = difference of means H vs P.
- CIs: 95% percentile bootstrap, B = 2000, seed 20261209, clustered by game and separately by legdate. Holm over the two comparisons {H - R, H - P} using one-sided bootstrap p (P(boot <= 0)).

## Pass bar (all required, one joint look, taken once, refused a second time)
H - R >= +2pp; game-clustered CI lower > 0; date-clustered CI lower > 0; Holm-adjusted p(H - R) < .05; >= 300 H legs with settled twins; >= 10 dates; and H alone (the wide-early, edge >= 3pp subset) has e > 0 with game-clustered CI lower > 0. KILL if the H - R game CI upper < 0. Else INCONCLUSIVE. Reading choice recorded: "the wide-early subset alone has e > 0" is taken as the H legs themselves (the subset the arm trades); the all-wide-early set (WE_all) is reported alongside and the weaker reading (point estimate > 0) is shown in the output.
- Every result reports date_min, date_max, n_days, n_games, n. n_days < 14 is TOO SHORT. A retro cannot pass.
- Ticket hit rate is not computed; this arm is leg level. Real-ticket hit rate stays in Exp 223.

## Freeze procedure (per slate, before the first tip of the legs it records)
python3 exp224_tworegime.py freeze --date D appends one entry per wide-early leg of date D not yet frozen (kind H or WE_other), with the early snapshot time, ask, bid, cal_p, stratum, 20 R and 20 R_we twin refs, pool hash and an entry hash. It is incremental, so rerunning adds only newly eligible legs; an entry never changes. A leg whose tip has passed is recorded as too_late and not scored. The earliest >= 18h snapshot of a leg cannot change after it is logged, so incremental freezing is equivalent to one freeze. Best run: each cycle for D = today and D = tomorrow (PT); the last tracker snapshot useful for tomorrow's slate is the 9:05 PM one.
python3 exp224_tworegime.py score writes a state row per run to exp224_tworegime_log.jsonl, and the one look to exp224_tworegime_LOOK.json when the trigger is met.

## Retro (Dec 2-8 tracker log plus results; descriptive)
Unique wide-early legs per day, e at the ask with game- and date-clustered CIs for: ALL early, WE_all, WE by edge bucket (<0, 0-3pp, >= 3pp = H), early non-wide, early non-wide with edge >= 3pp, H by sport/market; H - R, H - R_we, H - R_np, P and H - P; the #233 rows-versus-unique-legs count; and the cal_p versus model_p equality count.

## Queue only (not built here)
V-294a NHL points split; V-294b early-entry CLV by arm on the 263 ledger (CLV is not a selection-skill proxy, so it is context only); V-293c deterministic highest-ask twin vs random twin (see the exp224 addendum if built).
