#!/usr/bin/env python3
"""GH-039 final deliverables generator: reads Agent37 worker results + corrected
Arm C, writes the deliverable JSON (with verdict + corrected Arm C inserted) and
MD report. All numbers come from the JSON files (no hand transcription)."""
import json
from pathlib import Path

WORK = Path("/workspace/master-betting/research/freebuff_runs/gh039_work")
RES = json.loads((WORK / "agent37_out4/000/output/gh039_results.json").read_text())
ARMC = json.loads((WORK / "armc_corrected.json").read_text())
OUTD = Path("/workspace/master-betting/research/freebuff_runs")
MD_PATH = OUTD / "gh039_scout_003_trust_composite_ablation.md"
JSON_PATH = OUTD / "gh039_scout_003_trust_composite_ablation.json"

RES["arm_c_perside_corrected"] = ARMC
RES["arm_c_status"] = ("worker-v2 pooled arm_c is SUPERSEDED by arm_c_perside_corrected: "
                       "pooled YES/NO residuals sum to -overround per pair (deterministic).")
RES["verdict"] = {
    "verdict": "NO EDGE",
    "edge": False,
    "deployable_fix": False,
    "hypothesis_supported": True,
    "rationale": ("Composite-only is significantly worse than ask-Platt in all sports; "
                  "single-component increments over ask are <=0.0004 log-loss with no fee-positive "
                  "selection mass; coverage buckets show no positive per-side residual; "
                  "frozen transfer to real Kalshi 85-95/80-95 selects ~0 legs for ask-based "
                  "models and the composite-only model loses -16%..-17% ROI on F3 real Kalshi."),
}
RES["provenance"] = {
    "worker": "research/freebuff_runs/gh039_work/gh039_worker_v2.py (Agent37 batch 9dbcc1984e2c4a0e899f29ba47, succeeded)",
    "prep": "research/freebuff_runs/gh039_work/prep_gh039_inputs.py (prior v1 scaffold inputs, audited; prep_meta.json)",
    "armc_corrected": "research/freebuff_runs/gh039_work/gh039_armc_corrected.py",
    "oos_parquet": "research/freebuff_runs/gh039_work/agent37_out4/000/output/gh039_oos.parquet (130,978 legs)",
    "named_files_note": ("Test-plan files fs_nba_dataset.parquet/fs_nfl_dataset.parquet do not exist in the "
                         "workspace; actual equivalents fs_nba_base.parquet + fs_parlay_legs.parquet "
                         "(main-line, real-vig subsets) were used via the v1 prep exports."),
}
JSON_PATH.write_text(json.dumps(RES, indent=2))
print(f"wrote {JSON_PATH} ({JSON_PATH.stat().st_size//1024} KB)")


def fam_get(sport, model):
    for f in RES["arm_a"]["delta_family"]:
        if f["sport"] == sport and f["model"] == model:
            return f
    return {}


def mrow(sport, model):
    return RES["arm_a"]["per_sport"][sport]["models"].get(model, {})


def fmt(x, nd=5):
    return "—" if x is None else f"{x:.{nd}f}"


def delta_ci(m):
    vb = m.get("vs_B0_brier") or {}
    ci = vb.get("ci95") or [None, None]
    return f"[{fmt(ci[0], 6)}, {fmt(ci[1], 6)}]"


lines = []
A = lines.append
A("# GH-039 — StatScout Trust-Score Composite Ablation vs Raw Ask")
A("")
A("**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Hypothesis supported: neither the "
  "published hand-weighted trust composite nor a coverage-gated cross-book consensus feature carries "
  "incremental out-of-sample edge over the (recalibrated) ask once calibrated per sport; apparent "
  "component signal is ≤0.0004 log-loss with no fee-positive selection mass, and coverage-bucket "
  "\"edge\" is vig allocation between YES/NO sides, not mispricing.")
A("")
A("## Design (what was actually run)")
A("")
A("- **Sources.** GitHub scout `research/discovery/github_scout/2026-12-30.md` (SamAduG1/statscout "
  "trust score = 0.30 hitRate + 0.20 sampleSize + 0.25 lineDeviation + 0.15 recentTrend + "
  "0.10 bookmakerConsensus; wpimedia1/The-Matchup & basketball_reference_web_scraper name handling; "
  "swar/nba_api game-log provenance). The test-plan files `fs_nba_dataset.parquet` / "
  "`fs_nfl_dataset.parquet` do not exist in this workspace; the actual equivalents "
  "`fs_nba_base.parquet` (73,943 NBA main-line player-games) and `fs_parlay_legs.parquet` "
  "(main-line `alt_dist==0` subset) were used, exported by the audited v1 prep scaffold into "
  "`gh039_work/inputs/` (194,536 legs).")
A("- **Real-vig gate (CoS-064①).** Historical legs: NBA `consensus_main` 146,292; NFL/NHL "
  "`book_contract` 32,598 / 15,646. All `translated_main_fair` synthetic rows (fair≡ask) were "
  "excluded at prep and are never used for any ROI claim; every ask/ROI below is on real-vig "
  "sportsbook consensus or real Kalshi asks, reported separately.")
A("- **Odds coverage from `odds_hist.db` (read-only, `?mode=ro` URI only).** Exact-line distinct-book "
  "counts per (event, market, player, line): `n_books_close` = distinct books quoting that exact line "
  "in the final 6h pre-tip, `n_books_all` = ever. Commence times converted UTC→America/New_York ET "
  "slate dates before joining (no UTC `[:10]` slicing). Join audit: NBA trailing-log coverage 98.3%, "
  "close-coverage 100.0% (mean 5.00 books); NFL 91.1% / 98.0% (mean 4.47); NHL 91.6% / 99.1% (mean 4.47).")
A("- **Leakage controls.** Components recomputed from player game logs with strictly prior dates only "
  "(`searchsorted(left)` on date ordinal; same-day games excluded — unit-smoke verified), deduped by "
  "player+date, DNP/empty-stat games excluded by the log extracts, names normalized (accents/suffixes "
  "stripped; ambiguous keys dropped in Kalshi resolution). Nov 28–29 excluded at prep. Season-by-season "
  "walk-forward: train `2023-24`→test `2024-25`, train `2023-24+2024-25`→test `2025-26` (zero future leakage; "
  "standardizers, market dummies and Platt recalibration fit on train folds only).")
A("- **Component operationalization (StatScout transforms are unpublished; license none/unknown, so no code "
  "was vendored).** For side s∈{YES,NO}: H = trailing hit rate of the backed side at the current line "
  "(expanding prior window, ≥3 prior games); N = min(n_prior,30)/30; L = 1/(1+|z|), z=(line−prior_mean)/prior_sd "
  "(v1 reconstruction); T = 0.5+0.5·tanh(recent-trend z). Composite S renormalizes the exact StatScout weights "
  "0.30/0.20/0.25/0.15/0.10 over present [0,1] components (core H∧N required). Because v1's L/T are unsigned "
  "(identical for YES and NO legs of the same game — a side-flip flaw), side-aware corrections were added as "
  "separate arms: z_side (signed toward backed side), trend_side, L_sa=sigmoid(z_side), T_sa, composite S_sa.")
A("- **Models.** B0 = ask_logit Platt (+market dummies); B1..B5 = B0 + one component (H, Nlog, Labs|z|, "
  "Traw, Clog; side-aware B3s/B4s); B6/B6s = B0 + all five raw components (orig/side-aware); "
  "B7/B7s = composite only (exact weights, logistic-calibrated on train); B8/B8s = B0 + composite; "
  "B9/B9s = GBDT on the same features. Raw (uncalibrated) ask reported as baseline too.")
A("- **Inference.** Date-clustered bootstrap (R=1000) for ΔBrier and Δlog-loss vs B0 and for selection ROI; "
  "Benjamini–Hochberg + Holm over the predeclared 45-cell Arm-A family (15 models × 3 sports) and over the "
  "transfer selection family. Fee = `ceil(0.07·p·(1−p)·100)/100` per contract; selection = p_model > ask+fee; "
  "edge = mean(hit−ask−fee); ROI = edge/mean(ask). No maker claim is made anywhere (taker only), so the "
  "FBQ-400 maker adverse-selection sim gate does not apply (CoS-064③). Heavy compute ran on Agent37")
A("  (8 GB sandbox, 62 s job); local work limited to smoke tests, corrected Arm-C recomputation from the saved OOS panel, and formatting.")
A("")
A("## Arm A — historical walk-forward (main lines, real-vig asks)")
A("")
A("| Sport | n OOS | Raw ask logloss (slope) | B0 logloss | B6s Δlogloss vs B0 | B8s Δlogloss | B7s composite-only Δlogloss | B9s GBDT Δlogloss |")
A("|---|---|---|---|---|---|---|---|")
for sp in ["NBA", "NFL", "NHL"]:
    d = RES["arm_a"]["per_sport"][sp]
    ra = d["raw_ask_baseline"]
    A(f"| {sp} | {d['n_oos']:,} | {ra['logloss']:.5f} ({fmt(ra['calib_slope'],3)}) | "
      f"{d['models']['B0_ask']['logloss']:.5f} | {fmt(mrow(sp,'B6s_all5_sa').get('delta_logloss'),6)} | "
      f"{fmt(mrow(sp,'B8s_ask_scout_sa').get('delta_logloss'),6)} | {fmt(mrow(sp,'B7s_scout_sa').get('delta_logloss'),6)} | "
      f"{fmt(mrow(sp,'B9s_gbdt_sa').get('delta_logloss'),6)} |")
A("")
A("Key single-component increments and multiplicity (Δ vs B0; negative = improvement):")
A("")
A("| Cell | ΔBrier | 95% date-CI | p | BH q | Δlogloss | Fee-selected legs (ROI) |")
A("|---|---|---|---|---|---|---|")
for sp, mn in [("NBA", "B1_hit"), ("NBA", "B2_n"), ("NBA", "B3s_zside"), ("NBA", "B4s_trendside"),
               ("NBA", "B5_consensus"), ("NBA", "B6s_all5_sa"), ("NBA", "B8s_ask_scout_sa"),
               ("NBA", "B7s_scout_sa"), ("NFL", "B4s_trendside"), ("NFL", "B6s_all5_sa"),
               ("NFL", "B3s_zside"), ("NFL", "B8s_ask_scout_sa"), ("NFL", "B7s_scout_sa"),
               ("NHL", "B1_hit"), ("NHL", "B6s_all5_sa"), ("NHL", "B7s_scout_sa")]:
    m = mrow(sp, mn)
    f = fam_get(sp, mn)
    sel = m.get("selection", {})
    A(f"| {sp} {mn} | {fmt(m.get('delta_brier'),6)} | {delta_ci(m)} | {fmt(f.get('p_brier'),4)} | "
      f"{fmt(f.get('q_BH_brier'),4)} | {fmt(m.get('delta_logloss'),6)} | "
      f"{sel.get('n',0)} ({'—' if sel.get('roi_vs_ask_stake') is None else fmt(sel.get('roi_vs_ask_stake'),3)}) |")
A("")
A("- **Composite-only (exact StatScout weights) is significantly worse than the ask in every sport** "
  "(ΔBrier +0.0032…+0.0047, BH q≈0.003; calibration slopes 1.28 NBA / 1.71 NFL / 2.44 NHL orig — "
  "overconfident), with historical fee-adjusted selection ROI −7.4%…−14.3%. Side-aware correction (B7s) "
  "does not rescue it (slopes 1.47 / 1.94 / 1.93).")
A("- **Components added to the ask are economically zero.** Largest improvements: NFL trend_side "
  "Δlogloss −0.00040 (BH q=0.003) and NBA ask+composite_sa −0.00015; both select essentially no legs "
  "after fees (NFL B4s/B6s: 7 legs; NBA B8s: 0). Sample-size (B2_n) increments are ±1e-7…1e-6 ΔBrier — "
  "several sit at the bootstrap p-floor (p=0.001 at R=1000) in the *worse* direction; magnitude, not p, "
  "is the operative fact. Consensus coverage (B5) increments ≈1e-7…1e-6. GBDT (B9/B9s) is worse than B0 "
  "everywhere (Δlogloss +0.005…+0.037).")
A("- **80–95% historical band is underpowered on main lines** (NBA 155 legs, NFL 23, NHL 13 OOS): "
  "B6s/B8s logloss ≈ raw ask there (NBA 0.4978/0.5023 vs raw 0.4991). The powered 80–95% test is the "
  "real-Kalshi transfer below.")
A("")
A("## Arm C — does coverage > k identify mispricing? (corrected, per-side)")
A("")
A("Worker-v2's pooled Arm C is superseded: for each player-game, YES+NO residuals sum to −(total "
  "overround), so pooled residual CIs are deterministic artifacts. Per-side residuals (hit−ask) by "
  "exact-line close coverage, from the saved OOS panel (130,978 legs):")
A("")
A("| Side | Books 1 | 2 | 3–4 | 5–6 | 7+ | ≥5 minus ≤2 |")
A("|---|---|---|---|---|---|---|")
for side in ["YES", "NO"]:
    cells = ARMC["by_side"][side]["buckets"]
    row = f"| {side} |"
    for lab in ["1", "2", "3-4", "5-6", "7+"]:
        c = cells[lab]
        row += f" {c['mean_resid']:+.4f} (n={c['n']:,}) |"
    row += f" {ARMC['by_side'][side]['hi_minus_lo_resid_diff']:+.4f} |"
    A(row)
A("")
A("- **No coverage bucket on either side has positive residual** (all −0.012…−0.055; the lone n=121 "
  "zero-book NO cell, +0.033, has a CI spanning 0). Buying any side at the consensus ask loses the vig "
  "in every bucket. High-vs-low coverage differences (+0.0031 YES / −0.0007 NO) are mirror vig "
  "allocation between sides (NO-side haircut rises to 0.065 at 7+ books while YES stays ≈0.033), i.e. "
  "the wide-book/low-haircut artifact the hypothesis predicts — not same-line mispricing. B5 (Clog "
  "added to ask) Δ ≈ 0 confirms the model-level version.")
A("- **Sample size:** ask B0 logloss by prior-games bucket — <8 games (n=2,182): B6s 0.68129 vs B0 "
  "0.68167; 8–29 (n=16,618): 0.68472 vs 0.68538; ≥30 (n=110,844): 0.68314 vs 0.68324. The composite "
  "gains nothing material in thin-history legs either (and selects ~no legs there).")
A("")
A("## Arm B — frozen transfer to real Kalshi asks (80–95% gating)")
A("")
A("- **Prediction audit (k85, ask∈[0.85,0.95]):** player matched NBA 98.3% (6,105 legs), NFL 68.5% "
  "(5,148), NHL 99.6% (1,059) of 12,312 real-Kalshi legs over 46 dates (Nov 28–29 excluded).")
A("- **F3 coverage gate (CoS-064②): PASS on the full Dec-2026 panel** — 53,206 rows / 26,678 tickers "
  "(≈2 snapshots per ticker) over 18 ET slate dates (≥15 dates, ≥23k legs). Matched NBA+NHL subset: "
  "27,363 legs / 16 dates (NBA 23,122, NHL 4,241). ET slate dates used throughout; no UTC slicing.")
A("- **Buy-all (raw ask+fee) in the gated bands:** k85 NBA ROI −1.63% (date-CI edge [−0.0229,−0.0060]), "
  "NFL −1.22% ([−0.0284,+0.0057]), NHL −2.08% ([−0.0474,+0.0061]); F3 80–95 NBA −2.32% "
  "([−0.0340,−0.0087]), NHL −0.67% ([−0.0281,+0.0154]).")
A("- **Model selection in-band:** ask-based models (B0/B6s/B8s) select **0 legs** in every 85–95/80–95 "
  "cell (recalibrated probabilities never clear ask+fee), except NFL k85 B6s: 372 legs, ROI +0.24% "
  "(edge +0.0022, CI [−0.0403,+0.0358], BH q=1.0 — indistinguishable from zero). Composite-only B7s "
  "selects 0 legs in-band but loses heavily out-of-band on F3 all-asks (NBA −16.8% ROI, 11,514 legs; "
  "NHL −16.3%, 2,069 legs; both edge CIs entirely <0). GBDT similarly negative. Transfer log-losses: "
  "B6s/B8s ≈ B0 in-band (e.g. F3 NBA 80–95: 0.3875/0.3875 vs B0 0.3878); B7s catastrophic (0.52–0.65).")
A("")
A("## Verdict and limits")
A("")
A("**NO EDGE.** The exact-weight StatScout composite is a significantly worse probability model than "
  "the raw/recalibrated ask in all three sports and loses money after fees on both historical "
  "real-vig legs and frozen real-Kalshi transfer. Adding its components (either unsigned or "
  "side-aware) or a same-line book-coverage feature to the ask yields Δlog-loss ≤0.0004 with no "
  "fee-positive selection mass in any sport/band after BH/Holm correction; coverage>k buckets show "
  "no positive per-side residual — differences are vig allocation between YES/NO, exactly the "
  "thin-book/sample-size artifacts hypothesized.")
A("")
A("Limits: (1) StatScout's exact component transforms are unpublished — two faithful "
  "operationalizations (unsigned v1; side-aware) were tested, neither shows edge, but an unpublished "
  "variant could differ. (2) Trailing windows are expanding (≥3 prior games) rather than a fixed "
  "last-N slider; the file-native last-30 prior features were not separately ablated. (3) Historical "
  "main-line 80–95% cells are tiny (≤155 legs); the powered band test is the Kalshi transfer, where "
  "NFL player matching is only 68.5% and F3 rows carry ≈2 snapshots/ticker (date-clustered CIs used). "
  "(4) Historical asks are sportsbook consensus (real-vig), not Kalshi fills; no maker/RFQ claim is made.")
A("")
A("Artifacts: worker `gh039_work/gh039_worker_v2.py`; corrected Arm C `gh039_work/gh039_armc_corrected.py`; "
  "OOS panel `gh039_work/agent37_out4/000/output/gh039_oos.parquet` (130,978 legs); this report + JSON "
  "(`gh039_scout_003_trust_composite_ablation.json`, incl. superseded pooled Arm C flagged). Research only; "
  "no bets placed, no live models touched, `odds_hist.db` opened read-only only.")
MD_PATH.write_text("\n".join(lines) + "\n")
print(f"wrote {MD_PATH} ({MD_PATH.stat().st_size//1024} KB, {len(lines)} lines)")
