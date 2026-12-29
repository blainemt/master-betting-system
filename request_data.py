"""Request-local stored quote snapshots; safe for concurrent HTTP handlers."""
from contextvars import ContextVar
from functools import wraps

_current = ContextVar('pick_request_data', default=None)


def scoped(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if _current.get() is not None:
            return fn(*args, **kwargs)
        token = _current.set({})
        try:
            return fn(*args, **kwargs)
        finally:
            _current.reset(token)
    return wrapped


def memo(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        cache = _current.get()
        if cache is None:
            return fn(*args, **kwargs)
        # Connections/modules are request implementation details, not identities.
        values = args[1:]
        key = (fn.__module__, fn.__name__, repr(values), repr(kwargs))
        if key not in cache:
            cache[key] = fn(*args, **kwargs)
        return cache[key]
    return wrapped


def quotes(c, event_id):
    cache = _current.get()
    key = ('quotes', event_id)
    if cache is not None and key in cache:
        return cache[key]
    rows = [dict(q) for q in c.execute(
        'SELECT * FROM quotes WHERE event_id=? ORDER BY fetched_at DESC,id DESC', (event_id,))]
    groups = {}
    for q in rows:
        groups.setdefault((q['market'], q['player'] or ''), []).append(q)
    if cache is not None:
        cache[key] = groups
    return groups


def active():
    return _current.get() is not None


def opposite_price(c, q, selection, line):
    cache = _current.get()
    key = ('pairs', q['event_id'])
    if key not in cache:
        pairs = {}
        for group in quotes(c, q['event_id']).values():
            # SQL's original LIMIT 1 chooses the oldest matching quote ID.
            for row in sorted(group, key=lambda r:r['id'], reverse=True):
                if row['receipt_id'] is None: continue
                pairs[(row['book'],row['market'],row['selection'],row['line'] if row['line'] is not None else -999,row['player'] or '',row['receipt_id'])] = row['price']
        cache[key] = pairs
    return cache[key].get((q['book'],q['market'],selection,line if line is not None else -999,q['player'] or '',q['receipt_id']))


def once(key, build):
    """Share an expensive read within one request, never across writer snapshots."""
    cache = _current.get()
    if cache is None:
        return build()
    if key not in cache:
        cache[key] = build()
    return cache[key]
