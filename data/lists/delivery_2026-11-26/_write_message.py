#!/usr/bin/env python3
import json
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

PT = ZoneInfo("America/Los_Angeles")
date = "2026-11-26"
D = Path("data/lists/delivery_2026-11-26")
D.mkdir(parents=True, exist_ok=True)

def load(kind):
    return json.loads(Path(f"data/lists/diagnostic/{kind}_nfl_{date}.json").read_text())

props = load("props50")
all100 = load("all100")
alt50 = load("alt50")

def model_pct(r):
    p = r.get("model_prob") if r.get("model_prob") is not None else r.get("hit_prob")
    return f"{round(float(p)*100, 1)}%" if p is not None else "—"

def venue_price(r):
    venue = r.get("venue") or ""
    if "Dabble" in str(venue):
        mult = r.get("dabble_multiplier")
        if mult is None:
            return "Dabble pick'em"
        if float(mult).is_integer():
            ms = f"{int(mult)}x"
        else:
            ms = f"{mult:g}x"
        return f"Dabble pick'em · {ms}"
    price = r.get("price_text")
    if price:
        return f"{venue} {price}".replace("  ", " ").strip()
    vp = r.get("venue_price")
    if "Kalshi" in str(venue) and isinstance(vp, (int, float)):
        cents = int(round(float(vp) * 100)) if float(vp) <= 1.5 else int(vp)
        return f"Kalshi {cents}¢"
    return venue or "—"

def who(r):
    name = r.get("who") or r.get("player") or r.get("team") or "—"
    inj = (r.get("injury_status") or "").strip()
    if inj and inj.lower() not in {"active", "act", "", "not designated"}:
        return f"{name} ({inj})"
    return name

def market_line(r):
    mkt = r.get("market_label") or r.get("market") or ""
    if mkt in {"TOTAL", "SPREAD"}:
        mkt = "Total" if mkt == "TOTAL" else "Spread"
    side = r.get("side_text")
    if not side:
        sel = (r.get("selection") or "")
        line = r.get("line")
        if str(mkt).lower() == "total" and line is not None:
            side = f"{sel.title()} {line}".strip()
        elif str(mkt).lower() == "spread" and line is not None:
            side = f"{who(r)} {line}"
        else:
            side = sel
    if (r.get("market") or "").upper() == "SPREAD":
        return side or mkt
    if (r.get("market") or "").upper() == "TOTAL":
        return side
    return f"{mkt} {side}".strip()

def game_time(r):
    game = r.get("game") or "Kansas City Chiefs @ Buffalo Bills"
    start = r.get("start_pt") or "5:20 PM PT"
    sp = str(start)
    if "T" in sp:
        try:
            dt = datetime.fromisoformat(sp.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=PT)
            start = dt.astimezone(PT).strftime("%-I:%M %p PT")
        except Exception:
            start = "5:20 PM PT"
    elif "PT" not in sp:
        start = f"{sp} PT" if sp else "5:20 PM PT"
    return f"{game} · {start}"

def check_tag(r):
    return " ⚠ check" if r.get("check") else ""

def table(rows, limit=None):
    use = rows if limit is None else rows[:limit]
    lines = [
        "| # | Game / time PT | Player / team | Market / line | Venue / price | Model % |",
        "|---|---|---|---|---|---|",
    ]
    for r in use:
        lines.append(
            "| {rank} | {game} | {who} | {mkt} | {venue} | {model}{chk} |".format(
                rank=r.get("rank"),
                game=game_time(r),
                who=who(r),
                mkt=market_line(r),
                venue=venue_price(r),
                model=model_pct(r),
                chk=check_tag(r),
            )
        )
    return "\n".join(lines)

def write_list(title, data, fname):
    rows = data["rows"]
    generated = data.get("generated_at")
    try:
        gen = datetime.fromisoformat(generated.replace("Z", "+00:00")).astimezone(PT).strftime("%-I:%M %p PT")
    except Exception:
        gen = "1:43 PM PT"
    body = (
        f"# {title} — {date}\n\n"
        "**UNCERTIFIED — diagnostic, not proven edge.** PAPER only. Not a certified selected-policy list. Most to least likely by Model %.\n\n"
        f"Generated {gen} · {len(rows)} rows · Kansas City Chiefs @ Buffalo Bills, 5:20 PM PT (pregame only).\n\n"
        + table(rows)
        + "\n"
    )
    path = D / fname
    path.write_text(body)
    return path, body

files = []
specs = [
    ("NFL Props 50 (Dabble player props)", props, "NFL_Props50_2026-11-26.md", "props50_nfl_2026-11-26.md"),
    ("NFL All 100 (props + game markets)", all100, "NFL_All100_2026-11-26.md", "all100_nfl_2026-11-26.md"),
    ("NFL Alt 50 (Kalshi YES alt lines)", alt50, "NFL_Alt50_2026-11-26.md", "alt50_nfl_2026-11-26.md"),
]
for title, data, fn, alias in specs:
    p, body = write_list(title, data, fn)
    files.append(p)
    (D / alias).write_text(body)

combined = "# Today's top bets — full lists — Thursday, Nov 26, 2026 (America/Los_Angeles)\n\n"
combined += "Uncertified diagnostic lists. Official certified Props 50 / All 100 / Alt 50 were empty (0 certified rows).\n\n"
for p in files:
    combined += p.read_text() + "\n"
(D / "Top_bets_full_lists_2026-11-26.md").write_text(combined)
Path("data/lists/Top_bets_full_lists_2026-11-26.md").write_text(combined)

def kalshi_vs_model(rows):
    at_or_above = []
    below = []
    for r in rows:
        if "Kalshi" not in str(r.get("venue") or ""):
            continue
        vp = r.get("venue_price")
        mp = r.get("model_prob") if r.get("model_prob") is not None else r.get("hit_prob")
        if vp is None or mp is None:
            continue
        ask = float(vp) if float(vp) <= 1.5 else float(vp) / 100.0
        if ask + 1e-12 >= float(mp):
            at_or_above.append(r)
        else:
            below.append(r)
    return at_or_above, below

alt_above, alt_below = kalshi_vs_model(alt50["rows"])
all_above, all_below = kalshi_vs_model(all100["rows"])

soft = []
for r in alt50["rows"]:
    vp = r.get("venue_price")
    mp = r.get("model_prob") if r.get("model_prob") is not None else r.get("hit_prob")
    if vp is None or mp is None:
        continue
    ask = float(vp) if float(vp) <= 1.5 else float(vp) / 100.0
    if ask > float(mp) + 0.15:
        soft.append((ask - float(mp), r))
soft.sort(reverse=True, key=lambda x: x[0])

check_rows = []
for label, data in [("NFL Props 50", props), ("NFL All 100", all100), ("NFL Alt 50", alt50)]:
    for r in data["rows"]:
        if r.get("check"):
            check_rows.append(f"{label} #{r.get('rank')} {who(r)} ({model_pct(r)})")

props_mults = {}
for r in props["rows"]:
    m = r.get("dabble_multiplier")
    if m is None:
        key = "?"
    elif float(m).is_integer():
        key = f"{int(m)}x"
    else:
        key = f"{m:g}x"
    props_mults[key] = props_mults.get(key, 0) + 1

def fmt_ex_all(r):
    return f"{who(r)} {market_line(r)} at {venue_price(r).replace('Kalshi ', '')} vs Model {model_pct(r)}"

def fmt_ex_alt(r):
    return f"{market_line(r)} at {venue_price(r).replace('Kalshi ', '')} vs Model {model_pct(r)}"

all_ex_value = "; ".join(fmt_ex_all(r) for r in all_below)
alt_ex_value = "; ".join(fmt_ex_alt(r) for r in alt_below)
soft_ex = "; ".join(fmt_ex_alt(r) for _, r in soft[:6])

undesignated = []
seen = set()
for r in list(all100["rows"]) + list(props["rows"]):
    inj = (r.get("injury_status") or "").strip()
    if inj.lower() == "not designated":
        label = who(r)
        if label not in seen:
            seen.add(label)
            undesignated.append(label)

props_tbl = table(props["rows"])
all_tbl = table(all100["rows"])
alt_tbl = table(alt50["rows"], 15)
mult_text = ", ".join(f"{n} at {k}" for k, n in sorted(props_mults.items()))
check_text = "; ".join(check_rows) if check_rows else "none"
undes_note = ""
if undesignated:
    undes_note = f"{', '.join(undesignated)} {'are' if len(undesignated) > 1 else 'is'} listed as not designated in the injury feed.\n"

msg = f"""# Today's top bets — Thursday, Nov 26, 2026 (America/Los_Angeles)

The official certified Props 50, All 100 and Alt 50 lists are empty again because the selected-policy registry certified 0 legs. Official Alt 50 did live-verify prices this run (44 candidates, 44 verified) but still certified 0 rows. I rebuilt uncertified diagnostic lists at 1:43 PM PT after a Kalshi refresh at 1:38 PM PT (3,133 quotes) and an NFL projection refresh at 1:39 PM PT (1 remaining pregame game, 25 players, 52 forecasts). What follows are **uncertified diagnostic lists**: paper only, not proven edge, ordered by Model % from most to least likely. No bets were placed.

**Slate:** NFL Thanksgiving only — no NBA or NHL games today.
- Chicago Bears @ Detroit Lions, 10:00 AM PT — final, Chicago 39, Detroit 35.
- Philadelphia Eagles @ Dallas Cowboys, 1:30 PM PT — already underway (in progress when these lists were built).
- Kansas City Chiefs @ Buffalo Bills, 5:20 PM PT — still pregame. These lists cover this game only.

**Yesterday (Wed Nov 25):** the official lists were empty, so the grade job graded 0 legs.

**Read these with the lists:**
- **⚠ check** rows are big-gap legs. They stay unproven until a gap band passes its go rule (N≥200, hit-rate CI above break-even).
  Today's ⚠ check rows: {check_text}.
- **Alt 50 and soft Kalshi YES alts:** Kalshi usually prices these near-certain legs at or above our Model %, so stacking them into big parlays loses money by our numbers.
  - NFL Alt 50: {len(alt_above)} of {len(alt50["rows"])} asks are at or above Model %. Exceptions (ask below Model %): {alt_ex_value or "none"}.
    Model % on these NFL Alt 50 legs is only about 42–54% (game totals and spreads), while the soft totals are often priced much higher (for example {soft_ex or "n/a"}). These are not high-confidence edges by our numbers, and several carry an UNCALIBRATED flag.
  - NFL All 100 is all Kalshi YES player alts today, and {len(all_above)} of {len(all100["rows"])} asks are at or above Model %. Exceptions (ask below Model %): {all_ex_value or "none"}.
- **Dabble multipliers:** 1.0x is standard; 0.9x, 0.7x and 0.6x are reductions (shields); 1.1x+ is a boost. These values are inferred from the board's reference partners, not read off live app badges. NFL Props 50: {mult_text}.
- **List lengths:** NFL is one remaining pregame game, so Props 50 has {len(props["rows"])} legs (6-per-game cap) and All 100 has {len(all100["rows"])} (10-per-game cap); Alt 50 has {len(alt50["rows"])}.
- **Data freshness:** NFL projections were generated at 1:39 PM PT. Kalshi ladders were captured at 1:38 PM PT (3,133 quotes). Dabble quotes on the Props 50 list are as of about 1:01 PM PT. Official Alt 50 live-verify passed (44/44) but the official certified list stayed empty.
- Full lists are attached, and the /top50 page at :8787 is refreshed. Because the official certified snapshots are still empty, the page may not show these diagnostic rows — use the attached files for the lists below.

## NFL — 1 remaining pregame game
KC @ BUF 5:20 PM PT.

### Props 50 — {len(props["rows"])} legs (all)
{props_tbl}

### All 100 — {len(all100["rows"])} legs (all)
{undes_note}{all_tbl}

### Alt 50 — {len(alt50["rows"])} legs (top 15)
{alt_tbl}
"""

(D / "MESSAGE.md").write_text(msg)
(D / "_write_message.py").write_text(Path(__file__).read_text() if Path(__file__).exists() else "")

status = "\n".join([
    f"Official certified Props 50 / All 100 / Alt 50 were empty on {date}.",
    "Official both ran 1:39–1:42 PM PT after Kalshi refresh 1:38 PM PT (3,133 quotes) and Dabble quotes ~1:01 PM PT: 0 certified rows.",
    "Official Alt 50 all-sport 44 candidates / 44 verified / 0 certified rows.",
    "Yesterday grade: 0 legs because official lists were empty on Nov 25.",
    f"Diagnostic counts: NFL props {len(props['rows'])}, all {len(all100['rows'])}, alt {len(alt50['rows'])}. No NBA or NHL games today.",
    "Predictions refreshed 1:39 PM PT (NFL: 1 remaining pregame game, 25 players, 52 forecasts).",
    "PHI @ DAL was in progress (1st quarter) and CHI @ DET was final when lists were built.",
]) + "\n"
(D / "official_status.txt").write_text(status)

print("MESSAGE bytes", len(msg), "lines", msg.count("\n")+1)
print("check_rows", check_rows)
print("alt above/below", len(alt_above), len(alt_below))
print("all above/below", len(all_above), len(all_below))
print("soft_ex", soft_ex)
print("files written:")
for p in sorted(D.iterdir()):
    if p.is_file():
        print(p.name, p.stat().st_size)
