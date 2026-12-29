#!/usr/bin/env python3
"""Stream fixed historical games; do not access current season."""
import os
for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[var] = "1"
import hashlib
import json
from pathlib import Path
import subprocess
import numpy as np
import pandas as pd

D = Path(__file__).resolve().parent
rel = "research/codex_buckwild_2026-11-17/lanes/book_blindspots/round_132/PREREG_FOLLOWUP.md"
assert subprocess.check_output(["git", "show", "bcff60479:" + rel]) == (D / "PREREG_FOLLOWUP.md").read_bytes()
sample = json.loads((D / "sample.json").read_text())
cols = ["gameId", "period", "actionNumber", "actionType", "subType", "personId", "teamTricode", "clock"]
base = Path("research/codex_buckwild_2026-11-17/lanes/nba_sims/round_50")
results, selected, source_hashes = [], [], {}
for yr, season in [(2024, "2024-25"), (2025, "2025-26")]:
    ids = [int(gid) for s, gid in sample if s == season]
    source = Path(f"research/quirky_edges/raw/pbp/cdnnba_{yr}.csv")
    h = hashlib.sha256()
    with source.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    source_hashes[str(source)] = h.hexdigest()
    chunks = []
    for chunk in pd.read_csv(source, usecols=cols, chunksize=100000, low_memory=False):
        sub = chunk[chunk.gameId.isin(ids)]
        if len(sub):
            chunks.append(sub)
    events = pd.concat(chunks, ignore_index=True) if chunks else pd.DataFrame(columns=cols)
    selected.append(events)
    boxes = pd.read_parquet(base / ("game_logs_" + season + ".parquet"),
                            columns=["game_id", "player_id", "team", "season", "minutes"])
    assert boxes.season.eq(season).all()
    boxes["gid"] = pd.to_numeric(boxes.game_id, errors="raise").astype(int)
    boxes = boxes[boxes.gid.isin(ids)].copy()
    boxes["pid"] = pd.to_numeric(boxes.player_id, errors="raise").astype(int)
    for gid in ids:
        g = events[events.gameId == gid]
        actions = g.actionType.fillna("").str.lower()
        subs = g.subType.fillna("").str.lower()
        entries = g[actions.eq("substitution") & subs.eq("in")].copy()
        entries["pid"] = pd.to_numeric(entries.personId, errors="coerce")
        entries = entries[entries.pid.notna() & entries.pid.gt(0)].copy()
        reason = None
        if not set([1, 2, 3, 4]).issubset(set(g.period.dropna().astype(int))):
            reason = "missing_period"
        elif g.duplicated(["period", "actionNumber"]).any():
            reason = "duplicate_action"
        elif entries.empty:
            reason = "no_substitution_in"
        b = boxes[boxes.gid.eq(gid)]
        if b.pid.duplicated().any():
            reason = "duplicate_box_player"
        row = {"season": season, "gid": f"{gid:010d}", "events": len(g),
               "valid": reason is None, "reason": reason}
        if reason is None:
            entries = entries.drop_duplicates("pid")
            b = b.set_index("pid")
            row.update(entries=len(entries), absent=0, zero=0, nonfinite=0,
                       mismatch=0, team_mismatch=0)
            for e in entries.itertuples():
                pid = int(e.pid)
                if pid not in b.index:
                    row["absent"] += 1
                    row["mismatch"] += 1
                    continue
                m = float(b.loc[pid, "minutes"])
                if not np.isfinite(m):
                    row["nonfinite"] += 1
                    row["mismatch"] += 1
                elif m <= 0:
                    row["zero"] += 1
                    row["mismatch"] += 1
                team = str(b.loc[pid, "team"])
                if pd.notna(e.teamTricode) and team not in (e.teamTricode, "SAN" if e.teamTricode == "SAS" else e.teamTricode):
                    row["team_mismatch"] += 1
        results.append(row)

events = pd.concat(selected, ignore_index=True)
events.to_csv(D / "selected_pbp.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
good = [g for g in results if g["valid"]]
season_counts = {s: sum(g["season"] == s for g in good) for s in ["2024-25", "2025-26"]}
n = sum(g["entries"] for g in good)
out = {"source_sha256": source_hashes, "games": results, "season_valid_games": season_counts,
       "matched_pairs": n, "status": "SCORED" if min(season_counts.values()) >= 10 and n >= 100 else "UNTESTABLE"}
if out["status"] == "SCORED":
    rows = np.array([[g["mismatch"], g["entries"]] for g in good])
    rng = np.random.default_rng(132710)
    ix = rng.integers(0, len(rows), size=(10000, len(rows)))
    samples = rows[ix].sum(axis=1)
    out["mismatch"] = int(rows[:, 0].sum())
    out["fraction"] = float(rows[:, 0].sum() / rows[:, 1].sum())
    out["ci95"] = np.quantile(samples[:, 0] / samples[:, 1], [.025, .975]).tolist()
(D / "followup_results.json").write_text(json.dumps(out, indent=2, allow_nan=False) + "\n")
print(json.dumps({k: v for k,v in out.items() if k != "games"}, indent=2))
