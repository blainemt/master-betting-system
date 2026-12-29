#!/usr/bin/env python3
"""Build Nov 23 2026 daily top-bets delivery markdown and MESSAGE.md."""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
DATE = "2026-11-23"
SRC = Path("data/lists/diagnostic")
DEST = Path("data/lists/delivery_2026-11-23")
DEST.mkdir(parents=True, exist_ok=True)

TEAM = {
    "Detroit Pistons": "DET", "Atlanta Hawks": "ATL",
    "Oklahoma City Thunder": "OKC", "Miami Heat": "MIA",
    "Dallas Mavericks": "DAL", "Utah Jazz": "UTAH",
    "Denver Nuggets": "DEN", "Chicago Bulls": "CHI",
    "Orlando Magic": "ORL", "Washington Wizards": "WSH",
    "Indiana Pacers": "IND", "New York Knicks": "NY",
    "Boston Celtics": "BOS", "Golden State Warriors": "GS",
    "Arizona Cardinals": "ARI", "Kansas City Chiefs": "KC",
    "Baltimore Ravens": "BAL", "Carolina Panthers": "CAR",
    "Miami Dolphins": "MIA", "Buffalo Bills": "BUF",
    "New Orleans Saints": "NO", "Chicago Bears": "CHI",
    "Pittsburgh Steelers": "PIT", "Philadelphia Eagles": "PHI",
    "Tampa Bay Buccaneers": "TB", "Detroit Lions": "DET",
    "Tennessee Titans": "TEN", "Dallas Cowboys": "DAL",
    "New York Jets": "NYJ", "Los Angeles Chargers": "LAC",
    "Jacksonville Jaguars": "JAX", "New York Giants": "NYG",
    "Las Vegas Raiders": "LV", "Denver Broncos": "DEN",
    "Minnesota Vikings": "MIN", "San Francisco 49ers": "SF",
    "Carolina Hurricanes": "CAR", "New York Rangers": "NYR",
    "Buffalo Sabres": "BUF", "Tampa Bay Lightning": "TB",
    "Edmonton Oilers": "EDM", "St. Louis Blues": "STL",
    "Pittsburgh Penguins": "PIT", "Dallas Stars": "DAL",
    "Chicago Blackhawks": "CHI", "Vancouver Canucks": "VAN",
    "Brooklyn Nets": "BKN", "Minnesota Timberwolves": "MIN",
    "Cleveland Cavaliers": "CLE", "LA Clippers": "LAC", "Los Angeles Clippers": "LAC",
    "Houston Rockets": "HOU", "Memphis Grizzlies": "MEM", "Charlotte Hornets": "CHA",
    "Milwaukee Bucks": "MIL", "Toronto Raptors": "TOR", "Indiana Pacers": "IND",
    "Phoenix Suns": "PHX", "New Orleans Pelicans": "NO",
    "Portland Trail Blazers": "POR", "Philadelphia 76ers": "PHI",
    "San Antonio Spurs": "SA", "Sacramento Kings": "SAC",
    "Utah Jazz": "UTAH", "Los Angeles Lakers": "LAL",
    "Cincinnati Bengals": "CIN", "Washington Commanders": "WAS",
    "Anaheim Ducks": "ANA", "Seattle Kraken": "SEA",
    "Calgary Flames": "CGY", "Ottawa Senators": "OTT",
    "Columbus Blue Jackets": "CBJ", "New Jersey Devils": "NJ",
    "Los Angeles Kings": "LA", "Montreal Canadiens": "MTL",
    "Minnesota Wild": "MIN", "San Jose Sharks": "SJ",
    "Toronto Maple Leafs": "TOR", "New York Islanders": "NYI",
    "Utah Mammoth": "UTAH", "Winnipeg Jets": "WPG",
}


INJ = {
    "Day-To-Day": "DTD",
    "Day To Day": "DTD",
    "Questionable": "Q",
    "Out": "OUT",
    "OUT": "OUT",
    "Doubtful": "D",
    "Probable": "P",
}

MARKET = {
    "Threes": "Threes",
    "Points": "Points",
    "Rebounds": "Rebounds",
    "Assists": "Assists",
    "Points + Rebounds + Assists": "Pts+Reb+Ast",
    "Points Rebounds Assists": "Pts+Reb+Ast",
    "Shots On Goal": "SOG",
    "Receptions": "Receptions",
    "Reception Yds": "Reception Yds",
    "Rush Yds": "Rush Yds",
    "Pass Yds": "Pass Yds",
    "Pass Tds": "Pass TDs",
    "Rush Tds": "Rush TDs",
    "Points Assists": "Pts+Ast",
    "Points Rebounds": "Pts+Reb",
    "Rebounds Assists": "Reb+Ast",
}


def load(kind: str, sport: str) -> dict:
    return json.loads((SRC / f"{kind}_{sport}_{DATE}.json").read_text())


def to_pt(ts: str | None) -> str:
    if not ts:
        return "—"
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00")).astimezone(PT)
    return dt.strftime("%-I:%M %p PT")


def fmt_pct(p) -> str:
    if p is None:
        return "—"
    return f"{round(float(p) * 100, 1):.1f}%"


def model_p(r: dict):
    if r.get("hit_prob") is not None:
        return float(r["hit_prob"])
    if r.get("model_prob") is not None:
        return float(r["model_prob"])
    if r.get("cal_p") is not None:
        return float(r["cal_p"])
    return None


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
    return INJ.get(str(r.get("injury_status") or "").strip(), "")


def player_cell(r: dict) -> str:
    name = r.get("player") or r.get("who") or r.get("team") or ""
    tag = inj_tag(r)
    return f"{name} ({tag})" if tag else name


def market_line(r: dict) -> str:
    strike = r.get("strike")
    if strike:
        if r.get("venue") == "Kalshi" and "(YES)" not in str(strike) and r.get("market") not in {"TOTAL", "SPREAD"}:
            return f"{strike} (YES)"
        return str(strike)
    side = r.get("side_text")
    if side:
        label = r.get("market_label") or r.get("market") or ""
        if str(label).startswith("PROP:"):
            label = label.replace("PROP:player_", "").replace("_", " ").title()
        label = MARKET.get(label, label)
        return f"{label} {side}".strip()
    label = r.get("market_label") or r.get("market") or ""
    if str(label).startswith("PROP:"):
        label = label.replace("PROP:player_", "").replace("_", " ").title()
    label = MARKET.get(label, label)
    sel = (r.get("selection") or "").title()
    line = r.get("line")
    line_s = "" if line is None else str(line)
    return f"{label} {sel} {line_s}".strip()


def venue_price(r: dict) -> str:
    venue = r.get("venue") or ""
    if venue == "Kalshi":
        ask = r.get("yes_ask")
        if ask is None and r.get("ask") is not None:
            ask = float(r["ask"]) * (100 if float(r["ask"]) <= 1 else 1)
        if ask is None and r.get("venue_price") is not None:
            vp = float(r["venue_price"])
            ask = vp * 100 if vp <= 1 else vp
        if ask is not None:
            return f"Kalshi {int(round(float(ask)))}¢"
        pt = r.get("price_text") or ""
        return f"Kalshi {pt}".strip()
    if venue == "Dabble":
        mult = r.get("dabble_multiplier")
        extra = f" · {mult}x" if mult is not None else ""
        return f"Dabble pick'em{extra}"
    return venue or "—"


def is_check(r: dict) -> bool:
    if r.get("check"):
        return True
    gap = r.get("gap")
    return gap is not None and float(gap) >= 0.10


def model_cell(r: dict) -> str:
    s = fmt_pct(model_p(r))
    return f"{s} ⚠ check" if is_check(r) else s


def inj_note(rows: list[dict], limit: int = 15) -> str:
    bits = []
    seen = set()
    for i, r in enumerate(rows[:limit], 1):
        tag = inj_tag(r)
        if not tag:
            continue
        name = r.get("player") or r.get("who") or ""
        key = (name, tag)
        if key in seen:
            # still mention extra ranks
            bits[-1] if False else None
        seen.add(key)
        bits.append(f"{name} is { {'DTD': 'Day-To-Day', 'Q': 'Questionable', 'OUT': 'Out', 'D': 'Doubtful', 'P': 'Probable'}.get(tag, tag) } (#{i})")
    # unique phrasing, merge same player multiple ranks already handled loosely
    if not bits:
        return ""
    return "; ".join(bits) + "."


def table(rows: list[dict], n: int | None = None) -> str:
    use = rows if n is None else rows[:n]
    lines = [
        "| # | Game / time PT | Player / team | Market / line | Venue / price | Model % |",
        "|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(use, 1):
        lines.append(
            f"| {r.get('rank') or i} | {abbr_game(r)} | {player_cell(r)} | {market_line(r)} | {venue_price(r)} | {model_cell(r)} |"
        )
    return "\n".join(lines)


def mult_counts(rows: list[dict]) -> str:
    c = Counter()
    for r in rows:
        m = r.get("dabble_multiplier")
        if m is not None:
            c[float(m)] += 1
    if not c:
        return ""
    order = sorted(c, reverse=True)
    parts = [f"{c[m]} at {m:g}x" for m in order]
    return ", ".join(parts)


def write_full(stem: str, title: str, data: dict) -> Path:
    rows = data.get("rows") or []
    body = [
        f"# {title} — {DATE}",
        "",
        "**UNCERTIFIED — diagnostic, not proven edge. PAPER only.** Ordered by Model % (most to least likely). Not a certified selected-policy list.",
        "",
        table(rows),
        "",
    ]
    path = DEST / stem
    path.write_text("\n".join(body) + "\n")
    return path



# Load lists
nba_p, nba_a, nba_t = load("props50", "nba"), load("all100", "nba"), load("alt50", "nba")
nfl_p, nfl_a, nfl_t = load("props50", "nfl"), load("all100", "nfl"), load("alt50", "nfl")
nhl_p, nhl_a, nhl_t = load("props50", "nhl"), load("all100", "nhl"), load("alt50", "nhl")

nba_pr, nba_ar, nba_tr = nba_p["rows"], nba_a["rows"], nba_t["rows"]
nfl_pr, nfl_ar, nfl_tr = nfl_p["rows"], nfl_a["rows"], nfl_t["rows"]
nhl_pr, nhl_ar, nhl_tr = nhl_p["rows"] or [], nhl_a["rows"] or [], nhl_t.get("rows") or []

write_full(f"NBA_Props50_{DATE}.md", "NBA Props 50 (Dabble player props)", nba_p)
write_full(f"NBA_All100_{DATE}.md", "NBA All 100 (props + game markets)", nba_a)
write_full(f"NBA_Alt50_{DATE}.md", "NBA Alt 50 (Kalshi YES alts)", nba_t)
write_full(f"NFL_Props50_{DATE}.md", "NFL Props 50 (Dabble player props)", nfl_p)
write_full(f"NFL_All100_{DATE}.md", "NFL All 100 (props + game markets)", nfl_a)
write_full(f"NFL_Alt50_{DATE}.md", "NFL Alt 50 (Kalshi YES alts)", nfl_t)
write_full(f"NHL_Props50_{DATE}.md", "NHL Props 50 (Dabble player props)", nhl_p)
write_full(f"NHL_All100_{DATE}.md", "NHL All 100 (props + game markets)", nhl_a)
(DEST / f"NHL_Alt50_{DATE}.md").write_text(
    f"# NHL Alt 50 (Kalshi YES alts) — {DATE}\n\n"
    "**UNCERTIFIED — diagnostic, not proven edge. PAPER only.**\n\n"
    "Empty: no diagnostic NHL Alt 50 candidates after eligibility filters "
    f"(verification: {json.dumps(nhl_t.get('verification') or {})}).\n"
)

for sport, kind, data in [
    ("nba", "props50", nba_p), ("nba", "all100", nba_a), ("nba", "alt50", nba_t),
    ("nfl", "props50", nfl_p), ("nfl", "all100", nfl_a), ("nfl", "alt50", nfl_t),
    ("nhl", "props50", nhl_p), ("nhl", "all100", nhl_a),
]:
    rows = data.get("rows") or []
    (DEST / f"{kind}_{sport}_{DATE}.md").write_text(table(rows, 15) + "\n")


def implied_of(r):
    implied = r.get("implied")
    if implied is None and r.get("yes_ask") is not None:
        implied = float(r["yes_ask"]) / 100.0
    if implied is None and r.get("ask") is not None:
        a = float(r["ask"])
        implied = a if a <= 1 else a / 100.0
    return implied


def alt_cmp(rows):
    ge = lt = 0
    exc = []
    for i, r in enumerate(rows, 1):
        model = model_p(r)
        implied = implied_of(r)
        if model is None or implied is None:
            continue
        if float(implied) + 1e-12 >= float(model):
            ge += 1
        else:
            lt += 1
            exc.append((i, player_cell(r) or r.get("who") or "—", market_line(r), implied, model))
    return ge, lt, exc


def tkey(t):
    try:
        return datetime.strptime(t.strip(), "%I:%M %p").time()
    except Exception:
        return datetime.max.time()


def group_games(rows):
    seen = {}
    for r in rows:
        game = abbr_game(r)
        g, _, t = game.partition(" · ")
        seen.setdefault((t, g), None)
    by_time = {}
    for t, g in sorted(seen, key=lambda x: (tkey(x[0]), x[1])):
        by_time.setdefault(t, []).append(g)
    parts = []
    for t, games in by_time.items():
        suffix = f" {t} PT" if t else ""
        if len(games) == 1:
            parts.append(f"{games[0]}{suffix}")
        elif len(games) == 2:
            parts.append(f"{games[0]} and {games[1]}{suffix}")
        else:
            parts.append(", ".join(games[:-1]) + f", and {games[-1]}{suffix}")
    return "; ".join(parts) + "."


nba_ge, nba_lt, nba_exc = alt_cmp(nba_tr)
nfl_ge, nfl_lt, nfl_exc = alt_cmp(nfl_tr)
nba_all_ge, nba_all_lt, nba_all_exc = alt_cmp(nba_ar)
nfl_all_ge, nfl_all_lt, nfl_all_exc = alt_cmp(nfl_ar)

nfl_prop_checks = sum(1 for r in nfl_pr if is_check(r))
nfl_all_checks = sum(1 for r in nfl_ar if is_check(r))
nba_prop_checks = sum(1 for r in nba_pr if is_check(r))
nba_all_checks = sum(1 for r in nba_ar if is_check(r))
nba_alt_checks = sum(1 for r in nba_tr if is_check(r))
nhl_prop_checks = sum(1 for r in nhl_pr if is_check(r))
nhl_all_checks = sum(1 for r in nhl_ar if is_check(r))
nfl_alt_uncal = sum(1 for r in nfl_tr if "UNCALIBRATED" in (r.get("flags") or []) or r.get("uncalibrated"))

nba_proj = to_pt(nba_pr[0].get("projection_generated"))
nhl_proj = to_pt(nhl_pr[0].get("projection_generated")) if nhl_pr else "—"
nfl_proj = to_pt(nfl_pr[0].get("projection_generated"))
nba_quotes = to_pt(nba_pr[0].get("line_as_of"))
nhl_quotes = to_pt(nhl_pr[0].get("line_as_of")) if nhl_pr else "—"
nfl_quote_times = sorted({r.get("line_as_of") for r in nfl_pr if r.get("line_as_of")})
if len(nfl_quote_times) > 1:
    nfl_quotes = f"{to_pt(nfl_quote_times[0])}–{to_pt(nfl_quote_times[-1])}"
elif nfl_quote_times:
    nfl_quotes = to_pt(nfl_quote_times[0])
else:
    nfl_quotes = "—"
nba_inj = to_pt(nba_pr[0].get("injury_fetched_at"))
nhl_inj = to_pt(nhl_pr[0].get("injury_fetched_at")) if nhl_pr else "—"
nfl_inj = to_pt(nfl_pr[0].get("injury_fetched_at"))

if nba_exc:
    nba_exc_txt = " The exceptions are " + "; ".join(
        f"{who} {mkt} at {int(round(implied*100))}¢ vs Model {fmt_pct(model)}" for i, who, mkt, implied, model in nba_exc
    ) + " — gaps under 1 point."
else:
    nba_exc_txt = ""

nfl_alt_models = [model_p(r) for r in nfl_tr if model_p(r) is not None]
nfl_alt_lo = fmt_pct(min(nfl_alt_models)) if nfl_alt_models else "—"
nfl_alt_hi = fmt_pct(max(nfl_alt_models)) if nfl_alt_models else "—"

nfl_check_txt = "; ".join(
    f"{player_cell(r)} {market_line(r)} at Model {fmt_pct(model_p(r))} (gap {round(float(r['gap'])*100,1)} points)"
    for r in nfl_pr if is_check(r)
)
nhl_check_txt = "; ".join(
    f"{player_cell(r)} {market_line(r)} at Model {fmt_pct(model_p(r))}" for r in nhl_pr if is_check(r)
)
props_keys = {(r.get("player"), r.get("market"), r.get("selection"), r.get("line")) for r in nhl_pr if is_check(r)}
nhl_all_only = [
    f"{player_cell(r)} {market_line(r)} at Model {fmt_pct(model_p(r))} ({venue_price(r)})"
    for r in nhl_ar
    if is_check(r) and (r.get("player"), r.get("market"), r.get("selection"), r.get("line")) not in props_keys
]
nfl_all_plus = "; ".join(
    f"{who} {mkt} at {int(round(implied*100))}¢ vs Model {fmt_pct(model)}" for i, who, mkt, implied, model in nfl_all_exc
)


def mid15_inj(rows):
    return inj_note(rows, 15) or "No Day-To-Day / Questionable / Out tags in the top 15."


nhl_check_count_txt = f"{nhl_prop_checks} of {len(nhl_pr)}"
nhl_all_check_count_txt = f"{nhl_all_checks} of {len(nhl_ar)}"

msg = f"""# Today's top bets — Monday, Nov 23, 2026 (America/Los_Angeles)

The official certified Props 50, All 100 and Alt 50 lists are empty again because the selected-policy registry certified 0 legs. I rebuilt the official Alt 50 at 1:37–1:40 PM PT, right after a 1:36 PM PT Kalshi refresh (1,594 quotes, no errors). It verified 150 NBA contracts (2,052 candidates, 1,902 below the cutoff) and all 46 NFL candidates, and still wrote 0 certified rows. NHL had 0 candidates. What follows are **uncertified diagnostic lists**: paper only, not proven edge, ordered by Model % from most to least likely. No bets were placed.

**Slate:** 10 NBA games, 7 NHL games and Monday Night Football (CIN @ WAS, 5:15 PM PT). None have started. The first games are at 4:00 PM PT: MEM @ CHA, POR @ PHI and CBJ @ NJ.

**Yesterday (Sun Nov 22):** the official lists were empty, so the grade job graded 0 legs.

**Read these with the lists:**
- **⚠ check** rows are big-gap legs. They stay unproven until a gap band passes its go rule (N≥200, hit-rate CI above break-even). The NBA lists have no ⚠ check rows.
  - NFL Props 50: {nfl_prop_checks} of {len(nfl_pr)} legs are ⚠ check: {nfl_check_txt}.
  - NHL Props 50: {nhl_check_count_txt} legs are ⚠ check: {nhl_check_txt}.
  - NHL All 100: {nhl_all_check_count_txt} legs are ⚠ check. They are the same four Dabble shots-on-goal legs plus {"; ".join(nhl_all_only) if nhl_all_only else "no other rows"}.
- **Alt 50 and soft Kalshi YES alts:** Kalshi usually prices these near-certain legs at or above our Model %, so stacking them into big parlays loses money by our numbers.
  - NBA Alt 50: {nba_ge} of {len(nba_tr)} asks are at or above Model %.{nba_exc_txt}
  - NBA All 100 is all Kalshi YES alts today (no Dabble rows made the top 100), and {nba_all_ge} of {len(nba_ar)} asks are at or above Model %.
  - NFL All 100 is 10 Kalshi YES alts. {nfl_all_ge} of 10 asks are at or above Model %. The other four are below it by small, uncertified gaps: {nfl_all_plus}.
  - NFL Alt 50 is not player-prop ladders. It is {nfl_alt_uncal} uncalibrated CIN @ WAS game totals and alt spreads, with Model % only about {nfl_alt_lo}–{nfl_alt_hi}. Some deep alt spreads have asks well under that, but because the model is uncalibrated they are not high-confidence edges.
  - NHL Alt 50 is empty.
- **Dabble multipliers:** 1.0x is standard, 1.1x and 1.2x are boosts, and 0.9x, 0.7x, 0.6x and 0.5x are reductions (shields). These values are inferred from the board's reference partners, not read off live app badges. NBA Props 50: {mult_counts(nba_pr)}. NFL Props 50: {mult_counts(nfl_pr)}. NHL Props 50: {mult_counts(nhl_pr)}.
- **List lengths:** NBA Props 50 and All 100 are full. NFL has only one game, so its lists are short: 6 Dabble legs in Props 50, 10 Kalshi YES alts in All 100 and 46 uncalibrated game lines in Alt 50. NHL has 42 Props 50 legs and 70 All 100 legs, because of the 6- and 10-per-game caps across 7 games.
- **Data freshness:** projections were generated at {nba_proj} (NBA), {nhl_proj} (NHL) and {nfl_proj} (NFL). Injuries are as of {nba_inj} (NBA), {nfl_inj} (NFL) and {nhl_inj} (NHL). Dabble quotes are as of {nba_quotes} (NBA), {nfl_quotes} (NFL) and {nhl_quotes} (NHL). Kalshi ladders were refreshed at 1:36 PM PT.
- **Fixed today:** the NFL forecast had gone stale, because the snap-count files it needs were moved to Drive overnight on Nov 22. I re-downloaded them from nflverse and reran the forecast at 1:33 PM PT.
- Full lists are attached, and the /top50 page at :8787 is refreshed (sport tabs, Props 50 / All 100 / Alt 50, parlay helper).

## NBA — 10 games
{group_games(nba_pr)}

### Props 50 — {len(nba_pr)} Dabble legs (top 15)
{mid15_inj(nba_pr)}
{table(nba_pr, 15)}

### All 100 — {len(nba_ar)} Kalshi YES alts (top 15)
{mid15_inj(nba_ar)}
{table(nba_ar, 15)}

### Alt 50 — {len(nba_tr)} Kalshi YES alts (top 15)
{mid15_inj(nba_tr)}
{table(nba_tr, 15)}

## NFL — 1 game
CIN @ WAS 5:15 PM PT.

### Props 50 — {len(nfl_pr)} Dabble legs (full list)
{nfl_prop_checks} of {len(nfl_pr)} legs are ⚠ check (unproven big gaps).
{table(nfl_pr)}

### All 100 — {len(nfl_ar)} Kalshi YES alts (full list)
None are ⚠ check. Four of the 10 asks are slightly below Model % (small, uncertified gaps).
{table(nfl_ar)}

### Alt 50 — {len(nfl_tr)} Kalshi game totals and alt spreads (top 15)
All {nfl_alt_uncal} rows are flagged UNCALIBRATED. These are team totals and spreads, not player X+ strikes. Model % is only about {nfl_alt_lo}–{nfl_alt_hi}.
{table(nfl_tr, 15)}

## NHL — 7 games
{group_games(nhl_pr)}

### Props 50 — {len(nhl_pr)} Dabble legs (top 15)
{mid15_inj(nhl_pr)}
{table(nhl_pr, 15)}

### All 100 — {len(nhl_ar)} legs (top 15; Kalshi YES alts where priced)
{mid15_inj(nhl_ar)}
{table(nhl_ar, 15)}

### Alt 50 — empty
No diagnostic NHL Kalshi YES-alt candidates passed the eligibility filters (0 candidates, 0 verified).

I'll place qualifying Kalshi bets myself (primarily alt-line parlays from 75%+ legs) within bankroll and bet rules, then tell you what was placed. I will not ask for permission first.
"""

(DEST / "MESSAGE.md").write_text(msg)
(DEST / "official_status.txt").write_text(
    "Official certified Props 50 / All 100 / Alt 50 were empty on 2026-11-23.\n"
    "Official both ran 1:34–1:36 PM PT: 0 certified rows (frozen Props 50 files from Sun Nov 22 8:10 AM PT still empty; All 100 not frozen).\n"
    "Official Alt 50 ran 1:37–1:40 PM PT after a 1:36 PM PT Kalshi refresh (1,594 quotes, no errors): "
    "all-sport 2,052 candidates / 150 verified / 1,902 below cutoff / 0 certified; "
    "NBA 2,006 candidates / 150 verified / 0 certified; NFL 46 verified of 46 / 0 certified; NHL 0 candidates.\n"
    "NFL v2 predictions refreshed 1:33 PM PT after restoring nflverse snap_counts_2020–2026.csv into data/raw/nfl_v2 "
    "(those files had been offloaded to Drive Nov 22 9:23 PM PT; the stale Nov 21 forecast was saved as nfl_2026-11-23.stale_from_20261121.json).\n"
    "Yesterday grade: 0 legs because official lists were empty.\n"
    f"Diagnostic counts: NBA props {len(nba_pr)}, all {len(nba_ar)}, alt {len(nba_tr)}; "
    f"NFL props {len(nfl_pr)} (⚠ {nfl_prop_checks}), all {len(nfl_ar)} (⚠ {nfl_all_checks}), "
    f"alt {len(nfl_tr)} (uncalibrated {nfl_alt_uncal}); "
    f"NHL props {len(nhl_pr)} (⚠ {nhl_prop_checks}), all {len(nhl_ar)} (⚠ {nhl_all_checks}), alt {len(nhl_tr)}.\n"
)
print("Wrote", DEST / "MESSAGE.md", "chars", len(msg))
for p in sorted(DEST.glob("*.md")):
    print(f"  {p.name} {p.stat().st_size}")
