#!/usr/bin/env python3
"""Exp 139 (IDEA-2026-12-02-175): do NHL linemate YES stacks carry most of
Exp 132's same-team lift (L_corr 1.127 [1.007, 1.254], n_pairs=1728,
L_vs_ask_product 0.984)?

PAPER / READ-ONLY / EXPLORATORY. One look (exposed sample). No new RFQs.
No builder/placer change.

Linemate definition (fixed before computing lifts):
  From data/raw/nhl_box (OFF/FINAL only; Oct 7-15 2026 missing).
  Prior game = most recent box game for that team with gameDate < leg day.
  Forwards only, ranked by that game's total TOI; line = (rank-1)//3 + 1.
  A same-team YY pair is LINEMATE iff both skaters are F, both have a prior
  line assignment, and the line numbers match.
  UNKNOWN if either skater has no prior forward-line assignment.
  OTHER = same-team, not linemate, not unknown (different lines, and/or a
  defenseman is in the pair).
  PP units: UNAVAILABLE — these boxscores have no PP TOI field.

Pair construction, h_cell, and L_corr match Exp 132 (same game, different
market root, no nested rungs; L = sum(yi yj)/sum(pi pj), p = ask * h_cell;
h_cell = sum(y)/sum(ask) per league x family x side in the SAME window,
fallback 0.9841 if n<100). Checksum: reproduce NHL YY same-team L_corr
on ask [0.50, 0.94], primary Nov 6-27.

Windows: PRIMARY Nov 6-27; BARRED Nov 28-29 shown apart, not used to pick.
Ask slices: [0.50, 0.94] (Exp 132 cell), [0.65, 0.80] (idea's fair-single
band), and all asks in k_legs.

Success metric (pre-specified): linemate YY lift 95% LCB > 1.10 AND
already-captured RFQ markup on same-team NHL stacks is not higher than
cross-game stacks of matched leg count.

Bootstrap: game-clustered, B=10000, seed 175 for new splits; checksum also
reported at Exp 132's B=1000 seed 132.
"""
from __future__ import annotations
import os, sys, json, glob, math, collections, itertools
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

PT = ZoneInfo("America/Los_Angeles")
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
KPATH = ROOT / "research" / "mass_search" / "data" / "k_legs.parquet"
BOX = ROOT / "data" / "raw" / "nhl_box"
LPE = HERE / "lpe_rfq_dataset.json"
OUT = HERE / "exp139_idea175_results.json"
SUM = HERE / "exp139_idea175_SUMMARY.txt"

MAP = {"LA": "LAK", "NJ": "NJD", "SJ": "SJS", "TB": "TBL"}
TEAMS = ["ANA","BOS","BUF","CAR","CBJ","CGY","CHI","COL","DAL","DET","EDM",
         "FLA","LAK","MIN","MTL","NJD","NSH","NYI","NYR","OTT","PHI","PIT",
         "SEA","SJS","STL","TBL","TOR","UTA","VAN","VGK","WPG","WSH",
         "LA","NJ","SJ","TB"]
EXP132_TARGET = dict(L_corr=1.127, ci95=[1.007, 1.254], n_pairs=1728, L_vs_ask_product=0.984)


def now_pt() -> str:
    return datetime.now(PT).isoformat(timespec="seconds")


def parse_ticker(t):
    p = t.split("-")
    if len(p) < 3 or len(p[1]) < 8:
        return None, None, None
    code = p[1][7:]
    seg = p[2]
    pair = None
    for a in sorted(TEAMS, key=len, reverse=True):
        if code.startswith(a) and code[len(a):] in TEAMS:
            pair = {MAP.get(a, a), MAP.get(code[len(a):], code[len(a):])}
            break
    if not pair:
        return None, None, None
    for tm in sorted(TEAMS, key=len, reverse=True):
        if seg.startswith(tm) and MAP.get(tm, tm) in pair:
            i = len(seg)
            while i > 0 and seg[i - 1].isdigit():
                i -= 1
            num = int(seg[i:]) if seg[i:] else None
            return MAP.get(tm, tm), num, seg
    return None, None, seg


def team_map(evcode, toks):
    best = None
    for la in (2, 3, 4):
        A_, B_ = evcode[:la], evcode[la:]
        if not (2 <= len(B_) <= 4):
            continue
        ok = sum(1 for t in toks if t.startswith(A_) or t.startswith(B_))
        if best is None or ok > best[0]:
            best = (ok, A_, B_)
    return best


def assign_team_exp132(df):
    team = {}
    for g, x in df.groupby("game"):
        props = x[x.family.str.startswith("player_")]
        bm = team_map(x.evcode.iat[0], set(props.tok))
        if not bm:
            continue
        _, A_, B_ = bm
        for idx, tok, fam in zip(x.index, x.tok, x.family):
            if fam.startswith("player_"):
                team[idx] = A_ if tok.startswith(A_) else B_ if tok.startswith(B_) else None
            else:
                team[idx] = None
    return pd.Series(team)


def load_boxes():
    rows = []
    n_files = 0
    for f in glob.glob(str(BOX / "*.json")):
        d = json.load(open(f))
        n_files += 1
        if d.get("gameState") not in ("OFF", "FINAL"):
            continue
        for side in ("awayTeam", "homeTeam"):
            tm = d[side]["abbrev"]
            S = d["playerByGameStats"][side]
            for grp, pos in (("forwards", "F"), ("defense", "D")):
                for p in S.get(grp, []):
                    mm, ss = (p.get("toi") or "0:00").split(":")
                    rows.append(dict(
                        date=d["gameDate"], team=tm, pid=p["playerId"],
                        num=p.get("sweaterNumber"), pos=pos,
                        toi=int(mm) + int(ss) / 60.0, pts=p.get("points", 0),
                    ))
    BX = pd.DataFrame(rows)
    return BX, n_files


def prior_line_tables(BX: pd.DataFrame):
    """last_game[(day, team)] -> dict (num, pos) -> line (F: (rk-1)//3+1; D: (rk-1)//2+1)
    mean_toi[(day, team)] similarly from all prior games (date < day), >=1 gp.
    Lines for D are only used in a pre-specified sensitivity, not the primary tag.
    """
    BX = BX.copy()
    BX["num"] = pd.to_numeric(BX["num"], errors="coerce")
    dates = sorted(BX["date"].unique())
    # last game per team
    last_game = {}  # (team, date) -> assignment dict
    mean_line = {}
    teams = BX["team"].unique()
    # group boxes
    games = BX.groupby(["team", "date"], sort=True)
    team_dates = {tm: sorted(BX.loc[BX.team == tm, "date"].unique()) for tm in teams}
    # last-game assignments keyed by the game date itself
    game_assign = {}
    for (tm, dt), g in games:
        asg = {}
        for pos, width in (("F", 3), ("D", 2)):
            sub = g[g.pos == pos].sort_values("toi", ascending=False)
            # unique num: if duplicate sweater, keep higher TOI
            sub = sub.drop_duplicates("num", keep="first")
            for rk, r in enumerate(sub.itertuples(), start=1):
                if pd.isna(r.num):
                    continue
                asg[(int(r.num), pos)] = (rk - 1) // width + 1
        game_assign[(tm, dt)] = asg
    # for each possible next day we look up last prior date — built on the fly
    return game_assign, team_dates, BX


def lookup_last(game_assign, team_dates, team, day):
    dts = team_dates.get(team)
    if not dts:
        return None, None
    prior = [d for d in dts if d < day]
    if not prior:
        return None, None
    pdt = prior[-1]
    return game_assign.get((team, pdt)), pdt


def mean_prior_assign(BX, team, day, min_gp=1):
    h = BX[(BX.team == team) & (BX.date < day)]
    if h.empty:
        return None
    g = h.groupby(["num", "pos"]).agg(gp=("toi", "size"), toi=("toi", "mean")).reset_index()
    g = g[g.gp >= min_gp]
    asg = {}
    for pos, width in (("F", 3), ("D", 2)):
        sub = g[g.pos == pos].sort_values("toi", ascending=False)
        sub = sub.drop_duplicates("num", keep="first")
        for rk, r in enumerate(sub.itertuples(), start=1):
            if pd.isna(r.num):
                continue
            asg[(int(r.num), pos)] = (rk - 1) // width + 1
    return asg


def win(d):
    return "barred_nov28_29" if d in ("2026-11-28", "2026-11-29") else "primary_nov06_27"


def pooled_h(L):
    g = L.groupby("cell").agg(y=("y", "sum"), a=("ask", "sum"), n=("y", "size"))
    h = (g.y / g.a).where(g.n >= 100, 0.9841)
    return h.to_dict()


def pair_rows(L):
    """Yield per-game lists of same-team YY prop-prop pairs with linemate tags.
    Each item: dict O (yi*yj), E (pi*pj), A (ai*aj), rel_lm (linemate/other/unknown),
    and sensitivity mean-TOI tag.
    """
    out = []  # list of games, each a list of pair dicts
    games = []
    for g, x in L.groupby("game"):
        if len(x) < 2:
            continue
        x = x.reset_index(drop=True)
        y = x.y.values
        a = x.ask.values
        p = x.p.values
        side = x.side.values
        team = x.team.values
        tok = x.tok.values
        root = x.root.values
        pos = x.pos_prior.values
        line = x.line_prior.values
        pos_m = x.pos_mean.values
        line_m = x.line_mean.values
        pairs = []
        ixs, jxs = np.triu_indices(len(x), 1)
        for i, j in zip(ixs, jxs):
            if root[i] == root[j]:
                continue
            if side[i] != "yes" or side[j] != "yes":
                continue
            if not (pd.notna(team[i]) and pd.notna(team[j]) and team[i] == team[j]):
                continue
            if tok[i] == tok[j]:
                continue  # same player different family — not in NHL pts (one family) anyway
            # primary linemate
            def tag(pi, pj, li, lj):
                if pi == "F" and pj == "F" and pd.notna(li) and pd.notna(lj):
                    return "linemate" if li == lj else "other"
                if pd.isna(pi) or pd.isna(pj) or (pi == "F" and pd.isna(li)) or (pj == "F" and pd.isna(lj)):
                    # missing assignment
                    return "unknown"
                return "other"
            pairs.append(dict(
                O=float(y[i] * y[j]), E=float(p[i] * p[j]), A=float(a[i] * a[j]),
                tag=tag(pos[i], pos[j], line[i], line[j]),
                tag_mean=tag(pos_m[i], pos_m[j], line_m[i], line_m[j]),
                both_F=pos[i] == "F" and pos[j] == "F",
            ))
        if pairs:
            out.append(pairs)
            games.append(g)
    return out, games


def lift_and_boot(game_pairs, tag_field, which, rng, B):
    """L_corr and game-clustered bootstrap for pairs with tag == which (or which is 'all')."""
    ng = len(game_pairs)
    O = np.zeros(ng)
    E = np.zeros(ng)
    A = np.zeros(ng)
    N = np.zeros(ng)
    for gi, pairs in enumerate(game_pairs):
        sel = [p for p in pairs if (which == "all" or p[tag_field] == which)]
        if not sel:
            continue
        O[gi] = sum(p["O"] for p in sel)
        E[gi] = sum(p["E"] for p in sel)
        A[gi] = sum(p["A"] for p in sel)
        N[gi] = len(sel)
    n_pairs = int(N.sum())
    n_games = int((N > 0).sum())
    if n_pairs == 0 or E.sum() <= 0:
        return dict(n_pairs=0, n_games=0, L_corr=None, ci95=None, L_vs_ask_product=None,
                    obs_cohits=0, exp_cohits_indep_calibrated=None, flag="empty")
    L = float(O.sum() / E.sum())
    La = float(O.sum() / A.sum()) if A.sum() else None
    pick = rng.integers(0, ng, (B, ng))
    denom = np.maximum(E[pick].sum(1), 1e-12)
    bl = O[pick].sum(1) / denom
    ci = [float(x) for x in np.percentile(bl, [2.5, 97.5])]
    return dict(
        n_pairs=n_pairs, n_games=n_games,
        L_corr=round(L, 3), ci95=[round(ci[0], 3), round(ci[1], 3)],
        L_vs_ask_product=None if La is None else round(La, 3),
        obs_cohits=int(round(O.sum())),
        exp_cohits_indep_calibrated=round(float(E.sum()), 1),
        L_raw=L, ci95_raw=ci, La_raw=La,
    )


def lift_diff(game_pairs, tag_field, a, b, rng, B):
    """Bootstrap L_a - L_b, game-clustered (same resample of games)."""
    ng = len(game_pairs)
    Oa = np.zeros(ng); Ea = np.zeros(ng)
    Ob = np.zeros(ng); Eb = np.zeros(ng)
    for gi, pairs in enumerate(game_pairs):
        sa = [p for p in pairs if p[tag_field] == a]
        sb = [p for p in pairs if p[tag_field] == b]
        if sa:
            Oa[gi] = sum(p["O"] for p in sa); Ea[gi] = sum(p["E"] for p in sa)
        if sb:
            Ob[gi] = sum(p["O"] for p in sb); Eb[gi] = sum(p["E"] for p in sb)
    if Ea.sum() <= 0 or Eb.sum() <= 0:
        return dict(diff=None, ci95=None, n_games_a=int((Ea > 0).sum()), n_games_b=int((Eb > 0).sum()))
    diff0 = Oa.sum() / Ea.sum() - Ob.sum() / Eb.sum()
    pick = rng.integers(0, ng, (B, ng))
    La = Oa[pick].sum(1) / np.maximum(Ea[pick].sum(1), 1e-12)
    Lb = Ob[pick].sum(1) / np.maximum(Eb[pick].sum(1), 1e-12)
    d = La - Lb
    ci = [float(x) for x in np.percentile(d, [2.5, 97.5])]
    return dict(diff=round(float(diff0), 3), ci95=[round(ci[0], 3), round(ci[1], 3)],
                n_games_a=int((Ea > 0).sum()), n_games_b=int((Eb > 0).sum()),
                L_a=round(float(Oa.sum() / Ea.sum()), 3), L_b=round(float(Ob.sum() / Eb.sum()), 3))


# ---------- RFQ markup ----------
def parse_nhl_leg(ticker):
    parts = ticker.split("-")
    if len(parts) < 3:
        return None
    ser = parts[0]
    if "NHL" not in ser:
        return None
    ev = parts[1] if len(parts[1]) > 7 else ""
    game = ev[7:] if ev else None
    team, num, seg = parse_ticker(ticker) if "PTS" in ser or "AST" in ser or "GOAL" in ser or "SHOT" in ser else (None, None, None)
    if team is None and len(parts) >= 3:
        # try anyway
        team, num, seg = parse_ticker(ticker)
    return dict(ser=ser, game=game, team=team, num=num, ticker=ticker)


def rfq_markup(path: Path):
    rows = json.loads(path.read_text())
    recs = []
    for r in rows:
        legs = r.get("legs") or []
        parsed = []
        for item in legs:
            if isinstance(item, (list, tuple)):
                t, s = item[0], (item[1] if len(item) > 1 else None)
            elif isinstance(item, dict):
                t, s = item.get("ticker") or item.get("t"), item.get("side")
            else:
                continue
            info = parse_nhl_leg(t)
            if info:
                info["side"] = s
                parsed.append(info)
        ratios = r.get("ratios") or []
        best = max(ratios) if ratios else None
        filled = r.get("filled_ratio")
        n = r.get("n_legs") or len(legs)
        # same-team NHL stack: 2+ NHL legs, same team, typically YES
        teams = [p["team"] for p in parsed if p.get("team")]
        tc = collections.Counter(teams)
        has_same_team = any(v >= 2 for v in tc.values())
        games = [p["game"] for p in parsed if p.get("game")]
        gc = collections.Counter(games)
        has_same_game = any(v >= 2 for v in gc.values())
        nhl_n = len(parsed)
        if nhl_n >= 2 and not has_same_game:
            kind = "nhl_cross_game"
        elif has_same_team:
            kind = "nhl_same_team_stack"
        elif has_same_game:
            kind = "nhl_same_game_opp_or_unteamed"
        elif nhl_n >= 1:
            kind = "nhl_present_no_stack"
        else:
            kind = "no_nhl"
        recs.append(dict(
            rfq=r.get("rfq"), date=r.get("date"), src=r.get("src"),
            n_legs=int(n), n_nhl=nhl_n, best_ratio=best, filled_ratio=filled,
            markup=None if best is None else 1.0 - best,
            kind=kind, n_same_team_max=max(tc.values()) if tc else 0,
            n_games_nhl=len(gc),
        ))
    df = pd.DataFrame(recs)

    def pack(sub, label):
        if len(sub) == 0:
            return dict(label=label, n=0)
        br = sub.best_ratio.dropna()
        mk = sub.markup.dropna()
        return dict(
            label=label, n=int(len(sub)), n_with_quote=int(len(br)),
            mean_best_ratio=None if br.empty else round(float(br.mean()), 4),
            median_best_ratio=None if br.empty else round(float(br.median()), 4),
            mean_markup=None if mk.empty else round(float(mk.mean()), 4),
            median_markup=None if mk.empty else round(float(mk.median()), 4),
        )

    overall = {k: pack(df[df.kind == k], k) for k in
               ("nhl_same_team_stack", "nhl_cross_game", "nhl_same_game_opp_or_unteamed",
                "nhl_present_no_stack", "no_nhl")}
    # matched n_legs: buckets and pairwise comparison of mean markup
    buckets = []
    for lo, hi in ((2, 10), (11, 20), (21, 30), (31, 50), (51, 80), (2, 10**9)):
        a = df[(df.kind == "nhl_same_team_stack") & (df.n_legs >= lo) & (df.n_legs <= hi)]
        b = df[(df.kind == "nhl_cross_game") & (df.n_legs >= lo) & (df.n_legs <= hi)]
        buckets.append(dict(
            n_legs=f"{lo}-{hi if hi < 10**9 else 'plus'}",
            same_team=pack(a, "same_team"),
            cross_game=pack(b, "cross_game"),
            same_team_markup_higher_than_cross=(
                None if a.markup.dropna().empty or b.markup.dropna().empty
                else bool(a.markup.mean() > b.markup.mean())
            ),
        ))
    # honest limitation: most RFQs are mixed-sport long tickets; markup is on the
    # whole ticket, not an isolated 2-3 linemate stack quote.
    n_cross = int((df.kind == "nhl_cross_game").sum())
    n_st = int((df.kind == "nhl_same_team_stack").sum())
    return dict(
        source=str(path.relative_to(ROOT)),
        n_rfqs=int(len(df)),
        by_kind=overall,
        matched_n_legs_buckets=buckets,
        n_same_team_stack=n_st,
        n_nhl_cross_game=n_cross,
        limitation="Markup is the already-captured quote/posted ratio on the FULL ticket "
                   "(lpe_rfq_dataset.ratios). Almost all RFQs are mixed-sport. This is not a "
                   "maker quote for an isolated 2-3 linemate stack. Cross-game NHL-only comparison "
                   "set is whatever the log already contains (no new RFQs).",
    )


def idea56(days, games):
    days = sorted(d for d in days if pd.notna(d))
    n_days = len(set(days))
    return dict(date_min=min(days) if days else None, date_max=max(days) if days else None,
                n_days=n_days, n_games=int(games),
                flag="TOO SHORT" if n_days < 14 else "ok")


def main():
    K = pd.read_parquet(KPATH)
    sat = (K.model_p_raw >= 0.999) | (K.model_p_raw <= 0.001)
    n_sat = int(sat.sum())
    K = K[~sat].copy()
    N = K[(K.league == "nhl") & (K.family == "player_points")].copy()
    N["y"] = N.y.astype(float)
    N["seg"] = N.ticker.str.split("-")
    N["evcode"] = N.seg.str[1].str[7:]
    N["tok"] = N.seg.str[2]
    N["root"] = N.ticker.str.rsplit("-", n=1).str[0]
    N["win"] = N.day.map(win)
    N["team132"] = assign_team_exp132(N)
    parsed = N.ticker.map(parse_ticker)
    N["team_box"] = parsed.str[0]
    N["num"] = parsed.str[1]
    N["cell"] = N.league + "|" + N.family + "|" + N.side
    # prefer Exp 132 team for same-team (checksum); box team for line lookup
    N["team"] = N["team132"]

    BX, n_box_files = load_boxes()
    game_assign, team_dates, BX2 = prior_line_tables(BX)
    # attach prior last-game line / pos and mean-TOI line / pos
    pos_p, line_p, pos_m, line_m, prior_dt = [], [], [], [], []
    miss_team = 0
    mean_cache = {}
    def masg_of(tm, day):
        key = (tm, day)
        if key not in mean_cache:
            mean_cache[key] = mean_prior_assign(BX2, tm, day, 1)
        return mean_cache[key]
    for r in N.itertuples():
        tm = r.team_box
        if tm is None:
            miss_team += 1
            pos_p.append(None); line_p.append(None); pos_m.append(None); line_m.append(None); prior_dt.append(None)
            continue
        asg, pdt = lookup_last(game_assign, team_dates, tm, r.day)
        pos = line = None
        if asg is not None and pd.notna(r.num):
            num = int(r.num)
            if (num, "F") in asg:
                pos, line = "F", asg[(num, "F")]
            elif (num, "D") in asg:
                pos, line = "D", asg[(num, "D")]
        pos_p.append(pos); line_p.append(line); prior_dt.append(pdt)
        masg = masg_of(tm, r.day)
        mpos = mline = None
        if masg is not None and pd.notna(r.num):
            num = int(r.num)
            if (num, "F") in masg:
                mpos, mline = "F", masg[(num, "F")]
            elif (num, "D") in masg:
                mpos, mline = "D", masg[(num, "D")]
        pos_m.append(mpos); line_m.append(mline)
    N["pos_prior"] = pos_p
    N["line_prior"] = line_p
    N["pos_mean"] = pos_m
    N["line_mean"] = line_m
    N["prior_game_date"] = prior_dt

    coverage = dict(
        nhl_pts_rows=int(len(N)),
        saturated_rows_excluded_from_k_legs=n_sat,
        ticker_team_box=float(N.team_box.notna().mean()),
        ticker_num=float(N.num.notna().mean()),
        team132=float(N.team132.notna().mean()),
        prior_line_assigned=float(pd.Series(line_p).notna().mean()),
        prior_pos=dict(collections.Counter(pos_p)),
        mean_line_assigned=float(pd.Series(line_m).notna().mean()),
        box_files=n_box_files,
        box_games=int(BX.groupby(["date", "team"]).ngroups // 2),
        box_date_min=str(BX.date.min()),
        box_date_max=str(BX.date.max()),
        box_note="Oct 7-15 2026 games absent; no PP TOI in these files so PP units are UNAVAILABLE.",
    )

    slices = {
        "ask_050_094": (0.50, 0.94),
        "ask_065_080": (0.65, 0.80),
        "ask_all": (0.0, 1.0),
    }
    results = {}
    checksum = {}
    rng_new = np.random.default_rng(175)
    B_NEW = 10000
    rng_132 = np.random.default_rng(132)
    B_132 = 1000

    for sl_name, (lo, hi) in slices.items():
        for wname in ("primary_nov06_27", "barred_nov28_29"):
            L = N[(N.win == wname) & (N.ask >= lo) & (N.ask <= hi)].copy()
            if L.empty:
                results[f"{sl_name}|{wname}"] = dict(empty=True)
                continue
            hcell = pooled_h(L)
            L["p"] = L.ask * L.cell.map(hcell).fillna(1.0)
            # only YES legs go into YY pairs; keep all sides out of L? Exp 132 kept all sides
            # but we only form YY. Fine to pass YES-only or all; pair_rows filters YES.
            gp, games = pair_rows(L)
            i56 = idea56(L.day.unique(), L.game.nunique())
            block = {"idea56": i56, "n_legs": int(len(L)), "n_games_in_slice": int(L.game.nunique()),
                     "n_games_with_a_sameteam_YY_pair": len(games)}
            for field, suffix in (("tag", "last_game_toi"), ("tag_mean", "mean_prior_toi")):
                block[suffix] = {}
                for which in ("all", "linemate", "other", "unknown"):
                    block[suffix][which] = lift_and_boot(gp, field, which, rng_new, B_NEW)
                block[suffix]["linemate_minus_other"] = lift_diff(gp, field, "linemate", "other", rng_new, B_NEW)
            results[f"{sl_name}|{wname}"] = block
            if sl_name == "ask_050_094" and wname == "primary_nov06_27":
                # checksum vs Exp 132 at B=1000 seed 132
                chk = lift_and_boot(gp, "tag", "all", rng_132, B_132)
                checksum = dict(
                    this_run=chk,
                    exp132=EXP132_TARGET,
                    n_pairs_match=chk["n_pairs"] == EXP132_TARGET["n_pairs"],
                    L_corr_match_3dp=chk["L_corr"] == EXP132_TARGET["L_corr"],
                    note="Checksum uses Exp 132 seed/B. Small n or L disagreements would mean a construction mismatch; "
                         "we still proceed with the tagged split on the same pair set.",
                )

    rfq = rfq_markup(LPE)

    # success
    prim = results["ask_050_094|primary_nov06_27"]["last_game_toi"]
    band = results["ask_065_080|primary_nov06_27"]["last_game_toi"]
    lm = prim["linemate"]
    lm65 = band["linemate"]
    lcb = lm["ci95"][0] if lm.get("ci95") else None
    lcb65 = lm65["ci95"][0] if lm65.get("ci95") else None
    # RFQ: all-legs bucket
    all_bucket = [b for b in rfq["matched_n_legs_buckets"] if b["n_legs"] == "2-plus"][0]
    st_mk = all_bucket["same_team"].get("mean_markup")
    cg_mk = all_bucket["cross_game"].get("mean_markup")
    markup_not_higher = None
    if st_mk is not None and cg_mk is not None:
        markup_not_higher = st_mk <= cg_mk
    # If cross-game n is tiny, say so
    rfq_scoreable = (all_bucket["cross_game"].get("n_with_quote") or 0) >= 5 and (
        all_bucket["same_team"].get("n_with_quote") or 0) >= 5

    success_linemate_lcb = (lcb is not None and lcb > 1.10)
    success = dict(
        pre_specified="Linemate YY lift LCB > 1.10 AND same-team stack markup not higher than cross-game (matched n_legs).",
        linemate_050_094_LCB=lcb,
        linemate_050_094_LCB_gt_1_10=success_linemate_lcb,
        linemate_065_080_LCB=lcb65,
        rfq_markup_scoreable=rfq_scoreable,
        rfq_same_team_mean_markup=st_mk,
        rfq_cross_game_mean_markup=cg_mk,
        rfq_same_team_markup_not_higher=markup_not_higher,
        met=bool(success_linemate_lcb and rfq_scoreable and markup_not_higher is True),
    )

    # share of same-team lift: how much of the excess (L-1)*E comes from linemate pairs
    def excess_share(block):
        lm_, ot, uk, al = block["linemate"], block["other"], block["unknown"], block["all"]
        def ex(d):
            if not d.get("L_raw") or d.get("exp_cohits_indep_calibrated") is None:
                return None
            return (d["L_raw"] - 1.0) * d["exp_cohits_indep_calibrated"]
        e_all, e_lm = ex(al), ex(lm_)
        return dict(
            excess_cohits_all=None if e_all is None else round(e_all, 2),
            excess_cohits_linemate=None if e_lm is None else round(e_lm, 2),
            share_of_excess_from_linemates=None if not e_all else round(e_lm / e_all, 3),
            n_pairs_linemate=lm_.get("n_pairs"), n_pairs_other=ot.get("n_pairs"),
            n_pairs_unknown=uk.get("n_pairs"), n_pairs_all=al.get("n_pairs"),
        )
    shares = {
        "ask_050_094|primary_nov06_27": excess_share(prim),
        "ask_065_080|primary_nov06_27": excess_share(band),
    }

    out = dict(
        exp=139, idea="IDEA-2026-12-02-175", paper_only=True, one_look=True,
        generated_at_pt=now_pt(),
        linemate_definition="Same forward line by prior-game total TOI, ranks 1-3/4-6/7-9/10-12. PP units UNAVAILABLE.",
        pp_units="UNAVAILABLE (nhl_box has no PP TOI field)",
        coverage=coverage,
        checksum_vs_exp132_nhl_YY_sameteam_ask050094=checksum,
        results=results,
        excess_share=shares,
        rfq_markup=rfq,
        success_metric=success,
        idea56_note="Primary window Nov 6-27 should be >=14 days (same as Exp 132). Barred Nov 28-29 is TOO SHORT and is not used to pick the verdict.",
    )
    # verdict
    def fmtcell(d):
        if not d or d.get("L_corr") is None:
            return "empty"
        return (f"L_corr {d['L_corr']} {d['ci95']}, n_pairs={d['n_pairs']}, n_games={d['n_games']}, "
                f"L_vs_ask_product {d['L_vs_ask_product']}")

    verdict_bits = []
    if checksum.get("n_pairs_match") and checksum.get("L_corr_match_3dp"):
        verdict_bits.append("Checksum matched Exp 132 NHL YY same-team (n=1728, L_corr 1.127).")
    else:
        verdict_bits.append(
            f"Checksum vs Exp 132: n_pairs {checksum.get('this_run',{}).get('n_pairs')} "
            f"(target 1728, match={checksum.get('n_pairs_match')}), "
            f"L_corr {checksum.get('this_run',{}).get('L_corr')} "
            f"(target 1.127, match={checksum.get('L_corr_match_3dp')})."
        )
    verdict_bits.append(
        f"Primary [0.50,0.94] Nov 6-27 last-game TOI: linemate {fmtcell(lm)}; other {fmtcell(prim['other'])}; "
        f"unknown {fmtcell(prim['unknown'])}; linemate-minus-other {prim['linemate_minus_other']}."
    )
    verdict_bits.append(
        f".65-.80 band: linemate {fmtcell(lm65)}; other {fmtcell(band['other'])}."
    )
    sh = shares["ask_050_094|primary_nov06_27"]
    verdict_bits.append(
        f"Share of calibrated excess co-hits from linemate pairs (0.50-0.94): {sh.get('share_of_excess_from_linemates')}."
    )
    if success["met"]:
        verdict_bits.append("SUCCESS METRIC HIT (LCB>1.10 and RFQ markup not higher). Still one exposed look.")
    else:
        reasons = []
        if not success["linemate_050_094_LCB_gt_1_10"]:
            reasons.append(f"linemate LCB {lcb} is not > 1.10")
        if not rfq_scoreable:
            reasons.append("RFQ markup comparison is thin or unscoreable at matched n_legs")
        elif markup_not_higher is not True:
            reasons.append("same-team stack mean markup is higher than cross-game (or incomparable)")
        verdict_bits.append("SUCCESS METRIC NOT MET: " + "; ".join(reasons) + ".")
    out["verdict"] = " ".join(verdict_bits)

    # strip raw floats from JSON cells for compactness? keep L_raw for share; ok.
    OUT.write_text(json.dumps(out, indent=2, default=str) + "\n")

    lines = []
    w = lines.append
    w("Exp 139 — IDEA-175 NHL linemate YES stacks vs Exp 132 same-team lift")
    w("PAPER, read-only, one exposed look. No new RFQs. Generated " + out["generated_at_pt"] + " PT.")
    w("")
    w("DEFINITION (locked before lifts): linemates = both forwards, same implied line from the")
    w("most recent prior box game's total TOI (ranks 1-3 / 4-6 / 7-9 / 10-12). PP units UNAVAILABLE")
    w("(nhl_box has no PP TOI). Unknown = missing prior assignment. Other = same-team but not linemates.")
    w("Sensitivity: same rule on mean prior TOI (all prior box games).")
    w("")
    w(f"COVERAGE: NHL pts rows {coverage['nhl_pts_rows']}, box team parsed {coverage['ticker_team_box']:.3f}, "
      f"sweater {coverage['ticker_num']:.3f}, prior line assigned {coverage['prior_line_assigned']:.3f}.")
    w(f"  Boxes: {coverage['box_files']} files, {coverage['box_games']} games, {coverage['box_date_min']}..{coverage['box_date_max']}. {coverage['box_note']}")
    w("")
    w("CHECKSUM vs Exp 132 NHL YY same-team ask [0.50,0.94] primary (B=1000 seed 132):")
    if checksum:
        t = checksum["this_run"]
        w(f"  this run n_pairs={t['n_pairs']} L_corr {t['L_corr']} {t['ci95']} L_vs_ask {t['L_vs_ask_product']}")
        w(f"  Exp 132   n_pairs=1728 L_corr 1.127 [1.007, 1.254] L_vs_ask 0.984")
        w(f"  n_pairs match={checksum['n_pairs_match']}  L_corr 3 d.p. match={checksum['L_corr_match_3dp']}")
    w("")
    for sl, title in (("ask_050_094|primary_nov06_27", "PRIMARY ask [0.50, 0.94] Nov 6-27 (B=10000 seed 175)"),
                      ("ask_065_080|primary_nov06_27", "BAND ask [0.65, 0.80] Nov 6-27"),
                      ("ask_all|primary_nov06_27", "ALL asks Nov 6-27"),
                      ("ask_050_094|barred_nov28_29", "BARRED Nov 28-29 ask [0.50, 0.94] (descriptive, TOO SHORT)")):
        block = results.get(sl, {})
        if block.get("empty"):
            w(f"{title}: empty")
            continue
        i56 = block.get("idea56", {})
        w(f"{title}  IDEA-56 {i56.get('date_min')}..{i56.get('date_max')} n_days={i56.get('n_days')} "
          f"n_games={i56.get('n_games')} {i56.get('flag')}")
        lmblk = block.get("last_game_toi", {})
        for which in ("all", "linemate", "other", "unknown"):
            w(f"  last-game {which}: {fmtcell(lmblk.get(which))}")
        w(f"  last-game linemate minus other: {lmblk.get('linemate_minus_other')}")
        if sl.endswith("primary_nov06_27") and sl in ("ask_050_094|primary_nov06_27", "ask_065_080|primary_nov06_27"):
            w(f"  mean-TOI sensitivity linemate: {fmtcell(block['mean_prior_toi']['linemate'])}  "
              f"other: {fmtcell(block['mean_prior_toi']['other'])}")
    w("")
    w("EXCESS SHARE (calibrated, (L-1)*E_cohits), last-game TOI, primary window:")
    for k, sh_ in shares.items():
        w(f"  {k}: {sh_}")
    w("")
    w("RFQ MARKUP (already-captured lpe_rfq_dataset; no new RFQs):")
    w("  " + rfq["limitation"])
    w(f"  same-team NHL stack RFQs: {rfq['n_same_team_stack']}; NHL cross-game (no two NHL legs in one game): {rfq['n_nhl_cross_game']}")
    for k, v in rfq["by_kind"].items():
        w(f"  {k}: n={v.get('n')} quotes={v.get('n_with_quote')} mean best_ratio={v.get('mean_best_ratio')} "
          f"mean markup={v.get('mean_markup')} median markup={v.get('median_markup')}")
    w("  Matched n_legs buckets:")
    for b in rfq["matched_n_legs_buckets"]:
        w(f"    {b['n_legs']}: same_team {b['same_team']} | cross {b['cross_game']} | "
          f"same_team_markup_higher={b['same_team_markup_higher_than_cross']}")
    w("")
    w("SUCCESS METRIC: linemate YY LCB > 1.10 (0.50-0.94 primary) AND same-team markup not higher than cross-game.")
    w(f"  linemate LCB={lcb} > 1.10? {success['linemate_050_094_LCB_gt_1_10']}; "
      f".65-.80 LCB={lcb65}; RFQ scoreable={rfq_scoreable}; "
      f"markup not higher={markup_not_higher}; MET={success['met']}")
    w("")
    w("VERDICT: " + out["verdict"])
    SUM.write_text("\n".join(lines) + "\n")
    print(SUM.read_text())
    print("WROTE", OUT, SUM)


if __name__ == "__main__":
    main()
