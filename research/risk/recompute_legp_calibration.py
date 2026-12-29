#!/usr/bin/env python3
"""Independent leg-p product calibration vs outcomes.

Read-only. Uses local jsonl, receipts, typed_tickets (from the live API pull),
and public market-result caches. Confirms voids via public GET only if needed.
No bets, cancels, or transfers.
"""
from __future__ import annotations

import json
import math
import re
import time
import urllib.request
import urllib.error
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

PT = ZoneInfo("America/Los_Angeles")
ROOT = Path("/workspace/master-betting")
RISK = ROOT / "research/risk"
JSONL = ROOT / "data/real_kalshi_combos.jsonl"
BETS = ROOT / "data/real_bets"
TYPED = RISK / "typed_tickets.json"
CACHE_NEW = Path("/workspace/scratch/blindspots_2026-12-01/p4/exp66_cache/markets.json")
CACHE_OLD = Path("/workspace/scratch/blindspots_2026-12-01/p4/cache/kalshi_markets.json")
PKEYS = ("model_p", "p", "model", "model_live", "paper_model_p")
ASK_KEYS = ("entry_ask", "live_ask", "ask", "yes_ask", "ask_drafted")


def num(v, side=None, key=None):
    if key == "yes_ask" and side == "no":
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    if 1 < x <= 100:
        x /= 100
    return x if 0 < x < 1 else None


def first(d, keys, side=None):
    for k in keys:
        x = num(d.get(k), side=side, key=k)
        if x is not None:
            return x, k
    return None, None


def load_legs(obj):
    if isinstance(obj, list):
        return obj, {}
    if isinstance(obj, dict) and isinstance(obj.get("legs"), list):
        meta = {k: v for k, v in obj.items() if k != "legs"}
        return obj["legs"], meta
    return None, {}


def ticker_of(L):
    return L.get("ticker") or L.get("kalshi_ticker") or L.get("market_ticker") or ""


def load_result_caches():
    out = {}
    for p in (CACHE_OLD, CACHE_NEW):
        if not p.is_file():
            continue
        raw = json.loads(p.read_text())
        for t, m in raw.items():
            if not isinstance(m, dict):
                continue
            res = m.get("result")
            if res in ("yes", "no", "scalar"):
                out[t] = res
    return out



def public_result(ticker, cache, dest=None):
    """Unauthenticated GET of a single market result. Read-only."""
    if ticker in cache:
        return cache[ticker]
    url = f"https://api.elections.kalshi.com/trade-api/v2/markets/{ticker}"
    req = urllib.request.Request(url, headers={"User-Agent": "risk-bankroll-readonly"})
    for i in range(4):
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                m = json.load(r)["market"]
            res = m.get("result")
            cache[ticker] = res
            time.sleep(0.12)
            return res
        except urllib.error.HTTPError as e:
            if e.code == 404:
                cache[ticker] = None
                return None
            time.sleep(1.5 * (i + 1))
        except Exception:
            time.sleep(1.5 * (i + 1))
    return None


def poisson_binomial_tail(ps, k, side="le"):
    """Exact P(X<=k) or P(X>=k) for independent Bernoulli ps."""
    dp = np.array([1.0], dtype=float)
    for p in ps:
        p = float(min(max(p, 0.0), 1.0))
        ndp = np.zeros(len(dp) + 1)
        ndp[:-1] += dp * (1.0 - p)
        ndp[1:] += dp * p
        dp = ndp
    if side == "le":
        return float(dp[: k + 1].sum())
    if side == "ge":
        return float(dp[k:].sum())
    return float(dp[k]) if 0 <= k < len(dp) else 0.0


def suffix(tk):
    if not tk:
        return None
    return str(tk).split("-")[-1]


def main():
    now = datetime.now(PT).isoformat(timespec="seconds")
    typed = json.loads(TYPED.read_text())
    typed_by_full = {r["ticker"]: r for r in typed}
    typed_by_suf = {}
    for r in typed:
        typed_by_suf[suffix(r["ticker"])] = r

    # jsonl placements and settlements
    placements = {}  # ticker -> row
    settlements = {}
    jsonl_legs = {}  # ticker -> legs_file
    for line in JSONL.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        tk = r.get("market_ticker") or r.get("ticker")
        if r.get("event") == "settlement" and tk:
            settlements[tk] = r
            continue
        if r.get("legs_file") and tk:
            jsonl_legs.setdefault(tk, r["legs_file"])
        if tk and r.get("event") != "settlement":
            # keep first placement-like row
            placements.setdefault(tk, r)

    results = load_result_caches()

    def grade_ticket(legs, source, fetch_missing=False):
        """Return product/allhit over graded model-p legs, or None if incomplete."""
        used = []
        n_void = n_miss_p = n_ungraded = n_no_ticker = 0
        for L in legs:
            if not isinstance(L, dict):
                continue
            t = ticker_of(L)
            if not t or "MVE" in t:
                n_no_ticker += 1
                continue
            side = str(L.get("side") or "yes").lower()
            p, pk = first(L, PKEYS)
            res = L.get("result") if L.get("result") in ("yes", "no", "scalar") else results.get(t)
            if res not in ("yes", "no", "scalar") and fetch_missing:
                res = public_result(t, results)
            if p is None:
                n_miss_p += 1
                # still track result for diagnostics
                continue
            if res == "scalar":
                n_void += 1
                continue
            if res not in ("yes", "no"):
                n_ungraded += 1
                continue
            hit = int(res == side)
            used.append(dict(ticker=t, side=side, p=p, pkey=pk, result=res, hit=hit, source=source))
        ok = n_miss_p == 0 and n_ungraded == 0 and len(used) >= 1
        prod = 1.0
        for u in used:
            prod *= u["p"]
        allhit = int(all(u["hit"] == 1 for u in used)) if used else None
        return dict(
            ok=ok,
            n_used=len(used),
            n_void=n_void,
            n_miss_p=n_miss_p,
            n_ungraded=n_ungraded,
            n_no_ticker=n_no_ticker,
            prod=prod if used else None,
            allhit=allhit,
            legs=used,
        )

    # Universe 1: unique jsonl legs_file (Blindspots construction)
    u1 = []
    seen_lf = set()
    for tk, lf in jsonl_legs.items():
        if lf in seen_lf:
            continue
        seen_lf.add(lf)
        path = ROOT / lf
        if not path.is_file():
            continue
        legs, meta = load_legs(json.loads(path.read_text()))
        if not legs:
            continue
        g = grade_ticket(legs, lf)
        trow = typed_by_full.get(tk) or typed_by_suf.get(suffix(tk))
        place = placements.get(tk) or {}
        u1.append(dict(ticker=tk, legs_file=lf, grade=g, typed=trow, place=place))

    u1_ok = [x for x in u1 if x["grade"]["ok"] and x["typed"] and x["typed"].get("is_open") is not True
             and x["typed"].get("closed") is True]
    # also require we have a yes/no outcome (not mid-flight only without result)? closed True should be enough
    # exclude mid-flight closes: they didn't go to expiry. typed has `closed` and won from fill/settlement.
    # If a ticket was sold mid-flight, won may be about P&L not all-hit. Cross-check allhit vs won.

    def fill_implied(trow, place):
        if not trow:
            return None
        stake = trow.get("stake")
        # payout if win: open_cnt (contracts) is the dollar payout for YES contracts
        pays = trow.get("open_cnt")
        if stake and pays and float(pays) > 0:
            return float(stake) / float(pays)
        # fallback: 1/allin_mult
        m = trow.get("allin_mult")
        if m and float(m) > 0:
            return 1.0 / float(m)
        yp = place.get("yes_price") or trow.get("entry_px")
        if yp:
            try:
                return float(yp)
            except (TypeError, ValueError):
                return None
        return None

    def pack(x, extra_source=None):
        t = x["typed"]
        g = x["grade"]
        won = t.get("won")
        # mid-flight: closed but maybe no settlement market_result? typed has closed, method
        return dict(
            ticker=t["ticker"],
            suffix=suffix(t["ticker"]),
            name=t.get("ticket_name") or x.get("place", {}).get("id") or x.get("place", {}).get("tag"),
            type=t.get("type"),
            won=bool(won) if won is not None else None,
            closed=t.get("closed"),
            is_open=t.get("is_open"),
            stake=t.get("stake"),
            pnl=t.get("pnl"),
            n_legs_typed=t.get("n_legs"),
            stored_joint=t.get("model_joint"),
            n_used=g["n_used"],
            n_void=g["n_void"],
            prod=g["prod"],
            allhit=g["allhit"],
            fill_implied=fill_implied(t, x.get("place") or {}),
            legs_file=x.get("legs_file"),
            source=extra_source or x.get("legs_file") or "receipt",
            allhit_matches_won=(g["allhit"] == 1) == bool(won) if (g["allhit"] is not None and won is not None) else None,
        )

    rec_u1 = [pack(x) for x in u1_ok]
    mismatches_u1 = [r for r in rec_u1 if r["allhit_matches_won"] is False]

    # Universe 2: add settled typed tickets with complete model p from receipts, no double count
    have = {r["suffix"] for r in rec_u1}
    # index receipts by suffix / ticker / order_id
    receipt_files = list(BETS.glob("*.json"))
    added = []
    skipped = []
    for p in receipt_files:
        try:
            obj = json.loads(p.read_text())
        except Exception:
            continue
        legs, meta = load_legs(obj)
        if not legs:
            continue
        def pick_tk(meta):
            for k in ("market_ticker", "ticker", "mve"):
                v = meta.get(k)
                if isinstance(v, str) and "KXMVE" in v:
                    return v
            for k in ("market_ticker", "ticker"):
                v = meta.get(k)
                if isinstance(v, str) and v.startswith("KX"):
                    return v
            return None
        tk = pick_tk(meta)
        suf = suffix(tk) if tk else None
        m = re.search(r"_([A-Z0-9]{8,})\.json$", p.name)
        if m and (not suf or suf not in typed_by_suf):
            suf = m.group(1)
        trow = (typed_by_full.get(tk) if tk else None) or (typed_by_suf.get(suf) if suf else None)
        if not trow:
            continue
        if trow.get("is_open") is True or trow.get("closed") is not True:
            continue
        if suffix(trow["ticker"]) in have:
            continue
        # only if some model p exists
        if not any(first(L, PKEYS)[0] is not None for L in legs if isinstance(L, dict)):
            continue
        g = grade_ticket(legs, str(p.relative_to(ROOT)), fetch_missing=True)
        if not g["ok"]:
            skipped.append(dict(path=str(p.relative_to(ROOT)), ticker=trow["ticker"],
                                n_used=g["n_used"], n_miss_p=g["n_miss_p"], n_ungraded=g["n_ungraded"], n_void=g["n_void"]))
            continue
        x = dict(ticker=trow["ticker"], legs_file=None, grade=g, typed=trow, place=placements.get(trow["ticker"]) or {})
        rec = pack(x, extra_source=str(p.relative_to(ROOT)))
        added.append(rec)
        have.add(rec["suffix"])

    rec_u2 = rec_u1 + added

    def summarize(rows, label):
        rows = [r for r in rows if r["prod"] is not None and r["won"] is not None]
        n = len(rows)
        wins = sum(1 for r in rows if r["won"])
        exp = sum(r["prod"] for r in rows)
        fills = [r["fill_implied"] for r in rows if r["fill_implied"] is not None]
        exp_fill = sum(fills) if fills else None
        ps = [r["prod"] for r in rows]
        p_le = poisson_binomial_tail(ps, wins, "le") if n else None
        p_ge = poisson_binomial_tail(ps, wins, "ge") if n else None
        mismatches = sum(1 for r in rows if r["allhit_matches_won"] is False)

        def bucket(p):
            if p <= 0.01:
                return "<=0.01"
            if p <= 0.10:
                return "0.01-0.1"
            if p <= 0.30:
                return "0.1-0.3"
            return ">0.3"

        buckets = {}
        for bname in ("<=0.01", "0.01-0.1", "0.1-0.3", ">0.3"):
            xs = [r for r in rows if bucket(r["prod"]) == bname]
            if not xs:
                buckets[bname] = dict(n=0, wins=0, expected=0, expected_fill=0)
                continue
            w = sum(1 for r in xs if r["won"])
            e = sum(r["prod"] for r in xs)
            ef = sum(r["fill_implied"] for r in xs if r["fill_implied"] is not None)
            buckets[bname] = dict(
                n=len(xs),
                wins=w,
                expected=round(e, 4),
                expected_fill=round(ef, 4),
                P_le=round(poisson_binomial_tail([r["prod"] for r in xs], w, "le"), 4),
                P_ge=round(poisson_binomial_tail([r["prod"] for r in xs], w, "ge"), 4),
                winners=[r["name"] or r["suffix"] for r in xs if r["won"]],
            )
        safe = [r for r in rows if r["type"] == "small_safe_stacks"]
        plus = [r for r in rows if r["type"] == "40plus_leg_alt_parlays"]
        other = [r for r in rows if r["type"] not in ("small_safe_stacks", "40plus_leg_alt_parlays")]

        def typ(xs):
            if not xs:
                return dict(n=0, wins=0, expected=0)
            w = sum(1 for r in xs if r["won"])
            e = sum(r["prod"] for r in xs)
            return dict(
                n=len(xs),
                wins=w,
                expected=round(e, 4),
                expected_fill=round(sum(r["fill_implied"] for r in xs if r["fill_implied"] is not None), 4),
                P_le=round(poisson_binomial_tail([r["prod"] for r in xs], w, "le"), 4),
                P_ge=round(poisson_binomial_tail([r["prod"] for r in xs], w, "ge"), 4),
                winners=[r["name"] or r["suffix"] for r in xs if r["won"]],
            )

        return dict(
            label=label,
            n=n,
            wins=wins,
            expected=round(exp, 4),
            expected_fill=round(exp_fill, 4) if exp_fill is not None else None,
            P_le_wins=round(p_le, 4) if p_le is not None else None,
            P_ge_wins=round(p_ge, 4) if p_ge is not None else None,
            allhit_vs_api_mismatches=mismatches,
            n_fill=len(fills),
            safe_stacks=typ(safe),
            alt_40plus=typ(plus),
            other=typ(other),
            buckets=buckets,
        )

    # Safe-only variant matching Blindspots: u1 safe with prod + A14 stored/leg joint
    # We'll compute official safe as type==small_safe_stacks in each universe.

    # Stored-joint-only (the retired 0 vs 2.72) for documentation
    stored_safe = [r for r in typed if r.get("type") == "small_safe_stacks"
                   and r.get("model_joint") is not None
                   and r.get("is_open") is not True and r.get("closed") is True]
    stored_all = [r for r in typed if r.get("model_joint") is not None
                  and r.get("is_open") is not True and r.get("closed") is True]

    def stored_sum(xs):
        exp = sum(float(r["model_joint"]) for r in xs)
        wins = sum(1 for r in xs if r.get("won") is True)
        return dict(n=len(xs), wins=wins, expected=round(exp, 4),
                    names=[r.get("ticket_name") or suffix(r["ticker"]) for r in xs],
                    winners=[r.get("ticket_name") or suffix(r["ticker"]) for r in xs if r.get("won")])

    out = dict(
        updated_at_pt=now,
        method=(
            "Model p = first numeric in (0,1) of model_p, p, model, model_live, paper_model_p. "
            "Void/scalar legs are dropped from the product (the parlay settles on the remaining legs). "
            "A ticket is included only if every non-void leg has a model p and a yes/no result. "
            "Win = Kalshi ticket result (typed_tickets from the live API), cross-checked against all-hit on graded legs. "
            "Fill-implied p = all-in stake / contracts (payout if win). "
            "Universe 1 = unique jsonl legs_file pointers (Blindspots construction). "
            "Universe 2 = universe 1 plus settled typed tickets whose complete model-p legs live in a receipt not pointed to by jsonl legs_file (avoids repeating the selection artifact)."
        ),
        retired_stored_joint_only=dict(
            safe_stacks=stored_sum(stored_safe),
            all_with_stored_joint=stored_sum(stored_all),
            note="This is the 0 vs 2.72 cut: only tickets that already had a stored model_joint. It omitted the Oct 29 A2 winner (no stored joint, leg-product 0.239 after one voided leg).",
        ),
        universe1_jsonl_legs_file=summarize(rec_u1, "jsonl legs_file"),
        universe2_plus_receipts=summarize(rec_u2, "jsonl legs_file + matched receipts"),
        added_from_receipts=[{k: r[k] for k in r if k != "legs"} for r in added],
        skipped_incomplete_receipts=skipped,
        u1_allhit_mismatches=mismatches_u1,
        winners_u2=[r for r in rec_u2 if r["won"]],
        safe_u2=[dict(name=r["name"], suffix=r["suffix"], won=r["won"], prod=round(r["prod"], 6),
                      stored_joint=r["stored_joint"], n_used=r["n_used"], n_void=r["n_void"],
                      fill_implied=None if r["fill_implied"] is None else round(r["fill_implied"], 4),
                      source=r["source"]) for r in rec_u2 if r["type"] == "small_safe_stacks"],
    )
    # compact ticket table
    out["tickets_u2"] = [
        dict(suffix=r["suffix"], name=r["name"], type=r["type"], won=r["won"], prod=round(r["prod"], 6),
             fill_implied=None if r["fill_implied"] is None else round(r["fill_implied"], 4),
             n_used=r["n_used"], n_void=r["n_void"], source="jsonl_legs_file" if r.get("legs_file") else "receipt")
        for r in rec_u2
    ]
    (RISK / "calibration_legp.json").write_text(json.dumps(out, indent=2, default=str) + "\n")

    def show(s):
        print(f"\n== {s['label']} n={s['n']} wins={s['wins']} exp={s['expected']} fill={s['expected_fill']} P(<=)={s['P_le_wins']} P(>=)={s['P_ge_wins']} mismatches={s['allhit_vs_api_mismatches']}")
        for k in ("safe_stacks", "alt_40plus", "other"):
            print(" ", k, s[k])
        print("  buckets", json.dumps(s["buckets"], indent=2))

    print("retired stored safe", out["retired_stored_joint_only"]["safe_stacks"])
    show(out["universe1_jsonl_legs_file"])
    show(out["universe2_plus_receipts"])
    print("\nadded receipts", len(added))
    for r in added:
        print(" ", r["type"], r["name"] or r["suffix"], "prod", round(r["prod"], 5), "won", r["won"], "n", r["n_used"], "void", r["n_void"])
    print("skipped incomplete", skipped)
    print("u1 mismatches", len(mismatches_u1))
    print("winners u2:")
    for r in out["winners_u2"]:
        print(" ", r["name"], r["type"], "prod", r["prod"], "fill", r["fill_implied"], "n", r["n_used"])
    print("safe u2:")
    for r in out["safe_u2"]:
        print(" ", r)


if __name__ == "__main__":
    main()
