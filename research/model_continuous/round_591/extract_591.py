#!/usr/bin/env python3
"""Round 591 extraction: fresh never-scored settled 2026-12-28 PT NCAAB
quote-time-log FORWARD-TRACKER slice (canonical YES side, tickers in
forward_tracker/log.jsonl for 26DEC28, prior scored tickers excluded).
Settles from data/cbb/scoreboard_20261228.json completed events (team join by
round-555 alias table + event-level team name/abbreviation metadata).
Also validates the settlement rule against already-settled NCAAB tickers from
round 555, round 544 and round 589 (NOT this cohort).

Read-only on quote_time_log snapshots, cbb scoreboards and prior-round leg files.
Writes only research/model_continuous/round_591/. Light local join (no fit/bootstrap).
"""
from __future__ import annotations

import collections
import csv
import glob
import json
import re
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CHALK_SETTLED = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
DATE = "2026-12-28"
MARKET_MAP = {"moneyline": "moneyline", "spread": "spread", "total": "total"}

# Round-555 Kalshi NCAAB code -> ESPN abbreviation table (frozen, reused)
NCAAB_ALIAS = {
    "CBAP": "CHCC", "ARPB": "UAPB", "CHAR": "CLT", "PIE": "PDMT", "LCHI": "LUC",
    "MIZZ": "MIZ", "IND": "IU", "GC": "GCU", "TFC": "TOCC", "NHC": "NHVN",
    "NIAG": "NIA", "SPC": "SPU", "LMC": "LEM", "LMD": "L-MD", "CAMP": "CAM",
    "WM": "W&M", "VALP": "VAL", "HP": "HPU", "UCRV": "UCR", "UTRGV": "RGV",
    "CCAR": "CCU", "JAC": "JAX", "ULL": "UL", "TOWS": "TOW", "UMKC": "KC",
    "BUFF": "BUF", "CHAT": "UTC", "AC": "ACU", "UWGA": "WGA", "UWFL": "UWF",
    "PRE": "PRES", "SCAR": "SC", "MHU": "MERC", "DET": "DETM", "EWU": "EAWE",
    "NEOM": "OMA", "MCNS": "MCN", "PEAY": "APSU", "TAS": "APPR", "CORNER": "CRST",
    "STON": "STBK", "CSB": "CSUB", "MOH": "M-OH", "STNH": "STO", "UST": "STMN",
    "UALR": "LR", "OKLA": "OU", "BUT": "BTLR",
}


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def parse_lead_code(sfx: str):
    if sfx.isdigit():
        return None, int(sfx)
    m = re.match(r"^(.*?)(\d+)$", sfx)
    if m:
        return m.group(1), int(m.group(2))
    return sfx, None


def load_scoreboard(date_digits: str):
    """Return {event_id: {'scores': {abbr: float}, 'teams': [meta...]}} for completed events."""
    f = ROOT / f"data/cbb/scoreboard_{date_digits}.json"
    d = json.load(open(f))
    sb = {}
    for e in d.get("events", []):
        comp = e["competitions"][0]
        st = comp.get("status", {}).get("type", {})
        if not st.get("completed"):
            continue
        scores = {}
        teams = []
        for c in comp.get("competitors", []):
            t = c["team"]
            ab = t.get("abbreviation")
            sc = c.get("score")
            if ab is not None and sc is not None:
                scores[str(ab)] = float(sc)
            teams.append({
                "abbreviation": str(ab) if ab is not None else "",
                "shortDisplayName": str(t.get("shortDisplayName") or ""),
                "displayName": str(t.get("displayName") or ""),
                "name": str(t.get("name") or ""),
                "location": str(t.get("location") or ""),
            })
        if len(scores) == 2:
            sb[str(e["id"])] = {"scores": scores, "teams": teams}
    return sb


def load_all_scoreboards():
    sb = {}
    for dt in ["20261218", "20261219", "20261221", "20261222", "20261223", "20261228"]:
        sb[dt] = load_scoreboard(dt)
    return sb


def resolve_team(code: str, title: str, teams: list, alias_log: list, gid: str):
    """Resolve Kalshi team code/title to an ESPN abbreviation among the event's two teams."""
    abbrs = [t["abbreviation"] for t in teams]
    # 1. direct abbreviation match
    if code in abbrs:
        return code, "abbr"
    # 2. frozen alias table
    al = NCAAB_ALIAS.get(code)
    if al in abbrs:
        alias_log.append({"game_id": gid, "code": code, "resolved": al, "method": "round555_alias"})
        return al, "round555_alias"
    # 3. team name from kalshi title ("<Team> wins..." / "<Team> wins by over...")
    m = re.match(r"^(.*?)\s+wins\b", str(title or ""))
    if m:
        s = norm(m.group(1))
        if s:
            hits = []
            for t in teams:
                cands = [norm(t["shortDisplayName"]), norm(t["displayName"]), norm(t["name"]),
                         norm(t["location"])]
                cands = [c for c in cands if c]
                ok = False
                for c in cands:
                    if s == c or c.startswith(s) or s.startswith(c):
                        ok = True
                        break
                if ok:
                    hits.append(t["abbreviation"])
            hits = sorted(set(hits))
            if len(hits) == 1:
                alias_log.append({"game_id": gid, "code": code, "resolved": hits[0],
                                  "method": "title_name", "title_team": m.group(1)})
                return hits[0], "title_name"
    return None, "unmatched"


def settle_ncaab(rec, sb_date: dict, alias_log: list):
    gid = str(rec["game_id"])
    info = sb_date.get(gid)
    if info is None:
        return 0, "", "", "no_completed_scoreboard_event"
    scores = info["scores"]
    teams = info["teams"]
    mk = str(rec["market"]).lower()
    sfx = str(rec["ticker"]).split("-")[-1]
    code, num = parse_lead_code(sfx)
    line = rec.get("line")
    try:
        line_val = float(line) if line not in (None, "") and str(line) != "nan" else None
    except Exception:
        line_val = None
    if mk == "total":
        if line_val is None:
            return 0, "", "", "missing_line"
        tot = sum(scores.values())
        if abs(tot - line_val) < 1e-9:
            return 0, "", "", "push"
        return 1, tot, (1 if tot > line_val else 0), ""
    team_code, method = resolve_team(str(code), rec.get("title", ""), teams, alias_log, gid)
    if team_code is None or team_code not in scores:
        return 0, "", "", f"team_code_unmatched:{code}"
    opp = [k for k in scores if k != team_code]
    if len(opp) != 1:
        return 0, "", "", "opponent_unmatched"
    opp = opp[0]
    ts, os_ = scores[team_code], scores[opp]
    if mk == "moneyline":
        if abs(ts - os_) < 1e-9:
            return 0, "", "", "tie"
        return 1, ts, (1 if ts > os_ else 0), ""
    if mk == "spread":
        if line_val is None:
            return 0, "", "", "missing_line"
        margin = ts - os_
        if abs(margin - line_val) < 1e-9:
            return 0, "", "", "push"
        return 1, margin, (1 if margin > line_val else 0), ""
    return 0, "", "", "unhandled_market"


def build_quote_rows():
    cols = ["snapshot_ts_utc", "game_date_pt", "ticker", "sport", "market_type",
            "game_id", "game_key", "side", "ask", "bid", "ask_valid", "pregame",
            "minutes_to_tip", "model_p", "player", "team", "line", "model_source",
            "kalshi_title", "yes_sub_title"]
    parts = []
    n_snaps = 0
    for f in sorted(glob.glob(QUOTE_GLOB)):
        n_snaps += 1
        d = pd.read_parquet(f, columns=cols)
        d = d[(d["game_date_pt"].astype(str) >= "2026-12-18") & (d["sport"].astype(str).str.upper() == "NCAAB")]
        if not len(d):
            continue
        for c in ("ask", "bid", "model_p", "minutes_to_tip", "line"):
            d[c] = pd.to_numeric(d[c], errors="coerce")
        d["side"] = d["side"].astype(str).str.lower()
        d = d[(d["pregame"] == True) & (d["ask_valid"] == True) & (d["minutes_to_tip"] > 0)
              & (d["ask"] > 0) & (d["ask"] < 1) & (d["model_p"] > 0) & (d["model_p"] < 1)
              & (d["side"].isin(["yes", "no"]))]
        if len(d):
            d = d.sort_values("snapshot_ts_utc").groupby(["ticker", "side"], as_index=False).tail(1)
            parts.append(d)
    q = pd.concat(parts, ignore_index=True)
    q = q.sort_values("snapshot_ts_utc").groupby(["ticker", "side"], as_index=False).tail(1)
    q["ticker"] = q["ticker"].astype(str)
    q["game_date_pt"] = q["game_date_pt"].astype(str)
    return q, n_snaps


def build_exclusion_union():
    excl = {}
    # NOTE: forward_tracker/log.jsonl is NOT an exclusion here: the round 591 cohort
    # IS the tracker ticker slice. Only prior settled/scored ticker sets are excluded.
    for name, path in [("ft_results", FT_RESULTS)]:
        s = set()
        with open(path) as fh:
            for line in fh:
                if '"ticker"' in line:
                    try:
                        s.add(str(json.loads(line)["ticker"]))
                    except Exception:
                        pass
        excl[name] = s
    chalk = set()
    with open(CHALK_SETTLED) as fh:
        for line in fh:
            try:
                chalk.add(str(json.loads(line)["ticker"]))
            except Exception:
                pass
    excl["chalk"] = chalk
    leg_files = sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/legs*.csv")))
    leg_files += sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/events*.csv")))
    for p in leg_files:
        if "/round_591/" in p:
            continue
        try:
            d = pd.read_csv(p)
        except Exception:
            continue
        s = set()
        for c in ("ticker", "ticker_ml", "ticker_sp"):
            if c in d.columns:
                s |= set(d[c].dropna().astype(str))
        if s:
            excl[p.split("/round_")[-1]] = s
    union = set().union(*excl.values())
    return union, {k: len(v) for k, v in excl.items()}, len(leg_files)


def main():
    sb = load_all_scoreboards()
    q_all, n_snaps = build_quote_rows()
    union, excl_sizes, n_leg_files = build_exclusion_union()

    q_yes = q_all[q_all["side"] == "yes"].copy()
    q_yes["market_type"] = q_yes["market_type"].astype(str).str.lower()
    q_yes["date"] = q_yes["game_date_pt"].astype(str)
    meta_by_ticker = {str(r["ticker"]): r for r in q_yes.to_dict(orient="records")}
    q_yes = q_yes[q_yes["date"] == DATE].copy()
    tracker_tickers = set()
    with open(FT_LOG) as fh:
        for line in fh:
            if "26DEC28" not in line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = o.get("ticker")
            if t:
                tracker_tickers.add(str(t))
    cand = q_yes[q_yes["ticker"].isin(tracker_tickers) & ~q_yes["ticker"].isin(union)].copy()

    alias_log = []
    rows = []
    excl_reason = collections.Counter()
    matched_counts = collections.Counter()
    for r in cand.to_dict(orient="records"):
        mk = MARKET_MAP.get(str(r["market_type"]).lower(), str(r["market_type"]).lower())
        rec = {
            "ticker": r["ticker"], "side": "yes", "sport": "ncaab", "market": mk,
            "player": "", "team": "" if pd.isna(r.get("team")) else str(r.get("team")),
            "game_id": str(r["game_id"]) if r.get("game_id") is not None else "",
            "date": DATE,
            "line": "" if pd.isna(r.get("line")) else float(r["line"]),
            "ask": float(r["ask"]),
            "bid": "" if pd.isna(r.get("bid")) else float(r["bid"]),
            "model_p": float(r["model_p"]),
            "cal_p": float(r["model_p"]),
            "model_source": "" if pd.isna(r.get("model_source")) else str(r.get("model_source")),
            "matched": 0, "stat_value": "", "settled_yes": "", "y": "", "exclude_reason": "",
        }
        rec_s = dict(rec)
        rec_s["title"] = "" if pd.isna(r.get("kalshi_title")) else str(r.get("kalshi_title"))
        matched, sv, sy, reason = settle_ncaab(rec_s, sb["20261228"], alias_log)
        if matched:
            rec["stat_value"] = sv
            rec["settled_yes"] = sy
            rec["y"] = 1 if sy == 1 else 0
            rec["matched"] = 1
            matched_counts[mk] += 1
        else:
            rec["exclude_reason"] = reason
            excl_reason[reason] += 1
        rows.append(rec)

    out_cols = ["ticker", "side", "sport", "market", "player", "team", "game_id", "date",
                "line", "ask", "bid", "model_p", "cal_p", "model_source",
                "matched", "stat_value", "settled_yes", "y", "exclude_reason"]
    out_csv = ROUND / "legs_dec28_qtl_ncaab_tracker.csv"
    with open(out_csv, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=out_cols)
        w.writeheader()
        for rec in rows:
            w.writerow({k: rec.get(k, "") for k in out_cols})

    matched_rows = [r for r in rows if r["matched"] == 1]

    # ---- settlement-rule validation against already-settled tickers NOT this cohort ----
    def validate_legs(df, date_digits, label):
        n_tot = n_settle = n_match = 0
        detail = collections.Counter()
        for it in df.to_dict(orient="records"):
            n_tot += 1
            t = str(it["ticker"])
            meta = meta_by_ticker.get(t)
            mk = str(it.get("market", it.get("market_type", ""))).lower()
            if mk not in ("moneyline", "spread", "total"):
                mk = str(it.get("market_type", "")).lower()
            line = it.get("line")
            title = ""
            if meta is not None:
                gid = str(meta.get("game_id"))
                if line is None or str(line) in ("", "nan"):
                    line = meta.get("line")
                title = "" if pd.isna(meta.get("kalshi_title")) else str(meta.get("kalshi_title"))
            else:
                gid = str(it.get("game_id", ""))
            rec = {"ticker": t, "market": mk, "game_id": gid, "line": line, "title": title}
            matched, sv, sy, reason = settle_ncaab(rec, sb[date_digits], alias_log)
            if not matched:
                detail[reason] += 1
                continue
            n_settle += 1
            if int(sy) == int(round(float(it["y"]))):
                n_match += 1
            else:
                detail["mismatch"] += 1
        return {"label": label, "rows": n_tot, "settleable": n_settle,
                "matches_y": n_match, "details": dict(detail)}

    val = {}
    r555 = pd.read_csv(ROOT / "research/model_continuous/round_555/legs_dec18_19_21_22_23_qtl_ncaab_nfl_residual.csv")
    r555_nc = r555[(r555["sport"].astype(str).str.lower() == "ncaab") & (r555["matched"] == 1)].copy()
    for dt, grp in r555_nc.groupby(r555_nc["date"].astype(str)):
        digits = dt.replace("-", "")
        if digits in sb:
            val[f"r555_ncaab_{digits}"] = validate_legs(grp, digits, f"round555 NCAAB {dt}")
    r544 = pd.read_csv(ROOT / "research/model_continuous/round_544/legs_residual.csv")
    r544_nc = r544[r544["sport"].astype(str).str.upper() == "NCAAB"].copy()
    for dt, grp in r544_nc.groupby(r544_nc["game_date_pt"].astype(str)):
        digits = dt.replace("-", "")
        if digits in sb:
            val[f"r544_ncaab_{digits}"] = validate_legs(grp, digits, f"round544 NCAAB {dt}")
    r589 = pd.read_csv(ROOT / "research/model_continuous/round_589/legs_dec28_qtl_ncaab_residual.csv")
    r589_nc = r589[r589["matched"] == 1].copy()
    for dt, grp in r589_nc.groupby(r589_nc["date"].astype(str)):
        digits = dt.replace("-", "")
        if digits in sb:
            val[f"r589_ncaab_{digits}"] = validate_legs(grp, digits, f"round589 NCAAB {dt}")

    meta = {
        "date_pt": DATE,
        "quote_snapshots_scanned": n_snaps,
        "valid_yes_rows_dec28_ncaab": int(len(q_yes)),
        "exclusion_set_union_size": len(union),
        "leg_files_examined": n_leg_files,
        "overlap_with_scored_union": int(len(set(cand["ticker"]) & union)),
        "candidates_unscored_yes": int(len(cand)),
        "settled_binary_legs": len(matched_rows),
        "excluded_legs": len(rows) - len(matched_rows),
        "excluded_reasons": dict(excl_reason),
        "settled_by_market": dict(matched_counts),
        "games_settled": len(set(r["game_id"] for r in matched_rows)),
        "games_settled_by_market": {
            mk: len(set(r["game_id"] for r in matched_rows if r["market"] == mk))
            for mk in sorted(set(r["market"] for r in matched_rows))
        },
        "y_ones": int(sum(r["y"] for r in matched_rows)),
        "y_mean": round(float(sum(r["y"] for r in matched_rows) / max(len(matched_rows), 1)), 6),
        "alias_resolutions": alias_log,
        "model_sources": sorted(set(r["model_source"] for r in matched_rows)),
        "settlement_validation": val,
    }
    with open(ROUND / "extract_591_meta.json", "w") as fh:
        json.dump(meta, fh, indent=2, sort_keys=True)
    print(json.dumps(meta, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
