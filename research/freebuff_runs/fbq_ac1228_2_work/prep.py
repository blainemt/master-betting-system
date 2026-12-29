#!/usr/bin/env python3
"""Local lightweight prep for FBQ-AC1228-2 (research only, read-only inputs).

Builds compact derived parquet inputs for Agent37 offload:
  box_et.parquet         : 2023-24..2026-27 player box through 2026-12-26 ET (UTC -> America/New_York)
  injuries_et.parquet    : timestamped NBA injury reports (multi-season + Dec-2026)
  f3_reb_quotes.parquet  : real Kalshi REB quotes + settlement (Dec-2026 F3, ET slate dates)
  f3_coverage.json       : full multi-stat F3 coverage audit
  hist_reb_legs.parquet  : NBA REB consensus_main real-vig historical legs (no translated_main_fair)
  team_name_map.json     : full team name -> abbr
"""
import glob
import json
import os
import re
import time
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
WORK = os.path.join(ROOT, "research/freebuff_runs/fbq_ac1228_2_work")
IN = os.path.join(WORK, "inputs")
ET = ZoneInfo("America/New_York")
CUTOFF = "2026-12-26"
BAD_MMDD = {"11-28", "11-29"}
T0 = time.time()


def log(m):
    print(f"[{time.time()-T0:6.1f}s] {m}", flush=True)


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    toks = [t for t in re.sub(r"[^a-z ]", " ", s).split() if t not in ("jr", "sr", "ii", "iii", "iv", "v")]
    return " ".join(toks)


def season_from_date(ds):
    y, m = int(ds[:4]), int(ds[5:7])
    if m >= 10:
        return f"{y}-{str(y+1)[2:]}"
    return f"{y-1}-{str(y)[2:]}"


def parse_espn_num(v):
    try:
        x = float(str(v).strip())
        return x if np.isfinite(x) else np.nan
    except Exception:
        return np.nan


def build_pid_names():
    inj = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/gh028_work/agent37_input/injury_hist.parquet"),
                          columns=["pid", "nn"])
    inj = inj.dropna()
    m = dict(zip(inj["pid"].astype(str), inj["nn"].astype(str)))
    for p in sorted(set(glob.glob(os.path.join(ROOT, "data/raw/nba_box/*.json")))
                    | set(glob.glob(os.path.join(ROOT, "data/raw/nba_v2/box/*.json")))):
        try:
            d = json.load(open(p))
        except Exception:
            continue
        for t in d.get("players", []) or []:
            st = (t.get("statistics") or [{}])[0]
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete", {}) or {}
                if str(ath.get("id", "")) and ath.get("displayName"):
                    m[str(ath["id"])] = norm_name(ath["displayName"])
    return m


def build_box():
    pid_names = build_pid_names()
    base = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/fbq792_work/agent37_inputs/box_all.parquet"))
    base = base[base["date_et"] <= "2026-12-23"].copy()
    cols = ["season", "gid", "date_et", "pid", "team", "opp", "posg", "starter", "dnp",
            "min", "pts", "reb", "ast", "tov", "stl", "blk", "fgm", "fga", "tpm", "tpa",
            "ftm", "fta", "oreb", "dreb", "pf", "pm", "name", "nk", "played"]
    base["pid"] = base["pid"].astype(str)
    base["name"] = [pid_names.get(p, "") for p in base["pid"]]
    base["nk"] = [pid_names.get(p, "") for p in base["pid"]]
    base["played"] = base["played"].astype(int)
    name_map = {}
    files = sorted(set(glob.glob(os.path.join(ROOT, "data/raw/nba_box/*.json")))
                   | set(glob.glob(os.path.join(ROOT, "data/raw/nba_v2/box/*.json"))))
    prows = []
    seen_gids = set(str(g) for g in base["gid"].unique())
    for p in files:
        try:
            d = json.load(open(p))
        except Exception:
            continue
        gid = str(d.get("id", ""))
        if not gid or gid in seen_gids:
            for t in d.get("players", []) or []:
                tm = t.get("team") or {}
                if tm.get("displayName"):
                    name_map[str(tm["displayName"])] = str(tm.get("abbreviation", ""))
            continue
        raw = str(d.get("date", ""))
        try:
            dt_et = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(ET)
            date_et = dt_et.strftime("%Y-%m-%d")
        except Exception:
            continue
        if date_et > CUTOFF or date_et[5:] in BAD_MMDD:
            continue
        seen_gids.add(gid)
        season = season_from_date(date_et)
        teams = {}
        for t in d.get("players", []) or []:
            tm = t.get("team") or {}
            ab = str(tm.get("abbreviation", "")).upper()
            if tm.get("displayName") and ab:
                name_map[str(tm["displayName"])] = ab
            if not ab:
                continue
            st = (t.get("statistics") or [{}])[0]
            names = [str(x).upper() for x in (st.get("names") or [])]
            idx = {n: i for i, n in enumerate(names)}
            teams[ab] = 1
            for a in st.get("athletes", []) or []:
                ath = a.get("athlete", {}) or {}
                nm = str(ath.get("displayName", ""))
                pid = str(ath.get("id", ""))
                vals = a.get("stats", []) or []

                def gv(key):
                    i = idx.get(key)
                    return vals[i] if (i is not None and i < len(vals)) else None

                mn = parse_espn_num(gv("MIN"))
                dnp = int(bool(a.get("didNotPlay", False)))
                played = int((not dnp) and np.isfinite(mn) and mn > 0)
                pos_obj = ath.get("position") or {}
                pos = str(pos_obj.get("abbreviation", "") or pos_obj.get("name", ""))
                posg = "C" if pos in ("C", "PF", "F") else ("F" if pos in ("SF", "F") else "G")
                fg = str(gv("FG") or "").split("-")
                tp = str(gv("3PT") or "").split("-")
                ft = str(gv("FT") or "").split("-")
                prows.append(dict(
                    season=season, gid=gid, date_et=date_et, pid=pid, team=ab, opp="",
                    posg=posg, starter=int(bool(a.get("starter", False))), dnp=dnp,
                    min=mn if played else 0.0, pts=parse_espn_num(gv("PTS")),
                    reb=parse_espn_num(gv("REB")), ast=parse_espn_num(gv("AST")),
                    tov=parse_espn_num(gv("TO")), stl=parse_espn_num(gv("STL")),
                    blk=parse_espn_num(gv("BLK")),
                    fgm=parse_espn_num(fg[0]) if len(fg) == 2 else np.nan,
                    fga=parse_espn_num(fg[1]) if len(fg) == 2 else np.nan,
                    tpm=parse_espn_num(tp[0]) if len(tp) == 2 else np.nan,
                    tpa=parse_espn_num(tp[1]) if len(tp) == 2 else np.nan,
                    ftm=parse_espn_num(ft[0]) if len(ft) == 2 else np.nan,
                    fta=parse_espn_num(ft[1]) if len(ft) == 2 else np.nan,
                    oreb=parse_espn_num(gv("OREB")), dreb=parse_espn_num(gv("DREB")),
                    pf=parse_espn_num(gv("PF")), pm=parse_espn_num(gv("+/-")),
                    name=nm, nk=norm_name(nm), played=played))
        abl = list(teams.keys())
        if len(abl) == 2:
            om = {abl[0]: abl[1], abl[1]: abl[0]}
            for r in prows:
                if r["gid"] == gid:
                    r["opp"] = om.get(r["team"], "")
    extra = pd.DataFrame(prows)
    box = pd.concat([base[cols], extra[cols]], ignore_index=True)
    box = box[(box["date_et"] <= CUTOFF) & (~box["date_et"].str[5:].isin(BAD_MMDD))].copy()
    box = box.drop_duplicates(["gid", "pid", "team"], keep="last").reset_index(drop=True)
    box["date_et"] = box["date_et"].astype(str)
    box["pid"] = box["pid"].astype(str)
    box["nk"] = [pid_names.get(p, "") for p in box["pid"]]
    box["name"] = [pid_names.get(p, "") for p in box["pid"]]
    box.to_parquet(os.path.join(IN, "box_et.parquet"), index=False)
    with open(os.path.join(IN, "team_name_map.json"), "w") as fh:
        json.dump(name_map, fh)
    log(f"box_et: {box.shape}, dates {box.date_et.min()}..{box.date_et.max()}, "
        f"extra_rows={len(extra)}, seasons={box.season.value_counts().to_dict()}")
    return box, name_map


def build_injuries(name_map):
    h = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/gh028_work/agent37_input/injury_hist.parquet"))
    h = h[["game_date", "report_utc", "team", "pid", "nn", "status"]].copy()
    h["report_ts"] = pd.to_datetime(h["report_utc"], utc=True)
    h["status"] = h["status"].astype(str)
    h["pid"] = h["pid"].astype(str)
    h["team"] = h["team"].astype(str).str.upper()
    h["nn"] = h["nn"].astype(str)
    h["src"] = "gh011"
    b = pd.read_parquet(os.path.join(ROOT, "research/runpod_gpu/batch18_build/data/nba_injury_snapshots.parquet"))
    b = b[["snap_ts", "team", "player", "pid", "status", "item_date"]].copy()
    b["team"] = b["team"].astype(str).map(lambda x: name_map.get(x, "")).str.upper()
    b = b[b["team"] != ""].copy()
    b["report_ts"] = pd.to_datetime(b["item_date"].astype(str).str.replace("Z", "+00:00"), utc=True, errors="coerce")
    b = b[b["report_ts"].notna()].copy()
    b["game_date"] = b["report_ts"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    b["nn"] = b["player"].map(norm_name)
    b["pid"] = b["pid"].astype(str)
    b["status"] = b["status"].astype(str).map(lambda s: "Out" if s == "Out" else ("Questionable" if s == "Day-To-Day" else s))
    b["src"] = "batch18"
    inj = pd.concat([h[["game_date", "report_ts", "team", "pid", "nn", "status", "src"]],
                     b[["game_date", "report_ts", "team", "pid", "nn", "status", "src"]]], ignore_index=True)
    inj = inj[(inj["game_date"] <= CUTOFF) & (~inj["game_date"].str[5:].isin(BAD_MMDD))].copy()
    inj["report_ts"] = inj["report_ts"].dt.strftime("%Y-%m-%dT%H:%M:%S+00:00")
    inj = inj.drop_duplicates(["game_date", "report_ts", "team", "pid", "status"]).reset_index(drop=True)
    inj.to_parquet(os.path.join(IN, "injuries_et.parquet"), index=False)
    log(f"injuries_et: {inj.shape}, dates {inj.game_date.min()}..{inj.game_date.max()}, "
        f"src={inj.src.value_counts().to_dict()}, status={inj.status.value_counts().to_dict()}")


def build_tips():
    g = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/gh011_work/gh011_injury_snapshots.parquet"),
                        columns=["game_date", "tip_utc"])
    g = g.drop_duplicates("game_date").copy()
    g["tip_utc"] = pd.to_datetime(g["tip_utc"], utc=True)
    g["tip_utc"] = g["tip_utc"].dt.strftime("%Y-%m-%dT%H:%M:%S+00:00")
    g.to_parquet(os.path.join(IN, "tips.parquet"), index=False)
    log(f"tips: {g.shape}, {g.tip_utc.min()}..{g.tip_utc.max()}")


def load_results():
    res = {}
    with open(os.path.join(ROOT, "research/forward_tracker/results.jsonl")) as fh:
        for line in fh:
            try:
                d = json.loads(line)
                r = str(d.get("result", "")).lower()
                if r in ("yes", "no"):
                    res[str(d["ticker"])] = 1 if r == "yes" else 0
            except Exception:
                continue
    return res


def build_f3(res):
    snaps = sorted(glob.glob(os.path.join(ROOT, "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    cols = ["ticker", "series", "sport", "game_start_utc", "snapshot_ts_utc", "minutes_to_tip",
            "pregame", "ask_valid", "player", "team", "line", "side", "bid", "ask", "game_key"]
    SER = {"KXNBAPTS": "pts", "KXNBAPTSPROT": "pts", "KXNBAREB": "reb", "KXNBAREBPROT": "reb",
           "KXNBAAST": "ast", "KXNBAASTPROT": "ast", "KXNBA3PT": "tpm", "KXNBA3PTPROT": "tpm"}
    best = {}
    cov = {}
    for p in snaps:
        try:
            s = pd.read_parquet(p, columns=cols)
        except Exception:
            continue
        s = s[(s["series"].isin(SER)) & (s["pregame"] == True) & (s["ticker"].isin(res))].copy()
        if len(s) == 0:
            continue
        s = s[(s["ask_valid"] == True) & (s["minutes_to_tip"] >= 5.0)].copy()
        if len(s) == 0:
            continue
        bid = pd.to_numeric(s["bid"], errors="coerce")
        ask = pd.to_numeric(s["ask"], errors="coerce")
        mtt = pd.to_numeric(s["minutes_to_tip"], errors="coerce")
        ok = (bid >= 0.01) & (bid <= 0.99) & (ask >= 0.01) & (ask <= 0.99) & ((ask - bid) <= 0.0501)
        s = s[ok]
        if len(s) == 0:
            continue
        gs = pd.to_datetime(s["game_start_utc"], utc=True)
        sd = gs.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        s["slate_date"] = sd
        s = s[(s["slate_date"] <= CUTOFF) & (~s["slate_date"].str[5:].isin(BAD_MMDD))]
        for r in s.itertuples(index=False):
            key = (r.ticker, str(r.side).lower())
            m = float(r.minutes_to_tip)
            cur = best.get(key)
            if cur is None or m < cur[0]:
                best[key] = (m, r.slate_date, r.series, r.player, r.team, float(r.line),
                             float(r.bid), float(r.ask), str(r.snapshot_ts_utc), str(r.game_start_utc), str(r.game_key))
            k2 = (r.slate_date, r.series)
            cov[k2] = cov.get(k2, 0) + 1
    rows = []
    for (ticker, side), (mtt, sd, ser, player, team, line, bid, ask, ts, gs, gkey) in best.items():
        y_yes = res[ticker]
        rows.append(dict(ticker=ticker, side=side, slate_date=sd, series=ser, stat=SER[ser],
                         player=str(player), team=str(team), line=line, bid=bid, ask=ask,
                         mid=(bid + ask) / 2.0, spread=ask - bid, minutes_to_tip=mtt,
                         quote_ts_utc=ts, game_start_utc=gs, game_key=gkey,
                         res_yes=y_yes, y=int(y_yes if side == "yes" else (1 - y_yes))))
    df = pd.DataFrame(rows)
    dates = sorted(df["slate_date"].unique().tolist())
    coverage = dict(
        n_snapshots=len(snaps), total_legs=int(len(df)), n_dates=len(dates),
        date_min=dates[0] if dates else None, date_max=dates[-1] if dates else None,
        n_tickers=int(df["ticker"].nunique()) if len(df) else 0,
        n_games=int(df["game_key"].nunique()) if len(df) else 0,
        reb_legs=int((df["stat"] == "reb").sum()) if len(df) else 0,
        reb_dates=int(df[df["stat"] == "reb"]["slate_date"].nunique()) if len(df) else 0,
        by_stat=df["stat"].value_counts().to_dict(),
        by_date=df["slate_date"].value_counts().sort_index().to_dict(),
    )
    with open(os.path.join(IN, "f3_coverage.json"), "w") as fh:
        json.dump(coverage, fh, indent=2)
    reb = df[df["stat"] == "reb"].copy().reset_index(drop=True)
    reb["pn"] = reb["player"].map(norm_name)
    reb.to_parquet(os.path.join(IN, "f3_reb_quotes.parquet"), index=False)
    log(f"F3 coverage: {coverage['total_legs']} legs / {coverage['n_dates']} dates / "
        f"{coverage['n_tickers']} tickers; REB={len(reb)} over {coverage['reb_dates']} dates")


def build_hist_reb():
    p = os.path.join(ROOT, "research/runpod_gpu/batch16_build/data/fs_parlay_legs.parquet")
    d = pd.read_parquet(p)
    d = d[(d["sport"] == "NBA") & (d["market"] == "reb") & (d["price_source"] == "consensus_main")].copy()
    d = d[d["date"] <= CUTOFF].copy()
    fcols = ["c" if c.startswith("f_") else c for c in d.columns]
    d = d.rename(columns={c: "c" + c[2:] for c in d.columns if c.startswith("f_")})
    d["pn"] = d["entity"].map(norm_name)
    d = d[["date", "season", "gid", "entity", "pn", "player_key", "side", "line", "ask", "fair",
           "hit", "price_source", "actual"] + [c for c in d.columns if c.startswith("c")]].copy()
    d.to_parquet(os.path.join(IN, "hist_reb_legs.parquet"), index=False)
    log(f"hist_reb_legs: {d.shape}, seasons={d.season.value_counts().to_dict()}, "
        f"sides={d.side.value_counts().to_dict()}, prices={d.ask.min():.3f}..{d.ask.max():.3f}")


def main():
    box, nmap = build_box()
    build_injuries(nmap)
    build_tips()
    res = load_results()
    build_f3(res)
    build_hist_reb()
    log("prep complete")


if __name__ == "__main__":
    main()
