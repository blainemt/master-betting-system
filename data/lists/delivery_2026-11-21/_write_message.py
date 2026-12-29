#!/usr/bin/env python3
"""Build Nov 21 2026 daily top-bets delivery markdown and MESSAGE.md."""
from __future__ import annotations

import json
import shutil
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
DATE = "2026-11-21"
SRC = Path("data/lists/diagnostic")
DEST = Path("data/lists/delivery_2026-11-21")
DEST.mkdir(parents=True, exist_ok=True)

TEAM = {
    "Portland Trail Blazers": "POR",
    "New York Knicks": "NY",
    "LA Clippers": "LAC",
    "Los Angeles Clippers": "LAC",
    "Dallas Mavericks": "DAL",
    "Memphis Grizzlies": "MEM",
    "Minnesota Timberwolves": "MIN",
    "New Orleans Pelicans": "NO",
    "San Antonio Spurs": "SA",
    "Boston Celtics": "BOS",
    "Sacramento Kings": "SAC",
    "Milwaukee Bucks": "MIL",
    "Philadelphia 76ers": "PHI",
    "Anaheim Ducks": "ANA",
    "Utah Mammoth": "UTA",
    "Seattle Kraken": "SEA",
    "San Jose Sharks": "SJ",
    "Washington Capitals": "WSH",
    "Boston Bruins": "BOS",
    "Los Angeles Kings": "LAK",
    "Ottawa Senators": "OTT",
    "Pittsburgh Penguins": "PIT",
    "Nashville Predators": "NSH",
    "Minnesota Wild": "MIN",
    "Vancouver Canucks": "VAN",
    "Philadelphia Flyers": "PHI",
    "Montreal Canadiens": "MTL",
    "Buffalo Sabres": "BUF",
    "Florida Panthers": "FLA",
    "Columbus Blue Jackets": "CBJ",
    "Toronto Maple Leafs": "TOR",
    "New York Islanders": "NYI",
    "Detroit Red Wings": "DET",
    "New Jersey Devils": "NJ",
    "St. Louis Blues": "STL",
    "Vegas Golden Knights": "VGK",
    "Winnipeg Jets": "WPG",
    "Chicago Blackhawks": "CHI",
    "Calgary Flames": "CGY",
    "Edmonton Oilers": "EDM",
    "Carolina Hurricanes": "CAR",
}


def load(stem: str) -> dict:
    return json.loads((SRC / f"{stem}_{DATE}.json").read_text())


def fmt_pct(p) -> str:
    if p is None:
        return "—"
    return f"{round(float(p) * 100, 1):.1f}%"


def abbr_game(r: dict) -> str:
    game = r.get("game") or ""
    if " @ " in game:
        a, h = game.split(" @ ", 1)
        g = f"{TEAM.get(a.strip(), a.strip())} @ {TEAM.get(h.strip(), h.strip())}"
    else:
        g = game
    t = (r.get("start_pt") or "").replace(" PT", "").strip()
    return f"{g} · {t}" if t else g


def inj_tag(r: dict) -> str:
    st = str(r.get("injury_status") or "").strip()
    mapping = {
        "Day-To-Day": "DTD",
        "Day To Day": "DTD",
        "Questionable": "Q",
        "Out": "OUT",
        "OUT": "OUT",
        "Doubtful": "D",
        "Probable": "P",
    }
    return mapping.get(st, "")


def player_cell(r: dict) -> str:
    name = r.get("player") or r.get("who") or r.get("team") or ""
    tag = inj_tag(r)
    return f"{name} ({tag})" if tag else name


def market_line_prop(r: dict) -> str:
    label = r.get("market_label") or r.get("market") or ""
    if str(label).startswith("PROP:"):
        label = label.replace("PROP:player_", "").replace("_", " ").title()
        mapping = {
            "Threes": "Threes",
            "Points": "Points",
            "Rebounds": "Rebounds",
            "Assists": "Assists",
            "Points Rebounds Assists": "Pts+Reb+Ast",
            "Shots On Goal": "SOG",
            "Points Assists": "Pts+Ast",
            "Points Rebounds": "Pts+Reb",
            "Rebounds Assists": "Reb+Ast",
            "Blocks": "Blocks",
            "Steals": "Steals",
            "Goals": "Goals",
            "Saves": "Saves",
        }
        parts = label.split()
        # already title-cased
        label = mapping.get(label, label)
    side = (r.get("side_text") or "").strip()
    if side:
        # "Under 6.5" + market
        sel, _, rest = side.partition(" ")
        if sel.lower() in {"over", "under"} and rest:
            return f"{label} {sel.title()} {rest}".strip()
        return f"{label} {side}".strip()
    sel = (r.get("selection") or "").title()
    line = r.get("line")
    if sel and line is not None:
        return f"{label} {sel} {line}".strip()
    return label


def market_line_alt(r: dict) -> str:
    strike = r.get("strike")
    if strike:
        return f"{strike} (YES)"
    return market_line_prop(r) + " (YES)"


def venue_price(r: dict, kind: str) -> str:
    venue = r.get("venue") or ""
    if kind in {"props50"} or venue == "Dabble":
        mult = r.get("dabble_multiplier")
        if mult is not None:
            try:
                m = float(mult)
                ms = f"{m:.1f}x" if abs(m * 10 - round(m * 10)) < 1e-6 else f"{m:g}x"
            except (TypeError, ValueError):
                ms = str(mult)
            return f"Dabble pick'em · {ms}"
        return "Dabble pick'em"
    price = r.get("price_text") or ""
    if venue.lower() == "kalshi" or "¢" in str(price):
        return f"Kalshi {price}".replace("Kalshi Kalshi", "Kalshi")
    return f"{venue} {price}".strip()


def check_mark(r: dict) -> str:
    if r.get("check"):
        return " ⚠ check"
    flags = r.get("flags") or []
    if any(isinstance(f, str) and "check" in f.lower() and "gap" in f.lower() for f in flags):
        return " ⚠ check"
    return ""


def table(rows: list[dict], kind: str, limit: int | None = None) -> str:
    use = rows if limit is None else rows[:limit]
    lines = [
        "| # | Game / time PT | Player | Market / line | Venue / price | Model % |",
        "|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(use, 1):
        market = market_line_alt(r) if kind == "alt50" or (r.get("venue") == "Kalshi" and r.get("strike")) else market_line_prop(r)
        if kind == "alt50":
            market = market_line_alt(r)
        elif r.get("venue") == "Kalshi" and (r.get("strike") or r.get("selection") == "over"):
            # All 100 Kalshi YES alts: prefer strike if present, else "X+ Market (YES)"
            if r.get("strike"):
                market = market_line_alt(r)
            else:
                label = r.get("market_label") or "Prop"
                try:
                    n = int(float(r.get("line") or 0) + 0.5)  # 5.5 over -> 6+
                    market = f"{label} {n}+ (YES)" if r.get("selection") == "over" else market_line_prop(r)
                except (TypeError, ValueError):
                    market = market_line_prop(r)
        model = fmt_pct(r.get("hit_prob") if r.get("hit_prob") is not None else r.get("model_prob"))
        lines.append(
            f"| {i} | {abbr_game(r)} | {player_cell(r)} | {market} | {venue_price(r, kind)} | {model}{check_mark(r)} |"
        )
    return "\n".join(lines)


def injury_notes(rows: list[dict], top_n: int = 15) -> str:
    bits = []
    seen = set()
    for r in rows[:top_n]:
        tag = inj_tag(r)
        if not tag:
            continue
        name = r.get("player") or r.get("who") or ""
        key = (name, tag)
        if key in seen:
            continue
        seen.add(key)
        ranks = [i for i, x in enumerate(rows[:top_n], 1) if (x.get("player") or x.get("who")) == name and inj_tag(x) == tag]
        rank_s = " and ".join(f"#{n}" for n in ranks)
        label = {
            "Q": "Questionable",
            "DTD": "Day-To-Day",
            "OUT": "Out",
            "D": "Doubtful",
            "P": "Probable",
        }.get(tag, tag)
        bits.append(f"{name} is {label} ({rank_s})")
    if not bits:
        return ""
    if len(bits) == 1:
        return bits[0] + "."
    return "; ".join(bits[:-1]) + "; " + bits[-1] + "."


def game_times(rows: list[dict]) -> list[str]:
    # preserve start order
    seen = {}
    for r in rows:
        game = r.get("game") or ""
        if " @ " not in game:
            continue
        a, h = game.split(" @ ", 1)
        g = f"{TEAM.get(a.strip(), a.strip())}@{TEAM.get(h.strip(), h.strip())}"
        t = (r.get("start_pt") or "").replace(" PT", "").strip()
        start = r.get("start_utc") or ""
        if g not in seen:
            seen[g] = (start, t, f"{g.replace('@', ' @ ')}" + (f" {t}" if t else ""))
    items = sorted(seen.values(), key=lambda x: (x[0], x[1]))
    # group by time
    by_time: dict[str, list[str]] = {}
    order = []
    for _, t, label in items:
        # label is "AAA @ BBB T"
        pair = label.rsplit(" ", 1)
        if t and label.endswith(t):
            name = label[: -len(t)].strip()
        else:
            name = label
        if t not in by_time:
            by_time[t] = []
            order.append(t)
        by_time[t].append(name)
    parts = []
    for t in order:
        names = by_time[t]
        if len(names) == 1:
            parts.append(f"{names[0]} {t} PT" if t else names[0])
        elif len(names) == 2:
            parts.append(f"{names[0]} and {names[1]} {t} PT")
        else:
            parts.append(", ".join(names[:-1]) + f", and {names[-1]} {t} PT")
    return parts, items


def fmt_pt(iso: str | None) -> str:
    if not iso:
        return "unknown"
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(PT).strftime("%-I:%M %p PT").replace("AM", "AM").replace("PM", "PM")


def multiplier_summary(rows: list[dict]) -> str:
    c = Counter()
    for r in rows:
        m = r.get("dabble_multiplier")
        if m is None:
            continue
        try:
            c[f"{float(m):.1f}x"] += 1
        except (TypeError, ValueError):
            c[str(m)] += 1
    if not c:
        return "no multipliers recorded"
    order = ["1.1x", "1.0x", "0.9x", "0.7x", "0.6x", "0.5x"]
    bits = [f"{c[k]} at {k}" for k in order if c[k]]
    extras = [f"{n} at {k}" for k, n in c.items() if k not in order]
    return ", ".join(bits + extras)


def kalshi_vs_model(rows: list[dict]) -> tuple[int, int, list[dict]]:
    """Return (n_ask_ge_model, n_priced, exceptions where ask < model)."""
    ge = 0
    n = 0
    exceptions = []
    for r in rows:
        ask = r.get("yes_ask")
        if ask is None:
            # maybe 0-1 price
            vp = r.get("venue_price")
            if isinstance(vp, (int, float)) and 0 < vp <= 1:
                ask = vp * 100
            elif isinstance(vp, (int, float)) and vp > 1:
                ask = vp
        if ask is None:
            pt = r.get("price_text") or ""
            if "¢" in str(pt):
                try:
                    ask = float(str(pt).replace("¢", "").strip())
                except ValueError:
                    ask = None
        hp = r.get("hit_prob")
        if ask is None or hp is None:
            continue
        n += 1
        implied = float(ask) / 100.0 if float(ask) > 1 else float(ask)
        if implied + 1e-9 >= float(hp):
            ge += 1
        else:
            exceptions.append(r)
    return ge, n, exceptions


# Load lists
props_nba = load("props50_nba")
all_nba = load("all100_nba")
alt_nba = load("alt50_nba")
props_nhl = load("props50_nhl")
all_nhl = load("all100_nhl")
alt_nhl = load("alt50_nhl")
alt_all = load("alt50_all")

lists = {
    "props50_nba": props_nba,
    "all100_nba": all_nba,
    "alt50_nba": alt_nba,
    "props50_nhl": props_nhl,
    "all100_nhl": all_nhl,
    "alt50_nhl": alt_nhl,
    "alt50_all": alt_all,
}

# Write polished full + short markdown
for key, data in lists.items():
    kind = key.split("_")[0]
    rows = data.get("rows") or []
    sport = (data.get("sport") or key.split("_")[-1]).upper()
    titles = {
        "props50": f"{sport} Props 50 (Dabble player props)",
        "all100": f"{sport} All 100 (props + game markets / Kalshi YES alts)",
        "alt50": f"{sport} Alt 50 (Kalshi YES alt lines)",
    }
    title = titles[kind]
    header = [
        f"# {title} — {DATE}",
        "",
        "**UNCERTIFIED diagnostic list — paper only, not proven edge, not a certified selected-policy list.** Ordered by Model % (most to least likely). Generated " + fmt_pt(data.get("generated_at")) + ".",
        "",
    ]
    if kind == "alt50" and data.get("verification"):
        header.append(f"Verification: {json.dumps(data['verification'])}")
        header.append("")
    if not rows:
        body = (data.get("empty_reason") or "No eligible rows.") + "\n"
    else:
        body = table(rows, kind) + "\n"
    full = "\n".join(header) + body
    (DEST / f"{key}_{DATE}.full.md").write_text(full)
    # short = header + top 15 (or all if shorter)
    short_body = table(rows, kind, 15) + "\n" if rows else body
    (DEST / f"{key}_{DATE}.md").write_text("\n".join(header) + short_body)
    shutil.copyfile(SRC / f"{key}_{DATE}.md", DEST / f"{key}_{DATE}.source.md")

# Stats
now = datetime.now(PT)


def row_stats(data):
    rows = data.get("rows") or []
    games = sorted({abbr_game(r).split(" · ")[0] for r in rows})
    checks = sum(1 for r in rows if r.get("check"))
    inj = [(r.get("player"), r.get("injury_status"), r.get("rank")) for r in rows if inj_tag(r)]
    proj = sorted({r.get("projection_generated") for r in rows if r.get("projection_generated")})
    inj_at = sorted({r.get("injury_fetched_at") for r in rows if r.get("injury_fetched_at")})
    line_at = sorted({r.get("line_as_of") or r.get("frozen_at") or r.get("shown_at") for r in rows if (r.get("line_as_of") or r.get("frozen_at") or r.get("shown_at"))})
    return {
        "n": len(rows),
        "games": games,
        "checks": checks,
        "inj": inj,
        "proj": proj,
        "inj_at": inj_at,
        "line_at": line_at,
        "excluded": data.get("excluded") or {},
        "considered": data.get("considered"),
        "readiness": data.get("readiness") or {},
        "registry_rejected": data.get("registry_rejected"),
        "verification": data.get("verification"),
    }


stats = {k: row_stats(v) for k, v in lists.items()}

# Unique games with times from combined rows
nba_rows = (props_nba.get("rows") or []) + (all_nba.get("rows") or []) + (alt_nba.get("rows") or [])
nhl_rows = (props_nhl.get("rows") or []) + (all_nhl.get("rows") or [])
nba_times, nba_items = game_times(nba_rows)
nhl_times, nhl_items = game_times(nhl_rows)

# multiplier counts
props_nba_mult = multiplier_summary(props_nba.get("rows") or [])
props_nhl_mult = multiplier_summary(props_nhl.get("rows") or [])

# alt vs model
alt_rows = alt_nba.get("rows") or alt_all.get("rows") or []
ge, n_priced, ex = kalshi_vs_model(alt_rows)

# All 100 kalshi vs model too
all_ge, all_n, all_ex = kalshi_vs_model(all_nba.get("rows") or [])

# registry rejected
def dump_rejected(data, name):
    rr = data.get("registry_rejected")
    return {name: rr}

# projection window
proj_nba = [fmt_pt(x) for x in stats["props50_nba"]["proj"][:3]]
proj_nhl = [fmt_pt(x) for x in stats["props50_nhl"]["proj"][:3]]
inj_nba = [fmt_pt(x) for x in stats["props50_nba"]["inj_at"][:2]]
dabble_nba = [fmt_pt(x) for x in stats["props50_nba"]["line_at"][-2:]]
dabble_nhl = [fmt_pt(x) for x in stats["props50_nhl"]["line_at"][-2:]]
kalshi_times = [fmt_pt(x) for x in (stats["all100_nba"]["line_at"][-2:] + stats["alt50_nba"]["line_at"][-2:])]

# exception text
def ex_line(r):
    ask = r.get("yes_ask") or ((r.get("venue_price") or 0) * 100 if (r.get("venue_price") or 0) <= 1 else r.get("venue_price"))
    return f"{r.get('player')} {r.get('strike') or market_line_prop(r)} at {ask:g}¢ vs Model {fmt_pct(r.get('hit_prob'))}"

ex_txt = "; ".join(ex_line(r) for r in ex[:5]) if ex else "none"

# Injury notes per list (top 15)
notes = {
    "props50_nba": injury_notes(props_nba.get("rows") or []),
    "all100_nba": injury_notes(all_nba.get("rows") or []),
    "alt50_nba": injury_notes(alt_nba.get("rows") or []),
    "props50_nhl": injury_notes(props_nhl.get("rows") or []),
    "all100_nhl": injury_notes(all_nhl.get("rows") or []),
}

# Write stats json
(DEST / "_extract_stats.json").write_text(json.dumps({
    "generated_at": now.isoformat(),
    "stats": {k: {kk: vv for kk, vv in s.items() if kk not in {"inj"}} | {"inj_count": len(s["inj"])} for k, s in stats.items()},
    "nba_games": [x[2] for x in nba_items],
    "nhl_games": [x[2] for x in nhl_items],
    "props_nba_mult": props_nba_mult,
    "props_nhl_mult": props_nhl_mult,
    "alt_ask_ge_model": ge,
    "alt_n_priced": n_priced,
    "alt_exceptions": [ex_line(r) for r in ex],
    "all100_ask_ge_model": all_ge,
    "all100_n_priced": all_n,
    "projection_nba": proj_nba,
    "projection_nhl": proj_nhl,
    "injury_nba": inj_nba,
    "dabble_nba": dabble_nba,
    "dabble_nhl": dabble_nhl,
    "kalshi_times": kalshi_times,
    "notes": notes,
    "registry": {k: v.get("registry_rejected") for k, v in lists.items()},
    "readiness_props_nba": props_nba.get("readiness"),
    "excluded": {k: v.get("excluded") for k, v in lists.items()},
}, indent=2, default=str))

# Build MESSAGE
nba_n_games = len(nba_items)
nhl_n_games = len(nhl_items)

def section(sport, n_games, times, props, all100, alt, pkey, akey, lkey):
    lines = [f"## {sport} — {n_games} remaining games"]
    if times:
        lines.append("; ".join(times) + ".")
    lines.append("")
    # Props
    pr = props.get("rows") or []
    lines.append(f"### Props 50 — {len(pr)} Dabble legs" + (" (top 15)" if len(pr) > 15 else ""))
    if notes[pkey]:
        lines.append(notes[pkey])
    if pr:
        lines.append(table(pr, "props50", 15))
    else:
        lines.append("No eligible legs.")
    lines.append("")
    # All 100
    ar = all100.get("rows") or []
    lines.append(f"### All 100 — {len(ar)} legs" + (" (top 15; Kalshi YES alts where priced)" if ar else ""))
    if notes[akey]:
        lines.append(notes[akey])
    if ar:
        lines.append(table(ar, "all100", 15))
    else:
        lines.append("No eligible legs.")
    lines.append("")
    # Alt 50
    lr = alt.get("rows") or []
    lines.append(f"### Alt 50 — {len(lr)} Kalshi YES alts" + (" (top 15)" if len(lr) > 15 else ""))
    if lkey in notes and notes[lkey]:
        lines.append(notes[lkey])
    if lr:
        lines.append(table(lr, "alt50", 15))
    else:
        lines.append("Empty: no live-verified placeable Kalshi YES alt rows for this sport.")
    lines.append("")
    return "\n".join(lines)

intro = f"""# Today's top bets — Saturday, Nov 21, 2026 (America/Los_Angeles)

Official certified Props 50 / All 100 / Alt 50 are empty again: the selected-policy registry certified 0 legs. Official Alt 50, rebuilt at 1:39–1:41 PM PT after a 1:35 PM PT Kalshi refresh (12,307 quotes: 2,686 NBA, 2,997 NHL, 6,624 NFL), could not live-verify any contracts — 921 candidates, 0 verified, all dropped as "verification unavailable" (the live market fetch failed closed). Below are **uncertified diagnostic lists** — paper only, not proven edge. Ordered by Model % (most to least likely). No bets placed.

**Slate:** {nba_n_games} remaining NBA games and {nhl_n_games} remaining NHL games. No NFL today. MIL@PHI (10:00 AM PT, already in the 3rd) and EDM@CAR (10:00 AM PT, already in the 2nd) are underway and excluded. CHI@CGY was scheduled for 12:30 PM PT and is also past start, so it is excluded.

**Yesterday (Fri Nov 20):** official lists were empty, so the daily_top50 grade job graded 0 legs.

**Read these with the lists:**
- ⚠ check: big-gap rows are unproven until a gap band passes its go rule (N≥200, hit-rate CI above break-even). {"None of today's Props 50, All 100, or Alt 50 rows carry a ⚠ check flag." if (stats['props50_nba']['checks']+stats['all100_nba']['checks']+stats['alt50_nba']['checks']+stats['props50_nhl']['checks']+stats['all100_nhl']['checks'])==0 else "Some rows carry ⚠ check; treat those as unproven."}
- Alt 50 / soft Kalshi YES alts: Kalshi usually prices these near-certain legs at or above our Model %. {ge} of {n_priced} NBA Alt 50 asks are at or above Model %. {("Exceptions: " + ex_txt + ".") if ex else "No exceptions."} Stacking them into big parlays is negative by our numbers.
- Dabble multipliers: 1.0x is standard; 1.1x is a boost; 0.9x / 0.7x / 0.6x / 0.5x are reductions (shields). These are the board's inferred values (reference partners), not live app-badge reads. Today's NBA Props 50: {props_nba_mult}. NHL Props 50: {props_nhl_mult}.
- NBA Props 50 is 30 legs, not 50, because of the 6-per-game cap across {nba_n_games} remaining games. NBA All 100 is {stats['all100_nba']['n']} legs (10-per-game cap). NHL Props 50 is a full 50; NHL All 100 is a full 100. NHL Alt 50 is empty.
- Player-prop projections are inside the 24-hour window (NBA generated {", ".join(proj_nba) or "today"}, NHL generated {", ".join(proj_nhl) or "today"}; injuries as-of {", ".join(inj_nba) or "today"}). Dabble quotes were fresh at {", ".join(dabble_nba) or "this run"} (NBA) and {", ".join(dabble_nhl) or "this run"} (NHL). Kalshi ladders were refreshed at 1:35 PM PT. Diagnostic Alt 50 used the captured ladder and reported 150 verified / 921 candidates (771 below the cutoff); official live revalidation was unavailable.
- Full lists are attached, and the /top50 page at :8787 was refreshed (sport tabs, Props 50 / All 100 / Alt 50, parlay helper).
"""

msg = intro + "\n" + section("NBA", nba_n_games, nba_times, props_nba, all_nba, alt_nba, "props50_nba", "all100_nba", "alt50_nba")
msg += "\n" + section("NHL", nhl_n_games, nhl_times, props_nhl, all_nhl, alt_nhl, "props50_nhl", "all100_nhl", "alt50_nhl")

(DEST / "MESSAGE.md").write_text(msg)

official_status = f"""Official certified Props 50 / All 100 / Alt 50 were empty on 2026-11-21.
Alt 50 official (1:39–1:41 PM PT, after a 1:35 PM PT Kalshi refresh that stored 12,307 quotes): live-verified 0 Kalshi YES contracts, 0 certified rows (921 candidates, all dropped as verification unavailable).
Diagnostic Alt 50 (1:45 PM PT, captured-ladder verification): 150 verified, 771 below cutoff, 50 uncertified NBA rows.
Props/All official rerun at 1:36–1:39 PM PT still 0 certified rows (frozen Props 50 files unchanged or recreated empty; All 100 not frozen).
Yesterday grade: 0 legs because official lists were empty.
"""
(DEST / "official_status.txt").write_text(official_status)

print("Wrote", DEST)
print("NBA games", nba_n_games, nba_times)
print("NHL games", nhl_n_games, nhl_times)
print("counts", {k: stats[k]["n"] for k in stats})
print("checks", {k: stats[k]["checks"] for k in stats})
print("mult nba", props_nba_mult)
print("mult nhl", props_nhl_mult)
print("alt ge/n", ge, n_priced, "exceptions", [ex_line(r) for r in ex])
print("all100 ge/n", all_ge, all_n)
print("proj nba", proj_nba, "nhl", proj_nhl)
print("inj", inj_nba, "dabble", dabble_nba, dabble_nhl)
print("notes", notes)
print("MESSAGE lines", len(msg.splitlines()), "chars", len(msg))
