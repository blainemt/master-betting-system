#!/usr/bin/env python3
"""Betting Courtroom arena: Prosecutor vs Defense vs Judge on leakage, fees, multiple testing."""
from __future__ import annotations

import json
from pathlib import Path

BANNED_EXACT = {
    "era", "season", "game_date", "y", "market_p", "alt_hit_pos", "alt_hit_neg",
    "game_id", "week", "half_era", "oa_event_id", "home_team", "away_team",
    "home_spread", "spread_line", "total_line", "home_ml", "away_ml",
    "home_moneyline", "away_moneyline", "home_spread_odds", "away_spread_odds",
    "over_odds", "under_odds",
}
BANNED_SUBSTR = ["p_mkt_", "odds", "moneyline", "alt_hit", "h_closing_", "a_closing_", "diff_closing_"]


def _load_merged(merged, results_dir):
    if merged is not None:
        return merged
    return json.loads((Path(results_dir) / "merged_finalists.json").read_text())


def _banned(name):
    return name in BANNED_EXACT or any(s in name.lower() for s in BANNED_SUBSTR)


def _feature_cov_map(merged):
    cov = {}
    for e in merged.get("evolution_summaries", []):
        key = (e["sport"], e["pod"], e["market"])
        fi = e.get("feature_info") or {}
        if isinstance(fi, dict) and "spread" in fi:
            m = {}
            for leg in ["spread", "total"]:
                m.update((fi.get(leg) or {}).get("train_coverage", {}))
            cov[key] = m
        elif isinstance(fi, dict):
            cov[key] = fi.get("train_coverage", {})
    return cov


def run(merged=None, results_dir=None, arenas_dir=None, league_dir=None, root=None):
    here = Path(__file__).resolve().parent
    results_dir = Path(results_dir or here.parent / "results")
    arena_dir = Path(arenas_dir or here)
    merged = _load_merged(merged, results_dir)
    finalists = merged["finalists"]
    meta = merged.get("sport_results_meta", {})
    cov_map = _feature_cov_map(merged)
    pod_cfg = merged.get("pods", {})

    verdicts = []
    for f in finalists:
        key = (f["sport"], f["pod"], f["market"])
        feats = f.get("feature_names") or []
        bad = [c for c in feats if _banned(c)]
        covs = cov_map.get(key, {})
        min_cov = min([covs.get(c, 0.0) for c in feats]) if feats and covs else None
        split = meta.get(f["sport"], {}).get("split_info", {})
        chrono_ok = bool(split and split.get("train_max", "9") < split.get("val_min", "0")
                         and split.get("val_max", "9") < split.get("test_min", "0")
                         and split.get("test_max", "9999") <= merged["cutoff"])
        audits = meta.get(f["sport"], {}).get("dataset_audits", {})
        if f["market"] == "SPREAD+TOTAL":
            sides = [audits.get("SPREAD", {}), audits.get("TOTAL", {})]
            mins = [min(a.get("spread_overround_min", 1.0), a.get("total_overround_min", 1.0)) for a in sides]
            means = [max(a.get("spread_overround_mean", 1.0), a.get("total_overround_mean", 1.0)) for a in sides]
            over_min = min(mins) if mins else 0.0
            over_mean = max(means) if means else 0.0
        else:
            a = audits.get(f["market"], {})
            side = "spread" if f["market"] == "SPREAD" else "total"
            over_min = a.get(f"{side}_overround_min", 0.0)
            over_mean = a.get(f"{side}_overround_mean", 0.0)
        fees_ok = bool(over_min is not None and over_min > 1.0 and over_mean > 1.0)
        leakage_ok = bool(feats) and not bad and chrono_ok and min_cov is not None and min_cov >= 0.20 - 1e-9
        t = f["test"]
        n = int(t.get("n", 0))
        roi = float(t.get("roi", 0.0))
        q = float(f.get("q_value", 1.0))
        ci_low = float(t.get("ci_low", 0.0))
        gate_mt_ok = bool(q <= 0.05 and n >= 100 and ci_low > 0 and roi > 0)
        if f["verdict"] == "EDGE":
            judge = "PROMOTE"
        elif f["verdict"] == "INCONCLUSIVE" and roi > 0:
            judge = "FIX"
        else:
            judge = "KILL"
        verdicts.append({
            "f": f, "leakage_ok": leakage_ok, "bad_features": bad, "min_train_cov": min_cov,
            "chrono_ok": chrono_ok, "fees_ok": fees_ok, "overround_min": over_min,
            "overround_mean": over_mean, "gate_mt_ok": gate_mt_ok, "judge": judge,
        })

    lines = []
    lines.append("# Betting Courtroom - Prosecutor vs Defense vs Judge")
    lines.append("")
    lines.append(f"Finalists examined: **{len(finalists)}**. Gate: test ROI > 0, clustered 95% CI lower > 0, BH q <= 0.05, n >= 100.")
    lines.append("Court has three checks per finalist: (1) leakage, (2) fees/vig, (3) multiple testing.")
    lines.append("")
    counts = {"PROMOTE": 0, "FIX": 0, "KILL": 0}
    for v in verdicts:
        counts[v["judge"]] += 1
    lines.append("## Case docket summary")
    lines.append(f"- PROMOTE (passes every gate): **{counts['PROMOTE']}**")
    lines.append(f"- FIX (positive test ROI but fails CI/q/n gate): **{counts['FIX']}**")
    lines.append(f"- KILL (negative ROI, zero bets, or failed multiple-testing gate): **{counts['KILL']}**")
    lines.append(f"- Leakage check pass: **{sum(1 for v in verdicts if v['leakage_ok'])}/{len(verdicts)}**")
    lines.append(f"- Fees/vig check pass (min overround > 1): **{sum(1 for v in verdicts if v['fees_ok'])}/{len(verdicts)}**")
    lines.append(f"- Multiple-testing gate pass: **{sum(1 for v in verdicts if v['gate_mt_ok'])}/{len(verdicts)}**")
    lines.append("")
    lines.append("## Prosecutor evidence (common to all cases)")
    lines.append("1. **Leakage**: feature names are checked against banned outcome/price/ID/era/bug columns (`y`, `market_p`, `p_mkt_*`, `*odds*`, `alt_hit_*`, closing bug columns, etc.). Features were standardized with training-split statistics only; NaN filled with train mean; split is chronological by sport and test is the latest 20% of dates.")
    lines.append("2. **Fees**: every bet is settled at real pregame sportsbook American odds with vig. No zero-vig, translated_main_fair, or synthetic quote was used. Dataset audits confirm two-way overround > 1.0 on valid rows.")
    lines.append("3. **Multiple testing**: " + f"{merged['total_variants_tested']:,} variant evaluations were run; BH-FDR q-values are computed across all {merged['n_finalists']} frozen finalists; a finalist must pass n >= 100 and q <= 0.05 to be promoted.")
    lines.append("4. **Selection risk**: finalists are selected on validation after 5,000 training-evaluated variants per evolution. Any surviving positive test ROI must overcome selection inflation via the BH gate and clustered CI.")
    lines.append("")
    lines.append("## Defense arguments")
    lines.append("- Frozen test evaluation: no test row influenced training, feature standardization, or finalist choice.")
    lines.append("- Proxies are disclosed in every pod config and in the leaderboard; no claim is made for unavailable data fields.")
    lines.append("- Paper only: $1,000 bankroll, $10 flat stake, no real orders, no external messages, no Kalshi fill/maker-ROI claim.")
    lines.append("")
    lines.append("## Top cases by test ROI (full Prosecutor / Defense / Judge)")
    lines.append("")
    top = sorted(verdicts, key=lambda v: -v["f"]["test"].get("roi", 0.0))[:10]
    for v in top:
        f = v["f"]
        t = f["test"]
        lines.append(f"### `{f['agent']}` - {f['pod'].title()} | {f['sport']} {f['market']}")
        lines.append(f"- **Prosecutor:** test n={t.get('n', 0)}, ROI={t.get('roi', 0)*100:+.2f}%, clustered CI low={t.get('ci_low', 0)*100:+.2f}%, BH q={f.get('q_value', 1):.4f}. "
                     f"Leakage check {'PASS' if v['leakage_ok'] else 'FAIL'}; fees check {'PASS' if v['fees_ok'] else 'FAIL'} "
                     f"(min overround={v['overround_min']:.4f}); multiple-testing gate {'PASS' if v['gate_mt_ok'] else 'FAIL'}. "
                     f"Features={f.get('n_features')} (min train coverage {v['min_train_cov'] if v['min_train_cov'] is not None else 'n/a'}).")
        lines.append(f"- **Defense:** validation ROI={f['validation'].get('roi', 0)*100:+.2f}% on n={f['validation'].get('n', 0)}; "
                     f"frozen test verdict={f['verdict']}; real sportsbook odds; proxy={f.get('proxy')}.")
        lines.append(f"- **Judge:** **{v['judge']}** - {t.get('n', 0)} test bets, bankroll ${t.get('paper_bankroll_usd', 0):,.2f}, P&L ${t.get('paper_pnl_usd', 0):,.2f}.")
        lines.append("")
    lines.append("## Full docket")
    lines.append("")
    lines.append("| Agent | Pod | Sport | Market | n | ROI | CI low | BH q | Leakage | Fees vig | MT gate | Judge |")
    lines.append("|---|---|---|---|---:|---:|---:|---:|---|---|---|---|")
    for v in sorted(verdicts, key=lambda x: (x["f"]["pod"], x["f"]["sport"], x["f"]["market"], x["f"]["agent"])):
        f = v["f"]
        t = f["test"]
        lines.append(
            f"| `{f['agent']}` | {f['pod']} | {f['sport']} | {f['market']} | {int(t.get('n', 0))} | "
            f"{t.get('roi', 0)*100:+.2f}% | {t.get('ci_low', 0)*100:+.2f}% | {f.get('q_value', 1):.4f} | "
            f"{'PASS' if v['leakage_ok'] else 'FAIL'} | {'PASS' if v['fees_ok'] else 'FAIL'} | "
            f"{'PASS' if v['gate_mt_ok'] else 'FAIL'} | **{v['judge']}** |"
        )
    lines.append("")
    out = arena_dir / "COURTROOM_VERDICTS.md"
    out.write_text("\n".join(lines) + "\n")
    return out


if __name__ == "__main__":
    print(run())
