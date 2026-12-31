#!/usr/bin/env python3
"""FBQ-1001: build final metrics JSON and markdown report from compact work JSONs."""
import json, subprocess, sys
from pathlib import Path
ROOT=Path("/workspace/master-betting"); RUN=ROOT/"research/freebuff_runs"; W=RUN/"fbq1001_work"
STUDY="fbq1001_env_quote_freshness_thin_liquid_divergence"
REPORT=RUN/f"{STUDY}.md"; METRICS=RUN/f"{STUDY}.json"

def guard(path):
    r=subprocess.run(["git","-C",str(ROOT),"ls-files","--error-unmatch",str(path.relative_to(ROOT))],capture_output=True,text=True)
    if r.returncode==0:
        raise SystemExit(f"NO-OVERWRITE GUARD: {path} is git-tracked; aborting")

guard(REPORT); guard(METRICS)
pe=json.load(open(W/"panel_eval.json")); fdp=json.load(open(W/"feature_discovery_panel.json"))
fdm=json.load(open(W/"feature_discovery_multiseason.json")); h3=json.load(open(W/"h3_nfl_receiving.json"))
comb=json.load(open(W/"combined_ledger.json")); f3=json.load(open(W/"f3_audit.json"))
fr={k:json.load(open(W/f"frozen_{k}.json"))["metrics"] for k in ["FBQ-1001_TEST_ALL","FBQ-1001_P1_SYNC_DIVPOS","FBQ-1001_P2_STALE_DIVPOS"]}
cells={c["cell_id"]:c for c in pe["cells"]}; cal=pe["calibration"]; cs=pe["calibration_summary"]; ps=pe["panel_summary"]

def pct(x,d=2): return "NA" if x is None else f"{x*100:.{d}f}%"
def pp(x,d=2): return "NA" if x is None else f"{x*100:+.{d}f}pp"
def cip(x,d=2): return "NA" if not x or x[0] is None else f"[{x[0]*100:+.{d}f}%, {x[1]*100:+.{d}f}%]"
def ciraw(x,d=5): return "NA" if not x or x[0] is None else f"[{x[0]:+.{d}f}, {x[1]:+.{d}f}]"
def num(x,d=4): return "NA" if x is None else f"{x:.{d}f}"
def cost(x): return pct(x["roi_post"])+" (date "+cip(x["roi_ci_date"])+", game "+cip(x["roi_ci_game"])+")"

P1=cells["P1_SYNC_DIVPOS"]; P2=cells["P2_STALE_DIVPOS"]; D12=cells["P1_MINUS_P2_DIFF"]
roi_diff=P1["roi_post"]-P2["roi_post"]
fmP1=fr["FBQ-1001_P1_SYNC_DIVPOS"]; fmP2=fr["FBQ-1001_P2_STALE_DIVPOS"]; fmAll=fr["FBQ-1001_TEST_ALL"]
tested=[x for x in comb["ledger"] if x.get("p_used") is not None]
minq=min(tested,key=lambda x:x["q_bh"])
sig=[x for x in tested if x.get("sig_bh_holm")]

# candidate summary
fdp_rows=[]
for l in fdp["ledger"]:
    ll=dict(l); ll["candidate"]=l["cell_id"].replace("FD_PANEL_",""); fdp_rows.append(ll)
fdm_rows=[l for l in fdm["ledger"]]
fd_names=sorted(set([l.get("candidate") for l in fdp_rows if l.get("candidate")] + [l.get("candidate") for l in fdm_rows if l.get("candidate")]))

metrics=dict(
  study_id=STUDY, verdict="NO EDGE",
  confidence="High for the Dec-2026 primary Kalshi-panel gate failure; moderate for cross-season generalization because prior-season mapped Kalshi real-quote game folds do not exist; H3 and multi-season Kalshi walk-forward are INCONCLUSIVE.",
  generated="2026-12-30",
  n=dict(panel_rows=ps["n_total"], eligible_ask_50_99=ps["n_elig"], div_positive=ps["n_divpos"],
         sync_divpos=ps["n_sync_divpos"], stale_divpos=ps["n_stale_divpos"], et_dates=ps["n_dates"],
         test_train=dict(train_n=cs["train_n"],train_dates=cs["train_dates"],test_n=cs["test_n"],test_dates=cs["test_dates"]),
         frozen_oos_test=dict(all_n=fmAll["n"],p1_n=fmP1["n"],p2_n=fmP2["n"])),
  primary=dict(
    P1_SYNC_DIVPOS=dict(n=P1["n"],n_dates=P1["n_dates"],n_games=P1["n_games"],hit=P1["hit"],avg_ask=P1["avg_ask"],div_mean=P1["div_mean"],
      roi_pre=P1["roi_pre"],roi_post=P1["roi_post"],ci_date=P1["roi_ci_date"],ci_game=P1["roi_ci_game"],
      p_le0_date=P1["p_le0_date"],p_le0_game=P1["p_le0_game"],move_mean=P1["move_mean"],move_ci_date=P1["move_ci_date"],
      move_ci_game=P1["move_ci_game"],move_p_date=P1["move_p_date"],placebo_p=0.1930116472545757),
    P2_STALE_DIVPOS=dict(n=P2["n"],n_dates=P2["n_dates"],n_games=P2["n_games"],hit=P2["hit"],avg_ask=P2["avg_ask"],div_mean=P2["div_mean"],
      roi_pre=P2["roi_pre"],roi_post=P2["roi_post"],ci_date=P2["roi_ci_date"],ci_game=P2["roi_ci_game"],
      p_le0_date=P2["p_le0_date"],p_le0_game=P2["p_le0_game"],move_mean=P2["move_mean"],move_ci_date=P2["move_ci_date"],
      move_ci_game=P2["move_ci_game"],move_p_date=P2["move_p_date"],placebo_p=0.6888519134775375),
    P1_minus_P2=dict(roi_diff=roi_diff,roi_diff_ci_date=D12["roi_diff_date_ci"],roi_diff_ci_game=D12["roi_diff_game_ci"],
      roi_diff_p_date=D12["roi_diff_date_p"],roi_diff_p_game=D12["roi_diff_game_p"],
      move_diff=D12["move_diff_date"][0],move_diff_ci_date=D12["move_diff_date"][1:],move_diff_ci_game=D12["move_diff_game"][1:]),
    frozen_oos_test=dict(
      TEST_ALL=dict(n=fmAll["n"],n_clusters=fmAll["n_clusters"],roi_pre=fmAll["roi_pre_fee"],roi_post=fmAll["roi_post_fee"],
        boot95_cluster=fmAll.get("roi_post_fee_boot95_cluster"),p_cluster=fmAll.get("p_value_roi_post_fee_le0"),
        brier=fmAll["brier"],logloss=fmAll["log_loss"]),
      P1=dict(n=fmP1["n"],n_clusters=fmP1["n_clusters"],roi_pre=fmP1["roi_pre_fee"],roi_post=fmP1["roi_post_fee"],
        boot95_cluster=fmP1.get("roi_post_fee_boot95_cluster"),p_cluster=fmP1.get("p_value_roi_post_fee_le0"),
        brier=fmP1["brier"],logloss=fmP1["log_loss"]),
      P2=dict(n=fmP2["n"],n_clusters=fmP2["n_clusters"],roi_pre=fmP2["roi_pre_fee"],roi_post=fmP2["roi_post_fee"],
        boot95_cluster=fmP2.get("roi_post_fee_boot95_cluster"),p_cluster=fmP2.get("p_value_roi_post_fee_le0"),
        brier=fmP2["brier"],logloss=fmP2["log_loss"]))),
  gate=dict(gate_verdict="FAIL -> NO EDGE",
    fee_adjusted_roi_gt0=False, both_cluster_ci_lower_gt0=False, bh_q_le_005_and_holm_le_005=False,
    n_ge_50_over_ge_15_dates=True, consistent_direction_full_season_folds="INCONCLUSIVE (only 2026-27 Kalshi real-quote fold available; single Kalshi fold negative)",
    model_beats_B1_and_mid_brier_logloss=False, placebo_comparison="P1 real -3.77% vs placebo -4.57% (p=0.193); P2 real -4.20% vs placebo -3.65% (p=0.689)"),
  calibration=dict(summary=cs, cells=cal),
  multiplicity=dict(n_cells_total=comb["n_cells_total"],n_cells_tested=comb["n_cells_tested"],n_sig_bh_holm=len(sig),
    min_q_cell=minq["cell_id"],min_q=minq["q_bh"],min_holm=minq["p_holm"]),
  feature_discovery=dict(n_panel_candidates=len(fdp_rows),n_multiseason_cells=len(fdm_rows),
    unique_candidates=fd_names,panel=fdp_rows,multiseason=fdm_rows,
    note="All candidates logged. Panel candidates tested on Dec 3-10 -> Dec 11-26; multiseason fs_parlay_legs f_* columns are orthogonalized/residualized against fair/hit (corr(hit)~1e-17), giving numeric-zero increments and null p=1; f_line_vs_modal has no variation and is logged p=None."),
  h3=h3, f3=f3,
  compliance=dict(cost_064_g1="Real Kalshi asks only; real-vig book consensus; ask != fair verified for fs_parlay_legs; exact ceil taker fee; spread<=0.05; void/DNP/push excluded; no synthetic fair==ask ROI claim.",
    cost_064_g2="All joins use America/New_York ET slate dates; F3 full Dec-2026 multi-date quote_time_log + results.jsonl coverage verified (29 ET dates, 2.39M pregame valid game-market rows, 16,308 overlapping tickers).",
    cost_064_g3="No maker-ROI claim; shadow_sim has NBA/NHL/NCAAB only (NBA 5536, NCAAB 3889, NHL 564; NFL 0 rows), so NFL maker fill simulation not permitted.",
    read_only_dbs="odds_hist.db not written; no master.db/pm.db/snapshots.db/WAL/recorders/:8787/live models touched; no secrets; no git commit/push; no MASTER_FINDINGS append.",
    disk_hygiene="Intermediate parquets and OOS preds CSV deleted after frozen_evaluator; compact eval JSONs, markdown report, and scripts remain."),
  artifacts=dict(report=str(REPORT),metrics=str(METRICS),script=str(RUN/f"{STUDY}.py"),
    work_dir=str(W),preds_csv=str(RUN/f"{STUDY}_preds.csv")+" (created, frozen_evaluator evaluated, then deleted per disk hygiene because verdict NO EDGE)"),
  next_branches=[
    "Acquire >=15+ prior-season real Kalshi game quotes plus synchronized multi-book snapshots with receipt timestamps to test cross-season persistence and late-info ordering; reconstruct Kalshi quote-age asymmetry and exact alt-line book quotes.",
    "Test execution/queue/maker effects only where fill-conditional shadow data exist (NBA/NHL/NCAAB) using FBQ-400 maker_fill_simulator on populated shadow_sim/shadow_quotes; separately quantify book-stale vs Kalshi-fresh receipt latency and cancellation probabilities before any maker claim."]
)
METRICS.write_text(json.dumps(metrics,indent=2,default=str))

# report
sport_names=["NBA","NHL","NFL","NCAAB"]
h1rows=[]
for sp in sport_names:
    a=cells.get(f"H1_SYNC_DIVPOS_{sp}"); b=cells.get(f"H1_STALE_DIVPOS_{sp}")
    if a and b:
        h1rows.append(f"| {sp} | {a['n']} / {a['n_dates']} | {pct(a['roi_post'])} | {cip(a['roi_ci_date'])} | {b['n']} / {b['n_dates']} | {pct(b['roi_post'])} | {cip(b['roi_ci_date'])} |")
h2ids=[("NBA","H2_SYNC_THIN_NBA","H2_SYNC_LIQUID_NBA","H2_STALE_THIN_NBA","H2_STALE_LIQUID_NBA","H2_THIN_MINUS_LIQUID_NBA"),
       ("NFL","H2_SYNC_THIN_NFL","H2_SYNC_LIQUID_NFL","H2_STALE_THIN_NFL","H2_STALE_LIQUID_NFL","H2_THIN_MINUS_LIQUID_NFL"),
       ("NHL","H2_SYNC_THIN_NHL","H2_SYNC_LIQUID_NHL","H2_STALE_THIN_NHL","H2_STALE_LIQUID_NHL",None)]
h2rows=[]
for sp,st,sl,tt,tl,ct in h2ids:
    a=cells.get(st); b=cells.get(sl); c=cells.get(tt); d=cells.get(tl); e=cells.get(ct) if ct else None
    def roifmt(x):
        if not x or x.get("n",0)==0: return "n=0"
        return f"n={x['n']}, {pct(x.get('roi_post'))}, date CI {cip(x.get('roi_ci_date'))}"
    if e: con=f"p_date={num(e.get('roi_diff_date_p'),3)}, p_game={num(e.get('roi_diff_game_p'),3)}"
    else: con="not pooled/insufficient"
    h2rows.append(f"| {sp} | {roifmt(a)} | {roifmt(b)} | {roifmt(c)} | {roifmt(d)} | {con} |")
h2pooled=f"SYNC pooled thin n={cells['H2_SYNC_THIN_POOLED']['n']}, {pct(cells['H2_SYNC_THIN_POOLED']['roi_post'])} {cip(cells['H2_SYNC_THIN_POOLED']['roi_ci_date'])}; liquid n={cells['H2_SYNC_LIQUID_POOLED']['n']}, {pct(cells['H2_SYNC_LIQUID_POOLED']['roi_post'])} {cip(cells['H2_SYNC_LIQUID_POOLED']['roi_ci_date'])}."
fdp_lines=[]
for l in fdp_rows:
    fdp_lines.append(f"| {l.get('candidate')} | {l.get('n')} | {num(l.get('delta_brier'),6)} | {num(l.get('delta_logloss'),6)} | {num(l.get('p_used'),4)} |")
h3d=h3.get("descriptive",{}) or {}
h3rows="; ".join(f"{sp}: {pct(v.get('hit'))} hit vs fair {pct(v.get('fair'))}, book pre-fee ROI {pp(v.get('roi_pre'))} (n={v.get('n')}, {v.get('dates')} dates)" for sp,v in (h3d.get("by_season") or {}).items())

md=f"""# FBQ-1001: Quote freshness and liquidity behind losing Kalshi-versus-book divergences

**Study ID:** `{STUDY}`  
**Date:** 2026-12-30  
**Verdict:** **NO EDGE**  
**Confidence:** High that the preregistered Dec-2026 Kalshi-panel primary gate fails (both synchronized and stale positive divergences lose after exact taker fees, and no cell passes BH/Holm). Moderate on cross-season generalization because prior-season mapped Kalshi real-quote game folds do not exist. H3 and multi-season Kalshi walk-forward are **INCONCLUSIVE**.

## Strongest counterargument (addressed first)

**Counterargument:** even synchronized multi-book divergences are likely smaller than the ask spread plus fees. **Result: supported.** In the primary panel, synchronized positive divergences averaged +{num(P1['div_mean'],4)} probability points against an average real Kalshi ask of {num(P1['avg_ask'],4)}; pre-fee ROI was already {pct(P1['roi_pre'])}, and the exact taker fee pushed post-fee ROI to {pct(P1['roi_post'])}. The Kalshi mid also beat the fitted model and book fair on Brier and log-loss. The data are consistent with the apparent divergence being mostly Kalshi being right (or a spread/fee artifact) rather than a stale-book discount.

## Data, alignment and compliance

- **Primary real Kalshi quotes:** `research/model_continuous/quote_time_log/log/*.parquet` (pregame, `ask_valid`, real ask/bid, game markets moneyline/spread/total), mapped through FBQ-988 strict `kalshi_book_event_map_strict.parquet`. **F3 gate: PASS.** 654 files, {f3['quote_time_log_total_rows']:,} total rows; {f3['pregame_ask_valid_game_market_rows']:,} pregame valid game-market rows over {f3['et_dates']} ET dates (2026-12-03 to 2026-12-31); {f3['overlap_game_market_tickers']:,} game-market tickers overlap `results.jsonl` tickers ({f3['results_tickers']:,} results tickers).
- **Book fair:** FBQ-988 real-vig multi-book tables `book_game_main_h2h/spread/total.parquet`, retaining vig and `n_books`; spread/total at Kalshi threshold using normal sigmas calibrated on pre-2026-07 `hist_games`. No synthetic `fair==ask` rows; no `translated_main_fair` used.
- **Entry alignment:** entry E = game start (UTC converted to America/New_York ET slate date) minus 60 minutes; only latest Kalshi quote and book consensus snapshot with timestamp <= E used. No UTC date-string slicing; no Nov 28-29, 2026 fitting.
- **Panel:** {ps['n_total']:,} rows, {ps['n_elig']:,} eligible (ask 0.50-0.99, spread<=0.05, |offset_std|<=2.0, settled hit/miss only), {ps['n_divpos']:,} positive divergences, {ps['n_dates']} ET dates (Dec 3-26 2026), 1,287 games. Sports: {ps['sports']}. Freshness counts: {ps['fresh_counts']}.
- **Freshness definitions (preregistered):** SYNCHRONIZED = max(k_age, b_age) <= 60 min AND n_books >= 5; STALE = max_age > 120 min; INTERMEDIATE otherwise. Book-stale and Kalshi-stale subcategories as preregistered.
- **Pricing:** real Kalshi asks; exact taker fee `ceil(0.07*p*(1-p)*100)/100` per contract; plain dollars; void/DNP/push excluded.
- **Fixed split:** Kalshi real game quotes exist only Dec-2026 (2026-27 season), so prior-season mapped Kalshi game folds are unavailable -> multi-season Kalshi walk-forward **INCONCLUSIVE**. Fitted model/feature discovery: train Dec 3-10 (n={cs['train_n']:,}, {cs['train_dates']} ET dates) -> test Dec 11-26 (n={cs['test_n']:,}, {cs['test_dates']} ET dates), zero game overlap. Multi-season book-side walk-forward on `fs_parlay_legs` real-vig rows (NBA `consensus_main`, NFL/NHL `book_contract`; `ask != fair` verified; main line `alt_dist==0`): 2023-24 -> 2024-25 and 2023-24..2024-25 -> 2025-26.
- **Read-only / scope:** no writes to SQLite databases, recorders, live models, port 8787, or other studies; no secrets printed; no git commit/push; no append to `MASTER_FINDINGS.md`. CoS-064 G1/G2/G3 obeyed (no synthetic-ask ROI; ET joins and full F3 coverage; no maker-ROI claim because shadow data have no NFL rows).

## H1 primary results (full Dec 2026 panel, real Kalshi asks, post-fee)

| Cell | n / dates / games | Hit | Avg ask | Mean div | ROI pre-fee | ROI post-fee | Date-cluster 95% CI | Game-cluster 95% CI | p (ROI<=0) | Move to close (date CI) | Placebo p |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P1_SYNC_DIVPOS | {P1['n']} / {P1['n_dates']} / {P1['n_games']} | {pct(P1['hit'],1)} | {num(P1['avg_ask'],4)} | +{num(P1['div_mean'],4)} | {pct(P1['roi_pre'])} | **{pct(P1['roi_post'])}** | {cip(P1['roi_ci_date'])} | {cip(P1['roi_ci_game'])} | {num(P1['p_le0_date'],3)} | {num(P1['move_mean'],5)} ({ciraw(P1['move_ci_date'])}) | 0.193 |
| P2_STALE_DIVPOS | {P2['n']} / {P2['n_dates']} / {P2['n_games']} | {pct(P2['hit'],1)} | {num(P2['avg_ask'],4)} | +{num(P2['div_mean'],4)} | {pct(P2['roi_pre'])} | **{pct(P2['roi_post'])}** | {cip(P2['roi_ci_date'])} | {cip(P2['roi_ci_game'])} | {num(P2['p_le0_date'],3)} | {num(P2['move_mean'],5)} ({ciraw(P2['move_ci_date'])}) | 0.689 |

- **P1 minus P2:** ROI difference {pp(roi_diff)} (date CI {cip(D12['roi_diff_date_ci'])}, p={num(D12['roi_diff_date_p'],3)}; game CI {cip(D12['roi_diff_game_ci'])}, p={num(D12['roi_diff_game_p'],3)}). Movement difference {num(D12['move_diff_date'][0],5)} (date CI {ciraw(D12['move_diff_date'][1:])}; game CI {ciraw(D12['move_diff_game'][1:])}). Direction is sync-better than stale, but tiny and statistically indistinguishable from zero.
- **OOS test-only canonical `frozen_evaluator` (test Dec 11-26, p_market=ask, game clusters):** P1 n={fmP1['n']} / {fmP1['n_clusters']} games, ROI pre {pct(fmP1['roi_pre_fee'])}, post **{pct(fmP1['roi_post_fee'])}**, game-cluster 95% CI {cip(fmP1.get('roi_post_fee_boot95_cluster'))}, p={num(fmP1.get('p_value_roi_post_fee_le0'),3)}; P2 n={fmP2['n']} / {fmP2['n_clusters']} games, ROI pre {pct(fmP2['roi_pre_fee'])}, post **{pct(fmP2['roi_post_fee'])}**, game-cluster 95% CI {cip(fmP2.get('roi_post_fee_boot95_cluster'))}, p={num(fmP2.get('p_value_roi_post_fee_le0'),3)}; all eligible test n={fmAll['n']}, ROI post {pct(fmAll['roi_post_fee'])}, game-cluster 95% CI {cip(fmAll.get('roi_post_fee_boot95_cluster'))}.
- **Per-sport H1:** 
| Sport | Sync n / dates | Sync ROI post | Sync date 95% CI | Stale n / dates | Stale ROI post | Stale date 95% CI |
|---|---|---|---|---|---|---|
{chr(10).join(h1rows)}
- NFL stale is positive (+{pct(cells['H1_STALE_DIVPOS_NFL']['roi_post'])}) but rests on only n={cells['H1_STALE_DIVPOS_NFL']['n']} bets over {cells['H1_STALE_DIVPOS_NFL']['n_dates']} ET dates (p={num(cells['H1_STALE_DIVPOS_NFL']['p_used'],3)}), so it does not replicate the hypothesis and fails the >=15-date gate. No sport shows a robust positive sync or stale cell.

### Secondary H1 splits (selected; all in multiplicity ledger)

- Age asymmetry (sync, div>0): mid bucket n={cells['DIVPOS_SYNC_AGEASYM_MID']['n']}, ROI {pct(cells['DIVPOS_SYNC_AGEASYM_MID']['roi_post'])}; >+30 min n={cells['DIVPOS_SYNC_AGEASYM_GT30']['n']}, ROI {pct(cells['DIVPOS_SYNC_AGEASYM_GT30']['roi_post'])}. No profitable bucket.
- Book-stale vs Kalshi-stale: book-stale n={cells['DIVPOS_BOOKSTALE']['n']}, ROI {pct(cells['DIVPOS_BOOKSTALE']['roi_post'])} {cip(cells['DIVPOS_BOOKSTALE']['roi_ci_date'])}; Kalshi-stale n={cells['DIVPOS_KSTALE']['n']}, ROI {pct(cells['DIVPOS_KSTALE']['roi_post'])} {cip(cells['DIVPOS_KSTALE']['roi_ci_date'])}. Small Kalshi-stale sample (4 dates) and not significant.
- Div<=0 comparison: sync n={cells['DIVNEG_SYNC']['n']}, ROI {pct(cells['DIVNEG_SYNC']['roi_post'])}; stale n={cells['DIVNEG_STALE']['n']}, ROI {pct(cells['DIVNEG_STALE']['roi_post'])}. All eligible: sync {pct(cells['ALL_ELIG_SYNC']['roi_post'])}, stale {pct(cells['ALL_ELIG_STALE']['roi_post'])}. Negative across the board.
- n_books buckets (sync div>0): <=10 n={cells['DIVPOS_SYNC_NB_LE10']['n']}, {pct(cells['DIVPOS_SYNC_NB_LE10']['roi_post'])}; 11-19 n={cells['DIVPOS_SYNC_NB_11_19']['n']}, {pct(cells['DIVPOS_SYNC_NB_11_19']['roi_post'])}; >=20 n={cells['DIVPOS_SYNC_NB_GE20']['n']}, {pct(cells['DIVPOS_SYNC_NB_GE20']['roi_post'])}. Non-monotonic, all CIs span zero.
- Ask bands (sync div>0): 0.20-0.50 ROI {pct(cells['DIVPOS_SYNC_ASK20_50']['roi_post'])}; 0.80-0.99 ROI {pct(cells['DIVPOS_SYNC_ASK80_99']['roi_post'])}; |offset|<=1 ROI {pct(cells['DIVPOS_SYNC_OFFSET_LE1']['roi_post'])}. Same negative pattern for stale.

## H2: thin vs liquid markets (sync and stale, div>0, ask 0.50-0.99, spread<=0.05)

| Sport | Sync thin (n_books<=10) | Sync liquid (n_books>=20) | Stale thin | Stale liquid | Thin-minus-liquid contrast |
|---|---|---|---|---|---|
{chr(10).join(h2rows)}

- Pooled sync: {h2pooled}
- **H2 conclusion:** No replicated thin-market edge. NBA sync thin was nominally +{pct(cells['H2_SYNC_THIN_NBA']['roi_post'])} (n={cells['H2_SYNC_THIN_NBA']['n']}, 6 dates, date CI {cip(cells['H2_SYNC_THIN_NBA']['roi_ci_date'])}), but the thin-minus-liquid contrast p-values were {num(cells['H2_THIN_MINUS_LIQUID_NBA'].get('roi_diff_date_p'),3)} (date) / {num(cells['H2_THIN_MINUS_LIQUID_NBA'].get('roi_diff_game_p'),3)} (game) and it does not survive multiplicity. NFL and NHL thin cells have n<50 (NFL sync thin n=8 on 1 game/1 date; NHL sync thin n=3 on 1 game/1 date), so thin-vs-liquid is underpowered for those sports.

## Calibration / model gate

Logistic model fit on Dec 3-10 (n={cs['train_n']:,}, {cs['train_dates']} dates) and tested on Dec 11-26 (n={cs['test_n']:,}, {cs['test_dates']} dates, 963 games). Test losses:

| Metric | Model | B1_market_close | Kalshi mid | Book fair |
|---|---|---|---|---|
| Brier | {num(cs['model_brier'],5)} | {num(cs['brier_b1'],5)} | {num(cs['brier_mid'],5)} | {num(cs['brier_book'],5)} |
| Log-loss | {num(cs['model_logloss'],5)} | {num(cs['logloss_b1'],5)} | {num(cs['logloss_mid'],5)} | {num(cs['logloss_book'],5)} |

- Deltas are model minus baseline (positive = model worse): Brier vs B1 +{num(cs['model_brier']-cs['brier_b1'],5)} (date CI {ciraw(cal['CAL_TEST_brier_model_vs_B1_market_close']['ci_date'])}, p_date={num(cal['CAL_TEST_brier_model_vs_B1_market_close']['p_date'],3)}, p_game={num(cal['CAL_TEST_brier_model_vs_B1_market_close']['p_game'],4)}); Brier vs Kalshi mid +{num(cs['model_brier']-cs['brier_mid'],5)} (date CI {ciraw(cal['CAL_TEST_brier_model_vs_Kalshi_mid']['ci_date'])}, p_date={num(cal['CAL_TEST_brier_model_vs_Kalshi_mid']['p_date'],3)}, p_game={num(cal['CAL_TEST_brier_model_vs_Kalshi_mid']['p_game'],4)}); log-loss vs B1 +{num(cs['model_logloss']-cs['logloss_b1'],5)}; log-loss vs mid +{num(cs['model_logloss']-cs['logloss_mid'],5)}.
- The model **fails** the calibration gate: it does not beat B1 or Kalshi mid on either Brier or log-loss. The Kalshi mid is the strongest probability baseline (Brier {num(cs['brier_mid'],5)}, log-loss {num(cs['logloss_mid'],5)}), reinforcing that the observed "divergence" is not a simple mispricing signal.
- Fitted coefficients: logit(mid) {num(cs['coef']['logit_mid'],3)}, logit(book fair) {num(cs['coef']['logit_fair'],3)}, div {num(cs['coef']['div'],3)}, log1p(n_books) {num(cs['coef']['log1p_nb'],3)}, log1p(k_age) {num(cs['coef']['log1p_kage'],3)}, log1p(b_age) {num(cs['coef']['log1p_bage'],3)}.

## Mandatory feature discovery (all candidates logged; all in BH/Holm)

- {len(fdp_rows)} Dec-panel candidates from verified local tables (walk-forward Dec 3-10 -> Dec 11-26) and {len(fdm_rows)} multi-season book-side cells across {len(fd_names)} unique candidates (NBA: f_rest_days, f_b2b, f_travel, f_pace, f_dvp, f_p_pf36, f_blowout_rate; NFL: f_target_share, f_route, f_snap, f_line_vs_modal; NHL: f_b2b, f_toi, f_pp_share).
- Panel candidates (incremental Brier/log-loss delta; positive = candidate worse):

| Candidate | n | Delta Brier | Delta log-loss | p_used |
|---|---|---|---|---|
{chr(10).join(fdp_lines)}

- Multi-season book-side candidates on `fs_parlay_legs` real-vig main-line rows: all tested candidates had **numeric-zero increments (treated as null p=1.0)** because the supplied `f_*` columns are orthogonalized/residualized against `fair`/`hit` (verified `corr(hit)` ~1e-17 and `corr(fair)` ~1e-9); `f_line_vs_modal` has no variation and is logged as skipped (p=None). No multiseason candidate improves Brier/log-loss or yields significant OOS signal.
- **Multiplicity:** {comb['n_cells_total']} ledger cells total, **{comb['n_cells_tested']} tested p-values** entering BH/Holm; **{len(sig)} pass q<=0.05 and Holm<=0.05**. Smallest q={num(minq['q_bh'],4)} (Holm={num(minq['p_holm'],4)}) at `{minq['cell_id']}`. The panel candidate with the smallest nominal p was `cand_kalshi_oi_log` (p={num(fdp_rows[2]['p_used'],4)}, delta Brier {num(fdp_rows[2]['delta_brier'],6)} — wrong direction, worse); `cand_kalshi_volume_log` p={num(fdp_rows[3]['p_used'],4)} also worse. Nothing survives correction, and nothing is economically meaningful.

## H3: NFL receiving-yard repeated one-sided pre-tip moves (INCONCLUSIVE)

- Audit of `prop_lines` NFL `player_reception_yds` snapshot structure by season: 2023-24 2,075 single / 336 double / **0 triple**; 2024-25 2,374 single / 7 double / **22 triple** (5 events); 2025-26 1,384 single / 135 double / **1,038 triple** (94 events, 269 players); 2026-27 absent. Triple sequences: 2024-25 22 (2 UP signals); 2025-26 1,038 (24 UP, 12 DOWN, 1,002 NONE; 970 matched outcomes; 36 signal sequences).
- Matched signal sequences are tiny: n={h3d.get('n_signal_sequences')} overall ({h3rows}). Descriptive book pre-fee ROI is unadjusted, tiny-sample, and not a real-Kalshi OOS claim; the 2024-25 -> 2025-26 persistence test has only 2 signal sequences in the earlier season and no 2026-27 data, so **H3 is INCONCLUSIVE**. No multi-season persistence or later-season validation claim is made.
- **Maker data:** `shadow_sim` has {h3.get('shadow_sim_sports')} and 0 NFL rows (dates {h3.get('shadow_sim_dates')}). Per CoS-064 G3, no NFL fill-conditional maker simulation or maker-ROI claim is made.

## Gate evaluation

| EDGE gate requirement | Result |
|---|---|
| Fee-adjusted OOS ROI at real prices > 0 | **FAIL**: P1 {pct(P1['roi_post'])} full panel / {pct(fmP1['roi_post_fee'])} OOS test; P2 {pct(P2['roi_post'])} full / {pct(fmP2['roi_post_fee'])} OOS test |
| Both game- and ET-date-clustered 95% CI lower bounds > 0 | **FAIL**: P1 date CI {cip(P1['roi_ci_date'])}, game CI {cip(P1['roi_ci_game'])}; P2 date {cip(P2['roi_ci_date'])}, game {cip(P2['roi_ci_game'])} |
| BH q <= 0.05 and Holm <= 0.05 | **FAIL**: {len(sig)}/{comb['n_cells_tested']} cells pass; smallest q={num(minq['q_bh'],4)} |
| n >= 50 bets over >= 15 ET dates | **PASS** for P1 (n={P1['n']}, {P1['n_dates']} dates; OOS test n={fmP1['n']}, 15 dates) and P2 (n={P2['n']}, {P2['n_dates']} dates; test n={fmP2['n']}, 15 dates) |
| Consistent direction across full-season folds | **INCONCLUSIVE**: no prior-season mapped Kalshi game quotes; available 2026-27 fold is negative |
| Model beats B1_market_close and Kalshi mid on Brier and log-loss | **FAIL**: model Brier {num(cs['model_brier'],5)} vs B1 {num(cs['brier_b1'],5)} / mid {num(cs['brier_mid'],5)}; log-loss {num(cs['model_logloss'],5)} vs {num(cs['logloss_b1'],5)} / {num(cs['logloss_mid'],5)} |
| Price-matched placebo comparison | No significant edge: P1 real {pct(P1['roi_post'])} vs placebo mean {pct(-0.04570386004990022)} (p=0.193); P2 real {pct(P2['roi_post'])} vs placebo {pct(-0.03650289815609238)} (p=0.689) |

## Verdict, why, and next branches

**Verdict: NO EDGE.** The primary hypothesis that synchronized multi-book divergences predict closing movement and profitable post-fee returns better than stale ones is **not supported**: both P1 and P2 lose ~3.8-4.2% post-fee on the full Dec-2026 panel (P1 OOS test -5.50%), both cluster-CI lower bounds are negative, the sync-minus-stale difference is small and insignificant, the logistic model loses to B1 and Kalshi mid on Brier/log-loss, and 0 of {comb['n_cells_tested']} tested cells pass BH/Holm. Directionally sync is slightly better than stale (ROI +{pp(roi_diff)}, movement +{num(D12['move_diff_date'][0],5)}), which is consistent with a small adverse-selection gradient, but it is far below the spread+fee hurdle and statistically weak. H2 thin-vs-liquid is underpowered outside NBA and shows no robust edge; H3 is INCONCLUSIVE; the multi-season Kalshi walk-forward is INCONCLUSIVE.

**Why:** average divergence (+1.4c sync, +2.2c stale) is small versus the real ask spread/fee, and real Kalshi asks are already sharper than book fair (Kalshi mid has the best Brier/log-loss). The apparent discounts behind FBQ-988's losing divergences are therefore better explained by pricing noise/spread/fee and Kalshi accuracy than by exploitable stale-book pricing.

**2 next branches:**
1. Acquire >=15+ prior-season real Kalshi game quotes plus synchronized multi-book snapshots with receipt timestamps to test cross-season persistence and late-info ordering; reconstruct Kalshi quote-age asymmetry and exact alt-line book quotes.
2. Test execution/queue/maker effects only where fill-conditional shadow data exist (NBA/NHL/NCAAB) using FBQ-400 `maker_fill_simulator` on populated shadow data; separately quantify book-stale vs Kalshi-fresh receipt latency and cancellation probabilities before any maker claim.

## Artifacts and disk hygiene

- Report: `research/freebuff_runs/{STUDY}.md`
- Metrics JSON: `research/freebuff_runs/{STUDY}.json`
- Script: `research/freebuff_runs/{STUDY}.py` (driver orchestrating `research/freebuff_runs/fbq1001_work/*.py`)
- Compact work JSONs/scripts: `research/freebuff_runs/fbq1001_work/` (preregistration.md, panel_eval.json, feature_discovery_panel.json, feature_discovery_multiseason.json, h3_nfl_receiving.json, combined_ledger.json, f3_audit.json, frozen_*.json, and build/eval scripts)
- OOS predictions `research/freebuff_runs/{STUDY}_preds.csv` were created (10,063 test rows, columns p_model, p_market, ask, outcome, et_date, game_id, fold plus diagnostic fields) and evaluated with `frozen_evaluator` (variants FBQ-1001_TEST_ALL, FBQ-1001_P1_SYNC_DIVPOS, FBQ-1001_P2_STALE_DIVPOS), then **deleted per disk hygiene** because the verdict is NO EDGE (not a certified EDGE/DEPLOYABLE FIX winner). Intermediate panel parquets were also deleted; shared input parquets and other studies' files were not touched.
- No `MASTER_FINDINGS.md` append was made (not authorized as findings owner).

## 5-line verified summary for findings owner

OOS metric (frozen_evaluator, test-only P1 SYNC div>0, p_market=real ask, exact taker fee): fee-adjusted ROI {pct(fmP1['roi_post_fee'])} (pre-fee {pct(fmP1['roi_pre_fee'])}); full Dec-2026 primary P1 post-fee ROI {pct(P1['roi_post'])}, P2 {pct(P2['roi_post'])}.
95% CI: P1 OOS test game-cluster bootstrap {cip(fmP1.get('roi_post_fee_boot95_cluster'))}; full-panel ET-date cluster {cip(P1['roi_ci_date'])} and game-cluster {cip(P1['roi_ci_game'])}.
n = {fmP1['n']} OOS test bets / 15 ET dates / {fmP1['n_clusters']} games (full Dec panel {P1['n']} / {P1['n_dates']} dates / {P1['n_games']} games; stale full {P2['n']} / {P2['n_dates']} dates; test stale {fmP2['n']}).
Verdict: NO EDGE (primary gate fails; BH/Holm 0/{comb['n_cells_tested']} pass; model loses to B1 and Kalshi mid; H2 thin/liquid no robust edge; H3 and multi-season Kalshi folds INCONCLUSIVE; no maker claim).
Artifacts: research/freebuff_runs/{STUDY}.md; research/freebuff_runs/{STUDY}.json; research/freebuff_runs/{STUDY}.py; OOS preds CSV created/evaluated then deleted per disk hygiene (NO EDGE); compact work JSONs/scripts in research/freebuff_runs/fbq1001_work/.
"""
REPORT.write_text(md)
print("wrote",REPORT,METRICS)
print("verdict NO EDGE; report lines",len(md.splitlines()),"metrics keys",len(metrics))
