"""GH-036 port of DanielTomaro13/sportsdata-mcp (MIT) cross-book odds normalization,
de-vigged sharp consensus, best-price line shopping, overround/dispersion and
causality-gated closing-line CLV."""
from __future__ import annotations

import numpy as np
import pandas as pd

MARKET_MAP = {
    "player_points": "KXNBAPTS",
    "player_rebounds": "KXNBAREB",
    "player_assists": "KXNBAAST",
    "player_threes": "KXNBA3PT",
    "player_shots_on_goal": "KXNHLPTS",
}


def american_to_decimal(a):
    a = np.asarray(a, dtype=float)
    return np.where(a > 0, 1.0 + a / 100.0, 1.0 - 100.0 / a)


def american_to_implied(a):
    return 1.0 / american_to_decimal(a)


def devig_power(q_yes, q_no, gamma=1.0):
    qy = np.clip(np.asarray(q_yes, float), 1e-6, 1 - 1e-6)
    qn = np.clip(np.asarray(q_no, float), 1e-6, 1 - 1e-6)
    ay = np.power(qy, gamma)
    an = np.power(qn, gamma)
    return ay / (ay + an)


def devig_proportional(q_yes, q_no):
    return devig_power(q_yes, q_no, 1.0)


def sharp_consensus(df, gamma=1.0, sharp_power=1.0):
    g = df.groupby(["et_date", "series", "pkey", "point", "kind"], sort=False, observed=True)
    rows = []
    for key, sub in g:
        both = sub.dropna(subset=["yes", "no"])
        if len(both) == 0:
            continue
        ov = both["yes"].to_numpy() + both["no"].to_numpy()
        w = np.power(ov, -sharp_power)
        py = devig_power(both["yes"].to_numpy(), both["no"].to_numpy(), gamma)
        rows.append({
            "et_date": key[0], "series": key[1], "pkey": key[2], "point": key[3], "kind": key[4],
            "n_books": len(both),
            "p_sharp_yes": float(np.average(py, weights=w)),
            "p_simple_yes": float(np.mean(py)),
            "p_best_yes": float(py.max()),
            "overround_med": float(np.median(ov)),
            "overround_min": float(np.min(ov)),
            "disp_yes": float(np.std(py, ddof=1)) if len(py) > 1 else 0.0,
        })
    out = pd.DataFrame(rows)
    if len(out) == 0:
        return out
    out["p_sharp_no"] = 1.0 - out["p_sharp_yes"]
    out["p_simple_no"] = 1.0 - out["p_simple_yes"]
    out["p_best_no"] = 1.0 - out["p_best_yes"]
    return out


def norm_player(s):
    s = str(s).lower()
    s = "".join(ch if (ch.isalpha() or ch == " ") else "" for ch in s)
    toks = [t for t in s.split() if t]
    if not toks:
        return ""
    return toks[0][0] + "".join(toks[1:])


def build_sharp_book_table(sharp_path):
    cols = ["sport", "kind", "commence_time", "snapshot_ts", "event_id", "bookmaker",
            "market", "outcome", "player", "point", "price"]
    s = pd.read_parquet(sharp_path, columns=cols)
    s = s[s["kind"].isin(["open", "close"]) & s["market"].isin(MARKET_MAP)].copy()
    s["et_date"] = pd.to_datetime(s["commence_time"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    s = s[(s["et_date"] >= "2026-12-15") & (s["et_date"] <= "2026-12-26")].copy()
    s["series"] = s["market"].map(MARKET_MAP)
    s["pkey"] = s["player"].map(norm_player)
    s["p_raw"] = american_to_implied(s["price"])
    s["side"] = np.where(s["outcome"].astype(str) == "Over", "yes", "no")
    keys = ["et_date", "series", "pkey", "point", "bookmaker", "kind"]
    s["snapshot_ts"] = s["snapshot_ts"].astype(str)
    piv = s.sort_values("snapshot_ts").drop_duplicates(
        subset=keys + ["side"], keep="first")
    snap = piv.groupby(keys, observed=True)["snapshot_ts"].min().rename("snapshot_ts").reset_index()
    out = piv.pivot_table(index=keys, columns="side", values="p_raw", aggfunc="mean").reset_index()
    return out.dropna(subset=["yes", "no"]).merge(snap, on=keys, how="left")


def parse_panel_keys(panel):
    p = panel.copy()
    p["tnum"] = pd.to_numeric(p["ticker"].str.rsplit("-", n=1).str[-1], errors="coerce")
    p["kline"] = p["tnum"] - 0.5
    pcode = p["ticker"].str.split("-").str[2].fillna("")
    name_tok = pcode.str[3:].str.replace(r"\d+$", "", regex=True).str.lower()
    p["pkey"] = name_tok.str[0] + name_tok.str[1:]
    return p


def kalshi_fee(ask):
    a = np.asarray(ask, float)
    return np.ceil(0.07 * a * (1.0 - a) * 100.0) / 100.0
