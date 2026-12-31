#!/usr/bin/env python3
"""Parse derived Dabble pick'em rows for 2026-12-30 from data/lists markdown files.
Read-only. Lightweight. Outputs compact JSON rows."""
import json, re, os, glob

BASE = "/workspace/master-betting/data/lists"
OUT = "/workspace/master-betting/research/freebuff_runs/dabble16_20261230_work"
rows = {}

def add(sport, game, start, player, market, side_line, prob, note, src):
    m = re.match(r'(Over|Under)\s+([0-9.]+)', side_line)
    if not m:
        return
    side, line = m.group(1), float(m.group(2))
    key = (sport, game, player, market, side, line)
    rec = {
        "sport": sport, "game": game, "start": start, "player": player,
        "market": market, "side": side, "line": line, "prob": prob,
        "note": note, "src": src,
    }
    old = rows.get(key)
    if old is None or prob > old["prob"]:
        rows[key] = rec

def parse_md(path, sport, src):
    with open(path) as f:
        for ln in f:
            if "Dabble pick'em" not in ln:
                continue
            parts = [p.strip() for p in ln.strip().strip("|").split("|")]
            if len(parts) < 7:
                continue
            gt, player, market, sl, venue, prob, note = parts[0], parts[1], parts[2], parts[3], parts[4], parts[5], parts[6]
            if "Dabble pick'em" not in venue:
                continue
            gm = re.match(r'(.+?)\s+@\s+(.+?)\s+·\s+(.+?)\s+PT', gt)
            if not gm:
                continue
            game = gm.group(1).strip() + "@" + gm.group(2).strip()
            start = gm.group(3).strip()
            pm = re.match(r'([0-9.]+)%', prob)
            if not pm:
                continue
            add(sport, game, start, player, market, sl, float(pm.group(1)), note, src)

for sport in ("nba", "nhl"):
    files = sorted(set(glob.glob(f"{BASE}/props50_{sport}_2026-12-30*.md") + glob.glob(f"{BASE}/all100_{sport}_2026-12-30.md")))
    for p in files:
        parse_md(p, sport.upper(), os.path.basename(p))
        print("parsed", os.path.basename(p))

out = sorted(rows.values(), key=lambda r: (-r["prob"], r["game"], r["player"]))
json.dump(out, open(f"{OUT}/dabble_rows_2026-12-30.json", "w"), indent=1)
print("total rows", len(out))
games = {}
for r in out:
    games.setdefault((r["sport"], r["game"], r["start"]), 0)
    games[(r["sport"], r["game"], r["start"])] += 1
for k, v in sorted(games.items()):
    print(k, v)
print("--- top 40")
for r in out[:40]:
    print(f'{r["prob"]:.1f} {r["sport"]} {r["game"]} {r["start"]} {r["player"]} {r["market"]} {r["side"]} {r["line"]} | {r["note"]}')
