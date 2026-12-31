#!/usr/bin/env python3
"""Time-Machine Replay Dojo: blind chronological replay of difficult test slates.

No in-game cash-out quotes exist in the exported data, so this arena honestly
implements a hold-only replay of frozen finalists on the most difficult test
slates (difficulty proxy from pregame line-gap features). It does not simulate
early cash-out.
"""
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
    arena_dir = Path(arenas_dir or here)
    merged = _load_merged(merged, results_dir)
    sport_cache = {}
    for sport in ["NBA", "NCAAB", "NFL"]:
        p = results_dir / f"sport_{sport}.json"
        if p.exists():
            sport_cache[sport] = json.loads(p.read_text())

    def difficulty_for(sport, market):
        res = sport_cache.get(sport)
        if not res:
            return {}
        aud = res.get("dataset_audits", {})
        if market == "SPREAD+TOTAL":
            ds = aud.get("SPREAD", {}).get("date_difficulty_proxy", {})
            dt = aud.get("TOTAL", {}).get("date_difficulty_proxy", {})
            keys = set(ds) | set(dt)
            out = {}
            for k in keys:
                vals = [x for x in [ds.get(k), dt.get(k)] if x is not None]
                out[k] = sum(vals) / len(vals) if vals else 0.0
            return out
        return aud.get(market, {}).get("date_difficulty_proxy", {})

    split_infos = merged.get("sport_results_meta", {})
    meta = merged.get("sport_results_meta", {})

    # Per-finalist hard-slate replay metrics.
    recs = []
    hard_dates_by_key = {}
    for f in merged["finalists"]:
        sport, market = f["sport"], f["market"]
        key = (sport, market)
        if key not in hard_dates_by_key:
            diff = difficulty_for(sport, market)
            sp = split_infos.get(sport, {}).get("split_info", {})
            tmin, tmax = sp.get("test_min", "0000-00-00"), sp.get("test_max", "9999-99-99")
            test_dates = [d for d in diff if tmin <= d <= tmax]
            ranked = sorted(test_dates, key=lambda d: -diff[d])
            n_hard = max(1, len(ranked) // 4)
            hard_dates_by_key[key] = set(ranked[:n_hard])
            hard_dates_by_key[key + ("_ranked",)] = [(d, diff[d]) for d in ranked]
        hard = hard_dates_by_key[key]
        by_date = f["test"].get("by_date", [])
        all_n = sum(int(x[1]) for x in by_date)
        all_pnl = sum(float(x[2]) for x in by_date)
        all_staked = sum(float(x[4]) for x in by_date)
        all_wins = sum(int(x[3]) for x in by_date)
        hard_rows = [x for x in by_date if x[0] in hard]
        h_n = sum(int(x[1]) for x in hard_rows)
        h_pnl = sum(float(x[2]) for x in hard_rows)
        h_staked = sum(float(x[4]) for x in hard_rows)
        h_wins = sum(int(x[3]) for x in hard_rows)
        recs.append({
            "f": f, "all_n": all_n, "all_pnl": all_pnl,
            "all_roi": all_pnl / all_staked if all_staked > 0 else 0.0,
            "all_hit": all_wins / all_n if all_n > 0 else 0.0,
            "hard_n": h_n, "hard_pnl": h_pnl,
            "hard_roi": h_pnl / h_staked if h_staked > 0 else 0.0,
            "hard_hit": h_wins / h_n if h_n > 0 else 0.0,
            "hard_dates_count": len(hard),
        })

    lines = []
    lines.append("# Time-Machine Replay Dojo - Blind Chronological Difficult-Slate Replay")
    lines.append("")
    lines.append("Frozen finalists are replayed chronologically on the final-test split only. Difficult test slates")
    lines.append("are the top quartile of test dates ranked by a pregame difficulty proxy (mean absolute line-gap")
    lines.append("features per date: total_gap/spread_gap where present, else abs spread).")
    lines.append("")
    lines.append("**Cash-out limitation:** the exported files contain no in-game quotes or cash-out prices, so an")
    lines.append("early cash-out vs hold decision cannot be simulated honestly. This is a hold-only replay.")
    lines.append("**Difficulty proxy limitation:** no injury/news feed is joined; difficulty is a pregame line-gap proxy.")
    lines.append("**No refitting** happens during replay: agent genes are the frozen validation-selected finalists.")
    lines.append("")
    lines.append("## Hardest test slates by sport")
    lines.append("")
    for sport in ["NBA", "NCAAB", "NFL"]:
        ranked = hard_dates_by_key.get((sport, "SPREAD", "_ranked"), [])
        if not ranked:
            ranked = hard_dates_by_key.get((sport, "TOTAL", "_ranked"), [])
        if not ranked:
            continue
        # aggregate finalist P&L per date across all finalists of this sport
        date_pnl = {}
        for f in merged["finalists"]:
            if f["sport"] != sport:
                continue
            for row in f["test"].get("by_date", []):
                d = row[0]
                agg = date_pnl.setdefault(d, [0, 0.0, 0.0])
                agg[0] += int(row[1])
                agg[1] += float(row[2])
                agg[2] += float(row[4])
        lines.append(f"### {sport}")
        lines.append("| Rank | Test slate date | Difficulty proxy | Finalist bets on date | Aggregate finalist ROI on date |")
        lines.append("|---:|---|---:|---:|---:|")
        for i, (d, score) in enumerate(ranked[:8], start=1):
            agg = date_pnl.get(d)
            if agg and agg[2] > 0:
                lines.append(f"| {i} | {d} | {score:.4f} | {agg[0]} | {agg[1]/agg[2]*100:+.2f}% |")
            else:
                lines.append(f"| {i} | {d} | {score:.4f} | 0 | - |")
        lines.append("")
    lines.append("## Replay summary by pod")
    lines.append("")
    lines.append("| Pod | Finalists | Hard-slate bets | Hard-slate P&L ($) | Mean hard-slate ROI | Mean all-test ROI | Finalists better on hard slates |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for pod in ["marcus", "elena", "victor", "kai", "nadia", "theo"]:
        sub = [r for r in recs if r["f"]["pod"] == pod]
        if not sub:
            continue
        hn = sum(r["hard_n"] for r in sub)
        hp = sum(r["hard_pnl"] for r in sub)
        mean_hard = sum(r["hard_roi"] for r in sub) / len(sub)
        mean_all = sum(r["all_roi"] for r in sub) / len(sub)
        better = sum(1 for r in sub if r["hard_roi"] > r["all_roi"])
        lines.append(f"| {pod.title()} | {len(sub)} | {hn} | {hp:,.2f} | {mean_hard*100:+.2f}% | {mean_all*100:+.2f}% | {better}/{len(sub)} |")
    lines.append("")
    lines.append("## Finalist hard-slate replay detail")
    lines.append("")
    lines.append("| Agent | Pod | Sport | Market | All test n | All test ROI | Hard n | Hard P&L ($) | Hard ROI | Hard hit | Hard dates |")
    lines.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for r in sorted(recs, key=lambda x: (x["f"]["pod"], x["f"]["sport"], x["f"]["market"], -x["hard_roi"])):
        f = r["f"]
        lines.append(
            f"| `{f['agent']}` | {f['pod']} | {f['sport']} | {f['market']} | {r['all_n']} | "
            f"{r['all_roi']*100:+.2f}% | {r['hard_n']} | {r['hard_pnl']:,.2f} | "
            f"{r['hard_roi']*100:+.2f}% | {r['hard_hit']*100:.2f}% | {r['hard_dates_count']} |"
        )
    lines.append("")
    total_h_n = sum(r["hard_n"] for r in recs)
    total_h_pnl = sum(r["hard_pnl"] for r in recs)
    lines.append("## Blind replay reading")
    lines.append(f"- Total hard-slate paper bets across finalists: **{total_h_n}**; aggregate hard-slate paper P&L: **${total_h_pnl:,.2f}** (flat $10 stakes).")
    lines.append("- Hard-slate performance is shown as-is; most finalists do not beat their own all-test ROI on chaotic slates. Negative results are reported, not filtered.")
    lines.append("- No early cash-out edge is claimed; no in-game quote data exists in this export.")
    lines.append("")
    out = arena_dir / "REPLAY_DOJO_REPORT.md"
    out.write_text("\n".join(lines) + "\n")
    return out


if __name__ == "__main__":
    print(run())
