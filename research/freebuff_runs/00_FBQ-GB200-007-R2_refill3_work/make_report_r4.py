#!/usr/bin/env python3
"""Build the GB200-007-R2 refill3 lane report from work-dir ledgers."""
import json
import os

import pandas as pd

WORK = "/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-007-R2_refill3_work"
REPORT = "/workspace/master-betting/research/gb200_zero_miss/lane_reports/00_FBQ-GB200-007-R2_refill3.md"

disc = pd.read_csv(f"{WORK}/discovery_ledger.csv")
rt = pd.read_csv(f"{WORK}/redteam_ledger.csv")
hold = pd.read_csv(f"{WORK}/holdout_ledger.csv")
kal = pd.read_csv(f"{WORK}/kalshi_replication_ledger.csv")
krt = pd.read_csv(f"{WORK}/kalshi_redteam_ledger.csv")
fs = [json.loads(l) for l in open(f"{WORK}/fs_descriptive_ledger.jsonl")]
rv = [json.loads(l) for l in open(f"{WORK}/real_vig_band_ledger.jsonl")]
ds = json.load(open(f"{WORK}/discovery_summary.json"))
ev = json.load(open(f"{WORK}/eval_frozen_holdout.json"))
sup = json.load(open(f"{WORK}/supporting_summary.json"))
n_led = sum(1 for _ in open(f"{WORK}/multiple_testing_ledger_007r2_refill3.jsonl"))

def pct(x):
    return "—" if pd.isna(x) else f"{x*100:.2f}%"

def c(x):
    return "—" if pd.isna(x) else f"{x*100:+.2f}c"

def pp(x):
    return "—" if pd.isna(x) else f"{x*100:+.2f}pp"

L = []
A = L.append

A("# GB200-007-R2 refill3 — Refill pass 3 (R2): NBA minutes/role, rest, schedule density and blowout on 80–95% legs")
A("")
A("**Lane:** G_minutes_rest (NBA only) · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB/API calls, no git push.**")
A("")
A("## Summary")
A("")
b = ev["holdout_baseline"]
bh_map = dict(zip(disc["rule"], disc["bh_q"]))
A(f"- **Scope & data:** NBA only (`sport == \"nba\"`), real Kalshi ticket legs in the 80–95% band (`0.80 <= price < 0.95`). "
  f"Discovery (`is_holdout == 0`, 2026-10-21..2026-12-27): **4,208 legs, 263 games, 37 slate dates** "
  f"(folds F1/F2/F3 = 1,279/1,177/1,752). Holdout (`is_holdout == 1`, 2026-12-28..2026-12-29): "
  f"**240 legs, 10 games, 2 dates**, scored once after freezing. Independent quote universe: "
  f"`kalshi_legs_85_95.csv.gz` NBA **13,615 quotes / 393 games / 55 dates (Oct 21–Dec 26 2026; no holdout rows)**. "
  f"Multi-season synthetic descriptive: `fs_parlay_legs.parquet` NBA **224,180** eligible rows.")
A(f"- **Variant count:** **{ds['variants_tested']} formal new-variant discovery tests** "
  f"({ds['variants_defined']} defined; {len(ds['variants_skipped'])} empty masks skipped) across 5 families "
  f"(36 triple band×role×rest + 34 role×new-feature + 29 timezone/ET/density windows + 24 market-gap/lead-time + 11 alt-line/side/period). "
  f"**0 rule-string duplicates** vs pass1/pass2/refill2 ledgers. BH q=0.10 passes: **0** (smallest BH q = **{disc['bh_q'].min():.3f}**); "
  f"Bonferroni (alpha=0.05/{ds['variants_tested']} = **{ds['bonferroni_alpha']:.5f}**) passes: **0**; fold-stable: **{int(disc['fold_stable'].sum())}/{ds['variants_tested']}**. "
  f"Supporting/replication: **{len(kal)}** new Kalshi quote-universe variants (0 BH, {int(kal['fold_stable'].sum())} fold-stable), "
  f"**{len(fs)}** FS descriptive synthetic-only variants (5 BH-pass *within the descriptive family only*; no edge/ROI claim), "
  f"**1** real-vig baseline row, **{len(rt)}** red-team diagnostics of refill2 top signals, **{len(krt)}** Kalshi red-team rows. "
  f"Frozen holdout evaluations: **{len(hold)} rules** ({len([r for r in hold['group'] if r=='candidate'])} candidates + {len([r for r in hold['group'] if r=='reference'])} references), scored once; holdout BH passes: **{ev['holdout_bh_pass_count']}**. "
  f"Combined multiple-testing ledger: **{n_led} rows**.")
A(f"- **No new candidate is CONFIRMED on holdout.** Of the 15 frozen discovery candidates: "
  f"**CONFIRMED = {ev['candidate_verdict_counts'].get('CONFIRMED', 0)}, NOT CONFIRMED = {ev['candidate_verdict_counts'].get('NOT CONFIRMED', 0)}, "
  f"INCONCLUSIVE = {ev['candidate_verdict_counts'].get('INCONCLUSIVE', 0)}**. References: "
  f"{ev['verdict_counts'].get('NOT CONFIRMED', 0) - ev['candidate_verdict_counts'].get('NOT CONFIRMED', 0)} NOT CONFIRMED, "
  f"{ev['verdict_counts'].get('INCONCLUSIVE', 0) - ev['candidate_verdict_counts'].get('INCONCLUSIVE', 0)} INCONCLUSIVE. "
  f"No discovery variant passed BH/Bonferroni (smallest BH q = {disc['bh_q'].min():.3f}), so under the pre-declared verdict rule no candidate can be CONFIRMED. "
  f"Holdout disclosure: this is the **4th lane look** at the Dec 28–29 holdout (pass1, pass2, refill2, refill3); "
  f"candidates were frozen (SHA-256 `{open(f'{WORK}/frozen_rules.sha256').read().strip()}`) before this stream's single holdout scoring pass.")
A(f"- **Baseline (80–95% band):** discovery hit **{pct(0.8818916349809885)}** vs price **{pct(0.8852328897338403)}** "
  f"(edge **−0.33c**, p_cons=0.570); holdout hit **{pct(b['hit'])}** vs **{pct(b['price'])}** "
  f"(edge **{c(b['edge'])}**, p_cons={b['p_cons']:.3f}, 10 games). Baseline is approximately fair; no band-level tilt.")
A("- **New refill3 discovery signals — all fail multiplicity and/or holdout:**")
A("  - **`side=no & three_in_four`** (new, top signal): **93.30%** vs 89.05% (**+4.25c**, n=418, 46 games, p=0.0054, 3/3 folds, BH q=0.437) → holdout n=33, 6 games, **−1.79c (reversed)** → **NOT CONFIRMED**.")
A("  - **`start_sometimes & late_et`** (new): **78.98%** vs 88.52% (**−9.54c**, n=176, 35 games, p=0.0065, 3/3 folds) → holdout n=3, 1 game → **INCONCLUSIVE**. Re-echoes the pass2/refill2 unstable-role caution in late ET games.")
A("  - **`P8590 & three_in_four & l5<25`** (+8.65c, n=77, p=0.016) and **`late_et & props`** (−3.12c, n=1,051, 54 games, p=0.017) are fold-stable but holdout n/games too small → **INCONCLUSIVE**.")
A("  - **Unstable-role × new features** (`start_sometimes & home_streak_ge3` −9.00c, `start_sometimes & g8>=5` −6.39c, `P8590 & rest_diff>=1 & start_sometimes` −14.24c) stay negative like refill2; all holdout n=1–5 → **INCONCLUSIVE**.")
A("  - **`lead_h>=6 & density_diff<=-1`** +6.72c (n=74, 25 games, p=0.122, 3/3 folds) → holdout **+7.11c** (n=35, 5 games) same sign but fails discovery BH → **NOT CONFIRMED** (do not use).")
A("  - **`tz_cross2 & rest2`** −3.36c (n=246, 40+ games, p=0.100, fs) and **`tz_cross2 & rest3+`** −4.70c (n=175, p=0.098, fs) add travel/rest caution; holdout n=0–8 → **INCONCLUSIVE**.")
A("- **Red-team of refill2 top signals (63 diagnostics):** all 8 refill2 top signals keep their sign under leave-one-game-out and leave-one-date-out. Threshold sweeps hold for the role signals (start_rate cuts 0.3–0.7 all negative; `P8085 & home` −20 to −28c; `props & rest3+` −7 to −10c; `rest_diff>=1` −6 to −10c). **Caveats reinforced:** (a) the `P8085 & home & start_sometimes` and other role avoid signals are still **December-heavy** (Oct+Nov n=10–26, mostly ns; Dec significant); (b) the keep-direction `min_trend_l10>=3 & b2b` effect is **threshold-fragile** (cut >=2 gives −0.74c ns; >=4 +6.21c p=0.23; >=5 +4.56c n=16 p=1.0); `abs_spread<=4 & three_in_four` holds at cuts <=3/<=4 but not <=2/<=5/<=6; (c) complements are ~zero (differential real). Refill2 candidates hold up as discovery-robust risks, **not confirmed edges**.")
A("- **Kalshi quote-universe replication (37 net-new variants, 0 BH, 9 fold-stable):** rest-advantage negatives persist across new slices: "
  "`quote<30m & rest_diff>=1` −1.81pp vs ask / −0.65pp mid (fs), `side=no & rest_diff>=1` −2.41pp / −1.28pp (fs), `tz_east & rest2` −2.96pp / −1.75pp (fs), "
  "`tz_cross2 & props` −2.19pp / −1.04pp (fs), `PTS & rest3+` −1.76pp / −0.82pp (fs), `rest_disadv2 & ask>=0.90` −5.55pp / −4.55pp (n=130, 7 games, fs). "
  "Kalshi red-team: refill2 K cells keep sign under LOGO/LODO and ask/quote thresholds but are **December-only** and fail BH. Caution only.")
A("- **FS multi-season synthetic (19 new descriptive variants, NO edge/ROI claims — fair==ask zero-vig):** 5 BH-pass *within descriptive family*: "
  "`f_prior_miss>=0.25 & f_pct_min24<0.5` −4.48pp (3/3 seasons), `f_prior_miss>=0.25 & f_b2b==1` −4.28pp (3/3), `f_n_prior<=15 & f_three_in_four==1` −2.28pp (3/3), "
  "`f_prior_over<=0.35 & f_b2b==1` −1.70pp (3/3), `f_three_in_four==1 & f_travel>=500` −0.87pp (3/3). "
  "`f_prior_miss` (prior leg miss rate) is the strongest new descriptive signal but is unavailable in the real-leg feature extract; **eligible_for_edge_claim = False on every row**.")
A("")
A("## Candidate filters (frozen before holdout scoring)")
A("")
A("| Candidate | Sport | Rule | Discovery n / hit / price | Discovery edge | p_cons | BH q | Fold stability | Holdout n / games / hit / price | Holdout edge | Verdict |")
A("|---|---|---|---:|---:|---:|---:|---|---:|---:|---|")
for r in hold[hold["group"] == "candidate"].itertuples():
    A(f"| {r.id} | nba | `{r.rule}` | {int(r.discovery_n)} / {pct(r.discovery_hit)} / {pct(r.discovery_price)} | "
      f"{c(r.discovery_edge)} | {r.discovery_p_cons:.4f} | {bh_map.get(r.rule, float('nan')):.3f} | {'yes' if r.fold_stable else 'no'} | "
      f"{int(r.holdout_n)} / {int(r.holdout_games) if not pd.isna(r.holdout_games) else 0} / {pct(r.holdout_hit)} / {pct(r.holdout_price)} | "
      f"{c(r.holdout_edge)} | **{r.verdict}** |")
A("")
A("Reference rules scored in the same single holdout pass (prior pass1/pass2/refill2 signals and baselines):")
A("")
A("| Reference | Rule | Discovery n / hit / price | Discovery edge | Fold stability | Holdout n / games / hit / price | Holdout edge | Verdict |")
A("|---|---|---:|---:|---|---:|---:|---|")
for r in hold[hold["group"] == "reference"].itertuples():
    hg = 0 if pd.isna(r.holdout_games) else int(r.holdout_games)
    A(f"| {r.id} | `{r.rule}` | {int(r.discovery_n)} / {pct(r.discovery_hit)} / {pct(r.discovery_price)} | "
      f"{c(r.discovery_edge)} | {'yes' if r.fold_stable else 'no'} | "
      f"{int(r.holdout_n)} / {hg} / {pct(r.holdout_hit)} / {pct(r.holdout_price)} | {c(r.holdout_edge)} | {r.verdict} |")
A("")
A("## Discovery leaderboard (top 20 of 134 formal new variants; 0 BH, 0 Bonferroni, 33 fold-stable)")
A("")
A("| ID | Family | Rule | n | Games | Hit | Price | Edge | p_cons | BH q | Fold-stable |")
A("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
for r in disc.head(20).itertuples():
    A(f"| {r.variant_id} | {r.family} | `{r.rule}` | {int(r.n)} | {int(r.games)} | {pct(r.hit)} | {pct(r.price)} | "
      f"{c(r.edge)} | {r.p_cons:.4f} | {r.bh_q:.3f} | {'yes' if r.fold_stable else 'no'} |")
A("")
A("All 134 discovery rows are in `discovery_ledger.csv`; every row is in the combined multiple-testing ledger. "
  "Family counts: " + ", ".join(f"{k}={v}" for k, v in ds["family_counts"].items()) + ". "
  "Empty masks skipped: " + ", ".join(f"`{s['rule']}`" for s in ds["variants_skipped"]) + ".")
A("")
A("## Red-team of refill2 top signals (diagnostics, not in BH family)")
A("")
A("**LOGO/LODO (leave-one-game-out / leave-one-date-out):**")
A("")
A("| Rule | n | Games | Edge | p_cons | Fold-stable | LOGO worst | LODO worst | Top-date share |")
A("|---|---:|---:|---:|---:|---|---:|---:|---:|")
for r in rt[rt["kind"] == "logo_lodo"].itertuples():
    A(f"| `{r.rule}` | {int(r.n)} | {int(r.games)} | {c(r.edge)} | {r.p_cons:.4f} | {'yes' if r.fold_stable else 'no'} | "
      f"{c(r.logo_worst_edge)} | {c(r.lodo_worst_edge)} | {pct(r.top_date_share)} |")
A("")
A("**Threshold sensitivity (key rows):**")
A("")
A("| Rule | n | Edge | p_cons | Fold-stable |")
A("|---|---:|---:|---:|---|")
for r in rt[rt["kind"] == "threshold"].itertuples():
    A(f"| `{r.rule}` | {int(r.n)} | {c(r.edge)} | {r.p_cons:.4f} | {'yes' if r.fold_stable else 'no'} |")
A("")
A("**Month split (Oct+Nov vs Dec):**")
A("")
A("| Rule | n | Hit | Price | Edge | p_cons |")
A("|---|---:|---:|---:|---:|---:|")
for r in rt[rt["kind"] == "month_split"].itertuples():
    A(f"| `{r.rule}` | {int(r.n)} | {pct(r.hit)} | {pct(r.price)} | {c(r.edge)} | {r.p_cons:.4f} |")
A("")
A("**Complements (differential check):**")
A("")
A("| Rule | n | Edge | p_cons |")
A("|---|---:|---:|---:|")
for r in rt[rt["kind"] == "complement"].itertuples():
    A(f"| `{r.rule}` | {int(r.n)} | {c(r.edge)} | {r.p_cons:.4f} |")
A("")
A("**Player concentration / leave-one-player-out:**")
A("")
A("| Rule | n | Players | Top-5 share | Base edge | LOO worst | Worst player |")
A("|---|---:|---:|---:|---:|---:|---|")
for r in rt[rt["kind"] == "player_loo"].itertuples():
    conc = rt[(rt["kind"] == "player_conc") & (rt["rule"].str.startswith(r.rule.replace(" leave-one-player-out (top25)", "")))]
    npl = int(conc["n_players"].iloc[0]) if len(conc) else None
    t5 = conc["top5_share"].iloc[0] if len(conc) else None
    A(f"| `{r.rule}` | {int(r.n)} | {npl if npl is not None else '—'} | {pct(t5) if t5 is not None else '—'} | "
      f"{c(r.base_edge)} | {c(r.loo_worst_edge)} | {r.loo_worst_player} |")
A("")
A("## Supporting independent replication: Kalshi 85–95 NBA quote universe")
A("")
kb = sup["kalshi_universe"]["baseline_all"]
kb_mid = sup["kalshi_universe"]["baseline_all_mid"]
A(f"Baseline: **{int(kb['n']):,}** quotes, hit **{pct(kb['hit'])}** vs ask **{pct(kb['price'])}** "
  f"(**{pp(kb['edge'])}** vs ask, **{pp(kb_mid['edge'])}** vs mid); team-known edge vs ask **{pp(sup['kalshi_universe']['baseline_team_known']['edge'])}**. "
  f"**{len(kal)} new variants; 0 BH q=0.10; {int(kal['fold_stable'].sum())} fold-stable.**")
A("")
A("| ID | Rule | n | Games | Hit | Ask | Edge (ask) | Edge (mid) | p_cons | BH q | FS |")
A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
for r in kal.sort_values("p_cons").head(15).itertuples():
    A(f"| {r.variant_id} | `{r.rule}` | {int(r.n):,} | {int(r.games)} | {pct(r.hit)} | {pct(r.price)} | "
      f"{pp(r.edge)} | {pp(r.edge_mid)} | {r.p_cons:.4f} | {r.bh_q:.3f} | {'yes' if r.fold_stable else 'no'} |")
A("")
A(f"All {len(kal)} Kalshi rows are in `kalshi_replication_ledger.csv`. This is an independent quote universe (Oct 21–Dec 26, no holdout rows); "
  "quotes are not ticket legs and must not be pooled with the real-leg ledger.")
A("")
A("**Kalshi red-team (refill2 top cells):**")
A("")
A("| Kind | Rule | n | Games | Hit | Ask | Edge (ask) | Edge (mid) | p_cons | LOGO worst | LODO worst |")
A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for r in krt.itertuples():
    lg = "—" if pd.isna(r.logo_worst_edge) else pp(r.logo_worst_edge)
    ld = "—" if pd.isna(r.lodo_worst_edge) else pp(r.lodo_worst_edge)
    A(f"| {r.kind} | `{r.rule}` | {int(r.n):,} | {int(r.games) if not pd.isna(r.games) else 0} | {pct(r.hit)} | {pct(r.price)} | "
      f"{pp(r.edge)} | {pp(r.edge_mid)} | {r.p_cons:.4f} | {lg} | {ld} |")
A("")
A("## Supporting descriptive: fs_parlay_legs multi-season (SYNTHETIC ZERO-VIG — no edge/ROI claims)")
A("")
fsmeta = sup["fs_parlay_legs"]["band_rows"]
A(f"Baseline (`translated_main_fair`, fair==ask): n=**{int(fsmeta['n']):,}**, hit **{pct(fsmeta['hit'])}** vs synthetic fair **{pct(fsmeta['ask'])}**. "
  f"**{sup['fs_parlay_legs']['bh_pass_descriptive_count']}/{len(fs)}** pass BH within the descriptive family only. "
  "**No row is eligible for an edge/ROI claim (CoS-064 guardrail).**")
A("")
A("| Rule | n | Hit | Fair | Diff vs comp | p (game-cluster) | Seasons same sign | BH q (desc) |")
A("|---|---:|---:|---:|---:|---:|---|---:|---|")
for r in sorted(fs, key=lambda x: x["p_game_cluster_diff"]):
    A(f"| `{r['rule']}` | {int(r['n']):,} | {pct(r['hit'])} | {pct(r['synthetic_fair'])} | {pp(r['hit_diff_vs_comp'])} | "
      f"{r['p_game_cluster_diff']:.2g} | {r['season_same_sign']}/{r['season_valid']} | {r['bh_q_descriptive']:.3f} |")
A("")
A("Real-vig reference (consensus_main, `eligible_for_edge_claim = True`, band rows only, unchanged from prior pass):")
A("")
A("| Source | Rule | n | Games | Hit | Ask | Hit − ask |")
A("|---|---|---:|---:|---:|---:|---:|")
for r in rv:
    A(f"| {r['source']} | {r['rule']} | {int(r['n'])} | {int(r['games'])} | {pct(r['hit'])} | {pct(r['ask'])} | {pp(r['hit_minus_ask'])} |")
A("")
A("## Verdict and read")
A("")
A("1. **No new candidate is CONFIRMED.** 15 frozen candidates → 0 CONFIRMED / 4 NOT CONFIRMED / 11 INCONCLUSIVE; "
  "all 15 fail discovery multiplicity (smallest BH q = 0.437). No discovery variant passed BH q=0.10 or Bonferroni.")
A("2. **Refill2 top signals are discovery-robust risk cautions, not edges, and remain unconfirmed.** "
  "LOGO/LODO and threshold sweeps confirm the role/rest-advantage negatives, but (a) they fail BH, (b) the unstable-role cells are December-heavy, "
  "(c) holdout n is tiny (0–5) for the triples. The pass2/refill2 `start_sometimes` atom replicated as NOT CONFIRMED on holdout again "
  "(`P2 start_strict`: holdout +5.17c, n=23; `R3 triad` holdout n=0–5).")
A("3. **Keep-direction watchlist (NOT for use):** `min_trend_l10>=3 & b2b` again held its sign on holdout (+10.25c, n=12, 3 games) "
  "but is threshold-fragile (>=2/>=4/>=5 degrade) and fails discovery BH → NOT CONFIRMED. "
  "`lead_h>=6 & density_diff<=-1` gave +7.11c holdout (n=35, 5 games) but fails discovery BH (q=0.730) → NOT CONFIRMED. "
  "`side=no & three_in_four` reversed on holdout (−1.79c, n=33) → NOT CONFIRMED; do not use.")
A("4. **New descriptive lead (synthetic only):** `f_prior_miss>=0.25` (leg missed on ≥25% of prior games) is a strong, 3/3-season structural "
  "negative in the multi-season synthetic data (−4.3 to −4.5pp vs complement), and `f_n_prior<=15 & f_three_in_four` (−2.3pp) and "
  "`f_prior_over<=0.35 & f_b2b` (−1.7pp) also replicate 3/3. This is a synthetic zero-vig descriptive result, not an edge claim, and the "
  "feature is not in the real-leg extract. Worth a real-leg feature build in a later pass — not usable today.")
A("5. **Practical read for 80–95% leg selection:** the band baseline is fair (discovery −0.33c, holdout +1.82c). "
  "The only repeatable (multi-pass) risk markers are unstable/sometimes-starter roles, rest-advantage cells, and low-usage/thin-history contexts. "
  "No filter passed multiple testing; treat all of these as soft cautions, not hard rules.")
A("")
A("## Evidence / files")
A("")
A(f"- **This report:** `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-007-R2_refill3.md` (new file; prior reports untouched).")
A(f"- **Work dir (all scripts + outputs):** `research/freebuff_runs/00_FBQ-GB200-007-R2_refill3_work/`")
A(f"  - Scripts: `common_r4.py`, `variants_r4.py`, `discovery_r4.py`, `freeze_r4.py`, `holdout_r4.py`, `supporting_r4.py`, `make_report_r4.py`.")
A(f"  - Discovery: `discovery_ledger.csv` ({len(disc)}), `redteam_ledger.csv` ({len(rt)}), `discovery_summary.json`.")
A(f"  - Freeze/holdout: `frozen_rules.json` (+ `.sha256`), `holdout_ledger.csv` ({len(hold)}), `eval_frozen_holdout.json`.")
A(f"  - Supporting: `kalshi_replication_ledger.csv` ({len(kal)}), `kalshi_redteam_ledger.csv` ({len(krt)}), "
  f"`fs_descriptive_ledger.jsonl` ({len(fs)}), `real_vig_band_ledger.jsonl` ({len(rv)}), `supporting_summary.json`.")
A(f"  - **Combined multiple-testing ledger:** `multiple_testing_ledger_007r2_refill3.jsonl` ({n_led} rows).")
A("- **Inputs (read-only):** `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`, `fs_parlay_legs.parquet`, `kalshi_legs_85_95.csv.gz`.")
A("- **Compliance:** parquet/csv only (no DB opens); no bets; no trading API calls; no recorder/stall_watchdog/8787/forever2 interaction; "
  "no git commit/push; no credential files read; no raw prediction dumps created (nothing to delete); all new files are compact eval JSON/CSV/markdown/scripts; "
  "compute was local and lightweight (pandas summaries only, no offload needed).")
A("")

with open(REPORT, "w") as f:
    f.write("\n".join(L))
print("wrote", REPORT, "bytes", os.path.getsize(REPORT))
