#!/usr/bin/env python3
"""Standalone paper/shadow logger for the NFL prop calibrated probability p_nfl.

Approved scope (Grok Bot via Chief of Staff, Dec 23 2026): SHADOW / PAPER LOGGING ONLY, zero live wiring.
This script never writes model_prob, never imports or edits engine/leg_floor.py, and does not use
research/issues_bot/nfl_prop_calib_fix/leg_floor_nfl_props.patch.

What it does for a slate date --date YYYY-MM-DD
  1. Freshness gate, mirroring scripts/nfl_predict_gated.py exactly (read-only, no refresh/download):
     slate NFL week W = min week of data/raw/nfl_games.csv rows with gameday == date (season 2026);
     snap_counts_2026.csv, nfl_week_2026.csv and nfl_v4/roster_weekly_2026.csv must each reach
     week >= W-1 (lag <= MAX_LAG = 1). Missing roster file counts as missing (fails). No games on the
     date => gate fails (nothing to score). If the gate fails, every row is still logged (audit) but
     p_nfl / p_nfl_raw_shrink / p_nfl_capped are null (fail closed for shadow scoring).
  2. Weekly walk-forward fit on graded NFL prop rows strictly before the slate window:
     row set = the NS-5 / Nightly Deep set (scripts.fit_cal_blend.load filters: pick_log join events,
     result win/loss, model_prob not null, shown_at < start, not placed in-game, over/under, first row
     per (event, player, market, selection, line), copied book probabilities dropped).
     Slate window for date D = the whole NFL week containing D (first gameday of that week through
     its last gameday, Thursday..Monday), or only D with --single-day. Training rows = rows whose PT slate date is before the
     window start, so nothing from the target slate or later is used.
       k        = argmin over {0.00..1.00 step 0.01} of Brier(m + k*(p_served - m)) on priced prior rows
       (a, b)   = LogisticRegression(C=1.0) of y on logit(p_served), all prior rows (unpriced fallback)
  3. Shadow scoring of the target rows (NFL props with model_prob, shown before start, logged on the
     slate dates; first row per leg; graded or not):
       m                  = market_nv (no-vig) if logged, else fair_prob, else venue_implied (Kalshi ask)
       p_nfl_raw_shrink   = m + k*(p_served - m) if m present, else sigmoid(a*logit(p_served) + b)
       p_nfl              = p_nfl_raw_shrink (null when the gate fails)
       p_nfl_capped       = min(p_nfl, 0.70) for Dabble/other main lines, min(p_nfl, 0.75) for Kalshi,
                            and additionally <= Kalshi ask when a Kalshi ask is present
       disagreement_pp    = (p_served - m)*100 when m present
       flag_10pp          = disagreement_pp > 10 ; veto_30pp = disagreement_pp > 30
  4. Append-only JSONL output (default research/nfl_specialist/shadow_logs/p_nfl_shadow.jsonl).
     Idempotent: a row is appended only if no existing line has the same (slate window, pick_log id,
     gate state, k, a, b, p_nfl_capped). Re-running with unchanged inputs appends nothing; a changed
     gate (e.g. snaps refreshed) appends a new version rather than rewriting history.

Usage (from repo root):
  python3 research/nfl_specialist/shadow_p_nfl.py --date 2026-12-25 --dry-run
  python3 research/nfl_specialist/shadow_p_nfl.py --date 2026-12-06 --out /tmp/test_p_nfl_shadow.jsonl
  python3 research/nfl_specialist/shadow_p_nfl.py --date 2026-12-25            # real forward shadow run
Options:
  --out PATH         output JSONL (default research/nfl_specialist/shadow_logs/p_nfl_shadow.jsonl)
  --dry-run          compute and print, write nothing
  --single-day       score only PT date --date instead of the whole NFL week starting that date
  --inputs-root DIR  alternate root holding data/raw/... (tests only; used to simulate stale inputs)
Safety: master.db is opened with file:...?mode=ro and PRAGMA query_only; the output path must be a
.jsonl outside data/ and must not be a database file.
"""
import argparse, hashlib, json, math, os, sqlite3, sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
DEFAULT_OUT = HERE / "shadow_logs" / "p_nfl_shadow.jsonl"
PT = ZoneInfo("America/Los_Angeles")
MAX_LAG = 1  # same as scripts/nfl_predict_gated.py
SEASON = 2026
CAP_MAIN = 0.70
CAP_KALSHI = 0.75
SCHEMA = "p_nfl_shadow_v1"
sys.path.insert(0, str(ROOT))


# ------------------------------------------------------------------ gate (mirrors nfl_predict_gated.py)
def slate_week(date, data_root):
    g = pd.read_csv(data_root / "data/raw/nfl_games.csv", usecols=["gameday", "week", "season"])
    x = g[g.gameday == date]
    if x.empty:
        return None, None
    return int(x.season.iloc[0]), int(x.week.min())


def freshness(date, data_root):
    s, w = slate_week(date, data_root)
    if w is None:
        return dict(slate_week=None, snap_counts=None, player_stats=None, roster=None), \
            "no scheduled NFL games on " + date + " in nfl_games.csv"
    season = s or SEASON
    snap = pd.read_csv(data_root / f"data/raw/nfl_v2/snap_counts_{season}.csv", usecols=["week"])
    stats = pd.read_csv(data_root / f"data/raw/nfl_week_{season}.csv", usecols=["week"])
    rp = data_root / f"data/raw/nfl_v4/roster_weekly_{season}.csv"
    roster_wk = int(pd.read_csv(rp, usecols=["week"]).week.max()) if rp.exists() else None
    have = dict(snap_counts=int(snap.week.max()), player_stats=int(stats.week.max()), roster=roster_wk)
    bad = [f"{k} max week {v} lags slate week {w} by {w - v} (> {MAX_LAG})" for k, v in have.items()
           if v is None or w - v > MAX_LAG]
    return dict(slate_week=w, **have), "; ".join(bad) if bad else None


def gate(date, data_root):
    try:
        info, bad = freshness(date, data_root)
    except Exception as e:  # unreadable input => fail closed
        return dict(gate_passed=False, gate_reason=f"freshness check error: {type(e).__name__}: {e}",
                    slate_week=None, snap_max_week=None, stats_max_week=None, roster_max_week=None)
    return dict(gate_passed=bad is None, gate_reason=("ok: all inputs lag slate week by <= 1" if bad is None else bad),
                slate_week=info["slate_week"], snap_max_week=info["snap_counts"],
                stats_max_week=info["player_stats"], roster_max_week=info["roster"])


def week_window(date, data_root, single_day):
    """PT slate dates covered: D .. Tuesday after the Monday of D's NFL week."""
    d0 = datetime.strptime(date, "%Y-%m-%d").date()
    if single_day:
        return d0.isoformat(), d0.isoformat()
    g = pd.read_csv(data_root / "data/raw/nfl_games.csv", usecols=["gameday", "week", "season"])
    g = g[g.season == SEASON]
    x = g[g.gameday == date]
    if x.empty:
        return d0.isoformat(), d0.isoformat()
    wk = g[g.week == int(x.week.min())]
    start = datetime.strptime(wk.gameday.min(), "%Y-%m-%d").date()
    end = datetime.strptime(wk.gameday.max(), "%Y-%m-%d").date()
    # whole NFL week (Thursday..Monday), so a Sunday --date still covers that week's Thursday game
    return min(start, d0).isoformat(), max(end, d0).isoformat()


# ------------------------------------------------------------------ pick_log (read-only)
def load_rows():
    from scripts.model_reliability import model_source
    c = sqlite3.connect(f"file:{ROOT}/data/master.db?mode=ro", uri=True)
    c.execute("PRAGMA query_only = ON")
    c.row_factory = sqlite3.Row
    rows = []
    for r in c.execute("""SELECT p.id, p.shown_at, p.event_id, p.player, p.market, p.selection, p.line, p.venue,
            p.venue_implied, p.venue_price, p.market_nv, p.fair_prob, p.model_prob, p.result, p.flags,
            p.ranking_source, p.entry_snapshot_json, p.league, e.start_utc AS est
            FROM pick_log p JOIN events e USING(event_id)
            WHERE p.league = 'nfl' AND p.model_prob IS NOT NULL AND p.shown_at < e.start_utc
              AND ifnull(p.flags,'') NOT LIKE '%placed_in_game%' AND p.selection IN ('over','under')
            ORDER BY p.shown_at, p.id"""):
        if not model_source(r):
            continue
        d = dict(r)
        d.pop("entry_snapshot_json", None)
        m = r["market_nv"] if r["market_nv"] is not None else r["fair_prob"]
        d["m_nv"] = m if m is not None and 0 < m < 1 else None
        vi = r["venue_implied"]
        d["vi"] = vi if vi is not None and 0 < vi < 1 else None
        d["m"] = d["m_nv"] if d["m_nv"] is not None else d["vi"]
        d["slate"] = datetime.fromisoformat(r["est"]).astimezone(PT).date().isoformat()
        rows.append(d)
    c.close()
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.drop_duplicates(["event_id", "player", "market", "selection", "line"], keep="first").reset_index(drop=True)
    df["player"] = df.player.fillna("")
    df["p"] = df.model_prob.astype(float)
    df["y"] = np.where(df.result == "win", 1.0, np.where(df.result == "loss", 0.0, np.nan))
    return df


# ------------------------------------------------------------------ fits (same as ns5_overconfidence_fix.py)
def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def fit_k(tr):
    t = tr[tr.m.notna()]
    if len(t) < 30:
        return None, len(t)
    best, bk = 1e9, 0.0
    for k in np.linspace(0, 1, 101):
        b = float(np.mean((t.y - (t.m + k * (t.p - t.m))) ** 2))
        if b < best - 1e-12:
            best, bk = b, k
    return round(float(bk), 2), len(t)


def fit_platt(tr):
    from sklearn.linear_model import LogisticRegression
    if len(tr) < 50 or tr.y.nunique() < 2:
        return None, None
    lr = LogisticRegression(C=1.0).fit(logit(tr.p.values).reshape(-1, 1), tr.y.values.astype(int))
    return round(float(lr.coef_[0][0]), 4), round(float(lr.intercept_[0]), 4)


def platt_apply(a, b, p):
    return 1 / (1 + np.exp(-(a * logit(p) + b)))


def r6(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), 6)


# ------------------------------------------------------------------ main
def check_out(path):
    p = Path(path).resolve()
    if p.suffix != ".jsonl":
        sys.exit(f"refusing output {p}: must be a .jsonl file")
    if str(p).startswith(str((ROOT / "data").resolve()) + os.sep) or p.suffix == ".db":
        sys.exit(f"refusing output {p}: inside data/ or a database")
    return p


def main():
    ap = argparse.ArgumentParser(description="Shadow-log NFL p_nfl (paper only, read-only DB).")
    ap.add_argument("--date", required=True, help="slate date YYYY-MM-DD (a gameday in nfl_games.csv)")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--single-day", action="store_true")
    ap.add_argument("--inputs-root", default=None, help="tests only: alternate root with data/raw/...")
    a = ap.parse_args()
    datetime.strptime(a.date, "%Y-%m-%d")
    data_root = Path(a.inputs_root).resolve() if a.inputs_root else ROOT
    out = check_out(a.out)

    db = ROOT / "data/master.db"
    db_sig_before = (db.stat().st_mtime_ns, db.stat().st_size)

    g = gate(a.date, data_root)
    w0, w1 = week_window(a.date, data_root, a.single_day)
    D = load_rows()
    now = datetime.now(PT).isoformat(timespec="seconds")

    train = D[(D.slate < w0) & D.y.notna()] if len(D) else D
    k, n_priced = fit_k(train) if len(train) else (None, 0)
    pa, pb = fit_platt(train) if len(train) else (None, None)
    tgt = D[(D.slate >= w0) & (D.slate <= w1)] if len(D) else D

    base = dict(schema=SCHEMA, shadow_only=True, run_at_pt=now, date=a.date, window_start=w0, window_end=w1,
                inputs_root=str(data_root), **g, k_fit=k, platt_a=pa, platt_b=pb,
                n_train=int(len(train)), n_train_priced=int(n_priced),
                train_last_slate=(train.slate.max() if len(train) else None))
    recs = []
    for _, r in tgt.iterrows():
        m = r.m if pd.notna(r.m) else None
        kalshi = str(r.venue) == "Kalshi"
        ask = r.vi if (kalshi and pd.notna(r.vi)) else None
        if m is not None and k is not None:
            praw, src = m + k * (r.p - m), "market_shrink"
        elif pa is not None:
            praw, src = float(platt_apply(pa, pb, r.p)), "platt_fallback"
        else:
            praw, src = None, "no_fit"
        p_nfl = praw if g["gate_passed"] else None
        capped = None
        if p_nfl is not None:
            capped = min(p_nfl, CAP_KALSHI if kalshi else CAP_MAIN)
            if ask is not None:
                capped = min(capped, ask)
        dis = (r.p - m) * 100 if m is not None else None
        rec = dict(base, record_type="leg", pick_log_id=int(r.id), event_id=str(r.event_id), slate_pt=r.slate,
                   shown_at=r.shown_at, start_utc=r.est, venue=r.venue, player=r.player, market=r.market,
                   selection=r.selection, line=r.line, p_served=r6(r.p), market_m=r6(m),
                   market_source=(None if m is None else ("no_vig" if pd.notna(r.m_nv) else "venue_implied")),
                   kalshi_ask=r6(ask), p_nfl_method=src,
                   p_nfl_raw_shrink=r6(p_nfl), p_nfl=r6(p_nfl), p_nfl_capped=r6(capped),
                   disagreement_pp=(None if dis is None else round(float(dis), 2)),
                   flag_10pp=(None if dis is None else bool(dis > 10)),
                   veto_30pp=(None if dis is None else bool(dis > 30)),
                   result=(r.result if r.result in ("win", "loss") else None))
        recs.append(rec)
    if not recs:
        recs.append(dict(base, record_type="run_no_rows",
                         note="no NFL prop rows with model_prob logged for this slate window"))

    def key(rec):
        kk = [rec.get("window_start"), rec.get("window_end"), rec.get("record_type"), rec.get("pick_log_id"),
              rec.get("gate_passed"), rec.get("gate_reason"), rec.get("k_fit"), rec.get("platt_a"),
              rec.get("platt_b"), rec.get("p_nfl_capped"), rec.get("market_m"), rec.get("p_served")]
        return hashlib.sha1(json.dumps(kk, sort_keys=True, default=str).encode()).hexdigest()

    seen = set()
    if out.exists():
        with out.open() as f:
            for line in f:
                try:
                    seen.add(json.loads(line).get("record_key"))
                except Exception:
                    pass
    new = []
    for rec in recs:
        rec["record_key"] = key(rec)
        if rec["record_key"] not in seen:
            new.append(rec)
            seen.add(rec["record_key"])
    if not a.dry_run and new:
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("a") as f:
            for rec in new:
                f.write(json.dumps(rec, default=str) + "\n")

    legs = [x for x in recs if x["record_type"] == "leg"]
    summ = dict(date=a.date, window=[w0, w1], **g, k_fit=k, platt_a=pa, platt_b=pb, n_train=int(len(train)),
                n_target_legs=len(legs), n_with_market=sum(x["market_m"] is not None for x in legs),
                n_p_nfl_scored=sum(x["p_nfl"] is not None for x in legs),
                n_flag_10pp=sum(bool(x["flag_10pp"]) for x in legs), n_veto_30pp=sum(bool(x["veto_30pp"]) for x in legs),
                n_raw_ge_80=sum(x["p_served"] >= 0.8 for x in legs),
                n_capped_ge_80=sum((x["p_nfl_capped"] or 0) >= 0.8 for x in legs),
                records_built=len(recs), records_appended=(0 if a.dry_run else len(new)),
                duplicates_skipped=len(recs) - len(new), out=(None if a.dry_run else str(out)), dry_run=a.dry_run)
    db_sig_after = (db.stat().st_mtime_ns, db.stat().st_size)
    summ["master_db_mtime_size_unchanged_during_run"] = db_sig_before == db_sig_after
    print(json.dumps(summ, indent=1, default=str))
    for x in legs[:5]:
        print(json.dumps({c: x[c] for c in ["pick_log_id", "slate_pt", "venue", "player", "market", "selection", "line",
                                            "p_served", "market_m", "gate_passed", "k_fit", "p_nfl", "p_nfl_capped",
                                            "disagreement_pp", "flag_10pp", "veto_30pp", "result"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
