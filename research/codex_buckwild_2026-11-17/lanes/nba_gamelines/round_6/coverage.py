#!/usr/bin/env python3
"""Summarize only this round's captured observations; never fetch outcomes."""
import collections, datetime as dt, json, sys
import watch

def main():
    if len(sys.argv)!=2: raise SystemExit('usage: coverage.py YYYY-MM-DD (unsealed dates only)')
    day=dt.date.fromisoformat(sys.argv[1])
    if not watch.FIRST<=day<=watch.LAST: raise SystemExit('outside unsealed cohort')
    stamp=day.isoformat()
    receipts=[r for r in watch.read('coverage_receipts.jsonl') if r.get('day_pt')==stamp]
    forecasts=[r for r in watch.read('forecasts.jsonl') if r.get('game_date_pt')==stamp]
    scheduled=set().union(*(set(r.get('scheduled_event_ids',[])) for r in receipts)) if receipts else set()
    observed={r['event_id'] for r in forecasts}
    count=collections.Counter((r['event_id'],r['series']) for r in forecasts)
    issue={f'{e}/{s}':n for (e,s),n in sorted(count.items())}
    print(json.dumps({'day_pt':stamp,'schedule_receipts':len(receipts),'event_ids_seen':len(scheduled),'events_with_forecasts':len(observed),'events_seen_without_forecasts':sorted(scheduled-observed),'forecast_contracts':len(forecasts),'forecasts_by_event_series':issue,'receipts_with_errors_or_conflicts':sum(bool(r.get('errors') or r.get('conflicts')) for r in receipts),'caveat':'Union of observed schedule receipts is a lower bound, not proof of a full slate or listing census; includes changes and cancellations.'},indent=2))
if __name__=='__main__': main()
