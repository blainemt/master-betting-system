#!/usr/bin/env python3
"""Generate the three audit deliverables inside research/freebuff_runs/.
Reads compact summaries; writes only new markdown/jsonl files.
"""
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path("/workspace/master-betting/research/freebuff_runs")
WORK = ROOT / "master_audit_work"

rows = json.load(open(WORK / "all_ideas.json"))
summary = json.load(open(WORK / "inventory_summary.json"))
ma01 = json.load(open(ROOT / "ma01_period_high_price_scan.json"))
ma02 = json.load(open(ROOT / "ma02_period_parity_basis.json"))
ma03 = json.load(open(ROOT / "ma03_period_corr_stacks.json"))

now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
families = sorted(Counter(r["family"] for r in rows).items(), key=lambda kv: -kv[1])
fam_stats = {}
for fam, n in families:
    rs = [r for r in rows if r["family"] == fam]
    fam_stats[fam] = {
        "n": n,
        "dead": sum(1 for r in rs if r["tag"] == "TESTED_DEAD_END"),
        "untested": sum(1 for r in rs if r["tag"] == "UNTESTED_HIGH_LEVERAGE"),
        "claimed_positive": sum(1 for r in rs if r["tag_detail"] == "claimed-positive-needs-redteam"),
    }

# ---------------------------------------------------------------------------
# Candidate audit table (closest to PAPER_TEST_READY; none pass)
# ---------------------------------------------------------------------------
CANDIDATES = [
    dict(rank=1, id="FBQ-WIN85 / W2-D27", name="NBA KXNBAREB YES line 3.5-4.5, ask 85-90c (4+ rebounds)",
         sport="NBA", evidence="F3 Dec-2026 real asks: n=96, 70 games, 17 dates; mean ask 0.884; hit 95.8%; exact-fee ROI +7.30%; date-clustered t=3.31; BH q=0.0378; train +5.7%, test +8.3% (n=60)",
         reject="Post-hoc pick from 351 formal tests / 22 BH hits (5 certified, all subsets of this one slice). Prior-season real-vig outcome-only hit 87.45% (n=1,960; 86.3/86.9/89.1% by season) vs ~89.2% fee break-even. Adjacent lines 1.5/5.5/7.5 are not positive. Forward-leg RFQ ticket haircut turns k=3-12 negative (-1.7% to -8.2%).",
         status="Forward-shadow only; NOT PAPER_TEST_READY"),
    dict(rank=2, id="SLQ-059 / SLQ-062", name="NBA period totals high-price arm (85c nominal; bimodal asks)",
         sport="NBA", evidence="n=83, 44 games, 15 dates; mean ask 0.8498; hit 93.98%; ROI +9.30%; BH q=0.0129; date-clustered CI [7.4%, 13.8%]",
         reject="Parent fails Holm (q=0.168); bimodal ask composition; only 15 dates / 44 games; leave-one-date-out and realistic-slippage fragility; no maker-depth evidence. SLQ-062 verdict: DIAGNOSTIC WATCH ONLY.",
         status="Diagnostic watch; NOT PAPER_TEST_READY"),
    dict(rank=3, id="MA-03 (new)", name="Period corr stack: 1H total NO + 1Q total NO (same game)",
         sport="NBA/NCAAB", evidence="n=302, 302 games, 46 dates; mean product of asks 0.7749; joint hit 0.8477; lift 1.057; ROI at 0% RFQ haircut +7.06%; t=2.14; BH q=0.084; train +8.24%, test +5.77%",
         reject="Not BH-certified (q=0.084) and t<3. Break-even RFQ haircut = 0.932; empirical haircut 0.834-0.862 makes ROI -10.38% to -7.44%. No ask sizes/depth in snapshot; single 49-date season. Real correlation exists (~1.06x) but listed product already prices it.",
         status="Watchlist only; NOT PAPER_TEST_READY"),
    dict(rank=4, id="MA-02 (new)", name="Period total basis: 1H total vs Q1+Q2 totals, delta >= 0.10",
         sport="NBA/NCAAB", evidence="n=182 events, 44 dates; mean price 0.507; hit 57.69%; exact-fee ROI +9.47%; date-clustered t=2.05; BH q=0.185; train +16.0%, test +3.7%",
         reject="Fails BH q<=0.05 (q=0.185) and t<3. Test-period ROI only +3.7%. Delta=0.25 arm train +12.8% -> test +0.03%. 2H-vs-Q3+Q4 cells are negative. Single-season 49-date window.",
         status="Watchlist only; NOT PAPER_TEST_READY"),
    dict(rank=5, id="MA-02 (new)", name="Period winner/total overlay: NBA 2H total 17.5 vs spread-implied fair (n=102)",
         sport="NBA", evidence="n=102, 26 dates; mean cost 0.555; mean payoff 0.657; ROI +12.28% post-fee; t=1.89; p=0.035 one-sided; train +28.8%, test +11.6%",
         reject="Fails multiplicity: 93 overlay cells, BH q=1.0. 26 dates only and tail threshold cells were selected post hoc; no RFQ/depth test; cost split between YES/NO not subjected to maker sim.",
         status="Watchlist only; NOT PAPER_TEST_READY"),
    dict(rank=6, id="FBQ-WIN85", name="NCAAB KXNCAAMBSPREAD YES extreme alt line 90-96c",
         sport="NCAAB", evidence="n=58, 49 games, 15 dates; mean ask 0.949; hit 100%; ROI +4.38%; t=19.16; BH q=1.4e-9; train +4.9%, test +4.0%",
         reject="Small all-hit sample (58 legs, 15 dates); zero variance makes t meaningless; one miss erases ~18 wins; no independent season validation; outside 85-95% core; tail selection after scanning 291 tests.",
         status="Watchlist only; NOT PAPER_TEST_READY"),
    dict(rank=7, id="MA-01 (new)", name="NBA 1H TEAMTOTAL YES 85-90c",
         sport="NBA", evidence="n=305, 179 games, 34 dates; mean ask 0.8706; hit 90.49%; hit-price +3.44pp; exact-fee ROI +2.81%; t=1.10; BH q=1.0; train +6.82%, test +2.10%",
         reject="Not statistically significant (t=1.10) and far from BH (q=1.0 over 63 variants); ROI < 3% and single 49-date season; no RFQ/maker depth test.",
         status="Watchlist only; NOT PAPER_TEST_READY"),
    dict(rank=8, id="FBQ-WIN85", name="NBA KXNBA3PT YES line 0.5, 85-90c",
         sport="NBA", evidence="n=210; ROI +4.2% post-fee; BH q=0.111",
         reject="Fails BH q<=0.05; no forward season replication; 0.5 three-pointer line near market efficiency.",
         status="Not ready"),
    dict(rank=9, id="FBQ-WIN85", name="NHL KXNHLPTS NO line 1.5, 80-85c",
         sport="NHL", evidence="n=416; ROI +3.8% post-fee; BH q=0.348",
         reject="Fails BH q<=0.05 by wide margin; small positive ROI within fee noise.",
         status="Not ready"),
    dict(rank=10, id="FBQ-WIN85", name="NBA KXNBAAST YES line 3.5-4.5, 85-90c",
         sport="NBA", evidence="n=71; ROI +6.1% post-fee; BH q=0.228",
         reject="Small n=71; fails BH q<=0.05; single-month window; no prior-season replication.",
         status="Not ready"),
]

NOT_ELIGIBLE = [
    ("FBQ-704", "Antifragile ladder EDGE/PROMOTE", "Expected-metric gate only; realized P&L ROI not statistically supported (18 slates); superseded by FBQ-705 (NO EDGE) and FBQ-712 (NO EDGE)."),
    ("FBQ-216", "Same-player K=4 aligned combo frontier", "Historical F1/F2 proxy ROIs +33%/+39%; F3 real-ask 2026-27 does NOT confirm (-1.1% pooled / -15.7% NBA); post-Dec-9 fills unobserved."),
    ("FBQ-382", "Market-anchored coach blowout mixture", "Brier/log-loss improvement only; taker folds n_traded=0; F3 has 1 date / 3 games; historical B1 is translated fair; no executable ROI edge."),
    ("FBQ-378", "Regime-switching CVaR Kelly governor", "Later audit verdict: NO EDGE / NOT a deployable fix (EDGE_plus_DEPLOYABLE_FIX=False); top-3 universe ~98% High regime, switch not isolated."),
    ("FBQ-296 / 311 / 313", "NFL <1h / <90m conformal abstain", "F1 +10.8% / F2 +15.3% on proxy asks; NFL has no real-ask F3 period/forward panel; untestable on real asks with current data."),
    ("FBQ-188", "Prior-fit calibration edge", "F3 real-ask selected ROI -2.15% (n=650); historical proxy edge erased by real asks."),
    ("FBQ-354", "Thin-book high-tail vend", "Proxy/book prices only; F3 real-ask lacks thin-book fields; no executable ROI."),
    ("FBQ-622 / 625 / 623", "Containment SGP / combo overlays", "Retracted or killed by CoS-087/088; no deployable edge."),
    ("FBQ-259 / 295", "Dispersion stake scaling / ask-absorption slope", "Holm q=0; no certified real-ask edge after multiplicity."),
]

# ---------------------------------------------------------------------------
# Untested / data-gap ranking (top 25)
# ---------------------------------------------------------------------------
UNTESTED_TOP = [
    (1, "Real-ask period panel for NFL/NCAAB/MLB", "NFL/NCAAB/MLB 1H/1Q/F5", "Current period snapshot panel has only NBA/NHL period quotes; quote_time_log has no period series. This blocks every period edge outside NBA/NHL.", "Capture real bid/ask + depth for 15+ ET dates; frozen 85-95% and corr-stack screens"),
    (2, "Period-market RFQ depth and size capture", "NBA/NHL periods", "Real fills for period parlays need RFQ haircut and size; snapshots record top-of-book ask but no sizes/depth. MA-03 break-even haircut 0.932 vs 0.834-0.862 empirical.", "Replay maker_fill_simulator + shadow book once depth exists; no maker ROI without it"),
    (3, "Live in-game Q3/Q4 blowout starter-pull survival (FBQ-381)", "NBA/NHL live", "No structured verdict; needs live quote capture and starting-lineup/possession state.", "Real-ask F3 multi-date capture; survival curves with exact fees"),
    (4, "NCAAB same-game spread x total correlation (FBQ-140)", "NCAAB game lines", "Only scanner no-verdict; correlated cover/over pricing can create positive-correlation stacks on NCAAB (high scoring variance).", "Frozen corr-stack test on real asks, 15+ dates, BH over cells"),
    (5, "High-spread blowout starter-NO x opponent starter-NO / bench-YES stacks (FBQ-334)", "NBA props", "Blowout regime (|spread|>=9.5) plausible negative correlation between starter and bench usage; no structured verdict.", "Exact-fee real-ask stack test with cluster-t by date"),
    (6, "NHL pregame-blowout same-team NO stacks k=2-4 (FBQ-45)", "NHL player props", "NHL 1P/period quotes exist once captured; blowout conditioning can lift same-team NO co-miss.", "Real-ask F3 panel + RFQ haircut sensitivity"),
    (7, "Halftime 1H 3PT shooting luck vs process -> 2H margin (FBQ-537 / SCOUT-399)", "NBA 2H", "No verdict; uses within-game 1H box/PBP to trade 2H spread/total; period snapshots exist for NBA 2H.", "Pre-register one rule; real-ask 2H entries; 15+ dates"),
    (8, "Early-period non-sqrt(t) variance distortion across 1Q/1H/1P (FBQ-516)", "NBA/NCAAB/NHL periods", "Early-period variance scaling may misprice 1Q/1H totals; 1H quotes exist for NBA/NHL.", "Frozen calibration vs ask; BH over period/league cells"),
    (9, "YES-side level bias in high-prob NCAAB legs (FBQ-132)", "NCAAB 85-95%", "NCAAB high-prob legs showed positive ROI in prior scans; YES-vs-NO substitution is untested.", "Real-ask NCAAB panel; 15+ dates; frozen substitution rule"),
    (10, "Multi-season 0.75-0.95 single-leg pocket scan (FBQ-329)", "All sports", "Historical pocket scan not finalized on real asks; overlaps MA-01 but outside 85-95 band.", "Use full F3 real-ask panel with BH and cluster-t"),
    (11, "ZINB 3PM + shifted-NB2 joint MLE for same-player combos (FBQ-341)", "NBA props", "Model dependence estimate for K=2/K=3 combos; FBQ-216 F3 real-ask lost after markup.", "Posterior predictive corr vs real combo asks"),
    (12, "Common-date latent-shock Student-t copula / N_eff (FBQ-258)", "All sports", "Risk sizing for correlated same-slate legs; no structured verdict.", "Fit on historical residuals, test on F3 correlation"),
    (13, "Focal / parlay-kill tail-miss custom loss for 85-99% calibration (FBQ-226)", "All sports", "Loss ignores tail misses that kill parlays; no verdict.", "Walk-forward GBDT vs Brier baseline; real-ask ROI gate"),
    (14, "Same-player cross-stat NO-lift decomposition (FBQ-299/308)", "NBA props", "Uses within-player correlation between PTS/AST/3PM/REB; archetype stratification can identify positive lift.", "Real-ask K=2 pairs; RFQ haircut; BH over archetypes"),
    (15, "Teammate-out usage/assist cascades (FBQ-396)", "NBA/NCAAB props", "Injury vacated usage predicts teammate floors but correlation and ask markup matter.", "Pre-registered teammate-out cell; real asks; 15+ dates"),
    (16, "Dynamic book-sharpness weights / stale Kalshi line lead (FBQ-214 / FBQ-847)", "NBA/NFL/NHL game lines", "FBQ-847 inconclusive; sharp-book moves may lead stale Kalshi game/spread/total.", "Timestamped lead-lag test with captured real asks"),
    (17, "NFL extreme alt-total/spread boosters with weather (FBQ-799)", "NFL", "Inconclusive; weather/wind interactions on high-price alt legs.", "Real-ask NFL alt panel; 15+ dates"),
    (18, "NCAAB extreme alt-total/spread boosters with tempo (FBQ-800)", "NCAAB", "Inconclusive; pace/efficiency interactions.", "Real-ask NCAAB alt panel; frozen cells"),
    (19, "MLB extreme total/run-line boosters with park/starter/bullpen (FBQ-801)", "MLB", "Inconclusive; no MLB real-ask period/total panel in current capture.", "Build MLB real-ask panel first"),
    (20, "NCAAB right-tail ceiling YES points/rebounds/assists (FBQ-831)", "NCAAB props", "Inconclusive; high-alt ceilings from tempo x role.", "Real-ask F3 prop panel; tail-miss aware evaluation"),
    (21, "NFL blowout spread + RB rushing NO / QB passing YES (FBQ-818)", "NFL props", "Inconclusive; same-game conditional dependence.", "Blowout-conditioned correlation test on real asks"),
    (22, "Two-stage early-game -> late-game rollover singles (FBQ-863)", "Multi-sport", "Inconclusive; requires sequential settlement and quote capture.", "Forward-captured two-stage ticket test; exact fees"),
    (23, "Difficulty-adjusted MLB umpire skill (FBQ-822)", "MLB Ks/walks", "Inconclusive; umpire tendency residual after pitcher quality.", "Historical K/walk calibration; real-ask MLB panel"),
    (24, "CFP bowl roster shocks: opt-outs / transfer portal vs spreads (FBQ-785)", "NCAAF bowls", "Inconclusive; small bowl sample and roster news timing.", "Pre-kickoff news timestamp vs line move; real-ask bowl panel"),
    (25, "Possession/stint Monte Carlo simulator for NBA/NHL (FBQ-367/418)", "NBA/NHL", "Infrastructure leverage: joint game simulation can price correlated legs and 1H/period markets.", "Validate vs real-ask Brier, then extract corr stacks"),
]

# ---------------------------------------------------------------------------
# PAPER_TEST_READY.md
# ---------------------------------------------------------------------------
lines = []
lines.append("# PAPER_TEST_READY — Top-10 ranked candidate summary for Blaine")
lines.append("")
lines.append(f"Generated: {now} UTC  ")
lines.append("Scope: master audit of all captured betting/modeling ideas; holdout strictly `max_date <= 2026-12-26`; "
             "real Kalshi pregame asks (period studies) or existing F3 real-ask panels; exact Kalshi taker fee "
             "`ceil(0.07*p*(1-p)*100)/100`; `translated_main_fair` never used for ROI; no bets or trading APIs called.")
lines.append("")
lines.append("## Bottom line")
lines.append("")
lines.append("**0 candidates are PAPER_TEST_READY. No live or paper promotion is recommended from this audit.** "
             "No captured idea has a certified forward out-of-sample t-stat >= 3.0 with real-fee positive EV after "
             "multiplicity, realistic fills, and replication. The 10 rows below are the closest near-misses, ranked by "
             "credibility of forward evidence. They are a **forward-shadow watchlist**, not approved tests.")
lines.append("")
lines.append("The three newly tested period-market ideas (MA-01, MA-02, MA-03; 49 ET dates, 79,340 real Kalshi "
             "period snapshots) all returned **NO EDGE** with 0 BH-certified winners (63 + 101 + 9 formal variants).")
lines.append("")
lines.append("## Top 10 closest candidates (ranked; NONE approved)")
lines.append("")
lines.append("| Rank | Candidate | Sport | Forward real-ask evidence (<= 2026-12-26) | Red-team failure / why not ready | Status |")
lines.append("|---:|---|---|---|---|---|")
for c in CANDIDATES:
    lines.append(f"| {c['rank']} | {c['id']}: {c['name']} | {c['sport']} | {c['evidence']} | {c['reject']} | {c['status']} |")
lines.append("")
lines.append("## Prior EDGE / PROMOTE labels that do NOT qualify")
lines.append("")
lines.append("| ID | Label | Audit result |")
lines.append("|---|---|---|")
for i, n, why in NOT_ELIGIBLE:
    lines.append(f"| {i} | {n} | {why} |")
lines.append("")
lines.append("## What must be true before Blaine approves a paper test")
lines.append("")
lines.append("1. **Forward-only after 2026-12-26:** candidate definition frozen now; evaluated on new ET dates as quotes arrive "
             "(at least 15 ET dates / 50+ legs for single-leg cells; 15+ dates for period stacks). Do not use the Dec 2026 "
             "window as both selection and confirmation.")
lines.append("2. **Real asks + exact fees:** taker ROI at recorded Kalshi ask, `ceil(0.07*p*(1-p)*100)/100`; no "
             "`translated_main_fair` or proxy-book prices.")
lines.append("3. **Multiplicity control:** pre-register one rule per sport/market/side/band; BH q <= 0.05 and date-clustered "
             "t >= 3.0 (or cluster bootstrap CI lower bound > 0 after fees).")
lines.append("4. **Fill realism:** for parlays/RFQ combos, apply the empirical haircut (0.834-0.862 from FBQ-400 shadow sim, "
             "or a live depth-based haircut). MA-03 needs haircut > 0.932 to stay positive; current empirical haircut fails.")
lines.append("5. **Paper test on single contracts only**, with Blaine's explicit approval; no live promotion until the paper "
             "ledger passes.")
lines.append("6. **Ledger:** every new test appended to `research/freebuff_runs/hypothesis_families.jsonl` and "
             "`experiment_log.jsonl` via `frozen_evaluator.append_log`.")
lines.append("")
lines.append("## Suggested zero-cost forward-shadow list (no bets)")
lines.append("")
lines.append("1. NBA KXNBAREB YES line 3.5-4.5 at 85-90c (FBQ-WIN85/W2) — log quotes/outcomes only; test whether the prior-season "
             "87.4% hit rate repeats. It is a post-hoc slice with historical break-even failure and negative RFQ tickets.")
lines.append("2. NBA 1H team total YES 85-90c (MA-01) — log real quotes; full-period panel showed +2.8% ROI, t=1.10, q=1.0.")
lines.append("3. Period 1H total NO + 1Q total NO stack (MA-03) — log quote pairs; correlation lift ~1.057 exists but current "
             "RFQ haircut makes ROI -10.4%.")
lines.append("4. Period total basis 1H vs Q1+Q2 delta>=0.10 (MA-02) — log real quotes; test ROI +9.5% was q=0.185.")
lines.append("")
lines.append("## Files")
lines.append("")
lines.append("- Full audit and tagged inventory: `research/freebuff_runs/ALL_TIME_IDEAS_INVENTORY.md`")
lines.append("- Machine-readable catalog: `research/freebuff_runs/master_audit_work/all_ideas.csv`")
lines.append("- New period studies: `research/freebuff_runs/ma01_period_high_price_scan.{md,json}`, "
             "`ma02_period_parity_basis.{md,json}`, `ma03_period_corr_stacks.{md,json}`")
lines.append("- Multiple-testing ledger: `research/freebuff_runs/hypothesis_families.jsonl`")
lines.append("")
(ROOT / "PAPER_TEST_READY.md").write_text("\n".join(lines))

# ---------------------------------------------------------------------------
# hypothesis_families.jsonl
# ---------------------------------------------------------------------------
ledger = []
best_for_family = {
    "high_price_85_95_legs": dict(best_variant="NBA KXNBAREB YES 3.5-4.5 85-90c (FBQ-WIN85; forward-shadow only, not certified after red-team)",
                                  best_t=3.31, best_roi=0.0730, verdict="NO DEPLOYABLE EDGE (2 BH-certified post-hoc cells; fail replication/RFQ)"),
    "1q_1h_period_markets": dict(best_variant="NBA 1H TEAMTOTAL YES 85-90c (MA-01)",
                                 best_t=1.10, best_roi=0.0281, verdict="NO EDGE"),
    "correlation_parlay_tickets": dict(best_variant="1H total NO + 1Q total NO (MA-03)",
                                      best_t=2.14, best_roi=0.0706, verdict="NO EDGE (q=0.084; RFQ haircut makes -10.4%)"),
    "execution_rfq_maker_microstructure": dict(best_variant="FBQ-216 same-player K=4 historical F1/F2 proxy",
                                               best_t=None, best_roi=None, verdict="NO DEPLOYABLE EDGE on real asks; F3 does not confirm"),
    "calibration_probability_models": dict(best_variant="FBQ-188 prior-fit F3 real-ask", best_t=None, best_roi=-0.0215,
                                           verdict="NO EDGE"),
    "ml_feature_models": dict(best_variant="Recent FBQ-696/733/742/716 models", best_t=None, best_roi=None, verdict="NO EDGE"),
    "environment_injury_schedule": dict(best_variant="No certified forward real-ask winner", best_t=None, best_roi=None,
                                        verdict="NO EDGE / needs forward data"),
    "in_game_live_markets": dict(best_variant="No certified forward real-ask winner", best_t=None, best_roi=None,
                                 verdict="NO EDGE / needs live quote capture"),
    "prop_markets_alt_lines": dict(best_variant="FBQ-WIN85 NBA props ex-REB; NCAAB extreme spread", best_t=None, best_roi=0.042,
                                   verdict="NO DEPLOYABLE EDGE (fails BH or replicate)"),
    "bankroll_kelly_compounding": dict(best_variant="FBQ-378 regime-switching governor", best_t=None, best_roi=None,
                                       verdict="NO EDGE / not deployable fix (later audit)"),
    "game_lines_spread_total": dict(best_variant="No certified forward real-ask winner", best_t=None, best_roi=None, verdict="NO EDGE / inconclusive"),
    "longshot_right_tail": dict(best_variant="No certified forward real-ask winner", best_t=None, best_roi=None, verdict="NO EDGE / data-gap"),
    "other_research": dict(best_variant="None certified", best_t=None, best_roi=None, verdict="NO EDGE / untested"),
}
for fam, st in fam_stats.items():
    b = best_for_family.get(fam, dict(best_variant=None, best_t=None, best_roi=None, verdict="NO EDGE / untested"))
    ledger.append(dict(
        record_type="family",
        family=fam,
        versions_tested=st["n"],
        dead_end=st["dead"],
        untested=st["untested"],
        claimed_positive_needs_redteam=st["claimed_positive"],
        dead_end_rate=round(st["dead"] / st["n"], 4) if st["n"] else None,
        best_forward_oos_tstat=b["best_t"],
        best_forward_oos_ev=b["best_roi"],
        best_variant=b["best_variant"],
        verdict=b["verdict"],
        promoted_to_paper_test=False,
        dollars_spent_note="No paid LLM/token spend in this audit; local Python only (Agent37 not needed).",
        ledger_updated=now,
    ))
for study, obj, path, extra in [
    ("MA-01", ma01, "research/freebuff_runs/ma01_period_high_price_scan.json",
     dict(family="1q_1h_period_markets", n_variants=63, best_variant="NBA 1H TEAMTOTAL YES 85-90c", best_t=1.10, best_roi=0.0281,
          coverage="79,340 real Kalshi period snapshots; 49 ET dates 2026-11-06..2026-12-26; pregame T-2h asks")),
    ("MA-02", ma02, "research/freebuff_runs/ma02_period_parity_basis.json",
     dict(family="correlation_parlay_tickets", n_variants=101, best_variant="basis|1H_vs_Q12|delta=0.10", best_t=2.05, best_roi=0.0947,
          coverage="79,340 snapshots; 49 ET dates; overlay 21,621 matched rows/661 games; 93 overlay + 8 basis variants")),
    ("MA-03", ma03, "research/freebuff_runs/ma03_period_corr_stacks.json",
     dict(family="correlation_parlay_tickets", n_variants=9, best_variant="1Htot+1Qtot|NO", best_t=2.14, best_roi=0.0706,
          coverage="79,340 snapshots; 49 ET dates; 9,284 selected 85-95c legs; 9 formal variants")),
]:
    ledger.append(dict(
        record_type="study",
        study=study,
        family=extra["family"],
        date="2026-12-27",
        data_and_coverage=extra["coverage"],
        formal_variants=extra["n_variants"],
        best_variant=extra["best_variant"],
        best_forward_oos_tstat=extra["best_t"],
        best_forward_oos_ev=extra["best_roi"],
        verdict=obj.get("verdict", "NO EDGE"),
        bh_certified_winners=0,
        promoted_to_paper_test=False,
        artifact=path,
        notes="Real Kalshi pregame asks only; ET slate dates; exact Kalshi ceil fee; no maker ROI claim; frozen_evaluator rows appended.",
        ledger_updated=now,
    ))
with open(ROOT / "hypothesis_families.jsonl", "w") as f:
    for r in ledger:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

# ---------------------------------------------------------------------------
# ALL_TIME_IDEAS_INVENTORY.md
# ---------------------------------------------------------------------------
out = []
out.append("# ALL_TIME_IDEAS_INVENTORY — master audit of all captured betting/modeling ideas")
out.append("")
out.append(f"Generated: {now} UTC  ")
out.append("Audit scope: `/workspace/master-betting` research notes, queue, `MASTER_FINDINGS.md` (1,575 sections), "
           "1,838 lane `REPORT.md` files, `NEGATIVE_RESULTS.md`, standing orders, handoff docs, and freebuff reports.  ")
out.append("Safety: read-only derived files; no SQLite opened; holdout `max_date <= 2026-12-26` (Dec 27+ and Dec 28–Feb 25 unopened); "
           "no live code, recorders, APIs, processes, or credentials touched; all outputs inside `research/freebuff_runs/`.")
out.append("")
out.append("## 1. Capture coverage")
out.append("")
out.append("| Source | Count |")
out.append("|---|---:|")
out.append(f"| queue.json idea items | {summary['n_queue_items']:,} |")
out.append(f"| MASTER_FINDINGS.md sections | {summary['n_master_findings_sections']:,} |")
out.append(f"| lane REPORT.md files | {summary['n_lane_report_md']:,} |")
out.append(f"| NEGATIVE_RESULTS.md rows | {summary['n_negative_results_rows']:,} |")
out.append(f"| Unique deduplicated idea records | {summary['n_unique_idea_records']:,} |")
out.append("")
out.append("Missing / empty referenced docs: `research/alpha_scanner/ALPHA_DIGEST.md` absent, "
           "`EXPLORATION_LOG.md` 0 lines, `DREAM_JOURNAL.md` absent, `research/dreamer/hypothesis_families.jsonl` absent "
           "(ledger created at `research/freebuff_runs/hypothesis_families.jsonl`).")
out.append("")
out.append("## 2. Tag definitions and counts")
out.append("")
out.append("- **TESTED_WINNER** — forward OOS t >= 3.0 with real-fee positive EV, replication, and red-team pass -> paper-test queue.")
out.append("- **TESTED_DEAD_END** — failed OOS, fee-negative, retracted, or no deployable edge.")
out.append("- **UNTESTED_HIGH_LEVERAGE** — no certified test / data-gap / legacy claimed positive awaiting red-team; ranked below.")
out.append("")
out.append("| Tag | Count | Notes |")
out.append("|---|---:|---|")
out.append("| TESTED_WINNER | **0** | No idea passes strict forward real-fee bar. |")
out.append(f"| TESTED_DEAD_END | {summary['tags']['TESTED_DEAD_END']:,} | Includes 883 negative/retracted, 796 unclassified-negative, 54 deployable-fix non-edge. |")
out.append(f"| UNTESTED_HIGH_LEVERAGE | {summary['tags']['UNTESTED_HIGH_LEVERAGE']:,} | Includes 185 claimed-positive-needs-redteam, 459 inconclusive/data-gap, 169 no-verdict. |")
out.append("")
out.append("Tagging rule: automated scan of structured verdict text; `claimed-positive-needs-redteam` and no-verdict "
           "records are kept in UNTESTED until a red-team audit resolves them. Full tagged catalog: Appendix A and "
           "`master_audit_work/all_ideas.csv`.")
out.append("")
out.append("### Family breakdown")
out.append("")
out.append("| Family | Records | Dead end | Untested | Claimed-positive needs red-team |")
out.append("|---|---:|---:|---:|---:|")
for fam, st in fam_stats.items():
    out.append(f"| {fam} | {st['n']} | {st['dead']} | {st['untested']} | {st['claimed_positive']} |")
out.append("")
out.append("## 3. TESTED_WINNER audit (0 certified)")
out.append("")
out.append("Maya red-team checks applied to every claimed-positive candidate: leakage, exact Kalshi fee math, real bid/ask fills, "
           "RFQ/maker adverse selection, sample size and date/game clustering, chronological replication, multiplicity (BH/Holm), "
           "and full multi-date F3 coverage. All fail at least one gate.")
out.append("")
out.append("| Rank | Candidate | Sport | Forward real-ask evidence | Red-team failure | Status |")
out.append("|---:|---|---|---|---|---|")
for c in CANDIDATES:
    out.append(f"| {c['rank']} | {c['id']}: {c['name']} | {c['sport']} | {c['evidence']} | {c['reject']} | {c['status']} |")
out.append("")
out.append("### Legacy EDGE / PROMOTE labels rejected in red-team")
out.append("")
out.append("| ID | Label | Audit result |")
out.append("|---|---|---|")
for i, n, why in NOT_ELIGIBLE:
    out.append(f"| {i} | {n} | {why} |")
out.append("")
out.append("## 4. TESTED_DEAD_END summary")
out.append("")
out.append("All 1,733 dead-end records are archived in Appendix A so they are not re-run. Recent examples include: "
           "FBQ-705 / FBQ-712 (FBQ-704 children), FBQ-215 real-ask calibration bridge, FBQ-216 F3 real asks, FBQ-720 ResNet MLP, "
           "FBQ-722 fee-adjusted Kelly GBDT, FBQ-733 Blaine composite stats, FBQ-742 injury exits, FBQ-716 NBA shot-diet geometry, "
           "and the 85-95% win-leg scan (2 post-hoc BH cells only; no deployable edge).")
out.append("")
out.append("Dead-end concentration: `other_research` 484, `execution_rfq_maker_microstructure` 254, "
           "`environment_injury_schedule` 228, `calibration_probability_models` 208, `prop_markets_alt_lines` 160, "
           "`correlation_parlay_tickets` 142, `ml_feature_models` 127, `in_game_live_markets` 34, `1q_1h_period_markets` 32, "
           "`bankroll_kelly_compounding` 29, `game_lines_spread_total` 28, `longshot_right_tail` 7.")
out.append("")
out.append("## 5. New tests completed in this audit (real Kalshi period snapshots)")
out.append("")
out.append("Data: `research/strategy_lab/leg_selection_grid_data/periods/snapshots.json` + `mk_*.json`; 79,340 period tickers; "
           "49 ET dates (2026-11-06..2026-12-26); quote at T-2h; real ask; outcomes from mk files; ET slate dates and exact Kalshi "
           "taker fees. No sizes/depth in snapshots; no maker/maker-ROI claim; `translated_main_fair` not used.")
out.append("")
out.append("| Study | Formal variants | Coverage | BH winners | Best result (post-fee, 0% RFQ haircut) | Verdict |")
out.append("|---|---:|---|---:|---|---|")
out.append("| MA-01 high-price period scan | 63 | 79,340 tickers / 49 dates; 9,495 rows in 80-97c | 0 | NBA 1H TEAMTOTAL YES 85-90c: n=305, 34 dates, mean ask 0.8706, hit 90.49%, ROI +2.81%, t=1.10, BH q=1.0; train +6.82%, test +2.10% | NO EDGE |")
out.append("| MA-02 parity overlay + total basis | 101 (93 overlay + 8 basis) | 21,621 matched overlay rows / 661 games / 49 dates; 1,140 basis trades | 0 | basis 1H vs Q1+Q2 delta>=0.10: n=182, 44 dates, hit 57.69% at 50.7c, ROI +9.47%, t=2.05, BH q=0.185; train +16.0%, test +3.7%. Overlay top NBA 2H 17.5: n=102, ROI +12.28%, t=1.89, q=1.0 | NO EDGE |")
out.append("| MA-03 same-game correlation stacks | 9 | 9,284 selected 85-95c legs / 49 dates | 0 | 1H total NO + 1Q total NO: n=302 games, mean product 0.7749, joint hit 0.8477, lift 1.057, ROI +7.06% at 0% haircut, t=2.14, BH q=0.084; ROI -10.38% at h=0.834; break-even h=0.932 | NO EDGE |")
out.append("")
out.append("Key mechanism findings (worth keeping): period legs are positively correlated (lift 1.05-1.08 for same-game 1H/quarter "
           "total combos), but listed product prices already include most of the dependence and the RFQ haircut is larger than "
           "the break-even haircut. Period high-price calibration shows no broad edge; the only positive-looking cells are "
           "small, not significant, and single-season.")
out.append("")
out.append("Artifacts: `ma01_period_high_price_scan.{py,json,md}`, `ma02_period_parity_basis.{py,json,md}`, "
           "`ma03_period_corr_stacks.{py,json,md}`; scripts under `master_audit_work/`; formal rows appended to "
           "`experiment_log.jsonl` via `frozen_evaluator.append_log`.")
out.append("")
out.append("## 6. UNTESTED_HIGH_LEVERAGE — ranked top 25")
out.append("")
out.append("Ranking = expected EV on core sports / 85-95% legs / positive-correlation stacks / 1Q-1H markets, weighted by "
           "feasibility with existing or readily capturable real-ask data. Statuses reflect scanner state before a new test; "
           "MA-01..03 already moved to dead-end/watchlist above.")
out.append("")
out.append("| Rank | Idea | Sport / market | Why untested / mechanism | Required test gate |")
out.append("|---:|---|---|---|---|")
for rank, name, sport, why, gate in UNTESTED_TOP:
    out.append(f"| {rank} | {name} | {sport} | {why} | {gate} |")
out.append("")
out.append("Also untested / lower priority: FBQ-164 foul trouble, FBQ-167 recent-form weighting, FBQ-171 psychological "
           "bounce-back, FBQ-240/241 player physicality matchups, FBQ-274 quote-update velocity, FBQ-306 consensus steam "
           "persistence, FBQ-410 matchup-driven line picking, FBQ-209 entry timing, FBQ-214 sharp-book weights, FBQ-38 "
           "pre-registered power design.")
out.append("")
out.append("## 7. Data gaps that limit the answer")
out.append("")
out.append("- Period real-ask captures cover NBA and NHL only; NFL, NCAAB, MLB, and NCAAF period quotes are absent.")
out.append("- Period snapshots have no bid/ask sizes or RFQ fills; maker ROI cannot be claimed without depth, and RFQ haircut "
           "is taken from FBQ-400 shadow simulation (0.834-0.862).")
out.append("- NFL has no F3 real-ask period panel, blocking FBQ-296/311/313 and period stacks.")
out.append("- NBA/NFL/NHL game markets lack period-level quote_time_log series; historical market B1 is often no-vig consensus "
           "or translated fair (proxy), not executable ask.")
out.append("- Many lane `REPORT.md` files have no structured verdict; scanner tags them untested/no-verdict and they need "
           "report-level triage before re-running.")
out.append("")
out.append("## Appendix A — Full tagged inventory (all 2,546 unique records)")
out.append("")
out.append("Tag codes: **W** = TESTED_WINNER (none), **D** = TESTED_DEAD_END, **U** = UNTESTED_HIGH_LEVERAGE. "
           "Complete sortable copy: `master_audit_work/all_ideas.csv`.")
out.append("")
out.append("| Tag | Family | ID | Idea | Captured verdict / detail |")
out.append("|---|---|---|---|---|")
order = {"TESTED_DEAD_END": 0, "UNTESTED_HIGH_LEVERAGE": 1}
code = {"TESTED_WINNER": "W", "TESTED_DEAD_END": "D", "UNTESTED_HIGH_LEVERAGE": "U"}
for r in sorted(rows, key=lambda x: (order.get(x["tag"], 2), x["family"], x["id"])):
    title = str(r.get("title", "")).replace("|", "/").replace("\n", " ").strip()
    verdict = str(r.get("verdict_raw", "")).replace("|", "/").replace("\n", " ").strip()
    if len(title) > 170:
        title = title[:167] + "..."
    if len(verdict) > 110:
        verdict = verdict[:107] + "..."
    out.append(f"| {code.get(r['tag'], '?')} | {r['family']} | {r['id']} | {title} | {verdict} |")
out.append("")
out.append("## Appendix B — Reproduction commands and guardrails")
out.append("")
out.append("```bash")
out.append("cd /workspace/master-betting/research/freebuff_runs/master_audit_work")
out.append("python3 build_inventory.py          # regenerate all_ideas.csv/json + inventory_summary.json")
out.append("python3 period_loader.py            # verify period snapshot panel coverage")
out.append("python3 ma01_period_high_price_scan.py")
out.append("python3 ma02_period_parity_basis.py")
out.append("python3 ma03_period_corr_stacks.py")
out.append("python3 write_reports.py            # regenerate this inventory, PAPER_TEST_READY.md, ledger")
out.append("```")
out.append("")
out.append("Guardrails: ET slate dates used for period and F3 joins; exact Kalshi taker fee; real asks only; `translated_main_fair` "
           "never used for ROI; no synthetic-ask claims; no maker ROI claim (no depth); holdout <= 2026-12-26; Nov 28-29 excluded; "
           "no SQLite writes; raw temp prediction CSVs deleted after frozen_evaluator; no git commit/push.")
out.append("")
(ROOT / "ALL_TIME_IDEAS_INVENTORY.md").write_text("\n".join(out))

print("wrote", ROOT / "ALL_TIME_IDEAS_INVENTORY.md", len(out), "lines")
print("wrote", ROOT / "PAPER_TEST_READY.md", len(lines), "lines")
print("wrote", ROOT / "hypothesis_families.jsonl", len(ledger), "records")
