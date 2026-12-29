#!/usr/bin/env python3
import json, shutil
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone, timedelta

PT = timezone(timedelta(hours=-8))  # America/Los_Angeles PST on Dec 2
date = "2026-12-02"
diag = Path("data/lists/diagnostic")
out = Path("data/lists/delivery_2026-12-02")
if out.exists():
    shutil.rmtree(out)
out.mkdir(parents=True)


def load(name):
    p = diag / f"{name}_{date}.json"
    if not p.exists():
        return None
    return json.loads(p.read_text())


def injury_tag(status):
    if not status:
        return ""
    sl = str(status).lower()
    if sl in ("available", "none", "act", "active", "not listed"):
        return ""
    if "questionable" in sl:
        return "Q"
    if "day-to-day" in sl or sl in ("dtd", "day to day"):
        return "DTD"
    if sl == "out" or sl.startswith("out"):
        return "O"
    if "doubtful" in sl:
        return "D"
    if "probable" in sl:
        return "P"
    return str(status)


def who_label(r):
    who = r.get("who") or r.get("player") or ""
    tag = injury_tag(r.get("injury_status"))
    return f"{who} ({tag})" if tag else who


def market_line(r):
    if r.get("strike"):
        return r["strike"]
    label = r.get("market_label") or r.get("market") or ""
    side = r.get("side_text") or ""
    if side:
        return f"{label} {side}".strip()
    sel = (r.get("selection") or "").title()
    line = r.get("line")
    return f"{label} {sel} {line}".strip()


def venue_price(r):
    venue = r.get("venue") or ""
    if venue.lower() == "dabble":
        mult = r.get("dabble_multiplier")
        extra = f" · {mult:g}x" if isinstance(mult, (int, float)) else ""
        return f"Dabble pick'em{extra}"
    if venue.lower() == "kalshi":
        pt = r.get("price_text")
        if pt:
            return f"Kalshi {pt}"
        ask = r.get("yes_ask")
        if ask is not None:
            if ask > 1.5:
                return f"Kalshi {ask:g}¢"
            return f"Kalshi {ask * 100:g}¢"
        vp = r.get("venue_price")
        if isinstance(vp, (int, float)) and 0 < vp <= 1:
            return f"Kalshi {vp * 100:g}¢"
        return "Kalshi"
    pt = r.get("price_text")
    return f"{venue} {pt}".strip() if pt else venue


def model_pct(r):
    p = r.get("hit_prob")
    if p is None:
        p = r.get("model_prob")
    if p is None:
        return "—"
    return f"{p * 100:.1f}%"


def game_time(r):
    g = r.get("game") or ""
    t = r.get("start_pt") or ""
    return f"{g} · {t}" if t else g


def md_table(rows, limit=None):
    use = rows if limit is None else rows[:limit]
    lines = [
        "| # | Game / time PT | Player / team | Market / line | Venue / price | Model % |",
        "|---|---|---|---|---|---|",
    ]
    for r in use:
        lines.append(
            f"| {r.get('rank') or ''} | {game_time(r)} | {who_label(r)} | {market_line(r)} | {venue_price(r)} | {model_pct(r)} |"
        )
    return "\n".join(lines) + "\n"


def check_rows(rows):
    found = []
    for r in rows:
        if r.get("check") or (isinstance(r.get("gap"), (int, float)) and r["gap"] >= 0.10):
            found.append(r)
    return found


def ask_vs_model(rows):
    at = 0
    below = []
    kal = []
    for r in rows:
        if (r.get("venue") or "").lower() != "kalshi":
            continue
        kal.append(r)
        ask = r.get("yes_ask")
        if ask is None:
            ask = r.get("venue_price")
        if not isinstance(ask, (int, float)):
            continue
        ask_p = ask / 100 if ask > 1.5 else ask
        model = r.get("hit_prob")
        if model is None:
            continue
        if ask_p + 1e-12 >= model:
            at += 1
        else:
            below.append((r, ask_p, model))
    return kal, at, below


def below_line(r, ask_p, model):
    return f"{who_label(r)} {market_line(r)} at {ask_p * 100:g}¢ vs Model {model * 100:.1f}%"


lists = {
    "NBA": {
        "props50": load("props50_nba"),
        "all100": load("all100_nba"),
        "alt50": load("alt50_nba"),
    },
    "NHL": {
        "props50": load("props50_nhl"),
        "all100": load("all100_nhl"),
        "alt50": load("alt50_nhl"),
    },
}

from recorder.kalshi_refresh import today_games

all_games = today_games()
start = datetime(2026, 12, 2, 8, 0, tzinfo=timezone.utc)
end = datetime(2026, 12, 3, 8, 0, tzinfo=timezone.utc)
games_by = {"nba": [], "nhl": [], "nfl": []}
for g in all_games:
    su = datetime.fromisoformat(g["start_utc"])
    if start <= su < end:
        games_by[g["league"]].append(g)


def game_short(g):
    t = datetime.fromisoformat(g["start_utc"]).astimezone(PT).strftime("%-I:%M %p PT")
    return f"{g['away_abbr']} @ {g['home_abbr']} {t}"


full_parts = [
    f"# Today's top bets — full lists — {date} (America/Los_Angeles)\n",
    "**UNCERTIFIED — diagnostic, not proven edge. PAPER only.** Official certified lists were empty. Ordered by Model %, most to least likely. No bets were placed.\n",
]

for sport, kinds in lists.items():
    for kind, data in kinds.items():
        rows = (data or {}).get("rows") or []
        title = {"props50": "Props 50", "all100": "All 100", "alt50": "Alt 50"}[kind]
        body_lines = [
            f"# {sport} {title} — {date}\n",
            "**UNCERTIFIED — diagnostic, not proven edge. PAPER only.** Ordered by Model %, most to least likely.\n",
        ]
        if rows:
            body_lines.append(md_table(rows))
        else:
            body_lines.append("Empty.\n")
            if kind == "alt50" and sport == "NHL":
                body_lines.append(
                    "Empty: 0 candidates (NHL Alt 50 only includes mapped Kalshi spread/total alts; no player-prop alts).\n"
                )
        fname = f"{sport}_{title.replace(' ', '')}_{date}.md"
        (out / fname).write_text("\n".join(body_lines))
        full_parts.append(f"## {sport} {title} — {len(rows)} legs\n")
        full_parts.append(md_table(rows) if rows else "Empty.\n")

(out / f"Top_bets_full_lists_{date}.md").write_text("\n".join(full_parts) + "\n")

official_status = (
    "Official certified Props 50 / All 100 / Alt 50 were empty on 2026-12-02.\n"
    "Official both ran 1:33-1:37 PM PT: 0 certified rows (frozen Props 50 files wrote rerenders; All 100 not frozen). "
    "Cause: no certified selected-policy probabilities (registry_rejected).\n"
    "Official Alt 50 all-sport 1:30-1:33 PM PT: 2,145 candidates / 150 verified / 1,995 below cutoff / 0 certified.\n"
    "Yesterday grade: 0 legs because official lists were empty on Dec 1.\n"
    "Diagnostic counts (1:37-1:44 PM PT): NBA props 50, all 100, alt 50; NHL props 18, all 30, alt 0. No NFL games today.\n"
    "Projections from last night (NBA 8:04 PM PT Dec 1; NHL 8:04 PM PT Dec 1). "
    "Quotes as of about 1:30-1:44 PM PT (Dabble latest ~1:36 PM PT; Kalshi All 100 ~1:30 PM PT; Alt 50 live-verified 1:42-1:44 PM PT).\n"
)
(out / "official_status.txt").write_text(official_status)

nba_games = sorted(games_by["nba"], key=lambda g: g["start_utc"])
nhl_games = sorted(games_by["nhl"], key=lambda g: g["start_utc"])
all_today = sorted(nba_games + nhl_games, key=lambda g: g["start_utc"])
first = game_short(all_today[0]) if all_today else "n/a"

check_mentions = []
for sport, kinds in lists.items():
    for kind, data in kinds.items():
        title = {"props50": "Props 50", "all100": "All 100", "alt50": "Alt 50"}[kind]
        for r in check_rows((data or {}).get("rows") or []):
            check_mentions.append(f"{sport} {title} #{r.get('rank')} {who_label(r)} ({model_pct(r)})")


def mult_summary(rows):
    c = Counter(r.get("dabble_multiplier") for r in rows if (r.get("venue") or "").lower() == "dabble")
    if not c:
        return None
    parts = []
    for k in sorted(x for x in c if x is not None):
        parts.append(f"{c[k]} at {k:g}x")
    return ", ".join(parts)


def top_inj_note(rows, n=15):
    notes = []
    seen = set()
    for r in rows[:n]:
        tag = injury_tag(r.get("injury_status"))
        if not tag:
            continue
        key = (r.get("rank"), r.get("who"), tag)
        if key in seen:
            continue
        seen.add(key)
        notes.append(f"{who_label(r)} is #{r.get('rank')}")
    return notes


def ask_note(label, rows):
    kal, at, below = ask_vs_model(rows)
    if not kal:
        return None
    head = f"{label}: {at} of {len(kal)} asks are at or above Model %."
    if below:
        ex = "; ".join(below_line(r, a, m) for r, a, m in below[:12])
        more = f" (and {len(below) - 12} more)" if len(below) > 12 else ""
        head += f" Exceptions (ask below Model %): {ex}{more}."
    else:
        head += " No exceptions."
    return head


nba_alt = lists["NBA"]["alt50"]["rows"]
nba_all = lists["NBA"]["all100"]["rows"]
nhl_all = lists["NHL"]["all100"]["rows"]
nhl_props = lists["NHL"]["props50"]["rows"]
nba_props = lists["NBA"]["props50"]["rows"]

lines = []
lines.append("# Today's top bets — Wednesday, Dec 2, 2026 (America/Los_Angeles)\n")
lines.append(
    "The official certified Props 50, All 100 and Alt 50 lists are empty again because the selected-policy registry certified 0 legs. "
    "Official lists ran 1:33–1:37 PM PT (Props 50 / All 100) and official Alt 50 ran 1:30–1:33 PM PT "
    "(2,145 candidates, 150 verified, 1,995 below cutoff, 0 certified). "
    "I rebuilt uncertified diagnostic lists at 1:37–1:44 PM PT after the recorder's latest price capture "
    "(NBA/NHL quotes as of about 1:30–1:44 PM PT; Dabble as of about 1:36 PM PT; NBA Alt 50 live-verified 1:42–1:44 PM PT). "
    "What follows are **uncertified diagnostic lists**: paper only, not proven edge, ordered by Model % from most to least likely. No bets were placed.\n"
)
lines.append(
    f"**Slate:** {len(nba_games)} NBA games and {len(nhl_games)} NHL games. No NFL games today (KC @ LAR is tomorrow, 5:15 PM PT). "
    f"First tip is {first}.\n"
)
lines.append("**Yesterday (Tue Dec 1):** the official lists were empty, so the grade job graded 0 legs.\n")
lines.append("**Read these with the lists:**")
lines.append("- **⚠ check** rows are big-gap legs. They stay unproven until a gap band passes its go rule (N≥200, hit-rate CI above break-even).")
if check_mentions:
    lines.append("  Today's ⚠ check rows: " + "; ".join(check_mentions) + ".")
else:
    lines.append("  No ⚠ check rows on today's diagnostic lists.")
lines.append("- **Alt 50 and soft Kalshi YES alts:** Kalshi usually prices these near-certain legs at or above our Model %, so stacking them into big parlays loses money by our numbers.")

nhl_all_no_kalshi = bool(nhl_all) and all((r.get("venue") or "").lower() != "kalshi" for r in nhl_all)
for note in [
    ask_note("NBA Alt 50", nba_alt),
    ask_note("NBA All 100", nba_all),
    "NHL All 100 has no Kalshi legs today (all Dabble props)." if nhl_all_no_kalshi else ask_note("NHL All 100", nhl_all),
    "NHL Alt 50 is empty (0 candidates).",
]:
    if note:
        lines.append(f"  - {note}")

lines.append("- **Dabble multipliers:** 1.0x is standard; 0.9x, 0.7x and 0.6x are reductions (shields); 1.1x+ is a boost. These values are inferred from the board's reference partners, not read off live app badges.")
lines.append(f"  NBA Props 50: {mult_summary(nba_props)}. NHL Props 50: {mult_summary(nhl_props)}.")
lines.append(
    f"- **List lengths:** NBA: Props 50 has {len(nba_props)} legs; All 100 has {len(nba_all)} legs; Alt 50 is a full {len(nba_alt)}. "
    f"NHL: Props 50 has {len(nhl_props)} legs; All 100 has {len(nhl_all)} legs; Alt 50 is empty."
)
lines.append(
    "- **Data freshness:** projections were generated last night at NBA 8:04 PM PT and NHL 8:04 PM PT (Dec 1). "
    "Kalshi/Dabble quotes used on the diagnostic lists are as of about 1:30–1:44 PM PT. "
    "Official Alt 50 live-verify passed 150 of 2,145 candidates (the rest were below the cutoff); the official certified list stayed empty. "
    "The diagnostic NBA Alt 50 below uses live-verified Kalshi YES asks from a second verify at 1:42–1:44 PM PT (150 of 2,166 candidates verified)."
)
lines.append(
    "- Full lists are attached, and the /top50 page at :8787 is refreshed (sport tabs, Props 50 / All 100 / Alt 50, parlay helper). "
    "Because the official certified snapshots are still empty, the page may not show these diagnostic rows — use the attached files for the lists below."
)


def sport_section(sport, games, kinds):
    abbrs = "; ".join(game_short(g) for g in games)
    block = [f"\n## {sport} — {len(games)} game{'s' if len(games) != 1 else ''}", abbrs + "."]
    for kind, title in [("props50", "Props 50"), ("all100", "All 100"), ("alt50", "Alt 50")]:
        rows = (kinds[kind] or {}).get("rows") or []
        if not rows:
            if kind == "alt50" and sport == "NHL":
                block.append(f"\n### {title} — empty")
                block.append("Empty: 0 candidates (no mapped Kalshi NHL spread/total alts today).")
            else:
                block.append(f"\n### {title} — empty")
            continue
        n = len(rows)
        inj_notes = top_inj_note(rows, 15)
        if n <= 15:
            head = f"\n### {title} — {n} legs (all)"
        else:
            head = f"\n### {title} — {n} legs (top 15)"
        block.append(head)
        if inj_notes:
            block.append("; ".join(inj_notes) + ".")
        block.append(md_table(rows, 15).rstrip())
    return "\n".join(block) + "\n"


lines.append(sport_section("NBA", nba_games, lists["NBA"]))
lines.append(sport_section("NHL", nhl_games, lists["NHL"]))

msg = "\n".join(lines).rstrip() + "\n"
(out / "MESSAGE.md").write_text(msg)
print("WROTE", out)
for p in sorted(out.iterdir()):
    print(f"  {p.name} {p.stat().st_size}")
print("\n===== MESSAGE.md =====\n")
print(msg)
