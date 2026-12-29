"""Shared same-day overlap cap, effective_n_bets, and place-time logging helpers.

Risk & Bankroll method (research/risk/cluster_overlap.py and RISK_REPORT.md):
tickets whose legs overlap by more than `thresh` (default 0.5) of the *smaller*
ticket's legs are one bet (union-find connected components). effective_n_bets
is the number of clusters.

The place-time overlap cap uses that same fraction (shared / min(|A|, |B|))
so a long ticket that swallows most of a shorter filled ticket is refused.
A fill that earns cell credit (all-in multiple >= 70% of the cell target,
i.e. not under_target) is allowed through. Threshold flag: OVERLAP_THRESH
(default 0.5). Explicit override: OVERLAP_CAP_OK=1.

pct_of_posted is the filled all-in multiple divided by the posted multiple
(logged on every fill, including waived-quote fills).

When the 40% quote floor is waived, RFQ posted multiples should sit in
[WAIVED_POSTED_LO, WAIVED_POSTED_HI] times the cell target (defaults 1.0 and
1.4) — close to the maker cap — not ~5x the target. Override: WAIVED_POSTED_OK=1.

max_tickets_per_game is logging only (Blaine: no per-game cap). For each game
on the candidate, count how many of (today's filled tickets + the candidate)
include that game; record the max and the game id.
"""
from __future__ import annotations

import glob
import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
ET = ZoneInfo("America/New_York")
ROOT = "/workspace/master-betting"
COMBOS_JSONL = os.path.join(ROOT, "data/real_kalshi_combos.jsonl")
RECEIPTS_DIR = os.path.join(ROOT, "data/real_bets")
CELL_CREDIT_FRAC = 0.70


def flags(env=None):
    env = os.environ if env is None else env
    return dict(
        overlap_thresh=float(env.get("OVERLAP_THRESH", "0.5")),
        overlap_cap_ok=env.get("OVERLAP_CAP_OK") == "1",
        waived_posted_lo=float(env.get("WAIVED_POSTED_LO", "1.0")),
        waived_posted_hi=float(env.get("WAIVED_POSTED_HI", "1.4")),
        waived_posted_ok=env.get("WAIVED_POSTED_OK") == "1",
    )


def is_quote_floor_waived(env=None):
    env = os.environ if env is None else env
    if env.get("QUOTE_FLOOR_WAIVED") == "1":
        return True
    try:
        return float(env.get("MINPCT", "0.40")) < 0.40 - 1e-9
    except (TypeError, ValueError):
        return False


def today_slate_dates(now=None):
    now = now or datetime.now(PT)
    if now.tzinfo is None:
        now = now.replace(tzinfo=PT)
    return {
        now.astimezone(ET).strftime("%Y-%m-%d"),
        now.astimezone(PT).strftime("%Y-%m-%d"),
    }


def _date_token(ymd):
    """2026-12-03 -> dec03 (receipt filename prefix)."""
    try:
        dt = datetime.strptime(ymd, "%Y-%m-%d")
    except ValueError:
        return ymd
    return dt.strftime("%b%d").lower()


def leg_key(leg):
    if isinstance(leg, (tuple, list)) and len(leg) >= 2:
        return (str(leg[0]), str(leg[1] or "yes").lower())
    t = (leg or {}).get("ticker") or (leg or {}).get("t") or (leg or {}).get("market_ticker")
    if not t:
        return None
    return (str(t), str((leg or {}).get("side") or "yes").lower())


def leg_set(legs):
    if isinstance(legs, (set, frozenset)):
        return set(legs)
    out = set()
    for leg in legs or []:
        k = leg_key(leg)
        if k:
            out.add(k)
    return out


def game_code(leg):
    """Bare game id already on the leg (WSHEDM, UTAPOR, CBB espn id)."""
    if isinstance(leg, dict):
        g = leg.get("game")
        if g not in (None, ""):
            return str(g)
        t = str(leg.get("ticker") or leg.get("t") or "")
        parts = t.split("-")
        if len(parts) >= 2:
            ev = parts[1]  # e.g. 26DEC03WSHEDM
            for prefix in ("26DEC03", "26DEC02", "26DEC01", "26DEC04"):
                if ev.startswith(prefix):
                    return ev[len(prefix):]
            return ev
    return None


def game_key(leg):
    """sport:code when sport is known, else the bare code. Avoids NBA/NHL abbr collisions."""
    code = game_code(leg)
    if not code:
        return None
    sp = ""
    if isinstance(leg, dict):
        sp = str(leg.get("sport") or leg.get("league") or "").lower()
        if not sp:
            t = str(leg.get("ticker") or leg.get("t") or "").upper()
            if t.startswith("KXNBA"):
                sp = "nba"
            elif t.startswith("KXNHL"):
                sp = "nhl"
            elif "NCAAM" in t or t.startswith("KXNCA"):
                sp = "cbb"
    return f"{sp}:{code}" if sp else code


def game_set(legs):
    if isinstance(legs, (set, frozenset)):
        return set(legs)
    out = set()
    for leg in legs or []:
        k = game_key(leg) if isinstance(leg, dict) else (leg if isinstance(leg, str) else None)
        if k:
            out.add(k)
    return out


def overlap_shared(a, b):
    return len(leg_set(a) & leg_set(b))


def overlap_frac_smaller(a, b):
    """Shared legs / size of the smaller ticket (Risk & Bankroll method)."""
    A, B = leg_set(a), leg_set(b)
    if not A or not B:
        return 0.0
    return len(A & B) / min(len(A), len(B))


def overlap_frac_candidate(candidate, other):
    C = leg_set(candidate)
    if not C:
        return 0.0
    return len(C & leg_set(other)) / len(C)


def earns_cell_credit(allin_mult, target_multiple, floor=CELL_CREDIT_FRAC):
    if allin_mult is None or not target_multiple:
        return False
    return float(allin_mult) >= floor * float(target_multiple)


def overlap_refusal(candidate_legs, filled_tickets, thresh=0.5, earns_cell_credit=False):
    """Place-time cap: refuse if shared/min(|cand|,|filled|) > thresh with any same-day fill.

    Exception: a fill that earns cell credit (not under_target) is allowed.
    Returns (ok, reason_or_None, detail).
    """
    cand = leg_set(candidate_legs)
    best = dict(shared=0, frac=0.0, other_tag=None, other_n=0, cand_n=len(cand))
    for t in filled_tickets or []:
        other = t["legs"] if isinstance(t, dict) and "legs" in t else t
        sh = len(cand & leg_set(other))
        n_other = len(leg_set(other))
        denom = min(len(cand), n_other) if cand and n_other else 0
        frac = (sh / denom) if denom else 0.0
        if frac > best["frac"] or (frac == best["frac"] and sh > best["shared"]):
            tag = t.get("tag") if isinstance(t, dict) else None
            best = dict(shared=sh, frac=frac, other_tag=tag, other_n=n_other, cand_n=len(cand))
    over = best["frac"] > float(thresh)
    if over and not earns_cell_credit:
        why = (
            "overlap %.0f/%d legs (%.0f%% of smaller) with filled %s > %.0f%% thresh"
            % (best["shared"], min(best["cand_n"], best["other_n"]) or 0,
               100 * best["frac"], best["other_tag"] or "?", 100 * float(thresh))
        )
        return False, why, best
    return True, None, best


def _union_find(ids):
    par = {i: i for i in ids}

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]
            x = par[x]
        return x

    def union(a, b):
        pa, pb = find(a), find(b)
        if pa != pb:
            par[pa] = pb

    return find, union


def clusters_by_overlap(tickets, thresh=0.5):
    """Risk method: connected components on overlap > thresh of the smaller ticket.

    `tickets` is a list of dicts with at least 'tag' and 'legs'. Returns a list
    of clusters (each a list of the input dicts).
    """
    items = list(tickets or [])
    ids = list(range(len(items)))
    if not ids:
        return []
    find, union = _union_find(ids)
    sets = [leg_set(t.get("legs") if isinstance(t, dict) else t) for t in items]
    for i in ids:
        for j in ids[i + 1:]:
            sh = len(sets[i] & sets[j])
            denom = min(len(sets[i]), len(sets[j]))
            if denom and sh / denom > float(thresh):
                union(i, j)
    groups = {}
    for i in ids:
        groups.setdefault(find(i), []).append(items[i])
    return list(groups.values())


def effective_n_bets(tickets, thresh=0.5):
    """Number of Risk & Bankroll overlap clusters (filled tickets plus the candidate)."""
    return len(clusters_by_overlap(tickets, thresh=thresh))


def max_tickets_per_game(candidate_legs, filled_tickets):
    """Logging only — do not enforce. Returns max count, game, and per-game map.

    For each game on the candidate, count how many of (filled + candidate)
    include that game.
    """
    cand_games = game_set(candidate_legs)
    # filled tickets may already carry a 'games' set, or we derive it
    filled_game_sets = []
    for t in filled_tickets or []:
        if isinstance(t, dict) and t.get("games"):
            filled_game_sets.append(set(t["games"]))
        elif isinstance(t, dict):
            filled_game_sets.append(game_set(t.get("legs") or t.get("game_legs")))
        else:
            filled_game_sets.append(game_set(t))
    counts = {}
    for g in cand_games:
        n = 1  # the candidate itself
        for gs in filled_game_sets:
            if g in gs:
                n += 1
        counts[g] = n
    if not counts:
        return dict(max_tickets_per_game=0, max_tickets_per_game_game=None, tickets_per_game={})
    # stable tie-break: highest count, then game id
    game = max(counts, key=lambda k: (counts[k], k))
    return dict(
        max_tickets_per_game=counts[game],
        max_tickets_per_game_game=game,
        tickets_per_game=counts,
    )


def tickets_on_game(tickets, code):
    """Tickets whose game set includes `code` (bare WSHEDM or sport:WSHEDM)."""
    needle = str(code).lower()
    out = []
    for t in tickets or []:
        games = t.get("games") if isinstance(t, dict) and t.get("games") else game_set(
            t.get("legs") if isinstance(t, dict) else t
        )
        hit = False
        for g in games:
            gl = str(g).lower()
            if gl == needle or gl.endswith(":" + needle) or gl.split(":")[-1] == needle:
                hit = True
                break
        if hit:
            out.append(t)
    return out


def pct_of_posted(allin_mult, posted_mult):
    """All-in multiple divided by posted multiple. None if posted is missing/zero."""
    try:
        p = float(posted_mult)
    except (TypeError, ValueError):
        return None
    if p <= 0 or allin_mult is None:
        return None
    return float(allin_mult) / p


def waived_posted_bounds(env=None, lo=None, hi=None):
    fl = flags(env)
    return (fl["waived_posted_lo"] if lo is None else float(lo),
            fl["waived_posted_hi"] if hi is None else float(hi))


def default_posted_mult(target, waived, env=None):
    """Builder default: 1.6x target normally; 1.4x (top of the maker-cap band) when waived."""
    if not waived:
        return float(target) * 1.6
    _, hi = waived_posted_bounds(env)
    return float(target) * hi


def waived_posted_check(posted_mult, target, lowered, env=None, lo=None, hi=None):
    """When the 40% floor is waived, refuse a posted multiple above hi * target.

    A post below lo is not refused here (pool exhaustion already has MINPOSTED_FRAC).
    """
    if not lowered or not target or posted_mult is None:
        return True, None
    _, hi_b = waived_posted_bounds(env, lo=lo, hi=hi)
    cap = hi_b * float(target)
    if float(posted_mult) > cap + 1e-9:
        return False, (
            "posted %.1fx > %.2fx cell target %s (%.1fx cap) while 40%% quote floor is waived"
            % (float(posted_mult), hi_b, target, cap)
        )
    return True, None


def _ticket_from_row(d, default_tag=None):
    legs = d.get("legs") or []
    ls = leg_set(legs)
    if not ls:
        return None
    tag = d.get("tag") or d.get("ticket_id") or default_tag
    return dict(
        tag=tag,
        order_id=d.get("order_id"),
        legs=ls,
        games=game_set(legs),
        stake_allin=float(d.get("stake_allin") or d.get("cost") or 0),
        under_target=d.get("under_target"),
        target_multiple=d.get("target_multiple"),
        filled_allin_mult=d.get("filled_allin_mult") or d.get("payout_multiple_allin"),
        posted_mult=d.get("posted_mult"),
        ts_pt=d.get("ts_pt") or d.get("ts_rfq") or "",
        cal_joint=float(d.get("cal_joint_p") or d.get("cal_joint") or 0),
        payout=float(d.get("payout_if_win") or d.get("contracts") or 0),
        slate_date=d.get("slate_date"),
        paper=bool(d.get("paper")),
        placed=bool(d.get("placed") or d.get("order_id") or d.get("fills")),
    )


def _add(store, rec):
    if not rec or rec.get("paper") or not rec.get("placed") or not rec.get("legs"):
        return
    key = rec.get("order_id") or rec.get("tag")
    if not key:
        return
    prev = store.get(key)
    if prev is None:
        store[key] = rec
        if rec.get("tag") and rec.get("order_id"):
            store.setdefault("tag:" + rec["tag"], rec)
        return
    # prefer the record with more legs / a timestamp
    if len(rec["legs"]) > len(prev["legs"]) or (rec.get("ts_pt") and not prev.get("ts_pt")):
        store[key] = rec
        if rec.get("tag"):
            store["tag:" + rec["tag"]] = rec


def load_filled_same_day(
    slate_date=None,
    placed_dir=None,
    jsonl_path=COMBOS_JSONL,
    receipts_dir=RECEIPTS_DIR,
    exclude_tag=None,
    exclude_order_id=None,
    sources=("jsonl", "placed", "receipts"),
):
    """Load placed, non-paper tickets for the ET/PT slate date (or an explicit date).

    Reads only known files: the combos jsonl, placed_*.json in one directory, and
    *_receipt.json in data/real_bets (no recursive walk of data/).
    """
    if slate_date:
        dates = {slate_date} | today_slate_dates()
        # if the caller passed a specific historical date that is not today, keep it primary
        # but still accept exact-match rows; today is included so a live place near midnight
        # ET/PT cannot drop a just-filled ticket.
        if slate_date not in today_slate_dates():
            dates = {slate_date}
    else:
        dates = today_slate_dates()
    tokens = {_date_token(d) for d in dates}
    store = {}

    if "jsonl" in sources and jsonl_path and os.path.isfile(jsonl_path):
        with open(jsonl_path) as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except Exception:
                    continue
                if d.get("slate_date") not in dates:
                    continue
                if not d.get("placed") or not d.get("fills"):
                    continue
                _add(store, _ticket_from_row(d))

    if "placed" in sources and placed_dir:
        for fp in glob.glob(os.path.join(placed_dir, "placed_*.json")):
            try:
                d = json.load(open(fp))
            except Exception:
                continue
            sd = d.get("slate_date")
            if sd and sd not in dates:
                continue
            if not (d.get("placed") or d.get("order_id") or d.get("fills")):
                continue
            tag = d.get("tag") or os.path.basename(fp)[len("placed_"):-len(".json")]
            _add(store, _ticket_from_row(d, default_tag=tag))

    if "receipts" in sources and receipts_dir and os.path.isdir(receipts_dir):
        for fp in glob.glob(os.path.join(receipts_dir, "*_receipt.json")):
            base = os.path.basename(fp).lower()
            try:
                d = json.load(open(fp))
            except Exception:
                continue
            sd = d.get("slate_date")
            if sd and sd not in dates:
                continue
            if not sd and not any(tok in base for tok in tokens) and not any(dte in base for dte in dates):
                continue
            if not (d.get("placed") or d.get("order_id") or d.get("fills")):
                continue
            _add(store, _ticket_from_row(d))

    out, seen = [], set()
    for rec in store.values():
        ident = rec.get("order_id") or rec.get("tag")
        if ident in seen:
            continue
        if exclude_tag and rec.get("tag") == exclude_tag:
            continue
        if exclude_order_id and rec.get("order_id") == exclude_order_id:
            continue
        seen.add(ident)
        out.append(rec)
    out.sort(key=lambda t: (t.get("ts_pt") or "", t.get("tag") or ""))
    return out
