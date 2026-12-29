"""CLA-096 rolling-window test (Reddit 1rsftm6: a 10-20 game window beats season-to-date).

Input: CLA-033_scripts/pq_2025_26.jsonl (per-player per-quarter rebounds/assists/points from 2025-26 play-by-play).
Rebounds and assists match the box on 99%+ of player-games; points only on 89.6% (see CLA-033), so points are
reported but should be read with that caveat. No minutes in this file: rows are games in which the player appears.
For every player-game with >= 30 earlier games that season, predict tonight's count from strictly earlier games:
L5, L10, L20, season-to-date, EWMA(half-life 10 games). Report MAE/RMSE, and Brier/calibration of the empirical
frequency of clearing a floor rung (the as-of season 20th percentile) under each window.
"""
import json
import math
from collections import defaultdict

PATH = "research/claude_architect/reports/CLA-033_scripts/pq_2025_26.jsonl"


def mean(xs):
    return sum(xs) / len(xs) if xs else float("nan")


def main():
    pg = defaultdict(list)
    for l in open(PATH):
        r = json.loads(l)
        pg[r["id"]].append((r["d"], r["g"], sum(r["reb"]), sum(r["ast"]), sum(r["pts"])))
    out = {"players": len(pg)}
    for si, stat in ((2, "reb"), (3, "ast"), (4, "pts")):
        err = defaultdict(list)
        br = defaultdict(list)
        cal = defaultdict(lambda: [0.0, 0.0, 0])
        n = 0
        for pid, games in pg.items():
            games.sort()
            vals = [g[si] for g in games]
            for i in range(30, len(vals)):
                h = vals[:i]
                if mean(h) < (3.0 if stat != "pts" else 8.0):
                    continue
                y = vals[i]
                n += 1
                w = 0.5 ** (1 / 10.0)
                num = den = 0.0
                for j, v in enumerate(reversed(h)):
                    num += (w ** j) * v
                    den += w ** j
                preds = {"L5": mean(h[-5:]), "L10": mean(h[-10:]), "L20": mean(h[-20:]), "season": mean(h), "ewma10": num / den, "blend_L20_season": 0.5 * mean(h[-20:]) + 0.5 * mean(h)}
                for k, p in preds.items():
                    err[k].append(y - p)
                # floor rung: as-of season 20th percentile (integer), need rung >= 1
                rung = sorted(h)[len(h) // 5]
                if rung >= 1:
                    hit = 1.0 if y >= rung else 0.0
                    for k, win in (("L10", h[-10:]), ("L20", h[-20:]), ("season", h)):
                        p = (sum(1 for v in win if v >= rung) + 1.0) / (len(win) + 2.0)
                        br[k].append((p - hit) ** 2)
                        c = cal[k]
                        c[0] += p
                        c[1] += hit
                        c[2] += 1
        out[stat] = {
            "n_player_games": n,
            "mae": {k: round(mean([abs(e) for e in v]), 4) for k, v in err.items()},
            "rmse": {k: round(math.sqrt(mean([e * e for e in v])), 4) for k, v in err.items()},
            "bias": {k: round(mean(v), 4) for k, v in err.items()},
            "floor_rung_brier": {k: round(mean(v), 5) for k, v in br.items()},
            "floor_rung_pred_vs_hit_pct": {k: [round(100 * c[0] / c[2], 2), round(100 * c[1] / c[2], 2), c[2]] for k, c in cal.items()},
        }
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
