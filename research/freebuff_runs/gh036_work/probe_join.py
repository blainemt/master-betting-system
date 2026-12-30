#!/usr/bin/env python3
"""Feasibility probe: join 9-book sharp_event_odds consensus to real Kalshi panel_entries."""
import re
import pandas as pd
import numpy as np

ROOT = "/workspace/master-betting"
SHARP = f"{ROOT}/research/freebuff_runs/fbq950_work/bundle/sharp_event_odds.parquet"
PANEL = f"{ROOT}/research/freebuff_runs/xres042_work/inputs/panel_entries.parquet"

MARKET_MAP = {
    "player_points": "KXNBAPTS",
    "player_rebounds": "KXNBAREB",
    "player_assists": "KXNBAAST",
    "player_threes": "KXNBA3PT",
    "player_shots_on_goal": "KXNHLPTS",
}

def norm_name(s):
    s = str(s).lower()
    s = re.sub(r"[^a-z ]", "", s)
    toks = [t for t in s.split() if t]
    if not toks:
        return ""
    return toks[0][0] + "".join(toks[1:])

def american_to_prob(a):
    a = np.asarray(a, dtype=float)
    dec = np.where(a > 0, 1.0 + a / 100.0, 1.0 - 100.0 / a)
    return 1.0 / dec

s = pd.read_parquet(SHARP, columns=["sport", "kind", "commence_time", "event_id", "bookmaker",
                                    "market", "outcome", "player", "point", "price"])
s = s[s["kind"].isin(["close", "open"]) & s["market"].isin(MARKET_MAP)].copy()
s["et_date"] = pd.to_datetime(s["commence_time"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
s = s[(s["et_date"] >= "2026-12-15") & (s["et_date"] <= "2026-12-26")]
s["series"] = s["market"].map(MARKET_MAP)
s["pkey"] = s["player"].map(norm_name)
s["p_raw"] = american_to_prob(s["price"])
print("sharp rows", len(s), "books", s["bookmaker"].nunique(), "dates", s["et_date"].nunique())

# two-sided de-vig per (et_date, series, pkey, point, kind, bookmaker)
s["side"] = np.where(s["outcome"].astype(str) == "Over", "yes", "no")
piv = s.pivot_table(index=["et_date", "series", "pkey", "point", "bookmaker", "kind"],
                    columns="side", values="p_raw", aggfunc="mean").reset_index()
piv = piv.dropna(subset=["yes", "no"])
piv["overround"] = piv["yes"] + piv["no"]
print("book 2-sided rows", len(piv), "overround median", round(float(piv["overround"].median()), 4))
piv["devig_yes"] = piv["yes"] / piv["overround"]
piv["devig_no"] = piv["no"] / piv["overround"]
piv["sharp_w"] = 1.0 / piv["overround"]

agg = piv.groupby(["et_date", "series", "pkey", "point", "kind"]).apply(
    lambda g: pd.Series({
        "n_books": len(g),
        "p_sharp_yes": np.average(g["devig_yes"], weights=g["sharp_w"]),
        "p_best_yes": g["devig_yes"].max(),
        "overround_med": g["overround"].median(),
        "disp_yes": g["devig_yes"].std(),
    }), include_groups=False).reset_index()
agg["p_sharp_no"] = 1.0 - agg["p_sharp_yes"]
print("agg rows", len(agg), "n_books median", agg["n_books"].median())

p = pd.read_parquet(PANEL, columns=["ticker", "side", "gid", "slate_et", "sport", "series",
                                    "line", "model_p", "ask", "bid", "mid", "spread", "hit", "horizon_min"])
p = p[p["series"].isin(MARKET_MAP.values()) & (p["slate_et"] >= "2026-12-15") & (p["slate_et"] <= "2026-12-26")].copy()
p["tnum"] = p["ticker"].str.rsplit("-", n=1).str[-1].astype(float)
p["kline"] = p["tnum"] - 0.5
pcode = p["ticker"].str.split("-").str[2]
name_tok = pcode.str[3:].str.replace(r"\d+$", "", regex=True).str.lower()
p["pkey"] = name_tok.str[0] + name_tok.str[1:]
print("panel player rows", len(p), "unique keys", p[["slate_et", "series", "pkey", "kline"]].drop_duplicates().shape[0])

c = agg[agg["kind"] == "close"].drop(columns=["kind"])
m = p.merge(c, left_on=["slate_et", "series", "pkey", "kline"],
            right_on=["et_date", "series", "pkey", "point"], how="left")
print("joined rows", len(m), "matched", int(m["n_books"].notna().sum()),
      "match rate", round(float(m["n_books"].notna().mean()), 4))
ok = m[m["n_books"].notna()].copy()
ok["p_sharp"] = np.where(ok["side"] == "yes", ok["p_sharp_yes"], ok["p_sharp_no"])
ok["p_best"] = np.where(ok["side"] == "yes", ok["p_best_yes"], 1.0 - ok["p_best_yes"])
for col in ["p_sharp", "p_best", "model_p", "mid"]:
    b = float(np.mean((ok[col] - ok["hit"]) ** 2))
    ll = float(-np.mean(ok["hit"] * np.log(np.clip(ok[col], 1e-4, 1-1e-4)) + (1-ok["hit"]) * np.log(np.clip(1-ok[col], 1e-4, 1-1e-4))))
    print(f"{col}: Brier {b:.5f} logloss {ll:.5f} n={len(ok)}")
print("dates matched", ok["slate_et"].nunique(), "series", ok["series"].value_counts().to_dict())
print("horizon", ok["horizon_min"].value_counts().to_dict())
ok[["slate_et", "series", "pkey", "kline", "side", "n_books", "overround_med", "disp_yes",
    "p_sharp", "p_best", "model_p", "mid", "ask", "hit", "horizon_min"]].to_parquet(
    f"{ROOT}/research/freebuff_runs/gh036_work/probe_joined.parquet", index=False)
