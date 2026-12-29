#!/usr/bin/env python3
"""CLA-308 (follow-through on CLA-258, catalog item MLB-04): floor exit-risk feed for MLB starters.

CLA-258 showed that the third-time-through quick-hook index does not reach the legs this program buys and
left ONE lead: teams that run many starts under 10 outs see YES strikeout floors hit less often than the
Kalshi mid implies. This module is the prototype for that lead and for the forward gate CLA-258 froze:

  * the frozen feature        u_short10  (team share of starts under 10 outs, shrunk; CLA-258 section 4.3)
  * the frozen flag           team in the top six of 30 by u_short10 as of the slate date
  * decomposition features    the same rate with the probable starter left out, team opener / early-exit
                              rates, and the pitcher's own early-exit history
  * shadow row, leg annotation, validator, post-mortem table by exit class

Shadow only. Nothing here places, sizes, vetoes or re-prices a leg: `action` is always "none_shadow_only".
Inputs are parquet / JSON files; no database is opened. The CLA-258 library is imported, not modified.
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "CLA-258_scripts"))
import qh3_index as q  # noqa: E402  (CLA-258 library: start labels, as-of state, loaders, ticker parser)

SCHEMA = "cla308.mlb04b.floor_exit_risk.shadow.v1"
LEG_SCHEMA = "cla308.mlb04b.floor_exit_risk.leg.v1"
STATE_SCHEMA = "cla308.mlb04b.floor_exit_risk.state.v1"

# ---- constants frozen by CLA-258 section 9 (do not edit without a new brief) ---------------------------------
TOP_N = 6                    # flag: team in the top six ...
N_TEAMS = 30                 # ... of 30 by u_short10 as of the slate
GATE_MIN_ASK = 0.85          # gate legs: YES strikeout floors with ask >= 85c
TIGHT_WIDTH = 0.05           # and bid-ask under 5c (width rounded to cents first)
M_CUR, M_PREV = 15.0, 30.0   # shrinkage of the team rate (same as CLA-258 / starter_features_v3)
# ---- decomposition constants (new in CLA-308, exploratory) ---------------------------------------------------
PRIOR = {"short10": 0.10, "early18": 0.11, "opener": 0.04}   # league placeholders for the shrink target
EVENTS = ("short10", "early18", "opener")
M_PIT = 5.0                  # pitcher-own shrink, in starts
LEAGUE_MIN_N = 200           # starts before the as-of league rate replaces the placeholder

FLAG_SHORT6 = "short_start_team_top6_floor_caution"
KNOWN_FLAGS = (FLAG_SHORT6,)


def start_events(bf, pit, runs, outs):
    """Event indicators of one finished start. short10 and opener are the CLA-258 labels; early18 = fewer
    than 18 batters faced (the start ended before the third pass, openers included)."""
    lab = q.classify_start(bf, pit, runs, outs)
    return {"short10": int(lab["short10"]), "early18": int(int(bf) < q_min_bf()), "opener": int(lab["opener"])}


def q_min_bf():
    return 18


def u_rate(cur_n, cur_x, prev_n, prev_x, prior):
    """Team rate shrunk toward last season's rate, which is shrunk toward the league placeholder.
    Identical in form to CLA-258's u_short10 (qh3_index.features)."""
    r_prev = (prev_x + M_PREV * prior) / (prev_n + M_PREV)
    return (cur_x + M_CUR * r_prev) / (cur_n + M_CUR)


def _z4():
    return [0.0, 0.0, 0.0, 0.0]          # n, short10, early18, opener


class FloorRiskState:
    """CLA-258's QuickHookState plus the sums the short-start decomposition needs. JSON round-trips.

    Contract (same as CLA-258): features() and team_short_table() only read. apply_date() computes the as-of
    features of every start of the date first and adds that date's outcomes afterwards."""

    def __init__(self, qstate=None):
        self.q = qstate or q.QuickHookState()
        self.ts = {}      # "team|mgr|season" -> [n, short10, early18, opener]
        self.tsp = {}     # "team|mgr|season|pitcher" -> same
        self.pit = {}     # pitcher -> same, all seasons seen
        self.lg = _z4()   # league, all history

    # -- serialisation
    def to_json(self):
        return {"schema": STATE_SCHEMA, "q": self.q.to_json(), "ts": self.ts, "tsp": self.tsp, "pit": self.pit,
                "lg": self.lg}

    @classmethod
    def from_json(cls, d):
        if d.get("schema") != STATE_SCHEMA:
            raise ValueError("unexpected state schema: %r" % d.get("schema"))
        s = cls(q.QuickHookState.from_json(d["q"]))
        s.ts, s.tsp, s.pit, s.lg = d["ts"], d["tsp"], d["pit"], d["lg"]
        return s

    @property
    def last_date(self):
        return self.q.last_date

    # -- helpers
    def _league_rate(self, ev):
        j = 1 + EVENTS.index(ev)
        return PRIOR[ev] if self.lg[0] < LEAGUE_MIN_N else self.lg[j] / self.lg[0]

    def _u(self, key, season, ev, minus_cur=None, minus_prev=None):
        j = 1 + EVENTS.index(ev)
        cur = self.ts.get("%s|%d" % (key, season), _z4())
        prv = self.ts.get("%s|%d" % (key, season - 1), _z4())
        mc = minus_cur or _z4()
        mp = minus_prev or _z4()
        return u_rate(cur[0] - mc[0], cur[j] - mc[j], prv[0] - mp[0], prv[j] - mp[j], PRIOR[ev])

    def team_short_table(self, season, look=None, date_iso=None):
        """Every known team's u_short10 as of now, ranked. rank 1 = most short starts. Exactly TOP_N teams are
        flagged once all N_TEAMS are known (ties broken by team id, so the rule is deterministic)."""
        vals = {}
        for t, key in self.q.teams.items():
            if look and date_iso:
                key = self.q.mgr_key(int(t), look(int(t), date_iso))
            vals[t] = self._u(key, int(season), "short10")
        order = sorted(vals, key=lambda t: (-vals[t], int(t)))
        n = len(order)
        k = TOP_N if n >= N_TEAMS else int(n * TOP_N / N_TEAMS)
        out = {}
        for i, t in enumerate(order):
            below = sum(1 for u in vals.values() if u < vals[t])
            ties = sum(1 for u in vals.values() if u == vals[t])
            out[t] = {"u_short10": vals[t], "rank": i + 1, "n_teams": n, "pct": (below + 0.5 * ties) / n,
                      "flag": bool(i < k)}
        return out

    def features(self, team_id, pitcher_id, season, manager_id=None, table=None, qpct=None):
        """As-of block for one probable starter: the CLA-258 block plus the short-start fields. Pure read."""
        pid, season = str(pitcher_id), int(season)
        f = self.q.features(team_id, pitcher_id, season, manager_id, qpct)
        key = f["mgr_key"]
        own_c = self.tsp.get("%s|%d|%s" % (key, season, pid), _z4())
        own_p = self.tsp.get("%s|%d|%s" % (key, season - 1, pid), _z4())
        cur = self.ts.get("%s|%d" % (key, season), _z4())
        prv = self.ts.get("%s|%d" % (key, season - 1), _z4())
        po = self.pit.get(pid, _z4())
        h = self.q.pit_hist.get(pid, [])
        tt = (table or {}).get(str(int(team_id)), {})
        x = {
            "ser_u_short10": self._u(key, season, "short10"),
            "ser_u_short10_lpo": self._u(key, season, "short10", own_c, own_p),
            "ser_u_early18": self._u(key, season, "early18"),
            "ser_u_open": self._u(key, season, "opener"),
            "ser_team_n_cur": cur[0], "ser_team_n_prev": prv[0],
            "ser_p_n": po[0],
            "ser_p_short10": (po[1] + M_PIT * self._league_rate("short10")) / (po[0] + M_PIT),
            "ser_p_early18": (po[2] + M_PIT * self._league_rate("early18")) / (po[0] + M_PIT),
            "ser_p_open": (po[3] + M_PIT * self._league_rate("opener")) / (po[0] + M_PIT),
            "ser_p_last_pit": h[-1][2] if h else None,
            "ser_p_last_bf": h[-1][1] if h else None,
            "ser_p_team_n": own_c[0] + own_p[0],          # his earlier starts for this team, this and last season
            "ser_rank": tt.get("rank"), "ser_n_teams": tt.get("n_teams"),
            "ser_pct": float(tt.get("pct", 0.5)), "ser_flag": bool(tt.get("flag", False)),
        }
        f.update(x)
        return f

    def apply_date(self, date_iso, starts, look=None):
        """starts: finished starts of ONE date (dicts with game_pk, team_id, pitcher_id, season, outs, bf, pit,
        runs, k). Returns one as-of row per start, then updates both states."""
        if self.q.last_date is not None and date_iso <= self.q.last_date:
            raise ValueError("dates must be applied in increasing order: %s after %s" % (date_iso, self.q.last_date))
        tables, staged = {}, []
        for r in starts:
            se = int(r["season"])
            if se not in tables:
                tables[se] = self.team_short_table(se, look, date_iso)
            mgr = look(r["team_id"], date_iso) if look else None
            staged.append((r, self.features(r["team_id"], r["pitcher_id"], se, mgr, tables[se])))
        qrows = self.q.apply_date(date_iso, starts, look)          # CLA-258 features (as-of) + its own update
        out = []
        for (r, f), qr in zip(staged, qrows):
            ev = start_events(r["bf"], r["pit"], r["runs"], r["outs"])
            add = [1.0] + [float(ev[e]) for e in EVENTS]
            pid, se = str(r["pitcher_id"]), int(r["season"])
            for store, kk in ((self.ts, "%s|%d" % (f["mgr_key"], se)),
                              (self.tsp, "%s|%d|%s" % (f["mgr_key"], se, pid)), (self.pit, pid)):
                store[kk] = [a + b for a, b in zip(store.get(kk, _z4()), add)]
            self.lg = [a + b for a, b in zip(self.lg, add)]
            row = dict(qr)
            row.update({k: v for k, v in f.items() if k.startswith("ser_")})
            row["early18"] = ev["early18"]
            out.append(row)
        return out


def build_asof(starts, look=None, state=None, keep_tables=False):
    """starts: iterable of start dicts with a 'date' ISO string. Returns (rows, state[, tables]) where tables
    is {date: {team_id: u_short10}} taken BEFORE the date is applied (used by the team-label permutation)."""
    state = state or FloorRiskState()
    by_date = {}
    for r in starts:
        by_date.setdefault(str(r["date"])[:10], []).append(r)
    rows, tables = [], {}
    for d in sorted(by_date):
        day = sorted(by_date[d], key=lambda r: (r["game_pk"], r["team_id"]))
        if keep_tables:
            t = state.team_short_table(day[0]["season"], look, d)
            tables[d] = {k: v["u_short10"] for k, v in t.items()}
        rows.extend(state.apply_date(d, day, look))
    return (rows, state, tables) if keep_tables else (rows, state)


# ---- shadow row ----------------------------------------------------------------------------------------------
def _r(x, n=4):
    return None if x is None else round(float(x), n)


def flags_for(f):
    return [FLAG_SHORT6] if f.get("ser_flag") else []


def shadow_row(slate_date, game_pk, team_id, pitcher_id, name, f, state_through, zconst=None, result=None,
               built_at_utc=None):
    """One JSON-ready row per probable starter. zconst = {"mu":..,"sd":..} for u_short10 (frozen constants)."""
    z = None
    if zconst:
        z = (f["ser_u_short10"] - zconst["mu"]) / zconst["sd"]
    return {
        "schema": SCHEMA, "sport": "MLB", "slate_date": str(slate_date), "game_pk": int(game_pk),
        "team_id": int(team_id), "pitcher_id": int(pitcher_id), "pitcher_name": name,
        "player_norm": q.norm_name(name), "built_at_utc": built_at_utc, "asof": "prior_dates_only",
        "state_through": state_through, "mgr_key": f["mgr_key"], "mgr_source": f["mgr_source"],
        "team": {"u_short10": _r(f["ser_u_short10"], 5), "u_short10_z": _r(z), "u_short10_lpo": _r(f["ser_u_short10_lpo"], 5),
                 "u_early18": _r(f["ser_u_early18"], 5), "u_open": _r(f["ser_u_open"], 5),
                 "short_rank": f["ser_rank"], "n_teams": f["ser_n_teams"], "short_pct": _r(f["ser_pct"]),
                 "n_cur": int(f["ser_team_n_cur"]), "n_prev": int(f["ser_team_n_prev"])},
        "pitcher": {"n_starts": int(f["ser_p_n"]), "n_starts_team": int(f["ser_p_team_n"]),
                    "p_short10": _r(f["ser_p_short10"]), "p_early18": _r(f["ser_p_early18"]),
                    "p_open": _r(f["ser_p_open"]), "last_pit": f["ser_p_last_pit"], "last_bf": f["ser_p_last_bf"],
                    "mean_pit_l10": _r(f.get("mean_pit_l10"), 1)},
        "cla258": {"qh3_pct": _r(f.get("qh3_pct")), "long3_pct": _r(f.get("long3_pct")),
                   "prior_placeholder": int(f.get("prior_placeholder", 0))},
        "flags": flags_for(f), "p_base": None, "p_adj": None, "action": "none_shadow_only", "result": result,
    }


def validate_shadow_row(row):
    """Returns a list of problems (empty = valid)."""
    errs = []
    if row.get("schema") != SCHEMA:
        errs.append("schema")
    if row.get("sport") != "MLB":
        errs.append("sport")
    if row.get("action") != "none_shadow_only":
        errs.append("action")
    if row.get("asof") != "prior_dates_only":
        errs.append("asof")
    for k, t in (("slate_date", str), ("game_pk", int), ("team_id", int), ("pitcher_id", int), ("flags", list),
                 ("team", dict), ("pitcher", dict)):
        if not isinstance(row.get(k), t):
            errs.append(k)
    if errs:
        return errs
    st = row.get("state_through")
    if st is not None and not (str(st) < row["slate_date"]):
        errs.append("state_through_not_before_slate")
    for fl in row["flags"]:
        if fl not in KNOWN_FLAGS:
            errs.append("unknown_flag:%s" % fl)
    tm = row["team"]
    u = tm.get("u_short10")
    if not (isinstance(u, float) and 0.0 <= u <= 1.0):
        errs.append("team.u_short10")
    rk, nt = tm.get("short_rank"), tm.get("n_teams")
    if rk is not None and not (isinstance(rk, int) and isinstance(nt, int) and 1 <= rk <= nt):
        errs.append("team.short_rank")
    if (FLAG_SHORT6 in row["flags"]) != bool(rk is not None and nt is not None and rk <= (TOP_N if nt >= N_TEAMS else int(nt * TOP_N / N_TEAMS))):
        errs.append("flag_rank_mismatch")
    if row.get("p_base") is not None or row.get("p_adj") is not None:
        errs.append("probability_fields_must_stay_null")
    res = row.get("result")
    if res is not None and res.get("exit_class") not in q.EXIT_CLASSES:
        errs.append("result.exit_class")
    return errs


# ---- leg annotation ------------------------------------------------------------------------------------------
def annotate_floor_leg(shadow, stat, rung, side, yes_bid=None, yes_ask=None, ticker=None):
    """One annotation row for a pitcher leg ('stat >= rung' bought on `side`). The only caution this feed
    carries is on YES strikeout floors that qualify for the frozen gate (ask >= 85c, width under 5c).
    A cautioned leg is replaced by the same class of leg on a DIFFERENT pitcher, never by a lower or tighter
    rung on the same pitcher. Every YES player prop keeps *PROT regardless of this annotation."""
    side = str(side).lower()
    if side not in ("yes", "no"):
        raise ValueError("side must be yes or no")
    if stat not in ("k", "outs"):
        raise ValueError("stat must be k or outs")
    side_ask = side_bid = None
    if yes_bid is not None and yes_ask is not None:
        side_ask = float(yes_ask) if side == "yes" else round(1.0 - float(yes_bid), 4)
        side_bid = float(yes_bid) if side == "yes" else round(1.0 - float(yes_ask), 4)
    width = None if side_ask is None else round(side_ask - side_bid, 2)
    tight = None if width is None else bool(width < TIGHT_WIDTH)
    gate_leg = bool(side == "yes" and stat == "k" and side_ask is not None and side_ask >= GATE_MIN_ASK and tight)
    placebo_leg = bool(side == "no" and stat == "k" and side_ask is not None and side_ask >= GATE_MIN_ASK and tight)
    fl = list(shadow["flags"])
    reasons = [FLAG_SHORT6] if (gate_leg and FLAG_SHORT6 in fl) else []
    return {
        "schema": LEG_SCHEMA, "sport": "MLB", "slate_date": shadow["slate_date"], "game_pk": shadow["game_pk"],
        "team_id": shadow["team_id"], "pitcher_id": shadow["pitcher_id"], "player_norm": shadow["player_norm"],
        "ticker": ticker,
        "leg_key": "%s|%s" % (ticker or "%s_%s_%d" % (shadow["player_norm"], stat, int(rung)), side),
        "gate_key": q.gate_key(ticker, side) if ticker else None,
        "stat": stat, "rung": int(rung), "side": side, "leg_class": q.leg_class(side, side_ask),
        "side_ask": side_ask, "side_bid": side_bid,
        "side_mid": None if side_ask is None else round((side_ask + side_bid) / 2, 4),
        "width": width, "tight": tight, "gate_leg": gate_leg, "placebo_leg": placebo_leg,
        "prot_required": side == "yes", "flags": fl,
        "u_short10": shadow["team"]["u_short10"], "u_short10_z": shadow["team"]["u_short10_z"],
        "short_rank": shadow["team"]["short_rank"], "short_flag": FLAG_SHORT6 in fl,
        "shadow_veto": bool(reasons), "veto_reasons": reasons,
        "replacement_rule": "different_pitcher_same_leg_class", "asof": shadow["asof"],
        "state_through": shadow["state_through"], "action": "none_shadow_only",
    }


# ---- post-mortem ---------------------------------------------------------------------------------------------
def postmortem_by_exit_class(legs):
    """legs: graded annotation rows carrying `hit` (0/1) and `exit_class`. One row per pitcher-game is kept
    (the first seen). Returns {exit_class: {games, lost, loss_rate, share_of_games, share_of_losses}}."""
    seen, games = set(), []
    for a in legs:
        k = (a["game_pk"], a["pitcher_id"])
        if k in seen:
            continue
        seen.add(k)
        games.append(a)
    n = len(games)
    n_lost = sum(1 for a in games if not a["hit"])
    out = {}
    for c in q.EXIT_CLASSES:
        g = [a for a in games if a.get("exit_class") == c]
        lost = sum(1 for a in g if not a["hit"])
        out[c] = {"games": len(g), "lost": lost, "loss_rate": (lost / len(g)) if g else None,
                  "share_of_games": (len(g) / n) if n else None,
                  "share_of_losses": (lost / n_lost) if n_lost else None}
    out["all"] = {"games": n, "lost": n_lost, "loss_rate": (n_lost / n) if n else None}
    return out


def write_jsonl(path, rows):
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True) + "\n")


# ---- command line: forward slate -----------------------------------------------------------------------------
def cmd_slate(a):
    import csv
    import datetime
    with open(a.state) as fh:
        st = FloorRiskState.from_json(json.load(fh))
    with open(a.constants) as fh:
        zc = json.load(fh)["u_short10_z"]
    if not (st.last_date < a.date):
        raise SystemExit("state runs through %s, not before slate %s" % (st.last_date, a.date))
    season = int(a.date[:4])
    table = st.team_short_table(season)
    qpct = st.q.team_pct_table(season)
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []
    with open(a.probables) as fh:
        for p in csv.DictReader(fh):
            f = st.features(int(p["team_id"]), int(p["pitcher_id"]), season, None, table, qpct)
            row = shadow_row(a.date, int(p["game_pk"]), int(p["team_id"]), int(p["pitcher_id"]), p["name"], f,
                             st.last_date, zc, None, now)
            errs = validate_shadow_row(row)
            if errs:
                raise SystemExit("invalid shadow row: %s" % errs)
            rows.append(row)
    out = os.path.join(a.out, "shadow_mlb04b_%s.jsonl" % a.date.replace("-", ""))
    write_jsonl(out, rows)
    print("wrote %d rows to %s" % (len(rows), out))


def cmd_update(a):
    """Apply finished starts (CSV: date,game_pk,team_id,pitcher_id,name,season,home,outs,bf,pit,runs,k) to the
    state, one date at a time in increasing order, and write the state back. Refuses a date already applied."""
    import csv
    with open(a.state) as fh:
        st = FloorRiskState.from_json(json.load(fh))
    with open(a.starts) as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        for c in ("game_pk", "team_id", "pitcher_id", "season", "home", "outs", "bf", "pit", "runs", "k"):
            r[c] = int(r[c])
    n0 = st.q.n_starts
    build_asof(rows, None, st)
    with open(a.out_state, "w") as fh:
        json.dump(st.to_json(), fh)
    print("applied %d starts; state now through %s" % (st.q.n_starts - n0, st.last_date))


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    u = sub.add_parser("update", help="apply finished starts to the state")
    u.add_argument("--state", required=True)
    u.add_argument("--starts", required=True)
    u.add_argument("--out-state", required=True)
    u.set_defaults(fn=cmd_update)
    s = sub.add_parser("slate", help="shadow rows for a probables CSV (game_pk,team_id,pitcher_id,name)")
    s.add_argument("--state", required=True)
    s.add_argument("--constants", required=True)
    s.add_argument("--probables", required=True)
    s.add_argument("--date", required=True)
    s.add_argument("--out", required=True)
    s.set_defaults(fn=cmd_slate)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
