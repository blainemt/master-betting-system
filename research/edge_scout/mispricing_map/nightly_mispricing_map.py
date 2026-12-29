#!/usr/bin/env python3
"""Nightly full-board mispricing map (Edge Scout, CoS-095A). Zero AI credits.

Reads ONLY safe, non-live copies:
  A) pick_log export: newest research/daily_grading_*/dabble_snapshot/pick_log_snapshot.json.gz
     (written by scripts/daily_dabble_*.py from master.db read-only; player props only,
     venue in Dabble/Kalshi, player IS NOT NULL). Selection over/under.
  B) Kalshi forward tracker: research/forward_tracker/log.jsonl (pre-tip snapshots with
     ticker, side yes/no, ask) joined to research/forward_tracker/results.jsonl (Kalshi settlement).
Never opens master.db, snapshots.db, odds_hist.db or pm.db.

Slices: board x side (YES/NO) x protection (*PROT/STD) x stat family x ask band.
Windows: latest graded night, rolling 7 graded nights, full cumulative (season-to-date).
Outputs (same folder): daily_<graded night>.md/.json, ROLLING_LEADERBOARD.md/.json.
"""
import argparse, glob, json, math, os, sys, time, traceback
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo

import duckdb
import numpy as np

PT = ZoneInfo("America/Los_Angeles")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
BOOT = 1000
MIN_RANK_N = 30
MIN_RANK_GAMES = 5
BANDS = [(0.0, 0.10), (0.10, 0.20), (0.20, 0.30), (0.30, 0.40), (0.40, 0.50),
         (0.50, 0.60), (0.60, 0.70), (0.70, 0.80), (0.80, 0.85), (0.85, 0.90),
         (0.90, 0.95), (0.95, 1.0001)]


def band_of(a):
    if a is None or not (0 < a < 1):
        return "no_price"
    for lo, hi in BANDS:
        if lo <= a < hi:
            return f"{lo:.2f}-{min(hi, 1.0):.2f}"
    return "no_price"


def fee_kalshi(p):
    # Kalshi taker fee per contract, rounded up to the next centicent.
    return math.ceil(round(0.07 * p * (1 - p) * 10000, 6)) / 10000


def wilson(k, n, z=1.959964):
    if n == 0:
        return (None, None)
    ph = k / n
    d = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / d
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def american_to_prob(x):
    if x is None:
        return None
    if x >= 100:
        return 100.0 / (x + 100.0)
    if x <= -100:
        return -x / (-x + 100.0)
    return None  # not valid American odds


def family_picklog(market):
    m = (market or "").replace("PROP:player_", "").replace("PROP:", "")
    return {"points_rebounds_assists": "pts+reb+ast", "points_rebounds": "pts+reb",
            "points_assists": "pts+ast", "rebounds_assists": "reb+ast"}.get(m, m)


FT_FAM = {"PTS": "points", "REB": "rebounds", "AST": "assists", "3PT": "threes", "PRA": "pts+reb+ast",
          "STL": "steals", "BLK": "blocks", "GOAL": "goals", "GAME": "moneyline", "SPREAD": "spread",
          "TOTAL": "total", "TEAMTOTAL": "team_total", "REC": "receptions", "RECYDS": "reception_yds",
          "RSHYDS": "rush_yds", "PASSYDS": "pass_yds", "TD": "touchdowns"}


def series_family_prot(ticker):
    s = (ticker or "").split("-")[0].upper()
    prot = s.endswith("PROT")
    if prot:
        s = s[:-4]
    for p in ("KXNCAAMB", "KXNCAAF", "KXWNBA", "KXNBA", "KXNHL", "KXNFL", "KXMLB"):
        if s.startswith(p):
            s = s[len(p):]
            break
    return FT_FAM.get(s, s.lower() or "unknown"), prot


def load_picklog(con, notes):
    snaps = sorted(glob.glob(os.path.join(ROOT, "research", "daily_grading_*", "dabble_snapshot", "pick_log_snapshot.json.gz")))
    if not snaps:
        notes.append("pick_log export missing: no research/daily_grading_*/dabble_snapshot/pick_log_snapshot.json.gz")
        return [], None
    path = snaps[-1]
    rel = os.path.relpath(path, ROOT)
    src = f"read_json('{path}', format='array', maximum_object_size=20000000)"
    rows = con.execute(f"""
        with g as (
          select id, game_date, event_id, league, player, market, lower(selection) sel, line, venue,
                 venue_price, flags, shown_at, start_utc, result
          from {src} where result in ('win','loss') and game_date is not null
        ), d as (
          select *, row_number() over (
            partition by event_id, coalesce(player,''), market, sel, coalesce(line,-999), venue
            order by case when start_utc is null or shown_at <= start_utc then 0 else 1 end, shown_at desc, id desc) rn
          from g)
        select game_date, event_id, league, market, sel, venue, venue_price, flags, result,
               (select count(*) from g) raw_n
        from d where rn = 1""").fetchall()
    out = []
    raw_n = rows[0][9] if rows else 0
    stats = {"raw_graded_rows": raw_n, "dedup_rows": len(rows), "no_price": 0, "invalid_price": 0}
    for gd, ev, lg, mk, sel, venue, vp, flags, res, _ in rows:
        side = {"over": "YES", "under": "NO", "yes": "YES", "no": "NO"}.get(sel)
        if side is None:
            continue
        if venue == "Kalshi":
            ask = vp if (vp is not None and 0 < vp < 1) else None
            fee_kind = "kalshi"
        else:
            ask = american_to_prob(vp) if vp is not None else None
            fee_kind = "none"
        if vp is None:
            stats["no_price"] += 1
        elif ask is None:
            stats["invalid_price"] += 1
        tick = None
        if flags and "kalshi_ticker=" in flags:
            tick = flags.split("kalshi_ticker=", 1)[1].split('"')[0].strip()
        if tick:
            _, prot = series_family_prot(tick)
            prot_lab = "*PROT" if prot else "STD"
        elif venue == "Kalshi":
            prot_lab = "STD(no ticker)"
        else:
            prot_lab = "STD(Dabble)"
        out.append(dict(board=f"pick_log:{venue}", d=gd, game=str(ev), league=(lg or "").lower(), side=side,
                        prot=prot_lab, fam=family_picklog(mk), ask=ask, hit=1 if res == "win" else 0,
                        fee_kind=fee_kind))
    notes.append("pick_log export scope: scripts/daily_dabble snapshot selects venue in (Dabble, Kalshi) AND player IS NOT NULL, so game lines (spread/total/ML) are absent; rows are player props. Repeated snapshots of the same leg are deduped to one row (latest pre-start shown_at).")
    notes.append("*PROT: zero rows in either safe source carry a ticker series ending in PROT, so the *PROT vs STD split cannot be evaluated from these copies; *PROT legs appear in placed Kalshi combo receipts (data/real_kalshi_combos.jsonl), which are tickets, not the full board.")
    notes.append(f"pick_log export used: {rel} (mtime {datetime.fromtimestamp(os.path.getmtime(path), PT):%Y-%m-%d %H:%M} PT)")
    return out, dict(path=rel, **stats)


def load_forward(con, notes):
    log = os.path.join(ROOT, "research", "forward_tracker", "log.jsonl")
    res = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
    if not (os.path.exists(log) and os.path.exists(res)):
        notes.append("forward tracker files missing")
        return [], None
    rows = con.execute(f"""
        with ft as (select * from read_json_auto('{log}', format='newline_delimited', ignore_errors=true, maximum_object_size=20000000)),
        r as (select ticker, arg_max(result, fetched_at) result from read_json_auto('{res}', format='newline_delimited', ignore_errors=true) group by 1),
        last as (select *, row_number() over (partition by leg order by logged_at desc) rn from ft where logged_at < tip)
        select cast(tip at time zone 'America/Los_Angeles' as date) d, game_id, sport, ticker, lower(side) side, ask, r.result
        from last left join r using(ticker) where rn = 1""").fetchall()
    out = []
    ungraded = 0
    per_day_ungraded = {}
    for d, gid, sport, tick, side, ask, result in rows:
        if result not in ("yes", "no") or side not in ("yes", "no"):
            ungraded += 1
            per_day_ungraded[str(d)] = per_day_ungraded.get(str(d), 0) + 1
            continue
        fam, prot = series_family_prot(tick)
        out.append(dict(board="forward_tracker:Kalshi", d=d, game=str(gid), league=(sport or "").lower(),
                        side=side.upper(), prot="*PROT" if prot else "STD", fam=fam,
                        ask=ask if (ask is not None and 0 < ask < 1) else None,
                        hit=1 if result == side else 0, fee_kind="kalshi"))
    notes.append("forward tracker used: research/forward_tracker/log.jsonl (last pre-tip snapshot per leg) + results.jsonl")
    return out, dict(legs=len(rows), graded=len(out), ungraded_or_void=ungraded,
                     ungraded_by_day_tail=dict(sorted(per_day_ungraded.items())[-5:]))


def metrics(rows):
    pr = [r for r in rows if r["ask"] is not None]
    n = len(rows)
    games = len({r["game"] for r in rows})
    hits = sum(r["hit"] for r in rows)
    m = dict(n=n, games=games, dates=len({r["d"] for r in rows}), hits=hits,
             hit=hits / n if n else None, n_priced=len(pr))
    wl, wh = wilson(hits, n)
    m["wilson95_hit"] = [wl, wh]
    if pr:
        npn = len(pr)
        ph = sum(r["hit"] for r in pr) / npn
        ask = sum(r["ask"] for r in pr) / npn
        pnl = []
        cost = []
        for r in pr:
            f = fee_kalshi(r["ask"]) if r["fee_kind"] == "kalshi" else 0.0
            pnl.append(r["hit"] - r["ask"] - f)
            cost.append(r["ask"] + f)
        m.update(hit_priced=ph, mean_ask=ask, hit_minus_ask=ph - ask,
                 mean_fee=sum(c - r["ask"] for c, r in zip(cost, pr)) / npn,
                 roi_net=sum(pnl) / sum(cost) if sum(cost) else None,
                 pnl_per_contract=sum(pnl) / npn)
    return m, pr


def add_boot(m, pr, rng):
    if len(pr) < MIN_RANK_N:
        return
    gids = {}
    for r in pr:
        f = fee_kalshi(r["ask"]) if r["fee_kind"] == "kalshi" else 0.0
        a = gids.setdefault(r["game"], [0.0, 0.0, 0.0, 0.0, 0.0])
        a[0] += 1; a[1] += r["hit"]; a[2] += r["ask"]; a[3] += r["hit"] - r["ask"] - f; a[4] += r["ask"] + f
    arr = np.array(list(gids.values()))
    G = len(arr)
    m["boot_games"] = G
    if G < 2:
        m["boot95_hit_minus_ask"] = None
        m["boot95_roi_net"] = None
        return
    idx = rng.integers(0, G, size=(BOOT, G))
    s = arr[idx].sum(axis=1)
    hma = (s[:, 1] - s[:, 2]) / s[:, 0]
    roi = s[:, 3] / s[:, 4]
    m["boot95_hit_minus_ask"] = [float(np.percentile(hma, 2.5)), float(np.percentile(hma, 97.5))]
    m["boot95_roi_net"] = [float(np.percentile(roi, 2.5)), float(np.percentile(roi, 97.5))]


SLICERS = {
    "board": lambda r: (r["board"],),
    "board|side": lambda r: (r["board"], r["side"]),
    "board|prot": lambda r: (r["board"], r["prot"]),
    "board|family": lambda r: (r["board"], r["league"], r["fam"]),
    "board|ask_band": lambda r: (r["board"], band_of(r["ask"])),
    "board|side|prot": lambda r: (r["board"], r["side"], r["prot"]),
    "board|side|family": lambda r: (r["board"], r["side"], r["league"], r["fam"]),
    "board|side|ask_band": lambda r: (r["board"], r["side"], band_of(r["ask"])),
    "board|prot|ask_band": lambda r: (r["board"], r["prot"], band_of(r["ask"])),
    "board|side|prot|family|ask_band": lambda r: (r["board"], r["side"], r["prot"], r["league"], r["fam"], band_of(r["ask"])),
}
FINE = "board|side|prot|family|ask_band"


def build_slices(rows, rng):
    out = {}
    for name, fn in SLICERS.items():
        groups = {}
        for r in rows:
            groups.setdefault(" | ".join(fn(r)), []).append(r)
        lst = []
        for k, g in groups.items():
            m, pr = metrics(g)
            add_boot(m, pr, rng)
            m["slice"] = k
            lst.append(m)
        lst.sort(key=lambda m: (-(m.get("roi_net") if m.get("roi_net") is not None else -9), -m["n"]))
        out[name] = lst
    return out


def fmt(x, pct=False, sign=False):
    if x is None:
        return "n/a"
    if pct:
        return f"{x*100:.1f}%"
    return f"{x:+.3f}" if sign else f"{x:.3f}"


def ci(v):
    if not v or v[0] is None:
        return "n/a"
    return f"[{v[0]:+.3f}, {v[1]:+.3f}]"


def table(lst, limit=None):
    lines = ["| slice | n | games | dates | hit | mean ask | hit-ask | ROI net | Wilson95 hit | boot95 hit-ask (game) | boot95 ROI (game) |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in (lst[:limit] if limit else lst):
        lines.append(f"| {m['slice']} | {m['n']} | {m['games']} | {m['dates']} | {fmt(m['hit'], pct=True)} | "
                     f"{fmt(m.get('mean_ask'))} | {fmt(m.get('hit_minus_ask'), sign=True)} | {fmt(m.get('roi_net'), pct=True)} | "
                     f"[{m['wilson95_hit'][0]:.3f}, {m['wilson95_hit'][1]:.3f}] | "
                     f"{ci(m.get('boot95_hit_minus_ask'))} | {ci(m.get('boot95_roi_net'))} |")
    return lines


def rankable(lst):
    return [m for m in lst if m["n_priced"] >= MIN_RANK_N and m["games"] >= MIN_RANK_GAMES and m.get("roi_net") is not None]


def jdefault(o):
    if isinstance(o, (date, datetime)):
        return o.isoformat()
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    return str(o)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=HERE)
    args = ap.parse_args()
    t0 = time.time()
    now = datetime.now(PT)
    notes, status = [], []
    rng = np.random.default_rng(20261226)
    con = duckdb.connect()
    con.execute("SET memory_limit='700MB'")
    con.execute("SET threads=2")
    rows = []
    srcinfo = {}
    for name, fn in (("pick_log", load_picklog), ("forward_tracker", load_forward)):
        try:
            r, info = fn(con, notes)
            rows += r
            srcinfo[name] = info
        except Exception as e:
            status.append(f"{name} load failed: {type(e).__name__}: {e}")
            traceback.print_exc()
    os.makedirs(args.out, exist_ok=True)
    if not rows:
        status.append("No graded rows available from any safe source.")
    graded_dates = sorted({r["d"] for r in rows})
    latest = graded_dates[-1] if graded_dates else None
    windows = {}
    if latest:
        last7 = set(graded_dates[-7:])
        windows = {
            "latest_night": [r for r in rows if r["d"] == latest],
            "rolling_7_graded_nights": [r for r in rows if r["d"] in last7],
            "full_cumulative": list(rows),
        }
    result = dict(generated_pt=now.isoformat(timespec="seconds"), latest_graded_night=str(latest) if latest else None,
                  sources=srcinfo, notes=notes, status=status, live_db_contact="none",
                  date_range=[str(graded_dates[0]), str(graded_dates[-1])] if graded_dates else None,
                  graded_nights=len(graded_dates), windows={})
    per_day = {}
    for r in rows:
        k = (str(r["d"]), r["board"])
        per_day[k] = per_day.get(k, 0) + 1
    result["rows_by_day_board_tail"] = {f"{d} {b}": n for (d, b), n in sorted(per_day.items())[-30:]}
    result["prot_counts"] = {}
    for r in rows:
        k = f"{r['board']} {r['prot']}"
        result["prot_counts"][k] = result["prot_counts"].get(k, 0) + 1
    for w, wr in windows.items():
        sl = build_slices(wr, rng)
        fine = rankable(sl[FINE])
        top = sorted(fine, key=lambda m: -m["roi_net"])[:15]
        bot = sorted(fine, key=lambda m: m["roi_net"])[:15]
        result["windows"][w] = dict(n=len(wr), dates=sorted({str(r["d"]) for r in wr}), slices=sl,
                                   top_positive_ev=top, worst_negative_ev=bot)
    result["runtime_sec"] = round(time.time() - t0, 2)

    day = str(latest) if latest else now.date().isoformat()
    with open(os.path.join(args.out, f"daily_{day}.json"), "w") as f:
        json.dump(result, f, indent=1, default=jdefault)
    with open(os.path.join(args.out, "ROLLING_LEADERBOARD.json"), "w") as f:
        json.dump(result, f, indent=1, default=jdefault)

    def render(title):
        L = [f"# {title}", "",
             f"Generated {now:%Y-%m-%d %H:%M} PT by nightly_mispricing_map.py (zero AI credits). Live DB contact: none.", "",
             f"Latest graded night: **{latest}**. Graded date range: {result['date_range']}. Graded nights: {len(graded_dates)}.", ""]
        L += ["## Sources"] + [f"- {n}" for n in notes]
        L += [f"- {k}: {json.dumps(v, default=jdefault)}" for k, v in srcinfo.items()]
        if status:
            L += ["", "## Status"] + [f"- {s}" for s in status]
        L += ["", "## *PROT vs STD", "",
              "*PROT = Kalshi Protected Picks series, detected from the ticker series suffix `PROT` (e.g. KXNBAPTSPROT). "
              "pick_log export rows carry a ticker only when flags contain `kalshi_ticker=`; Kalshi rows without a ticker are labelled `STD(no ticker)`. "
              "Dabble rows have no PROT concept and are labelled `STD(Dabble)`.", ""]
        L += [f"- {k}: {v}" for k, v in sorted(result["prot_counts"].items())]
        L += ["", "## Definitions", "",
              "- Side: pick_log `over` -> YES, `under` -> NO; forward tracker uses its yes/no side.",
              "- Ask: Kalshi venue_price / forward-tracker ask (probability). Dabble venue_price is American odds converted to implied probability (vig included).",
              "- Fee: Kalshi taker fee ceil_centicent(0.07*P*(1-P)) on Kalshi boards; Dabble rows carry no Kalshi fee (payout/multiplier vig not modelled).",
              "- ROI net = sum(hit - ask - fee) / sum(ask + fee). Bootstrap: 1000 game-clustered resamples, slices with >= 30 priced legs.",
              f"- Ranking filter: >= {MIN_RANK_N} priced legs and >= {MIN_RANK_GAMES} games. Rankings are descriptive, not a pass/fail verdict; many slices are compared, so top slices need fresh OOS confirmation.",
              "- Full-season rule (Blaine, Dec 16): the full cumulative window is the primary view; the latest night is a forward execution check only.", ""]
        L += ["## Rows by day and board (tail)", ""] + [f"- {k}: {v}" for k, v in result["rows_by_day_board_tail"].items()]
        for w, wd in result["windows"].items():
            L += ["", f"## Window: {w} (n={wd['n']}, {wd['dates'][0]} to {wd['dates'][-1]})"]
            for s in ("board", "board|side", "board|prot", "board|side|prot", "board|family", "board|ask_band", "board|side|ask_band"):
                L += ["", f"### {s}", ""] + table(wd["slices"][s])
            L += ["", "### Top positive-EV candidate slices (side x prot x family x ask band)", ""] + table(wd["top_positive_ev"])
            L += ["", "### Worst negative-EV slices (side x prot x family x ask band)", ""] + table(wd["worst_negative_ev"])
        return "\n".join(L) + "\n"

    with open(os.path.join(args.out, f"daily_{day}.md"), "w") as f:
        f.write(render(f"Mispricing map: graded night {day}"))
    with open(os.path.join(args.out, "ROLLING_LEADERBOARD.md"), "w") as f:
        f.write(render("Mispricing map: rolling leaderboard"))
    print(json.dumps(dict(latest=str(latest), rows=len(rows), runtime=result["runtime_sec"], status=status,
                          day=day), default=jdefault))


if __name__ == "__main__":
    main()
