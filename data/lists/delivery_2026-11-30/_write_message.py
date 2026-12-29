#!/usr/bin/env python3
import json, collections, math
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
DIAG = Path("/workspace/master-betting/data/lists/diagnostic")
DELIV = Path("/workspace/master-betting/data/lists/delivery_2026-11-30")
DATE = "2026-11-30"
ROOT = Path("/workspace/master-betting")


def load(kind, sport):
    p = DIAG / f"{kind}_{sport}_{DATE}.json"
    if not p.exists():
        return None
    return json.loads(p.read_text())


def iso_pt(s):
    if not s:
        return None
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(PT)


def fmt_time(dt):
    if dt is None:
        return "unknown"
    h = dt.strftime("%I:%M").lstrip("0")
    ampm = dt.strftime("%p")
    return f"{h} {ampm} PT"


def pct(p, digits=1):
    if p is None:
        return "—"
    return f"{p * 100:.{digits}f}%"


def model_p(r):
    for k in ("model_prob", "hit_prob"):
        v = r.get(k)
        if isinstance(v, (int, float)):
            return float(v)
    return None


def ask_frac(r):
    if isinstance(r.get("ask"), (int, float)):
        v = float(r["ask"])
        return v if v <= 1.5 else v / 100.0
    if isinstance(r.get("yes_ask"), (int, float)):
        v = float(r["yes_ask"])
        return v / 100.0 if v > 1.5 else v
    if isinstance(r.get("implied"), (int, float)):
        v = float(r["implied"])
        return v if v <= 1.5 else v / 100.0
    return None


def is_check(r):
    if r.get("check") is True:
        return True
    flags = r.get("flags") or []
    return any(isinstance(f, str) and "check" in f.lower() for f in flags)


def injury_tag(r):
    st = r.get("injury_status")
    flags = r.get("flags") or []
    flag_inj = [f for f in flags if isinstance(f, str) and f.lower().startswith("injury:")]
    raw = None
    skip = {"available", "active", "not listed", "not designated", "none"}
    if isinstance(st, str) and st.strip() and st.strip().lower() not in skip:
        raw = st.strip()
    elif flag_inj:
        raw = flag_inj[0].split(":", 1)[-1].strip()
        if raw.lower() in skip:
            raw = None
    if not raw:
        return ""
    low = raw.lower()
    if low in {"day-to-day", "day to day", "dtd"}:
        return " (DTD)"
    if low in {"questionable", "q"}:
        return " (Q)"
    if low in {"out"}:
        return " (OUT)"
    if low in {"doubtful"}:
        return " (D)"
    return f" ({raw})"


def who(r):
    return (r.get("who") or r.get("player") or "").strip()


PRETTY = {
    "PROP:player_rebounds": "Rebounds",
    "PROP:player_points": "Points",
    "PROP:player_assists": "Assists",
    "PROP:player_threes": "Threes",
    "PROP:player_steals": "Steals",
    "PROP:player_blocks": "Blocks",
    "PROP:player_pra": "Pts+Reb+Ast",
    "PROP:player_pr": "Pts+Reb",
    "PROP:player_pa": "Pts+Ast",
    "PROP:player_ra": "Reb+Ast",
    "PROP:player_rush_yds": "Rush Yds",
    "PROP:player_pass_yds": "Pass Yds",
    "PROP:player_pass_tds": "Pass Tds",
    "PROP:player_reception_yds": "Reception Yds",
    "PROP:player_receptions": "Receptions",
    "PROP:player_rush_rec_yds": "Rush+Rec Yds",
    "PROP:player_anytime_td": "Anytime TD",
    "PROP:player_goals": "Goals",
    "PROP:player_shots": "Shots",
    "PROP:player_saves": "Saves",
}


def market_line(r, kind):
    side = r.get("side_text")
    market = r.get("market") or ""
    label = r.get("market_label") or ""
    sel = (r.get("selection") or "").lower()
    line = r.get("line")
    name = who(r)
    if side and kind != "alt50":
        return f"{label} {side}".strip()
    if market == "TOTAL" or (not label and name == "Total"):
        side_word = "Over" if sel == "over" else "Under" if sel == "under" else sel
        return f"{side_word} {line}".strip()
    if market in {"SPREAD", "MONEYLINE"}:
        if line is None or market == "MONEYLINE":
            return "Moneyline" if market == "MONEYLINE" else "Spread"
        lf = float(line)
        s = f"{lf:+.1f}" if lf != int(lf) else f"{int(lf):+d}"
        return s
    lab = label or PRETTY.get(market, market.replace("PROP:player_", "").replace("_", " ").title())
    if kind == "alt50" or (r.get("venue") == "Kalshi" and sel == "over" and line is not None and not side):
        try:
            if sel == "over":
                n = int(math.floor(float(line) + 1e-9)) + 1
                if kind == "alt50":
                    return f"{n}+ {lab} (YES)"
                return f"{lab} {n}+ (YES)"
        except Exception:
            pass
    if side:
        return f"{lab} {side}".strip()
    side_word = "Over" if sel == "over" else "Under" if sel == "under" else (sel or "")
    return f"{lab} {side_word} {line}".strip()


def venue_price(r):
    venue = r.get("venue") or ""
    pt = r.get("price_text") or ""
    mult = r.get("dabble_multiplier")
    if venue.lower().startswith("dabble"):
        if isinstance(mult, (int, float)):
            mx = "1x" if float(mult) == 1 else f"{mult:g}x"
            return f"Dabble pick'em · {mx}"
        return "Dabble pick'em"
    if venue.lower().startswith("kalshi"):
        if pt and "¢" in str(pt):
            return f"Kalshi {pt}"
        ask = r.get("yes_ask")
        if isinstance(ask, (int, float)):
            return f"Kalshi {int(round(ask))}¢"
        a = r.get("ask")
        if isinstance(a, (int, float)):
            cents = int(round(a * 100)) if a <= 1.5 else int(round(a))
            return f"Kalshi {cents}¢"
        return "Kalshi"
    if venue and pt:
        return f"{venue} {pt}"
    return venue or pt or "—"


def game_time(r):
    g = r.get("game") or ""
    t = r.get("start_pt") or ""
    if g and t:
        t = t.replace(" America/Los_Angeles", "").replace(" PST", "").replace(" PDT", "")
        return f"{g} · {t}"
    return g or t


ABBR = {
    "Atlanta Falcons": "ATL", "Minnesota Vikings": "MIN",
    "Baltimore Ravens": "BAL", "Houston Texans": "HOU",
    "New Orleans Saints": "NO", "Cincinnati Bengals": "CIN",
    "New York Giants": "NYG", "Indianapolis Colts": "IND",
    "New York Jets": "NYJ", "Miami Dolphins": "MIA",
    "Tennessee Titans": "TEN", "Jacksonville Jaguars": "JAX",
    "New England Patriots": "NE", "Los Angeles Chargers": "LAC",
    "Washington Commanders": "WSH", "Arizona Cardinals": "ARI",
    "Seattle Seahawks": "SEA", "San Francisco 49ers": "SF",
    "Las Vegas Raiders": "LV", "Cleveland Browns": "CLE",
    "Miami Heat": "MIA", "Cleveland Cavaliers": "CLE",
    "Boston Celtics": "BOS", "San Antonio Spurs": "SAS",
    "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
    "New Orleans Pelicans": "NOP", "Portland Trail Blazers": "POR",
    "LA Clippers": "LAC", "Los Angeles Clippers": "LAC", "Golden State Warriors": "GSW",
    "Minnesota Timberwolves": "MIN", "Sacramento Kings": "SAC",
    "Minnesota Wild": "MIN", "Chicago Blackhawks": "CHI",
    "Detroit Pistons": "DET", "Philadelphia 76ers": "PHI",
    "New York Knicks": "NYK", "Brooklyn Nets": "BKN",
    "Chicago Bulls": "CHI", "Charlotte Hornets": "CHA",
    "Orlando Magic": "ORL", "Atlanta Hawks": "ATL",
    "Milwaukee Bucks": "MIL", "Indiana Pacers": "IND",
    "Toronto Raptors": "TOR", "Washington Wizards": "WSH",
    "Oklahoma City Thunder": "OKC", "Dallas Mavericks": "DAL",
    "Houston Rockets": "HOU", "San Antonio Spurs": "SAS",
    "Denver Nuggets": "DEN", "Utah Jazz": "UTA",
    "Phoenix Suns": "PHX", "Los Angeles Lakers": "LAL",
    "Dallas Stars": "DAL", "Colorado Avalanche": "COL",
    "Winnipeg Jets": "WPG", "Kansas City Chiefs": "KC",
    "Buffalo Bills": "BUF", "Green Bay Packers": "GB",
    "Detroit Lions": "DET", "Philadelphia Eagles": "PHI",
    "Dallas Cowboys": "DAL", "Chicago Bears": "CHI",
    "Tampa Bay Buccaneers": "TB", "Carolina Panthers": "CAR",
    "Ottawa Senators": "OTT", "Nashville Predators": "NSH",
    "Carolina Hurricanes": "CAR", "New York Rangers": "NYR",
    "Columbus Blue Jackets": "CBJ", "Pittsburgh Penguins": "PIT",
    "Philadelphia Flyers": "PHI", "Toronto Maple Leafs": "TOR",
    "Montreal Canadiens": "MTL", "Utah Mammoth": "UTA",
    "Utah Hockey Club": "UTA", "New Jersey Devils": "NJD",
    "Boston Bruins": "BOS", "Buffalo Sabres": "BUF",
    "Florida Panthers": "FLA", "Tampa Bay Lightning": "TBL",
    "Washington Capitals": "WSH", "New York Islanders": "NYI",
    "Detroit Red Wings": "DET", "St. Louis Blues": "STL",
    "Colorado Avalanche": "COL", "Vegas Golden Knights": "VGK",
    "Edmonton Oilers": "EDM", "Calgary Flames": "CGY",
    "Vancouver Canucks": "VAN", "Seattle Kraken": "SEA",
    "Anaheim Ducks": "ANA", "Los Angeles Kings": "LAK",
    "San Jose Sharks": "SJS",

    "Pittsburgh Steelers": "PIT", "Denver Broncos": "DEN",
}


def parse_game(game):
    if " @ " in (game or ""):
        away, home = game.split(" @ ", 1)
        return away.strip(), home.strip()
    return None, None


def short_game(game):
    away, home = parse_game(game)
    if away and home:
        return f"{ABBR.get(away, away)} @ {ABBR.get(home, home)}"
    return game


def unique_games(rows):
    seen = collections.OrderedDict()
    for r in rows:
        g = r.get("game")
        if not g:
            continue
        if g not in seen:
            seen[g] = {
                "game": g,
                "start_pt": r.get("start_pt") or "",
                "start_utc": r.get("start_utc"),
                "short": short_game(g),
            }
        else:
            if r.get("start_pt") and not seen[g]["start_pt"]:
                seen[g]["start_pt"] = r.get("start_pt")
            if r.get("start_utc") and not seen[g]["start_utc"]:
                seen[g]["start_utc"] = r.get("start_utc")
    games = list(seen.values())

    def sort_key(x):
        if x.get("start_utc"):
            try:
                return iso_pt(x["start_utc"]) or datetime.max.replace(tzinfo=PT)
            except Exception:
                pass
        return datetime.max.replace(tzinfo=PT)

    games.sort(key=lambda x: (sort_key(x), x["game"]))
    return games


def slate_line(games):
    parts = []
    for g in games:
        t = (g["start_pt"] or "").replace(" PT", "")
        parts.append(f"{g['short']} {t} PT" if t else g["short"])
    return "; ".join(parts)


def table_rows(rows, kind, n=15):
    lines = [
        "| # | Game / time PT | Player / team | Market / line | Venue / price | Model % |",
        "|---|---|---|---|---|---|",
    ]
    for r in rows[:n]:
        name = who(r) + injury_tag(r)
        if kind == "alt50" and (r.get("market") == "TOTAL" or who(r) == "Total"):
            name = "Total"
        mp = model_p(r)
        chk = " ⚠ check" if is_check(r) else ""
        lines.append(
            f"| {r.get('rank') or ''} | {game_time(r)} | {name} | {market_line(r, kind)} | {venue_price(r)} | {pct(mp)}{chk} |"
        )
    return "\n".join(lines)


def injured_top15_note(rows):
    notes = []
    seen = set()
    for r in rows[:15]:
        tag = injury_tag(r)
        if not tag:
            continue
        n = f"{who(r)}{tag} is #{r.get('rank')}"
        if n not in seen:
            seen.add(n)
            notes.append(n)
    return notes


def check_mentions(sport, lists):
    items = []
    for kind, label in (("props50", "Props 50"), ("all100", "All 100"), ("alt50", "Alt 50")):
        d = lists.get(kind)
        if not d:
            continue
        for r in d.get("rows") or []:
            if is_check(r):
                items.append(f"{sport} {label} #{r.get('rank')} {who(r)} ({pct(model_p(r))})")
    return items


def dabble_mult_counts(rows):
    c = collections.Counter()
    for r in rows:
        m = r.get("dabble_multiplier")
        if isinstance(m, (int, float)):
            c[m] += 1
    return c


def format_mult_counts(c):
    return ", ".join(f"{c[m]} at {m:g}x" for m in sorted(c))


def kalshi_vs_model(rows):
    n = 0
    n_ge = 0
    exceptions = []
    for r in rows:
        if (r.get("venue") or "").lower() != "kalshi":
            continue
        mp = model_p(r)
        ask = ask_frac(r)
        if mp is None or ask is None:
            continue
        n += 1
        if ask + 1e-12 >= mp:
            n_ge += 1
        else:
            exceptions.append(r)
    return n, n_ge, exceptions


def exc_phrase(r, kind):
    name = who(r) + injury_tag(r)
    ml = market_line(r, kind)
    vp = venue_price(r)
    ask_s = vp.replace("Kalshi ", "") if "Kalshi" in vp else vp
    return f"{name} {ml} at {ask_s} vs Model {pct(model_p(r))}"


def main():
    sports = ["nba", "nfl", "nhl"]
    kinds = ["props50", "all100", "alt50"]
    data = {s: {k: load(k, s) for k in kinds} for s in sports}

    games = {}
    for s in sports:
        rows = []
        for k in kinds:
            d = data[s][k]
            if d:
                rows.extend(d.get("rows") or [])
        games[s] = unique_games(rows)

    # Fill in scheduled events missing from list rows (e.g. already-final games, empty lists).
    def load_events():
        import sqlite3
        PT = ZoneInfo("America/Los_Angeles")
        con = sqlite3.connect("file:/workspace/master-betting/data/master.db?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        start = datetime(2026, 11, 30, 0, 0, tzinfo=PT).astimezone(timezone.utc).isoformat()
        end = datetime(2026, 12, 1, 0, 0, tzinfo=PT).astimezone(timezone.utc).isoformat()
        ev = list(con.execute(
            "SELECT league, start_utc, home, away, status, completed, home_score, away_score FROM events WHERE start_utc>=? AND start_utc<? ORDER BY start_utc",
            (start, end),
        ))
        con.close()
        return ev

    finished_notes = []
    try:
        evs = load_events()
    except Exception:
        evs = []
    ev_games = {s: [] for s in sports}
    for e in evs:
        s = (e["league"] or "").lower()
        if s not in ev_games:
            continue
        game = f"{e['away']} @ {e['home']}"
        st = iso_pt(e["start_utc"])
        start_pt = (fmt_time(st) if st else "")
        ev_games[s].append({
            "game": game,
            "start_pt": start_pt,
            "start_utc": e["start_utc"],
            "short": short_game(game),
            "completed": bool(e["completed"]),
            "status": e["status"],
            "away_score": e["away_score"],
            "home_score": e["home_score"],
        })
        if e["completed"]:
            as_, hs = e["away_score"], e["home_score"]
            score = f"{short_game(game)} already final {as_}–{hs}" if as_ is not None else f"{short_game(game)} already final"
            finished_notes.append(score)
    for s in sports:
        if ev_games[s]:
            games[s] = ev_games[s]

    diag_times = []
    for s in sports:
        for k in kinds:
            d = data[s][k]
            if d and d.get("generated_at"):
                t = iso_pt(d["generated_at"])
                if t:
                    diag_times.append(t)
    diag_start = min(diag_times)
    diag_end = max(diag_times)

    pred_meta = {}
    files = {
        "nba": "data/predictions/nba_2026-11-30.json",
        "nhl": "data/predictions/nhl_2026-11-30.json",
        "nfl": "data/predictions/nfl_2026-11-30_v4.json",
    }
    for sport, fname in files.items():
        meta = json.loads((ROOT / fname).read_text())
        pred_meta[sport] = {
            "generated": iso_pt(meta.get("generated")),
            "injuries_asof": iso_pt(meta.get("injuries_asof")) if meta.get("injuries_asof") else None,
            "n_players": len(meta.get("players") or {}),
            "model_version": meta.get("model_version"),
        }

    lines = []
    lines.append("# Today's top bets — Monday, Nov 30, 2026 (America/Los_Angeles)")
    lines.append("")
    lines.append(
        "The official certified Props 50, All 100 and Alt 50 lists are empty again because the selected-policy registry certified 0 legs. "
        "Official lists ran 1:31–1:35 PM PT (Props 50 / All 100) and official Alt 50 ran 1:35–1:37 PM PT "
        "(1,537 candidates, 150 verified, 1,387 below cutoff, 0 certified). "
        f"I rebuilt uncertified diagnostic lists at {fmt_time(diag_start).replace(' PT', '')}–{fmt_time(diag_end)} "
        "after the recorder's latest price capture (NBA/NHL quotes as of about 1:30–1:43 PM PT; NFL Dabble quotes last captured at 11:02 AM PT and were dropped as older than 2 hours). "
        "What follows are **uncertified diagnostic lists**: paper only, not proven edge, ordered by Model % from most to least likely. No bets were placed."
    )
    lines.append("")

    n_nba, n_nfl, n_nhl = len(games["nba"]), len(games["nfl"]), len(games["nhl"])
    firsts = []
    for s in ("nfl", "nhl", "nba"):
        gs = games[s]
        if gs and gs[0].get("start_utc"):
            firsts.append((iso_pt(gs[0]["start_utc"]), gs[0]))
    firsts = [x for x in firsts if x[0]]
    firsts.sort(key=lambda x: x[0])
    first = firsts[0][1] if firsts else None
    slate = (
        f"**Slate:** {n_nba} NBA game{'s' if n_nba != 1 else ''}, "
        f"{n_nfl} NFL game{'s' if n_nfl != 1 else ''}, and "
        f"{n_nhl} NHL game{'s' if n_nhl != 1 else ''}."
    )
    if first:
        slate += f" First tip is {first['short']} at {first['start_pt']}."
    if finished_notes:
        slate += " Already finished: " + "; ".join(finished_notes) + "."
    lines.append(slate)
    lines.append("")
    lines.append("**Yesterday (Sun Nov 29):** the official lists were empty, so the grade job graded 0 legs.")
    lines.append("")
    lines.append("**Read these with the lists:**")
    lines.append("- **⚠ check** rows are big-gap legs. They stay unproven until a gap band passes its go rule (N≥200, hit-rate CI above break-even).")

    all_checks = []
    for s, S in (("nba", "NBA"), ("nfl", "NFL"), ("nhl", "NHL")):
        all_checks.extend(check_mentions(S, data[s]))
    if all_checks:
        lines.append("  Today's ⚠ check rows: " + "; ".join(all_checks) + ".")
    else:
        lines.append("  No ⚠ check rows on today's diagnostic lists.")

    lines.append("- **Alt 50 and soft Kalshi YES alts:** Kalshi usually prices these near-certain legs at or above our Model %, so stacking them into big parlays loses money by our numbers.")

    for s, S in (("nba", "NBA"), ("nfl", "NFL"), ("nhl", "NHL")):
        for kind, label in (("alt50", "Alt 50"), ("all100", "All 100")):
            d = data[s][kind]
            rows = (d.get("rows") or []) if d else []
            if not rows:
                continue
            n, n_ge, excs = kalshi_vs_model(rows)
            if n == 0:
                continue
            n_all = len(rows)
            if kind == "all100":
                if n == n_all:
                    intro = f"  - {S} {label} is all Kalshi YES alts today, and {n_ge} of {n} asks are at or above Model %"
                else:
                    intro = f"  - {S} {label} has {n} Kalshi legs; {n_ge} of {n} asks are at or above Model %"
            else:
                intro = f"  - {S} {label}: {n_ge} of {n} asks are at or above Model %"
            if excs:
                phrases = [exc_phrase(r, kind) for r in excs[:12]]
                more = f" (and {len(excs) - 12} more)" if len(excs) > 12 else ""
                lines.append(intro + ". Exceptions (ask below Model %): " + "; ".join(phrases) + more + ".")
            else:
                lines.append(intro + ". No exceptions — every Kalshi ask is at or above Model %.")
            if kind == "alt50" and s == "nfl" and rows:
                mps = [model_p(r) for r in rows if model_p(r) is not None]
                if mps:
                    lo, hi = min(mps), max(mps)
                    uncal_n = sum(
                        1
                        for r in rows
                        if r.get("uncalibrated") or "UNCALIBRATED" in (r.get("flags") or [])
                    )
                    extra = f"    Model % on these {S} {label} legs is only about {pct(lo)}–{pct(hi)}"
                    if uncal_n:
                        extra += f", and {uncal_n} of {len(rows)} legs carry an UNCALIBRATED flag"
                    extra += ", so cheap far-alts priced much higher than Model % are not high-confidence edges by our numbers."
                    lines.append(extra)

    if not (data["nhl"]["alt50"] and data["nhl"]["alt50"].get("rows")):
        lines.append("  - NHL Alt 50 is empty (0 candidates).")

    lines.append("- **Dabble multipliers:** 1.0x is standard; 0.9x, 0.7x and 0.6x are reductions (shields); 1.1x+ is a boost. These values are inferred from the board's reference partners, not read off live app badges.")
    mult_bits = []
    for s, S in (("nba", "NBA"), ("nfl", "NFL"), ("nhl", "NHL")):
        d = data[s]["props50"]
        rows = (d.get("rows") or []) if d else []
        c = dabble_mult_counts(rows)
        if c:
            mult_bits.append(f"{S} Props 50: {format_mult_counts(c)}")
    if mult_bits:
        lines.append("  " + ". ".join(mult_bits) + ".")

    len_bits = []
    for s, S in (("nba", "NBA"), ("nfl", "NFL"), ("nhl", "NHL")):
        bits = []
        for kind, label in (("props50", "Props 50"), ("all100", "All 100"), ("alt50", "Alt 50")):
            d = data[s][kind]
            n = len(d.get("rows") or []) if d else 0
            if n == 0:
                bits.append(f"{label} is empty")
            elif n == 50 and kind in {"props50", "alt50"}:
                bits.append(f"{label} is a full 50")
            elif n == 100 and kind == "all100":
                bits.append(f"{label} is a full 100")
            else:
                bits.append(f"{label} has {n} legs")
        len_bits.append(f"{S}: " + "; ".join(bits))
    lines.append("- **List lengths:** " + ". ".join(len_bits) + ".")

    pred_bits = []
    for s, S in (("nba", "NBA"), ("nhl", "NHL"), ("nfl", "NFL")):
        g = pred_meta[s]["generated"]
        if g:
            pred_bits.append(f"{S} {fmt_time(g)}")
    lines.append(
        "- **Data freshness:** projections were generated last night at "
        + (", ".join(pred_bits) if pred_bits else "unknown")
        + ". Kalshi/Dabble quotes used on the diagnostic lists are as of about 1:30–1:43 PM PT, except NFL Dabble (last capture 11:02 AM PT, older than the 2-hour freshness gate, so NFL Props 50 is empty). "
        "Official Alt 50 live-verify passed 150 of 1,537 candidates (the rest were below the cutoff); the official certified list stayed empty. The diagnostic Alt 50 below uses the captured ladder prices."
    )
    lines.append("- Full lists are attached, and the /top50 page at :8787 is refreshed (sport tabs, Props 50 / All 100 / Alt 50, parlay helper). Because the official certified snapshots are still empty, the page may not show these diagnostic rows — use the attached files for the lists below.")
    lines.append("")

    for s, S in (("nfl", "NFL"), ("nba", "NBA"), ("nhl", "NHL")):
        gs = games[s]
        if not gs and all(len((data[s][k] or {}).get("rows") or []) == 0 for k in kinds):
            continue
        ng = len(gs)
        lines.append(f"## {S} — {ng} game{'s' if ng != 1 else ''}")
        lines.append(slate_line(gs) + ".")
        lines.append("")
        for kind, label in (("props50", "Props 50"), ("all100", "All 100"), ("alt50", "Alt 50")):
            d = data[s][kind]
            rows = (d.get("rows") or []) if d else []
            n = len(rows)
            if n == 0:
                lines.append(f"### {label} — empty")
                if kind == "alt50" and s == "nhl":
                    lines.append("No diagnostic Alt 50 candidates for today's NHL games.")
                elif kind == "props50" and s == "nfl":
                    lines.append("Empty because all 141 Dabble candidates failed the freshness/eligibility gates: 57 quotes older than 2 hours (last NFL Dabble capture was 11:02 AM PT; the recorder's next scheduled NFL capture is T-2h at 3:15 PM PT), 53 with no Dabble line at this strike, and 31 with a stale strike. DraftKings and Kalshi NFL quotes were fresh as of about 1:31 PM PT, which is why All 100 still has 10 Kalshi legs.")
                lines.append("")
                continue
            topn = min(15, n)
            title = f"### {label} — {n} legs" + (f" (top {topn})" if n > 15 else " (all)")
            lines.append(title)
            inj = injured_top15_note(rows)
            if inj:
                lines.append("; ".join(inj) + ".")
            lines.append(table_rows(rows, kind, n=topn))
            lines.append("")

    kind_label = {"props50": "Props50", "all100": "All100", "alt50": "Alt50"}
    kind_pretty = {"props50": "Props 50", "all100": "All 100", "alt50": "Alt 50"}
    for s, S in (("nba", "NBA"), ("nfl", "NFL"), ("nhl", "NHL")):
        for kind in kinds:
            d = data[s][kind]
            rows = (d.get("rows") or []) if d else []
            parts = [f"# {S} {kind_pretty[kind]} — {DATE}", ""]
            if not rows:
                if kind == "props50" and s == "nfl":
                    parts.append("Empty: NFL Dabble quotes were last captured at 11:02 AM PT and failed the 2-hour freshness gate (141 candidates excluded).")
                elif kind == "alt50" and s == "nhl":
                    parts.append("Empty: no diagnostic Alt 50 candidates for today's NHL games.")
                else:
                    parts.append("Empty.")
                parts.append("")
            else:
                parts.append(f"Uncertified diagnostic list, paper only, not proven edge. {len(rows)} legs, ordered by Model %.")
                parts.append("")
                parts.append(table_rows(rows, kind, n=len(rows)))
                parts.append("")
            (DELIV / f"{S}_{kind_label[kind]}_{DATE}.md").write_text("
".join(parts))
            src = DIAG / f"{kind}_{s}_{DATE}.md"
            if src.exists():
                (DELIV / f"{kind}_{s}_{DATE}.md").write_text(src.read_text())

    text = "\n".join(lines).rstrip() + "\n"
    (DELIV / "MESSAGE.md").write_text(text)

    full_parts = [
        "# Today's top bets — full lists — Monday, Nov 30, 2026\n",
        "Uncertified diagnostic lists, paper only, not proven edge. Official certified snapshots were empty.\n",
    ]
    for s, S in (("nfl", "NFL"), ("nba", "NBA"), ("nhl", "NHL")):
        full_parts.append(f"\n## {S}\n")
        for kind, label in (("props50", "Props50"), ("all100", "All100"), ("alt50", "Alt50")):
            pretty = {"props50": "Props 50", "all100": "All 100", "alt50": "Alt 50"}[kind]
            p = DELIV / f"{S}_{label}_{DATE}.md"
            if p.exists():
                full_parts.append(f"\n### {S} {pretty}\n")
                full_parts.append(p.read_text().rstrip() + "\n")
    (DELIV / f"Top_bets_full_lists_{DATE}.md").write_text("".join(full_parts))

    status = (
        "Official certified Props 50 / All 100 / Alt 50 were empty on 2026-11-30.\n"
        "Official both ran 1:31–1:35 PM PT: 0 certified rows (frozen Props 50 files wrote rerenders; All 100 not frozen).\n"
        "Official Alt 50 all-sport 1:35–1:37 PM PT: 1,537 candidates / 150 verified / 1,387 below cutoff / 0 certified.\n"
        "Yesterday grade: 0 legs because official lists were empty on Nov 29.\n"
        "Diagnostic counts (1:37–1:43 PM PT): NBA props 42, all 70, alt 50; NFL props 0, all 10, alt 44; NHL props 30, all 50, alt 0.\n"
        "Projections from last night (NBA/NHL ~6:11 PM PT Nov 29; NFL v4 ~6:13 PM PT Nov 29). Quotes as of ~1:30–1:43 PM PT except NFL Dabble (11:02 AM PT).\n"
        "Streamlit publish succeeded (commit 87ae284).\n"
    )
    (DELIV / "official_status.txt").write_text(status)
    print("WROTE", DELIV / "MESSAGE.md", "bytes", len(text), "lines", text.count(chr(10)) + 1)


if __name__ == "__main__":
    main()
