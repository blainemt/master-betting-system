"""Shared lightweight data prep for GB200-005 refill pass 2 (research only).

Extends refill1 prep_lib with recent-scoring, history, lead-change and
required-rate features derived from the score trajectory. No DB access.

Reads derived/read-only extracts:
  - research/gb200_zero_miss/inputs/live_states_preholdout.jsonl
  - research/live_game/capture/2026-12-28.jsonl, 2026-12-29.jsonl
  - research/live_game/forward/dec*/..._rows_ml.jsonl.gz
No DB access, no writes outside this work dir.
"""
import bisect
import collections
import datetime
import gzip
import json
import math
from zoneinfo import ZoneInfo

import numpy as np

BASE = "/workspace/master-betting"
ET = ZoneInfo("America/New_York")

M_LIST = [6, 8, 10, 12, 15, 18]
L_LIST = [60, 120, 300]
W_LIST = [120, 240]
RECENT_THRESH = {
    120: dict(team_low=2.0, team_high=6.0, total_low=8.0, total_high=14.0),
    240: dict(team_low=5.0, team_high=12.0, total_low=19.0, total_high=29.0),
}

DISCOVERY_PRICE_FILES = [
    BASE + "/research/live_game/forward/dec16_2026-12-16/dec16_rows_ml.jsonl.gz",
    BASE + "/research/live_game/forward/dec17_22_2026-12-22/dec17_22_rows_ml.jsonl.gz",
    BASE + "/research/live_game/forward/dec23_2026-12-23/dec23_rows_ml.jsonl.gz",
    BASE + "/research/live_game/forward/dec25_2026-12-25/dec25_rows_ml.jsonl.gz",
    BASE + "/research/live_game/forward/dec26_2026-12-26/dec26_rows_ml.jsonl.gz",
    BASE + "/research/live_game/forward/dec27_2026-12-27/dec27_rows_ml.jsonl.gz",
]
HOLDOUT_PRICE_FILES = [
    BASE + "/research/live_game/forward/dec28_2026-12-28/dec28_rows_ml.jsonl.gz",
    BASE + "/research/live_game/forward/dec29_2026-12-29/dec29_rows_ml.jsonl.gz",
]
HOLDOUT_CAPTURE_FILES = [
    BASE + "/research/live_game/capture/2026-12-28.jsonl",
    BASE + "/research/live_game/capture/2026-12-29.jsonl",
]


def parse_ts(s):
    return datetime.datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()


def et_date(start_utc):
    dt = datetime.datetime.fromisoformat(str(start_utc).replace("Z", "+00:00"))
    return dt.astimezone(ET).date().isoformat()


def fold_of(d):
    # Matches prior GB200-005 v1/v2 lane folds.
    if d <= "2026-12-15":
        return 0
    if d <= "2026-12-21":
        return 1
    return 2


FOLD_NAMES = {0: "F1", 1: "F2", 2: "F3"}


def _add_features(st):
    """Add sustained-lead, momentum, peak-distance and total-points features in place.

    st is a list of state dicts sorted by ts within one event.
    """
    # sustained lead: lead has stayed >= M with same leader continuously for `held`
    # seconds (continuity gap <= 180s), per M in M_LIST.
    streak_start = {m: None for m in M_LIST}
    prev = None
    max_lead = 0.0
    for s in st:
        for m in M_LIST:
            ok = s["margin"] >= m
            if ok:
                boundary = (
                    streak_start[m] is None
                    or prev is None
                    or prev["leader"] != s["leader"]
                    or prev["margin"] < m
                    or (s["ts"] - prev["ts"]) > 180.0
                )
                if boundary:
                    streak_start[m] = s["ts"]
                s["held_%d" % m] = s["ts"] - streak_start[m]
            else:
                streak_start[m] = None
                s["held_%d" % m] = -1.0
        max_lead = max(max_lead, s["margin"])
        s["max_lead"] = max_lead
        s["off_max"] = max_lead - s["margin"]
        prev = s
    # lead trend: current leader's lead change since ~L seconds earlier
    ptr = {L: 0 for L in L_LIST}
    for i, s in enumerate(st):
        sign = 1.0 if s["margin_home"] > 0 else -1.0
        for L in L_LIST:
            target = s["ts"] - L
            j = ptr[L]
            while j + 1 < i and st[j + 1]["ts"] <= target:
                j += 1
            ptr[L] = j
            if j < i and st[j]["ts"] <= target and (target - st[j]["ts"]) <= 120.0:
                s["trend_%d" % L] = sign * (s["margin_home"] - st[j]["margin_home"])
                s["trend_%d_valid" % L] = 1
            else:
                s["trend_%d" % L] = float("nan")
                s["trend_%d_valid" % L] = 0

    # ---- refill2 features: history, lead changes, Q4 start, recent scoring ----
    ever_home_led = False
    ever_away_led = False
    ever_home_led_q4 = False
    ever_away_led_q4 = False
    max_home_lead = 0.0
    max_away_lead = 0.0
    lead_changes = 0
    prev_sign = 0
    q4_start_sign = 0
    q4_start_margin = float("nan")
    q4_seen = False
    ptr2 = {L: 0 for L in W_LIST}
    for i, s in enumerate(st):
        mh = s["margin_home"]
        sign = 1 if mh > 0 else -1
        if prev_sign != 0 and sign != prev_sign:
            lead_changes += 1
        prev_sign = sign
        if sign > 0:
            ever_home_led = True
            max_home_lead = max(max_home_lead, mh)
        else:
            ever_away_led = True
            max_away_lead = max(max_away_lead, -mh)
        leader_home = 1 if mh > 0 else 0
        s["wire_all"] = 1 if ((leader_home == 1 and not ever_away_led)
                              or (leader_home == 0 and not ever_home_led)) else 0
        s["lead_changes"] = lead_changes
        s["leader_max_deficit"] = max_away_lead if leader_home == 1 else max_home_lead
        s["comeback10"] = 1 if s["leader_max_deficit"] >= 10.0 else 0
        if s["period"] == 4:
            if not q4_seen:
                q4_seen = True
                q4_start_sign = sign
                q4_start_margin = abs(mh)
            if sign > 0:
                ever_home_led_q4 = True
            else:
                ever_away_led_q4 = True
            s["wire_q4"] = 1 if ((leader_home == 1 and not ever_away_led_q4)
                                 or (leader_home == 0 and not ever_home_led_q4)) else 0
            s["led_q4_start"] = 1 if q4_start_sign == sign else 0
            s["trailed_q4_start"] = 1 if (q4_start_sign != 0 and q4_start_sign != sign) else 0
            s["q4_start_margin"] = q4_start_margin
        else:
            s["wire_q4"] = -1
            s["led_q4_start"] = -1
            s["trailed_q4_start"] = -1
            s["q4_start_margin"] = float("nan")
        for L in W_LIST:
            target = s["ts"] - L
            j = ptr2[L]
            while j + 1 < i and st[j + 1]["ts"] <= target:
                j += 1
            ptr2[L] = j
            ok = False
            if j < i:
                dt = s["ts"] - st[j]["ts"]
                if 0.7 * L <= dt <= L + 120.0:
                    ok = True
                    scale = L / dt
                    dh = (s["home_score"] - st[j]["home_score"]) * scale
                    da = (s["away_score"] - st[j]["away_score"]) * scale
                    if leader_home == 1:
                        lp, tp = dh, da
                    else:
                        lp, tp = da, dh
                    s["lead_pts_%d" % L] = lp
                    s["trail_pts_%d" % L] = tp
                    s["total_pts_rec_%d" % L] = dh + da
                    s["recent_%d_valid" % L] = 1
            if not ok:
                s["lead_pts_%d" % L] = float("nan")
                s["trail_pts_%d" % L] = float("nan")
                s["total_pts_rec_%d" % L] = float("nan")
                s["recent_%d_valid" % L] = 0
    return st


def _add_features3(st):
    """Refill3 features: phase context, pace/score stats, safety margin, 300/360s windows."""
    def boundary_margin(max_period):
        m = None
        for x in st:
            if x["period"] <= max_period:
                m = x["margin_home"]
        return m if m is not None else float("nan")
    half_m = boundary_margin(2)
    p3_m = boundary_margin(3)
    q4_m = None
    for x in st:
        if x["period"] == 4:
            q4_m = x["margin_home"]
            break
    if q4_m is None:
        q4_m = boundary_margin(3)
    for s in st:
        sign = 1.0 if s["margin_home"] > 0 else -1.0
        per = s["period"]; sec = s["sec"]
        if per <= 4:
            elapsed = (per - 1) * 12.0 + (12.0 - min(sec, 720.0) / 60.0)
        else:
            elapsed = 48.0 + (5.0 - min(sec, 300.0) / 60.0)
        s["elapsed_min"] = max(elapsed, 1.0 / 60.0)
        s["pace_pts_min"] = s["total_points"] / s["elapsed_min"]
        s["trailing_score"] = min(s["home_score"], s["away_score"])
        s["leader_score"] = max(s["home_score"], s["away_score"])
        s["half_lead"] = sign * half_m if math.isfinite(half_m) else float("nan")
        s["q3_lead"] = sign * p3_m if math.isfinite(p3_m) else float("nan")
        s["q4_start_lead"] = sign * q4_m if math.isfinite(q4_m) else float("nan")
        s["safety"] = s["margin"] - 2.0 * (sec / 60.0)
    for L in (300, 360):
        j = 0
        for i, s in enumerate(st):
            target = s["ts"] - L
            while j + 1 < i and st[j + 1]["ts"] <= target:
                j += 1
            ok = False
            if j < i and st[j]["ts"] <= target and (target - st[j]["ts"]) <= 150.0:
                dt = s["ts"] - st[j]["ts"]
                if 0.7 * L <= dt <= L + 150.0:
                    ok = True
                    scale = L / dt
                    dh = (s["home_score"] - st[j]["home_score"]) * scale
                    da = (s["away_score"] - st[j]["away_score"]) * scale
                    if s["leader_home"] == 1:
                        lp, tp = dh, da
                    else:
                        lp, tp = da, dh
                    s["lead_pts_%d" % L] = lp
                    s["trail_pts_%d" % L] = tp
                    s["total_pts_rec_%d" % L] = dh + da
                    s["recent_%d_valid" % L] = 1
            if not ok:
                s["lead_pts_%d" % L] = float("nan")
                s["trail_pts_%d" % L] = float("nan")
                s["total_pts_rec_%d" % L] = float("nan")
                s["recent_%d_valid" % L] = 0
    return st


def _raw_to_states(raw_events, include_ot=False):
    rows = []
    dropped = []
    ot_states = 0
    date_mismatch = 0
    for eid, rs in raw_events.items():
        rs = sorted(rs, key=lambda r: parse_ts(r["fetched_at"]))
        fin = [r for r in rs if r.get("is_final")]
        if not fin:
            dropped.append(eid)
            continue
        try:
            fm = float(fin[-1]["margin_home"])
        except Exception:
            dropped.append(eid)
            continue
        if fm == 0:
            dropped.append(eid)
            continue
        start = rs[0]["start_utc"]
        slate = et_date(start)
        dfdate = rs[0].get("date")
        if dfdate is not None and dfdate != slate:
            date_mismatch += 1
        st = []
        for r in rs:
            if r.get("is_final") or r.get("status") != "in":
                continue
            try:
                per = int(r["period"])
                sec = float(r["sec_remaining"])
                mh = float(r["margin_home"])
            except Exception:
                continue
            if per >= 5:
                ot_states += 1
                if not include_ot:
                    continue
            if per < 1 or per > 5 or mh == 0:
                continue
            ts = parse_ts(r["fetched_at"])
            hs = r.get("home_score")
            as_ = r.get("away_score")
            try:
                total_points = float((hs or 0) + (as_ or 0))
            except Exception:
                total_points = float("nan")
            reg_rem = (4 - per) * 720.0 + sec if per <= 4 else sec
            st.append(dict(
                event_id=str(eid), slate_date=slate, ts=ts,
                fetched_at=r["fetched_at"], period=per, sec=sec,
                psec=sec, reg_rem=reg_rem, margin=abs(mh), margin_home=mh,
                leader="home" if mh > 0 else "away",
                leader_home=1 if mh > 0 else 0,
                leader_won=1 if ((mh > 0 and fm > 0) or (mh < 0 and fm < 0)) else 0,
                final_margin=fm, total_points=total_points,
                home_score=float(hs or 0), away_score=float(as_ or 0),
                home=r.get("home_abbr"), away=r.get("away_abbr"),
                start_utc=start,
            ))
        st.sort(key=lambda x: x["ts"])
        if include_ot:
            # In prior v1, psec for OT = sec (same), period up to 5 only.
            pass
        st = _add_features(st)
        st = _add_features3(st)
        rows.extend(st)
    rows.sort(key=lambda x: (x["event_id"], x["ts"]))
    return rows, dict(dropped=dropped, ot_states_excluded=(0 if include_ot else ot_states),
                      date_mismatch=date_mismatch, n_events=len(raw_events))


def load_discovery_states(include_ot=False):
    ev = collections.defaultdict(list)
    path = BASE + "/research/gb200_zero_miss/inputs/live_states_preholdout.jsonl"
    with open(path) as f:
        for line in f:
            if not line.strip():
                continue
            d = json.loads(line)
            if d.get("league") == "nba":
                ev[str(d["event_id"])].append(d)
    rows, meta = _raw_to_states(ev, include_ot=include_ot)
    return _rows_to_arrays(rows, is_holdout=False), meta, rows


def load_holdout_states():
    ev = collections.defaultdict(list)
    for path in HOLDOUT_CAPTURE_FILES:
        with open(path) as f:
            for line in f:
                if not line.strip():
                    continue
                d = json.loads(line)
                if d.get("league") == "nba":
                    ev[str(d["event_id"])].append(d)
    rows, meta = _raw_to_states(ev, include_ot=False)
    # discover any date >= 2026-12-28; all rows should be holdout
    meta["holdout_dates"] = sorted({r["slate_date"] for r in rows})
    meta["holdout_games"] = len({r["event_id"] for r in rows})
    return _rows_to_arrays(rows, is_holdout=True), meta, rows


def _rows_to_arrays(rows, is_holdout):
    if not rows:
        raise RuntimeError("no rows")
    event_ids = [r["event_id"] for r in rows]
    uniq_events = sorted(set(event_ids))
    ev_map = {e: i for i, e in enumerate(uniq_events)}
    event_code = np.array([ev_map[e] for e in event_ids], dtype=np.int32)
    dates = [r["slate_date"] for r in rows]
    uniq_dates = sorted(set(dates))
    dt_map = {d: i for i, d in enumerate(uniq_dates)}
    date_code = np.array([dt_map[d] for d in dates], dtype=np.int32)
    if is_holdout:
        fold_code = np.full(len(rows), -1, dtype=np.int32)
    else:
        fold_code = np.array([fold_of(d) for d in dates], dtype=np.int32)
    def arr(key, dtype=float):
        return np.array([r[key] for r in rows], dtype=dtype)
    per_arr = arr("period", np.int32)
    sec_arr = arr("sec")
    psec_v1 = np.where(per_arr <= 4, sec_arr - 720.0 * (4 - per_arr), sec_arr)
    out = dict(
        n=len(rows), event_ids=uniq_events, dates=uniq_dates,
        event_code=event_code, date_code=date_code, fold_code=fold_code,
        ts=arr("ts"), period=per_arr, sec=sec_arr,
        reg_rem=arr("reg_rem"), psec=arr("psec"), psec_v1=psec_v1, margin=arr("margin"),
        margin_home=arr("margin_home"), leader_home=arr("leader_home", np.int32),
        leader_won=arr("leader_won"), final_margin=arr("final_margin"),
        total_points=arr("total_points"), max_lead=arr("max_lead"),
        off_max=arr("off_max"),
        home=arr("home", object), away=arr("away", object),
        slate_date=arr("slate_date", object), fetched_at=arr("fetched_at", object),
    )
    for m in M_LIST:
        out["held_%d" % m] = arr("held_%d" % m)
    for L in L_LIST:
        out["trend_%d" % L] = arr("trend_%d" % L)
        out["trend_%d_valid" % L] = arr("trend_%d_valid" % L, np.int32)
    for key in ("wire_all", "wire_q4", "led_q4_start", "trailed_q4_start",
                "lead_changes", "leader_max_deficit", "comeback10", "q4_start_margin"):
        out[key] = arr(key)
    for L in W_LIST:
        out["lead_pts_%d" % L] = arr("lead_pts_%d" % L)
        out["trail_pts_%d" % L] = arr("trail_pts_%d" % L)
        out["total_pts_rec_%d" % L] = arr("total_pts_rec_%d" % L)
        out["recent_%d_valid" % L] = arr("recent_%d_valid" % L, np.int32)
    for key in ("elapsed_min", "pace_pts_min", "trailing_score", "leader_score",
                "half_lead", "q3_lead", "q4_start_lead", "safety"):
        out[key] = arr(key)
    for L in (300, 360):
        out["lead_pts_%d" % L] = arr("lead_pts_%d" % L)
        out["trail_pts_%d" % L] = arr("trail_pts_%d" % L)
        out["total_pts_rec_%d" % L] = arr("total_pts_rec_%d" % L)
        out["recent_%d_valid" % L] = arr("recent_%d_valid" % L, np.int32)
    return out


def load_quotes(states, price_files, label="discovery"):
    """Pair YES/NO real Kalshi ML asks and match each to latest NBA state <=120s."""
    # group raw rows by (event_id, ts, selection)
    grouped = {}
    n_raw = 0
    for path in price_files:
        with gzip.open(path, "rt") as f:
            for line in f:
                if not line.strip():
                    continue
                d = json.loads(line)
                if d.get("market") != "ML":
                    continue
                n_raw += 1
                key = (str(d["event_id"]), d["ts"], d["selection"])
                rec = grouped.setdefault(key, {})
                rec[d["side"]] = d
    piv = []
    for (eid, ts_s, sel), rec in grouped.items():
        if "YES" not in rec or "NO" not in rec:
            continue
        y = rec["YES"]; no = rec["NO"]
        try:
            ask_yes = float(y["ask"]); ask_no = float(no["ask"])
        except Exception:
            continue
        piv.append(dict(event_id=eid, quote_ts=parse_ts(ts_s), ts_iso=ts_s,
                        selection=sel, ask_yes=ask_yes, ask_no=ask_no,
                        spread=ask_yes + ask_no - 1.0,
                        y_yes=int(y.get("y", -1)),
                        model_yes=float(y.get("model", float("nan"))),
                        candle_age_s=float(y.get("candle_age_s", float("nan")))))
    # build per-event state timestamp index
    ev_to_states = collections.defaultdict(list)
    for i, e in enumerate(states["event_ids"]):
        pass
    # map event_code -> state_indices (already sorted by event_code, ts)
    state_event_ids = [states["event_ids"][c] for c in states["event_code"]]
    for idx, eid in enumerate(state_event_ids):
        ev_to_states[eid].append(idx)
    ev_ts = {e: states["ts"][np.array(idxs, dtype=np.int64)].tolist()
             for e, idxs in ev_to_states.items()}
    matched = []
    n_no_state = 0
    n_not_leader = 0
    n_mismatch = 0
    for q in piv:
        eid = q["event_id"]
        if eid not in ev_to_states:
            n_no_state += 1
            continue
        ts_list = ev_ts[eid]
        pos = bisect.bisect_right(ts_list, q["quote_ts"]) - 1
        if pos < 0:
            n_no_state += 1
            continue
        st_idx = ev_to_states[eid][pos]
        age = q["quote_ts"] - ts_list[pos]
        if age > 120.0:
            n_no_state += 1
            continue
        leader = "home" if states["leader_home"][st_idx] == 1 else "away"
        if q["selection"] != leader:
            n_not_leader += 1
            continue
        if q["y_yes"] != int(states["leader_won"][st_idx]):
            n_mismatch += 1
            continue
        q2 = dict(q)
        q2["state_idx"] = int(st_idx)
        q2["age_state_s"] = float(age)
        q2["slate_date"] = states["slate_date"][st_idx]
        q2["event_id"] = eid
        matched.append(q2)
    if matched:
        out = dict(
            n=len(matched),
            state_idx=np.array([m["state_idx"] for m in matched], dtype=np.int64),
            event_id=np.array([m["event_id"] for m in matched], dtype=object),
            slate_date=np.array([m["slate_date"] for m in matched], dtype=object),
            ask_yes=np.array([m["ask_yes"] for m in matched], dtype=float),
            ask_no=np.array([m["ask_no"] for m in matched], dtype=float),
            spread=np.array([m["spread"] for m in matched], dtype=float),
            y_yes=np.array([m["y_yes"] for m in matched], dtype=float),
            age_state_s=np.array([m["age_state_s"] for m in matched], dtype=float),
            candle_age_s=np.array([m["candle_age_s"] for m in matched], dtype=float),
            model_yes=np.array([m["model_yes"] for m in matched], dtype=float),
        )
    else:
        out = dict(n=0, state_idx=np.array([], dtype=np.int64), event_id=np.array([], dtype=object),
                   slate_date=np.array([], dtype=object), ask_yes=np.array([], dtype=float),
                   ask_no=np.array([], dtype=float), spread=np.array([], dtype=float),
                   y_yes=np.array([], dtype=float), age_state_s=np.array([], dtype=float),
                   candle_age_s=np.array([], dtype=float), model_yes=np.array([], dtype=float))
    meta = dict(label=label, n_raw_ml_rows=n_raw, n_pivots=len(piv), n_matched_leader=len(matched),
                n_no_state=n_no_state, n_not_leader=n_not_leader, n_outcome_mismatch=n_mismatch,
                n_events=len(set(out["event_id"].tolist())),
                n_dates=len(set(out["slate_date"].tolist())),
                dates=sorted(set(out["slate_date"].tolist())),
                spread_max=(float(out["spread"].max()) if out["n"] else None),
                spread_mean=(float(out["spread"].mean()) if out["n"] else None))
    return out, meta


def rule_mask(states, rule):
    """Evaluate a refill rule (dict) on state arrays."""
    kind = rule["kind"]
    per = states["period"]; sec = states["sec"]; margin = states["margin"]
    if kind == "sustained":
        T = rule["T"]; M = rule["M"]; W = rule["W"]
        return (per == 4) & (sec <= T) & (margin >= M) & (states["held_%d" % M] >= W)
    if kind == "dynamics":
        T = rule["T"]; M = rule["M"]; L = rule["L"]; d = rule["d"]; cond = rule["cond"]
        base = (per == 4) & (sec <= T) & (margin >= M) & (states["trend_%d_valid" % L] == 1)
        tr = states["trend_%d" % L]
        if cond == "rising":
            return base & (tr >= d)
        if cond == "fading":
            return base & (tr <= -d)
        if cond == "nonfading":
            return base & (tr >= 0)
        raise ValueError(cond)
    if kind == "offmax":
        T = rule["T"]; M = rule["M"]; d = rule["d"]; dirn = rule.get("dir", rule.get("dirn"))
        base = (per == 4) & (sec <= T) & (margin >= M)
        if dirn == "at_peak":
            return base & (states["off_max"] <= d)
        if dirn == "off_peak":
            return base & (states["off_max"] >= d)
        raise ValueError(dirn)
    if kind == "context_side":
        T = rule["T"]; M = rule["M"]; side = rule["side"]
        base = (per == 4) & (sec <= T) & (margin >= M)
        if side == "home":
            return base & (states["leader_home"] == 1)
        return base & (states["leader_home"] == 0)
    if kind == "context_total":
        T = rule["T"]; M = rule["M"]; high = rule["high"]
        thr = rule["threshold"]
        base = (per == 4) & (sec <= T) & (margin >= M) & np.isfinite(states["total_points"])
        if high:
            return base & (states["total_points"] > thr)
        return base & (states["total_points"] <= thr)
    if kind == "prior_v1":
        scope = rule["scope"]; T = rule["T"]; M = rule["M"]
        if scope in ("P1", "P2", "P3", "P4", "P5"):
            p = int(scope[1]) if scope != "P5" else 5
            return (per == p) & (states["psec_v1"] <= T) & (margin >= M)
        if scope == "Q4_OT":
            return (per >= 4) & (states["psec_v1"] <= T) & (margin >= M)
        if scope == "REG_LAST":
            return (per <= 4) & (sec <= T) & (margin >= M)
        if scope == "LATE_Q3Q4":
            return (per >= 3) & (per <= 4) & (sec <= T) & (margin >= M)
        raise ValueError(scope)
    if kind == "prior_abc":
        scope = rule["scope"]; T = rule["T"]; M = rule["margin_min"]
        if scope == "A":
            return (per == 4) & (sec <= T) & (margin >= M)
        if scope == "B":
            return (per >= 3) & (per <= 4) & (states["reg_rem"] <= T) & (margin >= M)
        if scope == "C":
            return (per >= 2) & (per <= 4) & (states["reg_rem"] <= T) & (margin >= M)
        raise ValueError(scope)
    if kind == "R_v1":
        # R3: period==4 & sec_remaining<=300 & lead>=12; R5: period==4 & sec<=180 & lead>=10
        return (per == 4) & (sec <= rule["T"]) & (margin >= rule["M"])
    if kind == "recent_scoring":
        T = rule["T"]; M = rule["M"]; L = rule["L"]; tgt = rule["target"]
        base = (per == 4) & (sec <= T) & (margin >= M) & (states["recent_%d_valid" % L] == 1)
        col = {"trail": "trail_pts_%d" % L, "lead": "lead_pts_%d" % L,
               "total": "total_pts_rec_%d" % L}[tgt]
        val = states[col]
        if rule["dir"] == "high":
            return base & (val >= rule["thr"])
        return base & (val <= rule["thr"])
    if kind == "history":
        T = rule["T"]; M = rule["M"]; cond = rule["cond"]
        base = (per == 4) & (sec <= T) & (margin >= M)
        if cond == "wire_all":
            return base & (states["wire_all"] == 1)
        if cond == "not_wire_all":
            return base & (states["wire_all"] == 0)
        if cond == "wire_q4":
            return base & (states["wire_q4"] == 1)
        if cond == "led_q4_start":
            return base & (states["led_q4_start"] == 1)
        if cond == "trailed_q4_start":
            return base & (states["trailed_q4_start"] == 1)
        if cond == "comeback10":
            return base & (states["comeback10"] == 1)
        raise ValueError(cond)
    if kind == "lead_changes":
        T = rule["T"]; M = rule["M"]; c = rule["c"]
        base = (per == 4) & (sec <= T) & (margin >= M)
        if rule["dir"] == "high":
            return base & (states["lead_changes"] >= c)
        return base & (states["lead_changes"] <= c)
    if kind == "req_rate":
        T = rule["T"]; M = rule["M"]; r = rule["r"]
        base = (per == 4) & (sec <= T) & (margin >= M)
        req = margin / np.maximum(sec / 60.0, 1.0 / 60.0)
        if rule["dir"] == "high":
            return base & (req >= r)
        return base & (req <= r)
    if kind == "safety":
        T = rule["T"]; M = rule["M"]; k = rule["k"]
        base = (per == 4) & (sec <= T) & (margin >= M)
        return base & (states["safety"] >= k)
    if kind == "phase":
        T = rule["T"]; M = rule["M"]; f = rule["field"]
        base = (per == 4) & (sec <= T) & (margin >= M) & np.isfinite(states[f])
        if rule["op"] == "ge":
            return base & (states[f] >= rule["thr"])
        return base & (states[f] <= rule["thr"])
    if kind == "stat":
        T = rule["T"]; M = rule["M"]; f = rule["field"]
        base = (per == 4) & (sec <= T) & (margin >= M) & np.isfinite(states[f])
        if f.startswith("trail_pts_") or f.startswith("lead_pts_"):
            L = int(f.split("_")[-1])
            base = base & (states["recent_%d_valid" % L] == 1)
        if rule["op"] == "ge":
            return base & (states[f] >= rule["thr"])
        return base & (states[f] <= rule["thr"])
    if kind == "combo":
        T = rule["T"]; M = rule["M"]; r = rule["r"]; L = rule["L"]
        base = (per == 4) & (sec <= T) & (margin >= M) & (states["recent_%d_valid" % L] == 1)
        req = margin / np.maximum(sec / 60.0, 1.0 / 60.0)
        base = base & (req >= r)
        if rule["cond"] == "trail_low":
            return base & (states["trail_pts_%d" % L] <= rule["thr"])
        if rule["cond"] == "lead_high":
            return base & (states["lead_pts_%d" % L] >= rule["thr"])
        raise ValueError(rule["cond"])
    raise ValueError(kind)


# ---- statistics ----
def wilson_lo(k, n, z=1.959964):
    if n == 0:
        return float("nan")
    p = k / n
    den = 1 + z * z / n
    cen = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, cen - half)


def binom_sf(k, n, p0):
    """One-sided P(X >= k), X~Bin(n,p0), stdlib exact."""
    if n <= 0:
        return 1.0
    k = int(k); n = int(n)
    if k <= 0:
        return 1.0
    if k > n:
        return 0.0
    if p0 <= 0:
        return 1.0
    if p0 >= 1:
        return 1.0
    mean = n * p0
    if k <= mean:
        return 1.0  # one-sided upper tail >= ~0.5; conservative for max()
    logp = (math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
            + k * math.log(p0) + (n - k) * math.log(1 - p0))
    if logp < -745:
        return 0.0
    term = math.exp(logp)
    s = term
    ratio_factor = p0 / (1.0 - p0)
    for i in range(k, n):
        term *= ((n - i) / (i + 1)) * ratio_factor
        s += term
        if term < s * 1e-16 and (i + 1) > mean:
            break
    return min(1.0, max(0.0, s))


def _betacf(a, b, x):
    MAXIT = 200
    EPS = 3e-14
    FPMIN = 1e-300
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < FPMIN:
        d = FPMIN
    d = 1.0 / d
    h = d
    for m in range(1, MAXIT + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < FPMIN:
            d = FPMIN
        c = 1.0 + aa / c
        if abs(c) < FPMIN:
            c = FPMIN
        d = 1.0 / d
        de = d * c
        h *= de
        if abs(de - 1.0) < EPS:
            break
    return h


def betainc(a, b, x):
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    bt = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
                  + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def t_sf(t, df):
    if df <= 0:
        return 1.0
    if t <= 0:
        return 1.0
    x = df / (df + t * t)
    return 0.5 * betainc(df / 2.0, 0.5, x)


def date_t_p(entry_idx, date_code, y, p0):
    """One-sided t-test on per-date game-entry hit rates vs p0."""
    if len(entry_idx) == 0:
        return 1.0
    dc = date_code[entry_idx]
    uniq, inv = np.unique(dc, return_inverse=True)
    if len(uniq) < 2:
        return 1.0
    sums = np.bincount(inv, weights=y[entry_idx])
    cnts = np.bincount(inv)
    rates = sums / cnts
    mean = float(rates.mean())
    sd = float(rates.std(ddof=1))
    if sd <= 1e-12:
        # Date-level t is undefined when all dates are identical. If all dates
        # sit above p0, fall back to the game-level exact binomial (no veto);
        # otherwise the upper-tail p is 1.
        return None if mean > p0 else 1.0
    t = (mean - p0) / (sd / math.sqrt(len(rates)))
    return t_sf(t, len(rates) - 1)


def eval_mask(states, mask, quotes=None, p0s=(0.97, 0.80)):
    """Snapshot + game-entry stats and conservative p-values for a state mask."""
    idxs = np.flatnonzero(mask)
    n = int(len(idxs))
    y = states["leader_won"]
    if n == 0:
        return dict(
            disc_n=0, disc_hits=0, disc_hit=float("nan"), disc_wilson_lo=float("nan"),
            disc_games=0, disc_dates=0, disc_game_hit=float("nan"),
            disc_game_wilson_lo=float("nan"),
            p_cons_by_p0={str(p): 1.0 for p in p0s},
            p_binom_by_p0={str(p): 1.0 for p in p0s},
            p_game_by_p0={str(p): 1.0 for p in p0s},
            p_date_by_p0={str(p): 1.0 for p in p0s},
            folds={}, entry_game_ids=[], mask_hash="",
        )
    hits = int(y[idxs].sum())
    hit = hits / n
    # game entry: first matching state per event (rows sorted event_code, ts)
    ev_codes = states["event_code"][idxs]
    uniq_ev, first_pos = np.unique(ev_codes, return_index=True)
    entry_idx = idxs[first_pos]
    ng = int(len(entry_idx))
    ghits = int(y[entry_idx].sum())
    ghit = ghits / ng
    dates = states["slate_date"][idxs]
    ndates = len(set(dates.tolist()))
    p_by = {}
    for p0 in p0s:
        pb = binom_sf(hits, n, p0)
        pg = binom_sf(ghits, ng, p0)
        pd_ = date_t_p(entry_idx, states["date_code"], y, p0)
        if pd_ is None:
            pd_ = pg
        p_by[str(p0)] = (max(pb, pg, pd_), pb, pg, pd_)
    # folds
    folds = {}
    for f in (0, 1, 2):
        m_f = states["fold_code"][idxs] == f
        nf = int(m_f.sum())
        if nf:
            idx_f = idxs[m_f]
            hit_f = float(y[idx_f].mean())
            ev_f = states["event_code"][idx_f]
            _, fp = np.unique(ev_f, return_index=True)
            e_f = idx_f[fp]
            gn_f = int(len(e_f))
            gh_f = int(y[e_f].sum())
            folds[FOLD_NAMES[f]] = dict(n=nf, hit=hit_f, games=gn_f,
                                        game_hit=gh_f / gn_f if gn_f else float("nan"))
        else:
            folds[FOLD_NAMES[f]] = dict(n=0, hit=float("nan"), games=0, game_hit=float("nan"))
    entry_games = sorted(set(states["event_ids"][c] for c in uniq_ev))
    return dict(
        disc_n=n, disc_hits=hits, disc_hit=hit, disc_wilson_lo=wilson_lo(hits, n),
        disc_games=ng, disc_dates=ndates, disc_game_hit=ghit,
        disc_game_wilson_lo=wilson_lo(ghits, ng),
        p_cons_by_p0={str(p): p_by[str(p)][0] for p in p0s},
        p_binom_by_p0={str(p): p_by[str(p)][1] for p in p0s},
        p_game_by_p0={str(p): p_by[str(p)][2] for p in p0s},
        p_date_by_p0={str(p): p_by[str(p)][3] for p in p0s},
        folds=folds, entry_game_ids=entry_games,
        entry_idx=entry_idx,
    )


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([], dtype=bool)
    order = np.argsort(p)
    q = np.empty(m)
    prev = 1.0
    for rank_from_end, idx in enumerate(order[::-1]):
        rank = m - rank_from_end
        val = min(prev, p[idx] * m / rank)
        q[idx] = min(1.0, val)
        prev = val
    ok = p[order] <= 0.10 * (np.arange(1, m + 1) / m)
    k = int(np.max(np.where(ok)[0]) + 1) if ok.any() else 0
    reject = np.zeros(m, dtype=bool)
    reject[order[:k]] = True
    return q, reject


def price_stats(states, quotes, mask):
    if quotes is None or quotes["n"] == 0:
        return dict(pn=0, pg=0, pd=0, phit=float("nan"), pask=float("nan"),
                    pdiff=float("nan"), pspread_max=float("nan"))
    sel = mask[quotes["state_idx"]]
    if not sel.any():
        return dict(pn=0, pg=0, pd=0, phit=float("nan"), pask=float("nan"),
                    pdiff=float("nan"), pspread_max=float("nan"))
    q = quotes
    n = int(sel.sum())
    yv = q["y_yes"][sel]
    av = q["ask_yes"][sel]
    return dict(
        pn=n,
        pg=len(set(q["event_id"][sel].tolist())),
        pd=len(set(q["slate_date"][sel].tolist())),
        phit=float(yv.mean()), pask=float(av.mean()),
        pdiff=float(yv.mean() - av.mean()),
        pspread_max=float(q["spread"][sel].max()),
    )
