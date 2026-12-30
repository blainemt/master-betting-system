#!/usr/bin/env python3
"""Build final compact metrics JSON + markdown report for 00_FBQ-CLONE-20261229-1944."""
import csv, json, os, time
from pathlib import Path

ROOT = Path("/workspace/master-betting/research/freebuff_runs")
WORK = ROOT / "fbq_prot_mirror_extreme_work"
OUT_MD = ROOT / "clone_prot-mirror-extreme-no-ceilings.md"
OUT_JSON = ROOT / "clone_prot-mirror-extreme-no-ceilings.json"

def load(name):
    with open(WORK / name, encoding="utf-8") as f:
        return json.load(f)

def pct(x, d=2):
    return "n/a" if x is None else f"{100*x:+.{d}f}%"

def num(x, d=4):
    return "n/a" if x is None else f"{x:.{d}f}"

def main():
    r = load("agent37_result.json")
    frozen_raw = load("eval_primary.json")
    fm = frozen_raw.get("metrics", frozen_raw)
    blind = load("blind_primary.json")
    prereg = load("prereg.json")
    with open(WORK / "multiple_testing_ledger.csv", newline="", encoding="utf-8") as f:
        ledger_rows = list(csv.DictReader(f))

    fkeys = ["n","brier","brier_model","brier_market","brier_skill_vs_market","log_loss",
             "log_loss_market","ece_10bin","roi_pre_fee","roi_post_fee","roi_one_contract_post_fee",
             "hit_rate","p_value_roi_post_fee_le0","roi_post_fee_boot95_cluster",
             "roi_post_fee_boot95_row","n_effective_cluster","n_clusters","cluster_col"]
    frozen_metrics = {k: fm.get(k) for k in fkeys if fm.get(k) is not None}
    blind_summary = {k: blind.get(k) for k in
                     ["result","reproduction_ok","promotion_edge","split","blocks","edge_notes","comparisons","claim_checks"] if k in blind}

    joint_compact = {}
    for k, v in r["joint"].items():
        if isinstance(v, dict):
            joint_compact[k] = {kk: vv for kk, vv in v.items() if kk != "per_game"}
        else:
            joint_compact[k] = v

    maker_compact = {k: r["maker"].get(k) for k in
                     ["available","shadow_rows","total_rows","ncaab_total_rows","n_dates","prot_rows","maker_claim_allowed","note"]}
    maker_compact["arms"] = [
        {k: a.get(k) for k in ["arm","n","n_fill","fill_rate","y_fill","y_all","adverse_selection_vs_all","fill_roi_ceil"]}
        for a in r["maker"].get("arms", [])
    ]

    conservative_hits = []
    for row in ledger_rows:
        try:
            q = float(row.get("q_bh_conservative") or "nan")
        except Exception:
            q = float("nan")
        if q <= 0.05:
            conservative_hits.append({k: row.get(k) for k in
                ["variant_id","tier","n","hit_rate","mean_ask","roi","p_value","t_date_cluster","q_bh_conservative"]})

    cells = r["formal_cells"]
    gate = r["gate"]
    verdict = "NO EDGE / INCONCLUSIVE"
    final = dict(
        study=r["study"],
        title=prereg["title"],
        generated_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        verdict=verdict, edge=False, deployable_fix=False,
        preregistration=prereg,
        fixed_split=r["fixed_split"],
        data_coverage=r["coverage"],
        formal_cells=cells,
        formal_cells_summary=dict(n_cells=len(cells), n_passing_all=int(gate["cells_passing_all"]),
                                  bh_primary_hits=int(gate["bh_primary_hits"]),
                                  min_q_bh_primary=min((c.get("q_bh_primary") for c in cells if c.get("q_bh_primary") is not None), default=None)),
        walk_forward=r["walk_forward"],
        calibration=r["calibration"],
        joint=joint_compact,
        booster=r["booster"],
        ladder=r["ladder"],
        maker=maker_compact,
        frozen_evaluator=dict(variant="C02_HIGHALT_NO_CEILING_93_97_DEC2026_KALSHI_REAL_ASK",
                              selection="high-alt NO ceiling ask 0.93-0.97, real Kalshi ask, frozen p_model=p_market, exact taker fee",
                              metrics=frozen_metrics),
        blind_recompute=blind_summary,
        gate=gate,
        ledger=dict(path="research/freebuff_runs/fbq_prot_mirror_extreme_work/multiple_testing_ledger.csv",
                    rows=len(ledger_rows), n_formal=12,
                    conservative_bh_le_0_05=conservative_hits,
                    note="Primary BH over 12 pre-registered formal cells; conservative BH over all 103 ledger rows. All 5 conservative hits are negative-ROI/inverse or correlation diagnostics; zero positive-EV rows."),
        guardrails=dict(
            sqlite_opened=False, translated_main_fair_used=False, synthetic_ask_used=False,
            et_slate_date_required=True, max_eval_slate_date="2026-12-26", nov28_29_rows=0,
            real_kalshi_ask_only=True, exact_taker_fee="ceil(0.07*p*(1-p)*100)/100 per contract; flat-$1 contracts=1/ask",
            maker_claim_allowed=False,
            no_overwrite_guard=True, git_tracked_targets_before_write=False,
            research_only=True, no_bets_orders_apis_live_edits=True,
            compute_offloaded_to_agent37=True,
            agent37_batch_id="09c8e60801c64172a93f13bbe0499406", agent37_job_seconds=38.344,
            agent37_runtime_seconds=54.009, agent37_estimated_cost_usd=0.00042374,
        ),
        artifacts=dict(
            report="research/freebuff_runs/clone_prot-mirror-extreme-no-ceilings.md",
            metrics="research/freebuff_runs/clone_prot-mirror-extreme-no-ceilings.json",
            scripts=["research/freebuff_runs/fbq_prot_mirror_extreme_work/fbq_clone_prot_mirror_extreme_study.py",
                     "research/freebuff_runs/fbq_prot_mirror_extreme_work/build_totals_panel.py",
                     "research/freebuff_runs/fbq_prot_mirror_extreme_work/build_prot_panel.py",
                     "research/freebuff_runs/fbq_prot_mirror_extreme_work/build_report.py"],
            ledger="research/freebuff_runs/fbq_prot_mirror_extreme_work/multiple_testing_ledger.csv",
            prereg="research/freebuff_runs/fbq_prot_mirror_extreme_work/prereg.json",
            frozen_eval="research/freebuff_runs/fbq_prot_mirror_extreme_work/eval_primary.json",
            blind_recompute="research/freebuff_runs/fbq_prot_mirror_extreme_work/blind_primary.json",
            preds_dump="deleted after frozen_evaluator/blind_recompute per disk hygiene",
        ),
    )
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(final, f, indent=2)

    cov = r["coverage"]
    L = []
    L.append("# 00_FBQ-CLONE-20261229-1944-prot-mirror-extreme-no-ceilings")
    L.append("")
    L.append("**Verdict: NO EDGE / INCONCLUSIVE** (`EDGE=False`, `DEPLOYABLE_FIX=False`).")
    L.append("")
    L.append(f"- Run (UTC): {final['generated_utc']}; pre-registered formal cells=12; B=2000 date- and game-cluster bootstrap; BH q across 12 formal cells (+ conservative BH across 103 ledger rows).")
    L.append("- Research only: zero bets/RFQs/API calls; zero SQLite opened; `translated_main_fair` used=0; exact taker fee `ceil(0.07*p*(1-p)*100)/100`; ET `slate_date`; max date 2026-12-26; Nov 28-29 excluded; no git commit/push; no existing git-tracked report overwritten.")
    L.append("")
    L.append("## 1. Strongest Counterargument First")
    L.append("")
    L.append("- **No pre-Dec-3 quote rows and no *PROT quote panel.** `quote_time_log` starts 2026-12-03T06:10Z, so the fixed train slice (<= 2026-12-02) has zero rows; every formal cell is a static no-fit price/line rule. `quote_time_log` has **0 true *PROT series rows**; true *PROT YES 85-95c legs exist only in `real_kalshi_combos.jsonl` leg-grades (429 hit/miss legs overall, 408 NBA, 5 ET dates), which is outcome context only and never an ROI panel.")
    L.append("- **Active settled sports cover only 3 of the 6 requested, not 6.** Dec-2026 `quote_time_log` contains NBA/NCAAB/NHL/NFL, and the derived settlement file has NBA/NCAAB/NHL finalized outcomes only (NFL settled game-total rows = 0; MLB and WNBA are out of season in December). Settlement gaps also remove Dec 14, 19, 20, 24, leaving 19 ET dates.")
    L.append("- **No extreme NO ceiling cell clears the gate.** Broad high-alt NO ceilings (C01) lose -1.88% post-fee (t=-1.77, q=0.15); the only nominally positive band (C02, NO ask 0.93-0.97) is +0.21% with t=+0.20 and 95% date CI [-1.69%, +2.13%]. Upper ceilings (C03 >0.95) lose -3.18% (t=-2.38), and NHL NO ceilings (C07, includes NO Over 9.5 goals) lose -5.01% (t=-2.05).")
    L.append("- **Cheap extreme YES tails are a lottery, not an edge.** C08 (high-alt YES ask <=0.05) shows +44.7% mean ROI on n=240 but t=+1.08 and a 95% date CI of [-34.1%, +126.9%]; the 0.05-0.10 tail (C09) loses -27.5% (t=-2.74). Mirror low-alt YES floors (C10) lose -2.31% (t=-2.30).")
    L.append("- **Boosters are near-independent but near-fair, not accretive enough.** On 35 overlapping NBA games (5 ET dates), true *PROT YES floors and high-alt NO ceilings co-occur at 1.016x the independence product (phi=0.028, Fisher p=1.0); one PROT floor + one NO ceiling multiplies payout by ~1.22x on average, but the PROT floor itself is a negative-EV leg and the core NO ceiling band adds only +0.21% post-fee. In the 1000x game-cluster ladder sim, PROT + NO ceiling needs ~70 legs for 1000x with empirical joint survival ~0.1% and wide CIs [-100%, +100%]; with RFQ haircut ROI is -67.9% to -100%.")
    L.append("- **Maker claims are not allowed.** `shadow_sim.parquet` has 0 true *PROT rows and only 10 ET dates (<15), NCAAB totals only; the fill-conditional simulator is diagnostic only. Extreme NO ceiling fill arms show negative adverse selection (-8.8pp to -22.8pp) and negative fill ROI (-9.6% to -29.1%).")
    L.append("")
    L.append("## 2. Data, Split and Guardrail Audit")
    L.append("")
    L.append(f"- **F3 panel (real Kalshi asks):** `quote_time_log` 624 snapshots (2026-12-03..2026-12-30 files), pre-tip game-total rows compact panel={cov['quote_panel_rows_raw']:,}; filtered universe={cov['universe_rows']:,} legs, {cov['universe_tickers']:,} tickers, {cov['universe_games']} games, **{cov['universe_dates']} ET dates** ({cov['date_range'][0]}..{cov['date_range'][1]}), gate(15+ dates & 23k+ legs)={cov['coverage_gate']}. By sport: NBA {cov['by_sport']['NBA']['rows']} legs/{cov['by_sport']['NBA']['games']} games/{cov['by_sport']['NBA']['dates']} dates; NCAAB {cov['by_sport']['NCAAB']['rows']}/{cov['by_sport']['NCAAB']['games']}/{cov['by_sport']['NCAAB']['dates']}; NHL {cov['by_sport']['NHL']['rows']}/{cov['by_sport']['NHL']['games']}/{cov['by_sport']['NHL']['dates']}. NFL=0 settled rows.")
    L.append(f"- **Entry and filters:** per game_key, pregame snapshot closest to 30 min before tip (0 < minutes_to_tip <= 120; tie-break earlier), `quote_ts < game_start_utc` on 100% of rows; `ask_valid` on universe 100% (14 raw invalid rows filtered); `0 < bid <= ask`, `spread <= 0.05`, `0 < ask < 1`; settled finalized yes/no only. `main_line` = rank-1 line (tie-break closest yes mid to 0.50).")
    L.append("- **Line-gap definitions (pre-registered):** high-alt = `line - main_line >= +15` for NBA/NCAAB, `>= +2` for NHL; low-alt = `<= -15` for NBA/NCAAB, `<= -2` for NHL. Entry snapshot is real top-of-book asks/bids; no model or synthetic fair is used anywhere.")
    L.append(f"- **ET slate dates & holdout:** slate_date from `game_start_utc -> America/New_York`; max date {cov['max_date']}; Nov 28-29 rows={cov['nov28_29_rows']}; Dec 27+ sealed and excluded; `settlements_le_2026_12_26.jsonl` is the derived settlement source (read-only JSONL). Settlement coverage has gaps on Dec 14, 19, 20, 24.")
    L.append(f"- **PROT outcome context:** `real_kalshi_combos.jsonl` leg-grades yielded 429 true *PROT YES 85-95c hit/miss legs overall, of which {r['joint']['prot_band_rows']} are NBA legs over {r['joint']['prot_band_dates']} ET dates (Dec 21, 22, 23, 25, 26) and 35 games (all 35 NBA games overlap F3 NBA totals); 0 true *PROT series rows in `quote_time_log`. Used only for joint-correlation diagnostics, never for ROI/EDGE claims.")
    L.append("- **CoS-064 Guardrail 1:** `synthetic_ask_used=False`; `translated_main_fair_used=False`; all prices are real Kalshi asks/bids. **Guardrail 2:** full multi-date F3 coverage 19 ET dates / 30,158 legs from `quote_time_log` + `results`/settlements, ET joins only. **Guardrail 3:** no maker-priced ROI/EDGE claim; `maker_fill_simulator.py` run on `fbq404_work/shadow_sim.parquet` (diagnostic only, 10 dates, 0 PROT rows). **CoS-108:** all bootstrap/ladder/maker compute ran on Agent37 Tier 2 batch `09c8e60801c64172a93f13bbe0499406` (4 vCPU/8 GB, job 38.344 s, runtime 54.009 s, cost $0.000424); local Python only formatted outputs and ran frozen/blind evaluators.")
    L.append("")
    L.append("## 3. Formal Pre-Registered Cells (n=12, exact taker fee, real asks)")
    L.append("")
    L.append("| cell | n | dates | games | hit | mean ask | hit−ask pp | ROI post-fee | 95% date CI | p (2-sided) | date-cluster t | BH q | exact-inverse ROI |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|")
    for c in cells:
        ci = c.get("ci95_date") or [None, None]
        inv = c.get("inverse") or {}
        L.append(f"| {c['id']} | {c.get('n')} | {c.get('n_dates')} | {c.get('n_games')} | {num(c.get('hit_rate'))} | {num(c.get('mean_ask'))} | {100*c.get('mean_y_minus_ask',0):+.2f} | {pct(c.get('roi'))} | [{pct(ci[0])}, {pct(ci[1])}] | {num(c.get('p_date_two'))} | {num(c.get('t_date_cluster'),2)} | {num(c.get('q_bh_primary'))} | {pct(inv.get('roi'))} |")
    L.append("")
    L.append("- All 12 pre-registered cells have n>=50. Cell C02 is the nominated core booster band and is the primary slice for `frozen_evaluator.py` / `blind_recompute.py`; C01 is the broad high-alt NO ceiling hypothesis; C05-C07 split by active settled sport (NFL/MLB/WNBA unavailable as noted); C08-C09 test the cheap extreme Over tails; C10-C11 are mirror low-alt YES floors and left-tail NO; C12 is a tight-spread variant of C02.")
    L.append("- **BH q across 12 formal cells: 0 cells at q<=0.05** (smallest q=0.0540 for C03 and C09, both negative ROI). **Cells passing all gate conditions: 0** (need positive EV, n>=50, date-cluster t>=3.0, BH q<=0.05, 95% bootstrap CI lower>0).")
    L.append("- **Walk-forward stability (static no-fit rules; 3 chronological folds WF1 12-03..12-10, WF2 12-11..12-18, WF3 12-19..12-26):** C01 loses in all 3 folds (-0.7%, -4.1%, -0.8%); C02 is +1.1%, -1.5%, +1.0% (no fold |t|>=1); C05 NBA is +1.1%, -0.9%, +0.0%; C07 NHL is -7.4%, +3.7%, -13.7% (WF3 n=25, t=-3.23); C08 tail is +108%, -24%, +25% (variance-driven); C10 floor loses in all 3 folds (-2.7%, -0.6%, -4.1%, WF3 t=-3.10). No cell is consistently positive with |t|>=3 across folds.")
    L.append("")
    L.append("## 4. Extreme Tail-Total / High-Alt NO Ceiling Calibration and Booster Accounting")
    L.append("")
    L.append("| side | ask band | n | dates | mean ask | hit | hit−ask pp | ROI post-fee | date-cluster t |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for b in r["calibration"]:
        L.append(f"| {b['side']} | {b['band']} | {b['n']} | {b['dates']} | {num(b['mean_ask'])} | {num(b['hit_rate'])} | {100*b['hit_minus_ask']:+.2f} | {pct(b['roi'])} | {num(b['t_date'],2)} |")
    L.append("")
    L.append("- NO ceilings in 0.93-0.95 and 0.95-0.97 hit slightly above ask (+1.01pp and +1.39pp) and are near break-even after exact fee (+0.08% and +0.43%); NO ceilings above 0.97 bust sharply (hit 92.4% vs ask 98.6%, ROI -7.20%). YES floors 0.85-0.99 are negative in every band. The extreme left tail (NO <=0.05) is strongly negative (-47.8%).")
    L.append("")
    L.append("| booster band | n | mean ask | hit | payout multiplier / leg | hit/ask | flat-$ ROI post-fee | legs for 1000x at mean ask | independent joint hit at 1000x |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for k, b in r["booster"].items():
        L.append(f"| {k} | {b['n']} | {num(b['mean_ask'])} | {num(b['hit_rate'])} | {b['payout_multiplier_per_leg']:.4f}x | {b['hit_over_ask']:.4f} | {pct(b['roi_flat_dollar'])} | {b['legs_for_1000x_at_mean_ask']:.1f} | {100*b['independent_hit_for_1000x_at_mean_hit']:.4f}% |")
    L.append("")
    L.append("- Each high-alt NO ceiling leg multiplies parlay payout by ~1.05x-1.10x and costs ~1.0%-3.7% hit probability; to reach 1000x requires ~76-141 legs at mean ask, with independence joint hit probability only ~0.0004%-0.54%. The nominal best band C02 is +1.21% hit/ask pre-fee and +0.21% post-fee (t=0.20), so boosters do not fix negative *PROT floor EV; they only scale a negative-EV base.")
    L.append("")
    L.append("## 5. Joint Correlation vs *PROT YES Floors and Ladder Simulation")
    L.append("")
    L.append("| comparison | games | dates | P(floor all hit) | P(NO ceiling all hit) | P(both) | independence product | ratio | phi | Fisher p |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for label, key in [("*PROT YES 85-95 vs high-alt NO ceiling (all)", "prot_vs_no_ceiling_all"),
                       ("*PROT YES 85-95 vs core NO ceiling 0.93-0.97", "prot_vs_no_ceiling_core"),
                       ("STD low-alt YES floor 0.90+ vs high-alt NO ceiling (proxy)", "proxy_std_floor_vs_no_ceiling")]:
        j = r["joint"][key]
        L.append(f"| {label} | {j.get('n_games')} | {j.get('n_dates')} | {num(j.get('p_prot_all_hit'))} | {num(j.get('p_ceil_all_hit'))} | {num(j.get('p_both_all_hit'))} | {num(j.get('independence_product'))} | {num(j.get('ratio_vs_independence'),3)} | {num(j.get('phi_coefficient'),3)} | {num(j.get('fisher_two_sided_p'),4)} |")
    L.append("")
    L.append("- **True PROT overlap (35 NBA games, 5 dates):** co-occurrence is 1.016x the independence product (phi=0.028, Fisher p=1.0; date-cluster difference CI [-1.43pp, +4.69pp]); for the core NO ceiling band all 27 games' ceilings hit, so P(both)=P(PROT) exactly and there is zero measurable joint damage. Mean pair asks product=0.8217 → payout multiplier 1.217x per PROT leg + NO ceiling leg. This supports near-independence but cannot rescue the negative-EV PROT floor base, and n=5 dates is far below the 15-date coverage gate.")
    L.append("- **Proxy STD totals (862 games, 19 dates):** P(both)=0.7842 vs independence 0.7955 (ratio 0.986, phi=-0.119, Fisher p=3.7e-5; date-cluster diff CI [-1.42pp, -0.81pp]); date-level Pearson +0.140 / Spearman +0.167 across 19 dates. Same-game YES floor and NO ceiling are mildly negatively co-dependent on all-hit; adding NO ceiling boosters preserves most but not all joint hit rate.")
    L.append("- **100x-1000x parlay ladder simulation (35 overlapping NBA games, 5 dates, game-cluster resampling B=1000):**")
    L.append("")
    L.append("| target | pool | haircut | mean k | ticket price | empirical joint survival | naive independence survival | ratio | ROI | p(ROI<=0) |")
    L.append("|---:|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for l in r["ladder"]:
        L.append(f"| {l['target']}x | {l['pool']} | {'RFQ' if l['rfq_haircut'] else 'taker'} | {l['mean_k']:.1f} | {l['mean_ticket_price']:.5f} | {l['empirical_joint_survival']:.4f} | {l['naive_independence_survival']:.5f} | {l['survival_ratio_vs_naive']:.2f} | {pct(l['roi'])} | {l['p_roi_le0']:.3f} |")
    L.append("")
    L.append("- Ladder ROIs have percentile CIs [-100%, +100%] at all targets and p(ROI<=0) of 0.98-1.00; positive mean ROI at some taker targets is driven by rare jackpot sims. With RFQ haircut, 500x/1000x combined-pool ROI is negative (-16.2% to -67.9%) and survival is <=0.5%. Ladder cells are descriptive only (5 dates, not pre-registered formal ROI cells).")
    L.append("")
    L.append("## 6. Maker Fill-Conditional Diagnostic & Multiplicity")
    L.append("")
    mk = r["maker"]
    L.append(f"- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: rows={mk.get('shadow_rows')}, NCAAB total rows={mk.get('total_rows')}, ET dates={mk.get('n_dates')} (<15), true *PROT rows={mk.get('prot_rows')}. `maker_claim_allowed={mk.get('maker_claim_allowed')}`. {mk.get('note')} Diagnostic arms only:")
    L.append("")
    L.append("| arm | n | n_fill | fill rate | y_fill | y_all | adverse vs all | fill ROI ceil |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for a in mk.get("arms", []):
        L.append(f"| {a['arm']} | {a['n']} | {a['n_fill']} | {num(a['fill_rate'],3)} | {num(a['y_fill'])} | {num(a['y_all'])} | {pct(a['adverse_selection_vs_all'])} | {pct(a['fill_roi_ceil'])} |")
    L.append("")
    L.append("- Extreme NO ceiling maker arms show negative adverse selection (fill hit rate below all quotes by 8.8pp-22.8pp) and negative fill ROI (-9.6% to -29.1%); wider all-total arms are also negative. No maker ROI/EDGE claim is made.")
    L.append(f"- **Multiplicity:** {len(ledger_rows)} ledger rows = 12 formal + 36 walk-forward folds + 12 exact-inverse + 16 calibration + 3 correlation diagnostics + 16 ladder + 8 maker. Primary BH over 12 formal cells: 0 hits at q<=0.05. Conservative BH over 103 rows: 5 hits at q<=0.05, all negative-ROI/inverse or correlation diagnostics (C02 inverse, C07 WF3, C09 WF3, C10 WF3, proxy joint correlation); zero positive-EV rows.")
    L.append("")
    L.append("## 7. Frozen Evaluator, Blind Recompute and Verdict")
    L.append("")
    L.append(f"- `frozen_evaluator.py` on primary cell C02 (real ask, taker fee): n={frozen_metrics.get('n')}, brier={frozen_metrics.get('brier'):.12f}, brier_market={frozen_metrics.get('brier_market'):.12f}, brier_skill_vs_market={frozen_metrics.get('brier_skill_vs_market'):.6f}, log_loss={frozen_metrics.get('log_loss'):.12f}, ece_10bin={frozen_metrics.get('ece_10bin'):.12f}, roi_pre_fee={frozen_metrics.get('roi_pre_fee'):.6f}, roi_post_fee={frozen_metrics.get('roi_post_fee'):.6f}, hit_rate={frozen_metrics.get('hit_rate'):.12f}, cluster CI={frozen_metrics.get('roi_post_fee_boot95_cluster')}.")
    L.append(f"- `blind_recompute.py`: result={blind_summary.get('result')}, reproduction_ok={blind_summary.get('reproduction_ok')}, promotion_edge={blind_summary.get('promotion_edge')}, split_status={(blind_summary.get('split') or {}).get('status')}, blocks={blind_summary.get('blocks')}. `p_model=p_market` (no pre-cutoff data), so brier_skill_vs_market=0 and promotion edge fails as expected.")
    L.append(f"- **Gate:** PASS requires every pre-registered cell to clear positive real-fee EV, date-cluster t>=3.0, BH q<=0.05, n>=50, 95% bootstrap CI lower>0, AND `blind_recompute.py` to exit PROMOTE_OK. Cells passing all={gate['cells_passing_all']}; blind PROMOTE_OK=False. Verdict remains **NO EDGE / INCONCLUSIVE**.")
    L.append("- Hard human boundary respected: research only; no live bets/orders/RFQs/API calls/secrets/live wiring; no existing git-tracked report overwritten; per-row prediction dump deleted per disk hygiene after evaluation.")
    L.append("")
    L.append("## 8. Red-Team Checklist (Maya)")
    L.append("")
    L.append("- [x] Chronological split clean; ET slate_date joins only; max date 2026-12-26; no post-tip or holdout leakage; no pre-Dec-3 quote rows (static no-fit cells).")
    L.append("- [x] Exact Kalshi fee `ceil(0.07*p*(1-p)*100)/100`; taker-only claims; maker claims disabled (diagnostic simulator run, no maker ROI claim).")
    L.append("- [x] Multiplicity controlled: 12 pre-registered formal cells; every variant/fold/diagnostic logged; BH q<=0.05 count=0 formal.")
    L.append("- [x] `frozen_evaluator.py` / `blind_recompute.py` rerun; raw prediction dump (`primary_preds.csv`) deleted after evaluation.")
    L.append("- [x] Hard human boundary respected: research only, no live bets/code/DBs/external messages; all new files under `research/freebuff_runs/`.")
    L.append("")
    L.append("## 9. Artifacts")
    L.append("")
    L.append("- `research/freebuff_runs/clone_prot-mirror-extreme-no-ceilings.md`")
    L.append("- `research/freebuff_runs/clone_prot-mirror-extreme-no-ceilings.json`")
    L.append("- `research/freebuff_runs/fbq_prot_mirror_extreme_work/fbq_clone_prot_mirror_extreme_study.py`")
    L.append("- `research/freebuff_runs/fbq_prot_mirror_extreme_work/build_totals_panel.py`")
    L.append("- `research/freebuff_runs/fbq_prot_mirror_extreme_work/build_prot_panel.py`")
    L.append("- `research/freebuff_runs/fbq_prot_mirror_extreme_work/build_report.py`")
    L.append("- `research/freebuff_runs/fbq_prot_mirror_extreme_work/multiple_testing_ledger.csv`")
    L.append("- `research/freebuff_runs/fbq_prot_mirror_extreme_work/prereg.json`")
    L.append("- `research/freebuff_runs/fbq_prot_mirror_extreme_work/eval_primary.json`")
    L.append("- `research/freebuff_runs/fbq_prot_mirror_extreme_work/blind_primary.json`")
    L.append("- Shared inputs read-only: `research/model_continuous/quote_time_log/log/*.parquet`, `research/claude_architect/c5_v3_discovery/settlements_le_2026_12_26.jsonl`, `data/real_kalshi_combos.jsonl` (leg-grades outcome context only), `research/freebuff_runs/fbq404_work/shadow_sim.parquet`, `research/freebuff_runs/maker_fill_simulator.py`.")
    L.append("")

    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(L))
    print("WROTE", OUT_JSON, OUT_JSON.stat().st_size, "bytes")
    print("WROTE", OUT_MD, OUT_MD.stat().st_size, "bytes")

if __name__ == "__main__":
    main()
