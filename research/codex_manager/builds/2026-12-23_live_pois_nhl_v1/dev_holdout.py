"""Chronological 85/15 dev-only holdout check for live_pois_nhl_v1.

Fits parameters ONLY on earlier ~85% dev-train games, evaluates on final ~15% holdout games
across ML (home/away), SPREAD (line=2 home/away -> -1.5), and TOTAL (line=5,6,7 over/under).
Never touches Kalshi prices/asks and never grades live_p legs.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import build_fit as bf
import model as m

HERE = Path(__file__).resolve().parent
RES_DIR = HERE / "results"


def _clip(p: float) -> float:
    return min(0.999, max(0.001, p))


def _metrics(rows: list[tuple[float, int]], base_rate: float) -> dict:
    n = len(rows)
    if n == 0:
        return {"n": 0}
    brier = sum((p - y) ** 2 for p, y in rows) / n
    base_brier = sum((base_rate - y) ** 2 for _, y in rows) / n
    ll = -sum(y * math.log(_clip(p)) + (1 - y) * math.log(1 - _clip(p)) for p, y in rows) / n
    bc = _clip(base_rate)
    base_ll = -sum(y * math.log(bc) + (1 - y) * math.log(1 - bc) for _, y in rows) / n
    mean_p = sum(p for p, _ in rows) / n
    mean_y = sum(y for _, y in rows) / n
    return {
        "n": n,
        "mean_p": round(mean_p, 5),
        "hit_rate": round(mean_y, 5),
        "mean_p_minus_y": round(mean_p - mean_y, 5),
        "brier": round(brier, 5),
        "baseline_brier": round(base_brier, 5),
        "log_loss": round(ll, 5),
        "baseline_log_loss": round(base_ll, 5),
    }


def _bins(rows: list[tuple[float, int]]) -> list[dict]:
    edges = [0.0, 0.2, 0.4, 0.6, 0.8, 1.01]
    out = []
    for a, b in zip(edges[:-1], edges[1:]):
        sub = [(p, y) for p, y in rows if a <= p < b]
        if sub:
            mp = sum(p for p, _ in sub) / len(sub)
            my = sum(y for _, y in sub) / len(sub)
            out.append({"bin": f"[{a:.1f},{min(b,1.0):.1f})", "n": len(sub),
                        "mean_p": round(mp, 4), "hit_rate": round(my, 4), "diff": round(mp - my, 4)})
    return out


def main() -> None:
    RES_DIR.mkdir(parents=True, exist_ok=True)
    games, stats = bf.load_games()
    clock_dir = bf.detect_clock_direction(games)
    split_idx = int(len(games) * 0.85)
    train_games = games[:split_idx]
    hold_games = games[split_idx:]
    tp = bf.fit_params(train_games, clock_dir)

    # Temporarily swap module globals to dev-train fit ONLY
    orig = (m.LAMBDA_HOME, m.LAMBDA_AWAY, m.P_HOME_OT_SO)
    m.LAMBDA_HOME, m.LAMBDA_AWAY, m.P_HOME_OT_SO = tp["lambda_home"], tp["lambda_away"], tp["p_home_ot_so"]
    try:
        # Train base rates
        tr_ml_h = sum(1 for g in train_games if g["final_h"] > g["final_a"]) / len(train_games)
        tr_sp_h2 = sum(1 for g in train_games if (g["final_h"] - g["final_a"]) >= 2) / len(train_games)
        tr_sp_a2 = sum(1 for g in train_games if (g["final_a"] - g["final_h"]) >= 2) / len(train_games)
        tr_tot = {k: sum(1 for g in train_games if (g["final_h"] + g["final_a"]) >= k) / len(train_games) for k in (5, 6, 7)}

        by_mkt: dict[str, list[tuple[float, int]]] = {"ML_home": [], "SPREAD_home_2": [], "SPREAD_away_2": [], "TOTAL_5": [], "TOTAL_6": [], "TOTAL_7": []}
        by_per: dict[str, list[tuple[float, int]]] = {"P1": [], "P2": [], "P3": [], "P3_last5m": []}
        all_rows: list[tuple[float, int]] = []

        for g in hold_games:
            fh, fa = g["final_h"], g["final_a"]
            y_ml_h = 1 if fh > fa else 0
            y_sp_h2 = 1 if (fh - fa) >= 2 else 0
            y_sp_a2 = 1 if (fa - fh) >= 2 else 0
            tot = fh + fa
            # Evaluate every 3 minutes in regulation (20 snapshots per game) for crisp speed + full coverage
            for sn in bf.build_reg_snapshots(g, clock_dir):
                if int(sn["t_rem"]) % 180 != 0 and int(sn["t_rem"]) > 300:
                    continue
                st = {"period": sn["period"], "clock_sec": sn["clock_sec"], "home_score": sn["s_h"], "away_score": sn["s_a"]}
                per_key = f"P{sn['period']}"
                items = [
                    ("ML_home", m.live_p(st, "ML", None, "home"), y_ml_h),
                    ("SPREAD_home_2", m.live_p(st, "SPREAD", 2, "home"), y_sp_h2),
                    ("SPREAD_away_2", m.live_p(st, "SPREAD", 2, "away"), y_sp_a2),
                    ("TOTAL_5", m.live_p(st, "TOTAL", 5, "over"), 1 if tot >= 5 else 0),
                    ("TOTAL_6", m.live_p(st, "TOTAL", 6, "over"), 1 if tot >= 6 else 0),
                    ("TOTAL_7", m.live_p(st, "TOTAL", 7, "over"), 1 if tot >= 7 else 0),
                ]
                for key, p, y in items:
                    by_mkt[key].append((p, y))
                    by_per[per_key].append((p, y))
                    if sn["t_rem"] <= 300:
                        by_per["P3_last5m"].append((p, y))
                    all_rows.append((p, y))
    finally:
        m.LAMBDA_HOME, m.LAMBDA_AWAY, m.P_HOME_OT_SO = orig

    out = {
        "note": "DEV-ONLY chronological holdout (never promotion evidence; zero Kalshi prices read).",
        "filter_stats": stats,
        "clock_dir": clock_dir,
        "dev_train_games": len(train_games),
        "dev_train_range": [train_games[0]["sb_day"], train_games[-1]["sb_day"]],
        "holdout_games": len(hold_games),
        "holdout_range": [hold_games[0]["sb_day"], hold_games[-1]["sb_day"]],
        "dev_train_params": {k: round(tp[k], 8) for k in ("lambda_home", "lambda_away", "p_home_ot_so", "implied_reg_mean_home", "implied_reg_mean_away")},
        "overall": _metrics(all_rows, sum(y for _, y in by_mkt["ML_home"]) / len(by_mkt["ML_home"])),
        "markets": {
            "ML_home": _metrics(by_mkt["ML_home"], tr_ml_h),
            "SPREAD_home_2": _metrics(by_mkt["SPREAD_home_2"], tr_sp_h2),
            "SPREAD_away_2": _metrics(by_mkt["SPREAD_away_2"], tr_sp_a2),
            "TOTAL_5": _metrics(by_mkt["TOTAL_5"], tr_tot[5]),
            "TOTAL_6": _metrics(by_mkt["TOTAL_6"], tr_tot[6]),
            "TOTAL_7": _metrics(by_mkt["TOTAL_7"], tr_tot[7]),
        },
        "by_period": {k: _metrics(v, 0.5) for k, v in by_per.items()},
        "calibration_bins_overall": _bins(all_rows),
        "calibration_bins_ML_home": _bins(by_mkt["ML_home"]),
    }
    (RES_DIR / "dev_holdout.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
