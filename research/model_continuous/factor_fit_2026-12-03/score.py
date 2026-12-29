"""Scorer for factor_fit_2026-12-03 (frozen in PREREG.md, commit c381fc626).

--dry: synthetic outcomes from the ask, writes dry/. Real run writes out/.
Uses the existing R5 candle/universe cache; does not regenerate it.
"""
from __future__ import annotations

import glob
import json
import os
import sys
import datetime as dt

import numpy as np
import pandas as pd
import pickle

H = os.path.dirname(os.path.abspath(__file__))
P = os.path.dirname(H)
OVERNIGHT = os.path.join(P, "overnight_2026-12-02")
R5 = os.path.join(OVERNIGHT, "r5_ext_props_hist")
sys.path.insert(0, OVERNIGHT)
from common import brier, ll, fee, cboot, holm, logit, logfit, logpred, boot_coef  # noqa: E402

DRY = "--dry" in sys.argv
OUTD = os.path.join(H, "dry" if DRY else "out")
os.makedirs(OUTD, exist_ok=True)

SPLIT = "2026-03-06"
TO_G = {"TB": "TBL", "NJ": "NJD", "SJ": "SJS", "LA": "LAK"}
PSEUDO_SAVES, PSEUDO_SA, SV_CENTER, SV_SD = 90.5, 100.0, 0.905, 0.025


def gcode(t: str) -> str:
    return TO_G.get(t, t)


def espn_index():
    idx = {}
    for f in glob.glob(os.path.join(R5, "cache", "espn", "nhl_*.json")):
        for e in json.load(open(f)):
            t = dt.datetime.fromisoformat(e["date"].replace("Z", "+00:00"))
            for d in {(t - dt.timedelta(hours=5)).date(), (t - dt.timedelta(hours=8)).date()}:
                code = e["away"] + e["home"]
                idx.setdefault((str(d), code), (e["away"], e["home"]))
    return idx


def event_code(event: str) -> str:
    return event.split("-")[1][7:]


TEAMS = sorted(
    {
        "ANA", "BOS", "BUF", "CAR", "CBJ", "CGY", "CHI", "COL", "DAL", "DET",
        "EDM", "FLA", "LAK", "LA", "MIN", "MTL", "NJD", "NJ", "NSH", "NYI",
        "NYR", "OTT", "PHI", "PIT", "SEA", "SJS", "SJ", "STL", "TBL", "TB",
        "TOR", "UTA", "VAN", "VGK", "WPG", "WSH",
    },
    key=len,
    reverse=True,
)


def player_team(ticker: str, event: str) -> str | None:
    suf = ticker[len(event) + 1 :]
    for t in TEAMS:
        if suf.startswith(t):
            return t
    return None


def build_goalie_features() -> pd.DataFrame:
    G = pickle.load(open("/workspace/master-betting/research/analysis/nhl_goalies.pkl", "rb")).copy()
    G["date"] = pd.to_datetime(G["date"])
    G = G.sort_values(["pid", "date"])
    G["sa"] = G["sa"].astype(float)
    G["saves"] = G["saves"].astype(float)
    G["prior_saves"] = G.groupby("pid")["saves"].cumsum() - G["saves"]
    G["prior_sa"] = G.groupby("pid")["sa"].cumsum() - G["sa"]
    G["sv_prior"] = (G["prior_saves"] + PSEUDO_SAVES) / (G["prior_sa"] + PSEUDO_SA)
    G["sv_z"] = (G["sv_prior"] - SV_CENTER) / SV_SD
    G = G.sort_values(["team", "date"])
    prev = G.groupby("team")["date"].shift(1)
    G["team_rest"] = (G["date"] - prev).dt.days
    G["team_b2b"] = (G["team_rest"] == 1).astype(float)
    G["f"] = G["sv_z"] * G["team_b2b"]
    G["date_s"] = G["date"].dt.strftime("%Y-%m-%d")
    return G.set_index(["date_s", "team"])[["f", "sv_z", "team_b2b", "pid", "prior_sa", "sv_prior"]]


def load_sides(idx, feat) -> tuple[pd.DataFrame, dict]:
    U = [u for u in json.load(open(os.path.join(R5, "cache", "universe.json"))) if u["league"] == "NHL_GOALAST"]
    Umap = {u["ticker"]: u for u in U}
    rows = []
    n_candle = n_noquote = n_badrange = n_scalar = n_noyes = 0
    for line in open(os.path.join(R5, "cache", "candles.jsonl")):
        d = json.loads(line)
        u = Umap.get(d["ticker"])
        if u is None:
            continue
        n_candle += 1
        if u["result"] not in ("yes", "no"):
            n_scalar += 1
            continue
        cs = [c for c in d["c"] if c["ts"] <= u["start_ts"] and c["bid"] is not None and c["ask"] is not None]
        if not cs:
            n_noquote += 1
            continue
        c = max(cs, key=lambda c: c["ts"])
        bid, ask = float(c["bid"]), float(c["ask"])
        if bid > 1 or ask > 1:
            bid, ask = bid / 100, ask / 100
        if not (0 < bid <= ask < 1):
            n_badrange += 1
            continue
        if not (0.02 <= ask <= 0.98):
            n_noyes += 1
            continue
        y = 1 if u["result"] == "yes" else 0
        rows.append(
            dict(
                ticker=u["ticker"],
                series=u["series"],
                event=u["event"],
                g=u["event"].split("-")[1],
                date=u["date"],
                a=ask,
                y=y,
                start_ts=u["start_ts"],
            )
        )
    D = pd.DataFrame(rows).drop_duplicates(["ticker"])
    n_yes = len(D)
    # join teams + opposing starter
    n_no_espn = n_no_pteam = n_side_mismatch = n_no_goalie = 0
    recs = []
    for r in D.itertuples(index=False):
        code = event_code(r.event)
        eh = idx.get((r.date, code))
        if eh is None:
            n_no_espn += 1
            continue
        away, home = eh
        pt = player_team(r.ticker, r.event)
        if pt is None:
            n_no_pteam += 1
            continue
        ptg, ag, hg = gcode(pt), gcode(away), gcode(home)
        if ptg not in (ag, hg):
            n_side_mismatch += 1
            continue
        opp = hg if ptg == ag else ag
        key = (r.date, opp)
        if key not in feat.index:
            n_no_goalie += 1
            continue
        fr = feat.loc[key]
        if isinstance(fr, pd.DataFrame):
            fr = fr.iloc[0]
        recs.append(
            dict(
                ticker=r.ticker,
                series=r.series,
                event=r.event,
                g=r.g,
                date=r.date,
                a=r.a,
                y=r.y,
                f=float(fr["f"]),
                sv_z=float(fr["sv_z"]),
                team_b2b=float(fr["team_b2b"]),
                opp=opp,
                prior_sa=float(fr["prior_sa"]),
            )
        )
    S = pd.DataFrame(recs)
    S["test"] = S["date"] >= SPLIT
    if DRY and len(S):
        S["y"] = (np.random.default_rng(1).random(len(S)) < S.a).astype(int)
    meta = dict(
        universe_nhl=len(U),
        candles_matched=n_candle,
        dropped_scalar=n_scalar,
        dropped_noquote=n_noquote,
        dropped_badrange=n_badrange,
        dropped_ask_out_of_band=n_noyes,
        yes_sides_priced=n_yes,
        dropped_no_espn=n_no_espn,
        dropped_no_player_team=n_no_pteam,
        dropped_side_mismatch=n_side_mismatch,
        dropped_no_goalie=n_no_goalie,
        n_joined=int(len(S)),
        n_train=int((~S.test).sum()) if len(S) else 0,
        n_test=int(S.test.sum()) if len(S) else 0,
        n_train_games=int(S.loc[~S.test, "g"].nunique()) if len(S) else 0,
        n_test_games=int(S.loc[S.test, "g"].nunique()) if len(S) else 0,
        n_train_b2b_games=int(S.loc[(~S.test) & (S.team_b2b == 1), "g"].nunique()) if len(S) else 0,
        n_test_b2b_games=int(S.loc[S.test & (S.team_b2b == 1), "g"].nunique()) if len(S) else 0,
        split=SPLIT,
        dry=DRY,
        prereg_commit="c381fc626",
    )
    return S, meta


def main():
    idx = espn_index()
    feat = build_goalie_features()
    S, meta = load_sides(idx, feat)
    tr, te = S[~S.test].copy(), S[S.test].copy()
    rec = []

    def add(stat, r, extra=None):
        d = dict(stat=stat, est=r.get("est"), lo=r.get("lo"), hi=r.get("hi"), p=r.get("p"), n=r.get("n"), n_games=r.get("n_games"))
        if extra:
            d.update(extra)
        rec.append(d)

    # 1. g on TRAIN
    if len(tr) < 50 or tr.g.nunique() < 5:
        add("coef_g", dict(est=None, lo=None, hi=None, p=1.0, n=int(len(tr)), n_games=int(tr.g.nunique())))
        b0 = b1 = None
    else:
        Xtr = np.column_stack([logit(tr.a), tr.f])
        b0 = logfit(logit(tr.a), tr.y)
        b1 = logfit(Xtr, tr.y)
        lo, hi, se = boot_coef(Xtr, tr.y.values, tr.g.values, 2)
        z = b1[2] / se if se > 0 else 0
        import math
        p = float(2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2)))))
        add("coef_g", dict(est=float(b1[2]), lo=lo, hi=hi, p=p, n=len(tr), n_games=int(tr.g.nunique())),
            extra=dict(intercept=float(b1[0]), coef_logit_ask=float(b1[1]), se=float(se),
                       base_intercept=float(b0[0]), base_coef_logit_ask=float(b0[1]),
                       factor_sd_train=float(tr.f.std()), factor_mean_train=float(tr.f.mean())))

    # 2-4 on TEST
    if b1 is None or len(te) < 50:
        for st in ("dBrier_vs_ask", "value_hit_minus_ask_pts", "value_fee_adj_r_cents"):
            add(st, dict(est=None, lo=None, hi=None, p=1.0, n=int(len(te)), n_games=int(te.g.nunique()) if len(te) else 0))
        dll = None
        n_value = 0
    else:
        Xte = np.column_stack([logit(te.a), te.f])
        p1 = logpred(b1, Xte)
        ya, ga, aa = te.y.values, te.g.values, te.a.values
        r = cboot(brier(p1, ya) - brier(aa, ya), ga)
        add("dBrier_vs_ask", r)
        dll = cboot(ll(p1, ya) - ll(aa, ya), ga)  # descriptive only
        sel = (p1 - te.a.values - fee(te.a.values)) > 0
        xv, gv = te[sel], te.loc[sel, "g"]
        n_value = int(sel.sum())
        if n_value == 0:
            add("value_hit_minus_ask_pts", dict(est=None, lo=None, hi=None, p=1.0, n=0, n_games=0))
            add("value_fee_adj_r_cents", dict(est=None, lo=None, hi=None, p=1.0, n=0, n_games=0))
        else:
            add("value_hit_minus_ask_pts", cboot((xv.y - xv.a) * 100, xv.g),
                extra=dict(hit=float(xv.y.mean()), ask=float(xv.a.mean())))
            add("value_fee_adj_r_cents", cboot((xv.y - xv.a - fee(xv.a)) * 100, xv.g),
                extra=dict(hit=float(xv.y.mean()), ask=float(xv.a.mean())))
        te = te.copy()
        te["p_factor"] = p1
        te["value"] = sel.astype(int)
        tr = tr.copy()
        tr["p_factor"] = logpred(b1, np.column_stack([logit(tr.a), tr.f]))

    R = pd.DataFrame(rec)
    # Holm only on the four preregistered tests (all rows in rec except we have exactly those names)
    holm_stats = ["coef_g", "dBrier_vs_ask", "value_hit_minus_ask_pts", "value_fee_adj_r_cents"]
    R["holm_p"] = np.nan
    mask = R.stat.isin(holm_stats)
    R.loc[mask, "holm_p"] = holm(R.loc[mask, "p"].fillna(1).values)

    # promotion rule
    def ci_above0(row):
        return row.est is not None and pd.notna(row.lo) and float(row.lo) > 0

    def ci_below0(row):
        return row.est is not None and pd.notna(row.hi) and float(row.hi) < 0

    rows = {s: R[R.stat == s].iloc[0] for s in holm_stats if (R.stat == s).any()}
    promote = False
    if all(s in rows for s in holm_stats):
        ha, rr, db = rows["value_hit_minus_ask_pts"], rows["value_fee_adj_r_cents"], rows["dBrier_vs_ask"]
        promote = (
            ci_above0(ha) and ci_above0(rr)
            and float(ha.holm_p) < 0.05 and float(rr.holm_p) < 0.05
            and ci_below0(db)
        )
    meta["promote"] = bool(promote)
    meta["decision"] = "PROMOTE_CANDIDATE" if promote else "NULL"
    if dll is not None:
        meta["dLogloss_vs_ask_descriptive"] = dict(est=dll["est"], lo=dll["lo"], hi=dll["hi"], p=dll["p"], n=dll["n"], n_games=dll["n_games"])
    meta["n_value_test"] = int(n_value)

    R.to_csv(os.path.join(OUTD, "results.csv"), index=False)
    json.dump(meta, open(os.path.join(OUTD, "meta.json"), "w"), indent=1)
    # keep a compact TEST frame for audit (not needed to regenerate cache)
    cols = [c for c in ["ticker", "series", "g", "date", "a", "y", "f", "sv_z", "team_b2b", "opp", "test", "p_factor", "value"] if c in te.columns or c in S.columns]
    S_out = pd.concat([tr, te], ignore_index=True) if "p_factor" in tr.columns else S
    S_out.to_parquet(os.path.join(OUTD, "joined_sides.parquet"), index=False)

    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 20)
    print(json.dumps(meta, indent=1))
    print(R.to_string(index=False))
    print("DECISION", meta["decision"])


if __name__ == "__main__":
    main()
