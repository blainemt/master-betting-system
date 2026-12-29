#!/usr/bin/env python3
"""Round 497: first sealed look at the round 450 frozen CBB M_all pre-tip capture.

Read-only on all inputs. Writes only this round's result JSON and registers the
two planned primary looks in the shared look ledger.
"""
import hashlib
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path("/workspace/master-betting")
R450 = ROOT / "research/model_continuous/round_450"
OUT = ROOT / "research/model_continuous/round_497"
SAMPLE_ID = "cbb_round450_sealed_look_dec03_2026"
SEED = 497
DRAWS = 2000


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def logloss(p, y):
    p = min(0.999, max(0.001, p))
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def boot_ci(vals_by_game, games, stat, seed=SEED, draws=DRAWS):
    rng = random.Random(seed)
    n = len(games)
    out = []
    for _ in range(draws):
        samp = [games[rng.randrange(n)] for _ in range(n)]
        pooled = []
        for g in samp:
            pooled.extend(vals_by_game[g])
        out.append(stat(pooled))
    out.sort()
    lo = out[int(0.025 * (draws - 1))]
    hi = out[int(0.975 * (draws - 1))]
    return lo, hi


def main():
    f = json.loads((R450 / "bootstrap_forecasts.json").read_text())
    q = json.loads((R450 / "bootstrap_quotes.json").read_text())
    rows = q["paired"]
    assert f["run"] == q["run"] == "20261203T150929780588Z"
    assert len(rows) == 44 and len({r["ticker"] for r in rows}) == 44
    assert len({r["game_id"] for r in rows}) == 22
    assert all(r["side"] == "yes" and 0 < r["bid"] < r["ask"] < 1 for r in rows)

    # Outcomes: static cached settled markets.
    settled = json.loads((ROOT / "research/freebuff_runs/ess001_cache/markets/KXNCAAMBGAME_settled.json").read_text())
    by_ticker = {x.get("ticker"): x for x in settled if isinstance(x, dict)}
    # Cross-check sources.
    ft = {}
    for line in (ROOT / "research/forward_tracker/results.jsonl").open():
        if not line.strip():
            continue
        d = json.loads(line)
        if d.get("ticker") in {r["ticker"] for r in rows}:
            ft[d["ticker"]] = d
    chalk = {}
    for line in (ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl").open():
        if not line.strip():
            continue
        d = json.loads(line)
        if d.get("ticker") in {r["ticker"] for r in rows}:
            chalk[d["ticker"]] = d

    out_rows = []
    conflicts = []
    for r in rows:
        t = r["ticker"]
        if t not in by_ticker:
            raise SystemExit(f"missing settlement for {t}")
        s = by_ticker[t]
        if s.get("status") != "finalized" or s.get("result") not in ("yes", "no"):
            raise SystemExit(f"not finalized binary for {t}: {s.get('status')} {s.get('result')}")
        res = s["result"]
        if t in ft and ft[t].get("result") != res:
            conflicts.append((t, "forward_tracker", ft[t].get("result"), res))
        if t in chalk and chalk[t].get("result") != res:
            conflicts.append((t, "chalk_capture", chalk[t].get("result"), res))
        y = 1 if res == "yes" else 0
        p = float(r["model_p"])
        a = float(r["ask"])
        out_rows.append({
            **r,
            "y": y,
            "result": res,
            "settlement_source": "ess001_cache KXNCAAMBGAME_settled.json",
            "brier_model": (p - y) ** 2,
            "brier_ask": (a - y) ** 2,
            "brier_delta": (p - y) ** 2 - (a - y) ** 2,
            "logloss_model": logloss(p, y),
            "logloss_ask": logloss(a, y),
            "logloss_delta": logloss(p, y) - logloss(a, y),
        })
    if conflicts:
        raise SystemExit(f"settlement conflicts: {conflicts}")

    n = len(out_rows)
    games = sorted({r["game_id"] for r in out_rows})
    hits = sum(r["y"] for r in out_rows)
    mean_p = sum(r["model_p"] for r in out_rows) / n
    mean_a = sum(r["ask"] for r in out_rows) / n
    mean_width = sum(r["ask"] - r["bid"] for r in out_rows) / n
    bm = sum(r["brier_model"] for r in out_rows) / n
    ba = sum(r["brier_ask"] for r in out_rows) / n
    lm = sum(r["logloss_model"] for r in out_rows) / n
    la = sum(r["logloss_ask"] for r in out_rows) / n
    bd = bm - ba
    ld = lm - la

    by_game_b = {}
    by_game_l = {}
    for r in out_rows:
        by_game_b.setdefault(r["game_id"], []).append(r["brier_delta"])
        by_game_l.setdefault(r["game_id"], []).append(r["logloss_delta"])
    bci = boot_ci(by_game_b, games, lambda v: sum(v) / len(v))
    lci = boot_ci(by_game_l, games, lambda v: sum(v) / len(v))

    def floor_tab(threshold):
        g = [r for r in out_rows if r["model_p"] >= threshold]
        if not g:
            return {"floor": threshold, "n": 0}
        return {
            "floor": threshold,
            "n": len(g),
            "games": len({r["game_id"] for r in g}),
            "hits": sum(r["y"] for r in g),
            "hit_rate": sum(r["y"] for r in g) / len(g),
            "mean_model": sum(r["model_p"] for r in g) / len(g),
            "mean_ask": sum(r["ask"] for r in g) / len(g),
        }

    def band_lo(p):
        for lo, hi in [(0.0, 0.5), (0.5, 0.6), (0.6, 0.7), (0.7, 0.8), (0.8, 0.9), (0.9, 1.01)]:
            if lo <= p < hi:
                return f"{int(lo*100)}-{int(hi*100)}"
        return "other"

    bands = {}
    for r in out_rows:
        bands.setdefault(band_lo(r["model_p"]), []).append(r)
    band_tab = {}
    for k, g in bands.items():
        band_tab[k] = {
            "n": len(g), "hits": sum(r["y"] for r in g),
            "hit_rate": sum(r["y"] for r in g) / len(g),
            "mean_model": sum(r["model_p"] for r in g) / len(g),
            "mean_ask": sum(r["ask"] for r in g) / len(g),
        }

    # Preferred-side (model_p >= 0.5) descriptive, one row per game.
    fav = [r for r in out_rows if r["model_p"] >= 0.5]
    fav_tab = {
        "n": len(fav), "games": len({r["game_id"] for r in fav}),
        "hits": sum(r["y"] for r in fav),
        "hit_rate": sum(r["y"] for r in fav) / len(fav) if fav else None,
        "mean_model": sum(r["model_p"] for r in fav) / len(fav) if fav else None,
        "mean_ask": sum(r["ask"] for r in fav) / len(fav) if fav else None,
        "brier_delta": sum(r["brier_delta"] for r in fav) / len(fav) if fav else None,
        "logloss_delta": sum(r["logloss_delta"] for r in fav) / len(fav) if fav else None,
    }

    # Later-pass price agreement (capture integrity only; not additional looks).
    later = {}
    for pth in sorted((R450 / "data").glob("*_quotes.json")):
        if "20261203T150929780588Z" in pth.name:
            continue
        d = json.loads(pth.read_text())
        same = sum(
            1 for a, b in zip(sorted(d["paired"], key=lambda x: x["ticker"]),
                              sorted(rows, key=lambda x: x["ticker"]))
            if a["ask"] == b["ask"] and a["model_p"] == b["model_p"]
        )
        later[pth.name] = {"paired": len(d["paired"]), "identical_ask_model_to_bootstrap": same}

    result = {
        "sample_id": SAMPLE_ID,
        "round": "497",
        "capture_run": f["run"],
        "first_look_date_pt": "2026-12-17",
        "n_sides": n,
        "n_games": len(games),
        "games": len(games),
        "sources": {
            "bootstrap_forecasts_sha256": sha(R450 / "bootstrap_forecasts.json"),
            "bootstrap_quotes_sha256": sha(R450 / "bootstrap_quotes.json"),
            "frozen_model_sha256": sha(R450 / "frozen_model.json"),
            "settled_cache_sha256": sha(ROOT / "research/freebuff_runs/ess001_cache/markets/KXNCAAMBGAME_settled.json"),
        },
        "settlement_crosscheck": {
            "all_finalized": True,
            "forward_tracker_tickers_matched": len(ft),
            "chalk_capture_tickers_matched": len(chalk),
            "conflicts": conflicts,
        },
        "summary": {
            "n_sides": n, "n_games": len(games), "hits": hits,
            "hit_rate": hits / n, "mean_model_p": mean_p, "mean_ask": mean_a,
            "mean_ask_bid_width": mean_width,
            "hit_minus_model_pp": (hits / n - mean_p) * 100,
            "hit_minus_ask_pp": (hits / n - mean_a) * 100,
            "brier_model": bm, "brier_ask": ba,
            "brier_model_minus_ask": bd,
            "brier_ci95_game_cluster": list(bci),
            "logloss_model": lm, "logloss_ask": la,
            "logloss_model_minus_ask": ld,
            "logloss_ci95_game_cluster": list(lci),
            "bootstrap_draws": DRAWS, "bootstrap_seed": SEED,
            "bootstrap_unit": "game_id",
        },
        "floor_table_descriptive": [floor_tab(t) for t in (0.70, 0.75, 0.80, 0.85)],
        "band_table_descriptive": band_tab,
        "preferred_side_descriptive": fav_tab,
        "later_pass_integrity": later,
        "rows": sorted(out_rows, key=lambda r: (r["game_id"], r["team"])),
    }
    (OUT / "sealed_look_result.json").write_text(json.dumps(result, indent=2, default=str) + "\n")

    # Register the two planned primary looks (only if CI strictly contains estimate).
    sys.path.insert(0, str(ROOT / "research/model_continuous"))
    import look_ledger as L
    reg = []
    for variant, eff, ci in [
        ("model_minus_ask_brier", bd, list(bci)),
        ("model_minus_ask_logloss", ld, list(lci)),
    ]:
        row = L.register_look(SAMPLE_ID, "497", variant, eff, ci, n)
        reg.append(row)
    print(json.dumps({
        "results": result["summary"],
        "floors": result["floor_table_descriptive"],
        "bands": result["band_table_descriptive"],
        "fav": fav_tab,
        "settlement_crosscheck": result["settlement_crosscheck"],
        "registered": reg,
        "look_counts": L.look_count(SAMPLE_ID),
    }, indent=2))


if __name__ == "__main__":
    main()
