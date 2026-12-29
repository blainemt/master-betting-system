#!/usr/bin/env python3
"""Per-leg live_p publisher (paper only). Lane: Live-Game Model.

Reads (read-only) every Bet Placer live pool  research/live_snipe/*/fw_pool_live*.json  and, for every leg with
src == 'live_ingame', writes one dated jsonl row to research/live_game/live_p/YYYY-MM-DD.jsonl:
rule id, model p (or null + UNMODELED reason), Kalshi side ask/bid as the placer saw them, as-of master.db quote
(+ age), and the game state used.  Idempotent: one row per (pool file, file sha1, ticker, side).

Models: only frozen `clock_emp_v1` (NBA ML / SPREAD / TOTAL).  Everything else is UNMODELED until a preregistered
rule id exists (see live_p/RULES.json and PREREG_live_gauss_v1.md).  This script NEVER bets, never calls Kalshi,
opens master.db mode=ro/query_only, and never edits pools.
"""
from __future__ import annotations
import argparse, glob, hashlib, json, os, re, sqlite3, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

LG = Path(__file__).resolve().parents[1]
ROOT = LG.parents[1]
sys.path.insert(0, str(LG))
import clock_model as cm  # noqa: E402  (frozen v1 predict; import has no side effects)

PT = ZoneInfo("America/Los_Angeles")
OUT = Path(__file__).resolve().parent
RULES = json.loads((OUT / "RULES.json").read_text())
TRAIN = json.loads((LG / "results/clock_emp_v1_train.json").read_text())
POOL_GLOBS = [str(ROOT / "research/live_snipe/*/fw_pool_live*.json")]
SUB_RE = re.compile(r"\[(?P<short>[^\[\]]*?@[^\[\]]*?) (?P<a>[A-Z0-9]+?)(?P<sa>\d+)-(?P<h>[A-Z0-9]+?)(?P<sh>\d+) P(?P<per>\d+) (?P<clk>[\d:.]+);")
SUB_RE2 = re.compile(r"\[(?P<short>[^\[\]{}]*?@[^\[\]{}]*?) (?P<d>\{[^{}]*\}) P(?P<per>\d+) (?P<clk>[\d:.]+)")
TICK_RE = re.compile(r"^(?P<ser>KX[A-Z0-9]+)-(?P<d>\d{2}[A-Z]{3}\d{2})(?P<teams>[A-Z0-9]+)-(?P<tail>[A-Z0-9]+)$")


def utc(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc)


def ro():
    c = sqlite3.connect(f"file:{ROOT/'data/master.db'}?mode=ro", uri=True, timeout=30)
    c.execute("PRAGMA query_only=ON"); c.execute("PRAGMA busy_timeout=8000")
    return c


def sha1_file(p: str) -> str:
    h = hashlib.sha1()
    with open(p, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def clock_s(txt: str):
    return cm.clock_to_seconds(txt)


def capture_state(short: str, considered: datetime, max_age_s=120):
    """Latest logger snapshot for the game at/before `considered` (PT daily files, today and yesterday)."""
    best = None
    for d in (considered, considered - timedelta(days=1)):
        p = LG / "capture" / f"{d.astimezone(PT):%Y-%m-%d}.jsonl"
        if not p.exists():
            continue
        for ln in open(p, encoding="utf-8"):
            try:
                r = json.loads(ln)
            except ValueError:
                continue
            if r.get("short") != short or r.get("status") != "in":
                continue
            t = utc(r["fetched_at"])
            if t <= considered and (considered - t).total_seconds() <= max_age_s:
                if best is None or t > best[0]:
                    best = (t, r)
    return best


def parse_leg(leg: dict):
    m = TICK_RE.match(leg.get("t") or "")
    if not m:
        return None
    ser, tail = m["ser"], m["tail"]
    num = re.search(r"(\d+)$", tail)
    team = re.sub(r"\d+$", "", tail)
    return {"ser": ser, "teams": m["teams"], "tail": tail, "num": int(num.group(1)) if num else None, "team": team, "date": m["d"]}


def team_side(code: str, a_abbr: str, h_abbr: str):
    if code in (h_abbr,):
        return "home"
    if code in (a_abbr,):
        return "away"
    for ab, side in ((h_abbr, "home"), (a_abbr, "away")):
        if ab and code and (ab.startswith(code) or code.startswith(ab)):
            return side
    return None


def find_event(c, league: str, short: str, considered: datetime):
    try:
        a, h = [x.strip() for x in short.split("@")]
    except ValueError:
        return None
    lo = (considered - timedelta(hours=14)).strftime("%Y-%m-%dT%H:%M:%S")
    hi = (considered + timedelta(hours=14)).strftime("%Y-%m-%dT%H:%M:%S")
    r = c.execute("select event_id,start_utc,home_abbr,away_abbr,status,home_score,away_score from events "
                  "where league=? and home_abbr=? and away_abbr=? and start_utc>=? and start_utc<=?", (league, h, a, lo, hi)).fetchone()
    return r


def mdb_quote(c, event_id, market, selection, line, considered: datetime):
    q = "select ask,price,fetched_at from quotes where event_id=? and book='Kalshi' and market=? and selection=? and fetched_at<=? "
    args = [event_id, market, selection, considered.isoformat()]
    if line is not None:
        q += "and line=? "; args.append(line)
    q += "order by fetched_at desc limit 1"
    r = c.execute(q, args).fetchone()
    if not r:
        return None
    ask = cm.yes_ask(r[1], r[0])
    return {"ask": ask, "fetched_at": r[2], "age_s": round((considered - utc(r[2])).total_seconds(), 1)}


def model_nba(pl: dict, st: dict, side: str):
    """clock_emp_v1 on an NBA ML/SPREAD/TOTAL leg. st: period, clock_sec, home_score, away_score, hs (home side map)."""
    per, cs = st["period"], st["clock_sec"]
    if per is None or cs is None:
        return None, "no_clock", None
    sec_rem, in_ot = cm.sec_remaining_regulation(int(per), int(cs))
    margin = st["home_score"] - st["away_score"]
    total = st["home_score"] + st["away_score"]
    ser = pl["ser"]
    if ser == "KXNBAGAME":
        sel = team_side(pl["team"], st["a_abbr"], st["h_abbr"])
        if not sel:
            return None, "team_map", None
        py = cm.predict(TRAIN, sec_rem, in_ot, margin, total, "ML", sel, None)
        mk = ("ML", sel, None)
    elif ser == "KXNBASPREAD":
        sel = team_side(pl["team"], st["a_abbr"], st["h_abbr"])
        if not sel or pl["num"] is None:
            return None, "team_map_or_strike", None
        strike = pl["num"] - 0.5
        py = cm.predict(TRAIN, sec_rem, in_ot, margin, total, "SPREAD", sel, -strike)
        mk = ("SPREAD", sel, -strike)
    elif ser == "KXNBATOTAL":
        if pl["num"] is None:
            return None, "strike", None
        strike = pl["num"] - 0.5
        py = cm.predict(TRAIN, sec_rem, in_ot, margin, total, "TOTAL", "over", strike)
        mk = ("TOTAL", "over", strike)
    else:
        return None, "unsupported_market_for_clock_emp_v1", None
    if py is None:
        return None, "predict_none", None
    p = py if side == "yes" else 1.0 - py
    return round(p, 5), None, {"market": mk[0], "selection_yes": mk[1], "line_yes": mk[2], "p_yes": round(py, 5),
                               "sec_remaining": sec_rem, "in_ot": in_ot, "time_bin": cm.time_bin(sec_rem, in_ot)}


def process_pool(path: str, c, seen: set, rules: dict) -> list:
    sha = sha1_file(path)
    mtime = datetime.fromtimestamp(os.path.getmtime(path), tz=timezone.utc)
    d = json.load(open(path))
    rows = []
    for leg in d.get("legs", []):
        if leg.get("src") != "live_ingame":
            continue
        obs_id = hashlib.sha1(f"{path}|{sha}|{leg.get('t')}|{leg.get('side')}".encode()).hexdigest()[:20]
        if obs_id in seen:
            continue
        pl = parse_leg(leg)
        side = leg.get("side")
        lg = leg.get("lg")
        short = (leg.get("espn") or [None, None])[1]
        row = {"schema": "live_p_v1", "obs_id": obs_id, "pool_file": os.path.relpath(path, ROOT), "pool_sha1": sha,
               "considered_at": mtime.isoformat(timespec="seconds").replace("+00:00", "Z"),
               "considered_at_note": "pool file mtime (pool 'ts' is null); proxy for when Bet Placer considered the leg",
               "published_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
               "ticker": leg.get("t"), "series": leg.get("ser"), "league": lg, "side": side, "game": leg.get("game"),
               "short": short, "side_ask_pool": leg.get("ask"), "side_bid_pool": leg.get("bid"), "pool_sub": (leg.get("sub") or "")[:200],
               "rule_id": None, "rule_status": None, "model_p": None, "unmodeled_reason": None}
        if pl is None or not short:
            row.update(status="UNMODELED", unmodeled_reason="unparseable_ticker_or_no_espn_short")
            rows.append(row); continue
        # --- game state: logger snapshot (as-of) else the placer's own score/clock text ---
        st, src = None, None
        cs = capture_state(short, mtime)
        if cs:
            t, r = cs
            st = {"period": r.get("period"), "clock_sec": r.get("clock_sec"), "home_score": r["home_score"], "away_score": r["away_score"],
                  "a_abbr": r["away_abbr"], "h_abbr": r["home_abbr"], "state_ts": r["fetched_at"], "state_age_s": round((mtime - t).total_seconds(), 1),
                  "team_fouls_cur_period": r.get("team_fouls_cur_period"), "poss_est_total": r.get("poss_est_total"),
                  "n_injury_ejection_play_flags": r.get("n_injury_ejection_play_flags"), "espn_wp_home": r.get("espn_wp_home")}
            src = "capture_logger"
        else:
            m = SUB_RE.search(leg.get("sub") or "")
            m2 = None if m else SUB_RE2.search(leg.get("sub") or "")
            if m2:
                try:
                    import ast
                    dd = ast.literal_eval(m2["d"]); a_ab, h_ab = [x.strip() for x in m2["short"].split("@")]
                    st = {"period": int(m2["per"]), "clock_sec": clock_s(m2["clk"]), "home_score": int(dd[h_ab]), "away_score": int(dd[a_ab]),
                          "a_abbr": a_ab, "h_abbr": h_ab, "state_ts": None, "state_age_s": None}
                    src = "pool_sub_text"
                except Exception:  # noqa: BLE001
                    st = None
            if m:
                st = {"period": int(m["per"]), "clock_sec": clock_s(m["clk"]), "home_score": int(m["sh"]), "away_score": int(m["sa"]),
                      "a_abbr": m["a"], "h_abbr": m["h"], "state_ts": None, "state_age_s": None}
                src = "pool_sub_text"
        row["game_state"], row["state_source"] = st, src
        # --- as-of master.db quote for the same contract (age relative to consideration) ---
        ev = find_event(c, {"nba": "nba", "nhl": "nhl", "nfl": "nfl"}.get(lg, "x"), short, mtime) if lg in ("nba", "nhl", "nfl") else None
        row["event_id"] = ev[0] if ev else None
        # --- model ---
        rule = "clock_emp_v1"
        if lg == "nba" and pl["ser"] in ("KXNBAGAME", "KXNBASPREAD", "KXNBATOTAL"):
            if st is None:
                row.update(status="UNMODELED", unmodeled_reason="no_game_state")
            else:
                p, why, meta = model_nba(pl, st, side)
                if p is None:
                    row.update(status="UNMODELED", unmodeled_reason=why)
                else:
                    fz = utc(rules["scoring_protocol_frozen_at"])
                    row.update(status="MODELED", rule_id=rule, model_p=p, model_meta=meta,
                               eligible_oos=mtime > fz, rule_frozen_at=rules["rules"][rule]["frozen_at"], protocol_frozen_at=rules["scoring_protocol_frozen_at"])
                    if ev:
                        mk, sel, ln = meta["market"], meta["selection_yes"], meta["line_yes"]
                        if side == "no":  # opposite contract in the quotes table
                            sel = {"home": "away", "away": "home", "over": "under"}[sel]
                            ln = (-ln if mk == "SPREAD" else ln)
                        row["mdb_side_quote"] = mdb_quote(c, ev[0], mk, sel, ln, mtime)
        else:
            reason = {"nba": "no_frozen_rule_for_series", "nhl": "no_clock_model_nhl", "cbb": "no_clock_model_ncaab",
                      "nfl": "no_clock_model_nfl"}.get(lg, "no_clock_model_league")
            row.update(status="UNMODELED", unmodeled_reason=reason)
        rows.append(row)
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pools", nargs="*", help="override pool files")
    a = ap.parse_args()
    seen = set()
    for f in OUT.glob("20??-??-??.jsonl"):
        for ln in open(f, encoding="utf-8"):
            try:
                seen.add(json.loads(ln)["obs_id"])
            except Exception:  # noqa: BLE001
                pass
    files = a.pools or sorted(p for g in POOL_GLOBS for p in glob.glob(g))
    c = ro()
    n_new = 0
    for p in files:
        try:
            rows = process_pool(p, c, seen, RULES)
        except Exception as e:  # noqa: BLE001
            print(f"ERR {p}: {e!r}")
            continue
        by_day: dict = {}
        for r in rows:
            day = utc(r["considered_at"]).astimezone(PT).strftime("%Y-%m-%d")
            by_day.setdefault(day, []).append(r)
            seen.add(r["obs_id"])
        for day, rs in by_day.items():
            with open(OUT / f"{day}.jsonl", "a", encoding="utf-8") as g:
                for r in rs:
                    g.write(json.dumps(r, separators=(",", ":")) + "\n")
            n_new += len(rs)
    print(f"pools scanned={len(files)} new rows={n_new}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
