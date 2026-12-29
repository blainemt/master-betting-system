#!/usr/bin/env python3
"""Round 559: light, read-only extraction of the NBA closing-bookmaker-close
prop panel joined to strictly-prior opponent defensive-matchup factors
(position-group and archetype allowed-rate ratios, market-aligned) from
data/nba_factors/player_features.pkl.

Writes only research/model_continuous/round_559/nba_defense_matchup_panel.csv
and extract_meta.json. No model fit or outcome metric is computed locally (CoS-108).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
SRC = ROOT / "research/freebuff_runs/fs_nba_base.parquet"
PF = ROOT / "data/nba_factors/player_features.pkl"

STAT = {
    "player_points": "pts",
    "player_rebounds": "reb",
    "player_assists": "ast",
    "player_threes": "tpm",
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    cols = ["gid", "pid", "season", "market", "line", "nv_over", "actual", "over"]
    d = pd.read_parquet(SRC, columns=cols)
    d = d.dropna(subset=["line", "nv_over", "actual"])
    d = d[(d["nv_over"] > 0) & (d["nv_over"] < 1)].copy()
    assert int((d["actual"] == d["line"]).sum()) == 0
    assert ((d["actual"] > d["line"]).astype(int) == d["over"].astype(int)).all()
    assert int(d.duplicated(["gid", "pid", "market"]).sum()) == 0
    d["gid"] = d["gid"].astype(str)
    d["pid"] = d["pid"].astype(str)
    assert set(d["market"].unique()) <= set(STAT)

    pf = pd.read_pickle(PF)
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    fcols = [f"dvp_{grp}_{st}" for grp in ("posg", "arch")
             for st in ("pts", "reb", "ast", "tpm")]
    pfs = pf[["gid", "pid"] + fcols].drop_duplicates(["gid", "pid"])
    assert len(pfs) == pf[["gid", "pid"]].drop_duplicates().shape[0]
    m = d.merge(pfs, on=["gid", "pid"], how="left", validate="many_to_one")
    assert len(m) == len(d)

    cov = {c: float(m[c].notna().mean()) for c in fcols}
    assert min(cov.values()) == 1.0

    # market-aligned factors
    st = m["market"].map(STAT)
    m["dvp_posg_match"] = [m.at[i, f"dvp_posg_{s}"] for i, s in st.items()]
    m["dvp_arch_match"] = [m.at[i, f"dvp_arch_{s}"] for i, s in st.items()]
    fcols2 = ["dvp_posg_match", "dvp_arch_match"]
    assert m[fcols2].notna().all().all()

    out = pd.DataFrame({
        "gid": m["gid"],
        "pid": m["pid"],
        "season": m["season"].astype(str),
        "market": m["market"].astype(str),
        "line": m["line"].astype(float),
        "p_raw": m["nv_over"].astype(float),
        "y": m["over"].astype(int),
        "dvp_posg_match": m["dvp_posg_match"].astype(float),
        "dvp_arch_match": m["dvp_arch_match"].astype(float),
    })
    out.to_csv(ROUND / "nba_defense_matchup_panel.csv", index=False)

    meta = {
        "src": str(SRC),
        "sha256_src": sha256(SRC),
        "pf_src": str(PF),
        "sha256_pf": sha256(PF),
        "rows": int(len(out)),
        "games": int(out["gid"].nunique()),
        "seasons": {str(k): int(v) for k, v in out["season"].value_counts().sort_index().items()},
        "games_by_season": {str(k): int(v) for k, v in out.groupby("season")["gid"].nunique().items()},
        "markets": {str(k): int(v) for k, v in out["market"].value_counts().sort_index().items()},
        "join_coverage_raw_dvp": cov,
        "factors": {
            c: {k: float(out[c].agg(k)) for k in ("min", "median", "max", "std", "mean")}
            for c in fcols2
        },
        "factor_corr_with_y": {
            c: float(out[c].corr(out["y"])) for c in fcols2
        },
    }
    (ROUND / "extract_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
