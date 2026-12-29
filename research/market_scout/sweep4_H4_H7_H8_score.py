#!/usr/bin/env python3
"""Sweep 4 / 4b Confirmation Look (Dec 1-14, 2026 PT): H7 (NCAAB FLB), H8 (Kalshi vs devigged DK), H4 (Time-to-tip drift).

Preregs:
  - research/market_scout/prereg_2026-12-01_sweep4_ncaab.md (H7, H8)
  - research/market_scout/prereg_2026-12-01_sweep4b_H4_drift_addendum.md (H4)

Strictly read-only on all data sources; paper only; no orders.
Window: games tipping 2026-12-01 00:00 PT through 2026-12-14 23:59:59 PT
  (2026-12-01T08:00:00Z <= start_utc < 2026-12-15T08:00:00Z).
"""
import collections
import json
import math
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
CAP = ROOT / "research/ncaab/capture"
OUT_JSON = ROOT / "research/market_scout/sweep4_H4_H7_H8_results_2026-12-01_2026-12-14.json"

sys.path.insert(0, str(CAP))
from build_event_map import name_key, team_from

W0 = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)
W1 = datetime(2026, 12, 15, 8, 0, tzinfo=timezone.utc)

FAM = {
    "KXNCAAMBGAME": "GAME",
    "KXNCAAMBSPREAD": "SPREAD/TOTAL",
    "KXNCAAMBTOTAL": "SPREAD/TOTAL",
    "KXNCAAMB1H": "1H",
    "KXNCAAMB1HSPREAD": "1H",
    "KXNCAAMB1HTOTAL": "1H",
    "KXNCAAMBTEAMTOTAL": "TEAM TOTAL",
}

BUCKETS = [
    ("L1 (<0.10)", 0.0, 0.10),
    ("L2 (0.10-0.25)", 0.10, 0.25),
    ("M (0.25-0.75)", 0.25, 0.75),
    ("F2 (0.75-0.90)", 0.75, 0.90),
    ("F3 (0.90-0.95)", 0.90, 0.95),
    ("F4 (>=0.95)", 0.95, 1.01),
]


def parse_ts(s: str) -> datetime:
    return datetime.fromisoformat(s.replace("Z", "+00:00").replace(" ", "T"))


def fee_1c(p: float) -> float:
    return math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_c100(p: float) -> float:
    return 0.07 * p * (1.0 - p)


def bucket_of(ask: float) -> str:
    for name, lo, hi in BUCKETS:
        if lo <= ask < hi:
            return name
    return "OUT"


def american_to_prob(odds: float) -> float:
    if odds < 0:
        return (-odds) / (-odds + 100.0)
    return 100.0 / (odds + 100.0)


def devig_proportional(q1: float, q2: float):
    s = q1 + q2
    return q1 / s, q2 / s


def devig_power(q1: float, q2: float):
    # Solve q1^k + q2^k = 1 for k > 0 via bisection
    if q1 <= 0 or q2 <= 0:
        return None, None
    lo, hi = 0.01, 50.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        val = (q1 ** mid) + (q2 ** mid)
        if val > 1.0:
            lo = mid
        else:
            hi = mid
    k = 0.5 * (lo + hi)
    return q1 ** k, q2 ** k


def devig_shin(q1: float, q2: float):
    # Exact 2-way Shin formula
    s = q1 + q2
    if s <= 1.0:
        return q1 / s, q2 / s
    # z = ((s - 1) * (something)) -> solve numerically for z in [0, 1)
    # p_i(z) = (sqrt(z^2 + 4*(1-z)*q_i^2/s) - z) / (2*(1-z)), sum p_i(z) = 1
    lo, hi = 0.0, 0.999999
    for _ in range(80):
        z = 0.5 * (lo + hi)
        p1 = (math.sqrt(z * z + 4.0 * (1.0 - z) * (q1 * q1) / s) - z) / (2.0 * (1.0 - z))
        p2 = (math.sqrt(z * z + 4.0 * (1.0 - z) * (q2 * q2) / s) - z) / (2.0 * (1.0 - z))
        if p1 + p2 > 1.0:
            lo = z
        else:
            hi = z
    z = 0.5 * (lo + hi)
    p1 = (math.sqrt(z * z + 4.0 * (1.0 - z) * (q1 * q1) / s) - z) / (2.0 * (1.0 - z))
    p2 = (math.sqrt(z * z + 4.0 * (1.0 - z) * (q2 * q2) / s) - z) / (2.0 * (1.0 - z))
    return p1, p2


def cluster_boot_roi(rows, n_reps=2000, seed=20261201, use_c100=False):
    """Event-clustered bootstrap of dollars-weighted ROI = sum(net)/sum(cost)."""
    if not rows:
        return None
    by_ev = collections.defaultdict(lambda: [0.0, 0.0, 0, 0.0, 0.0])  # net, cost, n, hits, asks
    for r in rows:
        c = r["cost_c100"] if use_c100 else r["cost"]
        net = r["hit"] - c
        acc = by_ev[r["event"]]
        acc[0] += net
        acc[1] += c
        acc[2] += 1
        acc[3] += r["hit"]
        acc[4] += r["ask"]
    evs = list(by_ev.keys())
    g = len(evs)
    nets = np.array([by_ev[e][0] for e in evs])
    costs = np.array([by_ev[e][1] for e in evs])
    tot_cost = float(costs.sum())
    tot_net = float(nets.sum())
    roi = tot_net / tot_cost if tot_cost > 0 else 0.0
    n_sides = sum(by_ev[e][2] for e in evs)
    hit_rate = sum(by_ev[e][3] for e in evs) / n_sides
    mean_ask = sum(by_ev[e][4] for e in evs) / n_sides
    mean_be = tot_cost / n_sides

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g, size=(n_reps, g))
    b_net = nets[idx].sum(axis=1)
    b_cost = costs[idx].sum(axis=1)
    b_roi = np.where(b_cost > 0, b_net / b_cost, np.nan)
    ci_lo, ci_hi = np.nanpercentile(b_roi, [2.5, 97.5])

    # Chronological halves by event tip_ts
    ev_tip = {}
    for r in rows:
        ev_tip[r["event"]] = r["tip_ts"]
    evs_sorted = sorted(evs, key=lambda e: (ev_tip[e], e))
    mid = len(evs_sorted) // 2
    h1_evs = set(evs_sorted[:mid])
    h2_evs = set(evs_sorted[mid:])
    def half_roi(evset):
        nc = sum(by_ev[e][0] for e in evset)
        cc = sum(by_ev[e][1] for e in evset)
        return round(nc / cc, 5) if cc > 0 else None
    h1, h2 = half_roi(h1_evs), half_roi(h2_evs)
    same_sign_pos = (h1 is not None and h2 is not None and h1 > 0 and h2 > 0)

    if ci_lo > 0 and n_sides >= 200 and g >= 40 and same_sign_pos:
        conf = "high"
    elif ci_lo > 0 and n_sides >= 100 and g >= 25:
        conf = "medium"
    else:
        conf = "low"

    return {
        "n_sides": n_sides,
        "n_games": g,
        "roi": round(roi, 5),
        "ci_lo": round(float(ci_lo), 5),
        "ci_hi": round(float(ci_hi), 5),
        "hit_rate": round(hit_rate, 5),
        "mean_ask": round(mean_ask, 5),
        "mean_be": round(mean_be, 5),
        "half1_roi": h1,
        "half2_roi": h2,
        "conf": conf,
    }


def paired_boot_diff(rows_a, rows_b, n_reps=2000, seed=20261201):
    """Paired event-clustered bootstrap of ROI(A) - ROI(B)."""
    if not rows_a or not rows_b:
        return None
    evs = sorted({r["event"] for r in rows_a} | {r["event"] for r in rows_b})
    g = len(evs)
    ev_i = {e: i for i, e in enumerate(evs)}
    na, ca = np.zeros(g), np.zeros(g)
    nb, cb = np.zeros(g), np.zeros(g)
    for r in rows_a:
        i = ev_i[r["event"]]
        na[i] += r["hit"] - r["cost"]
        ca[i] += r["cost"]
    for r in rows_b:
        i = ev_i[r["event"]]
        nb[i] += r["hit"] - r["cost"]
        cb[i] += r["cost"]
    roi_a = float(na.sum() / ca.sum()) if ca.sum() > 0 else 0.0
    roi_b = float(nb.sum() / cb.sum()) if cb.sum() > 0 else 0.0
    diff = roi_a - roi_b
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g, size=(n_reps, g))
    ba = np.where(ca[idx].sum(axis=1) > 0, na[idx].sum(axis=1) / ca[idx].sum(axis=1), np.nan)
    bb = np.where(cb[idx].sum(axis=1) > 0, nb[idx].sum(axis=1) / cb[idx].sum(axis=1), np.nan)
    bd = ba - bb
    ci_lo, ci_hi = np.nanpercentile(bd, [2.5, 97.5])
    return {
        "roi_a": round(roi_a, 5),
        "roi_b": round(roi_b, 5),
        "diff": round(diff, 5),
        "ci_lo": round(float(ci_lo), 5),
        "ci_hi": round(float(ci_hi), 5),
        "n_a": len(rows_a),
        "n_b": len(rows_b),
        "n_games_union": g,
    }


def load_kalshi_settlements():
    res = {}
    for p in [
        ROOT / "research/forward_tracker/results.jsonl",
        ROOT / "research/market_scout/sweep17_settlements.jsonl",
    ]:
        if not p.exists():
            continue
        with open(p) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                tk = d.get("ticker")
                r = d.get("result")
                if tk and r in ("yes", "no", "scalar", "void"):
                    res[tk] = r
    return res


def main():
    print("Loading event_game_map, games.parquet, and cached Kalshi settlements...")
    emap = json.loads((CAP / "event_game_map.json").read_text())
    games_df = pd.read_parquet(ROOT / "data/cbb/games.parquet").set_index("game_id")
    kalshi_res = load_kalshi_settlements()
    print(f"  event_game_map: {len(emap)}, games.parquet: {len(games_df)}, cached Kalshi settlements: {len(kalshi_res)}")

    # Stream quotes.jsonl for Dec 1-14 PT window
    E = {}  # tk -> (obs_dt, yb, ya)
    C = {}  # tk -> (obs_dt, yb, ya)
    meta = {}  # tk -> dict
    drops = collections.Counter()
    seen_tickers = set()
    seen_games = set()

    print("Streaming research/ncaab/capture/quotes.jsonl...")
    with open(CAP / "quotes.jsonl") as f:
        for line in f:
            d = json.loads(line)
            code = d["event_ticker"].split("-", 1)[1]
            m = emap.get(code)
            if not m or not m.get("game_id"):
                drops["unmapped_event"] += 1
                continue
            tip = parse_ts(m["start_utc"])
            if not (W0 <= tip < W1):
                continue
            tk = d["ticker"]
            seen_tickers.add(tk)
            gid = int(m["game_id"])
            seen_games.add(gid)
            if tk not in meta:
                meta[tk] = {
                    "ticker": tk,
                    "series": d["series"],
                    "family": FAM.get(d["series"], "?"),
                    "event": code,
                    "game_id": gid,
                    "tip": tip,
                    "tip_ts": tip.timestamp(),
                    "game_day": m.get("game_day"),
                    "strike": d.get("floor_strike"),
                    "title": d.get("title"),
                    "yes_sub_title": d.get("yes_sub_title"),
                }
            yb, ya = d.get("yb"), d.get("ya")
            if yb is None or ya is None:
                continue
            ob = parse_ts(d["observed_at"])
            dt = tip - ob
            if timedelta(hours=4) <= dt <= timedelta(hours=8):
                if tk not in E or ob < E[tk][0]:
                    E[tk] = (ob, float(yb), float(ya))
            if timedelta(minutes=2) <= dt <= timedelta(minutes=45):
                if tk not in C or ob > C[tk][0]:
                    C[tk] = (ob, float(yb), float(ya))

    print(f"  Window Dec 1-14 PT: games={len(seen_games)}, tickers={len(seen_tickers)}, C={len(C)}, E={len(E)}, both={len(set(C)&set(E))}")

    # Settle all tickers in C
    outcomes = {}  # tk -> (yes_outcome 0/1, side_home_away +1/-1/None, source)
    settle_stats = collections.Counter()
    xcheck = collections.Counter()

    for tk in C:
        md = meta[tk]
        gid = md["game_id"]
        espn_y = None
        side_ha = None
        if gid in games_df.index:
            r = games_df.loc[gid]
            if bool(r.final) and not pd.isna(r.home_score):
                s = md["series"]
                k = md["strike"]
                hs, as_ = float(r.home_score), float(r.away_score)
                h1h, h1a = r.home_h1, r.away_h1
                team = team_from(s, md["title"], md["yes_sub_title"])
                team_ok = True
                if team and not team.lower().startswith("tie"):
                    n = name_key(team)
                    hk = {name_key(r[f"home_{x}"]) for x in ("name", "display", "abbr")}
                    ak = {name_key(r[f"away_{x}"]) for x in ("name", "display", "abbr")}
                    if (n in hk) == (n in ak):
                        team_ok = False
                    else:
                        side_ha = 1 if n in hk else -1
                if team_ok:
                    if s == "KXNCAAMBGAME" and side_ha is not None:
                        espn_y = int((hs - as_) * side_ha > 0)
                    elif s == "KXNCAAMBSPREAD" and side_ha is not None and k is not None:
                        espn_y = int((hs - as_) * side_ha > float(k))
                    elif s == "KXNCAAMBTOTAL" and k is not None:
                        espn_y = int(hs + as_ > float(k))
                    elif s == "KXNCAAMBTEAMTOTAL" and side_ha is not None and k is not None:
                        espn_y = int((hs if side_ha == 1 else as_) > float(k))
                    elif s == "KXNCAAMB1H" and not (pd.isna(h1h) or pd.isna(h1a)):
                        espn_y = int((h1h == h1a) if side_ha is None else (h1h - h1a) * side_ha > 0)
                    elif s == "KXNCAAMB1HSPREAD" and side_ha is not None and k is not None and not (pd.isna(h1h) or pd.isna(h1a)):
                        espn_y = int((h1h - h1a) * side_ha > float(k))
                    elif s == "KXNCAAMB1HTOTAL" and k is not None and not (pd.isna(h1h) or pd.isna(h1a)):
                        espn_y = int(h1h + h1a > float(k))

        kr = kalshi_res.get(tk)
        if kr in ("scalar", "void"):
            settle_stats["kalshi_scalar_void"] += 1
            continue
        if kr in ("yes", "no"):
            ky = 1 if kr == "yes" else 0
            if espn_y is not None:
                xcheck["agree" if ky == espn_y else "disagree"] += 1
            outcomes[tk] = (ky, side_ha, "kalshi")
            settle_stats["kalshi"] += 1
        elif espn_y is not None:
            outcomes[tk] = (espn_y, side_ha, "espn")
            settle_stats["espn_fallback"] += 1
        else:
            settle_stats["unsettled"] += 1

    print(f"  Settlements: {dict(settle_stats)}, Kalshi vs ESPN cross-check: {dict(xcheck)}")

    # ========== H7: NCAAB fee-adjusted FLB ==========
    h7_rows = collections.defaultdict(list)  # (family, side, bucket) -> list
    h7_one_sided_dropped = collections.Counter()

    for tk, (ob, yb, ya) in C.items():
        if tk not in outcomes:
            continue
        y_out, _, _ = outcomes[tk]
        md = meta[tk]
        fam = md["family"]
        for side_name, ask, hit in [("YES", ya, y_out), ("NO", 1.0 - yb, 1 - y_out)]:
            if not (0.0 < ask < 1.0):
                h7_one_sided_dropped[side_name] += 1
                continue
            b = bucket_of(ask)
            c1 = ask + fee_1c(ask)
            c100 = ask + fee_c100(ask)
            row = {
                "ticker": tk,
                "event": md["event"],
                "tip_ts": md["tip_ts"],
                "ask": ask,
                "cost": c1,
                "cost_c100": c100,
                "hit": hit,
            }
            h7_rows[(fam, side_name, b)].append(row)
            h7_rows[("ALL", side_name, b)].append(row)

    h7_out = {}
    for fam in ["ALL", "GAME", "SPREAD/TOTAL", "1H", "TEAM TOTAL"]:
        h7_out[fam] = {}
        for side_name in ["YES", "NO"]:
            h7_out[fam][side_name] = {}
            for b, _, _ in BUCKETS:
                rs = h7_rows.get((fam, side_name, b), [])
                if rs:
                    st_1c = cluster_boot_roi(rs, use_c100=False)
                    st_100 = cluster_boot_roi(rs, use_c100=True)
                    st_1c["roi_c100"] = st_100["roi"]
                    h7_out[fam][side_name][b] = st_1c

    # ========== H8: Kalshi vs devigged DraftKings at exact same line ==========
    print("Querying cbb_game_lines.sqlite3 (read-only) for H8...")
    dbp = ROOT / "data/raw/gap_capture/cbb_game_lines.sqlite3"
    con = sqlite3.connect(f"file:{dbp}?mode=ro", uri=True, timeout=10.0)
    # Build map source_event_id -> event_key
    ev_map_db = {}
    for ek, seid in con.execute(
        "SELECT event_key, source_event_id FROM game_events WHERE game_date >= '2026-12-01' AND game_date <= '2026-12-15'"
    ).fetchall():
        if seid:
            try:
                ev_map_db[int(seid)] = ek
            except ValueError:
                pass

    # Load observed_pregame DraftKings lines for those event_keys
    dk_lines = collections.defaultdict(list)  # (event_key, market) -> list of (fetched_dt, line, hp, ap, op, up)
    for ek, mkt, ln, hp, ap, op, up, fa in con.execute(
        """
        SELECT event_key, market, line, home_price, away_price, over_price, under_price, fetched_at
        FROM game_lines
        WHERE game_date >= '2026-12-01' AND game_date <= '2026-12-15'
          AND book_or_source = 'DraftKings'
          AND closing_status = 'observed_pregame'
        """
    ).fetchall():
        try:
            fdt = parse_ts(fa)
        except Exception:
            continue
        dk_lines[(ek, mkt)].append((fdt, ln, hp, ap, op, up))
    con.close()
    for k in dk_lines:
        dk_lines[k].sort(key=lambda x: x[0])

    h8_sides = {"YES": [], "NO": []}
    h8_by_mkt = collections.defaultdict(list)
    h8_counts = collections.Counter()

    for tk, (ob, yb, ya) in C.items():
        if tk not in outcomes:
            continue
        md = meta[tk]
        s = md["series"]
        if s not in ("KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"):
            continue
        ek = ev_map_db.get(md["game_id"])
        if not ek:
            h8_counts["no_dk_event"] += 1
            continue
        mkt = {"KXNCAAMBGAME": "moneyline", "KXNCAAMBSPREAD": "spread", "KXNCAAMBTOTAL": "total"}[s]
        snaps = dk_lines.get((ek, mkt), [])
        # Latest DK row with 0 <= (ob - fdt) <= 60 min
        best = None
        for row in snaps:
            dt_sec = (ob - row[0]).total_seconds()
            if 0.0 <= dt_sec <= 3600.0:
                best = row
            elif dt_sec < 0.0:
                break
        if best is None:
            h8_counts["no_dk_within_60m"] += 1
            continue
        _, ln, hp, ap, op, up = best
        y_out, side_ha, _ = outcomes[tk]

        dk_yes_q = dk_no_q = None
        if mkt == "moneyline":
            if hp is None or ap is None or side_ha is None:
                continue
            qh, qa = american_to_prob(float(hp)), american_to_prob(float(ap))
            dk_yes_q, dk_no_q = (qh, qa) if side_ha == 1 else (qa, qh)
        elif mkt == "spread":
            if ln is None or hp is None or ap is None or side_ha is None or md["strike"] is None:
                continue
            # Exact-line match: if ln < 0 (home fav), matches side_ha == 1 and strike == -ln
            # if ln > 0 (away fav), matches side_ha == -1 and strike == ln
            k_strike = float(md["strike"])
            if ln < 0 and side_ha == 1 and abs(k_strike - (-ln)) < 1e-6:
                qh, qa = american_to_prob(float(hp)), american_to_prob(float(ap))
                dk_yes_q, dk_no_q = qh, qa
            elif ln > 0 and side_ha == -1 and abs(k_strike - ln) < 1e-6:
                qh, qa = american_to_prob(float(hp)), american_to_prob(float(ap))
                dk_yes_q, dk_no_q = qa, qh
            else:
                continue
        elif mkt == "total":
            if ln is None or op is None or up is None or md["strike"] is None:
                continue
            if abs(float(md["strike"]) - float(ln)) > 1e-6:
                continue
            dk_yes_q, dk_no_q = american_to_prob(float(op)), american_to_prob(float(up))

        p_pow_y, p_pow_n = devig_power(dk_yes_q, dk_no_q)
        p_shi_y, p_shi_n = devig_shin(dk_yes_q, dk_no_q)
        p_pro_y, p_pro_n = devig_proportional(dk_yes_q, dk_no_q)
        if p_pow_y is None:
            continue
        h8_counts["matched_markets"] += 1

        for side_name, ask, hit, p_pow, p_shi, p_pro in [
            ("YES", ya, y_out, p_pow_y, p_shi_y, p_pro_y),
            ("NO", 1.0 - yb, 1 - y_out, p_pow_n, p_shi_n, p_pro_n),
        ]:
            if not (0.0 < ask < 1.0):
                continue
            c1 = ask + fee_1c(ask)
            c100 = ask + fee_c100(ask)
            rec = {
                "ticker": tk,
                "event": md["event"],
                "tip_ts": md["tip_ts"],
                "market": mkt,
                "ask": ask,
                "cost": c1,
                "cost_c100": c100,
                "hit": hit,
                "dk_pow": p_pow,
                "dk_shin": p_shi,
                "dk_prop": p_pro,
                "gap_pow": p_pow - c1,
                "gap_shin": p_shi - c1,
                "gap_prop": p_pro - c1,
            }
            h8_sides[side_name].append(rec)
            h8_by_mkt[(mkt, side_name)].append(rec)

    def summarize_h8(rows, gap_key="gap_pow", p_key="dk_pow"):
        v_rows = [r for r in rows if r[gap_key] >= 0.02 - 1e-12]
        c_rows = [r for r in rows if r[gap_key] <= -0.02 + 1e-12]
        return {
            "n_all": len(rows),
            "n_games_all": len({r["event"] for r in rows}),
            "dk_cal_hit_minus_p": round(float(np.mean([r["hit"] - r[p_key] for r in rows])), 5) if rows else None,
            "mean_gap": round(float(np.mean([r[gap_key] for r in rows])), 5) if rows else None,
            "rule_V": cluster_boot_roi(v_rows),
            "control": cluster_boot_roi(c_rows),
            "V_minus_control": paired_boot_diff(v_rows, c_rows),
        }

    h8_out = {
        "counts": dict(h8_counts),
        "power_primary": {
            "YES": summarize_h8(h8_sides["YES"], "gap_pow", "dk_pow"),
            "NO": summarize_h8(h8_sides["NO"], "gap_pow", "dk_pow"),
            "by_market": {
                f"{m}_{s}": summarize_h8(rs, "gap_pow", "dk_pow")
                for (m, s), rs in sorted(h8_by_mkt.items())
            },
        },
        "shin_diag": {
            "YES": summarize_h8(h8_sides["YES"], "gap_shin", "dk_shin"),
            "NO": summarize_h8(h8_sides["NO"], "gap_shin", "dk_shin"),
        },
        "prop_diag": {
            "YES": summarize_h8(h8_sides["YES"], "gap_prop", "dk_prop"),
            "NO": summarize_h8(h8_sides["NO"], "gap_prop", "dk_prop"),
        },
    }

    # ========== H4: Time-to-tip drift (E -> C) ==========
    h4_all_C = {"YES": [], "NO": []}
    h4_D = {"YES": [], "NO": []}
    h4_Ex = {"YES": [], "NO": []}
    h4_drift_fam = collections.defaultdict(list)
    h4_wide_E = []
    h4_narrow_E = []

    both_tks = sorted(set(E) & set(C))
    for tk in both_tks:
        if tk not in outcomes:
            continue
        (_, eb, ea) = E[tk]
        (_, cb, ca) = C[tk]
        mid_e_y = 0.5 * (eb + ea)
        mid_c_y = 0.5 * (cb + ca)
        drift_y = mid_c_y - mid_e_y
        md = meta[tk]
        h4_drift_fam[md["family"]].append(abs(drift_y))
        if (ea - eb) >= 0.06 - 1e-12:
            h4_wide_E.append(abs(drift_y))
        else:
            h4_narrow_E.append(abs(drift_y))

        y_out, _, _ = outcomes[tk]
        for side_name, ask_c, ask_e, drift, hit in [
            ("YES", ca, ea, drift_y, y_out),
            ("NO", 1.0 - cb, 1.0 - eb, -drift_y, 1 - y_out),
        ]:
            if 0.0 < ask_c < 1.0:
                b_c = bucket_of(ask_c)
                rec_c = {
                    "ticker": tk,
                    "event": md["event"],
                    "tip_ts": md["tip_ts"],
                    "family": md["family"],
                    "bucket": b_c,
                    "ask": ask_c,
                    "cost": ask_c + fee_1c(ask_c),
                    "cost_c100": ask_c + fee_c100(ask_c),
                    "hit": hit,
                    "drift": drift,
                }
                h4_all_C[side_name].append(rec_c)
                if drift >= 0.03 - 1e-12:
                    h4_D[side_name].append(rec_c)
            if drift >= 0.03 - 1e-12 and (0.0 < ask_e < 1.0):
                rec_e = {
                    "ticker": tk,
                    "event": md["event"],
                    "tip_ts": md["tip_ts"],
                    "family": md["family"],
                    "bucket": bucket_of(ask_c) if (0.0 < ask_c < 1.0) else "OUT",
                    "ask": ask_e,
                    "cost": ask_e + fee_1c(ask_e),
                    "cost_c100": ask_e + fee_c100(ask_e),
                    "hit": hit,
                    "drift": drift,
                }
                h4_Ex[side_name].append(rec_e)

    h4_out = {
        "n_markets_both_E_C_settled": sum(1 for tk in both_tks if tk in outcomes),
        "n_games_both_E_C_settled": len({meta[tk]["event"] for tk in both_tks if tk in outcomes}),
        "drift_by_family": {
            fam: {
                "n_markets": len(vals),
                "mean_abs_drift_c": round(100.0 * float(np.mean(vals)), 2),
                "share_ge_3c": round(float(np.mean([v >= 0.03 - 1e-12 for v in vals])), 4),
            }
            for fam, vals in sorted(h4_drift_fam.items())
        },
        "wide_vs_narrow_E": {
            "wide_ge_6c": {
                "n": len(h4_wide_E),
                "mean_abs_drift_c": round(100.0 * float(np.mean(h4_wide_E)), 2) if h4_wide_E else None,
                "share_ge_3c": round(float(np.mean([v >= 0.03 - 1e-12 for v in h4_wide_E])), 4) if h4_wide_E else None,
            },
            "narrow_lt_6c": {
                "n": len(h4_narrow_E),
                "mean_abs_drift_c": round(100.0 * float(np.mean(h4_narrow_E)), 2) if h4_narrow_E else None,
                "share_ge_3c": round(float(np.mean([v >= 0.03 - 1e-12 for v in h4_narrow_E])), 4) if h4_narrow_E else None,
            },
        },
        "sides": {},
    }

    for side_name in ["YES", "NO"]:
        by_b = {}
        for b, _, _ in BUCKETS:
            d_b = [r for r in h4_D[side_name] if r["bucket"] == b]
            c_b = [r for r in h4_all_C[side_name] if r["bucket"] == b]
            if d_b:
                by_b[b] = {
                    "D": cluster_boot_roi(d_b),
                    "all_C": cluster_boot_roi(c_b),
                    "D_minus_all_C": paired_boot_diff(d_b, c_b),
                }
        h4_out["sides"][side_name] = {
            "D_all": cluster_boot_roi(h4_D[side_name]),
            "all_C": cluster_boot_roi(h4_all_C[side_name]),
            "D_minus_all_C_pooled": paired_boot_diff(h4_D[side_name], h4_all_C[side_name]),
            "Ex_all": cluster_boot_roi(h4_Ex[side_name]),
            "Ex_minus_D": paired_boot_diff(h4_Ex[side_name], h4_D[side_name]),
            "by_bucket": by_b,
        }

    result = {
        "window_pt": "2026-12-01 to 2026-12-14",
        "run_at_utc": datetime.now(timezone.utc).isoformat(),
        "coverage": {
            "games_in_window": len(seen_games),
            "tickers_in_window": len(seen_tickers),
            "markets_with_C": len(C),
            "markets_with_E": len(E),
            "markets_with_both": len(both_tks),
            "settlements": dict(settle_stats),
            "kalshi_vs_espn_xcheck": dict(xcheck),
            "h7_one_sided_dropped": dict(h7_one_sided_dropped),
        },
        "H7": h7_out,
        "H8": h8_out,
        "H4": h4_out,
    }

    OUT_JSON.write_text(json.dumps(result, indent=1))
    print(f"Wrote {OUT_JSON}")

    # Concise console summary
    print("\n=== H7 POSITIVE OR BORDERLINE CELLS (ci_lo > -0.01 or roi > 0) ===")
    for fam in ["ALL", "GAME", "SPREAD/TOTAL", "1H", "TEAM TOTAL"]:
        for side_name in ["YES", "NO"]:
            for b, st in h7_out[fam][side_name].items():
                if st["roi"] > 0 or fam == "ALL":
                    print(f"  {fam:12s} {side_name:3s} {b:15s} n={st['n_sides']:5d} g={st['n_games']:3d} roi={st['roi']:+.4f} [{st['ci_lo']:+.4f},{st['ci_hi']:+.4f}] h1={st['half1_roi']} h2={st['half2_roi']} conf={st['conf']}")

    print("\n=== H8 (KALSHI vs DK POWER DEVIG) ===")
    for s in ["YES", "NO"]:
        x = h8_out["power_primary"][s]
        print(f"  {s}: n={x['n_all']} g={x['n_games_all']} dk_cal={x['dk_cal_hit_minus_p']} V={x['rule_V']} ctrl={x['control']} diff={x['V_minus_control']}")

    print("\n=== H4 (DRIFT E->C) ===")
    for s in ["YES", "NO"]:
        x = h4_out["sides"][s]
        print(f"  {s}: D={x['D_all']}")
        print(f"  {s}: Ex={x['Ex_all']}")
        print(f"  {s}: D-allC={x['D_minus_all_C_pooled']}")
        print(f"  {s}: Ex-D={x['Ex_minus_D']}")


if __name__ == "__main__":
    main()
