#!/usr/bin/env python3
"""CLA-297: follow-through on the CLA-271 gap-context prototype.

Adds what CLA-271 could not do from the forward tracker:
  1. pool_leg_row()      - reads the leg dicts the parlay builder really uses
                           (data/prewarm_pool/*.json, and the legs stored on combo_fill rows),
                           which carry *PROT bid/ask quotes the tracker never logs.
  2. ledger_ticket_row() - ticket audit + RFQ price prediction for one combo_fill row.
  3. rfq_forward()       - scores a frozen k100 on fills it was not fitted on (no game results).
  4. graded_panel()      - placed legs with bid AND ask joined to leg grades, for slates
                           strictly before SEAL_DATE (results from Dec 27 on stay unopened).
  5. width_table()/band_table() - hit rate vs ask, mid and audit_est with game-clustered SE.

Research / shadow only. Reads JSON and JSONL files; never a database, never the network.
Standard library only. Python 3.9+.
"""
import importlib.util
import json
import math
import os
import sys
from collections import defaultdict
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "cla271_gap_context", os.path.join(HERE, "..", "CLA-271_scripts", "cla271_gap_context.py"))
g = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(g)

SCHEMA_LEG = "cla297_gap_context.leg.v2"
SCHEMA_TICKET = "cla297_gap_context.ticket.v2"
SCHEMA_RFQ = "cla297_gap_context.rfq.v2"
SEAL_DATE = "2026-12-27"      # standing order: no results for games from this date on
PROT_SAFE = 0.96              # CLA-178/184/210 line, logged as a band, not enforced
CAL_KEYS = ("p_cal", "cal_p", "model_p_cal")   # the names the pre-bet audit accepts
# mean(ask - hit) over 687 placed protected YES floors asked under 96c, Dec 21-26 (prot_haircut_wf.py)
PROT_HAIRCUT_ASOF_DEC27 = 0.0645


def _f(x):
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def parse_utc(s):
    """ISO time with offset or Z -> aware datetime (None when unparseable)."""
    if not s:
        return None
    s = str(s).replace("Z", "+00:00")
    if len(s) == 22 and s[10] == "T" and s.count(":") == 2:     # 2026-12-27T23:00+00:00
        pass
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def game_from_ticker(ticker):
    """Second dash-separated part of a Kalshi market ticker, e.g. 26DEC26MEMLAC."""
    parts = (ticker or "").split("-")
    return parts[1] if len(parts) >= 3 else None


def prot_band(leg_class, ask):
    if leg_class != "PROT_YES" or ask is None:
        return None
    if ask >= PROT_SAFE:
        return "ge96c"
    return "90to96c" if ask >= 0.90 else "lt90c"


def pool_leg_row(leg, as_of_utc=None, slate_date=None, prot_haircut=None):
    """One shadow row from a builder pool leg (or a ledger combo_fill leg).

    The raw pmf value `model_p` is never used as a calibrated probability: only a field in
    CAL_KEYS feeds the CLA-271 cap. Without one, p_shadow is the price-based audit estimate."""
    side = (leg.get("side") or "yes").lower()
    ticker = leg.get("ticker") or leg.get("market_ticker")
    series = leg.get("series") or (ticker or "").split("-")[0]
    ask, bid = _f(leg.get("side_ask")), _f(leg.get("side_bid"))
    cal = next((_f(leg.get(k)) for k in CAL_KEYS if _f(leg.get(k)) is not None), None)
    raw, sharp = _f(leg.get("model_p")), _f(leg.get("sharp_p"))
    start = parse_utc(leg.get("start_utc"))
    mins = None
    if start is not None and as_of_utc is not None:
        mins = round((start - as_of_utc).total_seconds() / 60.0, 1)
    market = leg.get("kind")
    market = {"game_total": "total"}.get(market, market)
    f = g.leg_features(leg.get("sport"), cal, ask, bid, series=series, side=side, market=market,
                       hours_to_tip=None if mins is None else round(mins / 60.0, 2),
                       ticker="%s:%s" % (ticker, side))
    flags = list(f["flags"])
    pregame = None if mins is None else mins > 0
    if leg.get("phase") == "live" or pregame is False:
        flags.append("in_play_quote")          # model and sharp values are pregame, price is live
    if cal is None:
        flags.append("no_calibrated_p")        # the pre-bet audit blocks on this today
    band = prot_band(f["leg_class"], ask)
    if band in ("90to96c", "lt90c"):
        flags.append("prot_yes_under_96c") if "prot_yes_under_96c" not in flags else None
    prot_est = None
    if band in ("90to96c", "lt90c") and prot_haircut is not None:
        prot_est = round(ask - prot_haircut, 4)
    p_sh, p_rule = f["p_used"], f["p_used_rule"]
    if prot_est is not None and p_sh is not None and prot_est < p_sh:
        p_sh, p_rule = prot_est, "prot_class_haircut"
    if f["leg_class"] == "PROT_YES" and leg.get("protected") is False:
        flags.append("prot_series_not_marked_protected")
    row = dict(f)
    row.update({
        "schema": SCHEMA_LEG, "shadow_only": True, "slate_date": slate_date,
        "game": leg.get("game_key") or game_from_ticker(ticker),
        "player": leg.get("player"), "leg_type": leg.get("leg_type"),
        "threshold": leg.get("rung", leg.get("line", leg.get("floor_strike"))),
        "phase": leg.get("phase"), "minutes_to_start": mins, "pregame": pregame,
        "raw_model_p": raw, "sharp_p": sharp,
        "raw_model_minus_ask": None if raw is None or ask is None else round(raw - ask, 4),
        "sharp_minus_ask": None if sharp is None or ask is None else round(sharp - ask, 4),
        "prot_band": band, "protected": leg.get("protected"),
        "prot_floor_est": prot_est, "prot_haircut": None if prot_est is None else prot_haircut,
        "p_shadow": p_sh, "p_shadow_rule": p_rule,
        "counts_as_90_shadow": bool(p_sh is not None and p_sh >= g.SCREEN),
        "flags": flags, "result": None,
    })
    return row


def ledger_ticket_row(fill, k100, as_of_utc=None, prot_haircut=None):
    """Ticket audit + RFQ prediction for one combo_fill ledger row. Uses no game result."""
    legs = [pool_leg_row(l, as_of_utc, fill.get("slate_date"), prot_haircut) for l in fill.get("legs") or []]
    asks = [r["ask"] for r in legs if r["ask"]]
    prod = math.exp(sum(math.log(a) for a in asks)) if asks and len(asks) == len(legs) else None
    fm = _f(fill.get("fill_multiple"))
    price = None if not fm else 1.0 / fm
    est = [r["audit_est"] for r in legs if r["audit_est"] is not None]
    mids = [r["mid"] if r["mid"] is not None else r["ask"] for r in legs if r["ask"]]
    prod_mid = math.exp(sum(math.log(m) for m in mids)) if mids and len(mids) == len(legs) else None
    sports = sorted({r["sport"] for r in legs})
    out = {
        "schema": SCHEMA_TICKET, "shadow_only": True, "ticket_id": fill.get("ticket_id") or fill.get("tag"),
        "slate_date": fill.get("slate_date"), "ts_pt": fill.get("ts_pt"),
        "stake_usd": _f(fill.get("stake")), "n_legs": len(legs), "sports": sports,
        "n_games": len({r["game"] for r in legs if r["game"]}),
        "protected_picks": fill.get("protected_picks"),
        "prebet_audit_verdict": fill.get("prebet_audit_verdict"),
        "n_prot_yes": sum(r["leg_class"] == "PROT_YES" for r in legs),
        "n_prot_yes_under_96c": sum(r["prot_band"] in ("90to96c", "lt90c") for r in legs),
        "n_prot_yes_under_90c": sum(r["prot_band"] == "lt90c" for r in legs),
        "n_yes_prop_unprotected": sum("prot_missing" in r["flags"] for r in legs),
        "n_out_of_scope": sum(not r["in_scope"] for r in legs),
        "n_no_calibrated_p": sum("no_calibrated_p" in r["flags"] for r in legs),
        "n_in_play": sum("in_play_quote" in r["flags"] for r in legs),
        "n_wide_8c": sum("wide_quote" in r["flags"] for r in legs),
        "n_width_gt2c": sum((r["width"] or 0) > g.TIGHT + 1e-9 for r in legs),
        "expected_misses_ask": round(sum(1 - a for a in asks), 3) if asks else None,
        "expected_misses_audit": round(sum(1 - e for e in est), 3) if est else None,
        "expected_misses_shadow": round(sum(1 - r["p_shadow"] for r in legs if r["p_shadow"] is not None), 3),
        "joint_p_audit": math.exp(sum(math.log(e) for e in est)) if est and min(est) > 0 else None,
        "product_of_asks": prod, "fair_multiple": None if not prod else 1.0 / prod,
        "product_of_mids": prod_mid, "fill_price": price, "k100": k100,
        "log_fill_over_product_of_mids": math.log(price / prod_mid) if price and prod_mid else None,
        "n_no_ceiling": sum(r["leg_class"] == "NO_CEIL" for r in legs),
        "three_sport_flag": len(sports) >= g.SPLIT_SPORTS_AT,
    }
    if prod:
        out["price_hat"] = g.price_hat(prod, k100)
        out["price_hat_0006"] = g.price_hat_0006(prod)
        if price:
            out["log_error"] = math.log(price / out["price_hat"])
            out["log_error_0006"] = math.log(price / out["price_hat_0006"])
            out["log_error_product"] = math.log(price / prod)
            out["fill_minus_product"] = price - prod
    return out, legs


def rfq_forward(ticket_rows, min_fair=1.0):
    """Mean absolute log error and bias of the three price rules over scored tickets."""
    s = [t for t in ticket_rows if t.get("log_error") is not None and t["fair_multiple"] >= min_fair]
    if not s:
        return {"n": 0}
    m = lambda k: sum(t[k] for t in s) / len(s)
    ma = lambda k: sum(abs(t[k]) for t in s) / len(s)
    stake = sum(t["stake_usd"] or 0 for t in s)
    return {"n": len(s), "stake_usd": round(stake, 2),
            "mae_product": ma("log_error_product"), "mae_0006": ma("log_error_0006"),
            "mae_k100": ma("log_error"), "bias_0006": m("log_error_0006"), "bias_k100": m("log_error"),
            "median_fill_minus_product": sorted(t["fill_minus_product"] for t in s)[len(s) // 2],
            "paired_k100_minus_0006": m_pair(s)}


def m_pair(s):
    d = [abs(t["log_error"]) - abs(t["log_error_0006"]) for t in s]
    mean = sum(d) / len(d)
    if len(d) < 2:
        return {"mean": mean, "se": None}
    var = sum((x - mean) ** 2 for x in d) / (len(d) - 1)
    return {"mean": mean, "se": math.sqrt(var / len(d))}


# --------------------------------------------------------------------------- graded panel
def read_jsonl(path):
    g.safe_path(path)
    with open(path) as fh:
        for line in fh:
            line = line.strip()
            if line:
                try:
                    yield json.loads(line)
                except ValueError:
                    continue


def graded_panel(ledger_path, seal_date=SEAL_DATE):
    """Unique placed legs with bid and ask, joined to leg grades, slates before seal_date only.

    Returns (legs, stats). A leg is kept once per (market ticker, side): the earliest placement.
    Grades come from the latest leg_grades row of the same combo ticker."""
    fills, grades = [], {}
    for r in read_jsonl(ledger_path):
        if r.get("event") == "combo_fill" and r.get("legs"):
            sd = r.get("slate_date") or ""
            if sd and sd < seal_date:                      # sealed slates are never joined
                fills.append(r)
        elif r.get("row_type") == "leg_grades" and r.get("graded_complete"):
            grades[r.get("ticker")] = r
    out, seen = {}, 0
    stats = {"fills": len(fills), "fills_graded": 0, "leg_rows": 0, "void_or_open": 0}
    for r in sorted(fills, key=lambda x: x.get("ts_pt") or ""):
        gr = grades.get(r.get("ticker"))
        if gr is None:
            continue
        stats["fills_graded"] += 1
        res = {(l.get("market_ticker"), (l.get("side") or "").lower()): l for l in gr.get("legs") or []}
        as_of = parse_utc(r.get("ts_pt"))
        for l in r["legs"]:
            stats["leg_rows"] += 1
            key = (l.get("market_ticker") or l.get("ticker"), (l.get("side") or "yes").lower())
            gl = res.get(key)
            if gl is None or gl.get("outcome") not in ("hit", "miss"):
                stats["void_or_open"] += 1
                continue
            if key in out or _f(l.get("side_bid")) is None:
                continue
            row = pool_leg_row(l, as_of, r.get("slate_date"))
            row["result"] = 1 if gl["outcome"] == "hit" else 0
            row["ticket_id"] = r.get("ticket_id") or r.get("tag")
            out[key] = row
    stats["unique_legs"] = len(out)
    return list(out.values()), stats


def cluster(rows, f, key="game"):
    """Mean of f(row) with a standard error clustered on `key` (ratio estimator, as CLA-181)."""
    n = len(rows)
    if n == 0:
        return None, None
    mean = sum(f(r) for r in rows) / n
    by = defaultdict(float)
    for r in rows:
        by[r.get(key)] += f(r) - mean
    k = len(by)
    if k < 2:
        return mean, None
    se = math.sqrt(k / (k - 1.0) * sum(v * v for v in by.values())) / n
    return mean, se


def cell(rows):
    """Hit rate against ask, mid and audit_est for one set of graded legs."""
    n = len(rows)
    if n == 0:
        return {"n": 0}
    hit = sum(r["result"] for r in rows) / n
    out = {"n": n, "games": len({r["game"] for r in rows}), "dates": len({r["slate_date"] for r in rows}),
           "hit": hit, "binom_se": math.sqrt(max(hit * (1 - hit), 1e-9) / n)}
    for name, k in (("ask", "ask"), ("mid", "mid"), ("audit", "audit_est")):
        rs = [r for r in rows if r.get(k) is not None]
        if len(rs) != n:
            continue
        gap, se = cluster(rs, lambda r: r["result"] - r[k])
        out["mean_" + name] = sum(r[k] for r in rs) / n
        out["gap_" + name], out["se_" + name] = gap, se
        out["brier_" + name] = sum((r["result"] - r[k]) ** 2 for r in rs) / n
    d, se = cluster(rows, lambda r: (r["result"] - r["audit_est"]) ** 2 - (r["result"] - r["ask"]) ** 2)
    out["brier_audit_minus_ask"], out["se_brier_diff"] = d, se
    return out


def width_table(rows, lo=0.0, hi=g.ASK_MAX):
    rs = [r for r in rows if r["ask"] is not None and lo <= r["ask"] < hi and r["bid"] is not None]
    t = {"all": cell(rs)}
    for b in ("le2c", "3to5c", "6to7c", "8c_plus"):
        t[b] = cell([r for r in rs if r["width_bucket"] == b])
    return t


def band_table(rows):
    t = {}
    for cls in ("PROT_YES", "TAIL", "ML", "NO_CEIL", "YES_PROP"):
        rs = [r for r in rows if r["leg_class"] == cls]
        t[cls] = cell(rs)
        if cls == "PROT_YES":
            for b in ("ge96c", "90to96c", "lt90c"):
                t["PROT_YES:" + b] = cell([r for r in rs if r["prot_band"] == b])
    return t


def write_jsonl(path, rows):
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True) + "\n")


# --------------------------------------------------------------------------- commands
def cmd_pool(pool_path, out_dir, tag):
    g.safe_path(pool_path)
    with open(pool_path) as fh:
        pool = json.load(fh)
    legs = pool.get("legs") if isinstance(pool, dict) else pool
    as_of = parse_utc(pool.get("generated_pt")) if isinstance(pool, dict) else None
    slate = (pool.get("slate_dates") or [None])[0] if isinstance(pool, dict) else None
    rows = [pool_leg_row(l, as_of, slate, PROT_HAIRCUT_ASOF_DEC27) for l in legs if isinstance(l, dict)]
    write_jsonl(os.path.join(out_dir, "shadow_pool_legs_%s.jsonl" % tag), rows)
    summ = {"pool": pool_path, "generated_pt": pool.get("generated_pt") if isinstance(pool, dict) else None,
            "legs": len(rows)}
    by = defaultdict(lambda: defaultdict(int))
    for r in rows:
        c = by["%s|%s|%s" % (r["sport"], r["leg_class"], "pregame" if r["pregame"] else "in_play")]
        c["n"] += 1
        c["width_gt2c"] += (r["width"] or 0) > g.TIGHT + 1e-9
        c["wide_8c"] += "wide_quote" in r["flags"]
        c["ask_ge90"] += (r["ask"] or 0) >= 0.90
        c["audit_ge90"] += (r["audit_est"] or 0) >= 0.90
        c["shadow_ge90"] += r["counts_as_90_shadow"]
        c["no_calibrated_p"] += "no_calibrated_p" in r["flags"]
        c["raw_model_5pp_above_ask"] += (r["raw_model_minus_ask"] or 0) > 0.05
        c["raw_model_5pp_below_ask"] += (r["raw_model_minus_ask"] or 0) < -0.05
        for b in ("ge96c", "90to96c", "lt90c"):
            c["band_" + b] += r["prot_band"] == b
    summ["cells"] = {k: dict(v) for k, v in sorted(by.items())}
    flag = defaultdict(int)
    for r in rows:
        for x in r["flags"]:
            flag[x] += 1
    summ["flags"] = dict(flag)
    with open(os.path.join(out_dir, "res_pool_%s.json" % tag), "w") as fh:
        json.dump(summ, fh, indent=1, sort_keys=True)
    print(json.dumps(summ, sort_keys=True))


def cmd_ledger(ledger_path, fills_sp_path, out_dir):
    prior = [f for f in read_jsonl(fills_sp_path) if f.get("date", "") >= "2026-12-01"]
    k100 = g.fit_k100(prior)                       # frozen: every prior fill is dated Dec 26 or earlier
    assert max(f["date"] for f in prior) < SEAL_DATE
    tickets, legrows = [], []
    for r in read_jsonl(ledger_path):
        if r.get("event") == "combo_fill" and r.get("slate_date") == SEAL_DATE and r.get("legs"):
            t, legs = ledger_ticket_row(r, k100, parse_utc(r.get("ts_pt")), PROT_HAIRCUT_ASOF_DEC27)
            tickets.append(t)
            for x in legs:
                x["ticket_id"] = t["ticket_id"]
            legrows.extend(legs)
    write_jsonl(os.path.join(out_dir, "shadow_tickets_2026-12-27.jsonl"), tickets)
    write_jsonl(os.path.join(out_dir, "shadow_ticket_legs_2026-12-27.jsonl"), legrows)
    uniq = {}
    for r in legrows:
        uniq.setdefault(r["ticker"], r)
    u = list(uniq.values())
    res = {"k100_frozen": k100, "prior_fills": len(prior), "tickets": len(tickets),
           "stake_usd": round(sum(t["stake_usd"] or 0 for t in tickets), 2),
           "verdicts": dict((v, sum(t["prebet_audit_verdict"] == v for t in tickets))
                            for v in {t["prebet_audit_verdict"] for t in tickets}),
           "leg_rows": len(legrows), "unique_legs": len(u),
           "sum": {k: sum(t[k] for t in tickets) for k in (
               "n_prot_yes", "n_prot_yes_under_96c", "n_prot_yes_under_90c", "n_yes_prop_unprotected",
               "n_out_of_scope", "n_no_calibrated_p", "n_in_play", "n_wide_8c", "n_width_gt2c")},
           "unique": {"prot_yes": sum(r["leg_class"] == "PROT_YES" for r in u),
                      "prot_under_96c": sum(r["prot_band"] in ("90to96c", "lt90c") for r in u),
                      "prot_under_90c": sum(r["prot_band"] == "lt90c" for r in u),
                      "width_gt2c": sum((r["width"] or 0) > g.TIGHT + 1e-9 for r in u),
                      "wide_8c": sum("wide_quote" in r["flags"] for r in u),
                      "in_play": sum("in_play_quote" in r["flags"] for r in u),
                      "by_class": dict((c, sum(r["leg_class"] == c for r in u))
                                       for c in {r["leg_class"] for r in u}),
                      "by_sport": dict((c, sum(r["sport"] == c for r in u)) for c in {r["sport"] for r in u})},
           "expected_misses_ask": round(sum(t["expected_misses_ask"] or 0 for t in tickets), 1),
           "expected_misses_audit": round(sum(t["expected_misses_audit"] or 0 for t in tickets), 1),
           "expected_misses_shadow": round(sum(t["expected_misses_shadow"] or 0 for t in tickets), 1),
           "prot_haircut": PROT_HAIRCUT_ASOF_DEC27,
           "rfq_all": rfq_forward(tickets), "rfq_100x_plus": rfq_forward(tickets, 100.0),
           "rfq_3sport": rfq_forward([t for t in tickets if t["three_sport_flag"]]),
           "rfq_1to2sport": rfq_forward([t for t in tickets if not t["three_sport_flag"]])}
    with open(os.path.join(out_dir, "res_ledger_2026-12-27.json"), "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True)
    print(json.dumps(res, sort_keys=True))


def cmd_graded(ledger_path, out_dir):
    legs, stats = graded_panel(ledger_path)
    assert all(r["slate_date"] < SEAL_DATE for r in legs)
    write_jsonl(os.path.join(out_dir, "graded_bidask_legs.jsonl"), legs)
    pre = [r for r in legs if r["pregame"] is not False]
    res = {"stats": stats, "pregame_legs": len(pre),
           "by_date": dict((d, sum(r["slate_date"] == d for r in pre)) for d in sorted({r["slate_date"] for r in pre})),
           "width_ask90": width_table(pre, 0.90), "width_all": width_table(pre),
           "class": band_table(pre),
           "class_ask90": band_table([r for r in pre if (r["ask"] or 0) >= 0.90]),
           "prot_width": {b: cell([r for r in pre if r["leg_class"] == "PROT_YES" and r["width_bucket"] == b])
                          for b in ("le2c", "3to5c", "6to7c", "8c_plus")},
           "raw_model": {}}
    pm = [r for r in pre if r["leg_class"] == "PROT_YES" and r["raw_model_p"] is not None]
    for name, sel in (("raw_5pp_above_ask", lambda r: r["raw_model_minus_ask"] > 0.05),
                      ("within_5pp", lambda r: abs(r["raw_model_minus_ask"]) <= 0.05),
                      ("raw_5pp_below_ask", lambda r: r["raw_model_minus_ask"] < -0.05)):
        rs = [r for r in pm if sel(r)]
        c = cell(rs)
        if rs:
            c["mean_raw_model"] = sum(r["raw_model_p"] for r in rs) / len(rs)
            c["brier_raw_model"] = sum((r["result"] - r["raw_model_p"]) ** 2 for r in rs) / len(rs)
        res["raw_model"][name] = c
    with open(os.path.join(out_dir, "res_graded.json"), "w") as fh:
        json.dump(res, fh, indent=1, sort_keys=True)
    print(json.dumps(res, sort_keys=True))


def main(argv):
    if len(argv) >= 5 and argv[1] == "pool":
        return cmd_pool(argv[2], argv[3], argv[4])
    if len(argv) >= 5 and argv[1] == "ledger":
        return cmd_ledger(argv[2], argv[3], argv[4])
    if len(argv) >= 4 and argv[1] == "graded":
        return cmd_graded(argv[2], argv[3])
    print("usage: pool <pool.json> <out_dir> <tag> | ledger <combos.jsonl> <fills_sp.jsonl> <out_dir> | "
          "graded <combos.jsonl> <out_dir>")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv) or 0)
