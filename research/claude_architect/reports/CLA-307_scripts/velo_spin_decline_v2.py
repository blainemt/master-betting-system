#!/usr/bin/env python3
"""CLA-259 (MLB-05) velocity and spin decline: Python port of the jq stages A, A2, B, C, D.

v2 (CLA-307 desk check, 2026-12-27): copy of ../CLA-259_scripts/velo_spin_decline.py. Reading it
against the jq stages found no parity defect, so the stage logic is unchanged. Five hardening
changes (details in port_desk_check.md beside this file):
  1. _nsum: plain left-to-right addition, as jq add, wherever floats are summed. The built-in
     sum() is compensated on Python 3.12+ and can differ from jq in the last bit.
  2. own_sd squares by multiplication, as the jq does, not with the power operator.
  3. Stage A orders pitch types with None first, as jq group_by, instead of raising TypeError.
  4. Stage B skips a null pitch-type entry when totalling fastballs instead of raising.
  5. Pooled adapter treats a null pitch count as under the minimum, as jq (null < 30) does.

STATUS: NEVER EXECUTED (the runner refused python3 in CLA-259 and again in CLA-307). The jq stage
files in ../CLA-259_scripts did run; its tests/golden_*.jsonl are their outputs and
test_velo_spin_decline_v2.py asserts this port reproduces them. Standard library only.
Research/shadow use: nothing here places a bet, sizes a stake or edits production state.

  python3 velo_spin_decline_v2.py features --starts starts.jsonl --out features.jsonl
  python3 velo_spin_decline_v2.py shadow --features features.jsonl --targets targets.jsonl --out shadow.jsonl
"""
import argparse
import json
import math
import re
from datetime import date, datetime

PARAMS = dict(min_fb=12, min_recent=2, min_base=3, recent_days=60, max_age=400, drift_days=21,
              drift_k=60, sd_k=8, lg_sd=0.65, d_l3_cut=1.0, d_last_cut=1.5, z_cut=2.0,
              spin_cut=100.0, spin_band=0.5)
TILT = dict(b_lo=0.25, d_cap=2.0, max_width=0.05, min_minutes=60)
SCHEMA = "cla259.mlb05.velo_spin.shadow.v1"
_PRIORITY = (("FB", 0), ("FC", 1), ("SI", 2), ("FF", 3))  # ties go to the higher number
RULES = dict(protected_picks=True, prot_on_every_yes_prop=True, dabble_slip_legs=16,
             capped_ceiling_rung="switch_player")


def _rnd(x):  # jq round(): half away from zero
    return math.floor(abs(x) + 0.5) * (1 if x >= 0 else -1)


def r4(x):
    return None if x is None else _rnd(x * 10000) / 10000


def r3(x):
    return _rnd(x * 1000) / 1000


def _nsum(xs):  # jq add: plain left-to-right addition (built-in sum() is compensated on 3.12+)
    t = 0
    for x in xs:
        t = t + x
    return t


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return _nsum(xs) / len(xs) if xs else None


def _dn(d):
    return date.fromisoformat(d).toordinal()


def _jnum(x):  # number -> text the way jq tostring prints it
    if x is None:
        return "null"
    if isinstance(x, float) and x == int(x):
        return str(int(x))
    return repr(x)


# ---------------------------------------------------------------- stage A
def pitch_rows_to_pv(pitches):
    """Pitch rows (keys gp, dt, pit, tb, ab, pn, pt, rs, spin as in sc_slim.jsonl) -> one row per
    game x pitcher x pitch type. Starter = first pitcher of each half-inning side."""
    def num(x):
        return None if x in (None, "") else float(x)
    rows = [dict(g=int(r["gp"]), d=r["dt"], p=int(r["pit"]), side=r["tb"], ab=int(r["ab"]),
                 pn=int(r["pn"]), pt=r["pt"], rs=num(r.get("rs")), spin=num(r.get("spin"))) for r in pitches]
    first = {}
    for r in rows:
        k, o = (r["g"], r["side"]), r["ab"] * 100 + r["pn"]
        if k not in first or o < first[k][0]:
            first[k] = (o, r["p"])
    starters = {(k[0], v[1]) for k, v in first.items()}
    by = {}
    for r in rows:
        by.setdefault((r["g"], r["p"]), []).append(r)
    out = []
    for g, p in sorted(by):
        pp = sorted(by[(g, p)], key=lambda r: r["ab"] * 100 + r["pn"])
        types = {}
        for i, r in enumerate(pp):
            r["i"] = i + 1
            types.setdefault(r["pt"], []).append(r)
        for pt in sorted(types, key=lambda z: (z is not None, z or "")):  # None first, as jq group_by
            t = types[pt]
            tv = [r for r in t if r["rs"] is not None]
            ts = [r for r in t if r["spin"] is not None]
            h = min(15, len(tv) // 2)
            out.append(dict(game_pk=g, date=pp[0]["d"], pitcher=p, is_starter=(g, p) in starters,
                            pitch_type=pt, n=len(t), v_n=len(tv), v_sum=r3(_nsum(r["rs"] for r in tv)),
                            v_sumsq=r3(_nsum(r["rs"] * r["rs"] for r in tv)), spin_n=len(ts),
                            spin_sum=_nsum(r["spin"] for r in ts), f_n=h,
                            f_sum=r3(_nsum(r["rs"] for r in tv[:h])), l_n=h,
                            l_sum=r3(_nsum(r["rs"] for r in tv[len(tv) - h:])),
                            first_idx=t[0]["i"], last_idx=t[-1]["i"], n_pitches_game=len(pp)))
    return out


# ---------------------------------------------------------------- stage A2
def pv_to_start_rows(pv):
    by = {}
    for r in pv:
        if r["is_starter"]:
            by.setdefault((r["game_pk"], r["pitcher"]), []).append(r)
    out = []
    for g, p in sorted(by):
        rs, types = by[(g, p)], {}
        for r in rs:
            if r["pitch_type"] in ("FF", "SI", "FC"):
                types[r["pitch_type"]] = dict(
                    n=r["v_n"], v=(r["v_sum"] / r["v_n"] if r["v_n"] > 0 else None),
                    spin=(r["spin_sum"] / r["spin_n"] if r["spin_n"] > 0 else None),
                    f=(r["f_sum"] / r["f_n"] if r["f_n"] >= 8 else None),
                    l=(r["l_sum"] / r["l_n"] if r["l_n"] >= 8 else None))
        out.append(dict(g=g, p=p, d=rs[0]["date"], src="pv", n_pitches=rs[0]["n_pitches_game"], types=types))
    return out


def pooled_to_start_rows(starts, pg_rows, min_pitches=30):
    """starts: rows with g, p, d. pg_rows: decoded pg_velo rows (game_pk, pitcher, velo_fb, pitches)."""
    v = {(r["game_pk"], r["pitcher"]): r for r in pg_rows}
    out = []
    for s in starts:
        x = v.get((s["g"], s["p"]))
        ok = (x is not None and x.get("velo_fb") is not None and x.get("pitches") is not None
              and x["pitches"] >= min_pitches)
        out.append(dict(g=s["g"], p=s["p"], d=s["d"], src="pooled",
                        types={"FB": dict(n=None, v=(x["velo_fb"] if ok else None))}))
    return out


# ---------------------------------------------------------------- stage B
def _tv(row, t, P):
    if t is None:
        return None
    x = row["types"].get(t)
    if x is None or x.get("v") is None:
        return None
    if x.get("n") is not None and x["n"] < P["min_fb"]:
        return None
    return x


def own_sd(hist, P=PARAMS):
    """Start-to-start SD over the history window, shrunk to the league value with weight sd_k."""
    n = len(hist)
    if n < 3:
        return P["lg_sd"]
    m = _nsum(hist) / n
    var = _nsum((x - m) * (x - m) for x in hist) / (n - 1)
    return math.sqrt(((n - 1) * var + P["sd_k"] * P["lg_sd"] ** 2) / (n - 1 + P["sd_k"]))


def classify(d3, z3, d1, z1, sd3, P=PARAMS):
    if d3 is None and d1 is None:
        return "MISSING"
    if (d3 is not None and d3 <= -P["d_l3_cut"] and z3 <= -P["z_cut"]) or \
       (d1 is not None and d1 <= -P["d_last_cut"] and z1 <= -P["z_cut"]):
        return "VELO_DOWN"
    if d3 is not None and d3 >= P["d_l3_cut"] and z3 >= P["z_cut"]:
        return "VELO_UP"
    if sd3 is not None and sd3 <= -P["spin_cut"] and d3 is not None and abs(d3) < P["spin_band"]:
        return "SPIN_DOWN"
    return "NONE"


def asof_features(start_rows, P=PARAMS):
    """Start rows {g, p, d, src, types} -> one feature row per start, using only starts on
    strictly earlier dates. Output order: pitcher id, then date, then game."""
    by = {}
    for r in start_rows:
        by.setdefault(r["p"], []).append(dict(r, dn=_dn(r["d"])))
    raw = []
    for p in sorted(by):
        s = sorted(by[p], key=lambda r: (r["dn"], r["g"]))
        for i, c in enumerate(s):
            prev = [x for x in s[:i] if x["dn"] < c["dn"]][::-1]
            w = prev[:11]
            best = None
            for t, pr in _PRIORITY:
                n = sum((x["types"][t]["n"] if x["types"][t].get("n") is not None else 1)
                        for x in w if x["types"].get(t) is not None)
                if best is None or (n, pr) > best[0]:
                    best = ((n, pr), t)
            pt = best[1] if best[0][0] > 0 else None
            wx = []
            for x in w:
                tot = sum((v.get("n") or 0) for k, v in x["types"].items()
                          if k in ("FF", "SI", "FC") and v is not None)
                tn = (x["types"].get(pt) or {}).get("n") if pt else None
                wx.append(dict(age=c["dn"] - x["dn"], x=_tv(x, pt, P), tot=tot, tn=tn))
            rec = [e for e in wx[0:3] if e["x"] is not None and e["age"] <= P["recent_days"]]
            base = [e for e in wx[3:11] if e["x"] is not None and e["age"] <= P["max_age"]]
            base1 = [e for e in wx[1:9] if e["x"] is not None and e["age"] <= P["max_age"]]
            last = wx[0] if wx and wx[0]["x"] is not None and wx[0]["age"] <= P["recent_days"] else None
            hist = [e["x"]["v"] for e in wx if e["x"] is not None and e["age"] <= P["max_age"]]
            ok3 = len(rec) >= P["min_recent"] and len(base) >= P["min_base"]
            ok1 = last is not None and len(base1) >= P["min_base"]

            def v_(e):
                return e["x"]["v"]

            def s_(e):
                return e["x"].get("spin")

            def bu_(e):
                return e["x"]["spin"] / e["x"]["v"] if e["x"].get("spin") is not None else None

            def sh_(e):
                return e["tn"] / e["tot"] if e["tot"] > 0 and e["tn"] is not None else None

            def sm(es, f):
                return _mean([f(e) for e in es])
            cur = _tv(c, pt, P)
            raw.append(dict(
                g=c["g"], p=c["p"], d=c["d"], dn=c["dn"], src=c.get("src"), pt=pt, n_prev=len(prev),
                days_rest=(c["dn"] - prev[0]["dn"] if prev else None), n_rec=len(rec), n_base=len(base),
                n_base1=len(base1), own_sd=own_sd(hist, P),
                n_fb_last=(last["x"].get("n") if last else None), v_last=(v_(last) if last else None),
                v_l3=(sm(rec, v_) if ok3 else None), v_base=(sm(base, v_) if ok3 else None),
                d_l3_raw=(sm(rec, v_) - sm(base, v_) if ok3 else None),
                d_last_raw=(v_(last) - sm(base1, v_) if ok1 else None),
                spin_l3=(sm(rec, s_) if ok3 else None), spin_base=(sm(base, s_) if ok3 else None),
                bu_l3=(sm(rec, bu_) if ok3 else None), bu_base=(sm(base, bu_) if ok3 else None),
                fade_last=(last["x"]["f"] - last["x"]["l"] if last and last["x"].get("f") is not None
                           and last["x"].get("l") is not None else None),
                share_l3=(sm(rec, sh_) if ok3 else None), share_base=(sm(base, sh_) if ok3 else None),
                v_act=(cur["v"] if cur else None)))
    day = {}
    for r in raw:
        a = day.setdefault(r["dn"], dict(s3=0.0, n3=0, s1=0.0, n1=0, ss=0.0, ns=0))
        if r["d_l3_raw"] is not None:
            a["s3"] += r["d_l3_raw"]
            a["n3"] += 1
        if r["d_last_raw"] is not None:
            a["s1"] += r["d_last_raw"]
            a["n1"] += 1
        if r["spin_l3"] is not None and r["spin_base"] is not None:
            a["ss"] += r["spin_l3"] - r["spin_base"]
            a["ns"] += 1
    drift = {}
    for D in {r["dn"] for r in raw}:
        ws = [day[D - k] for k in range(1, P["drift_days"] + 1) if (D - k) in day]
        n3 = sum(a["n3"] for a in ws)
        drift[D] = dict(n3=n3, d3=_nsum(a["s3"] for a in ws) / (n3 + P["drift_k"]),
                        d1=_nsum(a["s1"] for a in ws) / (sum(a["n1"] for a in ws) + P["drift_k"]),
                        ds=_nsum(a["ss"] for a in ws) / (sum(a["ns"] for a in ws) + P["drift_k"]))
    out = []
    for r in raw:
        dr = drift[r["dn"]]
        d3 = r["d_l3_raw"] - dr["d3"] if r["d_l3_raw"] is not None else None
        d1 = r["d_last_raw"] - dr["d1"] if r["d_last_raw"] is not None else None
        z3 = d3 / (r["own_sd"] * math.sqrt(1 / r["n_rec"] + 1 / r["n_base"])) if d3 is not None else None
        z1 = d1 / (r["own_sd"] * math.sqrt(1 + 1 / r["n_base1"])) if d1 is not None else None
        sd3 = (r["spin_l3"] - r["spin_base"] - dr["ds"]
               if r["spin_l3"] is not None and r["spin_base"] is not None else None)
        flag = classify(d3, z3, d1, z1, sd3, P)
        why = None
        if flag == "MISSING":
            why = ("NO_PRIOR_START" if r["n_prev"] == 0 else "NO_FASTBALL_TYPE" if r["pt"] is None
                   else "FEW_RECENT" if r["n_rec"] < P["min_recent"] else "FEW_BASE")
        out.append(dict(
            game_pk=r["g"], pitcher_id=r["p"], slate_date=r["d"], v_source=r["src"], primary_fb_type=r["pt"],
            n_prev_starts=r["n_prev"], days_rest=r["days_rest"], n_fb_last=r["n_fb_last"],
            n_recent_starts=r["n_rec"], n_base_starts=r["n_base"], n_base_last=r["n_base1"],
            v_last=r4(r["v_last"]), v_l3=r4(r["v_l3"]), v_base=r4(r["v_base"]), d_l3_raw=r4(r["d_l3_raw"]),
            d_last_raw=r4(r["d_last_raw"]), league_drift=r4(dr["d3"]), league_drift_last=r4(dr["d1"]),
            league_drift_n=dr["n3"], d_l3=r4(d3), d_last=r4(d1), own_sd=r4(r["own_sd"]), z_l3=r4(z3),
            z_last=r4(z1), spin_l3=r4(r["spin_l3"]), spin_base=r4(r["spin_base"]), spin_d_l3=r4(sd3),
            bu_d_l3=(r4(r["bu_l3"] - r["bu_base"]) if r["bu_l3"] is not None and r["bu_base"] is not None else None),
            fade_last=r4(r["fade_last"]),
            fb_share_shift=(r4(r["share_l3"] - r["share_base"])
                            if r["share_l3"] is not None and r["share_base"] is not None else None),
            flag=flag, missing_reason=why, res_v_actual=r["v_act"]))
    return out


# ---------------------------------------------------------------- stage C
def _clip(p):
    return min(max(p, 0.005), 0.995)


def k_tilt(d_l3, T=TILT):
    """Shadow log-odds tilt for strikeout legs: b_lo per mph of centred three-start change, capped."""
    return 0 if d_l3 is None else T["b_lo"] * max(min(d_l3, T["d_cap"]), -T["d_cap"])


def tilt_prob(p_base, side, tl):
    if p_base is None:
        return None
    if tl == 0:
        return p_base
    lo = math.log(_clip(p_base) / (1 - _clip(p_base)))
    return r4(1 / (1 + math.exp(-(lo + tl if side == "YES" else lo - tl))))


def leg_class(side, p_base):
    if p_base is None:
        return "UNRATED"
    if side == "YES" and p_base >= 0.9:
        return "YES_FLOOR"
    if side == "NO" and p_base >= 0.9:
        return "NO_CEILING"
    if side == "YES" and p_base <= 0.25:
        return "RIGHT_TAIL_YES"
    return "OTHER"


def _ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def shadow_rows(features, targets, T=TILT):
    """Feature rows + target rows {game_pk, pitcher_id, pitcher_name, team, opp, capture_ts_utc,
    first_pitch_utc, legs: [...]} -> shadow rows. action is always none_shadow_only, stake $0."""
    F = {(f["game_pk"], f["pitcher_id"]): f for f in features}
    drop = ("game_pk", "pitcher_id", "slate_date", "v_source", "primary_fb_type", "flag", "missing_reason", "res_v_actual")
    out = []
    for t in targets:
        f = F.get((t["game_pk"], t["pitcher_id"]))
        flag = f["flag"] if f else "MISSING"
        mins = None
        if t.get("first_pitch_utc") and t.get("capture_ts_utc"):
            mins = math.floor((_ts(t["first_pitch_utc"]) - _ts(t["capture_ts_utc"])) / 60)
        tk = k_tilt(f["d_l3"], T) if f else 0
        legs = []
        for l in t["legs"]:
            wd = r4(l["yes_ask"] - l["yes_bid"]) if l.get("yes_bid") is not None and l.get("yes_ask") is not None else None
            cls = leg_class(l["side"], l.get("p_base"))
            tag = ("FLOOR_RISK" if flag == "VELO_DOWN" and cls == "YES_FLOOR" else
                   "CEILING_RISK" if flag == "VELO_UP" and cls == "NO_CEILING" else
                   "FLOOR_WATCH" if flag == "SPIN_DOWN" and cls == "YES_FLOOR" else None)
            tl = tk if l["market"] == "K" and l.get("p_base") is not None else 0
            ps = tilt_prob(l.get("p_base"), l["side"], tl)
            prot_ok = True if l["venue"] != "kalshi" or l["side"] != "YES" else l.get("prot")
            legs.append(dict(l, width=wd, quote_ok=(None if wd is None else wd <= T["max_width"]), prot_ok=prot_ok,
                             leg_class=cls, shadow_tag=tag, would_veto_if_promoted=tag in ("FLOOR_RISK", "CEILING_RISK"),
                             tilt_lo=r4(tl), p_shadow=ps, p_gate=(None if ps is None else min(l["p_base"], ps))))
        why = "NO_FEATURE_ROW" if f is None else f["missing_reason"]
        flags = [x for x in (
            flag if flag != "NONE" else None,
            "POOLED_FB" if f and f["v_source"] == "pooled" else None,
            "THIN_DRIFT_WINDOW" if f and f["league_drift_n"] < 60 else None,
            "PROT_MISSING_ON_YES_PROP" if any(x["prot_ok"] is False for x in legs) else None,
            "LATE_CAPTURE" if mins is not None and mins < T["min_minutes"] else None) if x]
        if flag == "MISSING":
            note = "no velocity read (" + why + "); rate floors off the market mid, not the model"
        elif flag == "NONE":
            note = "fastball velocity and spin within normal range of own baseline"
        else:
            note = (flag + ": last-3 " + (f["primary_fb_type"] or "FB") + " " + _jnum(f["d_l3"]) + " mph vs baseline (z "
                    + _jnum(f["z_l3"]) + "), last start " + _jnum(f["d_last"]) + " mph, spin " + _jnum(f["spin_d_l3"])
                    + " rpm; shadow only, no leg change")
        out.append(dict(
            schema=SCHEMA, sport="MLB", slate_date=(t.get("slate_date") or (f["slate_date"] if f else None)),
            game_pk=t["game_pk"], pitcher_id=t["pitcher_id"], pitcher_name=t["pitcher_name"],
            player_norm=re.sub("[^a-z]", "", t["pitcher_name"].lower()), team=t.get("team"), opp=t.get("opp"),
            built_at_utc=t.get("capture_ts_utc"), first_pitch_utc=t.get("first_pitch_utc"),
            minutes_before_first_pitch=mins, capture_ok=(None if mins is None else mins >= T["min_minutes"]),
            asof="prior_dates_only", v_source=(f["v_source"] if f else None),
            primary_fb_type=(f["primary_fb_type"] if f else None), flag=flag, flags=flags, missing_reason=why,
            features=({k: v for k, v in f.items() if k not in drop} if f else None),
            audit=dict(level=("watch" if flag in ("VELO_DOWN", "VELO_UP", "SPIN_DOWN") else "info"), note=note),
            tilt=dict(b_lo_per_mph=T["b_lo"], d_cap_mph=T["d_cap"], k_tilt_lo=r4(tk), applies_to="K legs only"),
            legs=legs, action="none_shadow_only", stake_usd=0, rules=dict(RULES),
            result=dict(k=None, outs=None, bf=None, pitches=None, v_actual=None, v_actual_minus_base=None, graded_ts_utc=None)))
    return out


# ---------------------------------------------------------------- stage D
def leg_hit(leg, k, outs):
    x = k if leg["market"] == "K" else outs if leg["market"] == "OUTS" else None
    if x is None:
        return None
    return x >= leg["rung"] if leg["side"] == "YES" else x < leg["rung"]


def grade(rows, box):
    """box: {(game_pk, pitcher_id): {k, outs, bf, pit, va, v_base, dr3}} -> rows with result, hits, post-mortem tag."""
    out = []
    for s in rows:
        e = box.get((s["game_pk"], s["pitcher_id"]))
        if e is None:
            out.append(s)
            continue
        dv = (r4(e["va"] - e["v_base"] - e["dr3"]) if e.get("va") is not None and e.get("v_base") is not None else None)
        s = dict(s, result=dict(k=e["k"], outs=e["outs"], bf=e["bf"], pitches=e["pit"], v_actual=e.get("va"),
                                v_actual_minus_base=dv, graded_ts_utc=None),
                 legs=[dict(l, hit=leg_hit(l, e["k"], e["outs"])) for l in s["legs"]])
        s["postmortem"] = dict(
            n_legs=len(s["legs"]), n_miss=sum(1 for l in s["legs"] if l["hit"] is False),
            floor_miss=sum(1 for l in s["legs"] if l["hit"] is False and l["leg_class"] == "YES_FLOOR"),
            in_game_velo=("UNKNOWN" if dv is None else "DOWN_1MPH" if dv <= -1 else "UP_1MPH" if dv >= 1 else "NORMAL"))
        out.append(s)
    return out


def _read(path):
    with open(path) as fh:
        return [json.loads(x) for x in fh if x.strip()]


def _write(path, rows):
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("features")
    a.add_argument("--starts", required=True)
    a.add_argument("--out", required=True)
    b = sub.add_parser("shadow")
    b.add_argument("--features", required=True)
    b.add_argument("--targets", required=True)
    b.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    if args.cmd == "features":
        _write(args.out, asof_features(_read(args.starts)))
    else:
        _write(args.out, shadow_rows(_read(args.features), _read(args.targets)))


if __name__ == "__main__":
    main()
