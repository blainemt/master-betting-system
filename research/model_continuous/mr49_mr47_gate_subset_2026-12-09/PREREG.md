# MR-49 PREREG — MR-47 gate-subset recheck (Blindspots pass 111, 65125244a)
Written Dec 9 2026 ~10:00 PM PT, committed BEFORE my own computation on F_legs.csv. Paper only. No production code, gate or calibrator is changed.

## Disclosure
- I have read Blindspots pass 111 and its table (gate replica 12 legs / 9 games, anch−ladder +2.88pp [+2.08, +3.48], all F_legs −6.44pp, same-band rejected −7.47pp, listed legs VCU41 DUKE50 DUKE45 HP46 HP41 ASU37 WASH37 DEP47 MICH22 MARQ50 XAV49 XAV44). I have not recomputed any of it. Its CI used seed 1; I use the project seed 20261203, so CI endpoints may differ slightly. Point estimates must match exactly or I report the difference.
- I read gate09.py (research/live_snipe/dec09_hp/gate09.py) before registering. Its rule over fw_pool.json: src=='model'; 0.85 ≤ ask < 0.95; pre > ask; pre ≤ ask + 0.05; drop CBB total YES/over; keep ONE rung per ladder (key = (series, game); highest pre, ties higher ask); at most 2 legs per game. Upstream, fwpool.py/GATE3 additionally drops model legs with ask < 0.78 and pre < ask − 0.03. The real DEC09A builder (pp4.py) took the 7 legs in fw_pool_g.json (I verify this in MR-48). MR-47's p_anch is the in-memory market_anchor.apply value; the pool's own `pre` is the recorded anchored p. I compare the two on Dec 9 legs.

## Data
research/model_continuous/mr47_cbb_blowout_spread_no_2026-12-09/F_legs.csv exactly as committed (89 rows, 62 games, src book 64 / fit 25). Columns used: gid (cluster), t, ask, p_pre, p_anch, p_ladder, mid, y (NO outcome), X, S, S_fit, sd_fit, margin, pool. Rows with empty y or p_ladder dropped (expected 0). MR-47's registered F1 population = 51 NO legs / 45 games (src=book, X − S ≥ 15) is rebuilt from F_legs by: src=='book' and X − |S| ≥ 15 ... I report whether I reproduce 51/45; if not I say so.

## Rows (registered definitions)
- **GATE12 (primary)**: 0.85 ≤ ask < 0.95 and ask < p_anch ≤ ask + 0.05 (Blindspots/gate09 numeric conditions on p_anch).
- **GATE_REAL (secondary)**: GATE12 plus gate09's one-rung-per-game dedupe (highest p_anch, ties higher ask) and ≤2 legs per game. The F_legs file contains only the NO spread legs in the |X−S|≥15 family, so the dedupe is a within-F_legs approximation of the real fw_pool dedupe.
- **BAND_REJ**: same ask band, rejected by the gate. **POP**: all F_legs. **F1**: MR-47's registered population.
- **LAD_SEL**: 0.85 ≤ ask < 0.95 and ask < p_ladder ≤ ask + 0.05. **MID_SEL**: same with mid in place of p_ladder.

## Primary test and decision rule (Blindspots' proposal, registered verbatim)
Metric: mean over GATE12 legs of (p_anch − p_ladder), game-clustered bootstrap (resample gid with replacement, B=2000, seed 20261203). Leg-weighted mean is primary (this is Blindspots' method); the game-mean-then-mean-over-games is reported alongside. **Decision rule: if the 2.5th percentile > 0 then "systematic on selected legs", otherwise "not shown systematic on selected legs".** Also report the share of legs and of games with p_anch > p_ladder. The population verdict (F1 −6.98pp [−9.26, −4.86] from MR-47) is independently recomputed.

## Counterargument checks (registered)
1. **Selection by construction.** Same-sign comparators: on LAD_SEL report mean(p_ladder − p_anch); on MID_SEL report mean(p_mid − p_anch) and mean(p_ladder − p_anch); in GATE12 report mean(p_anch − ask) and mean(p_ladder − ask) so that gap = (p_anch − ask) − (p_ladder − ask). The quantity "how much is selection by construction" = the selector-minus-other gap on LAD_SEL (the same selection mechanism applied to the other probability): if it is of similar size to the GATE12 gap, the p_anch>ladder result on GATE12 is mainly the selection rule. Also report a model-free decomposition on GATE12: sd part = Φ((X − S_fit)/11.1734) − p_ladder (anchor sd at the ladder centre) and remainder (centre differences / the cap against p_pre).
2. **Which probability is better on GATE12.** hit, mean ask, mean p_anch, mean p_ladder, mean mid with game-clustered CIs for hit − each; Brier and log loss differences (p_anch vs p_ladder, p_anch vs ask, p_ladder vs ask) with game-clustered CIs, plus the same on POP and BAND_REJ. n=12 outcomes cannot settle it; no promotion claim.
3. **Wider sd.** (a) Share of GATE12 legs with |S_fit| ≥ 15 (the MR-45/MR-47 history regime was |S| ≥ 15 by DK close); (b) recompute the anchored p with the anchor sd replaced by 12.0 and 12.5 at the ladder centre S_fit, p' = min(p_pre, Φ((X−S_fit)/sd')) (an approximation: the production anchor centres on the Kalshi-implied line from yes mids, which equals the S_fit scale in most rows; I report the maximum |p_anch − min(p_pre, Φ((X−S_fit)/11.1734))| to bound the approximation), re-apply the gate on p', and report which GATE12 legs survive and the new mean gap; (c) the history sd-by-|S| result from MR-47 is quoted, not recomputed.

## Verdict scope (decided in advance)
- "Population: not systematic" stands iff the recomputed F1 gap CI upper bound < 0 (it is a below-ladder population).
- "Gated subset systematically above ladder" iff the decision rule passes AND the LAD_SEL mirror gap is materially smaller than the GATE12 gap (< half); if the mirror is comparable, I label the GATE12 result as mostly selection by construction and the placement-relevant claim "model above ladder after the gate" as true but not informative about cost. Confidence labels (high/moderate/low) are stated for each claim. No outcome-based claim on n=12 beyond descriptive.

## Outputs
reproduce.py, results.json, REPORT.md, gate12_legs.csv; MR-49 note in SEGMENT_SCOREBOARD.md. Commit only these paths via git commit --only. Do not touch MR-47's files.
