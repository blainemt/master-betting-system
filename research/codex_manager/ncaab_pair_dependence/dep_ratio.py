"""Lookup table and helpers for NCAAB same-game pair dependence.

Descriptive audit only — not a model look. The measured joint/product ratios
for TOTAL-YES + favorite SPREAD-NO (and ML YES + TOTAL YES) live in
ratios.json, built by measure.py from the 19e3862f8 retrospective closes.

Decision rule (Blindspots pass 79): if a used bucket's bootstrap upper 95% CI
is below 0.98, multiply that same-game pair's contribution to model/cal/policy
joints by the ratio (or ban the pair type). Ask/joint market price is not
changed. Under the current table, no primary bucket meets that bar, so
`ratio_to_apply` returns 1.0.
"""
from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_TABLE = HERE / "ratios.json"
OFFSETS = (5, 10, 15, 20)
APPLY_UPPER = 0.98
DEFAULT_COHORT = "regular"

# Mascot / filler tokens that should not break ties between school names.
_DROP = {
    "university", "univ", "the", "of", "mens", "men", "basketball", "college",
    "team", "tigers", "lions", "chargers", "huskies", "fighting", "illini",
    "crimson", "blue", "devils", "seahawks", "panthers", "warriors", "saints",
    "mountaineers", "purple", "eagles", "bobcats", "gaels", "pioneers", "red",
    "foxes", "bearkats", "owls", "braves", "mean", "green", "rainbow",
    "wildcats", "pirates", "rattlers", "spartans", "bluedevils",
}


def _norm_name(s: str) -> str:
    s = (s or "").lower()
    s = s.replace("st.", "st").replace("state", "st").replace("&", " and ")
    s = s.replace("'", "").replace(".", "")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def _tokens(s: str, drop_mascots: bool = True) -> set[str]:
    toks = set(_norm_name(s).split())
    if drop_mascots:
        toks = {t for t in toks if t not in _DROP and len(t) > 1}
    return toks


def nearest_offset(x: float, grid=OFFSETS) -> int:
    """Snap a signed offset magnitude to the nearest of {5,10,15,20}; ties go to the smaller grid value."""
    return min(grid, key=lambda g: (abs(g - float(x)), g))


def team_is_side(label: str, home: str, away: str) -> str | None:
    """Map a Kalshi yes-sub / 'X wins by' label to 'home' or 'away'."""
    lab = _norm_name(label)
    if not lab:
        return None
    hn, an = _norm_name(home), _norm_name(away)
    lt = _tokens(label)
    ht, at = _tokens(home), _tokens(away)
    uniq_h, uniq_a = ht - at, at - ht
    scores = {"home": 0.0, "away": 0.0}
    for side, name, toks, uniq in (
        ("home", hn, ht, uniq_h),
        ("away", an, at, uniq_a),
    ):
        if lab == name or (lab and (lab in name or name in lab)):
            scores[side] += 5
        if lt and uniq:
            scores[side] += 3 * len(lt & uniq)
        if lt and toks:
            scores[side] += len(lt & toks)
        first = lab.split()[0] if lab else ""
        if first and first in name.split() and first not in _DROP:
            scores[side] += 0.25
    if scores["home"] == scores["away"] == 0:
        return None
    if scores["home"] > scores["away"]:
        return "home"
    if scores["away"] > scores["home"]:
        return "away"
    return None


@lru_cache(maxsize=4)
def load_table(path: str | None = None) -> dict:
    p = Path(path) if path else DEFAULT_TABLE
    return json.loads(p.read_text())


def _cells(pair_type: str, cohort: str, table: dict, exact: bool = False) -> list[dict]:
    block = table["cells"][cohort]
    if exact:
        if pair_type == "total_yes_spread_no_fav":
            return block.get("total_yes_spread_no_fav_exact_today") or []
        if pair_type == "total_yes_spread_no_dog":
            return block.get("total_yes_spread_no_dog_exact_today") or []
        # exact ML rows were stored in the same exact_today list as fav spread
        return [c for c in (block.get("total_yes_spread_no_fav_exact_today") or []) if c.get("mode") == pair_type]
    if pair_type == "total_yes_spread_no_fav":
        return block["total_yes_spread_no_fav"]
    if pair_type in ("ml_yes_fav_total_yes", "ml_yes_dog_total_yes"):
        return block[pair_type]
    raise KeyError(pair_type)


def _match_cell(cells: list[dict], d_total, d_spread=None) -> dict | None:
    for c in cells:
        if abs(float(c["d_total"]) - float(d_total)) > 1e-9:
            continue
        cs = c.get("d_spread")
        if d_spread is None and cs is None:
            return c
        if d_spread is not None and cs is not None and abs(float(cs) - float(d_spread)) < 1e-9:
            return c
    return None


def lookup(pair_type: str, d_total: float, d_spread=None, cohort: str = DEFAULT_COHORT,
           table: dict | None = None, snap: bool = True) -> dict | None:
    """Return the measured cell for a pair type and offsets.

    For the 4x4 / 4-offset grids, offsets snap to {5,10,15,20} when snap=True.
    Exact today-offset rows are tried first when snap=False, or as a first
    pass when an exact match exists.
    """
    table = table or load_table()
    # Prefer an exact stored row when the offsets match one.
    exact = _match_cell(_cells(pair_type, cohort, table, exact=True), d_total, d_spread)
    if exact is not None:
        return dict(exact, source="exact")
    if pair_type.startswith("ml_"):
        key_t = nearest_offset(d_total) if snap else d_total
        cell = _match_cell(_cells(pair_type, cohort, table, exact=False), key_t, None)
    elif pair_type == "total_yes_spread_no_fav":
        if d_spread is None:
            return None
        key_t = nearest_offset(d_total) if snap else d_total
        key_s = nearest_offset(d_spread) if snap else d_spread
        cell = _match_cell(_cells(pair_type, cohort, table, exact=False), key_t, key_s)
    elif pair_type == "total_yes_spread_no_dog":
        return None  # only exact today rows are stored
    else:
        raise KeyError(pair_type)
    return None if cell is None else dict(cell, source="grid")


def ratio_to_apply(pair_type: str, d_total: float, d_spread=None, cohort: str = DEFAULT_COHORT,
                   table: dict | None = None) -> tuple[float, dict | None]:
    """Return the multiplier to apply under the 0.98-upper-CI rule, and the cell."""
    cell = lookup(pair_type, d_total, d_spread, cohort=cohort, table=table, snap=True)
    if not cell or cell.get("ratio") is None or not math.isfinite(cell["ratio"]):
        return 1.0, cell
    if cell.get("upper_ci_lt_0_98") or (cell.get("ci_hi") is not None and cell["ci_hi"] < APPLY_UPPER):
        return float(cell["ratio"]), cell
    return 1.0, cell


def classify_spread_no(home: str, away: str, book_home_spread: float,
                       spread_team: str, spread_line: float, total_line: float,
                       book_total: float) -> dict:
    """Classify a TOTAL-YES + SPREAD-NO pair against a book close / pregame line."""
    fav_is_home = float(book_home_spread) < 0
    S0 = abs(float(book_home_spread))
    T0 = float(book_total)
    side = team_is_side(spread_team, home, away)
    fav_side = "home" if fav_is_home else "away"
    dog_side = "away" if fav_is_home else "home"
    if side == fav_side:
        role = "favorite"
    elif side == dog_side:
        role = "dog"
    else:
        role = "unmatched"
    d_total = T0 - float(total_line)
    d_spread = (float(spread_line) - S0) if role == "favorite" else None
    return dict(
        role=role, team_side=side, fav_is_home=fav_is_home, S0=S0, T0=T0,
        d_total=d_total, d_spread=d_spread,
        nearest_d_total=nearest_offset(d_total),
        nearest_d_spread=nearest_offset(d_spread) if d_spread is not None else None,
    )


def _mkt(leg: dict) -> str:
    m = str(leg.get("market") or "")
    t = str(leg.get("ticker") or leg.get("t") or "")
    if "TOTAL" in m or "TOTAL" in t:
        return "TOTAL"
    if "SPREAD" in m or "SPREAD" in t:
        return "SPREAD"
    if "ML" in m or "GAME" in m or m.endswith("ML"):
        return "ML"
    mk = str(leg.get("mkt") or "")
    if mk in ("TOTAL", "SPREAD", "ML"):
        return mk
    return "OTHER"


def _side(leg: dict) -> str:
    return str(leg.get("side") or leg.get("bet_side") or "").lower()


def _spread_team(leg: dict) -> str:
    text = str(leg.get("leg") or leg.get("yes_sub") or "")
    m = re.search(r"\((.+?) wins by", text)
    if m:
        return m.group(1).strip()
    m = re.search(r"^(.+?) wins by", text)
    if m:
        return m.group(1).strip()
    if " wins by" in text:
        return text.split(" wins by")[0].strip()
    return str(leg.get("yes_sub") or "")


def _ml_team(leg: dict) -> str:
    text = str(leg.get("leg") or "")
    m = re.search(r"\((.+?)\)\s*$", text)
    if m:
        return m.group(1).strip()
    return str(leg.get("yes_sub") or "")


def _line(leg: dict):
    for k in ("line", "X"):
        v = leg.get(k)
        if v is None or v == "":
            continue
        try:
            return float(v)
        except (TypeError, ValueError):
            continue
    return None


def _book_fields(leg: dict) -> tuple[float | None, float | None, str, str]:
    hs = leg.get("book_home_spread")
    tot = leg.get("book_total")
    home = leg.get("book_home") or ""
    away = leg.get("book_away") or ""
    if hs is None:
        hs = leg.get("home_spread")
    if tot is None:
        tot = leg.get("close_total") or leg.get("main_total")
    # teams field is "Away@Home"
    teams = str(leg.get("teams") or leg.get("team") or "")
    if "@" in teams and (not home or not away):
        away, home = teams.split("@", 1)
    try:
        hs = float(hs) if hs is not None else None
    except (TypeError, ValueError):
        hs = None
    try:
        tot = float(tot) if tot is not None else None
    except (TypeError, ValueError):
        tot = None
    return hs, tot, home, away


def same_game_cbb_pairs(legs: list[dict]) -> list[dict]:
    """Find same-game NCAAB TOTAL-YES + SPREAD-NO and ML-YES + TOTAL-YES pairs."""
    by = defaultdict(list)
    for i, leg in enumerate(legs):
        sport = str(leg.get("sport") or leg.get("lg") or "").lower()
        if sport not in ("cbb", "ncaab", ""):
            # cbbpool rows have no sport field; treat missing as cbb when market is NCAAB
            m = str(leg.get("market") or leg.get("mkt") or leg.get("t") or "")
            if "NCAAB" not in m and "NCAAMB" not in m and not m in ("SPREAD", "TOTAL", "ML"):
                continue
        by[str(leg.get("game"))].append((i, leg))
    out = []
    for gid, items in by.items():
        totals_yes = [(i, l) for i, l in items if _mkt(l) == "TOTAL" and _side(l) == "yes"]
        spreads_no = [(i, l) for i, l in items if _mkt(l) == "SPREAD" and _side(l) == "no"]
        mls_yes = [(i, l) for i, l in items if _mkt(l) == "ML" and _side(l) == "yes"]
        for _, tot in totals_yes:
            for _, sp in spreads_no:
                hs, bt, home, away = _book_fields(sp if sp.get("book_home_spread") is not None else tot)
                T_leg, S_leg = _line(tot), _line(sp)
                rec = dict(game=gid, pair_type="total_yes_spread_no", T_leg=T_leg, S_leg=S_leg,
                           spread_team=_spread_team(sp), role="unknown")
                if hs is not None and bt is not None and T_leg is not None and S_leg is not None:
                    rec.update(classify_spread_no(home, away, hs, rec["spread_team"], S_leg, T_leg, bt))
                    rec["pair_type"] = (
                        "total_yes_spread_no_fav" if rec["role"] == "favorite"
                        else "total_yes_spread_no_dog" if rec["role"] == "dog"
                        else "total_yes_spread_no"
                    )
                out.append(rec)
        for _, ml in mls_yes:
            for _, tot in totals_yes:
                hs, bt, home, away = _book_fields(ml if ml.get("book_home_spread") is not None else tot)
                T_leg = _line(tot)
                team = _ml_team(ml)
                rec = dict(game=gid, pair_type="ml_yes_total_yes", T_leg=T_leg, S_leg=None,
                           spread_team=team, role="unknown")
                if hs is not None and bt is not None and T_leg is not None:
                    side = team_is_side(team, home, away)
                    fav_side = "home" if float(hs) < 0 else "away"
                    rec["role"] = "favorite" if side == fav_side else "dog" if side else "unmatched"
                    rec["d_total"] = float(bt) - float(T_leg)
                    rec["d_spread"] = None
                    rec["pair_type"] = (
                        "ml_yes_fav_total_yes" if rec["role"] == "favorite"
                        else "ml_yes_dog_total_yes" if rec["role"] == "dog"
                        else "ml_yes_total_yes"
                    )
                    rec["T0"] = float(bt)
                    rec["S0"] = abs(float(hs))
                out.append(rec)
    return out


def joint_multiplier(legs: list[dict], cohort: str = DEFAULT_COHORT, table: dict | None = None) -> dict:
    """Product of apply-rule ratios over same-game CBB pairs in a ticket."""
    table = table or load_table()
    pairs = same_game_cbb_pairs(legs)
    mult = 1.0
    applied = []
    for p in pairs:
        ptype = p.get("pair_type")
        if ptype not in ("total_yes_spread_no_fav", "ml_yes_fav_total_yes", "ml_yes_dog_total_yes"):
            # Dog SPREAD-NO is measured but, like the others, only applied when the rule trips.
            if ptype == "total_yes_spread_no_dog" and p.get("d_total") is not None and p.get("S_leg") is not None:
                r, cell = ratio_to_apply("total_yes_spread_no_dog", p["d_total"], p["S_leg"], cohort, table)
            else:
                continue
        else:
            r, cell = ratio_to_apply(ptype, p.get("d_total") if p.get("d_total") is not None else p.get("nearest_d_total"),
                                     p.get("d_spread") if p.get("d_spread") is not None else p.get("nearest_d_spread"),
                                     cohort, table)
        p = dict(p, applied_ratio=r, cell=cell)
        if r != 1.0:
            applied.append(p)
        mult *= r
        # keep every classified pair for logging
        p["_logged"] = True
    return dict(
        multiplier=mult,
        n_pairs=len(pairs),
        n_applied=len(applied),
        pairs=pairs,
        applied=applied,
    )


def adjust_joints(model_joint: float, cal_joint: float, adj_model_joint: float,
                  legs: list[dict], cohort: str = DEFAULT_COHORT, table: dict | None = None) -> dict:
    """Return joints after the apply-rule multiplier. Ask joint is not passed in and is unchanged."""
    info = joint_multiplier(legs, cohort=cohort, table=table)
    m = info["multiplier"]
    return dict(
        model_joint=model_joint * m,
        cal_joint=cal_joint * m,
        adj_model_joint=adj_model_joint * m,
        bias_joint=cal_joint * m,
        pair_dependence_multiplier=m,
        pair_dependence=info,
    )
