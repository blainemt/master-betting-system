# cla566_top_trader_xsport_shadow.py  (NEVER EXECUTED; research shadow only)
# CLA-566 cross-sport transfer of reverse-engineered top-trader rules.
# Writes audit tags only; p_use is always the tight mid. No network, no orders, no DB.
import json, math, argparse

SCHEMA = "cla566.top_trader_xsport.v1"
FEE = 0.07


def band(a):
    for hi, lab in ((0.30, "lt30"), (0.50, "30_50"), (0.70, "50_70"), (0.85, "70_85"),
                    (0.90, "85_90"), (0.95, "90_95")):
        if a < hi:
            return lab
    return "95p"


def ls_band(mid):
    if mid is None or mid < 0.70:
        return None
    return "ls_lt7c" if mid >= 0.93 else ("ls_7_15c" if mid >= 0.85 else "ls_15_30c")


def american_to_imp(o):
    return (-o) / (-o + 100.0) if o < 0 else 100.0 / (o + 100.0)


def power_devig(po, pu):
    lo, hi = 0.3, 4.0
    for _ in range(40):
        k = (lo + hi) / 2
        if po ** k + pu ** k > 1:
            lo = k
        else:
            hi = k
    return po ** ((lo + hi) / 2)


def poisson_ge(p1, n):
    """P(X >= n) given P(X >= 1) = p1 under Poisson."""
    if p1 >= 0.999:
        return None
    lam = -math.log(1 - p1)
    s, t = 0.0, 1.0
    for k in range(n):
        s += math.exp(-lam) * t
        t *= lam / (k + 1)
    return 1 - s


def stage(leg, book=None):
    a, b = leg.get("ask"), leg.get("bid")
    mid = (a + b) / 2 if (a is not None and b is not None and a - b <= 0.05) else None
    out = {"schema": SCHEMA, "slate_date": leg.get("slate_date"), "sport": leg.get("sport"),
           "ticker": leg["ticker"], "side": leg.get("side", "yes"), "ask": a, "bid": b,
           "mid": mid, "p_use": mid, "band": band(a) if a is not None else None,
           "ls_mirror_band": ls_band(mid), "book_p_side": None, "book_snap_ts": None,
           "quote_ts": leg.get("quote_ts"), "book_asof": False, "book_gap_pp": None,
           "swisstony_fire": False, "flags": [], "y": None}
    fb = leg.get("first_bid", b)
    fa = leg.get("first_ask", a)
    if fb is not None and fa is not None:
        out["maker_cf_price"] = round(fb + 0.01, 2)
        out["maker_cf_saved_c"] = round(100 * (fa - out["maker_cf_price"]), 1)
    if a is not None:
        out["taker_fee_c"] = round(100 * FEE * a * (1 - a), 2)
    if book:
        pw = sorted(power_devig(american_to_imp(x["o"]), american_to_imp(x["u"]))
                    for x in book["books"] if x.get("o") is not None and x.get("u") is not None)
        if pw:
            p = pw[len(pw) // 2] if len(pw) % 2 else (pw[len(pw) // 2 - 1] + pw[len(pw) // 2]) / 2
            n_leg, n_book = leg.get("rung"), book.get("n")
            p_yes = p if n_leg == n_book else (poisson_ge(p, n_leg) if n_book == 1 and n_leg else None)
            if p_yes is not None:
                p_side = p_yes if out["side"] == "yes" else 1 - p_yes
                out["book_p_side"] = round(p_side, 4)
                out["book_snap_ts"] = book.get("snap")
                q = out["quote_ts"]
                out["book_asof"] = bool(q is not None and book.get("snap") is not None and book["snap"] <= q)
                if out["book_asof"] and a is not None:
                    out["book_gap_pp"] = round(100 * (p_side - a), 2)
                    out["swisstony_fire"] = out["book_gap_pp"] >= 3
    if out["sport"] == "ncaaf" and leg.get("book_open_fav_p") is not None and 0.60 <= leg["book_open_fav_p"] < 0.85:
        out["flags"].append("S566-1")
    if a is not None and a >= 0.95:
        out["flags"].append("ask95_rich")
    if out["sport"] == "ncaab":
        out["flags"].append("ncaab_blocked")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pool")
    ap.add_argument("--books", default=None, help="JSONL with a ticker field per book row (optional)")
    ap.add_argument("--out")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        # golden: Poisson P(2+) from P(1+)=0.55 -> 0.19067
        assert abs(poisson_ge(0.55, 2) - 0.19067) < 1e-4
        assert band(0.62) == "50_70" and ls_band(0.94) == "ls_lt7c"
        print("selftest ok")
        return
    pool = json.load(open(args.pool))
    legs = pool["legs"] if isinstance(pool, dict) else pool
    books = {}
    if args.books:
        for line in open(args.books):
            r = json.loads(line)
            books[r["ticker"]] = r
    with open(args.out, "w") as f:
        for leg in legs:
            if isinstance(leg, str):
                leg = {"ticker": leg}
            f.write(json.dumps(stage(leg, books.get(leg["ticker"]))) + "\n")


if __name__ == "__main__":
    main()
