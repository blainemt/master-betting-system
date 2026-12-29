#!/usr/bin/env python3
"""Round 565: tiny, read-only copy of the NBA closing no-vig main-line prop
panel columns (gid, pid, season, market, line, p_raw, y) from the round 564
extraction file into this round's folder, plus hash/count metadata.

No model fit, no bootstrap, no outcome metric is computed locally (CoS-108).
Writes only research/model_continuous/round_565/nba_panel.csv and extract_meta.json.
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT.parent / "round_564" / "nba_vacated_age_benchq_panel.csv"
COLS = ["gid", "pid", "season", "market", "line", "p_raw", "y"]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    seasons = {}
    markets = {}
    games = set()
    rows = 0
    test_rows = 0
    test_games = set()
    sc = 0
    ns = 0
    fold1 = 0
    fold2 = 0
    with open(SRC, newline="") as fi, open(ROOT / "nba_panel.csv", "w", newline="") as fo:
        r = csv.DictReader(fi)
        w = csv.DictWriter(fo, fieldnames=COLS)
        w.writeheader()
        seen = set()
        for row in r:
            out = {c: row[c] for c in COLS}
            w.writerow(out)
            rows += 1
            seasons[row["season"]] = seasons.get(row["season"], 0) + 1
            markets[row["market"]] = markets.get(row["market"], 0) + 1
            games.add(row["gid"])
            key = (row["gid"], row["pid"], row["market"])
            assert key not in seen, key
            seen.add(key)
            p = float(row["p_raw"])
            assert 0.0 < p < 1.0
            assert row["y"] in ("0", "1")
            if row["season"] == "2024-25":
                fold1 += 1
                test_rows += 1
                test_games.add(row["gid"])
                if row["market"] in ("player_points", "player_threes"):
                    sc += 1
                else:
                    ns += 1
            elif row["season"] == "2025-26":
                fold2 += 1
                test_rows += 1
                test_games.add(row["gid"])
                if row["market"] in ("player_points", "player_threes"):
                    sc += 1
                else:
                    ns += 1
    assert rows == 73943, rows
    assert len(games) == 1297, len(games)
    meta = {
        "src": str(SRC),
        "sha256_src_panel_csv": sha256(SRC),
        "sha256_src_parquet_disclosed": "c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07",
        "sha256_out_panel_csv": sha256(ROOT / "nba_panel.csv"),
        "rows": rows,
        "games": len(games),
        "seasons": dict(sorted(seasons.items())),
        "markets": dict(sorted(markets.items())),
        "test_rows": test_rows,
        "test_games": len(test_games),
        "test_scoring_rows": sc,
        "test_nonscoring_rows": ns,
        "fold1_rows": fold1,
        "fold2_rows": fold2,
        "folds": [
            {"fold": 1, "test": "2024-25", "train": ["2023-24"]},
            {"fold": 2, "test": "2025-26", "train": ["2023-24", "2024-25"]},
        ],
    }
    (ROOT / "extract_meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True))
    print(json.dumps(meta, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
