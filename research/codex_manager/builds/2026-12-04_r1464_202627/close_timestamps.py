"""Read-only check: game_lines 'close' fetched_at vs scheduled tip for 10 2026-27 NBA games."""
import json, sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path('/workspace/master-betting')
HERE = Path(__file__).resolve().parent
PT = ZoneInfo('America/Los_Angeles')


def parse_ts(s):
    if not s:
        return None
    s = str(s).strip()
    if s.endswith('Z'):
        s = s[:-1] + '+00:00'
    return datetime.fromisoformat(s)


def load_scoreboard_tips():
    out = {}
    sbdir = ROOT / 'data/raw/nba_v2/scoreboard'
    for path in sorted(sbdir.glob('2026-*.json')):
        try:
            obj = json.loads(path.read_text())
        except Exception:
            continue
        for ev in obj.get('events') or []:
            eid = str(ev.get('id') or '')
            comps = ev.get('competitions') or [{}]
            c = comps[0] if comps else {}
            start = c.get('startDate') or ev.get('date')
            out[eid] = {
                'start': start,
                'name': ev.get('name'),
                'city': ((c.get('venue') or {}).get('address') or {}).get('city'),
            }
    return out


def main():
    con = sqlite3.connect(f'file:{ROOT}/data/game_lines.db?mode=ro', uri=True, timeout=10)
    con.row_factory = sqlite3.Row
    rows = list(con.execute("""
        SELECT g.event_key, g.game_date, g.home, g.away, g.fetched_at, g.closing_status,
               g.is_close, g.notes, e.source_event_id
        FROM game_lines g
        JOIN game_events e USING(event_key)
        WHERE g.sport='NBA' AND g.market='moneyline'
    """))
    con.close()
    best = {}
    for r in rows:
        try:
            notes = json.loads(r['notes'] or '{}')
        except Exception:
            notes = {}
        if notes.get('espn_field') != 'close':
            continue
        fa = r['fetched_at'] or ''
        cur = best.get(r['event_key'])
        if cur is None or fa > cur[0]:
            best[r['event_key']] = (fa, dict(r), notes)
    games = []
    tips = load_scoreboard_tips()
    for ek, (fa, r, notes) in best.items():
        gid = str(r['source_event_id'])
        tip_notes = parse_ts(notes.get('start_utc'))
        tip_sb = parse_ts((tips.get(gid) or {}).get('start'))
        close_ts = parse_ts(fa)
        source_updated = parse_ts(notes.get('source_updated_at'))
        tip = tip_sb or tip_notes
        minutes_before = None
        if close_ts and tip:
            minutes_before = (tip - close_ts).total_seconds() / 60.0
        games.append({
            'event_key': ek,
            'gid': gid,
            'date': r['game_date'],
            'home': r['home'],
            'away': r['away'],
            'name': (tips.get(gid) or {}).get('name'),
            'tip_notes_utc': notes.get('start_utc'),
            'tip_scoreboard_utc': (tips.get(gid) or {}).get('start'),
            'tips_agree': (tip_notes == tip_sb) if (tip_notes and tip_sb) else None,
            'close_fetched_at_utc': fa,
            'source_updated_at': notes.get('source_updated_at'),
            'closing_status': r['closing_status'],
            'minutes_before_tip': minutes_before,
            'near_tip_le_30min': bool(minutes_before is not None and 0 <= minutes_before <= 30),
        })
    games.sort(key=lambda g: (g['date'], g['event_key']))
    # 10 games spread across the date range (first, last, and evenly spaced).
    if len(games) < 10:
        chosen = games
    else:
        idxs = [round(i * (len(games) - 1) / 9) for i in range(10)]
        # unique in case of rounding collision
        seen = set(); chosen = []
        for i in idxs:
            if i not in seen:
                seen.add(i)
                chosen.append(games[i])
        while len(chosen) < 10:
            for i, g in enumerate(games):
                if i not in seen:
                    seen.add(i); chosen.append(g)
                    if len(chosen) == 10:
                        break
    # summary of the full close set too, so the 10 aren't a misleading slice
    mb = [g['minutes_before_tip'] for g in games if g['minutes_before_tip'] is not None]
    near = sum(1 for g in games if g['near_tip_le_30min'])
    after_tip = sum(1 for x in mb if x < 0)
    summary = {
        'n_espn_close_games': len(games),
        'n_with_both_timestamps': len(mb),
        'n_near_tip_le_30min': near,
        'n_fetched_after_tip': after_tip,
        'median_minutes_before_tip': float(sorted(mb)[len(mb)//2]) if mb else None,
        'min_minutes_before_tip': min(mb) if mb else None,
        'max_minutes_before_tip': max(mb) if mb else None,
        'tips_agree_count': sum(1 for g in games if g['tips_agree']),
        'scoreboard_tip_count': sum(1 for g in games if g['tip_scoreboard_utc']),
        'source_updated_at_nonnull': sum(1 for g in games if g['source_updated_at']),
        'chosen_n': len(chosen),
        'games': chosen,
    }
    (HERE / 'close_timestamps.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))

if __name__ == '__main__':
    main()
