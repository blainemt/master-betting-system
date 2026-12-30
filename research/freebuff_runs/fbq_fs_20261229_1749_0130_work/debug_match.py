#!/usr/bin/env python3
"""Lightweight local debug: Kalshi<->book event matching only. <512MB."""
import pathlib, re, unicodedata
import pandas as pd
import numpy as np

ROOT = pathlib.Path("/workspace/master-betting")
INP = ROOT / "research/freebuff_runs/fbq_fs_20261229_1353_0082_cross_book_lead_lag_work/inputs"
main = (ROOT / "research/freebuff_runs/fbq_fs_20261229_1749_0130_cross_book_lead_lag.py").read_text()
chunk = main[main.index("MONTHS ="):main.index("def norm_name")]
exec(chunk, globals())

def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()
FULL2CODE = {"NBA": {norm_name(k): v for k, v in NBA_FULL.items()},
             "NFL": {norm_name(k): v for k, v in NFL_FULL.items()},
             "NHL": {norm_name(k): v for k, v in NHL_FULL.items()}}

def name_score(kname, bname):
    kn, bn = norm_name(kname), norm_name(bname)
    if not kn or not bn: return 0
    if kn == bn: return 120
    kt, bt = kn.split(), bn.split()
    if bn.startswith(kn) or kn.startswith(bn): return 105
    if kn in bn or bn in kn: return 95
    sh = set(kt) & set(bt)
    strong = {t for t in sh if len(t) >= 4 and t not in ("state", "university", "college")}
    if strong: return 85
    if sh: return 65
    if kn[:4] == bn[:4]: return 55
    return 0

km = pd.read_parquet(INP / "kalshi_game_meta.parquet")
km["game_key"] = km["sport"].astype(str) + "|" + km["event_ticker"].astype(str).str.split("-", n=1).str[1]
km["kind"] = np.where(km["series"].str.endswith("GAME"), "moneyline",
             np.where(km["series"].str.endswith("SPREAD"), "spread",
             np.where(km["series"].str.endswith("TOTAL"), "total", "other")))
tick_tail = km["ticker"].astype(str).str.rsplit("-", n=1).str[1]
km["sel_code"] = np.where(km["kind"] == "moneyline", tick_tail, None)
sp_match = tick_tail.str.extract(r"^([A-Za-z]+?)(\d+)$")
km["sp_code"] = np.where(km["kind"] == "spread", sp_match[0], None)
km["sel_code"] = np.where(km["kind"] == "spread", km["sp_code"], km["sel_code"])
km["mname"] = np.where(km["kind"] == "moneyline", km["yes_sub_title"].astype(str),
              np.where(km["kind"] == "spread", km["kalshi_title"].astype(str).str.replace(r"\s+wins by over.*$", "", regex=True).str.strip(), None))
cn = km[km["kind"].isin(["moneyline", "spread"]) & km["sel_code"].notna() & km["mname"].notna()].copy()
cn["sel_code"] = cn["sel_code"].astype(str).str.upper()
code_name = {gk: dict(zip(d["sel_code"], d["mname"])) for gk, d in cn.groupby("game_key")}
gcols = km.groupby("game_key", as_index=False).agg(sport=("sport", "first"), slate_date_et=("slate_date_et", "first"), start_utc=("game_start_utc", "first"), game_id=("game_id", "first"))
gcols["start_ns"] = pd.to_datetime(gcols["start_utc"], utc=True, errors="coerce").astype("int64")
gcols["codes"] = gcols["game_key"].map(lambda k: tuple(sorted(code_name.get(k, {}).keys())))
gcols["n_codes"] = gcols["codes"].map(len)
gcols["slate_str"] = gcols["slate_date_et"].astype(str).str.slice(0, 10)
print("gcols by sport\n", gcols.groupby("sport").size().to_dict(), "2codes", gcols[gcols.n_codes == 2].groupby("sport").size().to_dict())
print("sample gcols", gcols.head(3)[["sport", "game_key", "slate_str", "codes"]].to_dict("records"))

bt = pd.read_parquet(INP / "book_game_ticks.parquet", columns=["sport", "event_id", "commence_time", "home_team", "away_team"])
bt["sp"] = bt["sport"].astype(str).str.upper()
be = bt.groupby(["sp", "event_id"], as_index=False).agg(commence_time=("commence_time", "first"), home_team=("home_team", "first"), away_team=("away_team", "first"))
be["comm_ns"] = pd.to_datetime(be["commence_time"], utc=True).astype("int64")
be["et_date"] = pd.to_datetime(be["commence_time"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
be["home_n"] = be["home_team"].map(norm_name); be["away_n"] = be["away_team"].map(norm_name)
print("be by sport", be.groupby("sp").size().to_dict())
print("sample be", be.head(3)[["sp", "event_id", "et_date", "home_team", "away_team"]].to_dict("records"))
be["code_h"] = None; be["code_a"] = None
for sp in ["NBA", "NFL", "NHL"]:
    m = be["sp"] == sp
    be.loc[m, "code_h"] = be.loc[m, "home_n"].map(FULL2CODE[sp])
    be.loc[m, "code_a"] = be.loc[m, "away_n"].map(FULL2CODE[sp])
print("be coded", be[be.code_h.notna()].groupby("sp").size().to_dict())
print("uncoded sample", be[(be.sp.isin(["NBA","NFL","NHL"])) & be.code_h.isna()].head(10)[["sp","home_team","away_team"]].to_dict("records"))

for sp in ["NBA", "NFL", "NHL"]:
    bb = be[(be["sp"] == sp) & be["code_h"].notna() & be["code_a"].notna()]
    lut = {}
    for tr in bb.itertuples(index=False):
        lut.setdefault((str(tr.et_date)[:10], frozenset([tr.code_h, tr.code_a])), []).append(tr)
    em = gcols[(gcols["sport"] == sp) & (gcols["n_codes"] == 2)]
    nok = 0; examples = []
    for r in em.itertuples(index=False):
        cand = lut.get((r.slate_str, frozenset(r.codes)), [])
        best = None
        for tr in cand:
            dt = abs(int(tr.comm_ns) - int(r.start_ns)) / 60e9
            if dt <= 120 and (best is None or dt < best[0]): best = (dt, tr)
        if best: 
            nok += 1
            if len(examples) < 2: examples.append((r.game_key, r.slate_str, r.codes, best[1].event_id, best[1].home_team, best[1].away_team, round(best[0],1)))
    print(sp, "kalshi", len(em), "matched", nok, "examples", examples)
    # diagnostic: codeset-only ignoring date
    lut2 = set(k[1] for k in lut.keys())
    print("  codeset-only overlap games:", int(sum(1 for r in em.itertuples(index=False) if frozenset(r.codes) in lut2)), "lut keys", len(lut))

# NCAAB
bb = be[be["sp"] == "NCAAB"].copy()
em = gcols[(gcols["sport"] == "NCAAB") & (gcols["n_codes"] == 2)]
cnt = 0; ex = []
for r in em.itertuples(index=False):
    if pd.isna(r.start_ns): continue
    cdict = code_name.get(r.game_key, {}); codes = list(r.codes)
    if len(codes) != 2: continue
    cand = bb[bb["et_date"] == r.slate_str].copy()
    if len(cand) == 0: continue
    cand["dt_min"] = (cand["comm_ns"] - int(r.start_ns)).abs() / 60e9
    cand = cand[cand["dt_min"] <= 120]
    if len(cand) == 0: continue
    k0, k1 = codes[0], codes[1]; n0, n1 = cdict.get(k0, ""), cdict.get(k1, "")
    best = None
    for tr in cand.itertuples(index=False):
        a0, a1 = name_score(n0, tr.away_team), name_score(n1, tr.home_team)
        b0, b1 = name_score(n0, tr.home_team), name_score(n1, tr.away_team)
        sA = a0 + a1 if min(a0, a1) >= 55 else -1
        sB = b0 + b1 if min(b0, b1) >= 55 else -1
        sc = max(sA, sB)
        if sc >= 110:
            dtm = float(tr.dt_min)
            if best is None or sc > best[0] or (sc == best[0] and dtm < best[1]): best = (sc, dtm, tr)
    if best:
        cnt += 1
        if len(ex) < 3: ex.append((r.game_key, r.slate_str, codes, (n0, n1), best[2].home_team, best[2].away_team, best[0]))
print("NCAAB matched", cnt, "of", len(em), "examples", ex)
print("NCAAB sample kalshi names", [(r.game_key, r.codes, code_name.get(r.game_key)) for r in em.head(3).itertuples(index=False)])
print("NCAAB sample book", bb.head(3)[["et_date","home_team","away_team"]].to_dict("records"))
