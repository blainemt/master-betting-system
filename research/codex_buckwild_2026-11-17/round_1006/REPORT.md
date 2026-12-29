# Head coach: R1005 improved the rules evidence but left the scoreboard empty

R1005 correctly refused to score R281 without contract and seal clearance, but provenance alone did not produce an economic result. R1004 and R1002 likewise protected the tests without finishing them; R1001's one-date NHL totals were descriptive, with no issued model forecast. The pattern across the prior film is too many registrations, exposed replays, indefinite waits and unverified price/settlement assumptions. Drill actual native-price OOS comparisons and stop trusting uncertainty until physical games are correctly identified.

## Fabricated-data test: a game-cluster interval can be invented from one game

The [preregistration](PREREG.md) was committed as `4cc1395b6` before executing the diagnostic. The highest-priority new college price study was not opened because R223 is sealed and there are already multiple unscored college cohorts. The selected auxiliary test used four **entirely invented** two-row NBA point-prop cases, deterministic stub calibration and fee, and the existing disabled `scripts/paper_gate_reliability.py`. No actual game outcome or quote was read for this test. Reproduce with `python3 -B research/codex_buckwild_2026-11-17/round_1006/check_clusters.py`; [results](cluster_check.json).

| Case | Physical games defined by fixture | Reported game clusters | Reported game-cluster 95% CI? |
|---|---:|---:|---|
| Same game, missing candidate event IDs, player-specific ticker event suffixes | 1 | 2 | Yes |
| Same game, shared explicit physical-game ID | 1 | 1 | No |
| Different games, distinct explicit game IDs | 2 | 2 | Yes |
| Same game, supplied player-specific event IDs | 1 | 2 | Yes |

The code falls back to `ticker.split('-')[1]` when candidate `event_id` is absent, then accepts any supplied event ID as a physical-game key. The program bootstraps whenever there are at least two resulting keys. If player-specific suffixes or event IDs actually occur, the counted clusters can exceed independent physical games and a reported interval can be misleading. The synthetic same-game example produces a degenerate `[0.58, 0.58]` interval where the same data with a shared game ID correctly produce no interval. This does **not** establish frequency in real records or quantify actual confidence-interval distortion. The shared monitor is currently fail-closed before mixed-source ingestion and the paper extension is disabled; neither was altered or run on real inputs.

The fix needs a validated, unambiguous physical-game join from permitted pregame metadata. Until then, suppress game counts and clustered intervals for any unverified identity rather than trimming ticker strings heuristically; preserve and report missing/ambiguous coverage. Before enabling the monitor, independently clear every input source against all active seals, then test same-game different-player, doubleheader, ambiguous team code, cross-sport and missing-identity cases. The similar `game_of` fallback used by the real-ticket loader is a separate risk requiring its own source-safe investigation; this synthetic test does not measure its real prevalence. The existing shared monitor has another worker's uncommitted seal guard, which was preserved.

## Real-price cohorts and scoreboard

R281 is formally **WAITING**: historic rule applicability, identity, common actual expiration/correction semantics, full-cohort finality and disjointness from sealed studies remain unresolved. R790 is formally **WAITING** through Dec 3 noon PT and all its original gates. Neither waiting report is a score, closure or retirement. This round opens zero new economic cohorts and scores zero settled cohorts; it therefore satisfies the numerical close-as-many-as-open constraint but **does not fulfill the real-price main-test objective**. No promotion or newly established edge follows. [Scoreboard entry](SCOREBOARD_ENTRY.md) carries the previously published sport/market calibration, model and ask log loss, and hypothetical ask-plus-fee-proxy ROI. The selected, exposed, incomplete aggregate has model/ask log loss **0.39956 / 0.37802** and hypothetical ROI **−0.80%**, not independent OOS or verified execution. **Live-tier only, understates historical loss (−$2.8k lifetime).**

Round-built ≥750x tickets / authenticated maker payouts / proven positive EV / newly settled priced tickets / hits: **0 / 0 / 0 / 0 / 0**. Day-wide count, calibrated joint, payout-implied chance and fill haircut are unknown. Gross break-even before costs is **0.133333% at 750x** and **0.100000% at 1000x**. No 99%-versus-50% executable opportunity was shown.

## Film, limits and disk

A path/NUL/content/NUL byte-stream pass read **903** available direct numbered prior reports through R1005 (4,620,416 bytes; SHA-256 `5bbc442fe30f8aa49fa20fc0eecc211791af18888af272c70518941c5b593eb5`). The [R1002 prior-round index](../round_1002/PRIOR_ROUND_REVIEW.md) is mechanical coaching triage through R1001, supplemented by the critique above; this is not a substantive independent scientific review of every prior round. Missing reports cannot be reviewed. A full regrade, fresh independently authenticated OOS calibration, daily grader repair, complete maturity census and profitable maker-priced 750x system remain unfinished. No sealed outcomes were opened; no independent R119 schedule audit was invented.

Free space fluctuated from **22 GiB to 7.8 GiB**, below 25 GiB. The only completed round-owned fixtures occupy about **68 KiB**; compressing copies without deleting originals cannot reclaim meaningful space. The active loop log and other workers' files were left untouched. No files deleted; no bets, orders, RFQs, tickets, portfolio API calls, pushes or protected-service changes.

VERDICT_SUMMARY: Synthetic test confirms physical-game cluster integrity failure under player-specific keys; real-world prevalence unknown, monitor remains disabled. R281/R790 WAITING; zero new economic scores, cohorts, promotions or authenticated payouts.
