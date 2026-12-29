#!/usr/bin/env python3
"""Scout #395: First live price-side check of #393/#394 on Kalshi KXNBASPREAD and KXNBATOTAL ladders.
Read-only: fetches public Kalshi open markets and scores 0.70-0.93 legs against 2026-27 NBA empirical residuals
from data/raw/nba_v2/summary/*.json (exploratory, single snapshot).
"""
import datetime as dt
import glob
import json
import math
import os
import urllib.request
import numpy as np

BASE = "/workspace/master-betting"
SNAP_PATH = os.path.join(BASE, "research/web_scout/scout395_kalshi_nba_rungs_snapshot.json")


def fetch_all(series):
    out, cur = [], ""
    for _ in range(10):
        url = f"https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker={series}&status=open&limit=200"
        if cur:
            url += f"&cursor={cur}"
        req = urllib.request.Request(url, headers={"User-Agent": "scout395/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            j = json.loads(resp.read().decode())
        out.extend(j.get("markets", []))
        cur = j.get("cursor") or ""
        if not cur:
            break
    return out


def fetch_series(series):
    url = f"https://api.elections.kalshi.com/trade-api/v2/series/{series}"
    req = urllib.request.Request(url, headers={"User-Agent": "scout395/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode()).get("series", {})


def p_val(m, k):
    v = m.get(k + "_dollars")
    if v is not None:
        return float(v)
    v = m.get(k)
    return float(v) / 100.0 if v is not None else 0.0


def inv_norm(p):
    lo, hi = -6.0, 6.0
    for _ in range(44):
        mid = 0.5 * (lo + hi)
        if 0.5 * (1.0 + math.erf(mid / math.sqrt(2.0))) < p:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def fee_taker(p):
    # Kalshi quadratic_with_maker_fees: taker 0.07 * p * (1-p), rounded up to centicent ($0.0001)
    return math.ceil(0.07 * p * (1.0 - p) * 10000.0) / 10000.0


def fee_maker(p):
    # Kalshi quadratic_with_maker_fees: maker 0.0175 * p * (1-p), rounded up to centicent ($0.0001)
    return math.ceil(0.0175 * p * (1.0 - p) * 10000.0) / 10000.0


def load_empirical():
    sp_rows, tot_rows = [], []
    for f in sorted(glob.glob(os.path.join(BASE, "data/raw/nba_v2/summary/*.json"))):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        comp = d.get("header", {}).get("competitions", [{}])[0]
        if not comp.get("status", {}).get("type", {}).get("completed"):
            continue
        cs = {c["homeAway"]: c for c in comp.get("competitors", [])}
        pc = (d.get("pickcenter") or [{}])[0]
        if "home" not in cs or "away" not in cs:
            continue
        hs, as_ = float(cs["home"]["score"]), float(cs["away"]["score"])
        date = comp.get("date", "")[:10]
        if pc.get("spread") is not None:
            sp = float(pc["spread"])  # home spread (negative = home fav)
            hm = hs - as_
            if abs(sp) > 0:
                fres = (hm + sp) if sp < 0 else -(hm + sp)
                sp_rows.append((fres, abs(sp), date))
        if pc.get("overUnder") is not None:
            ou = float(pc["overUnder"])
            tot_rows.append(((hs + as_) - ou, ou, date))
    return sp_rows, tot_rows


def main():
    ts_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    sp_rows, tot_rows = load_empirical()
    fres = np.array([r[0] for r in sp_rows])
    asp = np.array([r[1] for r in sp_rows])
    tres = np.array([r[0] for r in tot_rows])

    print(f"snapshot_utc {ts_utc}")
    print(
        f"empirical_2026_27 spread n={len(fres)} dates={min(r[2] for r in sp_rows)}..{max(r[2] for r in sp_rows)} "
        f"mean={fres.mean():+.2f} sd={fres.std():.2f} | "
        f"bkt <=4.5 n={(asp<=4.5).sum()} sd={fres[asp<=4.5].std():.2f}; "
        f"5-8.5 n={((asp>4.5)&(asp<9)).sum()} sd={fres[(asp>4.5)&(asp<9)].std():.2f}; "
        f">=9 n={(asp>=9).sum()} sd={fres[asp>=9].std():.2f}"
    )
    print(
        f"empirical_2026_27 total  n={len(tres)} dates={min(r[2] for r in tot_rows)}..{max(r[2] for r in tot_rows)} "
        f"mean={tres.mean():+.2f} sd={tres.std():.2f}"
    )

    s_sp_meta = fetch_series("KXNBASPREAD")
    s_tot_meta = fetch_series("KXNBATOTAL")
    sp_mkts = fetch_all("KXNBASPREAD")
    tot_mkts = fetch_all("KXNBATOTAL")

    # Save compact snapshot for read-only verification
    def slim(m):
        return {
            "ticker": m.get("ticker"),
            "event_ticker": m.get("event_ticker"),
            "title": m.get("title"),
            "floor_strike": m.get("floor_strike"),
            "yes_bid_dollars": m.get("yes_bid_dollars"),
            "yes_ask_dollars": m.get("yes_ask_dollars"),
            "no_bid_dollars": m.get("no_bid_dollars"),
            "no_ask_dollars": m.get("no_ask_dollars"),
        }

    with open(SNAP_PATH, "w") as fh:
        json.dump(
            {
                "snapshot_utc": ts_utc,
                "series_meta": {
                    "KXNBASPREAD": {"fee_type": s_sp_meta.get("fee_type"), "fee_multiplier": s_sp_meta.get("fee_multiplier")},
                    "KXNBATOTAL": {"fee_type": s_tot_meta.get("fee_type"), "fee_multiplier": s_tot_meta.get("fee_multiplier")},
                },
                "KXNBASPREAD": [slim(m) for m in sp_mkts],
                "KXNBATOTAL": [slim(m) for m in tot_mkts],
            },
            fh,
            indent=2,
        )

    print(
        f"series_fees KXNBASPREAD={s_sp_meta.get('fee_type')} (mult {s_sp_meta.get('fee_multiplier')}) | "
        f"KXNBATOTAL={s_tot_meta.get('fee_type')} (mult {s_tot_meta.get('fee_multiplier')})"
    )

    # --- KXNBASPREAD ---
    by_ev = {}
    for m in sp_mkts:
        by_ev.setdefault(m["event_ticker"], []).append(m)

    print(f"\n=== KXNBASPREAD ({len(sp_mkts)} markets, {len(by_ev)} events) ===")
    ev_fits = {}
    for ev, mkts in sorted(by_ev.items()):
        teams = sorted(set(m["ticker"].split("-")[-1].rstrip("0123456789") for m in mkts))
        if len(teams) != 2:
            continue
        t0, t1 = teams
        pts = []
        for m in mkts:
            yb, ya = p_val(m, "yes_bid"), p_val(m, "yes_ask")
            if yb <= 0 or ya >= 1 or ya <= yb:
                continue
            mid = 0.5 * (yb + ya)
            if not (0.08 <= mid <= 0.92):
                continue
            k = float(m["floor_strike"])
            t = m["ticker"].split("-")[-1].rstrip("0123456789")
            pts.append((k if t == t0 else -k, mid if t == t0 else 1.0 - mid, ya - yb))
        if len(pts) < 4:
            continue
        xs = np.array([p[0] for p in pts])
        zs = np.array([inv_norm(p[1]) for p in pts])
        slope, intercept = np.polyfit(zs, xs, 1)
        mu, sig = float(intercept), float(-slope)
        fav = t0 if mu >= 0 else t1
        fav_spr = abs(mu)
        avg_ba = float(np.mean([p[2] for p in pts]))
        day = "26DEC17" if "26DEC17" in ev else "26DEC18"
        ev_fits[ev] = (t0, t1, mu, sig, fav, fav_spr, avg_ba, day)
        print(f"  {ev}: day={day} fav={fav} spr={fav_spr:5.2f} implied_sigma={sig:5.2f} n_pts={len(pts):2d} avg_ba={avg_ba*100:4.1f}c")

    # Implied sigma vs |spread| slope (all events and non-thin avg_ba < 10c)
    all_spr = np.array([v[5] for v in ev_fits.values()])
    all_sig = np.array([v[3] for v in ev_fits.values()])
    nt_mask = np.array([v[6] < 0.10 for v in ev_fits.values()])
    b_all, a_all = np.polyfit(all_spr, all_sig, 1)
    b_nt, a_nt = np.polyfit(all_spr[nt_mask], all_sig[nt_mask], 1)
    r_all = float(np.corrcoef(all_spr, all_sig)[0, 1])
    r_nt = float(np.corrcoef(all_spr[nt_mask], all_sig[nt_mask])[0, 1])
    print(f"  sigma_vs_spread_all (n={len(all_spr)}): sigma = {a_all:.2f} {b_all:+.3f}*|spr| (r={r_all:+.3f})")
    print(f"  sigma_vs_spread_nonthin_ba<10c (n={int(nt_mask.sum())}): sigma = {a_nt:.2f} {b_nt:+.3f}*|spr| (r={r_nt:+.3f})")

    sp_legs = []
    for ev, (t0, t1, mu, sig, fav, fav_spr, avg_ba, day) in ev_fits.items():
        if fav_spr <= 4.5:
            b_fres, b_lab = fres[asp <= 4.5], "<=4.5"
        elif fav_spr < 9.0:
            b_fres, b_lab = fres[(asp > 4.5) & (asp < 9.0)], "5-8.5"
        else:
            b_fres, b_lab = fres[asp >= 9.0], ">=9"
        for m in by_ev[ev]:
            yb, ya, nb, na = p_val(m, "yes_bid"), p_val(m, "yes_ask"), p_val(m, "no_bid"), p_val(m, "no_ask")
            if yb <= 0 or ya >= 1 or nb <= 0 or na >= 1:
                continue
            k = float(m["floor_strike"])
            t = m["ticker"].split("-")[-1].rstrip("0123456789")
            for side, bid, ask in [("YES", yb, ya), ("NO", nb, na)]:
                mid = 0.5 * (bid + ask)
                if not (0.70 <= mid <= 0.93):
                    continue
                if t == fav:
                    if side == "YES":
                        lt = "fav_minus"
                        p_all = float(np.mean(fres > (k - fav_spr)))
                        p_bkt = float(np.mean(b_fres > (k - fav_spr)))
                    else:
                        lt = "dog_plus"
                        p_all = float(np.mean(fres < (k - fav_spr)))
                        p_bkt = float(np.mean(b_fres < (k - fav_spr)))
                else:
                    if side == "YES":
                        lt = "dog_minus"
                        p_all = float(np.mean(fres < (-k - fav_spr)))
                        p_bkt = float(np.mean(b_fres < (-k - fav_spr)))
                    else:
                        lt = "fav_plus"
                        p_all = float(np.mean(fres > (-k - fav_spr)))
                        p_bkt = float(np.mean(b_fres > (-k - fav_spr)))
                sp_legs.append((ev, day, b_lab, lt, k, bid, mid, ask, fee_taker(ask), fee_maker(bid), p_all, p_bkt))

    def summarize_legs(name, rows):
        if not rows:
            return
        mids = np.mean([r[6] for r in rows])
        ba = np.mean([r[7] - r[5] for r in rows])
        p_all = np.mean([r[10] for r in rows])
        p_bkt = np.mean([r[11] for r in rows])
        ev_ask_all = np.mean([r[10] - r[7] - r[8] for r in rows])
        ev_ask_bkt = np.mean([r[11] - r[7] - r[8] for r in rows])
        ev_bid_all = np.mean([r[10] - r[5] - r[9] for r in rows])
        ev_bid_bkt = np.mean([r[11] - r[5] - r[9] for r in rows])
        pos_all = sum(1 for r in rows if (r[10] - r[7] - r[8]) > 0)
        pos_bkt = sum(1 for r in rows if (r[11] - r[7] - r[8]) > 0)
        print(
            f"  {name:14s} n={len(rows):3d} ba={ba*100:4.2f}c mid={mids:.3f} | "
            f"emp_all={p_all:.3f} ({(p_all-mids)*100:+.2f}pp) ask+fee={ev_ask_all*100:+.2f}c (pos {pos_all}/{len(rows)}) bid+mkr={ev_bid_all*100:+.2f}c | "
            f"emp_bkt={p_bkt:.3f} ({(p_bkt-mids)*100:+.2f}pp) ask+fee={ev_ask_bkt*100:+.2f}c (pos {pos_bkt}/{len(rows)}) bid+mkr={ev_bid_bkt*100:+.2f}c"
        )

    print(f"\nKXNBASPREAD 0.70-0.93 legs (total n={len(sp_legs)}):")
    summarize_legs("ALL", sp_legs)
    for d in ["26DEC17", "26DEC18"]:
        summarize_legs(d, [r for r in sp_legs if r[1] == d])
    for lt in ["fav_minus", "fav_plus", "dog_plus", "dog_minus"]:
        summarize_legs(lt, [r for r in sp_legs if r[3] == lt])
    for bl in ["<=4.5", "5-8.5", ">=9"]:
        summarize_legs("spr_" + bl, [r for r in sp_legs if r[2] == bl])

    # --- KXNBATOTAL ---
    t_by_ev = {}
    for m in tot_mkts:
        t_by_ev.setdefault(m["event_ticker"], []).append(m)

    print(f"\n=== KXNBATOTAL ({len(tot_mkts)} markets, {len(t_by_ev)} events) ===")
    t_legs = []
    t_fits = {}
    for ev, mkts in sorted(t_by_ev.items()):
        pts = []
        for m in mkts:
            yb, ya = p_val(m, "yes_bid"), p_val(m, "yes_ask")
            if yb <= 0 or ya >= 1 or ya <= yb:
                continue
            mid = 0.5 * (yb + ya)
            if not (0.08 <= mid <= 0.92):
                continue
            pts.append((float(m["floor_strike"]), mid, ya - yb))
        if len(pts) < 4:
            continue
        xs = np.array([p[0] for p in pts])
        zs = np.array([inv_norm(p[1]) for p in pts])
        slope, intercept = np.polyfit(zs, xs, 1)
        mu, sig = float(intercept), float(-slope)
        avg_ba = float(np.mean([p[2] for p in pts]))
        day = "26DEC17" if "26DEC17" in ev else "26DEC18"
        t_fits[ev] = (mu, sig, avg_ba, day)
        print(f"  {ev}: day={day} median={mu:6.2f} implied_sigma={sig:5.2f} n_pts={len(pts):2d} avg_ba={avg_ba*100:4.1f}c")
        for m in mkts:
            yb, ya, nb, na = p_val(m, "yes_bid"), p_val(m, "yes_ask"), p_val(m, "no_bid"), p_val(m, "no_ask")
            if yb <= 0 or ya >= 1 or nb <= 0 or na >= 1:
                continue
            k = float(m["floor_strike"])
            for side, bid, ask in [("OVER", yb, ya), ("UNDER", nb, na)]:
                mid = 0.5 * (bid + ask)
                if not (0.70 <= mid <= 0.93):
                    continue
                p_all = float(np.mean(tres > (k - mu))) if side == "OVER" else float(np.mean(tres < (k - mu)))
                t_legs.append((ev, day, "all", side, k, bid, mid, ask, fee_taker(ask), fee_maker(bid), p_all, p_all))

    dec17_tsig = np.mean([v[1] for v in t_fits.values() if v[3] == "26DEC17"])
    dec18_tsig = np.mean([v[1] for v in t_fits.values() if v[3] == "26DEC18"])
    dec18_tsig_nt = np.mean([v[1] for v in t_fits.values() if v[3] == "26DEC18" and v[2] < 0.10])
    print(f"  avg_implied_sigma: 26DEC17={dec17_tsig:.2f} | 26DEC18_all={dec18_tsig:.2f} | 26DEC18_nonthin={dec18_tsig_nt:.2f} | emp_sd={tres.std():.2f}")

    print(f"\nKXNBATOTAL 0.70-0.93 legs (total n={len(t_legs)}):")
    summarize_legs("ALL", t_legs)
    for d in ["26DEC17", "26DEC18"]:
        summarize_legs(d, [r for r in t_legs if r[1] == d])
    for s in ["OVER", "UNDER"]:
        summarize_legs(s, [r for r in t_legs if r[3] == s])


if __name__ == "__main__":
    main()
