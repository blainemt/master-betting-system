#!/usr/bin/env python3
"""Round 555: extract the fresh never-scored settled quote-time-log residual
cohort — Dec 18/19/21/22/23, 2026 PT NCAAB + NFL game lines (202 games) —
and settle them from data/cbb/scoreboard_*.json (NCAAB) and
data/raw/nfl_games.csv season 2026 (NFL). Tickers already scored by
forward_tracker (log/results), chalk settlements, or any prior round
leg/event file are excluded. YES side only (one canonical side per contract).
NHL residual candidates (99 legs / 7 games) are reported but excluded —
no player box score source on disk for those game ids.

Read-only on quote_time_log snapshots, data/cbb scoreboards, nfl_games.csv and
prior-round leg files. Writes only research/model_continuous/round_555/.
Light local extraction (no model fit, no bootstrap) per CoS-108.
"""
from __future__ import annotations

import collections
import csv
import glob
import json
import re
from pathlib import Path

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CHALK_SETTLED = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
ELIGIBLE_DATES = {"2026-12-18", "2026-12-19", "2026-12-21", "2026-12-22", "2026-12-23"}
MARKET_MAP = {"moneyline": "moneyline", "spread": "spread", "total": "total"}
NHL_GAMES_UNSCOREABLE = {
    "401892958", "401892959", "401892960", "401892979",
    "401892980", "401892981", "401892982",
}
# Kalshi NCAAB team code -> ESPN abbreviation (64 mismatches from metadata check)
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
# Kalshi NFL team code -> nfl_games.csv abbreviation (validation-only; cohort has none)
NFL_ALIAS = {"LAR": "LA", "WSH": "WAS", "JAX": "JAC"}


def parse_lead_code(sfx: str):
    """Split ticker suffix into (team_code_or_None, number_or_None)."""
    if sfx.isdigit():
        return None, int(sfx)
    m = re.match(r"^(.*?)(\d+)$", sfx)
    if m:
        return m.group(1), int(m.group(2))
    return sfx, None


def load_scoreboards():
    sb = {}
    for dt in ["20261218", "20261219", "20261221", "20261222", "20261223"]:
        f = ROOT / f"data/cbb/scoreboard_{dt}.json"
        d = json.load(open(f))
        for e in d.get("events", []):
            comp = e["competitions"][0]
            st = comp.get("status", {}).get("type", {})
            if not st.get("completed"):
                continue
            scores = {}
            for c in comp.get("competitors", []):
                ab = c["team"].get("abbreviation")
                sc = c.get("score")
                if ab is not None and sc is not None:
                    scores[str(ab)] = float(sc)
            if len(scores) == 2:
                sb[str(e["id"])] = {"scores": scores, "file": dt}
    return sb


def load_nfl_games():
    import pandas as pd
    d = pd.read_csv(NFL_GAMES)
    d = d[d["season"] == 2026]
    rows = {}
    for x in d.itertuples(index=False):
        gd = str(x.gameday)[:10]
        key = (gd, str(x.away_team) + str(x.home_team))
        rows[key] = {
            "away": str(x.away_team), "home": str(x.home_team),
            "away_score": x.away_score, "home_score": x.home_score,
            "gameday": gd, "game_id": str(x.game_id),
        }
    return rows


def event_to_date(ev: str) -> str | None:
    """26DEC19 -> 2026-12-19."""
    m = re.match(r"^\d{2}([A-Z]{3})(\d{2})", ev)
    if not m:
        return None
    mon = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
           "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}.get(m.group(1))
    if not mon:
        return None
    return f"2026-{mon}-{m.group(2)}"


def settle_ncaab(rec, sb):
    gid = str(rec["game_id"])
    info = sb.get(gid)
    if info is None:
        return 0, "", "", "no_completed_scoreboard_event"
    scores = info["scores"]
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
        return 1, tot, (1 if tot > line_val else 0), ""
    team_code = NCAAB_ALIAS.get(str(code), str(code))
    if team_code not in scores:
        return 0, "", "", f"team_code_unmatched:{code}"
    opp = [k for k in scores if k != team_code]
    if len(opp) != 1:
        return 0, "", "", "opponent_unmatched"
    opp = opp[0]
    ts, os_ = scores[team_code], scores[opp]
    if mk == "moneyline":
        return 1, ts, (1 if ts > os_ else 0), ""
    if mk == "spread":
        if line_val is None:
            return 0, "", "", "missing_line"
        margin = ts - os_
        return 1, margin, (1 if margin > line_val else 0), ""
    return 0, "", "", "unhandled_market"


def settle_nfl(rec, nfl_rows):
    ticker = str(rec["ticker"])
    parts = ticker.split("-")
    ev = parts[1]
    dt = event_to_date(ev)
    rest = ev[7:]
    row = nfl_rows.get((dt, rest))
    if row is None:
        # try Kalshi->nfl_games 3-letter code substitutions
        for a, b in NFL_ALIAS.items():
            if a in rest:
                row = nfl_rows.get((dt, rest.replace(a, b)))
                if row is not None:
                    break
    if row is None:
        return 0, "", "", "no_final_nfl_game_row"
    if row["away_score"] is None or row["home_score"] is None:
        return 0, "", "", "missing_score"
    scores = {row["away"]: float(row["away_score"]), row["home"]: float(row["home_score"])}
    mk = str(rec["market"]).lower()
    sfx = parts[-1]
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
        return 1, tot, (1 if tot > line_val else 0), ""
    team_code = NFL_ALIAS.get(str(code), str(code))
    if team_code not in scores:
        return 0, "", "", f"team_code_unmatched:{team_code}"
    opp = [k for k in scores if k != team_code][0]
    ts, os_ = scores[team_code], scores[opp]
    if mk == "moneyline":
        return 1, ts, (1 if ts > os_ else 0), ""
    if mk == "spread":
        if line_val is None:
            return 0, "", "", "missing_line"
        margin = ts - os_
        return 1, margin, (1 if margin > line_val else 0), ""
    return 0, "", "", "unhandled_market"


def build_quote_rows():
    import pandas as pd
    cols = ["snapshot_ts_utc", "game_date_pt", "ticker", "sport", "market_type",
            "game_id", "side", "ask", "bid", "ask_valid", "pregame", "minutes_to_tip",
            "model_p", "player", "team", "line", "model_source"]
    parts = []
    n_snaps = 0
    for f in sorted(glob.glob(QUOTE_GLOB)):
        n_snaps += 1
        d = pd.read_parquet(f, columns=cols)
        d = d[d["game_date_pt"].astype(str) >= "2026-12-18"]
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
    parts = None
    q = q.sort_values("snapshot_ts_utc").groupby(["ticker", "side"], as_index=False).tail(1)
    q["ticker"] = q["ticker"].astype(str)
    q["game_date_pt"] = q["game_date_pt"].astype(str)
    return q, n_snaps


def build_exclusion_union():
    excl = {}
    for name, path in [("ft_log", FT_LOG), ("ft_results", FT_RESULTS)]:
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
    import pandas as pd
    for p in leg_files:
        if "/round_555/" in p:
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
    import pandas as pd
    sb = load_scoreboards()
    nfl_rows = load_nfl_games()
    q_all, n_snaps = build_quote_rows()
    union, excl_sizes, n_leg_files = build_exclusion_union()

    q_yes = q_all[q_all["side"] == "yes"].copy()
    q_yes["sport"] = q_yes["sport"].astype(str).str.lower()
    q_yes["market_type"] = q_yes["market_type"].astype(str).str.lower()
    q_yes["date"] = q_yes["game_date_pt"].astype(str)
    meta_by_ticker = {}
    for r in q_yes.to_dict(orient="records"):
        meta_by_ticker[str(r["ticker"])] = r

    cand = q_yes[q_yes["date"].isin(ELIGIBLE_DATES)
                 & q_yes["sport"].isin(["ncaab", "nfl", "nhl"])].copy()
    cand = cand[~cand["ticker"].astype(str).isin(union)].copy()
    n_cand_all = int(len(cand))

    rows = []
    excl_reason = collections.Counter()
    matched_counts = collections.Counter()
    cand_sport_counts = cand["sport"].value_counts().to_dict()
    cand_sm_counts = {f"{k[0]}|{k[1]}": int(v) for k, v in cand.groupby(["sport", "market_type"]).size().items()}

    for r in cand.to_dict(orient="records"):
        sp = r["sport"]
        mk = MARKET_MAP.get(str(r["market_type"]).lower(), str(r["market_type"]).lower())
        rec = {
            "ticker": r["ticker"],
            "side": "yes",
            "sport": sp,
            "market": mk,
            "player": "" if pd.isna(r.get("player")) else str(r.get("player")),
            "team": "" if pd.isna(r.get("team")) else str(r.get("team")),
            "game_id": str(r["game_id"]) if r.get("game_id") is not None else "",
            "date": r["date"],
            "line": "" if pd.isna(r.get("line")) else float(r["line"]),
            "ask": float(r["ask"]),
            "bid": "" if pd.isna(r.get("bid")) else float(r["bid"]),
            "model_p": float(r["model_p"]),
            "cal_p": float(r["model_p"]),
            "model_source": "" if pd.isna(r.get("model_source")) else str(r.get("model_source")),
            "matched": 0, "stat_value": "", "settled_yes": "", "y": "", "exclude_reason": "",
        }
        if sp == "nhl":
            reason = "nhl_no_player_box_source_on_disk"
            rec["exclude_reason"] = reason
            excl_reason[reason] += 1
            rows.append(rec)
            continue
        if sp == "ncaab":
            matched, sv, sy, reason = settle_ncaab(rec, sb)
        else:
            matched, sv, sy, reason = settle_nfl(rec, nfl_rows)
        if matched:
            rec["stat_value"] = sv
            rec["settled_yes"] = sy
            rec["y"] = 1 if sy == 1 else 0
            rec["matched"] = 1
            matched_counts[(sp, mk)] += 1
        else:
            rec["exclude_reason"] = reason
            excl_reason[reason] += 1
        rows.append(rec)

    out_cols = ["ticker", "side", "sport", "market", "player", "team", "game_id", "date",
                "line", "ask", "bid", "model_p", "cal_p", "model_source",
                "matched", "stat_value", "settled_yes", "y", "exclude_reason"]
    out_csv = ROUND / "legs_dec18_19_21_22_23_qtl_ncaab_nfl_residual.csv"
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=out_cols)
        w.writeheader()
        for rec in rows:
            w.writerow({k: rec.get(k, "") for k in out_cols})

    # ---- settlement-rule validation against already-settled tickers ----
    def validate_list(items, label):
        n_tot = n_settle = n_match = 0
        detail = collections.Counter()
        for it in items:
            t = str(it["ticker"])
            n_tot += 1
            sp = str(it.get("sport", "")).lower()
            mk = str(it.get("market", it.get("market_type", ""))).lower()
            meta = meta_by_ticker.get(t)
            line = it.get("line")
            if line is None or str(line) in ("", "nan"):
                if meta is not None:
                    line = meta.get("line")
            if meta is not None:
                gid = str(meta.get("game_id"))
                dt = str(meta.get("game_date_pt"))
            else:
                gid = str(it.get("game_id", ""))
                dt = str(it.get("date", it.get("game_date_pt", "")))
            rec = {"ticker": t, "sport": sp, "market": mk, "game_id": gid, "date": dt, "line": line}
            if sp == "ncaab":
                matched, sv, sy, reason = settle_ncaab(rec, sb)
            elif sp == "nfl":
                matched, sv, sy, reason = settle_nfl(rec, nfl_rows)
            else:
                detail["unhandled_sport"] += 1
                continue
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

    r544 = pd.read_csv(ROOT / "research/model_continuous/round_544/legs_residual.csv")
    r544_nc = r544[r544["sport"].astype(str).str.upper() == "NCAAB"].copy()
    r544_nf = r544[r544["sport"].astype(str).str.upper() == "NFL"].copy()
    r540 = pd.read_csv(ROOT / "research/model_continuous/round_540/legs_dec24.csv")
    r540["sport"] = "nfl"
    r540["market"] = r540["series"].astype(str).str.lower().map(
        {"kxnflspread": "spread", "kxnfltotal": "total", "kxnflgame": "moneyline"}).fillna("")
    r551 = pd.read_csv(ROOT / "research/model_continuous/round_551/legs_dec25_qtl_espn_residual.csv")
    r551_nf = r551[(r551["sport"].astype(str).str.lower() == "nfl") & (r551["matched"] == 1)].copy()
    r553 = pd.read_csv(ROOT / "research/model_continuous/round_553/legs_dec23_24_qtl_espn_residual.csv")
    r553_nf = r553[(r553["sport"].astype(str).str.lower() == "nfl") & (r553["matched"] == 1)].copy()

    val = {
        "r544_ncaab": validate_list(r544_nc.to_dict(orient="records"), "round544 NCAAB Dec18/21/22/23"),
        "r544_nfl": validate_list(r544_nf.to_dict(orient="records"), "round544 NFL Dec21 NEKC"),
        "r540_nfl": validate_list(r540.to_dict(orient="records"), "round540 NFL Dec24 HOUPHI"),
        "r551_nfl": validate_list(r551_nf.to_dict(orient="records"), "round551 NFL Dec25"),
        "r553_nfl": validate_list(r553_nf.to_dict(orient="records"), "round553 NFL Dec24"),
    }

    matched_rows = [r for r in rows if r["matched"] == 1]
    meta = {
        "date_pt_eligible": sorted(ELIGIBLE_DATES),
        "quote_snapshots_scanned": n_snaps,
        "valid_yes_rows_dec18plus_all_sports": int(len(q_yes)),
        "exclusion_set_union_size": len(union),
        "leg_files_examined": n_leg_files,
        "overlap_with_scored_union": int(len(set(str(r["ticker"]) for r in rows) & union)),
        "candidates_all_sports": n_cand_all,
        "candidate_sport_counts": cand_sport_counts,
        "candidate_sport_market_counts": cand_sm_counts,
        "settled_binary_legs": len(matched_rows),
        "excluded_legs": len(rows) - len(matched_rows),
        "excluded_reasons": dict(excl_reason),
        "settled_by_sport_market": {f"{k[0]}|{k[1]}": v for k, v in sorted(matched_counts.items())},
        "games": len(set(r["game_id"] for r in matched_rows)),
        "games_by_sport": {
            sp: len(set(r["game_id"] for r in matched_rows if r["sport"] == sp))
            for sp in sorted(set(r["sport"] for r in matched_rows))
        },
        "dates": sorted(set(r["date"] for r in matched_rows)),
        "ask_min": round(min(r["ask"] for r in rows), 4) if rows else None,
        "ask_max": round(max(r["ask"] for r in rows), 4) if rows else None,
        "model_p_min": round(min(r["model_p"] for r in rows), 6) if rows else None,
        "model_p_max": round(max(r["model_p"] for r in rows), 6) if rows else None,
        "settlement_rule_validation": val,
        "note": "fresh never-scored quote-log residual: Dec 18/19/21/22/23 2026 PT NCAAB + NFL game lines, YES-only one row per contract, all prior-scored ticker sets excluded; NCAAB settled from data/cbb scoreboards, NFL from data/raw/nfl_games.csv 2026; NHL 99 candidates excluded (no client box source on disk)",
    }
    (ROUND / "legs_dec18_19_21_22_23_qtl_ncaab_nfl_residual_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
