"""Scheduled pregame freezes on the recorder's T-6h / T-2h / T-60m slots.

Each tick, events whose slot window has opened (start - slot <= now < start) and
that slot has not yet been frozen trigger one freeze of the candidate board and
both rankings for that event's local date and league. edge_log.log_legs drops any
leg whose event already started, so only pregame forecasts (with their CLV
baseline quotes) are frozen. Boards use stored quotes. The isolated NBA paper
spread hook polls free ESPN at most every 30 minutes, including for grading.
"""
from datetime import datetime, timedelta, timezone
from recorder.schedule import LOCAL, utc

FREEZE_SLOTS = (('T-6h', 360), ('T-2h', 120), ('T-60m', 60))


def init(c):
    c.execute('CREATE TABLE IF NOT EXISTS pregame_freeze_run(event_id TEXT, slot TEXT, run_at TEXT, frozen INTEGER, PRIMARY KEY(event_id, slot))')


def due(start, now, completed=()):
    start, now = utc(start), utc(now)
    return [s for s, m in FREEZE_SLOTS if start-timedelta(minutes=m) <= now < start and s not in completed]


def run(a, now=None, include_paper=True, raise_errors=False):
    """Returns {(date, league): legs eligible to freeze} for boards frozen this call."""
    import app_picks, edge_log
    now = utc(now or datetime.now(timezone.utc))
    with a.db() as c:
        init(c)
        events = [dict(r) for r in c.execute('SELECT event_id,league,start_utc FROM events WHERE start_utc>? AND start_utc<=?',
                                             (now.isoformat(), (now+timedelta(minutes=FREEZE_SLOTS[0][1])).isoformat()))]
        done = {}
        for r in c.execute('SELECT event_id,slot FROM pregame_freeze_run WHERE frozen>0'): done.setdefault(r[0], set()).add(r[1])
    boards = {}
    for e in events:
        slots = due(e['start_utc'], now, done.get(e['event_id'], ()))
        if slots: boards.setdefault((utc(e['start_utc']).astimezone(LOCAL).date().isoformat(), e['league']), []).append((e['event_id'], slots))
    out = {}
    errors = []
    for (date, league), evs in boards.items():
        qs = {'date': [date], 'league': [league]}
        frozen = 0
        try:
            rows = edge_log.enrich(a, app_picks.candidates(a, date, league))
            for slot, _ in FREEZE_SLOTS:
                ids = {eid for eid, slots in evs if slot in slots}
                if ids:
                    frozen += edge_log.log_legs(a, [dict(l, ranking_source='scheduled_pregame', page='scheduler', freeze_slot=slot)
                                                    for l in rows if l['event_id'] in ids]) or 0
            app_picks.api_rankings(a, qs)
        except Exception as ex:
            errors.append(ex)
            getattr(a, 'slog', lambda *x: None)('pregame-freeze-error', f'{date} {league} {ex}')
            continue
        out[(date, league)] = frozen
        if refresh_lists(a, date, league) is False:
            errors.append(RuntimeError(f'{date} {league}: list refresh failed'))
        empty_slots = []
        with a.db() as c:
            for eid, slots in evs:
                for slot in slots:
                    captured = c.execute("""SELECT count(*) FROM pick_log WHERE event_id=? AND freeze_slot=?
                        AND ranking_source='scheduled_pregame' AND model_prob IS NOT NULL
                        AND shown_at<start_utc""", (eid, slot)).fetchone()[0]
                    # Count this event's durable model-bearing rows, not a slate
                    # total or merely the number prepared before tip-off.
                    c.execute('''INSERT INTO pregame_freeze_run VALUES(?,?,?,?)
                        ON CONFLICT(event_id,slot) DO UPDATE SET run_at=excluded.run_at,frozen=excluded.frozen''',
                        (eid, slot, now.isoformat(), captured))
                    if not captured:
                        empty_slots.append((eid, slot))
        # slog owns a separate connection; never call it while holding a writer.
        for eid, slot in empty_slots:
            errors.append(RuntimeError(f'{eid} {slot}: no saved model probabilities'))
            getattr(a, 'slog', lambda *x: None)('pregame-freeze-empty', f'{eid} {slot}: no saved model probabilities; retry before tip')
    if include_paper:
        freeze_early_season_spreads(a)
    if errors and raise_errors:
        raise RuntimeError(f'{len(errors)} pregame freeze errors; first: {errors[0]}') from errors[0]
    return out


def freeze_early_season_spreads(a):
    """Paper only; real capture time is taken after ESPN responds, never backdated."""
    try:
        from research.early_season_spreads.paper import run as freeze_spreads
        freeze_spreads(days=2, throttle=True)
    except Exception as ex:
        getattr(a, 'slog', lambda *x: None)('early-spread-freeze-error', type(ex).__name__)


def refresh_lists(a, date, league):
    """Rebuild the per-sport Props 50 / All 100 lists from the legs just frozen (append-only versions)."""
    try:
        import daily_top50, top_lists
        with a.db() as c:
            for kind in top_lists.LISTS:
                data = top_lists.build(c, date, league, kind)
                stamp = datetime.now(timezone.utc)
                data['rows'] = [r for r in data['rows'] if utc(r['start_utc']) > stamp]
                data['generated_at'] = stamp.isoformat()
                daily_top50.freeze(c, data)
                c.commit()
        return True
    except Exception as ex:
        getattr(a, 'slog', lambda *x: None)('top-lists-error', f'{date} {league} {ex}')
        return False
