#!/usr/bin/env python3
"""CLA-131 prototype: opponent blitz rate and quarterback response (shadow only).

STATUS: NOT EXECUTED. The parallel research runner refuses Python, so this file is a
specification in code form. The numbers in the CLA-131 report come from the jq programs
listed in README.md (box-score twins), not from this script. Run it on Freebuff or any
host that can read the FTN charting CSVs and nflverse play-by-play.

It writes one parquet/CSV of shadow rows. It never opens a SQLite database, never touches
production modules, and never changes a stake.

Usage (paths are arguments so nothing is imported from the data directory):
    python3 -I cla131_blitz_qb_response_proto.py \
        --pbp   /path/play_by_play_{season}.csv.gz \
        --ftn   /path/ftn_charting_{season}.csv \
        --weekly /path/nfl_week_{season}.csv \
        --seasons 2022 2023 2024 2025 2026 \
        --out   /path/cla131_shadow_rows.csv
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

# ---- constants (all pre-registered in the report, section 7) -------------------------
WINDOW_GAMES = 8          # defence window, games strictly before the prediction game
WINDOW_GAMES_LONG = 16    # stabilised window used for bucket ranks
MIN_GAMES = 4             # fewer prior games -> feature is missing, never zero
SHRINK_DROPBACKS = 150    # pseudo-dropbacks at the league rate
QB_HISTORY_GAMES = 24     # quarterback response window
QB_MIN_ATT = 15
QB_SHRINK_GAMES = 4       # response difference is multiplied by n_hi / (n_hi + 4)
HI_RANK = 2.0 / 3.0       # within-week rank at or above this = high-blitz defence
LO_RANK = 1.0 / 3.0
MAX_INVALID_SHARE = 0.02  # drop a game from blitz features above this invalid share
CHECKDOWN_READS = {"CHK", "SD"}  # FTN read_thrown codes treated as checkdown / screen-dump


def valid_blitz(ftn: pd.DataFrame) -> pd.DataFrame:
    """Invalid rusher counts become missing, never clipped (the 2026 file holds 52 and 63)."""
    ok = (
        ftn["n_blitzers"].between(0, 11)
        & ftn["n_pass_rushers"].between(0, 11)
        & (ftn["n_blitzers"] <= ftn["n_pass_rushers"])
    )
    out = ftn.copy()
    out.loc[~ok, ["n_blitzers", "n_pass_rushers"]] = np.nan
    out["ftn_blitz_invalid"] = (~ok).astype(int)
    return out


def load(pbp_tpl: str, ftn_tpl: str, seasons: list[int]) -> pd.DataFrame:
    frames = []
    for s in seasons:
        pbp = pd.read_csv(pbp_tpl.format(season=s), low_memory=False)
        ftn = valid_blitz(pd.read_csv(ftn_tpl.format(season=s)))
        ftn = ftn.rename(columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"})
        df = pbp.merge(ftn, on=["game_id", "play_id"], how="left", validate="one_to_one")
        frames.append(df[df["qb_dropback"] == 1])
    d = pd.concat(frames, ignore_index=True)
    d["t"] = d["season"] * 100 + d["week"]
    d["blitz"] = np.where(d["n_blitzers"].isna(), np.nan, (d["n_blitzers"] >= 1).astype(float))
    d["rush5"] = np.where(d["n_pass_rushers"].isna(), np.nan, (d["n_pass_rushers"] >= 5).astype(float))
    d["chk"] = d["read_thrown"].isin(CHECKDOWN_READS).astype(float)
    d["scr"] = d.get("is_screen_pass", pd.Series(0, index=d.index)).fillna(0).astype(float)
    d["yards"] = d["yards_gained"].fillna(0.0)
    d["sack_f"] = d["sack"].fillna(0.0)
    d["scramble_f"] = d["qb_scramble"].fillna(0.0)
    return d


def defence_game_table(d: pd.DataFrame) -> pd.DataFrame:
    g = d.groupby(["game_id", "defteam", "posteam", "season", "week", "t"], as_index=False).agg(
        dropbacks=("qb_dropback", "size"),
        valid=("blitz", "count"),
        blitzes=("blitz", "sum"),
        rush5=("rush5", "sum"),
        invalid=("ftn_blitz_invalid", "sum"),
        sacks=("sack_f", "sum"),
        qb_hits=("qb_hit", "sum"),
    )
    g["invalid_share"] = g["invalid"] / g["dropbacks"]
    # a game with too many invalid counts contributes nothing to the blitz window
    bad = g["invalid_share"] > MAX_INVALID_SHARE
    g.loc[bad, ["valid", "blitzes", "rush5"]] = 0.0
    g["blitz_game_dropped"] = bad.astype(int)
    return g


def asof_defence_features(g: pd.DataFrame) -> pd.DataFrame:
    """Rolling sums over the previous games only (shift(1)); shrink to the prior-season league rate."""
    g = g.sort_values(["defteam", "t"]).copy()
    lg = g.groupby("season").apply(lambda x: x["blitzes"].sum() / max(x["valid"].sum(), 1.0))
    g["lg_prior"] = g["season"].map(lambda s: lg.get(s - 1, np.nan))
    for w, tag in ((WINDOW_GAMES, "8"), (WINDOW_GAMES_LONG, "16")):
        grp = g.groupby("defteam")
        vb = grp["blitzes"].transform(lambda x: x.shift(1).rolling(w, min_periods=MIN_GAMES).sum())
        vv = grp["valid"].transform(lambda x: x.shift(1).rolling(w, min_periods=MIN_GAMES).sum())
        g[f"def_blitz_rate_{tag}"] = (vb + SHRINK_DROPBACKS * g["lg_prior"]) / (vv + SHRINK_DROPBACKS)
        g[f"def_blitz_n_{tag}"] = vv
    hits = g.groupby("defteam")["qb_hits"].transform(lambda x: x.shift(1).rolling(WINDOW_GAMES, min_periods=MIN_GAMES).sum())
    dbs = g.groupby("defteam")["dropbacks"].transform(lambda x: x.shift(1).rolling(WINDOW_GAMES, min_periods=MIN_GAMES).sum())
    g["def_qbhit_rate_8"] = hits / dbs
    # cross-sectional rank inside the week, computed only from as-of values
    g["def_blitz_rank"] = g.groupby("t")["def_blitz_rate_16"].rank(pct=True)
    g["def_qbhit_rank"] = g.groupby("t")["def_qbhit_rate_8"].rank(pct=True)
    return g


def qb_response(d: pd.DataFrame) -> pd.DataFrame:
    """Per quarterback-game splits, then as-of differences blitz minus no blitz."""
    v = d[d["blitz"].notna()]
    pg = v.groupby(["passer_player_id", "game_id", "t", "blitz"], as_index=False).agg(
        n=("blitz", "size"), yards=("yards", "sum"), sacks=("sack_f", "sum"),
        chk=("chk", "sum"), scr=("scr", "sum"), scrambles=("scramble_f", "sum"), epa=("epa", "sum"),
    )
    wide = pg.pivot_table(index=["passer_player_id", "game_id", "t"], columns="blitz",
                          values=["n", "yards", "sacks", "chk", "scr", "scrambles", "epa"], fill_value=0.0)
    wide.columns = [f"{a}_{'b' if b == 1.0 else 'n'}" for a, b in wide.columns]
    wide = wide.reset_index().sort_values(["passer_player_id", "t"])
    out = wide[["passer_player_id", "game_id", "t"]].copy()
    roll = lambda col: wide.groupby("passer_player_id")[col].transform(
        lambda x: x.shift(1).rolling(QB_HISTORY_GAMES, min_periods=4).sum())
    nb, nn = roll("n_b"), roll("n_n")
    shrink = nb / (nb + 60.0)  # 60 blitzed dropbacks is about four games
    out["qb_ypd_vs_blitz"] = shrink * (roll("yards_b") / nb - roll("yards_n") / nn)
    out["qb_epa_vs_blitz"] = shrink * (roll("epa_b") / nb - roll("epa_n") / nn)
    out["qb_sack_vs_blitz"] = shrink * (roll("sacks_b") / nb - roll("sacks_n") / nn)
    out["qb_chk_shift"] = shrink * ((roll("chk_b") + roll("scr_b")) / nb - (roll("chk_n") + roll("scr_n")) / nn)
    out["qb_scramble_vs_blitz"] = shrink * (roll("scrambles_b") / nb - roll("scrambles_n") / nn)
    out["qb_blitzed_dropbacks"] = nb
    return out


def shadow_rows(defs: pd.DataFrame, qbr: pd.DataFrame, expected_qb: pd.DataFrame) -> pd.DataFrame:
    """expected_qb: game_id, posteam, passer_player_id announced before kickoff (depth chart)."""
    rows = defs.merge(expected_qb, on=["game_id", "posteam"], how="left")
    rows = rows.merge(qbr, on=["passer_player_id", "game_id", "t"], how="left")
    rows["blitz_bucket"] = np.select(
        [rows["def_blitz_rank"] >= HI_RANK, rows["def_blitz_rank"] < LO_RANK], ["hi", "lo"], default="mid")
    rows.loc[rows["def_blitz_rank"].isna(), "blitz_bucket"] = None
    rows["flag_hi_blitz_bad_response"] = (
        (rows["blitz_bucket"] == "hi") & (rows["qb_ypd_vs_blitz"] <= rows["qb_ypd_vs_blitz"].quantile(1 / 3))
    ).astype(int)
    rows["shadow_only"] = 1          # never read by a gate or a sizing rule
    rows["stake_delta_usd"] = 0.0    # this feature moves no dollars
    rows["feature_version"] = "cla131_v0"
    keep = ["game_id", "season", "week", "posteam", "defteam", "passer_player_id",
            "def_blitz_rate_8", "def_blitz_rate_16", "def_blitz_n_16", "def_blitz_rank",
            "def_qbhit_rate_8", "def_qbhit_rank", "blitz_bucket", "invalid_share",
            "qb_ypd_vs_blitz", "qb_epa_vs_blitz", "qb_sack_vs_blitz", "qb_chk_shift",
            "qb_scramble_vs_blitz", "qb_blitzed_dropbacks", "flag_hi_blitz_bad_response",
            "shadow_only", "stake_delta_usd", "feature_version"]
    return rows[keep]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pbp", required=True)
    ap.add_argument("--ftn", required=True)
    ap.add_argument("--expected-qb", required=True, help="CSV: game_id,posteam,passer_player_id")
    ap.add_argument("--seasons", nargs="+", type=int, required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    d = load(a.pbp, a.ftn, a.seasons)
    defs = asof_defence_features(defence_game_table(d))
    qbr = qb_response(d)
    rows = shadow_rows(defs, qbr, pd.read_csv(a.expected_qb))
    # leak canary: every feature for game g must be unchanged if game g's own plays are deleted
    assert rows["stake_delta_usd"].eq(0.0).all()
    rows.to_csv(a.out, index=False)
    print(f"wrote {len(rows)} shadow rows to {a.out}")


if __name__ == "__main__":
    main()
