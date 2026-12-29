"""Pure receipt loader. No network/DB writes; all cutoffs must be timezone aware."""
import json
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo


def instant(value):
    dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if dt.tzinfo is None:
        raise ValueError('timezone required')
    return dt.astimezone(timezone.utc)


def asof(rows, cutoff, *, closing=False, max_age_seconds=None):
    """Latest available snapshot per identity, preserving simultaneous variants.

    Strictly pre-start and strictly before cutoff. Closing additionally requires
    <=15m to scheduled start. Unknown/missing start is never eligible. Use receipt
    time, never source publication time, to decide availability. A newer snapshot of an identity
    supersedes its old strikes. Absence alone is not a withdrawal receipt. Empty snapshots can
    explicitly retire a market using identity + available=False.
    """
    cutoff = instant(cutoff) if isinstance(cutoff, str) else instant(cutoff.isoformat())
    latest = {}
    for r in rows:
        try:
            fetched, start = instant(r['fetched_at']), instant(r['start_utc'])
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        if fetched >= cutoff or fetched >= start or (closing and (start-fetched).total_seconds() > 900):
            continue
        if max_age_seconds is not None and (cutoff-fetched).total_seconds()>max_age_seconds:
            continue
        if r.get('pregame') is False:
            continue
        key = tuple(r.get(k) for k in ('source','sport','event_id','player','market','side','variant','team','book_or_source'))
        previous = latest.get(key)
        if previous is None or fetched > previous[0]:
            latest[key] = (fetched, [r])
        elif fetched == previous[0] and r not in previous[1]:
            previous[1].append(r)
    return [r for _, batch in latest.values() for r in batch if r.get('available', True)]


def load(root, cutoff, *, events=None, **kwargs):
    def rows():
        for p in sorted(Path(root).glob('normalized/*.jsonl')):
            with p.open() as f:
                for line in f:
                    yield json.loads(line)
    if events is None:
        state=Path(root)/'state.json'
        events=json.loads(state.read_text()).get('football_events',[]) if state.exists() else []
    return asof(join_kalshi_events(rows(),events), cutoff, **kwargs)


def load_game_lines(database, cutoff, *, closing=False):
    """Read isolated or legacy ESPN game DB without modifying it.

    Only actual observed pregame receipts qualify. ESPN's retrospectively named
    open/close fields and final-game archival retrievals are excluded.
    """
    import sqlite3
    c=sqlite3.connect(f'file:{Path(database).resolve()}?mode=ro',uri=True)
    c.row_factory=sqlite3.Row
    rows=[]
    try:
        for raw in c.execute("SELECT * FROM game_lines WHERE closing_status='observed_pregame'"):
            r=dict(raw)
            try:start=json.loads(r.get('notes') or '{}').get('start_utc')
            except (TypeError,ValueError):continue
            for side in ('home','away','over','under'):
                if r.get(side+'_price') is None:continue
                rows.append(dict(r,source=r.get('book_or_source'),sport=r['sport'].lower(),event_id=r['event_key'],player=None,variant=None,side=side,price=r[side+'_price'],start_utc=start,pregame=True,fetched_at_pt=instant(r['fetched_at']).astimezone(ZoneInfo('America/Los_Angeles')).isoformat()))
    finally:c.close()
    return asof(rows,cutoff,closing=closing)


def join_event(rows, events):
    """Expand team injury rows to native-ID events; unknown/ambiguous teams stay out.

    Events require source-native team identity (exact team string). Name fuzzy
    matching is deliberately absent. Receipt time remains unchanged.
    """
    result=[]
    for row in rows:
        if row.get('start_utc'):
            result.append(row);continue
        for event in events:
            if row.get('sport')!=event.get('sport',event.get('league')):continue
            if row.get('team') not in (event.get('home'),event.get('away')):continue
            result.append(dict(row,event_id=event['event_id'],start_utc=event['start_utc']))
    return result


def join_kalshi_events(rows, events):
    """Join only unique football matchup + ET date; never use market close time.

    Native ticker identity is preserved separately. Team title tokens must be exact
    published aliases or a whole-word prefix of the schedule display name. Both
    teams and date must match; collisions abstain. No player-name inference.
    """
    import re
    def norm(value):
        return re.sub(r'[^a-z0-9]+', ' ', str(value).casefold()).strip()
    result=[]
    events=list(events)
    for row in rows:
        if row.get('start_utc') or not str(row.get('series','')).startswith(('KXNFL','KXNCAAF','KXCFB')):
            result.append(row);continue
        title=re.split(r':',str(row.get('event_title','')),maxsplit=1)[0]
        names=re.split(r'\s+(?:vs\.?|at|@)\s+',title,flags=re.I)
        candidates=[]
        if len(names)==2:
            for event in events:
                if row.get('sport')!=event.get('sport',event.get('league')):continue
                try:
                    token=instant(event['start_utc']).astimezone(ZoneInfo('America/New_York')).strftime('%y%b%d').upper()
                except (KeyError,ValueError,TypeError,AttributeError):continue
                if not re.search(r'-'+token+r'[A-Z0-9]',str(row.get('event_ticker',''))):continue
                def matches(name, side):
                    display=norm(event.get(side,''));name=norm(name)
                    aliases=[norm(x) for x in event.get(side+'_aliases',[])]
                    return bool(name) and (name==display or name in aliases or display.startswith(name+' '))
                if ((matches(names[0],'home') and matches(names[1],'away')) or
                    (matches(names[1],'home') and matches(names[0],'away'))):
                    candidates.append(event)
        # Duplicate copies of one schedule identity are harmless; different events abstain.
        unique={(e['event_id'],e['start_utc']):e for e in candidates}
        if len(unique)==1:
            event=next(iter(unique.values()))
            result.append(dict(row,native_event_id=row.get('event_id'),event_id=event['event_id'],
                               start_utc=event['start_utc'],schedule_join='unique_sport_both_teams_ET_date',
                               pregame=instant(row['fetched_at'])<instant(event['start_utc'])))
        else:
            result.append(dict(row,schedule_join='unmatched' if not unique else 'ambiguous'))
    return result
