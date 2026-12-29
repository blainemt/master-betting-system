"""Chronological dev-holdout sanity check for live_gauss_nba_tt_v1 (DEV ONLY, never promotion).
Fits strictly on dev_train (~85% earliest games) and evaluates on holdout (~15% latest games).
No Kalshi prices/asks read.
"""
import json
import math
from pathlib import Path

import build_fit
import model

HERE = Path(__file__).resolve().parent
LINES = [100, 110, 115, 120, 130]  # representative NBA team total integer strikes (x > N - 0.5)


def ll(p, y):
    p = min(0.999, max(0.001, p))
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def agg(rows, base):
    n = len(rows)
    if not n:
        return None
    bm = sum((p - y) ** 2 for _, p, y in rows) / n
    bb = sum((base - y) ** 2 for _, _, y in rows) / n
    lm = sum(ll(p, y) for _, p, y in rows) / n
    lb = sum(ll(base, y) for _, _, y in rows) / n
    mp = sum(p for _, p, _ in rows) / n
    my = sum(y for _, _, y in rows) / n
    return {
        "n": n,
        "brier_model": round(bm, 5),
        "brier_base": round(bb, 5),
        "logloss_model": round(lm, 5),
        "logloss_base": round(lb, 5),
        "mean_p": round(mp, 4),
        "hit_rate": round(my, 4),
        "mean_p_minus_y": round(mp - my, 4),
    }


def main():
    games, dev_train, hold, devfit = build_fit.main()
    # Override module params temporarily with dev_train-only fit (ZERO leakage from holdout)
    orig = (model.R, model.H, model.A, model.RHO)
    model.R, model.H, model.A, model.RHO = devfit["r"], devfit["home_offset"], devfit["a"], devfit["rho"]
    try:
        out = {
            "note": "DEV ONLY chronological holdout using dev_train-only params; NO Kalshi prices; NOT promotion evidence.",
            "dev_train_games": len(dev_train),
            "holdout_games": len(hold),
            "dev_train_last_end_utc": dev_train[-1]["end"],
            "holdout_first_end_utc": hold[0]["end"],
            "holdout_last_end_utc": hold[-1]["end"],
            "holdout_ot_games": sum(g["nper"] > build_fit.REG_PERIODS for g in hold),
            "dev_train_fit": devfit,
            "by_line": {},
        }
        all_rows = []
        cal_bins = {i: [] for i in range(10)}
        for side_idx, side_name in ((0, "home"), (1, "away")):
            out[f"by_side_{side_name}"] = {}
            side_rows = []
            for ln in LINES:
                base = sum(g["final"][side_idx] > ln - 0.5 for g in dev_train) / len(dev_train)
                rows = []
                for g in hold:
                    y = 1.0 if g["final"][side_idx] > ln - 0.5 else 0.0
                    for s in g["snaps"]:
                        p = model.live_p(s, "TEAMTOTAL", ln, side_name)
                        tkey = s["t"] if s["seg"] == "reg" else -s["t"]
                        rows.append((tkey, p, y))
                        all_rows.append((tkey, p, y))
                        side_rows.append((tkey, p, y))
                        b = min(9, int(p * 10))
                        cal_bins[b].append((p, y))
                if ln not in out["by_line"]:
                    out["by_line"][ln] = {}
                out["by_line"][ln][side_name] = {
                    "all": agg(rows, base),
                    "reg_early_36_48m": agg([r for r in rows if 2160 < r[0] <= 2880], base),
                    "reg_mid_12_36m": agg([r for r in rows if 720 < r[0] <= 2160], base),
                    "reg_late_0_12m": agg([r for r in rows if 0 < r[0] <= 720], base),
                    "ot": agg([r for r in rows if r[0] < 0], base),
                }
            # Pooled across lines for this side (baseline = pooled mean on dev_train)
            base_side = sum(
                g["final"][side_idx] > ln - 0.5 for g in dev_train for ln in LINES
            ) / (len(dev_train) * len(LINES))
            out[f"by_side_{side_name}"] = {
                "all": agg(side_rows, base_side),
                "q1_36_48m": agg([r for r in side_rows if 2160 < r[0] <= 2880], base_side),
                "q2_24_36m": agg([r for r in side_rows if 1440 < r[0] <= 2160], base_side),
                "q3_12_24m": agg([r for r in side_rows if 720 < r[0] <= 1440], base_side),
                "q4_0_12m": agg([r for r in side_rows if 0 < r[0] <= 720], base_side),
                "q4_last_5m": agg([r for r in side_rows if 0 < r[0] <= 300], base_side),
                "ot": agg([r for r in side_rows if r[0] < 0], base_side),
            }
        base_all = sum(
            g["final"][si] > ln - 0.5 for g in dev_train for si in (0, 1) for ln in LINES
        ) / (len(dev_train) * 2 * len(LINES))
        out["pooled_all_lines_both_sides"] = {
            "all": agg(all_rows, base_all),
            "q1": agg([r for r in all_rows if 2160 < r[0] <= 2880], base_all),
            "q2": agg([r for r in all_rows if 1440 < r[0] <= 2160], base_all),
            "q3": agg([r for r in all_rows if 720 < r[0] <= 1440], base_all),
            "q4": agg([r for r in all_rows if 0 < r[0] <= 720], base_all),
            "q4_last_5m": agg([r for r in all_rows if 0 < r[0] <= 300], base_all),
            "ot": agg([r for r in all_rows if r[0] < 0], base_all),
        }
        out["calibration_bins"] = {
            f"{i*10}-{(i+1)*10}%": {
                "n": len(v),
                "mean_p": round(sum(p for p, _ in v) / len(v), 4),
                "hit_rate": round(sum(y for _, y in v) / len(v), 4),
                "gap_p_minus_y": round(sum(p - y for p, y in v) / len(v), 4),
            }
            for i, v in cal_bins.items()
            if v
        }
    finally:
        model.R, model.H, model.A, model.RHO = orig

    (HERE / "results/dev_holdout.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps({
        "pooled": out["pooled_all_lines_both_sides"],
        "by_side_home_all": out["by_side_home"]["all"],
        "by_side_away_all": out["by_side_away"]["all"],
        "calibration_bins": out["calibration_bins"],
    }, indent=2))


if __name__ == "__main__":
    main()
