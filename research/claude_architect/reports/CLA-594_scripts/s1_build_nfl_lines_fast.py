"""CLA-594 stage 1 (vectorised; same output contract as s1_build_nfl_lines.py).

Consensus = median across books per snapshot; sharp = pinnacle, else median of
lowvig/betonlineag/matchbook. Games on/after 2026-12-27 are dropped first.
"""
import json
import numpy as np
import pandas as pd
from s1_build_nfl_lines import NAME2AB, SHARP_ALT, D, SEAL


def main():
    df = pd.read_parquet(D + "nfl_snap_all.parquet",
                         columns=["snapshot_ts", "event_id", "commence_time", "home_team", "away_team",
                                  "bookmaker", "market", "outcome", "point", "price"])
    df = df[df.market.isin(["spreads", "totals", "h2h"])]
    df["ct"] = pd.to_datetime(df.commence_time, utc=True)
    df["ts"] = pd.to_datetime(df.snapshot_ts, utc=True)
    df = df[df.ts < df.ct].copy()
    df["gday"] = df.ct.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df = df[df.gday < SEAL]
    df["fam"] = np.where(df.bookmaker == "pinnacle", "pin", np.where(df.bookmaker.isin(SHARP_ALT), "alt", "oth"))
    key = ["event_id", "ts"]
    sp = df[(df.market == "spreads") & (df.outcome == df.home_team)]
    to = df[(df.market == "totals") & (df.outcome == "Over")]
    h2 = df[df.market == "h2h"].copy()
    p = h2.price.astype(float)
    h2["ip"] = np.where(p > 0, 100.0 / (p + 100.0), -p / (-p + 100.0))
    h2["ish"] = h2.outcome == h2.home_team
    hh = h2[h2.ish].groupby(key + ["bookmaker", "fam"]).ip.first().rename("a")
    ha = h2[~h2.ish].groupby(key + ["bookmaker", "fam"]).ip.first().rename("b")
    nv = pd.concat([hh, ha], axis=1).dropna()
    nv["ph"] = nv.a / (nv.a + nv.b)
    nv = nv.reset_index()

    def agg(frame, col, name):
        all_ = frame.groupby(key)[col].median().rename(name)
        pin = frame[frame.fam == "pin"].groupby(key)[col].median().rename(name + "_pin")
        alt = frame[frame.fam == "alt"].groupby(key)[col].median().rename(name + "_alt")
        return pd.concat([all_, pin, alt], axis=1)

    S = pd.concat([agg(sp, "point", "sp"), agg(to, "point", "tl"), agg(nv, "ph", "ph"),
                   sp.groupby(key).bookmaker.nunique().rename("nbk")], axis=1).reset_index()
    for c in ("sp", "tl", "ph"):
        S[c + "_sh"] = S[c + "_pin"].where(S[c + "_pin"].notna(), S[c + "_alt"])
    meta = df.groupby("event_id").agg(ct=("ct", "first"), home=("home_team", "first"),
                                      away=("away_team", "first"), gday=("gday", "first"))
    S = S.merge(meta, left_on="event_id", right_index=True)
    S["h"] = (S.ct - S.ts).dt.total_seconds() / 3600.0
    S = S.dropna(subset=["sp", "tl"]).sort_values(["event_id", "ts"])

    gm = pd.read_csv("/workspace/master-betting/data/raw/nfl_games.csv", low_memory=False)
    gm = gm[gm.gameday < SEAL]
    gkey = {(r.gameday, r.home_team, r.away_team): r for r in gm.itertuples()}
    rows = []
    for ev, e in S.groupby("event_id", sort=False):
        if len(e) < 2:
            continue
        o, c = e.iloc[0], e.iloc[-1]
        hab, aab = NAME2AB.get(o.home), NAME2AB.get(o.away)
        r = gkey.get((o.gday, hab, aab))
        if r is None:
            for dd in (-1, 1):
                alt = (pd.Timestamp(o.gday) + pd.Timedelta(days=dd)).strftime("%Y-%m-%d")
                r = gkey.get((alt, hab, aab))
                if r is not None:
                    break
        d = e.sp.diff().abs().values[1:]
        j = int(np.argmax(d)) if len(d) else 0
        f = lambda v: None if pd.isna(v) else float(v)
        row = {"ev": ev, "gday": o.gday, "kick": o.ct.strftime("%Y-%m-%dT%H:%M:%SZ"), "home": hab, "away": aab,
               "nsnap": int(len(e)), "h_open": round(float(o.h), 2), "h_close": round(float(c.h), 3),
               "sp_o": f(o.sp), "sp_c": f(c.sp), "tl_o": f(o.tl), "tl_c": f(c.tl), "ph_o": f(o.ph), "ph_c": f(c.ph),
               "sp_sh_o": f(o.sp_sh), "sp_sh_c": f(c.sp_sh), "tl_sh_o": f(o.tl_sh), "tl_sh_c": f(c.tl_sh),
               "ph_sh_o": f(o.ph_sh), "ph_sh_c": f(c.ph_sh), "sh_pin_c": bool(pd.notna(c.sp_pin)), "nbk_c": int(c.nbk),
               "jump": float(d[j]) if len(d) else 0.0, "jump_h": round(float(e.h.values[j + 1]), 2) if len(d) else None,
               "path": [[round(float(a), 2), f(b), f(cc)] for a, b, cc in zip(e.h, e.sp, e.tl)]}
        if r is not None:
            row.update({"g": r.game_id, "s": int(r.season), "w": int(r.week), "gt": r.game_type,
                        "hs": None if pd.isna(r.home_score) else int(r.home_score),
                        "as": None if pd.isna(r.away_score) else int(r.away_score),
                        "nv_sp": f(r.spread_line), "nv_tl": f(r.total_line),
                        "hq": r.home_qb_id, "aq": r.away_qb_id})
        rows.append(row)
    with open(D + "nfl_lines.jsonl", "w") as fh:
        for x in rows:
            fh.write(json.dumps(x) + "\n")
    print(len(rows), "games;", sum(1 for x in rows if "g" in x), "joined")


if __name__ == "__main__":
    main()
