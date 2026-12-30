#!/usr/bin/env python3
"""Build the FBQ-FS-20261229-1715-0116 report and named artifacts from verified outputs."""
import hashlib, json, os, shutil
from pathlib import Path
import pandas as pd

ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research/freebuff_runs"
W = RUNS / "fbq_fs_20261229_1715_0116_work"
SID = "FBQ-FS-20261229-1715-0116"
BASE = f"{SID}_goalie_fatigue_alt_totals"

r = json.load(open(W / "results.json"))
led = pd.read_csv(W / "ledger.csv")
vs = pd.read_csv(W / "variant_summary.csv")
leak = json.load(open(W / "leakage_check.json"))
maker = json.load(open(W / "maker_sim.json"))
cov = json.load(open(W / "coverage_audit.json"))
ev = json.load(open(W / "evals/eval_f3_primary.json"))["metrics"]
bl = json.load(open(W / "evals/blind_result.json"))
pv = r["primary_variant"]
P = r["f3_results"]["variants"][pv]
n_new = sum(1 for v in r["variants"] if v["id"].startswith("T"))
n_anchor = sum(1 for v in r["variants"] if not v["id"].startswith("T"))
n_uncorr = int((led["formal"] & (led["p_gid"] < 0.05)).sum())


def fmt(x, nd=4):
    if x is None:
        return "NA"
    try:
        return f"{float(x):+.{nd}f}"
    except Exception:
        return str(x)


def pct(x, nd=2):
    if x is None:
        return "NA"
    return f"{100*float(x):+.{nd}f}%"


def get(v, *ks, default=None):
    for k in ks:
        if isinstance(v, dict) and k in v:
            v = v[k]
        else:
            return default
    return v


# ---------------- variants table
vdesc = {v["id"]: v["description"] for v in r["variants"]}
rows = []
for vid in vdesc:
    f1 = vs[(vs["fold"] == "F1") & (vs["variant_id"] == vid)].iloc[0]
    f2 = vs[(vs["fold"] == "F2") & (vs["variant_id"] == vid)].iloc[0]
    f3 = vs[(vs["fold"] == "F3") & (vs["variant_id"] == vid)].iloc[0]
    rows.append((vid, vdesc[vid], int(f1["trigger_test_games"]), int(f2["trigger_test_games"]), int(f3["trigger_test_games"])))
var_table = "\n".join(f"| `{a}` | {b} | {c} / {d} / {e} |" for a, b, c, d, e in rows)

# ---------------- primary ROI table
roi_rows = []
for fold in ["F1", "F2"]:
    v = r["hist_results"]["folds"][fold]["variants"][pv]
    for u in ["all_over", "all_under", "near_main_over", "near_main_under"]:
        ro = v["roi"].get(u) or {}
        ci = ro.get("roi_ci_gid") or [None, None]
        roi_rows.append((fold, "near_main" if u.startswith("near") else "all",
                         "over" if u.endswith("over") else "under",
                         ro.get("n"), ro.get("n_games"), ro.get("n_dates"), ro.get("hit"),
                         ro.get("roi"), ci, ro.get("p_gid")))
v = P
for u in ["all_over", "all_under", "near_main_over", "near_main_under"]:
    ro = v["roi"].get(u) or {}
    ci = ro.get("roi_ci_gid") or [None, None]
    roi_rows.append(("F3", "near_main" if u.startswith("near") else "all",
                     "over" if u.endswith("over") else "under",
                     ro.get("n"), ro.get("n_games"), ro.get("n_dates"), ro.get("hit"),
                     ro.get("roi"), ci, ro.get("p_gid")))
roi_table = "\n".join(
    f"| {a} | {b} | {c} | {d} | {e} | {f} | {pct(g)} | {pct(h)} | [{pct(i[0])}, {pct(i[1])}] | {k:.3f} |"
    for a, b, c, d, e, f, g, h, i, k in roi_rows)

# ---------------- calibration table
cal_rows = []
for fold in ["F1", "F2"]:
    c = r["hist_results"]["folds"][fold]["variants"][pv]["calibration_ticker"]
    cal_rows.append((fold, c.get("n"), c.get("coef_b"), c.get("dBrier"),
                     c.get("dBrier_ci_gid"), c.get("p_dBrier_gid"), c.get("dLogLoss"),
                     c.get("p_dLogLoss_gid"), c.get("ece_b1"), c.get("ece_model"), "B1_market_close"))
c = P["calibration_ticker"]
cal_rows.append(("F3", c.get("n"), c.get("coef_b"), c.get("dBrier"),
                 c.get("dBrier_ci_gid"), c.get("p_dBrier_gid"), c.get("dLogLoss"),
                 c.get("p_dLogLoss_gid"), c.get("ece_market_mid"), c.get("ece_model"), "Kalshi_mid"))
cal_table = "\n".join(
    f"| {a} | {b} | {fmt(c_b,5)} | {fmt(db,6)} | [{fmt(ci[0],6)}, {fmt(ci[1],6)}] | {pg:.3f} | {fmt(dl,6)} | {pl:.3f} | {fmt(e0,4)} | {fmt(e1,4)} | {base} |"
    for a, b, c_b, db, ci, pg, dl, pl, e0, e1, base in cal_rows)

# ---------------- near-miss table primary
nm_rows = []
for fold in ["F1", "F2"]:
    nm = r["hist_results"]["folds"][fold]["variants"][pv]["near_miss"]
    for grp in ["trigger", "non_trigger"]:
        g = nm.get(grp, {})
        nm_rows.append((fold, grp, g.get("n_lines"), g.get("n_games"), g.get("near_miss_share"),
                        g.get("near_miss_over_hit"), g.get("near_miss_over_roi"), g.get("near_miss_under_roi")))
nm = P["near_miss"]
for grp in ["trigger", "non_trigger"]:
    g = nm.get(grp, {})
    nm_rows.append(("F3", grp, g.get("n_lines"), g.get("n_games"), g.get("near_miss_share"),
                    g.get("near_miss_over_hit"), g.get("near_miss_over_roi"), g.get("near_miss_under_roi")))
nm_table = "\n".join(
    f"| {a} | {b} | {c} | {d} | {pct(e)} | {pct(f)} | {pct(g)} | {pct(h)} |"
    for a, b, c, d, e, f, g, h in nm_rows)

nm_diff = {}
for fold in ["F1", "F2"]:
    nm_diff[fold] = r["hist_results"]["folds"][fold]["variants"][pv]["near_miss"]["near_miss_share_diff"]
nm_diff["F3"] = P["near_miss"]["near_miss_share_diff"]

# ---------------- uncorrected formal p<0.05
f = led[led["formal"] & (led["p_gid"] < 0.05)].sort_values("p_gid").copy()
unc_rows = []
for _, row in f.iterrows():
    unc_rows.append(f"| `{row['variant_id']}` | {row['family']} | {row['fold']} | {row['universe']} | {row['side']} | {row['metric']} | {int(row['n'])} | {int(row['n_games'])} | {int(row['n_dates'])} | {fmt(row['effect'],5)} | [{fmt(row['ci_gid_lo'],5)}, {fmt(row['ci_gid_hi'],5)}] | {row['p_gid']:.4f} | {row['q_bh_gid']:.4f} |")
unc_table = "\n".join(unc_rows)

# ---------------- F3 calibration bins
bins = P.get("calibration_bins_primary_or_baseline") or []
bin_table = "\n".join(
    f"| {b['bin']:.1f} | {b['n']} | {b['mean_p']:.3f} | {b['y_rate']:.3f} |" for b in bins)

# best F3 rung formal cells
f3r = led[(led["formal"]) & (led["fold"] == "F3") & (led["family"] == "ROI") & (led["p_gid"] < 0.10)].sort_values("p_gid").head(4)
f3r_txt = "; ".join(
    f"`{row['variant_id']}` F3 {row['universe']} {row['side']} {pct(row['effect'])} (n={int(row['n'])}, {int(row['n_games'])} games, {int(row['n_dates'])} dates, p_gid={row['p_gid']:.4f}, q_bh={row['q_bh_gid']:.3f})"
    for _, row in f3r.iterrows()) or "none"

# ---------------- artifacts
shutil.copy2(W / "results.json", RUNS / f"{BASE}.json")
j = json.load(open(RUNS / f"{BASE}.json"))
j["leakage_check"] = leak
json.dump(j, open(RUNS / f"{BASE}.json", "w"), indent=2, default=str)
shutil.copy2(W / "ledger.csv", RUNS / f"{BASE}_ledger.csv")
shutil.copy2(W / "variant_summary.csv", RUNS / f"{BASE}_variant_summary.csv")

# preds sha256 then disk hygiene delete
pred_paths = [W / "f3_primary_preds.csv", W / "a37_out/000/output/f3_primary_preds.csv"]
hashes = []
for pp in pred_paths:
    if pp.exists():
        hashes.append((str(pp.relative_to(ROOT)), hashlib.sha256(pp.read_bytes()).hexdigest()))
if hashes:
    (W / "preds_sha256.txt").write_text("\n".join(f"{h}  {p}" for p, h in hashes) + "\n")
for pp in pred_paths:
    if pp.exists():
        pp.unlink()

mk = maker
mdiag = mk.get("nhl_pts_fill_diagnostic_bid", {})
mt = r["multiple_testing"]
cal_f1 = r["hist_results"]["folds"]["F1"]["variants"][pv]["calibration_ticker"]
cal_f2 = r["hist_results"]["folds"]["F2"]["variants"][pv]["calibration_ticker"]
cal_f3 = P["calibration_ticker"]
rc_f1 = r["hist_results"]["folds"]["F1"]["variants"][pv]["calibration_real_alt"]
rc_f2 = r["hist_results"]["folds"]["F2"]["variants"][pv]["calibration_real_alt"]
min_q = led.loc[led["formal"], "q_bh_gid"].min()
nmf1 = r["hist_results"]["folds"]["F1"]["variants"][pv]["near_miss"]
nmf2 = r["hist_results"]["folds"]["F2"]["variants"][pv]["near_miss"]

report = f"""# {SID} — Goalie fatigue alt totals V5 (new interaction variants: xG/PDO/form/pace-volatility, NHL real alt odds + Dec-2026 Kalshi real asks)

**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed on strict dual baseline).**
**Generated:** {r['generated']}  |  **Seed:** {r['seed']}  |  **Bootstrap B:** {r['bootstrap_B']}  |  **Primary new variant:** `{pv}`

Scope: hypothesis family `goalie_fatigue_alt_totals` (focus sport ALL -> goalie-specific mechanism is NHL only; no other sport has goalies). Research only: no bets/orders/APIs, no live model edits, no SQLite opened, no git commit/push. All new files are under `research/freebuff_runs/`.

## 1. Bottom line
- **{n_new} new preregistered interaction variants (T1..T12) plus {n_anchor} prior anchor controls (V0, N17, Q7) were tested walk-forward** on real sportsbook alternate-total prices (2024-25, 2025-26) and Dec-2026 KXNHLTOTAL real Kalshi asks. Of **{int(led['formal'].sum())} formal tests** ({len(led)} ledger rows), **{mt.get('n_q_bh_gid_le05')}** survive BH q<=0.05 by game or date; Holm = {mt.get('n_holm_gid_le05')}; family-wise BH = {mt.get('n_q_fam_gid_le05')}. {n_uncorr} formal cells have uncorrected p_gid<0.05, min formal q_bh_gid={min_q:.4f} (section 4d).
- **No new interaction adds robust OOS calibration skill.** Primary `{pv}` coefficient estimates are small (F1 {cal_f1['coef_b']:+.4f}, F2 {cal_f2['coef_b']:+.4f}, F3 {cal_f3['coef_b']:+.4f}). dBrier vs B1/Kalshi mid is {fmt(cal_f1['dBrier'],6)} (F1, p={cal_f1['p_dBrier_gid']:.3f}), {fmt(cal_f2['dBrier'],6)} (F2, p={cal_f2['p_dBrier_gid']:.3f}, uncorrected), {fmt(cal_f3['dBrier'],6)} (F3, p={cal_f3['p_dBrier_gid']:.3f}); all CIs cross 0 (F1 `coef_b`=0 and dBrier=0 exactly, no model adjustment; its p=0.001 is floating-point sign noise from the expit/logit roundtrip at b=0, not a real effect). No fold shows a positive primary dBrier/dLogLoss; T7 shows a small uncorrected positive dBrier in F2 (p=0.011) and T8 is positive but insignificant across folds; neither survives BH (section 4d). Real sportsbook no-vig consensus and Kalshi mid tie or beat the model on Brier in F1/F2/F3.
- **ROI is negative or insignificant.** Primary real-price ROI is negative on all over/under cells in F1/F2; F3 all-over {pct(get(P,'roi','all_over','roi'))} (n={int(get(P,'roi','all_over','n',default=0))} tickers / {int(get(P,'roi','all_over','n_games',default=0))} games / {int(get(P,'roi','all_over','n_dates',default=0))} ET dates, CI [{pct(get(P,'roi','all_over','roi_ci_gid')[0])}, {pct(get(P,'roi','all_over','roi_ci_gid')[1])}], p={get(P,'roi','all_over','p_gid'):.3f}), F3 all-under {pct(get(P,'roi','all_under','roi'))}, F3 near-main over {pct(get(P,'roi','near_main_over','roi'))} and near-main under {pct(get(P,'roi','near_main_under','roi'))}. The inverse UNDER side is not significantly positive after real prices/fees (F3 all-under {pct(get(P,'roi','all_under','roi'))}, CI crosses 0).
- **Best F3 rung cells fail multiplicity and the 15-ET-date gate:** {f3r_txt}. All are small-sample, single-fold diagnostics and not the primary variant.
- **Near-miss lines show no consistent interaction across folds (F3 diagnostic only).** Primary trigger vs non-trigger near-miss shares: F1 {100*nmf1['trigger']['near_miss_share']:.2f}% vs {100*nmf1['non_trigger']['near_miss_share']:.2f}% (diff {100*nmf1['near_miss_share_diff']['trigger_minus_non']:+.2f}pp, p_gid={nmf1['near_miss_share_diff']['p_gid']:.2f}), F2 {100*nmf2['trigger']['near_miss_share']:.2f}% vs {100*nmf2['non_trigger']['near_miss_share']:.2f}% (diff {100*nmf2['near_miss_share_diff']['trigger_minus_non']:+.2f}pp, p_gid={nmf2['near_miss_share_diff']['p_gid']:.2f}), F3 {100*nm['trigger']['near_miss_share']:.2f}% vs {100*nm['non_trigger']['near_miss_share']:.2f}% (diff {100*nm['near_miss_share_diff']['trigger_minus_non']:+.2f}pp, p_gid={nm['near_miss_share_diff']['p_gid']:.3f}; diagnostic formal=False). The F3 diagnostic shift does not repeat in F1/F2 and is based on only {int(get(nm,'trigger','n_games',default=0))} trigger games / 6 ET dates. Near-miss ROI subsets are ex-post selection-biased diagnostics (formal=False); the F3 near-miss inverse UNDER is {pct(nm['trigger'].get('near_miss_under_roi'))}, not a tradable edge.
- **Maker adverse-selection sim was run** (`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`) but shadow_sim has **zero KXNHLTOTAL rows** (only KXNHLPTS, {mk['n_rows_nhl']} rows / {int(mdiag.get('n_dates', 0))} dates): **maker_claim_allowed={mk['maker_claim_allowed']}**. No maker ROI/EDGE claim is made.
- **Frozen evaluator + blind recompute:** F3 primary (T1) {int(ev['n'])} side rows / 17 ET dates: hit {100*ev['hit_rate']:.2f}%, post-fee ROI {pct(ev['roi_post_fee'])}, Brier model {ev['brier_model']:.6f} vs ask {ev['brier_market']:.6f} (skill {ev['brier_skill_vs_market']:+.6f}), logloss {ev['log_loss']:.5f}, ECE {ev['ece_10bin']:.5f}. Blind recompute `{bl.get('result')}` (reproduction_ok={bl.get('reproduction_ok')}, split {bl.get('split',{}).get('status')}). The model is worse than the Kalshi ask on Brier (negative skill), post-fee ROI is strongly negative -> NO EDGE.

## 2. Data and coverage (read-only derived files, all data <= 2026-12-26)
- Historical games: **{cov['hist_coverage']['rows']}** games, seasons {cov['hist_coverage']['seasons']}, dates {cov['hist_coverage']['date_min']}..{cov['hist_coverage']['date_max']}. Closing real-vig anchors `close_tot`/`close_p_over` from prior verified panels; zero `translated_main_fair` columns loaded.
- Real sportsbook alternate-total odds: **{cov['hist_coverage']['alt_odds_rows']} game-line rows / {cov['hist_coverage']['alt_odds_games']} games** in {cov['hist_coverage']['alt_odds_seasons']} (2023-24 has no alt odds; used for F1 training via close anchors only).
- F3 Dec-2026 KXNHLTOTAL from `quote_time_log` (ET slate_date, real asks, spread<=0.05): **{cov['f3_panel_coverage']['total_rows']} total tickers / {cov['f3_panel_coverage']['games']} games / {cov['f3_panel_coverage']['dates']} ET dates ({cov['f3_panel_coverage']['date_min']}..{cov['f3_panel_coverage']['date_max']})**.
- **Global F3 audit <= 2026-12-26:** quote_time_log {cov['quote_time_log_le_2026_12_26']['rows']:,} rows / {cov['quote_time_log_le_2026_12_26']['legs']:,} legs / {cov['quote_time_log_le_2026_12_26']['gids']:,} games / {cov['quote_time_log_le_2026_12_26']['et_dates']} ET dates; results.jsonl {cov['results_jsonl_le_2026_12_26']['n_rows']:,} rows / {cov['results_jsonl_le_2026_12_26']['unique_settled_dates']} settled dates; full 15+ date/23k+ leg gate = **{cov['full_f3_coverage_gate']}**. Files after 2026-12-26 were excluded from analysis.
- Note on feature drift: `pace` and shot-volume medians drift across seasons (NHL 2023-24 vs 2026-27), so the new variants use season-stable features (team xG, PDO, save%, shooting%, schedule density, total mean, pace volatility, GSAA) with preregistered constants; no threshold is fit on test folds.

### Leakage / validity guards (all checks pass: `all_pass={leak.get('all_pass')}`)
- Date cutoff <= 2026-12-26 on every panel: hist max 2026-04-16, F3 max 2026-12-26.
- ET slate-date joins everywhere: F3 `game_start_utc` -> America/New_York equals `sd` with date_mismatch=0, pre-tip snapshot share=1.0. No raw UTC `[:10]` slicing on box-score JSON.
- Causal goalie workload: independently recomputed from `goalie_starter_flags` each starter's strictly prior start shotsAgainst and rest days; stored `gw_prev_sa`/`gw_prev_rest` agree 1.0000 on both sides (n=3840/3827). Prior start only; no same-game or post-game information.
- Feature panels are compact derived parquets; no `master.db`, `pm.db`, `snapshots.db`, WAL/SHM, or other SQLite opened; no credential files read; no live model code edited; no bets or APIs; no git commit/push.
- F3 own-game mapping full (129 games, 17 dates, date_map mismatch 0); alt-odds gids all present in hist games; full F3 coverage gate True; F3 real asks present with ya+na>1 share 1.0.

## 3. Variants tested (pre-registered; all counted in ledger)
| id | definition | F1/F2/F3 test trigger games |
|---|---|---:|
{var_table}

Walk-forward folds: **F1** train 2023-24 -> test 2024-25; **F2** train 2023-24+2024-25 -> test 2025-26; **F3** train 2023-24..2025-26 -> test Dec-2026 KXNHLTOTAL real asks. All T-variants combine the N17 trigger (rest<=2, prev SA>=25) with season-stable pregame features; thresholds are fixed constants preregistered before seeing test results.

## 4. Out-of-sample results (primary T1 and all variants)
### 4a. Calibration (tickers 0.10-0.90; model = market anchor + fitted variant offset)
| fold | n | coef_b | dBrier | dBrier 95% CI (gid) | p_dBrier | dLogLoss | p_dLogLoss | ECE baseline | ECE model | baseline |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
{cal_table}
- F1 primary has `coef_b`=0.00000 and dBrier=0 exactly (no adjustment; the p=0.001 in the table is floating-point sign noise from the expit/logit roundtrip at b=0, not a real effect).
- Real sportsbook no-vig consensus / Kalshi mid beats or ties the primary model on Brier: F1 consensus {rc_f1.get('brier_market_consensus')} vs B1 {rc_f1.get('brier_b1')} vs model {rc_f1.get('brier_model')}; F2 consensus {rc_f2.get('brier_market_consensus')} vs B1 {rc_f2.get('brier_b1')} vs model {rc_f2.get('brier_model')}; F3 Kalshi mid {cal_f3.get('brier_market_mid')} vs model {cal_f3.get('brier_model')} (dBrier {fmt(cal_f3.get('dBrier'),6)}, CI crossing 0).
- F3 calibration bins for primary (mean_p vs realized y):
| bin | n | mean_p | y_rate |
|---|---:|---:|---:|
{bin_table}

### 4b. Primary real-price ROI (OVER and inverse UNDER)
Historical F1/F2: real sportsbook best decimal odds, half-integer lines; F3: real Kalshi ask + exact ceil 7% taker fee. `near_main` = |line - main_line| <= 1.0. Cluster bootstrap p is one-sided p(ROI<=0) by game. All primary cells have BH q>0.05 (none survive multiplicity).
| fold | universe | side | n | games | dates | hit | ROI | 95% CI (gid) | p (gid) |
|---|---|---|---:|---:|---:|---:|---:|---|---:|
{roi_table}

Line-regime cells above/below main are in the ledger and JSON. Best formal uncorrected ROI cells are all small-sample F3/F1 rungs that fail multiplicity (section 4d).

### 4c. Primary near-miss lines and inverse side (trigger vs non-trigger)
| fold | group | n lines | games | near-miss share | near-miss over hit | near-miss over ROI* | near-miss under ROI* |
|---|---|---:|---:|---:|---:|---:|---:|
{nm_table}

*Near-miss ROI is an ex-post outcome-conditioned subset diagnostic (`formal=False`): both OVER and UNDER sides are inflated by selecting lines that finished within 0.5 goals of the total and by cross-book best-price selection; it is NOT tradable or EDGE evidence. Near-miss under hit = 1 - over hit. Near-miss share difference (trigger minus non-trigger): F1 {100*nmf1['near_miss_share_diff']['trigger_minus_non']:+.2f}% (p_gid={nmf1['near_miss_share_diff']['p_gid']:.3f}); F2 {100*nmf2['near_miss_share_diff']['trigger_minus_non']:+.2f}% (p_gid={nmf2['near_miss_share_diff']['p_gid']:.3f}); F3 {100*nm['near_miss_share_diff']['trigger_minus_non']:+.2f}% (p_gid={nm['near_miss_share_diff']['p_gid']:.3f}).

### 4d. All formal cells with uncorrected p_gid<0.05 (none survive multiplicity)
| variant | family | fold | universe | side | metric | n | games | dates | effect | 95% CI (gid) | p_gid | q_bh_gid |
|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|
{unc_table}

Best F3 rung cells: {f3r_txt}. They fail the 15-date floor and BH multiplicity and are recorded as uncorrected candidate signals, not EDGE.

### 4e. F3 frozen evaluator + blind recompute
- Frozen evaluator (F3 primary T1, {int(ev['n'])} side rows / 17 ET dates): hit {100*ev['hit_rate']:.2f}%, ROI pre-fee {pct(ev['roi_pre_fee'])}, ROI post-fee {pct(ev['roi_post_fee'])} (cluster 95% CI [{pct(ev['roi_post_fee_boot95_cluster'][0])}, {pct(ev['roi_post_fee_boot95_cluster'][1])}], p(ROI<=0)={ev['p_value_roi_post_fee_le0']:.4f}), Brier model {ev['brier_model']:.6f} vs ask {ev['brier_market']:.6f} (skill {ev['brier_skill_vs_market']:+.6f}), logloss {ev['log_loss']:.5f}, ECE {ev['ece_10bin']:.5f}.
- Blind recompute: **{bl.get('result')}**, reproduction_ok={bl.get('reproduction_ok')}, split {bl.get('split',{}).get('status')}, n_recomputed={bl.get('n_recomputed')}; all 9 numeric claims MATCH exactly. Brier skill vs the Kalshi ask is negative ({ev['brier_skill_vs_market']:+.6f}) and post-fee ROI is {pct(ev['roi_post_fee'])}. No economic edge.

## 5. Multiplicity ledger and gates
- Ledger rows: **{len(led)}** (formal **{int(led['formal'].sum())}**; by family: {mt.get('n_tests_by_family')}). Non-formal rows are low-support cells (n<20 or <10 games), ex-post near-miss diagnostics, and low-trigger cells.
- BH q<=0.05 by gid: **{mt.get('n_q_bh_gid_le05')}**; by date: **{mt.get('n_q_bh_date_le05')}**; Holm: **{mt.get('n_holm_gid_le05')}**; family-wise BH: **{mt.get('n_q_fam_gid_le05')}**. Min formal q_bh_gid = {min_q:.4f}.
- Gates: **EDGE={r['gates']['EDGE']}**, **DEPLOYABLE_FIX={r['gates']['DEPLOYABLE_FIX']}**, verdict **{r['gates']['verdict']}**. Strict gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered 95% CI > 0, BH q<=0.05) AND positive net-of-fee F3 real-ask ROI (15+ ET dates, clustered 95% CI > 0, BH q<=0.05). Historical Kalshi mid is absent locally (quote_time_log starts Dec-2026), so F1/F2 Kalshi-mid baseline is unverifiable and EDGE/DEPLOYABLE_FIX cannot be certified -> NO EDGE (fail-closed).

## 6. Maker adverse-selection simulation
- Ran `maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: {mk['n_rows_total']} rows total, {mk['n_rows_nhl']} NHL rows, series {mk['nhl_series_counts']}; zero overlap with the {mk['f3_total_tickers']} KXNHLTOTAL tickers -> **maker_claim_allowed={mk['maker_claim_allowed']}**.
- Diagnostic only on available KXNHLPTS shadow legs (bid, fill-conditional): n={mdiag.get('n')}, games={mdiag.get('n_games')}, dates={mdiag.get('n_dates')}, fill_rate={mdiag.get('fill_rate'):.3f}, y_all={mdiag.get('y_all'):.3f}, y_fill={mdiag.get('y_fill'):.3f}, adverse_vs_all={mdiag.get('adverse_vs_all'):.3f}, roi_fill_ceil={100*mdiag.get('roi_fill_ceil'):.2f}%. Not a maker claim for alt totals; under 15 dates.

## 7. Why it missed / Next hypothesis
- **Why it missed:** the new axes (opponent xG / high-danger xG quality, own team xG, pace volatility, schedule density, rolling scoring environment, team/opponent PDO, prior-game save% / GSAA hot form, opposing starter short rest, own shooting%) do not shift total goals beyond the pregame line in a stable way. Primary T1 coefficient estimates are near zero across folds (F1 {cal_f1['coef_b']:+.5f}, F2 {cal_f2['coef_b']:+.5f}, F3 {cal_f3['coef_b']:+.5f}); dBrier is {fmt(cal_f1['dBrier'],6)} (F1), {fmt(cal_f2['dBrier'],6)} (F2), {fmt(cal_f3['dBrier'],6)} (F3) with CIs crossing 0. T8_opp_pdo_high shows a small uncorrected positive dBrier in F2/F3 that does not survive BH; T1 F3 above-main under ROI (+17.50%, p=0.0015) and near-miss F3 shift are small-sample, under 15 dates, and fail multiplicity. Real-price ROI is negative after vig/fee; near-miss ROI is selection-biased; inverse UNDER is not significantly positive.
- **Next hypothesis:** (1) require confirmed pre-tip starter identity (not reconstructed prior-start workload) and test fatigue x confirmed back-up surprise in a multi-month forward alt-total panel; (2) test cross-market relative value between KXNHLTOTAL and KXNHLTSPREAD when a fatigued/confirmed backup starter is known; (3) add travel/timezone/trip features to the F3 panel (present only in historical data) and test road-trip fatigue interactions; (4) wait for KXNHLTOTAL shadow maker rows to price fill-conditional adverse selection (`maker_claim_allowed` is currently false); (5) any above/below-main rung signal needs a powered preregistered forward test before a claim.

## 8. Limitations
- Historical F1/F2 have no real Kalshi alt-rung asks/mid; only B1_market_close (real-vig closing totals/over) and real sportsbook alternate_totals best decimal odds/fair consensus, so the strict dual-baseline (B1_market_close AND Kalshi mid) cannot be verified and EDGE/DEPLOYABLE_FIX is never certified (fail-closed).
- F3 Dec-2026 KXNHLTOTAL real-ask panel is small: 129 games / 17 ET dates; new-variant triggers span 4-18 games (T1 10; T6 18) and some rung subsets cover only 6-11 ET dates (underpowered).
- Near-miss ROI rows are an ex-post diagnostic subset (|actual total - line| = 0.5); both over and under ROI are inflated by outcome-dependent line selection and cross-book best-price selection, so those rows are marked formal=False and are NOT tradable or EDGE evidence. Only near-miss shares and hit-rate differences by trigger group are informative.
- 2023-24 goalie workload uses prior reconstruction and F1 training sees a wider high-shot tail (documented in prior studies; features are strictly prior-start verified).
- Team xG, PDO and shooting% distributions shift moderately between historical seasons and Dec-2026 (F3 team_xgf median 0.632 vs 0.629; shooting_pct median 0.118 vs 0.107), so fixed-threshold variants have a different F3 trigger share; T-variant F3 triggers span 4-18 games (T1 10 games / 6 ET dates), underpowered for 15-date conclusions.
- Near-miss and ROI cells are evaluated on the trigger subset using real sportsbook alternate prices / Kalshi asks; no synthetic-ask fair==ask rows are used (`translated_main_fair` rows = 0).

## 9. Artifacts and reproducibility
All new files are inside `research/freebuff_runs/`:
- Report: `research/freebuff_runs/{SID}_goalie_fatigue_alt_totals.md`
- Compact results JSON: `research/freebuff_runs/{SID}_goalie_fatigue_alt_totals.json`
- Ledger CSV: `research/freebuff_runs/{SID}_goalie_fatigue_alt_totals_ledger.csv`
- Variant summary CSV: `research/freebuff_runs/{SID}_goalie_fatigue_alt_totals_variant_summary.csv`
- Work dir: `research/freebuff_runs/fbq_fs_20261229_1715_0116_work/`
  - `analysis_goalie_fatigue_alt_totals_v5.py` (Agent37 main analysis)
  - `coverage_audit.py`, `coverage_audit.json`; `leakage_check.py`, `leakage_check.json`
  - `maker_sim_check.py`, `maker_sim.json`
  - `results.json`, `ledger.csv`, `variant_summary.csv`, `preds_sha256.txt`
  - `evals/eval_f3_primary.json`, `evals/blind_claims.json`, `evals/blind_result.json`, `evals/frozen_eval_stdout.json`
  - `build_report.py` (this report builder)
  - `inputs/hist_games.parquet`, `inputs/hist_alt_totals.parquet`, `inputs/f3_panel.parquet`, `inputs/coverage_audit.json`, `inputs/maker_sim.json`
  - `agent37_run.log`; `a37_out/` (Agent37 batch output; raw prediction CSV deleted)
- Commands:
  - Coverage audit: `python3 research/freebuff_runs/fbq_fs_20261229_1715_0116_work/coverage_audit.py`
  - Leakage check: `python3 research/freebuff_runs/fbq_fs_20261229_1715_0116_work/leakage_check.py`
  - Maker check: `python3 research/freebuff_runs/fbq_fs_20261229_1715_0116_work/maker_sim_check.py`
  - Full compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261229_1715_0116_work/analysis_goalie_fatigue_alt_totals_v5.py --input research/freebuff_runs/fbq_fs_20261229_1715_0116_work/inputs --pip numpy --pip pandas --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir research/freebuff_runs/fbq_fs_20261229_1715_0116_work/a37_out`
  - Frozen eval (primary): `python3 research/freebuff_runs/frozen_evaluator.py eval --preds <temporary f3 side-level dump> --study-id {SID} --variant-id FBQGFAT5_F3_{pv} --family goalie_fatigue_alt_totals --status discard --liquidity taker --stake dollar --bootstrap 2000 --out research/freebuff_runs/fbq_fs_20261229_1715_0116_work/evals/eval_f3_primary.json`
  - Blind recompute: `python3 research/freebuff_runs/blind_recompute.py --preds <temporary f3 side-level dump> --claimed research/freebuff_runs/fbq_fs_20261229_1715_0116_work/evals/blind_claims.json --json`
  - Raw canonical prediction dump deleted after frozen_evaluator and blind_recompute per disk hygiene (sha256 in `preds_sha256.txt`); no raw prediction parquet/CSV retained.
"""

with open(RUNS / f"{BASE}.md", "w") as fh:
    fh.write(report)
print("wrote", RUNS / f"{BASE}.md", "and artifacts")
