# Round 576 preregistration — zero-refit real-ask shadow validation of engine/shadow_fixes.py on the newly settled Dec 27, 2026 PT forward-tracker slice

**Written:** 2026-12-28 ~04:55 PT (round 576 start), after metadata-only preflight and before scoring any Dec 27 outcome metric for this cohort.
**New sample id:** `shadow_fixes_post_dec27_2026` (3 looks, closed)
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (3) / priority queue (a) — prospective post-Dec-18 real-ask shadow validation of the frozen `engine/shadow_fixes.py` rules, on the fresh never-scored settled Dec 27, 2026 PT forward-tracker slice (round-575 lead).

## Queue assignment check (before scoring)

- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same status as rounds 552–575; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no newly established eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh was already written under `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` (reproduces the verified 5,020-side / 2,304-hit / 16-game table; 0 newly scored sides); this round does not reopen it.
- **P1** is locked **BLOCKED** and is **not** picked. **P2–P6** are DONE, BLOCKED or time-gated. CURRENT 4/5/6/8/13/14/15/19 are DONE, BLOCKED or time-gated.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **Fresh settled real-Kalshi slice is now scoreable.** `research/forward_tracker/log.jsonl` (mtime 2026-12-27 17:11 PT) holds 7,568 `26DEC27` pregame quote rows; `research/forward_tracker/results.jsonl` (mtime 2026-12-28 02:08 PT) now holds **1,578 `26DEC27` settled tickers** (1,507 `finalized` binary yes/no + 71 `void`/`scalar`). No earlier round scored any 2026-12-27 PT leg (rounds 569–575 recorded the slice as unsettled; no `shadow_fixes_post_dec27_2026` rows in `LOOK_LEDGER.jsonl`), so overlap with prior scored panels is **0 by date construction**. `chalk_capture/data/settled.jsonl` still has 0 `26DEC27` lines.
- `research/model_continuous/round_576/` had no earlier PREREG / REPORT / script work (only `PROMPT.md`, `freebuff_prompt.txt`, `pid`, `freebuff.log`); nothing was left to finish.

## Hypothesis and strongest counterargument

The frozen MR-60 / round-532 / round-539 / round-549 / round-551 shadow evaluation found no stable real-ask edge: FBQ-188/202 and FBQ-029 do not beat the live served `model_p` out of sample, round 549 replicated FBQ-029 NBA harm (+0.002230 Brier, Holm p 0.00774), and ROI at ask+fee is negative. This round asks whether the same **zero-refit** shadow rules replicate on the next fresh settled slice (Dec 27 PT), now NBA props + NHL player points again (19 games: 12 NBA, 7 NHL).

**Strongest counterargument (lead):** these legs settled on 2026-12-27 PT **before** this preregistration was written (2026-12-28 ~04:55 PT), so this is an **exposed** real-Kalshi diagnostic, not held-out OOS and not prospective. It is **one PT date**, 19 games (12 game clusters NBA, 7 NHL), tracker-selected legs only (not the full board), asks are recorded forward-tracker pregame quotes, not fills. Game-cluster bootstrap with 7 clusters (NHL) is unstable; date-cluster CIs are null (1 date). A positive or negative result is stability (or harm) of a shadow calibration/filter on an exposed date, never a demonstrated real-ask edge.

## Frozen cohort and selection (identical to rounds 532 / 539 / 549, with settlement from official results.jsonl)

Sources (read-only, on disk; no live DB/API, no writes outside this round folder and the look ledger):
- `research/forward_tracker/log.jsonl` (read line-by-line; only rows whose ticker contains `26DEC27` are parsed).
- `research/forward_tracker/results.jsonl` (settlement only; `26DEC27` tickers).
- `data/raw/grading/espn_nba_*.json` / `espn_nhl_*.json` (10 of the 19 games have grading files on disk; used only to cross-validate the results.jsonl settlement rule, disclosed below).
- `research/runpod_gpu/batch14_build/data/fs_nba_base.parquet` (sha256 `c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07`; seasons 2023-24..2025-26 only) for the frozen historical GH-008 gate fit (run off-box on Agent37; no Dec 2026 refit).
- `engine/shadow_fixes.py` (unchanged since MR-60 commit `fdf0371c4`).

Selection:
1. Log rows with `src` not starting with `import`; ticker present; `side` in `{yes, no}`; non-null `ask` and `model_p` with `0 < ask < 1`, `0 < model_p < 1`; skip `logged_at > tip`; keep the **last pre-tip row by `logged_at` per `(ticker, side)`**.
2. Date filter: PT tip date `tip[:10] == 2026-12-27`.
3. Settlement from `results.jsonl`: `status == "finalized"` and `result in {"yes", "no"}` → `settled_yes = 1` for `yes`, `0` for `no`; `y = 1` iff settled YES result == chosen side. Tickers with `result == "scalar"` / `status == "void"` (non-binary DNP/scalar settlements) are **excluded** as non-binary void/scalar legs, not treated as NO.
4. Validation against the ESPN box-score rule (round 549 rule: NBA points PTS, rebounds REB, assists AST, threes leading number of `3PT`; NHL player points G + A; YES iff stat ≥ threshold) on the 10 of 19 games that have completed grading files on disk; any mismatch is disclosed in REPORT.md.

**Metadata-only preflight (no outcome metric computed):**
- 7,568 valid pre-tip log rows → **1,583** dedup `(ticker, side)` legs, **1,578** unique tickers, all tip PT date **2026-12-27**, **19** games (12 NBA, 7 NHL).
- **5 tickers have both `yes` and `no` sides logged at the same `logged_at`** (KXNBAAST-26DEC27PHILAC-LACMSTRUSSF-2/-4/-6, LACKSANDERS4-2/-4; 10 legs); the frozen per-`(ticker, side)` selection keeps both as separate legs (disclosed).
- **71 legs on 71 `void`/`scalar` tickers excluded** (NBA only: points 20, rebounds 19, assists 14, threes 18) → **1,512 settled binary legs / 1,507 unique tickers / 19 games / 1 date**:
  - NBA 1,349 (points 353, rebounds 387, assists 275, threes 334);
  - NHL player_points 163;
  - sides NO 1,008 / YES 504; ask 0.43–0.99; `model_p` 0.0681–0.9499; `model_p >= 0.80`: **865** (all in 0.80–0.99), `>= 0.90`: 299, `>= 0.95`: **0**.
- **Disclosure:** during the metadata-only preflight the settlement label counts were tallied (1,507 finalized tickers: 904 `no` / 608 `yes`; 71 void/scalar) to confirm coverage. No shadow rule prediction, hit rate, Brier, log-loss or ΔBrier was computed against them before this PREREG.

## Fixed contrasts and metrics (zero refit; identical to round 532 / 539 / 549 / 551)

Evaluate the frozen MR-60 shadow fixes on this slice only:
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99% (per sport and pooled) vs live `model_p`.
- **FBQ-029** static per-sport shadow calibration (`mode="joint"`) vs live `model_p`, NBA and NHL.
- **GH-008** NBA ast/reb (and pts/tpm) Venn-Abers conformal gate fitted only on `fs_nba_base.parquet` 2023-24..2025-26; bands `p>=0.95`, `0.90<=p<0.95`, overall; unfiltered vs gated (ceil and continuous fee modes); pooled ast+reb.
- **GH-010** NCAAB zero-refit transfer (expected 0 rows; registered as n=0 descriptive only).
- **FBQ-191** +5pp inverse adverse-selection veto (kept vs vetoed, pooled and by sport).
- **FBQ-048** date-latent copula pseudo-tickets (single date; descriptive only).
- **FBQ-190** NBA same-player pts+tpm main-line OO/UU empirical lift (descriptive).
- **FBQ-197** Venn-Abers width q80 fallback on NBA `p>=0.80` (descriptive).
- Blocked items unchanged (FBQ-092/106/107/112/128/134/159/196).

Metrics: Brier, log loss, ΔBrier and ΔLL (shadow − live `model_p`; positive = shadow worse), hit, mean ask, mean model, ROI and mean PnL at Kalshi ceil fee, 2,000-draw **game-cluster** bootstrap 95% CIs (seed 20261222), raw normal-approx p as in round 532, Holm across the 3 registered looks.

## Registered looks (3; all exposed real-Kalshi) — new sample `shadow_fixes_post_dec27_2026`

Capacity checked before scoring: `look_ledger.look_count('shadow_fixes_post_dec27_2026')` = **0**; `check_planned_looks({'shadow_fixes_post_dec27_2026': 3})` = existing 0 / planned 3 / remaining 3.

1. `fbq188_pooled_p080_099_dBrier_vs_model` — all sports pooled, `0.80 <= model_p <= 0.99`, ΔBrier (FBQ-188/202 shadow − live model); expected n=865.
2. `fbq029_nba_all_dBrier_vs_model` — all settled NBA legs, ΔBrier (FBQ-029 NBA shadow − live model); expected n=1,349.
3. `fbq029_nhl_all_dBrier_vs_model` — all settled NHL player-points legs, ΔBrier (FBQ-029 NHL shadow − live model); expected n=163.

If a registered look has n=0, register it with null effect/CI and n=0. Register the 3 rows under `shadow_fixes_post_dec27_2026` in `research/model_continuous/LOOK_LEDGER.jsonl` after scoring.

## Decision rule

- **No promotion, no production change, no model edit regardless of sign.** This is a frozen-rule replication check on a new exposed slice; report stability vs rounds 532/539/549/551 side by side.
- `exposed_n = 1512`, `prospective_n = 0`, `held-out OOS = 0`, `clock snapshots = 0`.
- Paper only. No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status lines, the look ledger and the backlog append.
- **Off-box compute (CoS-108):** extraction is a light read-only merge written to `research/model_continuous/round_576/legs_dec27.csv`; the shadow scoring and the independent verification run on Agent37 via `research/model_researcher/cos108_offload.sh`. No heavy job runs locally.
- **Verification:** an independent `verify_round576.py` (run on Agent37) re-derives cohort counts, settlement arithmetic, registered look effects/CIs/Holm values, descriptive means/ROI and ledger rows from the saved `legs_dec27.csv` + `result.json`; all checks must PASS.
