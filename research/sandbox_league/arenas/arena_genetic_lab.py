#!/usr/bin/env python3
"""Genetic Mutation Lab arena: crossover, mutation and culling lineage."""
from __future__ import annotations

import json
from pathlib import Path


def _load_merged(merged, results_dir):
    if merged is not None:
        return merged
    return json.loads((Path(results_dir) / "merged_finalists.json").read_text())


def run(merged=None, results_dir=None, arenas_dir=None, league_dir=None, root=None):
    here = Path(__file__).resolve().parent
    results_dir = Path(results_dir or here.parent / "results")
    arenas_dir = Path(arenas_dir or here)
    merged = _load_merged(merged, results_dir)
    evos = merged["evolution_summaries"]
    finalists = merged["finalists"]

    by_key = {}
    for f in finalists:
        by_key.setdefault((f["sport"], f["pod"], f["market"]), []).append(f)

    lines = []
    lines.append("# Genetic Mutation Lab - Lineage Log")
    lines.append("")
    lines.append("Evolutionary search over vectorized numpy strategy agents, run on training dates only.")
    lines.append("Finalist choice uses validation dates only; test dates are scored once for frozen finalists.")
    lines.append("")
    lines.append("## Operators")
    lines.append("- Population: 1,000 agents per pod per sport-market evolution (6 pods; Marcus joins spread+total per sport).")
    lines.append("- Generations: 5 per evolution; 5,000 agent evaluations per evolution.")
    lines.append("- Selection/culling: rank by shrunk training fitness `total_return / (n_bets + 50)` with a minimum-bets factor; **bottom 50% culled** each generation (500 of 1,000). Top 50% survive unchanged (elitism).")
    lines.append("- Parents: top 20% of the generation (200 agents) form the breeding pool.")
    lines.append("- Crossover: 50% uniform feature-weight crossover plus scalar crossover (scale/bias/edge threshold).")
    lines.append("- Mutation: 15% per-weight rate (Gaussian sigma 0.30), 2% weight reset, multiplicative scale mutation (sigma 0.15), bias/tau Gaussian mutation.")
    lines.append("- Genes: sparse linear feature weights, sigmoid scale, sigmoid bias, and minimum edge threshold above real sportsbook vigged implied probability.")
    lines.append(f"- Total variant evaluations logged: **{merged['total_variants_tested']:,}** across **{merged['n_evolutions']}** evolutions (also in `multiple_testing_ledger.jsonl`).")
    lines.append("")
    lines.append("## Generation lineage by evolution")
    lines.append("")
    lines.append("| Sport | Market | Pod | Feat d | Gen0 best train ROI | Gen4 best train ROI | Delta train ROI | Median fitness G0->G4 | Culled total (5 gens) | Test ROI range of finalists |")
    lines.append("|---|---|---|---:|---:|---:|---:|---|---:|---|")
    for e in sorted(evos, key=lambda x: (x["sport"], x["market"], x["pod"])):
        gl = e.get("generations_log") or []
        if not gl:
            lines.append(f"| {e['sport']} | {e['market']} | {e['pod']} | 0 | - | - | - | - | 0 | no evolution |")
            continue
        g0, g4 = gl[0], gl[-1]
        n_feat = None
        fi = e.get("feature_info") or {}
        if isinstance(fi, dict) and "spread" in fi:
            n_feat = fi["spread"].get("n_selected", 0) + fi["total"].get("n_selected", 0)
        elif isinstance(fi, dict):
            n_feat = fi.get("n_selected")
        culled_total = sum(int(g.get("n_culled", 0)) for g in gl)
        fs = by_key.get((e["sport"], e["pod"], e["market"]), [])
        if fs:
            rois = [f["test"]["roi"] for f in fs]
            roi_txt = f"{min(rois)*100:.2f}% .. {max(rois)*100:.2f}%"
        else:
            roi_txt = "-"
        lines.append(
            f"| {e['sport']} | {e['market']} | {e['pod']} | {n_feat if n_feat is not None else '-'} | "
            f"{g0.get('best_train_roi', 0)*100:.2f}% | {g4.get('best_train_roi', 0)*100:.2f}% | "
            f"{(g4.get('best_train_roi', 0)-g0.get('best_train_roi', 0))*100:+.2f}% | "
            f"{g0.get('median_fitness', 0):+.4f} -> {g4.get('median_fitness', 0):+.4f} | "
            f"{culled_total} | {roi_txt} |"
        )
    lines.append("")
    lines.append("## Finalist lineage")
    lines.append("")
    lines.append("| Agent | Pod | Sport | Market | Born gen | Parents | Validation ROI | Test ROI | Test n | Verdict |")
    lines.append("|---|---|---|---|---:|---|---:|---:|---:|---|")
    for f in sorted(finalists, key=lambda x: (x["sport"], x["market"], x["pod"], x["agent"])):
        parents = f.get("parents")
        p_txt = ", ".join(parents) if parents else "-"
        lines.append(
            f"| `{f['agent']}` | {f['pod']} | {f['sport']} | {f['market']} | {f.get('born_gen')} | "
            f"{p_txt} | {f['validation'].get('roi', 0)*100:.2f}% | {f['test'].get('roi', 0)*100:.2f}% | "
            f"{int(f['test'].get('n', 0))} | {f['verdict']} |"
        )
    lines.append("")
    lines.append("## Reading the lineage honestly")
    lines.append("- Training best ROI is in-sample selection; validation is used only to pick finalists; the test columns are the only out-of-sample evidence.")
    lines.append("- Strong training fitness with weak or negative test ROI is expected overfitting from ~5,000 variants per evolution; the BH gate and no-EDGE verdicts are the guardrail.")
    lines.append("- Proxies are flagged in pod configs and in the leaderboard; proxy results are not claims about unavailable data (1Q/1H, xG, travel, public bet %, minutes in NFL).")
    lines.append("")
    out = arenas_dir / "GENETIC_LINEAGE.md"
    out.write_text("\n".join(lines) + "\n")
    return out


if __name__ == "__main__":
    print(run())
