#!/usr/bin/env python3
"""Render markdown tables from dec17_22_metrics.json."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
d = json.loads((HERE / "dec17_22_metrics.json").read_text())
R = d["results"]
n_new = d["new_games_n"]
n_comb = d["combined_games_n"]


def ci(s, k):
    return f"[{s[k][0]:+.4f}, {s[k][1]:+.4f}]" if k in s else "n/a"


def row(lbl, s):
    if not s.get("rows"):
        return f"| {lbl} | 0 | 0 | | | | | |"
    return (
        f"| {lbl} | {s['rows']:,} | {s['games']} | {s['hit_rate_all']:.3f} | {s['mean_model']:.3f} | {s['mean_ask']:.3f} | "
        f"{s['brier_model_minus_ask']:+.4f} {ci(s,'brier_diff_ci90')} | {s['logloss_model_minus_ask']:+.4f} {ci(s,'logloss_diff_ci90')} |"
    )


def prow(lbl, s):
    if not s.get("rows"):
        return f"| {lbl} | 0 | | |"
    pr = s["paper_rule"]
    pl = pr.get("pl_per_1_contract_before_fees")
    c = f"[{pr['pl_ci90'][0]:+.4f}, {pr['pl_ci90'][1]:+.4f}]" if "pl_ci90" in pr else "n/a"
    return f"| {lbl} | {pr['picks']:,} | {'n/a' if pl is None else f'{pl:+.4f}'} | {c} |"


lines = []
H = "| sample | n rows | games | hit | mean model | mean ask | Brier diff [90%] | log loss diff [90%] |\n|---|---:|---:|---:|---:|---:|---|---|"
groups = [
    ("Prior 87 (incl. Dec 16 ML)", "prior_87_incl_dec16_ml"),
    (f"NEW Dec 17-22 ({n_new} games), SPREAD/TOTAL", "new_dec17_22_spread_total"),
    (f"NEW Dec 17-22 ({n_new} games), SPREAD/TOTAL + ML", "new_dec17_22_incl_ml"),
    (f"Combined {n_comb}, SPREAD/TOTAL + prior ML (morning market mix)", "combined_spread_total_plus_prior_ml"),
    (f"Combined {n_comb}, incl. Dec 16-22 ML", "combined_incl_dec16_22_ml"),
]
lines.append("### Headline (both sides, excl. degenerate)\n")
lines.append(H)
for lbl, k in groups:
    lines.append(row(lbl, R[k]["headline_excl_degenerate"]))

lines.append("\n### Per-PT-date breakdown (NEW games, incl. ML)\n")
lines.append(H)
for dt, ss in sorted(d["by_pt_date"].items()):
    lines.append(row(dt, ss["headline_excl_degenerate"]))

lines.append("\n### Pre-declared slices\n")
slices = [
    ("SPREAD_excl_degenerate", "SPREAD"),
    ("TOTAL_excl_degenerate", "TOTAL"),
    ("ML_excl_degenerate", "ML"),
    ("ask_ge_0.75_excl_degenerate", "ask >= 0.75"),
    ("time_Q1_excl_degenerate", "Q1"),
    ("time_Q2_excl_degenerate", "Q2"),
    ("time_Q3_excl_degenerate", "Q3"),
    ("time_Q4_12_6_excl_degenerate", "Q4 12-6"),
    ("time_Q4_6_3_excl_degenerate", "Q4 6-3"),
    ("time_Q4_3_1_excl_degenerate", "Q4 3-1"),
    ("time_Q4_1_0_excl_degenerate", "Q4 1-0"),
    ("time_OT_excl_degenerate", "OT"),
]
for lbl, k in groups[1:]:
    lines.append(f"**{lbl}**\n")
    lines.append(H)
    for sl, name in slices:
        lines.append(row(name, R[k][sl]))
    lines.append("")

lines.append("### ML slice detail\n")
lines.append(H)
lines.append(row("ML Dec 17-22 candle grid (both tickers x both sides)", R["ml_dec17_22_candle_only"]["headline_excl_degenerate"]))
lines.append(row("ML combined (master + Dec 16 + Dec 17-22)", R["ml_combined_all"]["headline_excl_degenerate"]))

lines.append("\n### Frozen paper rule (model >= ask + 0.03), P/L per $1 contract before fees\n")
lines.append("| sample / slice | picks | P/L per $1 | 90% CI |\n|---|---:|---:|---|")
for lbl, k in groups:
    for sl, name in [
        ("headline_excl_degenerate", "all"),
        ("SPREAD_excl_degenerate", "SPREAD"),
        ("TOTAL_excl_degenerate", "TOTAL"),
        ("ML_excl_degenerate", "ML"),
        ("ask_ge_0.75_excl_degenerate", "ask>=0.75"),
    ]:
        lines.append(prow(f"{lbl}: {name}", R[k][sl]))

txt = "\n".join(lines) + "\n"
(HERE / "tables.md").write_text(txt)
print(txt)
