#!/usr/bin/env python3
"""Build the GB200-012-R2 NHL D_correlation lane report from compact result JSON."""
import json
import subprocess
from pathlib import Path

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/gb200_012_r2_nhl_d_corr_work"
RES = WORK / "d_corr_r2_result.json"
OUT = ROOT / "research/gb200_zero_miss/lane_reports/00_FBQ-GB200-012-R2_nhl_D_correl.md"

if OUT.exists():
    raise SystemExit(f"Refusing to overwrite existing report: {OUT}")
try:
    subprocess.run(["git", "ls-files", "--error-unmatch", str(OUT.relative_to(ROOT))],
                   cwd=ROOT, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    raise SystemExit(f"Refusing to overwrite git-tracked report: {OUT}")
except subprocess.CalledProcessError:
    pass

r = json.loads(RES.read_text())
V = {v["id"]: v for v in r["variants"]}

def g(vid):
    return V[vid]

def pv(x):
    if x is None:
        return "–"
    if x == 0:
        return "0"
    if x < 1e-4:
        return f"{x:.1e}"
    return f"{x:.4f}"

def n4(x):
    return "–" if x is None else f"{x:.4f}"

def pp(x):
    return "–" if x is None else f"{x*100:+.2f}pp"

def row(vid, kind=None):
    v = g(vid); d = v["disc"]; h = v["hold"]
    if kind == "did":
        eff = pp(d.get("edge"))
    elif v["domain"] in ("real_pair", "kalshi_pair", "fs_hist") and d.get("corr_excess") is not None:
        eff = pp(d.get("corr_excess"))
    else:
        eff = pp(d.get("edge"))
    return (f"| {v['label']} (`{vid}`) | {d['n']} | {n4(d.get('hit'))} | {n4(d.get('price'))} | "
            f"{eff} | {pv(d.get('p'))} | {pv(v.get('q_bh'))} | {v.get('fold_stability')} | "
            f"{h['n']} | {n4(h.get('hit'))} | {n4(h.get('price'))} | {v['verdict']} |")

def table(domain, did_ids=()):
    lines = [
        "| Rule (id) | Disc n | Disc hit | Disc price | Effect (pp) | p | q_BH | Folds | Hold n | Hold hit | Hold price | Verdict |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for v in r["variants"]:
        if v["domain"] != domain:
            continue
        lines.append(row(v["id"], kind="did" if v["id"] in did_ids else None))
    return "\n".join(lines)

meta = r["meta"]
m = r["variant_count"]
n_prior = r["prior_lane_variant_count"]
cum = r["cumulative_lane_variant_count"]
bh_n = sum(1 for v in r["variants"] if v.get("bh_pass"))
bonf10 = sum(1 for v in r["variants"] if v.get("bonferroni_pass"))
bonf05 = sum(1 for v in r["variants"] if v.get("bonferroni_05_pass"))
vc = {}
for v in r["variants"]:
    k = v["verdict"].split(" (")[0]
    vc[k] = vc.get(k, 0) + 1

lines = []
A = lines.append

A("# GB200-012-R2 — NHL D_correlation (Refill Pass 2)")
A("")
A("**Report ID:** `00_FBQ-GB200-012-R2_nhl_D_correl`  ")
A("**Lane:** GB200-012 (NHL D_correlation)  ")
A("**Sport:** NHL only — never pooled with other sports  ")
A("**Generated:** 2026-12-30 (UTC)  ")
A("**Status:** Research only. No bets, orders, DB edits, recorder edits, or git commits/pushes.")
A("")
A("## Summary")
A("")
A("**Core answer.** In NHL, same-game/different-player combos behave close to independence in the real")
A("Kalshi 80–95c band (same-game diff-player prop pair: both-hit 81.32% vs ask-product 80.48%, "
  f"corr excess {pp(g('r2_pair_same_game_diff_player_band_props')['disc']['corr_excess'])} vs empirical independence, "
  f"phi {g('r2_pair_same_game_diff_player_band_props')['disc']['phi']:.3f}, p={pv(g('r2_pair_same_game_diff_player_band_props')['disc']['p'])}),")
A("and in FS historical data (413,468 same-game diff-player main pairs; corr excess ≈0.0pp, "
  f"phi {g('r2_fs_main_same_game_diff_player_player_baseline_all')['disc']['phi']:.4f}; same-side "
  f"{pp(g('r2_fs_main_same_game_diff_player_same_side_player_baseline')['disc']['corr_excess'])} / "
  f"mixed-side {pp(g('r2_fs_main_same_game_diff_player_mixed_side_player_baseline')['disc']['corr_excess'])}).")
A("Kalshi 85–95c same-game pairs are also near independence overall (10,104 pairs; edge "
  f"{pp(g('r2_k85_pair_same_game_all')['disc']['edge'])}, corr excess {pp(g('r2_k85_pair_same_game_all')['disc']['corr_excess'])}, "
  f"p={pv(g('r2_k85_pair_same_game_all')['disc']['p'])}).")
A("")
A("**Where correlation is real.** Same-player points + shots-on-goal are positively correlated in FS history: "
  f"main-line same-side both-hit 28.59% vs player-season-market baseline {pp(g('r2_fs_main_same_player_diff_market_same_side_player_baseline')['disc']['corr_excess'])} "
  f"(phi 0.144, p={pv(g('r2_fs_main_same_player_diff_market_same_side_player_baseline')['disc']['p'])}), and nested same-player/same-market same-side alt pairs hit 33.53% vs independence "
  f"{pp(g('r2_fs_alt_nested_same_player_same_market_same_side')['disc']['corr_excess'])} (phi 0.341, p={pv(g('r2_fs_alt_nested_same_player_same_market_same_side')['disc']['p'])}; 3/3 seasons).")
A("However, FS is `book_contract` only, with no 80–95c main band and no 2026-12-28+ holdout rows, so these are **INCONCLUSIVE**")
A("for a tradeable rule and support **no ROI/EDGE claim**. On the YES side of prior `fs_main_same_player_diff_market`, book fair")
A("largely absorbs correlation (excess vs fair +1.08pp, p=0.208; vs ask −2.30pp), while the NO side shows fair understating")
A("single-leg NO hit rates by ~2.6pp (see Red-team).")
A("")
A("**Pricing conclusion.** Combo pricing in the tested extracts behaves like a product of leg prices (independence benchmark):\n")
A("for same-game diff-player pairs that is close to correct. The clear independence-pricing gaps are structural/nested pairs")
A("(FS nested same-player same-market alt lines; Kalshi same-team spread+spread nested lines) where the product visibly understates")
A("joint hit probability — but these are small-sample or book_contract-only and **not holdout-confirmed**.")
A("")
A("**Only CONFIRMED rule:** `r2_leg_band_no_partner_excl_live_prot` (80–95c NHL leg with no same-game partner, excluding LIVE and PROT):")
A(f"discovery n={g('r2_leg_band_no_partner_excl_live_prot')['disc']['n']}, hit {g('r2_leg_band_no_partner_excl_live_prot')['disc']['hit']:.4f}, price {g('r2_leg_band_no_partner_excl_live_prot')['disc']['price']:.4f}, edge "
  f"{pp(g('r2_leg_band_no_partner_excl_live_prot')['disc']['edge'])}, p={pv(g('r2_leg_band_no_partner_excl_live_prot')['disc']['p'])}, BH q={g('r2_leg_band_no_partner_excl_live_prot')['q_bh']:.4f}, folds 3/3; "
  f"holdout n={g('r2_leg_band_no_partner_excl_live_prot')['hold']['n']}, hit {g('r2_leg_band_no_partner_excl_live_prot')['hold']['hit']:.4f}, price {g('r2_leg_band_no_partner_excl_live_prot')['hold']['price']:.4f}, edge "
  f"{pp(g('r2_leg_band_no_partner_excl_live_prot')['hold']['edge'])} (p={pv(g('r2_leg_band_no_partner_excl_live_prot')['hold']['p'])}).")
A("This is a narrow red-team restriction of the prior no-partner candidate and is fragile: BH q=0.091 is near the 0.10 cutoff,")
A("the holdout is only 2 dates / 28 legs, the edge attenuates from +4.08pp to +1.43pp, and it fails cumulative lane Bonferroni.")
A("Treat as provisional, not a bulletproof edge.")
A("")
A("**Variant count.** This refill tests **89 NEW variants** (prior GB200-012 family = 54; cumulative lane ledger = "
  f"**{cum} variants**). BH q=0.10 across the 89 new primary tests: **{bh_n} pass**; Bonferroni (0.10/89={r['bonferroni_threshold_10']:.6f}; "
  f"0.05/89={r['bonferroni_threshold_05']:.6f}): **{bonf10} pass** at both 10% and 5%. Verdicts: "
  f"{vc.get('CONFIRMED',0)} CONFIRMED, {vc.get('NOT CONFIRMED',0)} NOT CONFIRMED, {vc.get('INCONCLUSIVE',0)} INCONCLUSIVE.")
A("All 15 FS correlation tests pass BH, but all lack holdout coverage; no FS or Kalshi rule can be CONFIRMED from these extracts.")
A("")
A("## Data and method")
A("")
A(f"- **Real Kalshi distinct ticket legs (NHL):** {meta['real']['n_legs']} legs / {meta['real']['n_tickets']} tickets; "
  f"{meta['real']['discovery_legs']} discovery legs / {meta['real']['discovery_tickets']} tickets across {meta['real']['discovery_dates']} dates "
  f"({meta['real']['discovery_date_min']} to {meta['real']['discovery_date_max']}); holdout {meta['real']['holdout_legs']} legs / "
  f"{meta['real']['holdout_tickets']} tickets / {meta['real']['holdout_dates']}; {meta['real']['n_pairs']} within-ticket pairs "
  f"({meta['real']['discovery_pairs']} discovery / {meta['real']['holdout_pairs']} holdout); band legs discovery {meta['real']['discovery_band_legs']} "
  f"(hit {meta['real']['discovery_band_hit']:.4f}, price {meta['real']['discovery_band_price']:.4f}) and holdout {meta['real']['holdout_band_legs']} "
  f"(hit {meta['real']['holdout_band_hit']:.4f}, price {meta['real']['holdout_band_price']:.4f}). All-NHL tickets: {meta['real']['all_nhl_tickets']}.")
A(f"- **Kalshi 85–95c pregame universe (NHL):** {meta['kalshi']['n_legs']} legs / {meta['kalshi']['n_dates']} dates / {meta['kalshi']['n_games']} games "
  f"({meta['kalshi']['date_min']} to {meta['kalshi']['date_max']}); {meta['kalshi']['n_pairs']} same-game pairs; leg types {meta['kalshi']['leg_types']}; "
  f"holdout rows = {meta['kalshi']['holdout_rows']} (no dates on/after 2026-12-28).")
A(f"- **FS parlay legs (NHL):** {meta['fs']['n_rows']} rows (10,151 YES / 10,151 NO), {meta['fs']['n_main']} main + {meta['fs']['n_alt']} alt; "
  f"seasons {meta['fs']['seasons']}; markets {meta['fs']['markets']}; {meta['fs']['n_pairs_main']} main same-game diff-player pairs; "
  f"{meta['fs']['n_nested_same_side']} nested same-side alt pairs; {meta['fs']['n_nested_opp_side']} nested opposite-side alt pairs; "
  f"price_source={meta['fs']['price_sources']} (book_contract); no 80–95c main band; no 2026-12-28+ holdout rows.")
A("- **Joins/dates:** real uses `placed_date` and ET slate date; Kalshi uses provided `date`; FS uses season/game id. No UTC timestamp slicing; no box-score joins.")
A("- **Primary metric:** pair variants use correlation excess vs empirical independence (or stated baseline; player-season-market for FS same-player; fair baseline explicitly named);")
A("  leg/ticket/cluster/paired variants use hit-minus-price edge or paired residual difference. Price = leg ask or product of leg asks (independence benchmark, **not** an actual combo ask).")
A("- **Inference:** game/date-clustered bootstrap/SE: real `placed_date`, Kalshi `date`, FS `gid`; 3 discovery folds (date folds by leg count for real/Kalshi; seasons for FS).")
A("- **Holdout handling:** all masks, metrics, folds, and multiplicity were frozen before holdout scoring; holdout scored once at the end and reported separately below.")
A("- **Guards:** FS has no `translated_main_fair` zero-vig synthetic-ask claims; no real-vig consensus available; no maker simulator needed because no maker-priced ROI/EDGE claims; no `real_kalshi_combos` single-date claims; no sports pooling.")
A("")
A("## Key candidate table (required columns + primary effect)")
A("")
A("| Sport | Rule (id) | Disc n | Disc hit | Disc price | Folds | Hold n | Hold hit | Hold price | Verdict |")
A("|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
for vid in ["r2_leg_band_no_partner_excl_live_prot", "r2_leg_band_no_partner_prop",
            "r2_leg_band_no_partner_85_95", "r2_cluster_same_game_ge2_props",
            "r2_k85_pair_total_total_same_side", "r2_k85_pair_spread_spread_all",
            "r2_pair_same_game_diff_player_band_props", "r2_k85_pair_same_game_all",
            "r2_rt_pair_same_game_vs_cross_did", "r2_fs_main_same_player_diff_market_same_side_player_baseline",
            "r2_fs_alt_nested_same_player_same_market_same_side",
            "r2_fs_main_same_game_diff_player_player_baseline_all"]:
    v = g(vid); d = v["disc"]; h = v["hold"]
    A(f"| NHL | {v['label']} (`{vid}`) | {d['n']} | {n4(d.get('hit'))} | {n4(d.get('price'))} | {v.get('fold_stability')} | "
      f"{h['n']} | {n4(h.get('hit'))} | {n4(h.get('price'))} | {v['verdict']} |")
A("")
A("*DID row note:* `r2_rt_pair_same_game_vs_cross_did` hit/price are group mean price-product residuals for same-game vs cross-game pairs; effect = DID diff.")
A("")
A("## Correlation vs independence: measured findings")
A("")
A("### 1) Same-game / different-player pairs (the main independence question)")
A("")
p1 = g("r2_pair_same_game_diff_player_band_props")["disc"]
A(f"- **Real Kalshi 80–95c prop pairs:** n={p1['n']}, both-hit {p1['hit']:.4f}, ask product {p1['price']:.4f}, edge {pp(p1['edge'])} "
  f"(p_price={pv(p1['p_price'])}); correlation excess {pp(p1['corr_excess'])}, phi {p1['phi']:.3f}, p={pv(p1['p'])}; folds 3/3; holdout n=0. "
  "Near independence; **NOT CONFIRMED** (BH fail).")
p1b = g("r2_pair_same_game_diff_player_band_same_side")["disc"]
A(f"- **Real Kalshi same-game diff-player band, same side:** n={p1b['n']}, edge {pp(p1b['edge'])}, corr {pp(p1b['corr_excess'])}, p={pv(p1b['p'])}, folds 3/3, holdout n=1; **NOT CONFIRMED** (BH fail).")
A(f"- **Cross-game comparator:** n={g('r2_pair_cross_game_band_props')['disc']['n']}, corr excess {pp(g('r2_pair_cross_game_band_props')['disc']['corr_excess'])} "
  f"(p={pv(g('r2_pair_cross_game_band_props')['disc']['p'])}), edge {pp(g('r2_pair_cross_game_band_props')['disc']['edge'])} (nominal p={pv(g('r2_pair_cross_game_band_props')['disc']['p_price'])}; not BH-pass, no holdout).")
A(f"- **Paired DID (same-game minus cross-game price-product residual):** n same-game={g('r2_rt_pair_same_game_vs_cross_did')['disc']['n']} vs cross-group "
  f"{g('r2_rt_pair_same_game_vs_cross_did')['disc']['nB']}; DID {pp(g('r2_rt_pair_same_game_vs_cross_did')['disc']['edge'])} (p={pv(g('r2_rt_pair_same_game_vs_cross_did')['disc']['p'])}), folds 2/3; holdout n=3; **NOT CONFIRMED** (BH fail).")
A(f"- **FS historical same-game diff-player (413,468 pairs):** overall hit 0.2500 vs player-season-market baseline; corr excess {pp(g('r2_fs_main_same_game_diff_player_player_baseline_all')['disc']['corr_excess'])} "
  f"(phi {g('r2_fs_main_same_game_diff_player_player_baseline_all')['disc']['phi']:.4f}); same-side {pp(g('r2_fs_main_same_game_diff_player_same_side_player_baseline')['disc']['corr_excess'])} "
  f"(p={pv(g('r2_fs_main_same_game_diff_player_same_side_player_baseline')['disc']['p'])}), mixed-side {pp(g('r2_fs_main_same_game_diff_player_mixed_side_player_baseline')['disc']['corr_excess'])} "
  f"(p={pv(g('r2_fs_main_same_game_diff_player_mixed_side_player_baseline')['disc']['p'])}); effects are tiny despite huge n; no holdout; **INCONCLUSIVE**.")
A(f"- **Kalshi 85–95c same-game all pairs (10,104):** both-hit 0.7933, ask product 0.8057, edge {pp(g('r2_k85_pair_same_game_all')['disc']['edge'])}, "
  f"corr excess {pp(g('r2_k85_pair_same_game_all')['disc']['corr_excess'])}, phi {g('r2_k85_pair_same_game_all')['disc']['phi']:.3f}, p={pv(g('r2_k85_pair_same_game_all')['disc']['p'])}; folds 3/3; no holdout; **NOT CONFIRMED** (BH fail).")
A(f"- **Kalshi same-team player pairs:** n={g('r2_k85_pair_player_same_team')['disc']['n']}, corr {pp(g('r2_k85_pair_player_same_team')['disc']['corr_excess'])}, phi {g('r2_k85_pair_player_same_team')['disc']['phi']:.3f}, "
  f"p={pv(g('r2_k85_pair_player_same_team')['disc']['p'])}; **NOT CONFIRMED** (BH fail).")
A("")
A("**Read:** for same-game/different-player legs, independence is a reasonable approximation in both real Kalshi band pairs and multi-season FS history. No same-game diff-player mispricing edge survives multiplicity/folds.")
A("")
A("### 2) Same-player correlation (FS historical; correlation evidence only)")
A("")
sp = g("r2_fs_main_same_player_diff_market_same_side_player_baseline")["disc"]
A(f"- **Main same-player points+SOG, same side (both sides):** n={sp['n']}, both-hit 0.2859 vs ask product 0.2839 (edge +0.20pp), "
  f"correlation excess {pp(sp['corr_excess'])} vs player-season-market q, phi {sp['phi']:.4f}, p={pv(sp['p'])}; 3/3 seasons same sign; vs fair baseline "
  f"{pp(g('r2_fs_main_same_player_diff_market_same_side_vs_fair')['disc']['corr_excess'])} (p={pv(g('r2_fs_main_same_player_diff_market_same_side_vs_fair')['disc']['p'])}).")
A("  - Side decomposition (verified directly): YES n=3,069, both-hit 0.2568, single-leg hit 0.4708 vs mean fair 0.4964; fair product 0.2460 -> fair excess +1.08pp (p≈0.208), ask product 0.2798 -> ask edge −2.30pp.")
A("  - NO n=3,069, both-hit 0.3151, single-leg hit 0.5292 vs mean fair 0.5036; fair product 0.2532 -> fair excess +6.19pp, ask product 0.2880 -> ask edge +2.71pp (nominal p≈0.002).")
A("  - **Interpretation:** positive same-player correlation is real (~+2.75pp vs player baseline; phi 0.144), but on YES the book fair largely absorbs it. The apparent both-side fair excess is inflated by fair understating NO single legs by ~2.6pp. No ROI/EDGE claim: FS price_source=book_contract, no 80–95c main band, no holdout. **INCONCLUSIVE** (BH/Bonferroni pass, no holdout coverage).")
A(f"- **Mixed-side same-player diff-market:** n={g('r2_fs_main_same_player_diff_market_mixed_side')['disc']['n']}, both-hit 0.2141 vs ask 0.2849 (edge −7.08pp), "
  f"corr {pp(g('r2_fs_main_same_player_diff_market_mixed_side')['disc']['corr_excess'])}, phi {g('r2_fs_main_same_player_diff_market_mixed_side')['disc']['phi']:.4f}, p={pv(g('r2_fs_main_same_player_diff_market_mixed_side')['disc']['p'])}; mirror of same-side; not tradeable; **INCONCLUSIVE** (no holdout).")
A(f"- **Nested same-player/same-market alt same-side pairs:** n={g('r2_fs_alt_nested_same_player_same_market_same_side')['disc']['n']}, both-hit 0.3353 vs empirical independence 0.2500 / ask product 0.2778; "
  f"corr excess {pp(g('r2_fs_alt_nested_same_player_same_market_same_side')['disc']['corr_excess'])}, phi {g('r2_fs_alt_nested_same_player_same_market_same_side')['disc']['phi']:.3f}, p={pv(g('r2_fs_alt_nested_same_player_same_market_same_side')['disc']['p'])}; 3/3 seasons; edge vs ask product +5.75pp; YES +4.08pp, NO +7.41pp; **INCONCLUSIVE** (no holdout; book_contract; no ROI/EDGE claim).")
A(f"- **Nested opposite-side alt pairs (structural negative controls):** all n=4,504 hit 0.0824, corr {pp(g('r2_fs_alt_nested_same_player_same_market_opp_side')['disc']['corr_excess'])}, phi −0.657; different-line n=2,252 hit 0.1647, corr −7.53pp; same-line n=2,252 hit 0.0000 (mutually exclusive). **INCONCLUSIVE** (no holdout; sanity checks, not candidates).")
A(f"- **Main same-player same-market opposite-side sanity:** n=7,899, both-hit 0.0000 (impossible YES+NO same line); structural negative control.")
A("")
A("### 3) Structural Kalshi pairs (small-n; no holdout)")
A("")
A(f"- **Total+total same side:** n={g('r2_k85_pair_total_total_same_side')['disc']['n']}, both-hit 0.8256, ask product 0.8013, edge {pp(g('r2_k85_pair_total_total_same_side')['disc']['edge'])}, "
  f"corr excess {pp(g('r2_k85_pair_total_total_same_side')['disc']['corr_excess'])}, phi {g('r2_k85_pair_total_total_same_side')['disc']['phi']:.3f}, p={pv(g('r2_k85_pair_total_total_same_side')['disc']['p'])}, BH q=0.096; folds 2/3 (one fold edge 0.00) -> **NOT CONFIRMED** (fails fold replication); no holdout.")
A(f"- **Spread+spread same-team nested pairs:** n={g('r2_k85_pair_spread_spread_all')['disc']['n']}, both-hit 0.9535, ask product 0.8109, edge +14.26pp (nominal price p={pv(g('r2_k85_pair_spread_spread_all')['disc']['p_price'])}; price BH q=0.0001), but primary correlation excess {pp(g('r2_k85_pair_spread_spread_all')['disc']['corr_excess'])} "
  f"(p={pv(g('r2_k85_pair_spread_spread_all')['disc']['p'])}), folds 1/3, n=43, phi 1.0; **NOT CONFIRMED** by pre-specified primary/fold rule; no holdout. Suggestive independence-pricing gap only; not an actual combo quote; needs larger sample/holdout.")
A(f"- **Spread+spread different-team pairs:** n=0. **Spread+total:** n=704, corr {pp(g('r2_k85_pair_spread_total')['disc']['corr_excess'])}, p={pv(g('r2_k85_pair_spread_total')['disc']['p'])}; **NOT CONFIRMED**.")
A("- **Kalshi 85–95c legs:** all five leg variants fail BH; e.g., game total edge −0.79pp, spread +2.36pp, player_no −0.90pp; no leg rule survives. All **NOT CONFIRMED** (BH fail), no holdout.")
A("")
A("## Red-team of prior GB200-012 candidates")
A("")
rt1 = r["redteam_diagnostics"]["prior_leg_band_no_same_game_partner"]
rt2 = r["redteam_diagnostics"]["prior_leg_band_all_nhl_ticket"]
rt3 = r["redteam_diagnostics"]["prior_fs_main_same_player_diff_market"]
A("### Prior `leg_band_no_same_game_partner` (discovery n=208, hit 0.9038, price 0.8650, edge +3.88pp, p=0.0288, prior q=0.519)")
A(f"- Concentration: top date share {rt1['top_date_share']*100:.1f}%, top ticket share {rt1['top_ticket_share']*100:.1f}%; leave-one-date over {rt1['leave_one_date']['n_dates']} dates gives {rt1['leave_one_date']['positive_dates']} positive, edge range {pp(rt1['leave_one_date']['loo_min'])} to {pp(rt1['leave_one_date']['loo_max'])}. Raw edge is not one-date driven.")
A(f"- **Matched control (5c price + ticket size):** n={g('r2_rt_no_partner_matched')['disc']['n']}, treated hit 0.9211, paired residual diff {pp(g('r2_rt_no_partner_matched')['disc']['edge'])}, p={pv(g('r2_rt_no_partner_matched')['disc']['p'])}, folds 2/3; holdout n=6, edge −16.33pp. Not significant vs matched partner legs.")
A(f"- **Within-ticket paired control:** n={g('r2_rt_no_partner_within_ticket')['disc']['n']}, paired diff {pp(g('r2_rt_no_partner_within_ticket')['disc']['edge'])}, p={pv(g('r2_rt_no_partner_within_ticket')['disc']['p'])}, holdout n=4, edge −13.77pp.")
A("- **Refill restriction (new variant):** `r2_leg_band_no_partner_excl_live_prot` (excludes LIVE and PROT) gives discovery n=196, hit 0.9031, price 0.8623, edge +4.08pp, p=0.0184, BH q=0.0908, folds 3/3; holdout n=28, hit 0.9286, price 0.9143, edge +1.43pp (p=0.653). **CONFIRMED per pre-specified rule** (BH pass + 3/3 folds + holdout n≥20 + same sign), but BH is marginal, holdout is only 2 dates/28 legs, and cumulative lane Bonferroni fails. The prop-only subset (`r2_leg_band_no_partner_prop`, n=135, edge +6.04pp, p=0.0062, BH q=0.0366, 3/3) has holdout n=0 -> **INCONCLUSIVE** (holdout n<20).")
A("")
A("### Prior `leg_band_all_nhl_ticket` (discovery n=151, hit 0.9272, price 0.8726, edge +5.45pp, p=0.0142, prior q=0.385)")
A(f"- **Single-date concentration:** top date share {rt2['top_date_share']*100:.1f}%, top ticket share {rt2['top_ticket_share']*100:.1f}%; only {rt2['leave_one_date']['n_dates']} dates, LOO edge {pp(rt2['leave_one_date']['loo_min'])} to {pp(rt2['leave_one_date']['loo_max'])}. This prior candidate is largely one-date/one-ticket driven.")
A(f"- **Matched control:** n={g('r2_rt_all_nhl_ticket_matched')['disc']['n']}, paired diff {pp(g('r2_rt_all_nhl_ticket_matched')['disc']['edge'])}, p={pv(g('r2_rt_all_nhl_ticket_matched')['disc']['p'])}, folds 1/3, holdout n=0. No matched confirmation.")
A(f"- **New ticket variants:** `r2_tix_all_nhl_ge2` n={g('r2_tix_all_nhl_ge2')['disc']['n']}, edge {pp(g('r2_tix_all_nhl_ge2')['disc']['edge'])}, p={pv(g('r2_tix_all_nhl_ge2')['disc']['p'])}, holdout n=0, small discovery n -> **INCONCLUSIVE**; `r2_tix_size_2_4` n=45, edge +10.19pp, p=0.193, holdout n=8 -> **NOT CONFIRMED**. Prior all-NHL edge is not confirmed and concentrated.")
A("")
A("### Prior `fs_main_same_player_diff_market` (YES-only; book_contract; no holdout)")
A(f"- n={rt3['n']} pairs / {rt3['players']} players / {rt3['games']} games; both-hit {rt3['both']:.4f}; phi {rt3['phi']:.4f}; 3/3 seasons positive.")
A(f"- Excess vs season-market q: {pp(rt3['excess_vs_q'])} (game-cluster p={pv(rt3['p_vs_q_gid'])}); vs player-season-market q: {pp(rt3['excess_vs_pq'])} (game-cluster p={pv(rt3['p_vs_pq_gid'])}; player-cluster p={pv(rt3['p_vs_pq_player'])}).")
A(f"- Excess vs book fair: {pp(rt3['excess_vs_fair'])} (p={pv(rt3['p_vs_fair_gid'])}); vs ask: {pp(rt3['excess_vs_ask'])}.")
A(f"- Player concentration low: top5 player share {rt3['top5_player_share']*100:.1f}%, top10 {rt3['top10_player_share']*100:.1f}%; leave-top20-player-out excess vs fair {pp(rt3['loo_top20_player_excess_vs_fair_min'])} to {pp(rt3['loo_top20_player_excess_vs_fair_max'])}; per-season vs fair: "
  + ", ".join(f"{x['season']} {pp(x['excess_vs_fair'])}" for x in rt3["per_season"]) + ".")
A("- **Red-team verdict:** correlation is real, but on the YES side book fair largely absorbs it (+1.08pp, p=0.21) and ask pricing is above both-hit (−2.30pp). Correlation does **not** imply a tradeable edge. No holdout coverage -> **INCONCLUSIVE** (no ROI/EDGE claim). See NO-side fair calibration caveat above.")
A("")
A("## Holdout scoring (frozen rules; separate)")
A("")
A(f"- Holdout window: `placed_date >= 2026-12-28` (real dates {meta['real']['holdout_dates']}); {meta['real']['holdout_legs']} legs, {meta['real']['holdout_tickets']} tickets, {meta['real']['holdout_pairs']} pairs. Holdout band legs: {meta['real']['holdout_band_legs']}, hit {meta['real']['holdout_band_hit']:.4f}, price {meta['real']['holdout_band_price']:.4f} (edge +0.39pp).")
A("- Kalshi extract has **0** holdout rows (max date 2026-12-26); FS extract has **0** holdout rows. All Kalshi and FS variants are INCONCLUSIVE on holdout coverage, regardless of discovery BH/folds.")
A("- Only 4 real rules have holdout n≥20: "
  + "; ".join(f"`{v['id']}` n={v['hold']['n']} edge {pp(v['hold']['edge'])} ({v['verdict'].split(' (')[0]})" for v in r["variants"] if v["hold"]["n"] >= 20) + ".")
A("- No pair/ticket/cluster rule reaches holdout n≥20; real holdout pairs are 119 total but spread over many variants, and holdout tickets are only 18. The 2-date holdout is too small to validate most candidates; do not overinterpret.")
A("- The single CONFIRMED rule has holdout edge +1.43pp on n=28 (hit 0.9286, price 0.9143); this is positive but not statistically distinguishable from zero (p=0.65) and much smaller than discovery +4.08pp.")
A("")
A("## Multiplicity ledger and variant count")
A("")
A(f"- **New variants tested in this refill:** {m} (`d_corr_r2_ledger.jsonl` / `.csv`); by domain: " + ", ".join(f"{k} {v}" for k, v in r["variant_counts"].items()) + ".")
A(f"- **Prior GB200-012 lane family:** {n_prior} variants. **Cumulative lane count:** {cum} variants. Prior T3 NHL sweep had 28 unique cells; R2 avoids identical floor/same-game/same-player/diff-market cells and adds red-team matched/DID, nested alt same-player/same-market, Kalshi 85–95c pairs, cluster/ticket rules.")
A(f"- **BH q=0.10 across all {m} new primary tests:** threshold for smallest p = {r['bonferroni_threshold_10']:.6f}; {bh_n} pass (all 15 FS historical tests plus 3 real-leg/cluster tests and 1 Kalshi total-total same-side pair).")
A(f"- **Bonferroni (0.10/{m} and 0.05/{m}):** {bonf10} pass at 10% and {bonf05} at 5%, all FS historical correlation/structural tests; no real Kalshi or Kalshi-pair variant passes Bonferroni.")
A(f"- **Cumulative lane Bonferroni threshold (0.10/{cum}):** {r['cumulative_bonferroni_threshold_10']:.6f}. The lone CONFIRMED rule (p=0.0184) does **not** pass cumulative Bonferroni; treat as provisional BH-only finding.")
A("- **BH-pass non-FS detail:** `r2_leg_band_no_partner_prop` (q=0.0366, holdout 0 -> INCONCLUSIVE), `r2_cluster_same_game_ge2_props` (q=0.0341, holdout 0 -> INCONCLUSIVE), `r2_leg_band_no_partner_excl_live_prot` (q=0.0908 -> CONFIRMED), `r2_k85_pair_total_total_same_side` (q=0.0958, folds 2/3, holdout 0 -> NOT CONFIRMED).")
A("")
A("## Complete variant ledger (89 new variants)")
A("")
A("Notes: hit/price are probabilities for leg/ticket/cluster/pair rules; for pair rules price = product of leg asks (independence benchmark). For DID rows, hit/price are group mean residuals and n is the same-game group n. Hold columns show the single end-of-study holdout score (n=0 / – when no holdout rows match).")
A("")
A("### Real Kalshi tickets — legs (13), tickets (11), clusters (5), red-team paired/DID (5)")
A("")
A("#### Real legs")
A(table("real_leg"))
A("")
A("#### Real tickets")
A(table("real_ticket"))
A("")
A("#### Real same-game / same-player clusters")
A(table("real_cluster"))
A("")
A("#### Real red-team paired/DID")
A(table("real_rt", did_ids=("r2_rt_pair_same_game_vs_cross_did", "r2_rt_pair_same_game_props_vs_cross_did")))
A("")
A("### Real Kalshi ticket pairs (15)")
A(table("real_pair"))
A("")
A("### Kalshi 85–95c pregame legs (5) and same-game pairs (20)")
A("")
A("#### Kalshi legs")
A(table("kalshi_leg"))
A("")
A("#### Kalshi pairs")
A(table("kalshi_pair"))
A("")
A("### FS historical (15; book_contract only; correlation/outcomes only; no holdout)")
A(table("fs_hist"))
A("")
A("## Limits and guards")
A("")
A("- **NHL only**; no sports pooled. Holdout untouched during design/tuning; frozen rules scored once.")
A("- **No synthetic-ask / zero-vig claims:** FS `translated_main_fair` is not used for ROI/EDGE; FS `price_source=book_contract` and no real-vig consensus is available here. Kalshi prices are real extracted asks, but pair `price_prod` is an independence benchmark, not an actual combo quote. No maker-priced ROI/EDGE claim (maker simulator not applicable).")
A("- **No single-date real_kalshi_combos claims; no box-score joins; ET slate-date handling; no UTC `[:10]` slicing.** We used the provided derived extracts only.")
A("- **Holdout scarcity:** real holdout has only 2 dates (Dec 28–29, 2026) and 62 legs / 18 tickets; Kalshi and FS extracts have no holdout dates. FS main band lacks 80–95c legs; FS alt fair max is 0.838. Therefore FS/Kalshi candidates are INCONCLUSIVE even when discovery BH passes.")
A("- **No DB access; no writes to etc; no trades; no git commit/push; no secrets; no deletion of shared inputs or other studies' files.**")
A("- **Compute/disk:** local Python lightweight; no compute-plane offload needed. Outputs compacted to ~448 KB (no prediction dumps): result JSON 172K, ledger JSONL 138K, ledger CSV 27K, script, run log.")
A("- **No-overwrite guard:** target report path was not git-tracked and did not exist; written as new versioned file `00_FBQ-GB200-012-R2_nhl_D_correl.md`. Existing `GB200-012.md` (mislabeled NBA live-state content) was left untouched and not modified.")
A("")
A("## Artifacts")
A("")
A("- Script: `research/freebuff_runs/gb200_012_r2_nhl_d_corr_work/analyze_d_corr_nhl_r2.py`")
A("- Results: `research/freebuff_runs/gb200_012_r2_nhl_d_corr_work/d_corr_r2_result.json`")
A("- Ledger: `research/freebuff_runs/gb200_012_r2_nhl_d_corr_work/d_corr_r2_ledger.jsonl` and `.csv`")
A("- Run log: `research/freebuff_runs/gb200_012_r2_nhl_d_corr_work/run.log`")
A("- Report builder: `research/freebuff_runs/gb200_012_r2_nhl_d_corr_work/make_report_r2.py`")

OUT.write_text("\n".join(lines) + "\n")
print(f"wrote {OUT} ({OUT.stat().st_size} bytes, {len(lines)} lines)")
