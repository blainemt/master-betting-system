"""Generate GB200-031-R1 lane report from saved compact JSONs (no raw dumps)."""
import json
import os

ROOT = "/workspace/master-betting"
PRIOR = os.path.join(ROOT, "research", "freebuff_runs", "00_FBQ-GB200-031_work")
HERE = os.path.join(ROOT, "research", "freebuff_runs",
                    "00_FBQ-GB200-031-R1_refill1_work")
OUTDIR = os.path.join(ROOT, "research", "gb200_zero_miss", "lane_reports")
OUT = os.path.join(OUTDIR, "00_FBQ-GB200-031-R1.md")

S = json.load(open(os.path.join(HERE, "refill1_summary.json")))
HO = json.load(open(os.path.join(HERE, "refill1_holdout_eval.json")))
FR = json.load(open(os.path.join(HERE, "refill1_frozen_rules.json")))
PH = json.load(open(os.path.join(PRIOR, "holdout_eval.json")))

L = []
w = L.append

w("# 00_FBQ-GB200-031-R1 — NFL G_minutes_rest (refill pass 1): NEW role/rest/three-in-four/blowout variants + prior red-team")
w("")
w("**Lane:** GB200-031 (`G_minutes_rest`, **NFL only**, never pooled with other sports) · "
  "**Refill pass 1** · **Date:** 2026-12-30 PT · **Research only:** no bets, no orders, "
  "no database writes, no live-system edits, no git commit/push.")
w("")
w("New versioned report (`00_FBQ-GB200-031-R1.md`); prior lane outputs were read only and "
  "not modified. Work dir: `research/freebuff_runs/00_FBQ-GB200-031-R1_refill1_work/` "
  "(script + compact ledgers + JSON summaries).")
w("")
w("## Summary")
w("")
u = S["universes"]
nc = S["new_variant_counts"]
w(f"- **Scope of refill:** prior GB200-031 discovery already tested 242 variants "
  f"(169 A/B real 2026 + Kalshi, 52 fs_hi, 21 fs_all) with **0 combined-BH and 0 Bonferroni "
  f"passes** and 32 frozen candidates scored on holdout (0 CONFIRMED). This refill tests only "
  f"**NEW variants** (none identical to prior ledgers, all prefixed `r1_`): "
  f"**{nc['total_defined']} defined / {nc['total_nonempty']} non-empty** "
  f"(A_real_band {nc['A_nonempty']}/{nc['A_defined']}, B_kalshi85_95 {nc['B_nonempty']}/{nc['B_defined']}, "
  f"C_fs_hi {nc['C_nonempty']}/{nc['C_defined']}, D_fs_all {nc['D_nonempty']}/{nc['D_defined']}).")
w(f"- **Universes (NFL only, pregame-knowable filters):**")
w(f"  - A `real_distinct_legs` 0.80-0.95 discovery: n={u['A_real_band_discovery']['n']}, "
  f"hit={u['A_real_band_discovery']['hit']:.4f}, mean real ask={u['A_real_band_discovery']['price']:.4f}, "
  f"{u['A_real_band_discovery']['games']} games / {u['A_real_band_discovery']['dates']} dates.")
w(f"  - B `kalshi_legs_85_95` (real Kalshi 85-95c asks): n={u['B_kalshi85_95']['n']}, "
  f"hit={u['B_kalshi85_95']['hit']:.4f}, ask={u['B_kalshi85_95']['price']:.4f}, "
  f"{u['B_kalshi85_95']['games']} games / {u['B_kalshi85_95']['dates']} dates.")
w(f"  - C `fs_parlay_legs` NFL 0.80-0.95 historical (2023-24..2025-26): "
  f"n={u['C_fs_hi']['n']}, hit={u['C_fs_hi']['hit']:.4f}, book ask={u['C_fs_hi']['price']:.4f} "
  f"(descriptive support only; `price_source=book_contract`, no synthetic-ask/synthetic-fair rows).")
w(f"  - D `fs_parlay_legs` NFL all: n={u['D_fs_all']['n']} (descriptive only).")
w(f"  - Holdout (untouched, scored once at end): `real_distinct_legs` NFL is_holdout==1, "
  f"0.80-0.95: **n={HO['holdout_rows']} legs / {HO['holdout_games']} game / {HO['holdout_dates']} date** "
  f"(2026-12-28 NYG-DET); hit={HO['holdout_baseline']['hit']:.4f}, ask={HO['holdout_baseline']['price']:.4f}.")
w(f"- **New features this pass (strictly pregame-knowable):** `three_in_four` (3 games in "
  f"12 days from the 2026 NFL schedule; opponent `opp_three_in_four`), opponent short/long rest, "
  f"rest bins (6/7/8/bye>=13), rest-diff sign, new rest x spread x total x family x side "
  f"interactions, blowout-risk (abs_spread>=10) x role/family/side interactions, "
  f"protected/live x spread/family interactions, model/calibration flags (A only), "
  f"player-level three-in-four density (fs), and new role (position/snap/route/target/WOPR) "
  f"x rest x blowout x side x alt-dist combinations.")
w(f"- **Multiple testing (conservative p = max(cluster p, exact one-sided binomial p) for A/B; "
  f"max(cluster p, two-proportion z p) for C/D):** "
  f"**A/B new confirmatory family M={S['confirmatory_M']}**; "
  f"**BH q=0.10 pass: 0 combined, 0 A, 0 B; Bonferroni (0.05/{S['confirmatory_M']}) pass: 0.** "
  f"C/D descriptive: BH pass 0. **No new rule is statistically certified.**")
w(f"- **New frozen rules scored once on holdout:** {S['frozen_n']} "
  f"(12 A + 12 B from discovery top fold-stable |edge| cells); verdicts: "
  f"**{HO['verdict_counts'].get('INCONCLUSIVE',0)} INCONCLUSIVE, "
  f"{HO['verdict_counts'].get('NOT CONFIRMED',0)} NOT CONFIRMED, 0 CONFIRMED.** "
  f"Holdout has 24 legs in 1 game, so only 2 rules had n>=10 and both flipped sign "
  f"(NOT CONFIRMED); the other 22 matched 0-1 holdout legs.")
w(f"- **Red-team of prior GB200-031 discovery (169 A/B variants):** prior ledger had "
  f"4 family-level BH pass (all 'avoid' edges: `team_underdog`, `protected`, "
  f"`prop_underdog`, `prop_protected`), **but 0 pass combined-family BH q=0.10** "
  f"(their combined q=0.154) and **0 pass Bonferroni**. Prior holdout scored 32 frozen "
  f"candidates: 23 INCONCLUSIVE, 9 NOT CONFIRMED, 0 CONFIRMED. So the prior 031 lane has "
  f"**no confirmed edge**. The main prior caveat is that family-only BH was looser than the "
  f"combined confirmatory family; reporting 'BH pass' from family-level alone overstates it.")
w(f"- **80-95% target progress (plain):** the lane finds no reliable positive edge in the "
  f"80-95% band for NFL from rest/role/blowout filters. A discovery cells are mostly "
  f"negative edge vs real Kalshi ask (baseline {u['A_real_band_discovery']['edge_c'] if 'edge_c' in u['A_real_band_discovery'] else round((u['A_real_band_discovery']['hit']-u['A_real_band_discovery']['price'])*100,2)}c). "
  f"Best new descriptive Kalshi cells: `r1_tif_Passing` 34/34 hit 1.000 vs ask 0.890 "
  f"(10 games, BH q 0.44, fold-stable), `r1_spread_le3_Passing` 115 hit 0.9565 vs ask 0.8942 "
  f"(24 games, q 0.44), `r1_Rushing_spread_le3` 315 hit 0.9429 vs ask 0.9009 (24 games). "
  f"These are promising but **underpowered and not certified**; they need more games before "
  f"any 80%+ leg can be called 'right side'.")
w("")
w("## Data and method")
w("")
w("- Read-only derived extracts: `inputs/real_distinct_legs.parquet`, "
  "`inputs/kalshi_legs_85_95.csv.gz`, `inputs/fs_parlay_legs.parquet`, and "
  "`data/raw/nfl_games.csv` (schedule only, for rest / three-in-four / spread / total). "
  "No database opened or modified.")
w("- ET slate dates: the 2026 schedule uses `gameday` and game keys `YYMMMDD` "
  "(e.g. `26DEC28DETNYG`); all date joins use those dates (no raw UTC `[:10]` slicing on "
  "box-score JSONs).")
w("- Features used in filters are pregame-knowable (rest, opponent rest, schedule density, "
  "pregame spread/total, side, family, price band, protected/live flags, model/cal flags, "
  "historical role proxies). Post-game fields (`game_margin`, `blowout20`) are NOT used as "
  "filters; they were only used in the prior descriptive blowout-support check.")
w("- A/B p-values: `p_cons = max(cluster p around 0 vs price, exact one-sided binomial p)`. "
  "BH q=0.10 within family and combined A+B confirmatory family; Bonferroni alpha 0.05/M. "
  "Folds: chronological 3 folds for A/B; 3 seasons for C/D.")
w("- No synthetic-ask/fair ROI claim: A uses real Kalshi ask (`real_distinct_legs.price`), "
  "B uses real Kalshi `ask`; C/D use `book_contract` asks and are labeled descriptive "
  "(`edge_vs_comp` is a hit-rate difference, not an ROI/EDGE claim). No maker-fill claim.")
w("- Multiplicity ledger: one summary record appended to "
  "`research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl`; full new variant rows in "
  "`refill1_work/variant_ledger_ab.csv`, `variant_ledger_c.csv`, `variant_ledger_d.csv`.")
w("")
w("## Candidate filter table — refill1 NEW frozen rules (scored once on holdout)")
w("")
w("Columns: Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict.")
w("")
w("| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |")
w("|---|---|---|---|---|---|")
for c in HO["candidates"]:
    disc = f"{c['discovery_n']} / {c['discovery_hit']:.4f} / {c['discovery_price']:.4f}"
    fold = "yes" if c["fold_stable"] else "no"
    if c["holdout_n"]:
        hn = c["holdout_n"]; hh = f"{c['holdout_hit']:.4f}"; hp = f"{c['holdout_price']:.4f}"
        ho = f"{hn} / {hh} / {hp}"
    else:
        ho = "0 / n/a / n/a"
    w(f"| NFL | `{c['variant']}` | {disc} | {fold} | {ho} | **{c['verdict']}** |")
w("")
w("All 24 new frozen rules: 0 CONFIRMED, 2 NOT CONFIRMED, 22 INCONCLUSIVE. "
  "None passed combined BH, so none could be confirmed even with a larger holdout.")
w("")
w("## Prior GB200-031 frozen candidates (from earlier discovery/holdout pass, unchanged)")
w("")
w("Reported here for completeness; these were scored once in the prior pass and are NOT re-scored.")
w("")
w("| Sport | Rule | Discovery n / hit / price | Fold stable | Holdout n / hit / price | Verdict |")
w("|---|---|---|---|---|---|")
for c in PH["candidates"]:
    d = f"{c['discovery_n']} / {c['discovery_hit']:.4f} / {c['discovery_price']:.4f}"
    fold = "yes" if c["fold_stable"] else "no"
    if c["holdout_n"]:
        ho = f"{c['holdout_n']} / {c['holdout_hit']:.4f} / {c['holdout_price']:.4f}"
    else:
        ho = "0 / n/a / n/a"
    w(f"| NFL | `{c['family']}::{c['variant']}` | {d} | {fold} | {ho} | **{c['verdict']}** |")
w("")
w(f"Prior verdict counts: {PH['candidate_verdict_counts']}.")
w("")
w("## New discovery top cells (NFL, descriptive; not frozen unless in holdout table above)")
w("")
w("### A — real 2026 band 0.80-0.95 (real ask; n>=15, top |edge|)")
w("")
w("| Rule | n | hit | price (ask) | edge (c) | games | BH q fam | BH q comb | fold stable |")
w("|---|---|---|---|---|---|---|---|---|")
for r in S["top_A"][:15]:
    w(f"| `{r['variant']}` | {r['n']} | {r['hit']:.4f} | {r['price']:.4f} | "
      f"{r['edge']*100:+.2f} | {r['games']} | {r['bh_q_family']:.3f} | "
      f"{r['bh_q_combined']:.3f} | {'yes' if r['fold_stable'] else 'no'} |")
w("")
w("### B — Kalshi 85-95c (real ask; n>=15, top |edge|, fold-stable where present)")
w("")
w("| Rule | n | hit | price (ask) | edge (c) | games | BH q fam | BH q comb | fold stable |")
w("|---|---|---|---|---|---|---|---|---|")
for r in S["top_B"][:15]:
    w(f"| `{r['variant']}` | {r['n']} | {r['hit']:.4f} | {r['price']:.4f} | "
      f"{r['edge']*100:+.2f} | {r['games']} | {r['bh_q_family']:.3f} | "
      f"{r['bh_q_combined']:.3f} | {'yes' if r['fold_stable'] else 'no'} |")
w("")
w("### C — fs_parlay_legs NFL historical 0.80-0.95 (book_contract ask; descriptive, no holdout)")
w("")
w("| Rule | n | hit | price | diff vs complement (pp) | games | p_cons | BH q | fold stable |")
w("|---|---|---|---|---|---|---|---|---|")
for r in S["top_C"][:15]:
    w(f"| `{r['variant']}` | {r['n']} | {r['hit']:.4f} | {r['price']:.4f} | "
      f"{r['edge_vs_comp']*100:+.2f} | {r['games']} | {r['p_cons']:.4f} | "
      f"{r['bh_q_family']:.3f} | {'yes' if r['fold_stable'] else 'no'} |")
w("")
w("C cells are historical support only; BH pass 0 and they are not scored on the 2026 holdout.")
w("")
w("## Red-team of prior 031 lane")
w("")
rt = S["redteam_prior"]
w("| Check | Finding |")
w("|---|---|")
w(f"| Prior variants logged | {rt['prior_variants']} (A 84 + B 85; plus 52 fs_hi + 21 fs_all = 242) |")
w(f"| Prior family-level BH q<=0.10 pass | {rt['prior_bh_family_pass']} "
  f"(`team_underdog`, `protected`, `prop_underdog`, `prop_protected`; all 'avoid' edges) |")
w(f"| Prior combined-family BH q<=0.10 pass | **{rt['prior_bh_combined_pass']}** "
  f"(combined q=0.154) |")
w(f"| Prior Bonferroni pass | **{rt['prior_bonf_pass']}** |")
w(f"| Prior holdout verdicts (32 frozen) | {rt['prior_holdout_verdicts']} |")
w("")
w("- The 4 family-level BH passes should **not** be described as BH-certified: the "
  "confirmatory family must be the combined A+B family (M=169), where q=0.154 > 0.10.")
w("- Prior fold-stable negative-edge rules ('avoid') were direction-consistent in discovery "
  "but did not replicate on holdout (NOT CONFIRMED). Treat them as descriptive, not edges.")
w("- No leakage found in prior `add_trailing` (strictly prior dates only). This refill adds "
  "`three_in_four` from the schedule (pregame), never postgame margins.")
w("")
w("## Variant count")
w("")
w(f"- **Prior GB200-031:** 242 logged variants across A/B/fs ledgers (169 real-2026+Kalshi "
  f"confirmatory, 52 fs_hi, 21 fs_all).")
w(f"- **This refill (NEW only):** {nc['total_defined']} defined / {nc['total_nonempty']} non-empty "
  f"variants: A {nc['A_nonempty']} (of {nc['A_defined']}), B {nc['B_nonempty']} (of {nc['B_defined']}), "
  f"C {nc['C_nonempty']} (of {nc['C_defined']}), D {nc['D_nonempty']} (of {nc['D_defined']}).")
w(f"- **New confirmatory family M = {S['confirmatory_M']}** (A+B non-empty); BH q=0.10 pass 0; "
  f"Bonferroni alpha 0.05/{S['confirmatory_M']} pass 0; C/D BH pass 0.")
w(f"- **Newly frozen and scored once on holdout:** {S['frozen_n']} rules; "
  f"verdicts {HO['verdict_counts']}.")
w("")
w("## Guardrails")
w("")
w("- Read-only on all inputs and databases (none opened/modified); no recorder, watchdog, "
  "port 8787, live model, or running process touched; no bets/trading APIs; no git commit/push; "
  "no credential files read or printed.")
w("- No synthetic-ask ROI/EDGE claim (`translated_main_fair` zero-vig rows not used); "
  "real Kalshi asks only for A/B; C/D labeled descriptive `book_contract`.")
w("- No maker-priced ROI/EDGE claim, so maker adverse-selection simulator not needed.")
w("- Holdout rows (2026-12-28, 24 legs / 1 game) scored only once after rules were frozen; "
  "never used to choose/tune variants.")
w("- Disk hygiene: no raw prediction CSV/parquet dumps created; only compact ledgers "
  "(CSV), summary/eval JSONs, script, and this report remain.")
w("")
w("## Files")
w("")
w("- Script: `research/freebuff_runs/00_FBQ-GB200-031-R1_refill1_work/gb200_031_r1_refill1.py`")
w("- Outputs: `refill1_summary.json`, `refill1_frozen_rules.json`, "
  "`refill1_holdout_eval.json`, `variant_ledger_ab.csv`, `variant_ledger_c.csv`, "
  "`variant_ledger_d.csv` in the same work dir.")
w("- Ledger: one summary record `GB200-031-R1_refill1` in "
  "`research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl`.")

os.makedirs(OUTDIR, exist_ok=True)
if os.path.exists(OUT):
    raise SystemExit(f"refusing to overwrite existing report {OUT}")
with open(OUT, "w") as f:
    f.write("\n".join(L) + "\n")
print("wrote", OUT, "lines", len(L))
