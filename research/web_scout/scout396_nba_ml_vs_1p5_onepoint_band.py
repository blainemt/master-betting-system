#!/usr/bin/env python3
"""Scout #396: NBA Kalshi moneyline vs the 1.5 spread rungs -> implied one-point margin bands, in the 35-65c band.
Read-only. Inputs:
  - live public Kalshi API snapshot (KXNBAGAME, KXNBASPREAD, KXNBATOTAL) saved to scout396_kalshi_nba_ml_spread_snapshot.json
  - hourly candlesticks saved earlier to scout396_kalshi_nba_ml_1p5_candles.json
  - ESPN core API closing spreads/MLs for 2023-24..2025-26 saved to scout396_espn_nba_hist_odds.json
  - data/nba_factors/team_games.pkl (final margins, 2023-24..2025-26) and data/raw/nba_v2/summary (2026-27 so far)
Exploratory, not preregistered.
"""
import json, collections, datetime as dt, statistics as st, math, glob, os
import pandas as pd

BASE = "/workspace/master-betting"
WS = os.path.join(BASE, "research/web_scout")
PT = dt.timezone(dt.timedelta(hours=-8))

def fl(x):
    return None if x in (None, "") else float(x)

# ---------- historical ----------
odds = json.load(open(os.path.join(WS, "scout396_espn_nba_hist_odds.json")))
tg = pd.read_pickle(os.path.join(BASE, "data/nba_factors/team_games.pkl"))
g = tg[tg.home == 1].drop_duplicates("gid")
g = g[g.season.isin([2023, 2024, 2025])]

def pick(items):
    for prov in ["DraftKings", "ESPN BET"]:
        for i in items:
            if i["provider"] == prov and i["home_close_spread"] not in (None, "", "OFF"):
                try:
                    return float(i["home_close_spread"].replace("+", "")), prov, i
                except Exception:
                    pass
    for i in items:
        if "Live" in (i["provider"] or ""):
            continue
        if i["home_close_spread"] not in (None, "", "OFF"):
            try:
                return float(i["home_close_spread"].replace("+", "")), i["provider"], i
            except Exception:
                pass
    return None, None, None

def amer(x):
    x = float(x)
    return 100 / (x + 100) if x > 0 else -x / (-x + 100)

rows = []
for _, r in g.iterrows():
    sp, prov, it = pick(odds.get(str(r.gid), []))
    if sp is None:
        continue
    hm = float(r.margin)
    fm = hm if sp <= 0 else -hm
    ml = None
    try:
        h = amer(it["home_ml_close"]); a = amer(it["away_ml_close"])
        ph = h / (h + a)
        ml = ph if sp <= 0 else 1 - ph
    except Exception:
        pass
    rows.append(dict(season=int(r.season), spread=abs(sp), fm=fm, mlfav=ml, provider=prov))
H = pd.DataFrame(rows).dropna(subset=["mlfav"])

def se_prop(x):
    n = len(x)
    p = float(x.mean()) if n else float("nan")
    return (p * (1 - p) / n) ** 0.5 if n else float("nan")

print("=== Historical NBA one-point margins, closing lines (DraftKings, else ESPN BET), 2023-24..2025-26 ===")
print(f"games with close spread+ML: {len(H)} by season {H.groupby('season').size().to_dict()} providers {H.provider.value_counts().to_dict()}")
print(f"P(|margin|=1) all games: {(H.fm.abs()==1).mean():.4f}; fav wins by 1: {(H.fm==1).mean():.4f}; dog wins by 1: {(H.fm==-1).mean():.4f}")
print("by |spread| bucket: n, P(fav wins by 1), P(dog wins by 1)")
for lo, hi in [(0, 2.5), (3, 5.5), (6, 8.5), (9, 11.5), (12, 30)]:
    gg = H[(H.spread >= lo) & (H.spread <= hi)]
    print(f"  spread {lo}-{hi}: n={len(gg)} fav_by1={(gg.fm==1).mean():.4f} (se {se_prop((gg.fm==1).astype(float)):.4f}) dog_by1={(gg.fm==-1).mean():.4f} (se {se_prop((gg.fm==-1).astype(float)):.4f}) fav_win={(gg.fm>0).mean():.4f}")

# team-level rows keyed by the team's own no-vig ML probability
fav = pd.DataFrame({"p": H.mlfav, "q1": (H.fm == 1).astype(float), "q2": (H.fm == -1).astype(float), "season": H.season, "side": "fav"})
dog = pd.DataFrame({"p": 1 - H.mlfav, "q1": (H.fm == -1).astype(float), "q2": (H.fm == 1).astype(float), "season": H.season, "side": "dog"})
T = pd.concat([fav, dog])
print("by team no-vig ML band: n team-rows, q1 = P(team wins by exactly 1), q2 = P(team loses by exactly 1)")
hist_band = {}
for lo, hi in [(0.0, 0.35), (0.35, 0.45), (0.45, 0.55), (0.55, 0.65), (0.65, 1.01), (0.35, 0.65)]:
    gg = T[(T.p >= lo) & (T.p < hi)]
    hist_band[(lo, hi)] = (len(gg), gg.q1.mean(), gg.q2.mean())
    print(f"  ML {lo:.2f}-{hi:.2f}: n={len(gg)} q1={gg.q1.mean():.4f} (se {se_prop(gg.q1):.4f}) q2={gg.q2.mean():.4f} (se {se_prop(gg.q2):.4f}) q1+q2={gg.q1.mean()+gg.q2.mean():.4f}")
print("35-65 band by season:")
for s, gg in T[(T.p >= 0.35) & (T.p < 0.65)].groupby("season"):
    print(f"  season {s}: n={len(gg)} q1={gg.q1.mean():.4f} q2={gg.q2.mean():.4f}")

# 2026-27 so far (inspected; holdout must be post-Dec-23 2026-27)
r27 = []
for fpath in sorted(glob.glob(os.path.join(BASE, "data/raw/nba_v2/summary/*.json"))):
    try:
        d = json.load(open(fpath))
    except Exception:
        continue
    comp = d.get("header", {}).get("competitions", [{}])[0]
    if not comp.get("status", {}).get("type", {}).get("completed"):
        continue
    cs = {c["homeAway"]: c for c in comp.get("competitors", [])}
    if "home" not in cs:
        continue
    pc = d.get("pickcenter") or []
    pc = pc[0] if pc else {}
    if pc.get("spread") is None:
        continue
    hs, as_ = float(cs["home"]["score"]), float(cs["away"]["score"])
    sp = float(pc["spread"])
    fm = hs - as_ if sp <= 0 else as_ - hs
    ml = None
    try:
        h = amer(pc["homeTeamOdds"]["moneyLine"]); a = amer(pc["awayTeamOdds"]["moneyLine"])
        ph = h / (h + a)
        ml = ph if sp <= 0 else 1 - ph
    except Exception:
        pass
    r27.append(dict(spread=abs(sp), fm=fm, mlfav=ml, date=comp.get("date", "")[:10]))
S = pd.DataFrame(r27)
print(f"=== 2026-27 NBA so far (on disk, {S.date.min()}..{S.date.max()}): n={len(S)} P(|margin|=1)={(S.fm.abs()==1).mean():.4f} ===")
S2 = S.dropna(subset=["mlfav"])
Tf = pd.DataFrame({"p": S2.mlfav, "q1": (S2.fm == 1).astype(float), "q2": (S2.fm == -1).astype(float)})
Td = pd.DataFrame({"p": 1 - S2.mlfav, "q1": (S2.fm == -1).astype(float), "q2": (S2.fm == 1).astype(float)})
T27 = pd.concat([Tf, Td])
for lo, hi in [(0.35, 0.65), (0.45, 0.55)]:
    gg = T27[(T27.p >= lo) & (T27.p < hi)]
    print(f"  ML {lo:.2f}-{hi:.2f}: n={len(gg)} q1={gg.q1.mean():.4f} (se {se_prop(gg.q1):.4f}) q2={gg.q2.mean():.4f} (se {se_prop(gg.q2):.4f})")
for lo, hi in [(0, 2.5), (3, 5.5), (6, 8.5), (9, 30)]:
    gg = S[(S.spread >= lo) & (S.spread <= hi)]
    print(f"  spread {lo}-{hi}: n={len(gg)} fav_by1={(gg.fm==1).mean():.4f} dog_by1={(gg.fm==-1).mean():.4f}")

# ---------- Kalshi hourly panel ----------
D = json.load(open(os.path.join(WS, "scout396_kalshi_nba_ml_1p5_candles.json")))
def series(c):
    out = {}
    for k in c:
        b = fl(k.get("yes_bid", {}).get("close_dollars")); a = fl(k.get("yes_ask", {}).get("close_dollars"))
        if b is None or a is None:
            continue
        out[k["end_period_ts"]] = (b, a, (a + b) / 2)
    return out
C = {t: series(c) for t, c in D["candles"].items()}
games = collections.defaultdict(lambda: {"ml": {}, "sp": collections.defaultdict(dict)})
for m in D["ml_markets"]:
    games[m["event_ticker"].split("-", 1)[1]]["ml"][m["ticker"].rsplit("-", 1)[1]] = m["ticker"]
for m in D["spread_markets"]:
    t = m["ticker"].rsplit("-", 1)[1]
    games[m["event_ticker"].split("-", 1)[1]]["sp"]["".join(ch for ch in t if ch.isalpha())][float(m["floor_strike"])] = m["ticker"]

panel = []
for gk, G in sorted(games.items()):
    teams = list(G["ml"])
    if len(teams) != 2:
        continue
    for t in teams:
        o = [x for x in teams if x != t][0]
        mt = G["ml"].get(t); w = G["sp"][t].get(1.5); p = G["sp"][o].get(1.5)
        if not (w and p and mt in C):
            continue
        for ts in sorted(C[mt]):
            if ts in C.get(w, {}) and ts in C.get(p, {}):
                mb, ma, mm = C[mt][ts]; wb, wa, wm = C[w][ts]; pb, pa, pm = C[p][ts]
                if wa - wb > 0.06 or pa - pb > 0.06 or ma - mb > 0.06 or wm <= 0.01 or pm <= 0.01 or mm <= 0.01:
                    continue
                panel.append(dict(g=gk, t=t, ts=ts, ml=mm, ml_bid=mb, ml_ask=ma, w=wm, w_bid=wb, w_ask=wa,
                                  p=pm, p_bid=pb, p_ask=pa, q1=mm - wm, q2=(1 - pm) - mm,
                                  viol=(ma < wb) or (mb > 1 - pb), day=gk[2:7]))
P = pd.DataFrame(panel)
print()
print(f"=== Kalshi NBA hourly panel (candlesticks fetched {D['fetched_utc']}), ML vs 1.5 rungs, books <=6c wide ===")
print(f"team-hours {len(P)}, games {P.g.nunique()}, range {dt.datetime.fromtimestamp(P.ts.min(), PT):%m-%d %H:%M} .. {dt.datetime.fromtimestamp(P.ts.max(), PT):%m-%d %H:%M} PT")
print("Kalshi-implied q1 = mid(ML team) - mid(team wins by >1.5); q2 = [1 - mid(opp wins by >1.5)] - mid(ML team)")

def summarize(R, label):
    if len(R) == 0:
        print(f"  {label}: n=0"); return
    # game-clustered se of mean
    gm = R.groupby("g")[["q1", "q2"]].mean()
    se1 = gm.q1.std(ddof=1) / math.sqrt(len(gm)) if len(gm) > 1 else float("nan")
    se2 = gm.q2.std(ddof=1) / math.sqrt(len(gm)) if len(gm) > 1 else float("nan")
    print(f"  {label}: team-hours={len(R)} games={R.g.nunique()} q1={R.q1.mean():.4f} (game-clustered se {se1:.4f}) q2={R.q2.mean():.4f} (se {se2:.4f}) q1+q2={(R.q1+R.q2).mean():.4f} violations={int(R.viol.sum())}")

for scope, RR in [("all open NBA games", P), ("Dec 23 games", P[P.day == "DEC23"]), ("Dec 25 games", P[P.day == "DEC25"])]:
    print(scope)
    summarize(RR, "all ML")
    for lo, hi in [(0.35, 0.45), (0.45, 0.55), (0.55, 0.65), (0.35, 0.65)]:
        summarize(RR[(RR.ml >= lo) & (RR.ml < hi + (0.0 if hi < 0.65 else 0.001))], f"ML {lo:.2f}-{hi:.2f}")

last = P.sort_values("ts").groupby(["g", "t"]).tail(1)
print(f"latest hourly candle per team ({dt.datetime.fromtimestamp(last.ts.max(), PT):%m-%d %H:%M} PT)")
summarize(last, "all ML")
summarize(last[(last.ml >= 0.35) & (last.ml <= 0.65)], "ML 35-65")
summarize(last[(last.ml >= 0.45) & (last.ml < 0.55)], "ML 45-55")

# executable check: buying the one-point band = buy ML at ask, sell 'wins by >1.5' at bid; payoff 1 iff team wins by exactly 1
P["band_cost_win1"] = P.ml_ask - P.w_bid          # cost of long ML + short 'team by >1.5'
P["band_cost_lose1"] = (1 - P.p_bid) - P.ml_bid   # cost of long 'team +1.5' (= sell opp by>1.5 at bid) + short ML at bid
print("executable one-point band cost (ask-side), mean:")
for lo, hi, lab in [(0.0, 1.0, "all ML"), (0.35, 0.65, "ML 35-65")]:
    RR = P[(P.ml >= lo) & (P.ml <= hi)]
    print(f"  {lab}: cost(win by 1)={RR.band_cost_win1.mean():.4f} cost(lose by 1)={RR.band_cost_lose1.mean():.4f} n={len(RR)}")

# ML hourly moves and the 1.5 rungs: does the one-point band distort right after ML moves?
P = P.sort_values(["g", "t", "ts"])
P["ml_prev"] = P.groupby(["g", "t"]).ml.shift(1)
P["ts_prev"] = P.groupby(["g", "t"]).ts.shift(1)
P["q1_prev"] = P.groupby(["g", "t"]).q1.shift(1)
Mv = P[(P.ts - P.ts_prev == 3600)].copy()
Mv["dmv"] = Mv.ml - Mv.ml_prev
big = Mv[Mv.dmv.abs() >= 0.03]
print(f"team-hours with |ML mid change| >= 3c within one hour (spread books live): {len(big)}; mean q1 after move {big.q1.mean():.4f} vs before {big.q1_prev.mean():.4f}; all consecutive hours mean q1 {Mv.q1.mean():.4f}")

# ---------- live snapshot ----------
import urllib.request
def get(u):
    return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "scout396/1.0"}), timeout=25).read())
def allm(series):
    out, cur = [], ""
    for _ in range(10):
        u = f"https://api.elections.kalshi.com/trade-api/v2/markets?series_ticker={series}&status=open&limit=200" + (f"&cursor={cur}" if cur else "")
        j = get(u); out += j.get("markets", []); cur = j.get("cursor") or ""
        if not cur:
            break
    return out
snap = {"snapshot_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
for s in ["KXNBAGAME", "KXNBASPREAD", "KXNBATOTAL", "KXNBATEAMTOTAL"]:
    snap[s] = [{k: m.get(k) for k in ["ticker", "event_ticker", "yes_sub_title", "floor_strike", "yes_bid_dollars", "yes_ask_dollars", "yes_bid_size_fp", "yes_ask_size_fp", "volume_fp", "status"]} for m in allm(s)]
    try:
        snap.setdefault("series_meta", {})[s] = get(f"https://api.elections.kalshi.com/trade-api/v2/series/{s}").get("series", {})
        snap["series_meta"][s] = {k: snap["series_meta"][s].get(k) for k in ["ticker", "fee_type", "fee_multiplier", "title"]}
    except Exception as e:
        snap.setdefault("series_meta", {})[s] = {"error": str(e)}
json.dump(snap, open(os.path.join(WS, "scout396_kalshi_nba_ml_spread_snapshot.json"), "w"))
print()
print(f"=== Live snapshot {snap['snapshot_utc']} ({dt.datetime.fromisoformat(snap['snapshot_utc'].replace('Z','+00:00')).astimezone(PT):%Y-%m-%d %H:%M} PT) ===")
print("series fees:", {k: (v.get("fee_type"), v.get("fee_multiplier")) for k, v in snap["series_meta"].items()})
ML = collections.defaultdict(dict); SP = collections.defaultdict(lambda: collections.defaultdict(dict))
for m in snap["KXNBAGAME"]:
    ML[m["event_ticker"].split("-", 1)[1]][m["ticker"].rsplit("-", 1)[1]] = m
for m in snap["KXNBASPREAD"]:
    t = m["ticker"].rsplit("-", 1)[1]
    SP[m["event_ticker"].split("-", 1)[1]]["".join(ch for ch in t if ch.isalpha())][float(m["floor_strike"])] = m
def mid(m):
    return (float(m["yes_bid_dollars"]) + float(m["yes_ask_dollars"])) / 2
live = []
for gk in sorted(ML):
    if gk not in SP or len(ML[gk]) != 2:
        continue
    teams = list(ML[gk])
    for t in teams:
        o = [x for x in teams if x != t][0]
        w = SP[gk][t].get(1.5); p = SP[gk][o].get(1.5)
        if not (w and p):
            continue
        m = ML[gk][t]
        live.append(dict(g=gk, t=t, ml=mid(m), ml_bid=float(m["yes_bid_dollars"]), ml_ask=float(m["yes_ask_dollars"]),
                         w=mid(w), w_bid=float(w["yes_bid_dollars"]), w_ask=float(w["yes_ask_dollars"]),
                         p=mid(p), p_bid=float(p["yes_bid_dollars"]), p_ask=float(p["yes_ask_dollars"]),
                         q1=mid(m) - mid(w), q2=(1 - mid(p)) - mid(m),
                         viol=(float(m["yes_ask_dollars"]) < float(w["yes_bid_dollars"])) or (float(m["yes_bid_dollars"]) > 1 - float(p["yes_bid_dollars"]))))
        r = live[-1]
        print(f"  {gk} {t}: ML {r['ml_bid']:.2f}/{r['ml_ask']:.2f} by>1.5 {r['w_bid']:.2f}/{r['w_ask']:.2f} opp>1.5 {r['p_bid']:.2f}/{r['p_ask']:.2f} q1 {r['q1']:+.3f} q2 {r['q2']:+.3f}")
L = pd.DataFrame(live)
Lg = L.assign(q=L.q1 + L.q2)
print(f"live team-sides {len(L)} games {L.g.nunique()} mean q1 {L.q1.mean():.4f} mean q2 {L.q2.mean():.4f} violations {int(L.viol.sum())}")
LB = L[(L.ml >= 0.35) & (L.ml <= 0.65)]
print(f"live 35-65: team-sides {len(LB)} games {LB.g.nunique()} mean q1 {LB.q1.mean():.4f} mean q2 {LB.q2.mean():.4f} mean q1+q2 {(LB.q1+LB.q2).mean():.4f}")
L45 = L[(L.ml >= 0.45) & (L.ml < 0.55)]
if len(L45):
    print(f"live 45-55: team-sides {len(L45)} games {L45.g.nunique()} mean q1 {L45.q1.mean():.4f} mean q2 {L45.q2.mean():.4f}")

# ---------- comparison ----------
print()
print("=== Comparison: Kalshi-implied vs historical one-point bands ===")
for lo, hi in [(0.35, 0.45), (0.45, 0.55), (0.55, 0.65), (0.35, 0.65)]:
    hk = (lo, hi if hi != 0.65 else 0.65)
    h = hist_band[(lo, hi)]
    RR = P[(P.ml >= lo) & (P.ml < hi + (0.001 if hi == 0.65 else 0))]
    if len(RR) == 0:
        continue
    print(f"  ML {lo:.2f}-{hi:.2f}: hist q1={h[1]:.4f} q2={h[2]:.4f} | Kalshi panel q1={RR.q1.mean():.4f} q2={RR.q2.mean():.4f} | diff q1={RR.q1.mean()-h[1]:+.4f} q2={RR.q2.mean()-h[2]:+.4f}")
