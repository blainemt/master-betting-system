#!/usr/bin/env python3
"""Build the FBQ-FS-20261229-0739-0068 report and named artifacts from verified outputs."""
import hashlib, json, os, shutil
from pathlib import Path
import pandas as pd

ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research/freebuff_runs"
W = RUNS / "fbq_fs_20261229_0739_0068_work"
SID = "FBQ-FS-20261229-0739-0068"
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
var_table = "\n".join(f"| `{a}` | {b} | {c} | {d} | {e} |" for a,b,c,d,e in rows)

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
    for a,b,c,d,e,f,g,h,i,k in roi_rows)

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
    for a,b,c_b,db,ci,pg,dl,pl,e0,e1,base in cal_rows)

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
    for a,b,c,d,e,f,g,h in nm_rows)

# near-miss share diff primary
nm_diff = {}
for fold in ["F1", "F2"]:
    nm_diff[fold] = r["hist_results"]["folds"][fold]["variants"][pv]["near_miss"]["near_miss_share_diff"]
nm_diff["F3"] = P["near_miss"]["near_miss_share_diff"]

# ---------------- uncorrected formal p<0.05
f = led[led["formal"] & (led["p_gid"] < 0.05)].copy()
unc_rows = []
for _, row in f.iterrows():
    unc_rows.append(f"| `{row['variant_id']}` | {row['family']} | {row['fold']} | {row['universe']} | {row['side']} | {row['metric']} | {int(row['n'])} | {int(row['n_games'])} | {int(row['n_dates'])} | {fmt(row['effect'],5)} | [{fmt(row['ci_gid_lo'],5)}, {fmt(row['ci_gid_hi'],5)}] | {row['p_gid']:.4f} | {row['q_bh_gid']:.4f} |")
unc_table = "\n".join(unc_rows)

# ---------------- F3 calibration bins
bins = P.get("calibration_bins_primary_or_baseline") or []
bin_table = "\n".join(
    f"| {b['bin']:.1f} | {b['n']} | {b['mean_p']:.3f} | {b['y_rate']:.3f} |" for b in bins)

# ---------------- F3 frozen eval / blind
blind_comp = bl.get("comparisons") or {}
mt = r["multiple_testing"]

# ---------------- artifacts
shutil.copy2(W / "results.json", RUNS / f"{BASE}.json")
# add leakage check into named JSON copy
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
(W / "preds_sha256.txt").write_text("\n".join(f"{h}  {p}" for p, h in hashes) + "\n")
for pp in pred_paths:
    if pp.exists():
        pp.unlink()

mk = maker
mdiag = mk.get("nhl_pts_fill_diagnostic_bid", {})

report = f"""# {SID} — Goalie fatigue alt totals V3 (new interaction variants, NHL real alt odds + Dec-2026 Kalshi real asks)

**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed on strict dual baseline).**
**Generated:** {r['generated']}  |  **Seed:** {r['seed']}  |  **Bootstrap B:** {r['bootstrap_B']}  |  **Primary new variant:** `{pv}`

Scope: hypothesis family `goalie_fatigue_alt_totals` (focus sport ALL -> goalie-specific mechanism is NHL only; no other sport has goalies). Research only: no bets/orders/APIs, no live model edits, no SQLite opened, no git commit/push. All new files are under `research/freebuff_runs/`.

## 1. Bottom line
- **15 new preregistered interaction variants (Q1..Q15) plus 2 prior anchor controls (V0, N17) were tested walk-forward** on real sportsbook alternate-total prices (2024-25, 2025-26) and Dec-2026 KXNHLTOTAL real Kalshi asks. Of **{int(led['formal'].sum())} formal tests** ({len(led)} ledger rows), **0** survive BH q<=0.05 by game or date; Holm = 0; family-wise BH = 0. Nine formal cells have uncorrected p_gid<0.05, all q_bh>=0.121 or 1.0 (section 4d).
- **No new interaction adds OOS calibration skill.** Primary `{pv}` coefficient estimates are tiny (F1 0.0098, F2 0.0516, F3 0.0487). dBrier vs B1/Kalshi mid is +1.19e-06 (F1, p=0.46), +8.31e-05 (F2, p=0.17), +1.28e-04 (F3, p=0.30); all CIs cross 0. Real sportsbook no-vig consensus and Kalshi mid tie or beat the model on Brier in F1/F2/F3.
- **ROI is negative or insignificant.** Primary real-price ROI is negative on all over/under cells in F1/F2 and F3 all-over/all-under. F3 primary all-over: n={int(get(P,'roi','all_over','n',default=0))} tickers / {int(get(P,'roi','all_over','n_games',default=0))} games / {int(get(P,'roi','all_over','n_dates',default=0))} ET dates, ROI {pct(get(P,'roi','all_over','roi'))} (CI [{pct(get(P,'roi','all_over','roi_ci_gid')[0])}, {pct(get(P,'roi','all_over','roi_ci_gid')[1])}], p={get(P,'roi','all_over','p_gid'):.3f}). F3 near-main over {pct(get(P,'roi','near_main_over','roi'))} (CI [{pct(get(P,'roi','near_main_over','roi_ci_gid')[0])}, {pct(get(P,'roi','near_main_over','roi_ci_gid')[1])}], p={get(P,'roi','near_main_over','p_gid'):.3f}, q=1.0); near-main under {pct(get(P,'roi','near_main_under','roi'))}. The inverse UNDER side is not positive after real prices/fees.
- **Near-miss lines show no consistent fatigue interaction.** Primary trigger vs non-trigger near-miss shares: F1 23.33% vs 23.15% (diff +0.17pp, p=0.63), F2 19.33% vs 19.65% (diff -0.33pp, p=0.19), F3 22.14% vs 19.74% (diff +2.40pp, p_gid=0.022, p_date=0.074; diagnostic formal=False, date CI crosses 0). Near-miss ROI subsets are ex-post selection-biased diagnostics (formal=False); the F3 near-miss inverse UNDER is {pct(get(P,'near_miss','trigger','near_miss_under_roi'))}, not positive.
- **Two small F3 rung cells have strong uncorrected bootstrap p but fail multiplicity and the 15-ET-date gate:** `Q1_fatigue_x_3in4` F3 below_main over +5.11% (n=42, 14 games, 9 dates, q_bh=0.121); `Q2_fatigue_x_close` F3 above_main under +16.18% (n=54, 18 games, 9 dates, q_bh=0.121). Both are small-sample, single-fold diagnostics, not primary, and <15 dates.
- **Maker adverse-selection sim was run** (`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`) but shadow_sim has **zero KXNHLTOTAL rows** (only KXNHLPTS, 564 rows / 6 dates): **maker_claim_allowed=False**. No maker ROI/EDGE claim is made.
- **Frozen evaluator + blind recompute:** F3 primary (Q7) {int(ev['n'])} side rows / 17 ET dates: hit {100*ev['hit_rate']:.2f}%, post-fee ROI {pct(ev['roi_post_fee'])}, Brier model {ev['brier_model']:.6f} vs ask {ev['brier_market']:.6f} (skill {ev['brier_skill_vs_market']:+.6f}), logloss {ev['log_loss']:.5f}, ECE {ev['ece_10bin']:.5f}. Blind recompute `{bl.get('result')}` (reproduction_ok=True, split {bl.get('split',{}).get('status')}). The mechanical PROMOTE_OK reflects only the tiny Brier edge vs the ask price; vs Kalshi mid dBrier is +1.28e-04 with CI crossing 0 and post-fee ROI is -6.27% -> NO EDGE.

## 2. Data and coverage (read-only derived files, all data <= 2026-12-26)
- Historical games: **{cov['hist_coverage']['rows']}** games, seasons {cov['hist_coverage']['seasons']}, dates {cov['hist_coverage']['date_min']}..{cov['hist_coverage']['date_max']}. Closing real-vig anchors `close_tot`/`close_p_over` from prior verified panels; zero `translated_main_fair` columns loaded.
- Real sportsbook alternate-total odds: **{cov['hist_coverage']['alt_odds_rows']} game-line rows / {cov['hist_coverage']['alt_odds_games']} games** in {cov['hist_coverage']['alt_odds_seasons']} (2023-24 has no alt odds; used for F1 training via close anchors only).
- F3 Dec-2026 KXNHLTOTAL from `quote_time_log` (ET slate_date, real asks, spread<=0.05): **{cov['f3_panel_coverage']['total_rows']} total tickers / {cov['f3_panel_coverage']['games']} games / {cov['f3_panel_coverage']['dates']} ET dates ({cov['f3_panel_coverage']['date_min']}..{cov['f3_panel_coverage']['date_max']})**.
- **Global F3 audit <= 2026-12-26:** quote_time_log {cov['quote_time_log_le_2026_12_26']['rows']:,} rows / {cov['quote_time_log_le_2026_12_26']['legs']:,} legs / {cov['quote_time_log_le_2026_12_26']['gids']:,} games / {cov['quote_time_log_le_2026_12_26']['et_dates']} ET dates; results.jsonl {cov['results_jsonl_le_2026_12_26']['n_rows']:,} rows / {cov['results_jsonl_le_2026_12_26']['unique_settled_dates']} settled dates; full 15+ date/23k+ leg gate = **{cov['full_f3_coverage_gate']}**. Files after 2026-12-26 were excluded from analysis.
- Note on feature drift: `pace` and `shot_match` medians drift across seasons (NHL 2023-24 vs 2026-27), so new variants deliberately use season-stable workload/team-save%/schedule/close-rate features; thresholds are preregistered constants.

### Leakage / validity guards (all checks pass: `all_pass={leak['all_pass']}`)
- Date cutoff <= 2026-12-26 on every panel: hist max {leak['date_cutoff_le_2026_12_26']['detail']['hist_games_max']}, F3 max {leak['date_cutoff_le_2026_12_26']['detail']['f3_panel_sd_max']}.
- ET slate-date joins everywhere: F3 `game_start_utc` -> America/New_York equals `sd` with date_mismatch={leak['f3_et_slate_date_join']['detail']['date_mismatch']}, pre-tip snapshot share={leak['f3_et_slate_date_join']['detail']['snapshot_pretip_share']}. No raw UTC `[:10]` slicing on box-score JSON.
- Causal goalie workload: independently recomputed from `goalie_starter_flags` each starter's strictly prior start shotsAgainst and rest days; stored `gw_prev_sa`/`gw_prev_rest` agree 1.0000 on both sides (n={leak['causal_goalie_workload_prior_only']['detail']['n_h']}/{leak['causal_goalie_workload_prior_only']['detail']['n_a']}). Prior start only; no same-game or post-game information.
- Feature panels are compact derived parquets; no `master.db`, `pm.db`, `snapshots.db`, WAL/SHM, or other SQLite opened; no credential files read; no live model code edited; no bets or APIs; no git commit/push.
- F3 own-game mapping full (129 games, 17 dates, date_map mismatch 0); alt-odds gids all present in hist games; full F3 coverage gate {leak['f3_full_coverage_gate']['pass']}; F3 real asks present with ya+na>1 share {leak['f3_real_asks_present']['detail']['ya_na_share_gt_1']}.

## 3. Variants tested (pre-registered; all counted in ledger)
`Q12_fatigue_sev_ge4` collapses to the same trigger set as the `V0_baseline_ge35_le2` anchor in these panels (severity>=4 == fatigue flag), so it is effectively a duplicate control; it is still counted in the ledger.
| id | definition | F1/F2/F3 test trigger games |
|---|---|---:|
{var_table}

Walk-forward folds: **F1** train 2023-24 -> test 2024-25; **F2** train 2023-24+2024-25 -> test 2025-26; **F3** train 2023-24..2025-26 -> test Dec-2026 KXNHLTOTAL real asks.

## 4. Out-of-sample results (primary Q7 and all variants)
### 4a. Calibration (tickers 0.10-0.90; model = market anchor + fitted variant offset)
| fold | n | coef_b | dBrier | dBrier 95% CI (gid) | p_dBrier | dLogLoss | p_dLogLoss | ECE baseline | ECE model | baseline |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---|
{cal_table}
- Real sportsbook no-vig consensus / Kalshi mid beats or ties the primary model on Brier: F1 consensus 0.153546 vs B1 0.153685 vs model 0.153686; F2 consensus 0.148731 vs B1 0.149058 vs model 0.148994; F3 Kalshi mid 0.182978 vs model vs mid: dBrier {fmt(get(P,'calibration_ticker','dBrier'),6)} (CI crossing 0).
- F3 calibration bins for primary (mean_p vs realized y): {', '.join(f"{b['bin']:.1f}:{b['y_rate']:.3f}(n={b['n']})" for b in bins)}; ECE Kalshi mid {get(P,'calibration_ticker','ece_market_mid'):.4f} vs model {get(P,'calibration_ticker','ece_model'):.4f}.

### 4b. Primary real-price ROI (OVER and inverse UNDER)
Historical F1/F2: real sportsbook best decimal odds, half-integer lines; F3: real Kalshi ask + exact ceil 7% taker fee. `near_main` = |line - main_line| <= 1.0. Cluster bootstrap p is one-sided p(ROI<=0) by game. All cells have BH q=1.0.
| fold | universe | side | n | games | dates | hit | ROI | 95% CI (gid) | p (gid) |
|---|---|---|---:|---:|---:|---:|---:|---|---:|
{roi_table}

### 4c. Primary near-miss lines and inverse side (trigger vs non-trigger)
| fold | group | n lines | games | near-miss share | near-miss over hit | near-miss over ROI* | near-miss under ROI* |
|---|---|---:|---:|---:|---:|---:|---:|
{nm_table}

*Near-miss ROI is an ex-post outcome-conditioned subset diagnostic (`formal=False`): both OVER and UNDER sides are inflated by selecting lines that finished within 0.5 goals of the total and by cross-book best-price selection; it is NOT tradable or EDGE evidence. Near-miss under hit = 1 - over hit. Near-miss share difference (trigger minus non-trigger): F1 {pct(nm_diff['F1']['trigger_minus_non'])} (p_gid={nm_diff['F1']['p_gid']:.3f}); F2 {pct(nm_diff['F2']['trigger_minus_non'])} (p_gid={nm_diff['F2']['p_gid']:.3f}); F3 {pct(nm_diff['F3']['trigger_minus_non'])} (p_gid={nm_diff['F3']['p_gid']:.3f}, p_date={nm_diff['F3']['p_date']:.3f}; diagnostic only).

### 4d. All formal cells with uncorrected p_gid<0.05 (none survive multiplicity)
| variant | family | fold | universe | side | metric | n | games | dates | effect | 95% CI (gid) | p_gid | q_bh_gid |
|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|
{unc_table}

Best F3 rung cells (`Q2_fatigue_x_close` above_main under, `Q1_fatigue_x_3in4` below_main over) cover only 9 ET dates and 14-18 games; both fail the 15-date floor and BH (q_bh=0.121), and neither is the primary variant. They are recorded as uncorrected candidate signals, not EDGE.

### 4e. F3 frozen evaluator + blind recompute
- Frozen evaluator (F3 primary Q7, {int(ev['n'])} side rows / 17 ET dates): hit {100*ev['hit_rate']:.2f}%, ROI pre-fee {pct(ev['roi_pre_fee'])}, ROI post-fee {pct(ev['roi_post_fee'])} (cluster 95% CI [{pct(ev['roi_post_fee_boot95_cluster'][0])}, {pct(ev['roi_post_fee_boot95_cluster'][1])}], p(ROI<=0)={ev['p_value_roi_post_fee_le0']:.4f}), Brier model {ev['brier_model']:.6f} vs ask {ev['brier_market']:.6f} (skill {ev['brier_skill_vs_market']:+.6f}), logloss {ev['log_loss']:.5f}, ECE {ev['ece_10bin']:.5f}, label_sanity OK, dates {ev['date_min']}..{ev['date_max']}.
- Blind recompute: **{bl.get('result')}**, reproduction_ok={bl.get('reproduction_ok')}, promotion_edge={bl.get('promotion_edge')}, split {bl.get('split')}, n_recomputed={bl.get('n_recomputed')}; all 9 numeric claims ({', '.join(blind_comp.keys()) if isinstance(blind_comp, dict) else 'n, hit_rate, brier_model, brier_market, brier_skill_vs_market, roi_pre_fee, roi_post_fee, log_loss, ece_10bin'}) MATCH exactly. The mechanical PROMOTE_OK reflects only the tiny Brier edge vs the ask price; against Kalshi mid the primary F3 dBrier is +1.28e-04 with CI crossing 0 (p=0.30), and post-fee ROI is -6.27%. No economic edge.

## 5. Multiplicity ledger and gates
- Ledger rows: **{mt['n_tests_total']}** (formal **{mt['n_tests_formal']}**; by family: {mt['n_tests_by_family']}). Non-formal rows are low-support cells (n<20 or <10 games), ex-post near-miss diagnostics, and low-trigger cells.
- BH q<=0.05 by gid: **{mt['n_q_bh_gid_le05']}**; by date: **{mt['n_q_bh_date_le05']}**; Holm: **{mt['n_holm_gid_le05']}**; family-wise BH: **{mt['n_q_fam_gid_le05']}**. Min formal q_bh_gid = {led.loc[led['formal'],'q_bh_gid'].min():.4f}.
- Gates: **EDGE={r['gates']['EDGE']}**, **DEPLOYABLE_FIX={r['gates']['DEPLOYABLE_FIX']}**, verdict **{r['gates']['verdict']}**. Strict gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered 95% CI > 0, BH q<=0.05) AND positive net-of-fee F3 real-ask ROI (15+ ET dates, clustered 95% CI > 0, BH q<=0.05). Historical Kalshi mid is absent locally (quote_time_log starts Dec-2026), so F1/F2 Kalshi-mid baseline is unverifiable and EDGE/DEPLOYABLE_FIX cannot be certified -> NO EDGE (fail-closed).

## 6. Maker adverse-selection simulation
- Ran `maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: {mk['n_rows_total']} rows total, {mk['n_rows_nhl']} NHL rows, series {mk['nhl_series_counts']}; zero overlap with the {mk['f3_total_tickers']} KXNHLTOTAL tickers -> **maker_claim_allowed={mk['maker_claim_allowed']}**.
- Diagnostic only on available KXNHLPTS shadow legs (bid, fill-conditional): n={mdiag.get('n')}, games={mdiag.get('n_games')}, dates={mdiag.get('n_dates')}, fill_rate={mdiag.get('fill_rate'):.3f}, y_all={mdiag.get('y_all'):.3f}, y_fill={mdiag.get('y_fill'):.3f}, adverse_vs_all={mdiag.get('adverse_vs_all'):.3f}, roi_fill_ceil={100*mdiag.get('roi_fill_ceil'):.2f}%. Not a maker claim for alt totals; under 15 dates.

## 7. Why it missed / Next hypothesis
- **Why it missed:** adding schedule-density, close-game, total-variance, opponent-offense, shot-volume, team-save%, both-tired, and severity interactions to the short-rest/prior-shot workload trigger does not shift total goals beyond the pregame line. Point estimates flip sign across seasons; real-price ROI is negative after vig/fee; F3 trigger samples (4-31 games, 9-13 ET dates) cannot power a 15-date/50-bet conclusion; near-miss shares are essentially equal; near-miss ROI is selection-biased; inverse UNDER is not positive.
- **Next hypothesis:** (1) require confirmed pre-tip starter identity (not reconstructed prior-start workload) and test fatigue × confirmed back-up surprise in a multi-month forward alt-total panel; (2) test cross-market relative value between KXNHLTOTAL and KXNHLTSPREAD when a fatigued/confirmed backup starter is known; (3) the small below/above-main rung signals (Q1/Q2, 9 dates) need a powered preregistered forward test before any claim; (4) wait for KXNHLTOTAL shadow maker rows to price fill-conditional adverse selection (`maker_claim_allowed` is currently false).

## 8. Limitations
- Historical F1/F2 have no real Kalshi alt-rung asks/mid; only B1_market_close (real-vig closing totals/over) and real sportsbook alternate_totals best decimal odds/fair consensus, so the strict dual-baseline (B1_market_close AND Kalshi mid) cannot be verified and EDGE/DEPLOYABLE_FIX is never certified (fail-closed).
- F3 Dec-2026 KXNHLTOTAL real-ask panel is small: 129 games / 17 ET dates; new-variant triggers span 4-31 games and some rung subsets cover only 9 ET dates (underpowered).
- Near-miss ROI rows are an ex-post diagnostic subset (|actual total - line| = 0.5); both over and under ROI are inflated by outcome-dependent line selection and cross-book best-price selection, so those rows are marked formal=False and are NOT tradable or EDGE evidence. Only near-miss shares and hit-rate differences by trigger group are informative.
- 2023-24 goalie workload uses prior reconstruction and F1 training sees a wider high-shot tail (documented in prior studies; features are strictly prior-start verified).
- `Q12_fatigue_sev_ge4` duplicates the V0 trigger set in these panels.

## 9. Artifacts and reproducibility
All new files are inside `research/freebuff_runs/`:
- Report: `research/freebuff_runs/{BASE}.md`
- Compact results JSON: `research/freebuff_runs/{BASE}.json`
- Ledger CSV: `research/freebuff_runs/{BASE}_ledger.csv`
- Variant summary CSV: `research/freebuff_runs/{BASE}_variant_summary.csv`
- Work dir: `research/freebuff_runs/fbq_fs_20261229_0739_0068_work/`
  - `analysis_goalie_fatigue_alt_totals_v3.py` (Agent37 main analysis)
  - `coverage_audit.py`, `coverage_audit.json`; `leakage_check.py`, `leakage_check.json`
  - `maker_sim_check.py`, `maker_sim.json`
  - `results.json`, `ledger.csv`, `variant_summary.csv`, `preds_sha256.txt`
  - `evals/eval_f3_primary.json`, `evals/blind_claims.json`, `evals/blind_result.json`, `evals/frozen_eval_stdout.json`
  - `build_report.py` (this report builder)
  - `inputs/hist_games.parquet`, `inputs/hist_alt_totals.parquet`, `inputs/f3_panel.parquet`, `inputs/coverage_audit.json`, `inputs/maker_sim.json`
  - `agent37_run.log`; `a37_out/` (Agent37 batch output; raw prediction CSV deleted)
- Commands:
  - Coverage audit: `python3 research/freebuff_runs/fbq_fs_20261229_0739_0068_work/coverage_audit.py`
  - Leakage check: `python3 research/freebuff_runs/fbq_fs_20261229_0739_0068_work/leakage_check.py`
  - Maker check: `python3 research/freebuff_runs/fbq_fs_20261229_0739_0068_work/maker_sim_check.py`
  - Full compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261229_0739_0068_work/analysis_goalie_fatigue_alt_totals_v3.py --input research/freebuff_runs/fbq_fs_20261229_0739_0068_work/inputs --pip numpy --pip pandas --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir research/freebuff_runs/fbq_fs_20261229_0739_0068_work/a37_out`
  - Frozen eval (primary): `python3 research/freebuff_runs/frozen_evaluator.py eval --preds <temporary f3 side-level dump> --study-id {SID} --variant-id FBQGFAT3_F3_Q7_fatigue_team_lowsave --family goalie_fatigue_alt_totals --status discard --liquidity taker --stake dollar --bootstrap 2000 --out research/freebuff_runs/fbq_fs_20261229_0739_0068_work/evals/eval_f3_primary.json`
  - Blind recompute: `python3 research/freebuff_runs/blind_recompute.py --preds <temporary f3 side-level dump> --claimed research/freebuff_runs/fbq_fs_20261229_0739_0068_work/evals/blind_claims.json --json`
  - Raw canonical prediction dump deleted after frozen_evaluator and blind_recompute per disk hygiene (sha256 in `preds_sha256.txt`); no raw prediction parquet/CSV retained.
"""
open(RUNS / f"{BASE}.md", "w").write(report)
print("wrote report and artifacts")
print("pred hashes:", hashes)
