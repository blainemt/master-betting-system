#!/usr/bin/env python3
"""CLA-258 prototype: manager third-time-through quick-hook index (catalog MLB-04).

Shadow-only research code. Reads flat files (parquet / CSV / JSON), never a database, and writes only
to the folder passed as --out. It places nothing, calls no trading API and imports no production module.

What it does
  1. Labels every start from its box line (opener, early exit, third-pass quick hook, knock-out,
     pitch-count exit, normal, long leash).
  2. Keeps an as-of state (league expected rates by pitcher leash bucket, team/manager observed and
     expected counts, pitcher own counts) that is updated only after every game of a date is featurised.
  3. Emits, per probable starter, the shrunk observed/expected indices, three caution flags and a
     shadow row that the parlay builder, the Dabble 16-leg builder and the pre-bet audit can read.
  4. Annotates pitcher legs (Kalshi strikeout ladder tickers, generic outs/strikeout legs) with the flags.

The index constants below were fixed in CLA-168 before any per-start file had been read. They are kept
unchanged here so the 2024-2026 scores in run_qh3_walkforward.py are out-of-sample for the definition.

CLI
  python3 qh3_index.py build  --src research/freebuff_runs/fbq529_work --out <dir> [--managers managers.csv]
  python3 qh3_index.py slate  --state <dir>/state_final.json --cuts <dir>/cuts.json \
                              --probables probables.csv --date 2027-04-01 --out <dir>
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import unicodedata
from datetime import datetime, timezone

SCHEMA = "cla258.mlb04.quick_hook.shadow.v1"
LEG_SCHEMA = "cla258.mlb04.quick_hook.leg.v1"
STATE_SCHEMA = "cla258.mlb04.quick_hook.state.v1"

# ---- index definition (pre-registered in CLA-168, unchanged) ---------------------------------------------
W_LO, W_HI = 18, 21              # exit window in batters faced: end of pass 2 .. third batter of pass 3
LONG_BF = 25                     # long leash: faced at least seven batters of pass 3
OPENER_BF, OPENER_PIT = 9, 40    # opener / planned short start: excluded from the index denominator
CLEAN_RUNS = 2                   # "pitching well": at most two runs charged
QH_MAX_PIT = 95                  # a removal above 95 pitches is a pitch-count removal, not a quick hook
M_PREV, M_CUR = 20.0, 10.0       # shrinkage in expected events (previous season, current season)
LEASH_EDGES = (80.0, 90.0, 98.0)  # pitcher's own mean pitches over his last 10 starts
MIN_HIST = 3                     # starts needed before a pitcher gets a leash bucket
HIST_LEN = 10
LEAGUE_MIN_ELIG = 200            # eligible starts before league rates replace the placeholders
PLACEHOLDER_QH, PLACEHOLDER_LONG = 0.14, 0.35
BUCKET_SHRINK = 20.0
SHORT10_FLAG = 0.15
# ---- additions in CLA-258 (exploratory, not part of the pre-registered index) ----------------------------
M_PIT = 5.0                      # shrinkage of the pitcher's own observed/expected ratio, in expected events
IDX_CLIP = (0.2, 5.0)

FLAG_LONG = "long_leash_no_ceiling_caution"
FLAG_QUICK = "quick_hook_mid_floor_caution"
FLAG_SHORT = "short_start_team_floor_caution"
EXIT_CLASSES = ("opener", "early_ko", "early_short", "qh3", "ko3", "pc3", "normal", "long3")
INDEX_NAMES = ("qh3_idx", "long3_idx", "qh3_idx_lpo", "long3_idx_lpo", "p_qh3_idx", "p_long3_idx",
               "qh3_idx_c", "long3_idx_c", "qh3_idx_lpo_c", "long3_idx_lpo_c", "p_qh3_idx_c", "p_long3_idx_c")
LOG_NAMES = tuple("log_" + n.replace("_idx", "") for n in INDEX_NAMES)


# ---- start labels ------------------------------------------------------------------------------------------
def classify_start(bf, pit, runs, outs):
    """Labels of one finished start from its box line. Outcomes only: never a feature of the same game."""
    bf, pit, runs, outs = int(bf), int(pit), int(runs), int(outs)
    opener = bf <= OPENER_BF and pit <= OPENER_PIT
    elig = (not opener) and bf >= W_LO
    exit_w3 = elig and bf <= W_HI
    clean = runs <= CLEAN_RUNS
    qh3 = exit_w3 and clean and pit <= QH_MAX_PIT
    ko3 = exit_w3 and not clean
    pc3 = exit_w3 and clean and pit > QH_MAX_PIT
    long3 = elig and bf >= LONG_BF
    if opener:
        cls = "opener"
    elif bf < W_LO:
        cls = "early_short" if clean else "early_ko"
    elif qh3:
        cls = "qh3"
    elif ko3:
        cls = "ko3"
    elif pc3:
        cls = "pc3"
    elif long3:
        cls = "long3"
    else:
        cls = "normal"
    return {"opener": int(opener), "elig": int(elig), "exit_w3": int(exit_w3), "qh3": int(qh3),
            "ko3": int(ko3), "pc3": int(pc3), "long3": int(long3), "short10": int(outs < 10),
            "exit_class": cls}


def leash_bucket(mean_pit, n_hist):
    if n_hist < MIN_HIST or mean_pit is None:
        return "unk"
    for i, edge in enumerate(LEASH_EDGES):
        if mean_pit < edge:
            return "b%d" % i
    return "b%d" % len(LEASH_EDGES)


def shrunk_index(o_cur, e_cur, o_prev, e_prev, m_cur=M_CUR, m_prev=M_PREV):
    """Observed/expected ratio, shrunk toward the previous-season ratio, which is shrunk toward 1."""
    r_prev = (o_prev + m_prev) / (e_prev + m_prev)
    return (o_cur + m_cur * r_prev) / (e_cur + m_cur)


def clip_log(x):
    return math.log(min(max(x, IDX_CLIP[0]), IDX_CLIP[1]))


def norm_name(name):
    """Letters-only lowercase key, accents folded (the join key the leg panels already use)."""
    s = unicodedata.normalize("NFKD", str(name or ""))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return re.sub(r"[^a-z]", "", s.lower())


# ---- manager lookup ----------------------------------------------------------------------------------------
def manager_lookup_from_rows(rows):
    """rows: dicts with team_id, manager_id, from_date, to_date (ISO dates, inclusive).
    Returns f(team_id, date_iso) -> manager_id or None."""
    by_team = {}
    for r in rows:
        by_team.setdefault(int(r["team_id"]), []).append(
            (str(r["from_date"])[:10], str(r["to_date"])[:10], str(r["manager_id"])))

    def look(team_id, date_iso):
        for lo, hi, mid in by_team.get(int(team_id), []):
            if lo <= date_iso <= hi:
                return mid
        return None
    return look


def manager_lookup_from_csv(path):
    import csv
    with open(path, newline="") as fh:
        return manager_lookup_from_rows(list(csv.DictReader(fh)))


# ---- as-of state -------------------------------------------------------------------------------------------
_Z5 = (0.0,) * 7   # n_elig, o_qh, e_qh, o_long, e_long, e_qh_c, e_long_c (last two: league-recalibrated)


class QuickHookState:
    """Everything the index needs, as plain dict/list values so it round-trips through JSON.

    Contract: features() reads only; apply_date() first computes the as-of features of every start of the
    date and only then adds the date's outcomes. A doubleheader therefore cannot see its own first game."""

    def __init__(self):
        self.pit_hist = {}    # pitcher -> last HIST_LEN [outs, bf, pit, k, runs]
        self.pit_n = {}       # pitcher -> starts seen
        self.pit_oe = {}      # pitcher -> [n_elig, o_qh, e_qh, o_long, e_long], all seasons seen
        self.lg = {}          # leash bucket -> [eligible, qh3, long3]
        self.lg_all = [0.0, 0.0, 0.0]
        self.lg_tot = {"n": 0.0, "outs": 0.0, "bf": 0.0, "pit": 0.0, "k": 0.0, "runs": 0.0}
        self.ts = {}          # "team|mgr|season" -> {n, outs, tto3, short10, n_elig, o_qh, e_qh, o_long, e_long}
        self.tsp = {}         # "team|mgr|season|pitcher" -> [n_elig, o_qh, e_qh, o_long, e_long]
        self.lgs = {}         # season -> league [n_elig, o_qh, e_qh, o_long, e_long] (centres the index)
        self.teams = {}       # team_id -> its latest key (for the cross-team rank)
        self.last_date = None
        self.n_starts = 0

    # -- serialisation
    def to_json(self):
        return {"schema": STATE_SCHEMA, "last_date": self.last_date, "n_starts": self.n_starts,
                "pit_hist": self.pit_hist, "pit_n": self.pit_n, "pit_oe": self.pit_oe, "lg": self.lg,
                "lg_all": self.lg_all, "lg_tot": self.lg_tot, "ts": self.ts, "tsp": self.tsp, "lgs": self.lgs,
                "teams": self.teams}

    @classmethod
    def from_json(cls, d):
        if d.get("schema") != STATE_SCHEMA:
            raise ValueError("unexpected state schema: %r" % d.get("schema"))
        s = cls()
        for k in ("last_date", "n_starts", "pit_hist", "pit_n", "pit_oe", "lg", "lg_all", "lg_tot", "ts", "tsp", "lgs",
                  "teams"):
            setattr(s, k, d[k])
        return s

    # -- helpers
    @staticmethod
    def mgr_key(team_id, manager_id=None):
        return "%d|%s" % (int(team_id), manager_id if manager_id else "team")

    def _league(self):
        L = self.lg_tot
        n = max(L["n"], 1.0)
        bf = max(L["bf"], 1.0)
        return {"outs": (L["outs"] / n) or 15.6, "bf": (L["bf"] / n) or 22.8, "pit": (L["pit"] / n) or 86.0,
                "k_bf": (L["k"] / bf) or 0.22, "r_bf": (L["runs"] / bf) or 0.12}

    def expected(self, pitcher_id):
        """Leash bucket and league expected quick-hook / long-leash rates for this pitcher, as of now."""
        h = self.pit_hist.get(str(pitcher_id), [])
        n_hist = len(h)
        mean_pit = (sum(x[2] for x in h) / n_hist) if n_hist else None
        b = leash_bucket(mean_pit, n_hist)
        placeholder = self.lg_all[0] < LEAGUE_MIN_ELIG
        all_e = max(self.lg_all[0], 1.0)
        base_qh = PLACEHOLDER_QH if placeholder else self.lg_all[1] / all_e
        base_long = PLACEHOLDER_LONG if placeholder else self.lg_all[2] / all_e
        g = self.lg.get(b, [0.0, 0.0, 0.0])
        e_qh = (g[1] + BUCKET_SHRINK * base_qh) / (g[0] + BUCKET_SHRINK)
        e_long = (g[2] + BUCKET_SHRINK * base_long) / (g[0] + BUCKET_SHRINK)
        return {"leash_bucket": b, "mean_pit_l10": mean_pit, "n_hist": n_hist, "e_qh": e_qh, "e_long": e_long,
                "prior_placeholder": int(placeholder)}

    def _team_idx_c(self, key, season):
        cur = self.ts.get("%s|%d" % (key, season), {})
        prv = self.ts.get("%s|%d" % (key, season - 1), {})
        g = lambda d, k: float(d.get(k, 0.0))
        return (shrunk_index(g(cur, "o_qh"), g(cur, "e_qh_c"), g(prv, "o_qh"), g(prv, "e_qh_c")),
                shrunk_index(g(cur, "o_long"), g(cur, "e_long_c"), g(prv, "o_long"), g(prv, "e_long_c")))

    def team_pct_table(self, season, look=None, date_iso=None):
        """Mid-rank percentile of every known team's centred index among all teams, as of now.
        Rank labels cannot drift with the league or the calendar; fixed cut points did (see the report)."""
        vals = {}
        for t, key in self.teams.items():
            if look and date_iso:
                key = self.mgr_key(int(t), look(int(t), date_iso))
            vals[t] = self._team_idx_c(key, int(season))
        n = len(vals)
        out = {t: {} for t in vals}
        for j, nm in ((0, "qh3_pct"), (1, "long3_pct")):
            for t, v in vals.items():
                below = sum(1 for u in vals.values() if u[j] < v[j])
                ties = sum(1 for u in vals.values() if u[j] == v[j])
                out[t][nm] = (below + 0.5 * ties) / n
        return out

    def features(self, team_id, pitcher_id, season, manager_id=None, pct=None):
        """As-of feature block for one probable starter. Pure read of the state.
        pct: optional team_pct_table() result; adds qh3_pct / long3_pct (0.5 when the team is unknown)."""
        pid, season = str(pitcher_id), int(season)
        key = self.mgr_key(team_id, manager_id)
        lg = self._league()
        ex = self.expected(pid)
        h = self.pit_hist.get(pid, [])
        n_hist = len(h)
        s = [sum(x[i] for x in h) for i in range(5)] if n_hist else [0.0] * 5
        cur = self.ts.get("%s|%d" % (key, season), {})
        prv = self.ts.get("%s|%d" % (key, season - 1), {})
        own_c = self.tsp.get("%s|%d|%s" % (key, season, pid), _Z5)
        own_p = self.tsp.get("%s|%d|%s" % (key, season - 1, pid), _Z5)
        g = lambda d, k: float(d.get(k, 0.0))
        po = self.pit_oe.get(pid, _Z5)
        prev_n = g(prv, "n")
        f = {
            "p_outs": (s[0] + 3 * lg["outs"]) / (n_hist + 3),
            "p_bf": (s[1] + 3 * lg["bf"]) / (n_hist + 3),
            "p_pit": (s[2] + 3 * lg["pit"]) / (n_hist + 3),
            "p_k_bf": (s[3] + 50 * lg["k_bf"]) / (s[1] + 50),
            "p_r_bf": (s[4] + 50 * lg["r_bf"]) / (s[1] + 50),
            "p_nlog": math.log1p(self.pit_n.get(pid, 0)),
            "p_n_starts": int(self.pit_n.get(pid, 0)),
            "leash_bucket": ex["leash_bucket"], "mean_pit_l10": ex["mean_pit_l10"],
            "e_qh": ex["e_qh"], "e_long": ex["e_long"], "prior_placeholder": ex["prior_placeholder"],
            # pre-registered team / manager index
            "qh3_idx": shrunk_index(g(cur, "o_qh"), g(cur, "e_qh"), g(prv, "o_qh"), g(prv, "e_qh")),
            "long3_idx": shrunk_index(g(cur, "o_long"), g(cur, "e_long"), g(prv, "o_long"), g(prv, "e_long")),
            # exploratory: same index with this pitcher's own starts removed, and the pitcher's own ratio
            "qh3_idx_lpo": shrunk_index(g(cur, "o_qh") - own_c[1], g(cur, "e_qh") - own_c[2],
                                        g(prv, "o_qh") - own_p[1], g(prv, "e_qh") - own_p[2]),
            "long3_idx_lpo": shrunk_index(g(cur, "o_long") - own_c[3], g(cur, "e_long") - own_c[4],
                                          g(prv, "o_long") - own_p[3], g(prv, "e_long") - own_p[4]),
            "p_qh3_idx": (po[1] + M_PIT) / (po[2] + M_PIT),
            "p_long3_idx": (po[3] + M_PIT) / (po[4] + M_PIT),
            "p_elig": po[0],
            "qh3_num": g(cur, "o_qh"), "qh3_exp": g(cur, "e_qh"), "qh3_elig": g(cur, "n_elig"),
            "qh3_num_prev": g(prv, "o_qh"), "qh3_exp_prev": g(prv, "e_qh"),
            "long3_num": g(cur, "o_long"), "long3_exp": g(cur, "e_long"),
            "long3_num_prev": g(prv, "o_long"), "long3_exp_prev": g(prv, "e_long"),
            # unconditional team rates (the specialist v3 idea), kept for comparison and for the short flag
            "u_outs": (g(cur, "outs") + 15 * ((g(prv, "outs") + 30 * lg["outs"]) / (prev_n + 30))) / (g(cur, "n") + 15),
            "u_tto3": (g(cur, "tto3") + 15 * ((g(prv, "tto3") + 30 * 0.86) / (prev_n + 30))) / (g(cur, "n") + 15),
            "u_short10": (g(cur, "short10") + 15 * ((g(prv, "short10") + 30 * 0.10) / (prev_n + 30))) / (g(cur, "n") + 15),
            "mgr_key": key, "mgr_source": "manager" if manager_id else "team_proxy",
        }
        # Centring (added in CLA-258). The league's own observed/expected ratio is not 1: the expected rates
        # come from an expanding all-history table and the league got quicker after 2023. Each start's
        # expected rate is therefore also stored recalibrated to the league level of its own date
        # (e_qh_c = e_qh x league ratio as of that date) and the centred index is observed over that.
        # Dividing the finished index by the league ratio is NOT equivalent: the league ratio is hardly
        # shrunk and a team ratio is, so the quotient over-corrects (it averaged -0.115 in log in 2024).
        lc = self.lgs.get(str(season), _Z5)
        lp = self.lgs.get(str(season - 1), _Z5)
        lg_qh = shrunk_index(lc[1], lc[2], lp[1], lp[2])
        lg_long = shrunk_index(lc[3], lc[4], lp[3], lp[4])
        f.update({"lg_qh3_idx": lg_qh, "lg_long3_idx": lg_long,
                  "e_qh_c": ex["e_qh"] * lg_qh, "e_long_c": ex["e_long"] * lg_long,
                  "qh3_idx_c": shrunk_index(g(cur, "o_qh"), g(cur, "e_qh_c"), g(prv, "o_qh"), g(prv, "e_qh_c")),
                  "long3_idx_c": shrunk_index(g(cur, "o_long"), g(cur, "e_long_c"),
                                              g(prv, "o_long"), g(prv, "e_long_c")),
                  "qh3_idx_lpo_c": shrunk_index(g(cur, "o_qh") - own_c[1], g(cur, "e_qh_c") - own_c[5],
                                                g(prv, "o_qh") - own_p[1], g(prv, "e_qh_c") - own_p[5]),
                  "long3_idx_lpo_c": shrunk_index(g(cur, "o_long") - own_c[3], g(cur, "e_long_c") - own_c[6],
                                                  g(prv, "o_long") - own_p[3], g(prv, "e_long_c") - own_p[6]),
                  "p_qh3_idx_c": (po[1] + M_PIT) / (po[5] + M_PIT),
                  "p_long3_idx_c": (po[3] + M_PIT) / (po[6] + M_PIT)})
        for nm in INDEX_NAMES:
            f["log_" + nm.replace("_idx", "")] = clip_log(f[nm])
        tp = (pct or {}).get(str(int(team_id)), {})
        f["qh3_pct"] = float(tp.get("qh3_pct", 0.5))
        f["long3_pct"] = float(tp.get("long3_pct", 0.5))
        return f

    def apply_date(self, date_iso, starts, look=None):
        """starts: finished starts of ONE date, dicts with game_pk, team_id, pitcher_id, season, outs, bf,
        pit, runs, k. Returns one as-of row per start (features computed before any of the date's outcomes
        are added), then updates the state."""
        if self.last_date is not None and date_iso <= self.last_date:
            raise ValueError("dates must be applied in increasing order: %s after %s" % (date_iso, self.last_date))
        staged = []
        pcts = {}
        for r in starts:
            mgr = look(r["team_id"], date_iso) if look else None
            if int(r["season"]) not in pcts:
                pcts[int(r["season"])] = self.team_pct_table(r["season"], look, date_iso)
            f = self.features(r["team_id"], r["pitcher_id"], r["season"], mgr, pcts[int(r["season"])])
            lab = classify_start(r["bf"], r["pit"], r["runs"], r["outs"])
            staged.append((r, f, lab))
        for r, f, lab in staged:
            pid, season = str(r["pitcher_id"]), int(r["season"])
            h = self.pit_hist.setdefault(pid, [])
            h.append([float(r["outs"]), float(r["bf"]), float(r["pit"]), float(r["k"]), float(r["runs"])])
            del h[:-HIST_LEN]
            self.pit_n[pid] = self.pit_n.get(pid, 0) + 1
            self.teams[str(int(r["team_id"]))] = f["mgr_key"]
            for kk in ("outs", "bf", "pit", "k", "runs"):
                self.lg_tot[kk] += float(r[kk])
            self.lg_tot["n"] += 1.0
            cur = self.ts.setdefault("%s|%d" % (f["mgr_key"], season), {})
            for kk, v in (("n", 1.0), ("outs", float(r["outs"])), ("tto3", float(int(r["bf"]) >= 19)),
                          ("short10", float(lab["short10"]))):
                cur[kk] = cur.get(kk, 0.0) + v
            if lab["elig"]:
                b = f["leash_bucket"]
                g = self.lg.setdefault(b, [0.0, 0.0, 0.0])
                g[0] += 1.0; g[1] += lab["qh3"]; g[2] += lab["long3"]
                self.lg_all[0] += 1.0; self.lg_all[1] += lab["qh3"]; self.lg_all[2] += lab["long3"]
                add = (1.0, float(lab["qh3"]), f["e_qh"], float(lab["long3"]), f["e_long"],
                       f["e_qh_c"], f["e_long_c"])
                for kk, v in zip(("n_elig", "o_qh", "e_qh", "o_long", "e_long", "e_qh_c", "e_long_c"), add):
                    cur[kk] = cur.get(kk, 0.0) + v
                tk = "%s|%d|%s" % (f["mgr_key"], season, pid)
                self.tsp[tk] = [a + b_ for a, b_ in zip(self.tsp.get(tk, _Z5), add)]
                self.pit_oe[pid] = [a + b_ for a, b_ in zip(self.pit_oe.get(pid, _Z5), add)]
                self.lgs[str(season)] = [a + b_ for a, b_ in zip(self.lgs.get(str(season), _Z5), add)]
            self.n_starts += 1
        self.last_date = date_iso
        out = []
        for r, f, lab in staged:
            row = {k: r[k] for k in ("game_pk", "team_id", "pitcher_id", "season", "outs", "bf", "pit", "runs", "k")}
            row.update({"date": date_iso, "home": r.get("home"), "name": r.get("name")})
            row.update(lab)
            row.update(f)
            out.append(row)
        return out


def build_asof(starts, look=None, state=None):
    """starts: iterable of start dicts with a 'date' ISO string. Returns (rows, state)."""
    state = state or QuickHookState()
    by_date = {}
    for r in starts:
        by_date.setdefault(str(r["date"])[:10], []).append(r)
    rows = []
    for d in sorted(by_date):
        day = sorted(by_date[d], key=lambda r: (r["game_pk"], r["team_id"]))
        rows.extend(state.apply_date(d, day, look))
    return rows, state


# ---- flags, shadow rows, leg annotation --------------------------------------------------------------------
def tercile(x, cuts):
    return 0 if x <= cuts[0] else (2 if x > cuts[1] else 1)


def make_cuts(rows, max_season):
    """Tercile cut points of the log indices over seasons <= max_season (frozen before the scored season)."""
    def q(vals, p):
        v = sorted(vals)
        if not v:
            raise ValueError("no rows to cut")
        pos = p * (len(v) - 1)
        lo = int(math.floor(pos)); hi = min(lo + 1, len(v) - 1)
        return v[lo] + (v[hi] - v[lo]) * (pos - lo)
    tr = [r for r in rows if int(r["season"]) <= max_season]
    out = {"fit_through_season": int(max_season), "n": len(tr)}
    for nm in LOG_NAMES:
        vals = [r[nm] for r in tr]
        out[nm] = [q(vals, 1 / 3), q(vals, 2 / 3)]
    return out


def pct_tercile(p):
    return 0 if p <= 1.0 / 3 else (2 if p > 2.0 / 3 else 1)


def flags_for(f, cuts=None, prereg=False):
    """The three caution flags. A flag is audit context only; it changes no stake or leg.
    Default (the shadow feed): thirds of the cross-team rank of the centred index on the slate date.
    prereg=True: the CLA-168 wording exactly (uncentred index against cut points fitted on earlier seasons),
    kept so the two can be compared while the feed is in shadow."""
    if prereg:
        long_hi = f["log_long3"] > cuts["log_long3"][1]
        quick_lo = f["log_qh3"] <= cuts["log_qh3"][0]
        quick_hi = f["log_qh3"] > cuts["log_qh3"][1]
    else:
        long_hi = pct_tercile(f["long3_pct"]) == 2
        quick_lo = pct_tercile(f["qh3_pct"]) == 0
        quick_hi = pct_tercile(f["qh3_pct"]) == 2
    fl = []
    if long_hi and quick_lo:
        fl.append(FLAG_LONG)
    if quick_hi:
        fl.append(FLAG_QUICK)
    if f["u_short10"] > SHORT10_FLAG:
        fl.append(FLAG_SHORT)
    return fl


def _r(x, n=4):
    return None if x is None else round(float(x), n)


def shadow_row(slate_date, game_pk, team_id, pitcher_id, name, f, cuts, state_through, result=None,
               built_at_utc=None):
    row = {
        "schema": SCHEMA, "sport": "MLB", "slate_date": slate_date, "game_pk": int(game_pk),
        "team_id": int(team_id), "pitcher_id": int(pitcher_id), "pitcher_name": name, "player_norm": norm_name(name),
        "built_at_utc": built_at_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "asof": "prior_dates_only", "state_through": state_through,
        "mgr_key": f["mgr_key"], "mgr_source": f["mgr_source"],
        # idx = league-centred index (1.0 = league-typical on the slate date); idx_raw = CLA-168 uncentred value
        "qh3": {"idx": _r(f["qh3_idx_c"]), "idx_raw": _r(f["qh3_idx"]), "idx_lpo": _r(f["qh3_idx_lpo_c"]),
                "league": _r(f["lg_qh3_idx"]), "num": _r(f["qh3_num"], 1),
                "exp": _r(f["qh3_exp"], 3), "elig": int(f["qh3_elig"]), "num_prev": _r(f["qh3_num_prev"], 1),
                "exp_prev": _r(f["qh3_exp_prev"], 3), "pct": _r(f["qh3_pct"]),
                "tercile": pct_tercile(f["qh3_pct"])},
        "long3": {"idx": _r(f["long3_idx_c"]), "idx_raw": _r(f["long3_idx"]), "idx_lpo": _r(f["long3_idx_lpo_c"]),
                  "league": _r(f["lg_long3_idx"]), "num": _r(f["long3_num"], 1),
                  "exp": _r(f["long3_exp"], 3), "num_prev": _r(f["long3_num_prev"], 1),
                  "exp_prev": _r(f["long3_exp_prev"], 3), "pct": _r(f["long3_pct"]),
                  "tercile": pct_tercile(f["long3_pct"])},
        "pitcher": {"leash_bucket": f["leash_bucket"], "mean_pit_l10": _r(f["mean_pit_l10"], 1),
                    "n_starts": int(f["p_n_starts"]), "qh3_idx": _r(f["p_qh3_idx_c"]),
                    "long3_idx": _r(f["p_long3_idx_c"]), "e_qh": _r(f["e_qh"]), "e_long": _r(f["e_long"])},
        "u_tto3": _r(f["u_tto3"]), "u_short10": _r(f["u_short10"]), "u_outs": _r(f["u_outs"], 2),
        "prior_placeholder": int(f["prior_placeholder"]),
        "flags": flags_for(f), "flags_uncentred_prereg": flags_for(f, cuts, prereg=True),
        "cuts_fit_through_season": cuts["fit_through_season"],
        "action": "none_shadow_only", "p_base": None, "p_adj": None, "leg_refs": [],
        "result": result,
    }
    return row


_REQ = {"schema": str, "sport": str, "slate_date": str, "game_pk": int, "team_id": int, "pitcher_id": int,
        "player_norm": str, "built_at_utc": str, "asof": str, "mgr_key": str, "mgr_source": str, "qh3": dict,
        "long3": dict, "pitcher": dict, "u_tto3": float, "u_short10": float, "flags": list, "action": str}


def validate_shadow_row(row):
    """Returns a list of problems (empty = valid). Consumers should drop a row that fails, never guess."""
    errs = []
    for k, t in _REQ.items():
        if k not in row:
            errs.append("missing:" + k)
        elif not isinstance(row[k], t) or isinstance(row[k], bool):
            errs.append("type:" + k)
    if errs:
        return errs
    if row["schema"] != SCHEMA:
        errs.append("schema")
    if row["sport"] != "MLB":
        errs.append("sport")
    if row["asof"] != "prior_dates_only":
        errs.append("asof")
    if row["action"] != "none_shadow_only":
        errs.append("action")
    if row["mgr_source"] not in ("manager", "team_proxy"):
        errs.append("mgr_source")
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", row["slate_date"]):
        errs.append("slate_date")
    if row.get("state_through") and not row["state_through"] < row["slate_date"]:
        errs.append("state_not_before_slate")
    for blk in ("qh3", "long3"):
        v = row[blk].get("idx")
        if not isinstance(v, float) or not (0.0 < v < 20.0):
            errs.append(blk + ".idx")
        if row[blk].get("tercile") not in (0, 1, 2):
            errs.append(blk + ".tercile")
    for fl in row["flags"]:
        if fl not in (FLAG_LONG, FLAG_QUICK, FLAG_SHORT):
            errs.append("flag:" + str(fl))
    res = row.get("result")
    if res is not None and res.get("exit_class") not in EXIT_CLASSES:
        errs.append("result.exit_class")
    return errs


_TICKER = re.compile(r"^(KXMLBKS(?:PROT)?)-(\d{2}[A-Z]{3}\d{2}\d{4}[A-Z]+)-(([A-Z]{2,3})([A-Z]+)(\d+))-(\d+)$")


def parse_kalshi_k_ticker(ticker):
    """KXMLBKS-26SEP271505CHCBOS-CHCSIMANAGA18-6 -> series, event, team code, player token, rung (K >= rung).
    A *PROT twin series (KXMLBKSPROT, not seen on disk) is accepted and mapped to the same base series."""
    m = _TICKER.match(str(ticker))
    if not m:
        return None
    return {"series": m.group(1), "base_series": "KXMLBKS", "event_ticker": "%s-%s" % (m.group(1), m.group(2)),
            "player_segment": m.group(3), "team_code": m.group(4), "player_token": m.group(5), "jersey": m.group(6),
            "rung": int(m.group(7))}


def gate_key(ticker, side):
    """The key preplacement_gate.canonical_player_market_key builds from a 4-segment Kalshi ticker:
    lowercase alphanumeric player segment | base series (PROT stripped) | line | side."""
    p = parse_kalshi_k_ticker(ticker)
    if not p:
        return None
    return "%s|%s|%d|%s" % (re.sub(r"[^a-z0-9]", "", p["player_segment"].lower()), p["base_series"], p["rung"], side)


def leg_class(side, side_ask):
    """Leg class by the price of the side being bought (the program buys 90%+ legs)."""
    if side_ask is None:
        return "unpriced"
    if side_ask >= 0.90:
        return "yes_floor" if side == "yes" else "no_ceiling"
    if side_ask <= 0.15:
        return "yes_right_tail" if side == "yes" else "no_longshot"
    return "mid"


def annotate_leg(shadow, stat, rung, side, yes_bid=None, yes_ask=None, ticker=None, tight_width=0.05):
    """One annotation row for a pitcher leg. stat in {'k','outs'}; the leg is 'stat >= rung' bought on `side`.

    The annotation never changes a probability. `shadow_veto` only says the pre-registered caution applies:
      NO ceiling + long-leash flag           -> the starter may be left in deep, the NO side is at risk
      YES floor on outs 13-18 + quick flag   -> the starter may be pulled at the top of pass 3
      YES floor + short-start flag           -> the team runs many starts under 10 outs
    A vetoed leg is to be replaced by the same class of leg on a DIFFERENT pitcher, never by a tighter rung
    on the same pitcher. Every YES player prop keeps *PROT regardless of this annotation."""
    side = str(side).lower()
    if side not in ("yes", "no"):
        raise ValueError("side must be yes or no")
    if stat not in ("k", "outs"):
        raise ValueError("stat must be k or outs")
    side_ask = side_bid = None
    if yes_bid is not None and yes_ask is not None:
        side_ask = yes_ask if side == "yes" else round(1.0 - yes_bid, 4)
        side_bid = yes_bid if side == "yes" else round(1.0 - yes_ask, 4)
    width = None if side_ask is None else round(side_ask - side_bid, 2)   # rounded: 0.85-0.80 < 0.05 in floats
    cls = leg_class(side, side_ask)
    fl = list(shadow["flags"])
    reasons = []
    if cls == "no_ceiling" and FLAG_LONG in fl:
        reasons.append(FLAG_LONG)
    if cls == "yes_floor" and stat == "outs" and 13 <= int(rung) <= 18 and FLAG_QUICK in fl:
        reasons.append(FLAG_QUICK)
    if cls == "yes_floor" and FLAG_SHORT in fl:
        reasons.append(FLAG_SHORT)
    return {
        "schema": LEG_SCHEMA, "sport": "MLB", "slate_date": shadow["slate_date"], "game_pk": shadow["game_pk"],
        "pitcher_id": shadow["pitcher_id"], "player_norm": shadow["player_norm"], "ticker": ticker,
        "leg_key": "%s|%s" % (ticker or "%s_%s_%d" % (shadow["player_norm"], stat, int(rung)), side),
        "gate_key": gate_key(ticker, side) if ticker else None,
        "stat": stat, "rung": int(rung), "side": side, "leg_class": cls,
        "side_ask": side_ask, "side_bid": side_bid, "side_mid": None if side_ask is None else round((side_ask + side_bid) / 2, 4),
        "width": width, "tight": None if width is None else bool(width < tight_width),
        "prot_required": side == "yes", "flags": fl, "shadow_veto": bool(reasons), "veto_reasons": reasons,
        "replacement_rule": "different_pitcher_same_leg_class", "qh3_idx": shadow["qh3"]["idx"],
        "long3_idx": shadow["long3"]["idx"], "qh3_tercile": shadow["qh3"]["tercile"],
        "long3_tercile": shadow["long3"]["tercile"], "action": "none_shadow_only",
    }


# ---- file loaders (research inputs) ------------------------------------------------------------------------
def load_starts(src, seasons=(2023, 2024, 2025, 2026)):
    """Starter box lines joined to the schedule. Returns a list of start dicts sorted by date."""
    import pandas as pd
    box = pd.concat([pd.read_parquet("%s/box_starters_%d.parquet" % (src, s)) for s in seasons], ignore_index=True)
    gm = pd.concat([pd.read_parquet("%s/games_%d.parquet" % (src, s)) for s in seasons], ignore_index=True)
    gm = gm[["game_pk", "season", "official_date", "game_type", "home_id"]].drop_duplicates("game_pk")
    df = box.merge(gm, on="game_pk", how="inner")
    df = df[df.game_type == "R"].copy()
    df = df.rename(columns={"battersFaced": "bf", "numberOfPitches": "pit", "strikeOuts": "k", "official_date": "date"})
    for c in ("outs", "bf", "pit", "runs", "k"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["outs", "bf", "pit", "runs", "k"])
    df["home"] = (df.team_id == df.home_id).astype(int)
    df = df.drop_duplicates(["game_pk", "team_id"]).sort_values(["date", "game_pk", "team_id"])
    cols = ["game_pk", "team_id", "pitcher_id", "name", "season", "date", "home", "outs", "bf", "pit", "runs", "k"]
    out = df[cols].to_dict("records")
    for r in out:
        for c in ("game_pk", "team_id", "pitcher_id", "season", "home", "outs", "bf", "pit", "runs", "k"):
            r[c] = int(r[c])
    return out


def result_block(r):
    return {"outs": int(r["outs"]), "bf": int(r["bf"]), "pitches": int(r["pit"]), "runs": int(r["runs"]),
            "k": int(r["k"]), "exit_class": r["exit_class"]}


def write_jsonl(path, rows):
    with open(path, "w") as fh:
        for r in rows:
            fh.write(json.dumps(r, sort_keys=True) + "\n")


def cmd_build(a):
    os.makedirs(a.out, exist_ok=True)
    look = manager_lookup_from_csv(a.managers) if a.managers else None
    rows, state = build_asof(load_starts(a.src), look)
    last = max(int(r["season"]) for r in rows)
    cuts = make_cuts(rows, last - 1)
    built = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    prev_date = {}
    dates = sorted({r["date"] for r in rows})
    for i, d in enumerate(dates):
        prev_date[d] = dates[i - 1] if i else None
    sh = [shadow_row(r["date"], r["game_pk"], r["team_id"], r["pitcher_id"], r["name"], r, cuts,
                     prev_date[r["date"]], result_block(r), built) for r in rows if int(r["season"]) == last]
    bad = [e for s in sh for e in validate_shadow_row(s)]
    if bad:
        raise SystemExit("shadow rows failed validation: %s" % sorted(set(bad)))
    write_jsonl("%s/shadow_mlb04_%d.jsonl" % (a.out, last), sh)
    import pandas as pd
    pd.DataFrame(rows).to_parquet("%s/qh_starts.parquet" % a.out, index=False)   # 19k rows x 80 columns: too big as JSONL
    json.dump(cuts, open("%s/cuts_through_%d.json" % (a.out, last - 1), "w"), indent=1)
    json.dump(make_cuts(rows, last), open("%s/cuts_through_%d.json" % (a.out, last), "w"), indent=1)
    json.dump(state.to_json(), open("%s/state_final.json" % a.out, "w"))
    print(json.dumps({"starts": len(rows), "shadow_rows": len(sh), "state_through": state.last_date,
                      "mgr_source": "manager" if look else "team_proxy"}))


def cmd_slate(a):
    """Forward use: probables.csv has game_pk, team_id, pitcher_id, name (one row per probable starter)."""
    import csv
    os.makedirs(a.out, exist_ok=True)
    state = QuickHookState.from_json(json.load(open(a.state)))
    cuts = json.load(open(a.cuts))
    if not state.last_date < a.date:
        raise SystemExit("state already includes %s; a slate must be after the state" % state.last_date)
    look = manager_lookup_from_csv(a.managers) if a.managers else None
    out = []
    pct = state.team_pct_table(int(a.date[:4]), look, a.date)
    with open(a.probables, newline="") as fh:
        for p in csv.DictReader(fh):
            mgr = look(p["team_id"], a.date) if look else None
            f = state.features(int(p["team_id"]), int(p["pitcher_id"]), int(a.date[:4]), mgr, pct)
            out.append(shadow_row(a.date, p["game_pk"], p["team_id"], p["pitcher_id"], p.get("name"), f, cuts,
                                  state.last_date))
    bad = [e for s in out for e in validate_shadow_row(s)]
    if bad:
        raise SystemExit("shadow rows failed validation: %s" % sorted(set(bad)))
    write_jsonl("%s/shadow_mlb04_%s.jsonl" % (a.out, a.date.replace("-", "")), out)
    print(json.dumps({"slate": a.date, "rows": len(out), "state_through": state.last_date}))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build"); b.add_argument("--src", required=True); b.add_argument("--out", required=True)
    b.add_argument("--managers", default=None); b.set_defaults(fn=cmd_build)
    s = sub.add_parser("slate"); s.add_argument("--state", required=True); s.add_argument("--cuts", required=True)
    s.add_argument("--probables", required=True); s.add_argument("--date", required=True)
    s.add_argument("--out", required=True); s.add_argument("--managers", default=None); s.set_defaults(fn=cmd_slate)
    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
