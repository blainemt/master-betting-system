
import json
from pathlib import Path

PT_SRC = Path("data/lists/diagnostic")
DEST = Path("data/lists/delivery_2026-11-19")

TEAM = {
    "Portland Trail Blazers": "POR",
    "Milwaukee Bucks": "MIL",
    "LA Clippers": "LAC",
    "Los Angeles Clippers": "LAC",
    "San Antonio Spurs": "SA",
    "Golden State Warriors": "GS",
    "Memphis Grizzlies": "MEM",
    "New York Knicks": "NY",
    "Minnesota Timberwolves": "MIN",
    "Indianapolis Colts": "IND",
    "Houston Texans": "HOU",
    "Buffalo Sabres": "BUF",
    "Washington Capitals": "WSH",
    "Los Angeles Kings": "LAK",
    "Toronto Maple Leafs": "TOR",
    "Montreal Canadiens": "MTL",
    "Carolina Hurricanes": "CAR",
    "New York Islanders": "NYI",
    "Winnipeg Jets": "WPG",
    "Philadelphia Flyers": "PHI",
    "Ottawa Senators": "OTT",
    "St. Louis Blues": "STL",
    "Pittsburgh Penguins": "PIT",
    "Edmonton Oilers": "EDM",
    "Tampa Bay Lightning": "TBL",
    "Columbus Blue Jackets": "CBJ",
    "Chicago Blackhawks": "CHI",
    "Minnesota Wild": "MIN",
    "Calgary Flames": "CGY",
    "Anaheim Ducks": "ANA",
    "Colorado Avalanche": "COL",
    "Vancouver Canucks": "VAN",
    "Seattle Kraken": "SEA",
    "Dallas Stars": "DAL",
    "Vegas Golden Knights": "VGK",
}

def abbr_game(r):
    game = r.get("game") or ""
    if " @ " in game:
        a, h = game.split(" @ ", 1)
        g = "{} @ {}".format(TEAM.get(a.strip(), a.strip()), TEAM.get(h.strip(), h.strip()))
    else:
        g = game
    t = (r.get("start_pt") or "").replace(" PT", "").strip()
    return "{} · {}".format(g, t) if t else g

def inj_tag(r):
    st = str(r.get("injury_status") or "")
    if st in ("Day-To-Day", "Day To Day"):
        return "DTD"
    if st == "Questionable":
        return "Q"
    if st in ("Out", "OUT"):
        return "OUT"
    if st == "Doubtful":
        return "D"
    if st == "Probable":
        return "P"
    return ""

def market_line(r):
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
            "Saves": "Saves",
            "Reception Yds": "Reception Yds",
            "Receptions": "Receptions",
            "Rush Yds": "Rush Yds",
        }
        label = mapping.get(label, label)
    side = r.get("side_text")
    market = r.get("market")
    sel = str(r.get("selection") or "")
    line = r.get("line")
    if market == "TOTAL":
        if line is not None:
            return "Total {} {}".format(sel.title() if sel else "", line).strip()
        return "Total"
    if market == "SPREAD":
        if r.get("selection") == "home":
            name = TEAM.get(r.get("home") or "", r.get("home") or "Home")
        elif r.get("selection") == "away":
            name = TEAM.get(r.get("away") or "", r.get("away") or "Away")
        else:
            name = r.get("who") or ""
        if line is not None:
            return "Spread {} {}".format(name, line).strip()
        return "Spread {}".format(name).strip()
    if not side and line is not None:
        if sel == "over" and (r.get("venue") == "Kalshi" or r.get("kalshi_ticker")):
            try:
                import math
                lf = float(line)
                plus = int(math.floor(lf)) + 1
                unit = {
                    "Rebounds": "Rebounds",
                    "Assists": "Assists",
                    "Threes": "Threes",
                    "Points": "Points",
                    "SOG": "SOG",
                    "Saves": "Saves",
                }.get(label, label or "line")
                return "{}+ {} (YES)".format(plus, unit)
            except Exception:
                pass
        side = "{} {}".format(sel.title(), line).strip()
    if label and side:
        if side.lower().startswith(str(label).lower()):
            return side
        if any(w.lower() in side.lower() for w in str(label).split() if w):
            if r.get("venue") == "Kalshi" and "(YES)" not in side:
                return side + " (YES)"
            return side
        return "{} {}".format(label, side)
    return (label or side or "").strip()

def venue(r):
    v = r.get("venue") or ""
    if v == "Dabble":
        m = r.get("dabble_multiplier")
        if m is not None:
            return "Dabble pick'em · {:.1f}x".format(float(m))
        return "Dabble pick'em"
    if v == "Kalshi" or r.get("kalshi_ticker"):
        pt = r.get("price_text")
        if pt and "c" in str(pt).replace("¢", "c"):
            return "Kalshi " + str(pt).replace("Kalshi ", "")
        ask = r.get("venue_price") or r.get("yes_ask")
        try:
            a = float(ask)
            cents = int(round(a * 100)) if a <= 1.5 else int(round(a))
            return "Kalshi {}¢".format(cents)
        except Exception:
            return "Kalshi"
    return v or ""

def model_pct(r):
    p = r.get("model_prob") or r.get("hit_prob") or r.get("play_prob")
    if p is None:
        return None
    return float(p) * 100 if float(p) <= 1.5 else float(p)

def is_check(r):
    if r.get("check") is True:
        return True
    g = r.get("gap")
    try:
        return g is not None and float(g) >= 0.10
    except Exception:
        return False

def who(r):
    name = r.get("player") or r.get("who") or ""
    if not name:
        if r.get("market") == "TOTAL":
            name = "Total"
        elif r.get("market") == "SPREAD":
            if r.get("selection") == "home":
                name = TEAM.get(r.get("home") or "", r.get("home") or "Home")
            elif r.get("selection") == "away":
                name = TEAM.get(r.get("away") or "", r.get("away") or "Away")
    tag = inj_tag(r)
    if tag and name:
        return "{} ({})".format(name, tag)
    return name

def table(rows, limit=15):
    lines = [
        "| # | Game / time PT | Player | Market / line | Venue / price | Model % |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows[:limit]:
        mp = model_pct(r)
        mps = "{:.1f}%".format(mp) if mp is not None else "—"
        if is_check(r):
            mps += " ⚠ check"
        lines.append(
            "| {} | {} | {} | {} | {} | {} |".format(
                r.get("rank") or "", abbr_game(r), who(r), market_line(r), venue(r), mps
            )
        )
    return "\n".join(lines)

lists = {}
for sport in ["nba", "nfl", "nhl"]:
    lists[sport] = {}
    for kind in ["props50", "all100", "alt50"]:
        lists[sport][kind] = json.loads((PT_SRC / "{}_{}_2026-11-19.json".format(kind, sport)).read_text())

msg = []
A = msg.append
A("# Today's top bets — Thursday, Nov 19, 2026 (America/Los_Angeles)")
A("")
A(
    "Official certified Props 50 / All 100 / Alt 50 are empty again: the selected-policy registry certified 0 legs. "
    "Official Alt 50, rebuilt at 1:40 PM PT with fresh Kalshi ladders, live-verified 150 Kalshi YES contracts and certified 0 rows "
    "(925 candidates, 775 dropped as below the verification cutoff). Official Props 50 remains the empty 8:25–8:28 AM PT freeze "
    "(no scheduled-pregame Dabble pool). Below are **uncertified diagnostic lists** — paper only, not proven edge. "
    "Ordered by Model % (most to least likely). No bets placed."
)
A("")
A("**Slate:** 4 NBA games (all 5:00 PM PT), 1 NFL game (IND@HOU, 5:15 PM PT), and 12 NHL games (first tip 4:00 PM PT).")
A("")
A("**Yesterday (Wed Nov 18):** official lists were empty, so the daily_top50 grade job graded 0 legs.")
A("")
A("**Read these with the lists:**")
A("- ⚠ check: big-gap rows are unproven until a gap band passes its go rule (N≥200, hit-rate CI above break-even). Today's flags: NFL Props 5 of 6 legs (largest gaps: Tyler Warren Receptions Under 4.5, +31.1 points, and Nico Collins Reception Yds Under 67.5, +30.0); NFL All 100 adds Foster Moreau Receptions 1+ (YES) at +22.0; NHL Props/All 100 have Luca Del Bel Belluz Shots On Goal Under 1.5 (+18.1) and Elias Pettersson Points Under 0.5 (+29.2).")
A("- Alt 50 / soft Kalshi YES alts: Kalshi usually prices these near-certain legs at or above our Model %. All 50 NBA Alt 50 asks are at or above Model % (several 93–99¢), so stacking them into big parlays is negative by our numbers. NFL Alt 50 is almost entirely IND@HOU spread and total rungs with model probabilities around 48–51% against much higher Kalshi asks (for example Total Over 23.5 at 97¢ vs Model 51.2%) — also negative by our numbers, and consistent with the uncalibrated game-line model.")
A("- Dabble multipliers: 1.0x is standard; 1.1x is a boost; 0.9x / 0.7x / 0.6x / 0.5x are reductions (shields). Most NBA and especially NHL Dabble rows carry shields.")
A("- NBA and NFL Dabble quotes from 11:01 AM PT had aged past the 2-hour window, so Props 50 was empty until a refresh at 1:45 PM PT (760 NBA quotes, 56 NFL quotes). NHL Dabble was already fresh (1:32 PM PT).")
A("- NBA Props is 24 legs, not 50, because only 4 games are on and the list caps at 6 legs per game. NFL Props is 6 legs for the same reason (one Thursday game). NHL Alt 50 is empty (no diagnostic candidates).")
A("- Player-prop projections are still inside the 24-hour window (NBA/NHL generated 1:23 AM PT, NBA injuries as-of 7:39 AM PT; NFL generated 7:50 AM PT).")
A("- Full lists are attached, and the /top50 page at :8787 was refreshed (sport tabs, Props 50 / All 100 / Alt 50, parlay helper).")
A("")
A("## NBA — 4 games")
A("GS@MEM, POR@MIL, NY@MIN, LAC@SA, all 5:00 PM PT.")
A("")
A("### Props 50 — 24 Dabble legs (top 15)")
A(table(lists["nba"]["props50"]["rows"]))
A("")
A("### All 100 — 40 legs (top 15; Kalshi YES alts)")
A("Rui Hachimura and Rudy Gobert are Day-To-Day; treat #7 and #13 accordingly.")
A(table(lists["nba"]["all100"]["rows"]))
A("")
A("### Alt 50 — 50 Kalshi YES alts (top 15)")
A("De'Aaron Fox and Rui Hachimura are Day-To-Day in this top 15 (#11 and #15).")
A(table(lists["nba"]["alt50"]["rows"]))
A("")
A("## NFL — 1 game")
A("IND@HOU at 5:15 PM PT.")
A("")
A("### Props 50 — 6 Dabble legs (full list; 6-leg cap on one game)")
A("Five of the six carry ⚠ check for a large model-vs-break-even gap. The only unflagged leg is Nico Collins Receptions Under 5.5 (0.7x shield).")
A(table(lists["nfl"]["props50"]["rows"], 6))
A("")
A("### All 100 — 10 legs (full list)")
A(table(lists["nfl"]["all100"]["rows"], 10))
A("")
A("### Alt 50 — 45 Kalshi game-line rungs (top 15)")
A("These are IND@HOU spread and total alts, not player-prop X+ strikes. Model % sits near 50% while Kalshi asks are much higher; do not stack them.")
A(table(lists["nfl"]["alt50"]["rows"]))
A("")
A("## NHL — 12 games")
A("BUF@WSH, LAK@TOR, MTL@CAR, NYI@WPG, PHI@OTT, STL@PIT at 4:00 PM PT; EDM@TBL at 4:30; CBJ@CHI and MIN@CGY at 5:00; ANA@COL at 6:00; VAN@SEA at 6:40; DAL@VGK at 7:00.")
A("")
A("### Props 50 — 50 Dabble legs (top 15)")
A("Almost all of these carry shields (0.9x / 0.7x / 0.6x / 0.5x). #1 and #3 are ⚠ check. Alexandre Texier, Victor Hedman, Dmitri Voronkov, and Colton Dach are Day-To-Day.")
A(table(lists["nhl"]["props50"]["rows"]))
A("")
A("### All 100 — 100 legs (top 15)")
A("The top 15 match the Props 50 board.")
A(table(lists["nhl"]["all100"]["rows"]))
A("")
A("### Alt 50 — empty")
A("No diagnostic NHL Alt 50 candidates after eligibility filters (0 candidates, 0 verified). Official NHL Alt 50 was also empty.")
A("")
A("Paper only — no Kalshi order is being placed.")

text = "\n".join(msg) + "\n"
(DEST / "MESSAGE.md").write_text(text)
(DEST / "official_status.txt").write_text(
    "Official certified Props 50 / All 100 / Alt 50 were empty on 2026-11-19.\n"
    "Alt 50 official (1:40 PM PT): live-verified 150 Kalshi YES contracts, 0 certified rows "
    "(925 candidates, 775 dropped as not verified below cutoff).\n"
    "Props official frozen v1 from 8:25-8:28 AM PT was empty (missing scheduled-pregame Dabble pool); "
    "official reruns at 1:37-1:39 PM PT still 0 certified rows.\n"
    "Yesterday grade: 0 legs because official lists were empty.\n"
)
print("MESSAGE.md lines", text.count("\n"), "chars", len(text))
print("--- preview ---")
print("\n".join(text.splitlines()[:60]))
print("--- nfl props ---")
idx = text.index("## NFL")
print(text[idx:idx+2200])
print("--- nhl props head ---")
idx = text.index("## NHL")
print(text[idx:idx+2200])
