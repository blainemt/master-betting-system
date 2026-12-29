"""Cached-only Less readiness and rebuild. Run periodically before tip; no capture APIs."""
import argparse
import json
from datetime import datetime, timedelta, timezone

import daily_top50 as d

MARKETS = ('PROP:player_assists', 'PROP:player_threes')


def readiness(c, date, now):
    """Count exact scheduled contracts, not repeated captures or admitted picks."""
    lo, hi = d.day_bounds(date)
    rows = c.execute("""SELECT event_id,player,market,line,start_utc,shown_at,flags
        FROM pick_log WHERE league='nba' AND ranking_source='scheduled_pregame'
        AND selection='under' AND market IN (?,?) AND start_utc>=? AND start_utc<?""",
        (*MARKETS, lo, hi))
    contracts = {}
    for row in rows:
        eid, player, market, line, start, shown, flags = row
        start, shown = d._ts(start), d._ts(shown)
        if shown <= now < start and shown < start and 'placed_in_game' not in str(flags):
            contracts[(eid, player, market, line)] = start
    events = []
    for eid, start in c.execute("SELECT event_id,start_utc FROM events WHERE league='nba'"):
        start = d._ts(start)
        if now < start <= now + timedelta(hours=6):
            n = sum(key[0] == eid for key in contracts)
            events.append(dict(event_id=eid, start_utc=start.isoformat(), scheduled_qualifying_under_contracts=n,
                               capture_present=bool(n)))
    return dict(date=date, as_of=now.isoformat(), scheduled_pregame_qualifying_unders_still_pregame=len(contracts),
                count_basis='NBA assists/threes exact contracts; capture readiness only, eligibility gates still apply',
                upcoming_nba_t6h=sorted(events, key=lambda e: e['start_utc']),
                capture_ops='Less requires pregame_freeze/scheduler scheduled_pregame legs. SCHEDULER=0 disables automatic freezes; this offline command cannot fill missing captures.')


def refresh(c, date=None, now=None):
    import unders_list
    now = now or datetime.now(timezone.utc)
    date = date or now.astimezone(d.PT).date().isoformat()
    status = readiness(c, date, now)
    # No replay timestamp for a real-time rebuild; preserve the existing retained board.
    data = unders_list.rebuild(c, date)
    status.update(rows=len(data['rows']), snapshot_id=data['snapshot_id'],
                  board_readiness=data['readiness'], empty_reason=data['empty_reason'])
    return status


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--date', help='PT slate; defaults to today PT')
    ap.add_argument('--output', type=str, help='Optional readiness JSON path')
    args = ap.parse_args()
    import app
    with app.db() as c:
        status = refresh(c, args.date)
    raw = json.dumps(status, indent=2) + '\n'
    if args.output:
        from pathlib import Path
        Path(args.output).write_text(raw)
    print(raw)


if __name__ == '__main__':
    main()
