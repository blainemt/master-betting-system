#!/usr/bin/env python3
"""CLA-569 shadow prototype (research only; never imported by live code).

Emits one `cla569.ext_transfer.v1` row per candidate leg with:
  - EXT-001 transfer: line-relative side-specific tail probability from a walk-forward
    table (sport, stat, side, k-bucket), plus the symmetric-normal claim it replaces
  - EXT-002 transfer: per-sport half-life projection (NFL volume h=5; NBA/NCAAB min h=10 x rate h=80;
    NHL season mean) for audit display only
  - EXT-003 transfer: price band, quote role (ask/mid/bid distance), and a band-offset that is ALWAYS 0
    (walk-forward offsets lost to the mid in NBA, NCAAB and NHL)
p_use is always the tight mid when one exists. Nothing here changes p_use; shadow_stake_usd is 0.0.

Usage:  python3 -I cla569_shadow_proto.py --selftest
"""
import argparse, json, math, statistics

SCHEMA = "cla569.ext_transfer.v1"
HALF_LIFE = {  # (volume_h, rate_h) in games; None volume = direct EWMA on the stat
    ("nfl", "recy"): (None, 10), ("nfl", "rec"): (None, 5), ("nfl", "ry"): (None, 5), ("nfl", "py"): (None, 5),
    ("nba", "pts"): (10, 80), ("nba", "reb"): (10, 80), ("nba", "ast"): (10, 80), ("nba", "tpm"): (None, 10),
    ("ncaab", "pts"): (80, 20), ("ncaab", "reb"): (None, 80), ("ncaab", "ast"): (None, 80),
    ("nhl", "sog"): (None, 80), ("nhl", "pts"): (None, 80),
}
VOLUME = {"nba": "min", "ncaab": "min", "nfl_recy": "tgt", "nfl_rec": "tgt", "nfl_ry": "car", "nfl_py": "att"}
BANDS = [(0.0, 0.30), (0.30, 0.50), (0.50, 0.70), (0.70, 0.80), (0.80, 0.90), (0.90, 0.95), (0.95, 1.01)]
K_EDGES = [0.75, 1.25, 1.75, 2.25]  # k buckets centred on 1.0, 1.5, 2.0


def phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


def ewma(vals, h):
    n = len(vals)
    w = [0.5 ** ((n - 1 - i) / h) for i in range(n)]
    return sum(a * b for a, b in zip(w, vals)) / sum(w)


def band(p):
    for lo, hi in BANDS:
        if lo <= p < hi:
            return f"{int(lo * 100)}-{int(min(hi, 1) * 100)}"
    return None


def k_bucket(k):
    if k < K_EDGES[0] or k >= K_EDGES[-1]:
        return None
    for i in range(len(K_EDGES) - 1):
        if K_EDGES[i] <= k < K_EDGES[i + 1]:
            return [1.0, 1.5, 2.0][i]
    return None


class TailTable:
    """Walk-forward side-specific hit table. update() only with legs graded strictly before as_of."""

    def __init__(self, prior_strength=200.0):
        self.cells = {}
        self.a = prior_strength

    def key(self, sport, stat, side, kb):
        return (sport, stat, side, kb)

    def update(self, sport, stat, side, kb, hit):
        c = self.cells.setdefault(self.key(sport, stat, side, kb), [0, 0])
        c[0] += hit
        c[1] += 1

    def predict(self, sport, stat, side, kb):
        prior = phi(kb)
        c = self.cells.get(self.key(sport, stat, side, kb))
        if not c:
            return prior, 0
        return (c[0] + self.a * prior) / (c[1] + self.a), c[1]


def shadow_row(leg, history, table):
    """leg: {sport, stat, side ('yes' floor | 'no' ceiling), rung, ask, bid, as_of}
    history: list of prior games (dicts with the stat and volume field), strictly before as_of, oldest first."""
    sport, stat = leg["sport"], leg["stat"]
    vals = [g[stat] for g in history][-20:]
    row = {"schema": SCHEMA, "leg": leg.get("ticker"), "sport": sport, "stat": stat, "side": leg["side"],
           "as_of": leg["as_of"], "shadow_stake_usd": 0.0}
    ask, bid = leg.get("ask"), leg.get("bid")
    mid = (ask + bid) / 2 if ask is not None and bid is not None and bid > 0 else None
    mid = None if mid is None else round(mid, 4)
    row["mid"] = mid
    row["quote_width"] = None if mid is None else round(ask - bid, 4)
    row["price_band"] = band(mid) if mid is not None else None
    row["ext003_band_offset"] = 0.0
    row["quote_role_ask_minus_mid"] = None if mid is None else round(ask - mid, 4)
    if len(vals) >= 10 and statistics.pstdev(vals) > 0:
        M, mu, sd = statistics.median(vals), statistics.fmean(vals), statistics.pstdev(vals)
        k = (M - leg["rung"]) / sd if leg["side"] == "yes" else (leg["rung"] - M) / sd
        kb = k_bucket(k)
        row.update(median_prior=M, mean_prior=round(mu, 3), sd_prior=round(sd, 3),
                   skew_sd=round((mu - M) / sd, 3), k=round(k, 3), k_bucket=kb)
        if kb is not None:
            row["p_symmetric_normal"] = round(phi(kb), 4)
            p_tab, n_tab = table.predict(sport, stat, "floor" if leg["side"] == "yes" else "ceil", kb)
            row["p_side_table"] = round(p_tab, 4)
            row["side_table_n"] = n_tab
            row["gap_table_minus_symmetric_pp"] = round(100 * (p_tab - phi(kb)), 2)
    hv, hr = HALF_LIFE.get((sport, stat), (None, 10))
    full = [g[stat] for g in history][-80:]
    if full:
        if hv is None:
            row["proj_halflife"] = round(ewma(full, hr), 3)
        else:
            vf = VOLUME.get(sport) or VOLUME.get(f"{sport}_{stat}")
            fv = [g[vf] for g in history][-80:]
            den = ewma(fv, hr)
            row["proj_halflife"] = round(ewma(fv, hv) * (ewma(full, hr) / den), 3) if den > 0 else None
        row["halflife_used"] = [hv, hr]
    row["p_use"] = mid  # unchanged: the tight mid is the leg probability
    row["flags"] = []
    if row.get("gap_table_minus_symmetric_pp") is not None and row["gap_table_minus_symmetric_pp"] <= -2.0:
        row["flags"].append("S569-1_symmetric_overstates_ceiling")
    return row


def selftest():
    t = TailTable()
    for i in range(400):
        t.update("nba", "pts", "ceil", 2.0, 1 if i % 16 else 0)  # 93.75% hit
    hist = [{"pts": p, "min": 32} for p in [18, 22, 25, 19, 30, 21, 17, 24, 26, 20, 23, 35, 19, 22, 28]]
    leg = {"ticker": "TEST", "sport": "nba", "stat": "pts", "side": "no", "rung": 31.5, "ask": 0.95, "bid": 0.93,
           "as_of": "2026-12-20T18:00:00Z"}
    r = shadow_row(leg, hist, t)
    print(json.dumps(r, indent=1))
    assert r["p_use"] == 0.94 and r["shadow_stake_usd"] == 0.0 and r["ext003_band_offset"] == 0.0
    assert r["k_bucket"] == 2.0 and r["p_side_table"] < r["p_symmetric_normal"]
    assert "S569-1_symmetric_overstates_ceiling" in r["flags"]
    print("selftest ok")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
