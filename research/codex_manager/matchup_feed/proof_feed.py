"""Byte-identical proof for the matchup feature feed (all terms live:false). One process, same live tree, same read-only master.db handle,
network disabled, sequential configs so data drift is controlled by an A / A' control:
  A  = BEFORE: engine/matchup_terms.py as committed in 690308293 (git show), swapped in via monkeypatch (no checkout, no worktree)
  B  = AFTER, flags off (shipped): new ctx_from_row/adjust, feed never touched
  C  = AFTER, feed FORCED ON (matchup_terms.any_live -> True) with every term still live:false: ctx now carries f_ewm3/b2b/opp_b2b
  A2 = BEFORE again (drift control)
Outputs hashed in memory (nothing large written). Usage: python3 proof_feed.py [out.json]"""
import sys, os, json, sqlite3, hashlib, socket, types, subprocess
from datetime import datetime
REPO = '/workspace/master-betting'; sys.path.insert(0, REPO); sys.path.insert(1, REPO + '/scripts')
def _no_net(*a, **k): raise RuntimeError('network disabled in proof harness')
socket.socket.connect = _no_net; socket.create_connection = _no_net
from engine import matchup_terms as mt, matchup_feed as mf, cal_blend as cb
src = subprocess.run(['git', '-C', REPO, 'show', '690308293:engine/matchup_terms.py'], capture_output=True, text=True, check=True).stdout
OLD = types.ModuleType('old_matchup_terms'); OLD.__dict__['__file__'] = mt.__file__; exec(compile(src, 'old_matchup_terms', 'exec'), OLD.__dict__)
NEW = dict(ctx_from_row=mt.ctx_from_row, adjust=mt.adjust, any_live=mt.any_live)
import unders_list, best20, daily_plan
from models import capture_probabilities as cp
from engine import dabble_less_slips as dls
DB = REPO + '/data/master.db'
def ro():
    c = sqlite3.connect(f'file:{DB}?mode=ro', uri=True); c.row_factory = sqlite3.Row; return c
canon = lambda o: json.dumps(o, sort_keys=True, indent=1, default=str)
c = ro(); MAXID = c.execute('select max(id) from pick_log').fetchone()[0]
ROWS = [dict(r) for r in c.execute("SELECT p.*, e.home, e.away FROM pick_log p LEFT JOIN events e ON e.event_id=p.event_id WHERE p.shown_at >= '2026-12-06' AND p.shown_at < p.start_utc AND p.id <= ? ORDER BY p.id", (MAXID,))]
c.close()
STATS = {}

def configure(tag):
    if tag.startswith('A'): mt.ctx_from_row, mt.adjust, mt.any_live = OLD.ctx_from_row, OLD.adjust, (lambda *a, **k: False)
    else: mt.ctx_from_row, mt.adjust, mt.any_live = NEW['ctx_from_row'], NEW['adjust'], NEW['any_live']
    if tag == 'C': mt.any_live = lambda *a, **k: True

def suite(tag):
    configure(tag); res = {}; calls = {'n': 0, 'with_feat': 0}
    orig = mf.features_for_row
    def counting(row, logs=None):
        f = orig(row, logs); calls['n'] += 1
        if f and any(f.get(k) is not None for k in mf.FEATURE_KEYS): calls['with_feat'] += 1
        return f
    mf.features_for_row = counting
    try:
        for date, now_s in (('2026-12-07', '2026-12-07T20:00:00+00:00'), ('2026-12-08', '2026-12-08T22:00:00+00:00')):
            now = datetime.fromisoformat(now_s)
            for name, fn in (('unders_list.build', lambda c: unders_list.build(c, date, now, diagnostic=True)), ('best20.build', lambda c: best20.build(c, date, now, board_check=False))):
                c = ro()
                try: res[f'{name}.{date}'] = fn(c)
                except Exception as e: res[f'{name}.{date}'] = {'ERROR': repr(e)}
                c.close()
            try: res[f'daily_plan.list_b.{date}'] = daily_plan.list_b(date, now)
            except Exception as e: res[f'daily_plan.list_b.{date}'] = {'ERROR': repr(e)}
            c = ro()
            ur = [dict(r) for r in c.execute("""SELECT p.*, e.start_utc AS event_start FROM pick_log p JOIN events e USING(event_id)
                WHERE p.selection='under' AND p.model_prob IS NOT NULL AND p.shown_at < p.start_utc AND p.id <= ? AND date(p.start_utc) BETWEEN date(?, '-1 day') AND date(?, '+1 day')""", (MAXID, date, date))]
            c.close()
            try: pool, excl = dls.pool(ur, {(r['league'], r['market']) for r in ur}, now); res[f'dabble_less_slips.pool.{date}'] = dict(pool=pool, excluded=excl)
            except Exception as e: res[f'dabble_less_slips.pool.{date}'] = {'ERROR': repr(e)}
        frozen = []
        for r in ROWS:
            rr = dict(r); rr.pop('cal_p', None); rr.pop('capture_probabilities', None)
            o = cp.freeze(rr, datetime.fromisoformat(r['shown_at']))
            frozen.append({k: o.get(k) for k in ('id', 'league', 'event_id', 'player', 'market', 'selection', 'line', 'raw_model_prob', 'market_nv', 'cal_p', 'capture_probabilities')})
        res['capture_probabilities.freeze.pick_log_dec6_8'] = frozen
        res['cal_blend.cal_prob_ctx_from_row'] = [[r['id'], cb.cal_prob(r.get('model_prob'), r.get('market_nv') if r.get('market_nv') is not None else r.get('fair_prob'),
                                                                          r.get('selection'), r.get('league'), ctx=mt.ctx_from_row(r))] for r in ROWS]
    finally: mf.features_for_row = orig
    STATS[tag] = calls
    return {k: dict(n=(len(v['rows']) if isinstance(v, dict) and 'rows' in v else len(v) if isinstance(v, (list, dict)) else None),
                    sha256=hashlib.sha256(canon(v).encode()).hexdigest(), error=v.get('ERROR') if isinstance(v, dict) else None) for k, v in res.items()}

out = {}
for tag in ('A', 'B', 'C', 'A2'):
    out[tag] = suite(tag); print(tag, 'feed calls', STATS[tag], flush=True)
keys = list(out['A'])
print(f'pick_log rows hashed: {len(ROWS)} (id <= {MAXID})')
ok = True
for k in keys:
    same = len({out[t][k]['sha256'] for t in out}) == 1; ok &= same
    print(f"{k:55s} n={out['A'][k]['n']!s:6} A={out['A'][k]['sha256'][:16]} B={out['B'][k]['sha256'][:16]} C={out['C'][k]['sha256'][:16]} A2={out['A2'][k]['sha256'][:16]} identical={same} {out['A'][k]['error'] or ''}")
print('ALL IDENTICAL' if ok else 'MISMATCH')
json.dump(dict(max_pick_log_id=MAXID, rows=len(ROWS), feed_calls=STATS, hashes=out), open(sys.argv[1] if len(sys.argv) > 1 else 'proof_feed_result.json', 'w'), indent=1)
