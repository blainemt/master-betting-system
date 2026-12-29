"""Out-of-process pick_log result backfill -> sidecar (never writes master.db).

Runs the production grading path `models.iterate.grade_pick_rows` (the function the app's
daily `grade_pending` uses) against a READ-ONLY master.db connection, and intercepts every
`UPDATE pick_log SET result=...` it attempts, recording it in memory instead. ESPN box
fetches are served from the app's own cache data/raw/grading/espn_{lg}_{event}.json, and any
fresh public ESPN fetch is kept in memory only (never written to receipts or the cache).

Usage (from repo root):
  python3 research/issues_bot/pick_log_backfill/backfill_pick_log_sidecar.py --since 2026-12-08
  python3 research/issues_bot/pick_log_backfill/backfill_pick_log_sidecar.py --validate 2026-12-07
"""
import argparse, hashlib, json, os, re, sqlite3, sys, urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from models.harness import norm_name
PT = ZoneInfo('America/Los_Angeles')
MASTER = ROOT / 'data' / 'master.db'
CACHE = ROOT / 'data' / 'raw' / 'grading'
SIDECAR = ROOT / 'data' / 'pick_log_results_backfill_20261208plus.jsonl'
AUDIT = Path(__file__).resolve().parent / 'audit_ungraded.jsonl'
PT_DAY = "substr(datetime(coalesce(e.start_utc, p.start_utc), '-8 hours'),1,10)"


def ro():
    c = sqlite3.connect(MASTER.resolve().as_uri() + '?mode=ro', uri=True, timeout=30, isolation_level=None)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA query_only=ON')
    return c


class BlockedWrite(RuntimeError):
    pass


class CaptureConn:
    """Wraps a read-only connection; swallows UPDATE pick_log SET result and blocks other writes."""
    _WRITE = re.compile(r'^\s*(insert|update|delete|replace|create|alter|drop|vacuum|reindex|attach)\b', re.I)

    def __init__(self, conn, sink):
        self._c, self._sink = conn, sink

    def execute(self, sql, params=()):
        s = ' '.join(sql.split()).lower()
        if re.match(r'^update pick_log set result\b', s, re.I):
            self._sink.append((s, tuple(params)))
            return _NoRows()
        if self._WRITE.match(s):
            raise BlockedWrite(s[:120])
        return self._c.execute(sql, params)

    def executemany(self, sql, seq):
        if self._WRITE.match(sql):
            raise BlockedWrite(sql[:120])
        return self._c.executemany(sql, seq)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def close(self):
        pass


class _NoRows:
    rowcount = 0
    lastrowid = None
    def fetchone(self): return None
    def fetchall(self): return []


def install_guards(app, sink, mem_boxes):
    base = ro()
    app.db = lambda: CaptureConn(base, sink)

    def mem_fetch(url):
        if url in mem_boxes:
            return mem_boxes[url], None, datetime.now(timezone.utc).isoformat()
        req = urllib.request.Request(url, headers={'User-Agent': 'master-betting/0.1'})
        raw = urllib.request.urlopen(req, timeout=20).read()
        box = json.loads(raw)
        mem_boxes[url] = box
        return box, None, datetime.now(timezone.utc).isoformat()
    app.fetch = mem_fetch
    # box_stat persists fresh completed summaries to data/raw/grading; keep that in memory too.
    orig_write_text = Path.write_text
    orig_replace = Path.replace

    def guarded_write_text(self, *a, **k):
        if 'raw/grading' in str(self.resolve()):
            return 0
        return orig_write_text(self, *a, **k)

    def guarded_replace(self, target):
        if 'raw/grading' in str(self.resolve()):
            return Path(target)
        return orig_replace(self, target)
    Path.write_text = guarded_write_text
    Path.replace = guarded_replace
    return base


def parse_update(sql, params):
    """Return (id, result, actual, graded_at) from an intercepted UPDATE pick_log."""
    m = re.match(r"update pick_log set (.*?) where", sql, re.I)
    sets = [x.strip() for x in m.group(1).split(',')]
    vals, it = {}, iter(params)
    for s in sets:
        col, rhs = [x.strip() for x in s.split('=', 1)]
        vals[col] = next(it) if rhs == '?' else rhs.strip("'")
    where = sql.split(' where ', 1)[1]
    wid = None
    pit = iter(params[len([s for s in sets if s.split('=', 1)[1].strip() == '?']):])
    for part in where.split(' and '):
        if '?' in part:
            v = next(pit)
            if part.strip().lower().startswith('id'):
                wid = v
    return wid, vals.get('result'), vals.get('actual'), vals.get('graded_at')


def espn_source(lg, eid, app):
    path = CACHE / f'espn_{lg}_{eid}.json'
    url = f'https://site.api.espn.com/apis/site/v2/sports/{app.LEAGUES[lg][0]}/summary?event={eid}'
    if path.exists():
        raw = path.read_bytes()
        try:
            box = json.loads(raw)
            comp = box.get('header', {}).get('competitions', [{}])[0]
            done = comp.get('status', {}).get('type', {}).get('completed') is True
            sc = {c['homeAway']: float(c.get('score')) for c in comp.get('competitors', []) if c.get('score') not in (None, '')}
        except Exception:
            done, sc = False, {}
        return dict(box_source='espn_cache:data/raw/grading/' + path.name, box_sha256=hashlib.sha256(raw).hexdigest(),
                    box_completed=done, box_scores=sc, box_url=url,
                    box_cached_at=datetime.fromtimestamp(path.stat().st_mtime, PT).isoformat(timespec='seconds'))
    return dict(box_source='none_cached', box_sha256=None, box_completed=False, box_scores={}, box_url=url, box_cached_at=None)


def load_rows(c, since=None, day=None, pending_only=True):
    cond = [f"{PT_DAY} >= ?"] if since else [f"{PT_DAY} = ?"]
    args = [since or day]
    if pending_only:
        cond.append('p.result IS NULL')
    q = f"""SELECT p.*, e.start_utc AS ev_start_utc, e.completed AS ev_completed, e.status AS ev_status,
                   e.home AS ev_home, e.away AS ev_away, e.home_score AS ev_home_score, e.away_score AS ev_away_score,
                   e.updated_at AS ev_updated_at, e.event_id AS ev_id
            FROM pick_log p LEFT JOIN events e ON e.event_id = p.event_id
            WHERE {' AND '.join(cond)} ORDER BY p.id"""
    return [dict(r) for r in c.execute(q, args)]


def real_ids_of(c):
    return {ident for t in c.execute("SELECT legs_ids_json FROM ticket_log WHERE mode IN ('real:hedge','real:kalshi_combo')")
            for ident in json.loads(t['legs_ids_json'] or '[]')}


def run_grader(rows):
    import app
    from models.iterate import grade_pick_rows
    sink, mem = [], {}
    base = install_guards(app, sink, mem)
    real_ids = real_ids_of(base)
    now = datetime.now(timezone.utc).isoformat()
    grade_pick_rows(app, rows, real_ids, now)
    out = {}
    for sql, params in sink:
        pid, res, act, gat = parse_update(sql, params)
        out[pid] = dict(result=res, actual=act, graded_at=gat)
    return app, out, real_ids


def classify_ungraded(app, r, src):
    from models.grade_evidence import explicit_dnp, matched_rows
    if r['ev_id'] is None:
        return 'no_matching_event'
    if not r['ev_completed']:
        return 'game_not_final'
    fl = json.loads(r.get('flags') or '[]')
    if any(t in fl for t in ('paper:kalshi_alt', 'paper:kalshi_alt_parlay', 'paper:nfl_alt_dist')):
        return 'kalshi_alt_venue_settlement_missing'
    if not r['market'].startswith('PROP:'):
        return 'game_market_ungraded'
    path = CACHE / f"espn_{r['league']}_{r['event_id']}.json"
    box = json.loads(path.read_text()) if path.exists() else {}
    if not box:
        return 'missing_final_box'
    if '&' in (r.get('player') or ''):
        return 'multi_player_contract'
    v = app.box_stat(dict(event_id=r['event_id'], league=r['league'], completed=r['ev_completed']), r['player'], r['market'][5:])
    if v is not None:
        if r['selection'] not in ('over', 'under') or r['line'] is None:
            return 'unsupported_selection_or_missing_line'
        return 'stat_found_but_not_graded'
    if explicit_dnp(box, r['league'], r['player']):
        return 'dnp_no_void_rule_for_venue' if r.get('venue') != 'Dabble' else 'dnp'
    if matched_rows(box, r['league'], r['player']):
        return 'player_matched_stat_missing_or_unsupported_market'
    names = _box_names(box)
    pn = norm_name(r['player'] or '')
    parts = pn.split()
    variants = {pn.replace(' ', '')}
    if parts and parts[0] in NICK:
        variants.add(' '.join([NICK[parts[0]]] + parts[1:]).replace(' ', ''))
    for n in names:
        if n.replace(' ', '') in variants:
            return 'name_variant_in_box:' + n
    inj = _injuries(box).get(pn)
    return 'player_absent_from_box' + (f' (ESPN injury list: {inj})' if inj else '')


NICK = {'mitchell': 'mitch', 'alexander': 'alex', 'thomas': 'tommy', 'joshua': 'josh', 'niklas': 'nikke',
        'nicholas': 'nick', 'matthew': 'matt', 'michael': 'mike', 'zachary': 'zach', 'christopher': 'chris'}


def _box_names(box):
    out = set()
    for t in box.get('boxscore', {}).get('players', []):
        for s in t.get('statistics', []):
            for a in s.get('athletes', []):
                out.add(norm_name(a.get('athlete', {}).get('displayName', '')))
    return out


def _injuries(box):
    out = {}
    for team in box.get('injuries', []) or []:
        for i in team.get('injuries', []) or []:
            out[norm_name(i.get('athlete', {}).get('displayName', ''))] = i.get('status')
    return out


def pt_day(r):
    s = r['ev_start_utc'] or r['start_utc']
    return datetime.fromisoformat(s).astimezone(PT).date().isoformat() if s else None


def validate(day):
    c = ro()
    rows = load_rows(c, day=day, pending_only=False)
    rows = [r for r in rows if r['result'] is not None]
    c.close()
    app, got, _ = run_grader(rows)
    agree = Counter()
    diffs = []
    for r in rows:
        g = got.get(r['id'])
        if g is None:
            agree['sidecar_none'] += 1
        elif g['result'] == r['result'] and (g['actual'] == r['actual'] or (g['actual'] is not None and r['actual'] is not None and float(g['actual']) == float(r['actual']))):
            agree['agree'] += 1
        else:
            agree['differ'] += 1
            if len(diffs) < 15:
                diffs.append(dict(id=r['id'], league=r['league'], market=r['market'], player=r['player'], sel=r['selection'], line=r['line'],
                                  stored=(r['result'], r['actual']), sidecar=(g['result'], g['actual'])))
    print(json.dumps(dict(day=day, stored_graded=len(rows), **agree), indent=1))
    for d in diffs:
        print(d)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--since', default='2026-12-08')
    ap.add_argument('--validate', metavar='PT_DAY')
    ap.add_argument('--out', type=Path, default=SIDECAR)
    a = ap.parse_args()
    if a.validate:
        return validate(a.validate)
    c = ro()
    rows = load_rows(c, since=a.since)
    c.close()
    app, got, real_ids = run_grader(rows)
    sources = {}
    graded, ungraded = [], []
    for r in rows:
        key = (r['league'], r['event_id'])
        if key not in sources:
            sources[key] = espn_source(r['league'], r['event_id'], app) if r['event_id'] else {}
        src = sources[key]
        day = pt_day(r)
        common = dict(pick_log_id=r['id'], league=r['league'], game_date_pt=day, event_id=r['event_id'],
                      home=r['ev_home'], away=r['ev_away'], venue=r['venue'], market=r['market'], player=r['player'],
                      selection=r['selection'], line=r['line'])
        g = got.get(r['id'])
        if g and g['result'] is not None:
            score_src = 'master.db events (read-only)'
            box_ok = src.get('box_completed') and r['ev_home_score'] is not None and \
                src['box_scores'].get('home') == float(r['ev_home_score']) and src['box_scores'].get('away') == float(r['ev_away_score'])
            graded.append(dict(common, result=g['result'], actual=g['actual'], graded_at=g['graded_at'],
                               home_score=r['ev_home_score'], away_score=r['ev_away_score'],
                               score_source=score_src + (' + ESPN final box (scores agree)' if box_ok else ' (ESPN box not cross-checked)'),
                               box_source=src.get('box_source'), box_sha256=src.get('box_sha256'), box_url=src.get('box_url'),
                               grader='models.iterate.grade_pick_rows (production, out-of-process, writes intercepted)',
                               real_entry=r['id'] in real_ids))
        else:
            ungraded.append(dict(common, reason=classify_ungraded(app, r, src), event_status=r['ev_status'],
                                 event_completed=r['ev_completed'], box_source=src.get('box_source')))
    tmp = a.out.with_suffix('.tmp')
    with tmp.open('w') as f:
        for x in graded:
            f.write(json.dumps(x, default=str) + '\n')
    tmp.replace(a.out)
    with AUDIT.open('w') as f:
        for x in ungraded:
            f.write(json.dumps(x, default=str) + '\n')
    summ = dict(since=a.since, cohort_pending=len(rows), graded=len(graded), ungraded=len(ungraded),
                graded_by_day_league={f'{d}|{l}': n for (d, l), n in sorted(Counter((x['game_date_pt'], x['league']) for x in graded).items())},
                graded_results=dict(Counter(x['result'] for x in graded)),
                ungraded_by_reason={f'{d}|{l}|{rs}': n for (d, l, rs), n in sorted(Counter((x['game_date_pt'], x['league'], x['reason']) for x in ungraded).items())},
                no_event=[x['pick_log_id'] for x in ungraded if x['reason'] == 'no_matching_event'],
                sidecar=str(a.out), audit=str(AUDIT))
    print(json.dumps(summ, indent=1))


if __name__ == '__main__':
    main()
