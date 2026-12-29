#!/usr/bin/env python3
"""Build Nov 22 2026 daily top-bets delivery markdown and MESSAGE.md."""
from __future__ import annotations

import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
DATE = "2026-11-22"
SRC = Path("data/lists/diagnostic")
DEST = Path("data/lists/delivery_2026-11-22")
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

# Write full attachment files
write_full("NBA_Props50_2026-11-22.md", "NBA Props 50 (Dabble player props)", nba_p)
write_full("NBA_All100_2026-11-22.md", "NBA All 100 (props + game markets)", nba_a)
write_full("NBA_Alt50_2026-11-22.md", "NBA Alt 50 (Kalshi YES alts)", nba_t)
write_full("NFL_Props50_2026-11-22.md", "NFL Props 50 (Dabble player props)", nfl_p)
write_full("NFL_All100_2026-11-22.md", "NFL All 100 (props + game markets)", nfl_a)
write_full("NFL_Alt50_2026-11-22.md", "NFL Alt 50 (Kalshi YES alts)", nfl_t)
write_full("NHL_Props50_2026-11-22.md", "NHL Props 50 (Dabble player props)", nhl_p)
write_full("NHL_All100_2026-11-22.md", "NHL All 100 (props + game markets)", nhl_a)
# NHL alt empty — still write a stub
(DEST / "NHL_Alt50_2026-11-22.md").write_text(
    f"# NHL Alt 50 (Kalshi YES alts) — {DATE}\n\n"
    "**UNCERTIFIED — diagnostic, not proven edge. PAPER only.**\n\n"
    "Empty: no diagnostic NHL Alt 50 candidates after eligibility filters "
    f"(verification: {json.dumps(nhl_t.get('verification') or {})}).\n"
)

# Also compact top-15 copies used historically
for sport, kind, data in [
    ("nba", "props50", nba_p), ("nba", "all100", nba_a), ("nba", "alt50", nba_t),
    ("nfl", "props50", nfl_p), ("nfl", "all100", nfl_a), ("nfl", "alt50", nfl_t),
    ("nhl", "props50", nhl_p), ("nhl", "all100", nhl_a),
]:
    rows = data.get("rows") or []
    (DEST / f"{kind}_{sport}_{DATE}.md").write_text(table(rows, 15) + "\n")

# Alt 50 ask vs model
def alt_cmp(rows):
    ge = lt = 0
    exc = []
    for i, r in enumerate(rows, 1):
        model = model_p(r)
        implied = r.get("implied")
        if implied is None and r.get("yes_ask") is not None:
            implied = float(r["yes_ask"]) / 100.0
        if model is None or implied is None:
            continue
        if float(implied) + 1e-12 >= float(model):
            ge += 1
        else:
            lt += 1
            exc.append((i, player_cell(r) or r.get("who") or "—", market_line(r), implied, model))
    return ge, lt, exc

nba_ge, nba_lt, nba_exc = alt_cmp(nba_tr)
nfl_ge, nfl_lt, nfl_exc = alt_cmp(nfl_tr)

nfl_prop_checks = sum(1 for r in nfl_pr if is_check(r))
nfl_all_checks = sum(1 for r in nfl_ar if is_check(r))
nba_prop_checks = sum(1 for r in nba_pr if is_check(r))
nba_all_checks = sum(1 for r in nba_ar if is_check(r))
nba_alt_checks = sum(1 for r in nba_tr if is_check(r))
nhl_prop_checks = sum(1 for r in nhl_pr if is_check(r))
nhl_all_checks = sum(1 for r in nhl_ar if is_check(r))

nfl_alt_uncal = sum(1 for r in nfl_tr if "UNCALIBRATED" in (r.get("flags") or []))

def mid15_inj(rows):
    return inj_note(rows, 15)

# Freshness
nba_proj = to_pt(nba_pr[0].get("projection_generated"))
nhl_proj = to_pt(nhl_pr[0].get("projection_generated")) if nhl_pr else "—"
nfl_proj = to_pt(nfl_pr[0].get("projection_generated"))
nba_quotes = to_pt(nba_pr[0].get("line_as_of"))
nhl_quotes = to_pt(nhl_pr[0].get("line_as_of")) if nhl_pr else "—"
nfl_quote_times = sorted({r.get("line_as_of") for r in nfl_pr if r.get("line_as_of")})
nfl_quotes = f"{to_pt(nfl_quote_times[0])}–{to_pt(nfl_quote_times[-1])}" if nfl_quote_times else "—"
nba_inj = to_pt(nba_pr[0].get("injury_fetched_at"))
nhl_inj = to_pt(nhl_pr[0].get("injury_fetched_at")) if nhl_pr else "—"
nfl_inj = to_pt(nfl_pr[0].get("injury_fetched_at"))

msg = f"""# Today's top bets — Sunday, Nov 22, 2026 (America/Los_Angeles)

Official certified Props 50 / All 100 / Alt 50 are empty again: the selected-policy registry certified 0 legs. Official Alt 50, rebuilt at 8:41 AM PT after an 8:33 AM PT Kalshi refresh (12,435 quotes, no errors), verified 150 contracts and still wrote 0 certified rows (498 candidates; 348 below the cutoff). Below are **uncertified diagnostic lists** — paper only, not proven edge. Ordered by Model % (most to least likely). No bets placed.

**Slate:** 11 NFL games, 7 NBA games, and 5 NHL games, all still upcoming. First whistle is CAR @ NYR at 9:30 AM PT, then the 10:00 AM PT NFL window.

**Yesterday (Sat Nov 21):** official lists were empty, so the daily_top50 grade job graded 0 legs.

**Read these with the lists:**
- ⚠ check: big-gap rows are unproven until a gap band passes its go rule (N≥200, hit-rate CI above break-even). NBA and NHL lists have no ⚠ check flags. **NFL Props 50: all 50 legs are ⚠ check** (gaps of about 21–41 points, many 90%+ Model % unders on ordinary Dabble reception/rush lines). **NFL All 100: 70 of 100 legs are ⚠ check**, including the top Dabble unders and some Kalshi YES alts (for example Reggie Virgil Receptions 2+ at Model 96.3% vs a 41¢ ask). Those NFL prop numbers are tagged raw-uncalibrated; treat them as unproven, not as 90%+ likely hits.
- Alt 50 / soft Kalshi YES alts: Kalshi usually prices these near-certain legs at or above our Model %, so stacking them into big parlays is negative by our numbers. NBA Alt 50: **50 of 50 asks are at or above Model %**. NFL Alt 50 is not player-prop ladders — it is uncalibrated game totals and alt spreads with Model % only about 51–55% against much higher Kalshi asks (48 of 50 asks at or above Model %). The two exceptions are MIN @ SF Over 45.5 at 51¢ vs Model 51.5%, and Over 46.5 at 48¢ vs Model 51.4%. NHL Alt 50 is empty.
- Dabble multipliers: 1.0x is standard; 1.1x/1.2x are boosts; 0.9x / 0.7x / 0.6x / 0.5x are reductions (shields). These are the board's inferred values (reference partners), not live app-badge reads. NBA Props 50: {mult_counts(nba_pr)}. NFL Props 50: {mult_counts(nfl_pr)}. NHL Props 50: {mult_counts(nhl_pr)}.
- Length: NBA Props 50 is 42 legs (6-per-game cap across 7 games); NBA All 100 is 70 legs (10-per-game cap). NFL Props 50 is a full 50; NFL All 100 is a full 100. NHL Props 50 is 30 legs and NHL All 100 is 50 legs (caps across 5 games).
- Player-prop projections: NBA generated {nba_proj}; NHL generated {nhl_proj}; NFL generated {nfl_proj} (Saturday slate, still inside the 24-hour window). Injuries as-of {nba_inj} (NBA), {nfl_inj} (NFL), and {nhl_inj} (NHL). Dabble quotes: NBA {nba_quotes}, NFL {nfl_quotes}, NHL {nhl_quotes}. Kalshi ladders were refreshed at 8:33 AM PT.
- Full lists are attached, and the /top50 page at :8787 was refreshed (sport tabs, Props 50 / All 100 / Alt 50, parlay helper).

## NFL — 11 games
ARI @ KC, BAL @ CAR, MIA @ BUF, NO @ CHI, PIT @ PHI, TB @ DET, and TEN @ DAL 10:00 AM PT; NYJ @ LAC 1:05 PM PT; JAX @ NYG and LV @ DEN 1:25 PM PT; MIN @ SF 5:20 PM PT.

### Props 50 — 50 Dabble legs (top 15)
**Every leg on this list is ⚠ check** (unproven big-gap / raw-uncalibrated). Do not read the 90%+ Model % figures as reliable hit rates.
| # | Game / time PT | Player / team | Market / line | Venue / price | Model % |
|---|---|---|---|---|---|
{table(nfl_pr, 15).split(chr(10), 2)[2]}

### All 100 — 100 legs (top 15; Kalshi YES alts where priced)
70 of 100 legs, including most of this top 15, are ⚠ check for the same uncalibrated NFL-prop gaps.
| # | Game / time PT | Player / team | Market / line | Venue / price | Model % |
|---|---|---|---|---|---|
{table(nfl_ar, 15).split(chr(10), 2)[2]}

### Alt 50 — 50 Kalshi game totals / alt spreads (top 15)
All 50 rows are flagged UNCALIBRATED. These are team totals and spreads, not player X+ strikes. Model % sits around 51–55% while most asks are 70–97¢, so stacking is deeply negative by our numbers.
| # | Game / time PT | Player / team | Market / line | Venue / price | Model % |
|---|---|---|---|---|---|
{table(nfl_tr, 15).split(chr(10), 2)[2]}

## NBA — 7 games
DET @ ATL 12:30 PM PT; OKC @ MIA 3:00 PM PT; DAL @ UTAH, DEN @ CHI, and ORL @ WSH 4:00 PM PT; IND @ NY 5:00 PM PT; BOS @ GS 5:30 PM PT.

### Props 50 — 42 Dabble legs (top 15)
{mid15_inj(nba_pr) or "No Day-To-Day / Questionable / Out tags in the top 15."}
| # | Game / time PT | Player / team | Market / line | Venue / price | Model % |
|---|---|---|---|---|---|
{table(nba_pr, 15).split(chr(10), 2)[2]}

### All 100 — 70 legs (top 15; Kalshi YES alts where priced)
{mid15_inj(nba_ar) or "No Day-To-Day / Questionable / Out tags in the top 15."}
| # | Game / time PT | Player / team | Market / line | Venue / price | Model % |
|---|---|---|---|---|---|
{table(nba_ar, 15).split(chr(10), 2)[2]}

### Alt 50 — 50 Kalshi YES alts (top 15)
{mid15_inj(nba_tr) or "No Day-To-Day / Questionable / Out tags in the top 15."}
| # | Game / time PT | Player / team | Market / line | Venue / price | Model % |
|---|---|---|---|---|---|
{table(nba_tr, 15).split(chr(10), 2)[2]}

## NHL — 5 games
CAR @ NYR 9:30 AM PT; BUF @ TB 2:00 PM PT; EDM @ STL and PIT @ DAL 4:00 PM PT; CHI @ VAN 5:00 PM PT.

### Props 50 — 30 Dabble legs (top 15)
{mid15_inj(nhl_pr) or "No Day-To-Day / Questionable / Out tags in the top 15."}
| # | Game / time PT | Player / team | Market / line | Venue / price | Model % |
|---|---|---|---|---|---|
{table(nhl_pr, 15).split(chr(10), 2)[2]}

### All 100 — 50 legs (top 15; Kalshi YES alts where priced)
{mid15_inj(nhl_ar) or "No Day-To-Day / Questionable / Out tags in the top 15."}
| # | Game / time PT | Player / team | Market / line | Venue / price | Model % |
|---|---|---|---|---|---|
{table(nhl_ar, 15).split(chr(10), 2)[2]}

### Alt 50 — empty
No diagnostic NHL Kalshi YES-alt candidates after eligibility filters (0 candidates, 0 verified).

I'll place qualifying Kalshi bets myself (primarily alt-line parlays from 75%+ legs) within bankroll and bet rules, then tell you what was placed. I will not ask for permission first.
"""

(DEST / "MESSAGE.md").write_text(msg)
(DEST / "official_status.txt").write_text(
    "Official certified Props 50 / All 100 / Alt 50 were empty on 2026-11-22.\n"
    "Alt 50 official (8:40–8:42 AM PT, after an 8:33 AM PT Kalshi refresh that stored 12,435 quotes): "
    "150 verified, 348 below cutoff, 0 certified rows (498 candidates).\n"
    "Props/All official rerun at 8:33–8:40 AM PT still 0 certified rows "
    "(frozen Props 50 files unchanged empty; All 100 not frozen).\n"
    "NBA/NHL diagnostic lists were empty until today's v2 predictions were generated "
    "(NBA 8:54 AM PT, NHL 8:56 AM PT); then rebuilt at 8:57–9:04 AM PT.\n"
    "Yesterday grade: 0 legs because official lists were empty.\n"
    f"Diagnostic counts: NBA props {len(nba_pr)}, all {len(nba_ar)}, alt {len(nba_tr)}; "
    f"NFL props {len(nfl_pr)} (⚠ {nfl_prop_checks}), all {len(nfl_ar)} (⚠ {nfl_all_checks}), "
    f"alt {len(nfl_tr)} (uncalibrated {nfl_alt_uncal}); "
    f"NHL props {len(nhl_pr)}, all {len(nhl_ar)}, alt {len(nhl_tr)}.\n"
)
print("Wrote", DEST / "MESSAGE.md", "chars", len(msg))
print("files:")
for p in sorted(DEST.glob("*.md")):
    print(f"  {p.name} {p.stat().st_size}")
