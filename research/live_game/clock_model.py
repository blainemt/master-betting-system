#!/usr/bin/env python3
"""Clock-aware NBA game-line baseline (paper only).

Read-only against master.db and data/raw/nba_v2/summary.
Writes artifacts under research/live_game/results/.

This is an exposed historical diagnostic when scored on games that
already started before the frozen rule was preregistered. It is not
a promotion test. The frozen-rule forward test is defined in
FROZEN_RULE_clock_emp_v1.md and applies only to games starting after
the preregistered timestamp.
"""
from __future__ import annotations

import argparse
import json
import math
import sqlite3
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

ROOT = Path("/workspace/master-betting")
SUMMARY_DIR = ROOT / "data/raw/nba_v2/summary"
MASTER = ROOT / "data/master.db"
OUT = Path(__file__).resolve().parent / "results"
PT = ZoneInfo("America/Los_Angeles")

# Training: completed seasons on disk with PBP. 2025-26 is absent from
# data/raw/nba_v2/summary (no dates between 2025-04 and 2026-10).
TRAIN_END = "2025-08-01T00:00:00Z"  # exclusive; holds out 2026-27
EVAL_START = "2026-10-01T00:00:00Z"

# Seconds remaining in regulation, left-closed right-open except last.
# Labels are used in the frozen rule; do not change without a new rule id.
TIME_BINS = [
    (2160, 2881, "Q1"),       # 36-48 min
    (1440, 2160, "Q2"),       # 24-36
    (720, 1440, "Q3"),        # 12-24
    (360, 720, "Q4_12_6"),    # 6-12
    (180, 360, "Q4_6_3"),     # 3-6
    (60, 180, "Q4_3_1"),      # 1-3
    (0, 60, "Q4_1_0"),        # 0-1
]
MARGIN_WIDTH = 4  # points
MIN_BIN_N = 40
P_CLIP = (0.001, 0.999)


def ro_connect(path: Path) -> sqlite3.Connection:
    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=60)
    c.execute("PRAGMA query_only=ON")
    c.execute("PRAGMA busy_timeout=8000")
    c.row_factory = sqlite3.Row
    return c


def parse_iso(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(timezone.utc)


def clock_to_seconds(clock) -> int | None:
    if clock is None:
        return None
    if isinstance(clock, dict):
        val = clock.get("displayValue") or clock.get("value")
        if val is None and "minutes" in clock:
            try:
                return int(clock["minutes"]) * 60 + int(clock.get("seconds") or 0)
            except (TypeError, ValueError):
                return None
        clock = val
    if isinstance(clock, (int, float)):
        return int(clock)
    if not isinstance(clock, str):
        return None
    s = clock.strip()
    if s in ("", "0.0"):
        return 0
    if ":" in s:
        parts = s.split(":")
        try:
            if len(parts) == 2:
                return int(parts[0]) * 60 + int(float(parts[1]))
            if len(parts) == 3:
                return int(parts[0]) * 3600 + int(parts[1]) * 60 + int(float(parts[2]))
        except ValueError:
            return None
    try:
        return int(float(s))
    except ValueError:
        return None


def period_number(period) -> int | None:
    if period is None:
        return None
    if isinstance(period, dict):
        period = period.get("number") or period.get("displayValue")
    if isinstance(period, int):
        return period
    if isinstance(period, str):
        for tok in period.replace("th", " ").replace("rd", " ").replace("nd", " ").replace("st", " ").split():
            if tok.isdigit():
                return int(tok)
    return None


def sec_remaining_regulation(period: int, clock_sec: int) -> tuple[int, bool]:
    """Return (seconds_remaining_in_reg_or_ot_clock, in_ot)."""
    if period <= 0:
        period = 1
    if period <= 4:
        quarters_left_after = 4 - period
        return quarters_left_after * 12 * 60 + max(0, clock_sec), False
    return max(0, clock_sec), True


def time_bin(sec_rem: int, in_ot: bool) -> str:
    if in_ot:
        return "OT"
    for lo, hi, lab in TIME_BINS:
        if lo <= sec_rem < hi:
            return lab
    if sec_rem >= 2881:
        return "Q1"
    return "Q4_1_0"


def margin_bin(diff: int) -> int:
    # Floor to width, so 0..3 -> 0, 4..7 -> 4, -1..-4 -> -4
    return math.floor(diff / MARGIN_WIDTH) * MARGIN_WIDTH


def yes_ask(price, ask) -> float | None:
    """Normalize a quotes row to a Kalshi-style YES probability in (0, 1]."""
    for val in (ask, price):
        if val is None:
            continue
        try:
            x = float(val)
        except (TypeError, ValueError):
            continue
        if 0 < x <= 1:
            return x
    if price is None:
        return None
    try:
        a = float(price)
    except (TypeError, ValueError):
        return None
    # American odds sometimes land in quotes.price
    if a >= 100:
        return 100.0 / (a + 100.0)
    if a <= -100:
        return (-a) / ((-a) + 100.0)
    return None


def load_summary(event_id: str) -> dict | None:
    path = SUMMARY_DIR / f"{event_id}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text())
    except Exception:
        return None


def iter_plays(summary: dict):
    plays = summary.get("plays") or []
    wp = {str(x.get("playId")): x for x in (summary.get("winprobability") or []) if isinstance(x, dict)}
    for pl in plays:
        period = period_number(pl.get("period"))
        csec = clock_to_seconds(pl.get("clock"))
        wc = pl.get("wallclock")
        if period is None or csec is None or not wc:
            continue
        try:
            hs = int(pl.get("homeScore") if pl.get("homeScore") is not None else 0)
            aws = int(pl.get("awayScore") if pl.get("awayScore") is not None else 0)
        except (TypeError, ValueError):
            continue
        sec_rem, in_ot = sec_remaining_regulation(period, csec)
        yield {
            "wallclock": wc,
            "period": period,
            "clock_sec": csec,
            "clock": (pl.get("clock") or {}).get("displayValue") if isinstance(pl.get("clock"), dict) else pl.get("clock"),
            "home_score": hs,
            "away_score": aws,
            "margin": hs - aws,
            "total": hs + aws,
            "sec_rem": sec_rem,
            "in_ot": in_ot,
            "espn_home_wp": (wp.get(str(pl.get("id"))) or {}).get("homeWinPercentage"),
            "text": pl.get("shortDescription") or pl.get("text") or "",
            "type": (pl.get("type") or {}).get("text") if isinstance(pl.get("type"), dict) else pl.get("type"),
        }


def final_scores(summary: dict, plays: list[dict]) -> tuple[int, int] | None:
    try:
        comps = summary.get("header", {}).get("competitions") or []
        if comps:
            teams = comps[0].get("competitors") or []
            home = away = None
            for t in teams:
                score = t.get("score")
                if score is None:
                    continue
                if t.get("homeAway") == "home":
                    home = int(score)
                elif t.get("homeAway") == "away":
                    away = int(score)
            if home is not None and away is not None:
                return home, away
    except (TypeError, ValueError, AttributeError):
        pass
    if plays:
        last = plays[-1]
        return last["home_score"], last["away_score"]
    return None


def summary_date(summary: dict) -> str | None:
    try:
        return (summary.get("header", {}).get("competitions") or [{}])[0].get("date")
    except Exception:
        return None


def list_summaries() -> list[str]:
    return [p.stem for p in SUMMARY_DIR.glob("*.json")]


def minute_snapshots(plays: list[dict]) -> list[dict]:
    """One snapshot per (period, remaining-minute) to keep training light."""
    best = {}
    for pl in plays:
        key = (pl["period"], pl["sec_rem"] // 60, pl["in_ot"])
        best[key] = pl
    return list(best.values())


def build_training(event_ids: list[str]) -> dict:
    """Empirical remaining-score tables from historical PBP."""
    # residual margin / remaining points / win, keyed by (time_bin, margin_bin)
    win_counts = defaultdict(lambda: [0, 0])  # [n, wins]
    rem_margin = defaultdict(list)
    rem_points = defaultdict(list)
    n_games = 0
    n_snaps = 0
    skipped = 0
    for eid in event_ids:
        summary = load_summary(eid)
        if not summary:
            skipped += 1
            continue
        date = summary_date(summary)
        if not date or date >= TRAIN_END:
            continue
        plays = list(iter_plays(summary))
        finals = final_scores(summary, plays)
        if not plays or not finals:
            skipped += 1
            continue
        fh, fa = finals
        fmargin = fh - fa
        ftotal = fh + fa
        home_win = int(fh > fa)
        n_games += 1
        for pl in minute_snapshots(plays):
            tb = time_bin(pl["sec_rem"], pl["in_ot"])
            mb = margin_bin(pl["margin"])
            key = (tb, mb)
            rec = win_counts[key]
            rec[0] += 1
            rec[1] += home_win
            rem_margin[tb].append(fmargin - pl["margin"])
            rem_points[tb].append(ftotal - pl["total"])
            n_snaps += 1
    def _mean_sd(vals, default_sd):
        if not vals:
            return 0.0, default_sd
        mu = mean(vals)
        if len(vals) < 2:
            return mu, default_sd
        var = mean((x - mu) ** 2 for x in vals)
        return mu, var ** 0.5

    rem_stats = {}
    for tb, vals in rem_margin.items():
        mm, ms = _mean_sd(vals, 12.0)
        pm, ps = _mean_sd(rem_points[tb], 10.0)
        rem_stats[tb] = {
            "n": len(vals),
            "rem_margin_mean": mm,
            "rem_margin_sd": ms,
            "rem_points_mean": pm,
            "rem_points_sd": ps,
        }
    return {
        "n_games": n_games,
        "n_snapshots": n_snaps,
        "skipped": skipped,
        "train_end_exclusive": TRAIN_END,
        "win_counts": {f"{k[0]}|{k[1]}": v for k, v in win_counts.items()},
        "rem_stats": rem_stats,
    }


def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def clip_p(p: float) -> float:
    return min(P_CLIP[1], max(P_CLIP[0], p))


def predict(train: dict, sec_rem: int, in_ot: bool, current_margin: int, current_total: int, market: str, selection: str, line) -> float | None:
    tb = time_bin(sec_rem, in_ot)
    mb = margin_bin(current_margin)
    stats = train["rem_stats"].get(tb) or train["rem_stats"].get("Q3") or {
        "rem_margin_mean": 0.0,
        "rem_margin_sd": 12.0,
        "rem_points_mean": 20.0,
        "rem_points_sd": 10.0,
        "n": 0,
    }
    wc = train["win_counts"]
    key = f"{tb}|{mb}"
    n, wins = wc.get(key, [0, 0])

    # Parametric remaining-score backbone (always available).
    m_mu = current_margin + stats["rem_margin_mean"]
    m_sd = max(3.0, stats["rem_margin_sd"])
    t_mu = current_total + stats["rem_points_mean"]
    t_sd = max(3.0, stats["rem_points_sd"])

    if market == "ML":
        p_home = (wins / n) if n >= MIN_BIN_N else None
        p_home_param = 1.0 - _norm_cdf((0.0 - m_mu) / m_sd)  # P(final_margin > 0); ignore pushes
        if p_home is None:
            p_home = p_home_param
        else:
            # Shrink empirical toward parametric when n is only modestly above the floor.
            w = min(1.0, n / (MIN_BIN_N * 4))
            p_home = w * p_home + (1 - w) * p_home_param
        if selection == "home":
            return clip_p(p_home)
        if selection == "away":
            return clip_p(1.0 - p_home)
        return None

    if market == "SPREAD":
        if line is None:
            return None
        try:
            L = float(line)
        except (TypeError, ValueError):
            return None
        # Quote line is signed for the selection: selection covers if that side's
        # margin > -line. See NOTES for the convention check on raw quotes.
        if selection == "home":
            threshold = -L  # need final home margin > threshold
        elif selection == "away":
            threshold = L   # equivalent: home margin < -away_line, so P(home_margin > -(-L))?
            # away covers if (away-home) > -L i.e. home_margin < L. We want P(home_margin < L)
            # computed as 1 - P(home_margin > L) ignoring ties at L.
            p_home_cover_opposite = 1.0 - _norm_cdf((L - m_mu) / m_sd)
            # Wait: P(home_margin < L) = P(home_margin <= L-eps) ≈ cdf((L - mu)/sd) if continuous
            p = _norm_cdf((L - m_mu) / m_sd)
            return clip_p(p)
        else:
            return None
        p = 1.0 - _norm_cdf((threshold - m_mu) / m_sd)
        return clip_p(p)

    if market == "TOTAL":
        if line is None:
            return None
        try:
            L = float(line)
        except (TypeError, ValueError):
            return None
        # P(final_total > L)
        p_over = 1.0 - _norm_cdf((L - t_mu) / t_sd)
        sel = (selection or "").lower()
        if sel in ("over", "o", "yes") or sel == "":
            # Some Kalshi totals use selection over/under; some use yes on a named over.
            if sel in ("under", "u"):
                return clip_p(1.0 - p_over)
            return clip_p(p_over)
        if sel in ("under", "u"):
            return clip_p(1.0 - p_over)
        return clip_p(p_over)

    return None


def brier(p: float, y: int) -> float:
    return (p - y) ** 2


def logloss(p: float, y: int) -> float:
    p = clip_p(p)
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def grade_quote(selection: str, market: str, line, home_final: int, away_final: int) -> int | None:
    hm = home_final - away_final
    tot = home_final + away_final
    sel = (selection or "").lower()
    if market == "ML":
        if sel == "home":
            if hm == 0:
                return None
            return int(hm > 0)
        if sel == "away":
            if hm == 0:
                return None
            return int(hm < 0)
        return None
    if market == "SPREAD":
        try:
            L = float(line)
        except (TypeError, ValueError):
            return None
        if sel == "home":
            m = hm + L
        elif sel == "away":
            m = (-hm) + L
        else:
            return None
        if abs(m) < 1e-9:
            return None  # push
        return int(m > 0)
    if market == "TOTAL":
        try:
            L = float(line)
        except (TypeError, ValueError):
            return None
        diff = tot - L
        if abs(diff) < 1e-9:
            return None
        if sel in ("under", "u"):
            return int(diff < 0)
        # over, or YES on an over-style contract
        return int(diff > 0)
    return None


def fetch_eval_quotes(event_ids: set[str]) -> list[dict]:
    c = ro_connect(MASTER)
    qmarks = ",".join("?" * len(event_ids))
    ids = list(event_ids)
    rows = c.execute(
        f"""
        SELECT q.event_id, e.start_utc, e.home, e.away, e.home_score, e.away_score,
               q.market, q.selection, q.line, q.price, q.ask, q.fetched_at, q.pregame
        FROM quotes q
        JOIN events e ON e.event_id=q.event_id
        WHERE q.book='Kalshi' AND q.league='nba' AND q.market IN ('SPREAD','TOTAL','ML')
          AND q.event_id IN ({qmarks})
          AND q.fetched_at >= e.start_utc
        """,
        ids,
    ).fetchall()
    c.close()
    return [dict(r) for r in rows]


def nearest_play(plays: list[dict], fetched_at: str) -> dict | None:
    """Last play with wallclock <= fetched_at. None if quote is before first play or after last+buffer."""
    t = parse_iso(fetched_at)
    last = None
    first_t = parse_iso(plays[0]["wallclock"])
    last_t = parse_iso(plays[-1]["wallclock"])
    # Reject quotes clearly after the final play (more than 3 minutes past last play).
    if t > last_t and (t - last_t).total_seconds() > 180:
        return None
    if t < first_t:
        # tip-off quote: allow if within 2 minutes before first play, use first play state (0-0 likely)
        if (first_t - t).total_seconds() <= 120:
            return plays[0]
        return None
    for pl in plays:
        if parse_iso(pl["wallclock"]) <= t:
            last = pl
        else:
            break
    return last


def count_period_fouls(plays: list[dict], upto: dict) -> dict:
    fouls = {"home": 0, "away": 0}
    for pl in plays:
        if pl["period"] != upto["period"]:
            continue
        if parse_iso(pl["wallclock"]) > parse_iso(upto["wallclock"]):
            break
        typ = (pl.get("type") or "") if isinstance(pl.get("type"), str) else (pl.get("type") or "")
        text = (pl.get("text") or "") + " " + typ
        if "foul" not in text.lower():
            continue
        # We only have scores, not team-of-foul reliably mapped to home/away without team id map.
        fouls["period_foul_plays"] = fouls.get("period_foul_plays", 0) + 1
    return fouls


def evaluate(train: dict, frozen_at_iso: str) -> dict:
    summary_ids = set(list_summaries())
    c = ro_connect(MASTER)
    events = c.execute(
        """
        SELECT DISTINCT q.event_id, e.start_utc, e.home, e.away, e.home_score, e.away_score
        FROM quotes q
        JOIN events e ON e.event_id=q.event_id
        WHERE q.book='Kalshi' AND q.league='nba' AND q.market IN ('SPREAD','TOTAL','ML')
          AND q.fetched_at >= e.start_utc
        """
    ).fetchall()
    c.close()
    overlap = [dict(e) for e in events if e["event_id"] in summary_ids]
    quotes = fetch_eval_quotes({e["event_id"] for e in overlap})
    quotes_by_event = defaultdict(list)
    for q in quotes:
        quotes_by_event[q["event_id"]].append(q)

    log_rows = []
    skip_reasons = defaultdict(int)
    frozen_at = parse_iso(frozen_at_iso)

    for ev in overlap:
        eid = ev["event_id"]
        summary = load_summary(eid)
        if not summary:
            skip_reasons["no_summary"] += 1
            continue
        plays = list(iter_plays(summary))
        finals = final_scores(summary, plays)
        if not plays or not finals:
            skip_reasons["no_plays_or_final"] += 1
            continue
        fh, fa = finals
        # Prefer box finals when present; also compare to events table.
        start = ev["start_utc"]
        eligible = parse_iso(start) > frozen_at
        for q in quotes_by_event[eid]:
            ask = yes_ask(q["price"], q["ask"])
            if ask is None:
                skip_reasons["no_ask"] += 1
                continue
            pl = nearest_play(plays, q["fetched_at"])
            if pl is None:
                skip_reasons["no_aligned_play"] += 1
                continue
            model_p = predict(
                train,
                pl["sec_rem"],
                pl["in_ot"],
                pl["margin"],
                pl["total"],
                q["market"],
                q["selection"],
                q["line"],
            )
            if model_p is None:
                skip_reasons["no_model_p"] += 1
                continue
            y = grade_quote(q["selection"], q["market"], q["line"], fh, fa)
            if y is None:
                skip_reasons["push_or_ungradable"] += 1
                continue
            row = {
                "source": "historical_join",
                "rule_id": "clock_emp_v1",
                "rule_frozen_at": frozen_at_iso,
                "eligible_for_frozen_test": eligible,
                "league": "nba",
                "event_id": eid,
                "home": ev["home"],
                "away": ev["away"],
                "start_utc": start,
                "market": q["market"],
                "selection": q["selection"],
                "line": q["line"],
                "kalshi_yes_ask": ask,
                "model_p": model_p,
                "edge": model_p - ask,
                "fetched_at": q["fetched_at"],
                "game_state": {
                    "period": pl["period"],
                    "clock": pl["clock"],
                    "sec_remaining": pl["sec_rem"],
                    "in_ot": pl["in_ot"],
                    "home_score": pl["home_score"],
                    "away_score": pl["away_score"],
                    "score_diff": pl["margin"],
                    "current_total": pl["total"],
                    "play_wallclock": pl["wallclock"],
                    "espn_home_wp": pl["espn_home_wp"],
                    "time_bin": time_bin(pl["sec_rem"], pl["in_ot"]),
                },
                "result": y,
                "home_score_final": fh,
                "away_score_final": fa,
            }
            log_rows.append(row)

    def metrics(rows: list[dict]) -> dict:
        if not rows:
            return {"n": 0}
        n = len(rows)
        n_games = len({r["event_id"] for r in rows})
        hit = mean(r["result"] for r in rows)
        mb = mean(brier(r["model_p"], r["result"]) for r in rows)
        ab = mean(brier(r["kalshi_yes_ask"], r["result"]) for r in rows)
        ml = mean(logloss(r["model_p"], r["result"]) for r in rows)
        al = mean(logloss(r["kalshi_yes_ask"], r["result"]) for r in rows)
        mean_p = mean(r["model_p"] for r in rows)
        mean_ask = mean(r["kalshi_yes_ask"] for r in rows)
        return {
            "n": n,
            "n_games": n_games,
            "hit_rate": hit,
            "mean_model_p": mean_p,
            "mean_ask": mean_ask,
            "brier_model": mb,
            "brier_ask": ab,
            "brier_model_minus_ask": mb - ab,
            "logloss_model": ml,
            "logloss_ask": al,
            "logloss_model_minus_ask": ml - al,
        }

    def boot_diff(rows: list[dict], field_pair: str, n_boot=400) -> dict:
        # Game-clustered bootstrap of model-minus-ask.
        if not rows:
            return {}
        by = defaultdict(list)
        for r in rows:
            by[r["event_id"]].append(r)
        games = list(by)
        rng_state = 20261130
        # simple LCG
        def rnd():
            nonlocal rng_state
            rng_state = (1103515245 * rng_state + 12345) & 0x7FFFFFFF
            return rng_state / 0x7FFFFFFF
        diffs = []
        for _ in range(n_boot):
            acc_m = acc_a = 0.0
            n = 0
            for _g in games:
                g = games[int(rnd() * len(games)) % len(games)]
                for r in by[g]:
                    if field_pair == "brier":
                        acc_m += brier(r["model_p"], r["result"])
                        acc_a += brier(r["kalshi_yes_ask"], r["result"])
                    else:
                        acc_m += logloss(r["model_p"], r["result"])
                        acc_a += logloss(r["kalshi_yes_ask"], r["result"])
                    n += 1
            diffs.append((acc_m - acc_a) / n if n else 0.0)
        diffs.sort()
        return {
            "mean": mean(diffs),
            "p05": diffs[int(0.05 * (len(diffs) - 1))],
            "p95": diffs[int(0.95 * (len(diffs) - 1))],
        }

    slices = {"all": log_rows}
    for mkt in ("SPREAD", "TOTAL", "ML"):
        slices[mkt] = [r for r in log_rows if r["market"] == mkt]
    # Main / alt-ish: ML plus spreads/totals near typical close? Keep all alts; also a "soft alt" slice with ask>=0.75
    slices["ask_ge_0.75"] = [r for r in log_rows if r["kalshi_yes_ask"] >= 0.75]
    slices["ask_0.40_0.60"] = [r for r in log_rows if 0.40 <= r["kalshi_yes_ask"] <= 0.60]
    for tb in [b[2] for b in TIME_BINS] + ["OT"]:
        slices[f"time_{tb}"] = [r for r in log_rows if r["game_state"]["time_bin"] == tb]
    slices["frozen_eligible"] = [r for r in log_rows if r["eligible_for_frozen_test"]]

    out_metrics = {}
    for name, rows in slices.items():
        m = metrics(rows)
        if m.get("n", 0) >= 20:
            m["brier_diff_game_boot"] = boot_diff(rows, "brier")
            m["logloss_diff_game_boot"] = boot_diff(rows, "logloss")
        out_metrics[name] = m

    return {
        "n_overlap_events": len(overlap),
        "n_log_rows": len(log_rows),
        "skip_reasons": dict(skip_reasons),
        "metrics": out_metrics,
        "rows": log_rows,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frozen-at", default=None, help="ISO timestamp of frozen rule; default now UTC")
    ap.add_argument("--skip-train-save", action="store_true")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    frozen_at = args.frozen_at or datetime.now(timezone.utc).isoformat()
    t0 = time.time()
    print("Building training tables from historical summaries...", flush=True)
    train = build_training(list_summaries())
    train_path = OUT / "clock_emp_v1_train.json"
    # win_counts can be large but fine
    train_path.write_text(json.dumps({k: v for k, v in train.items()}, indent=2))
    print(
        f"Train games={train['n_games']} snapshots={train['n_snapshots']} skipped={train['skipped']} "
        f"in {time.time()-t0:.1f}s -> {train_path}",
        flush=True,
    )
    t1 = time.time()
    print("Joining 2026-27 after-start Kalshi quotes to PBP wallclock...", flush=True)
    ev = evaluate(train, frozen_at)
    rows = ev.pop("rows")
    metrics_path = OUT / "clock_emp_v1_diagnostic_metrics.json"
    ev["frozen_at"] = frozen_at
    ev["generated_at"] = datetime.now(timezone.utc).isoformat()
    ev["generated_at_pt"] = datetime.now(PT).strftime("%Y-%m-%d %I:%M %p PT")
    ev["note"] = (
        "Exposed historical diagnostic on games that started before the frozen rule. "
        "eligible_for_frozen_test rows should be 0 in this kickoff run. Do not promote."
    )
    metrics_path.write_text(json.dumps(ev, indent=2, default=str))
    log_path = OUT / "paper_log_historical_nba_gamelines.jsonl"
    with log_path.open("w") as f:
        for r in rows:
            f.write(json.dumps(r, default=str) + "\n")
    print(
        f"Wrote {len(rows)} paper-log rows, {ev['n_overlap_events']} events, "
        f"in {time.time()-t1:.1f}s",
        flush=True,
    )
    print("skip_reasons", ev["skip_reasons"], flush=True)
    print("METRICS", flush=True)
    for name, m in ev["metrics"].items():
        if m.get("n", 0) == 0:
            continue
        print(
            f"  {name}: n={m['n']} games={m.get('n_games')} hit={m.get('hit_rate'):.4f} "
            f"Brier model-ask={m.get('brier_model_minus_ask'):.5f} "
            f"LL model-ask={m.get('logloss_model_minus_ask'):.5f}",
            flush=True,
        )
    print("done", metrics_path, log_path)


if __name__ == "__main__":
    main()
