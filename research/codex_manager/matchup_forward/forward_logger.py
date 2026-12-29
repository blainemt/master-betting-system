"""PAPER-ONLY forward logger for the NBA matchup terms (nba_form_ewm3, nba_b2b). Nothing here places, ranks, serves or overwrites anything.
For every NBA pick_log row (all venues) that is pregame (shown_at < start_utc) with a model_prob, the FIRST pregame row per
(venue, leg_key) is appended to forward_NBA_<PT game date>.jsonl with: leg id, ask, flag-off p, would-be flag-on p per term, the
as-of features and their status. The 'first pregame forecast per contract' rule matches research/matchup_features/PREREG_PHASE3.md.
  p_flag_off  = engine.cal_blend.cal_prob(model_prob, market_nv or fair_prob, side, 'nba') with ctx=None (never a matchup term, even if
                a term is later flipped live)
  p_would_*   = engine.matchup_terms.shadow(term, model_prob, ...) : what the frozen term WOULD give (ignores its live flag)
  p_b1_*      = the term's frozen B1 recalibration (same layer without x), from research/matchup_features/phase3_frozen_terms.json
  ask         = pick_log.venue_implied (the venue's implied price for the side); venue_price and market_nv kept alongside.
Append-only: log files are opened with 'a' and existing keys are never rewritten; the watermark is an append-only jsonl. Read-only on
master.db (mode=ro + query_only). Usage: python3 forward_logger.py [--start-id N] [--dry-run]"""
import sys, os, json, math, sqlite3, fcntl, hashlib
from datetime import datetime, timezone, timedelta
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..'))
sys.path.insert(0, REPO)
from engine import cal_blend, matchup_terms, matchup_feed
HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(REPO, 'data', 'master.db')
FROZEN = os.path.join(REPO, 'research', 'matchup_features', 'phase3_frozen_terms.json')
TERMS = ('nba_form_ewm3', 'nba_b2b')
START_ID = 365000   # first row of the Dec 8 2026 PT slate is ~365697 (gate start 2026-12-08)
MIN_PT_DATE = '2026-12-08'
WM = os.path.join(HERE, 'watermarks.jsonl')

def _lg(p, e=1e-4):
    p = min(1 - e, max(e, float(p))); return math.log(p / (1 - p))

def _b1(term, p, frozen):
    b = frozen[term]['b1_params']; z = b['icpt'] + b['logit_model'] * _lg(p, 1e-6)
    return 1 / (1 + math.exp(-max(-35, min(35, z))))

def _logged_keys():
    keys = set()
    for fn in os.listdir(HERE):
        if fn.startswith('forward_NBA_') and fn.endswith('.jsonl'):
            for line in open(os.path.join(HERE, fn)):
                try: r = json.loads(line); keys.add((r['venue'], r['leg_key']))
                except Exception: pass
    return keys

def _watermark():
    last = START_ID
    if os.path.exists(WM):
        for line in open(WM):
            try: last = max(last, json.loads(line)['last_id_scanned'])
            except Exception: pass
    return last

def run(start_id=None, dry=False):
    now = datetime.now(timezone.utc)
    lock = open(os.path.join(HERE, '.lock'), 'a')
    try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError: print('another pass holds the lock; exiting'); return 0
    frozen = json.load(open(FROZEN)); P = matchup_terms._load()
    params_sha = hashlib.sha256(json.dumps(P, sort_keys=True).encode()).hexdigest() if P else None
    last = start_id if start_id is not None else _watermark()
    c = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, timeout=30); c.execute('pragma query_only=1'); c.row_factory = sqlite3.Row
    rows = c.execute("""select id, shown_at, page, league, event_id, player, market, selection, line, venue, venue_price, venue_implied, market_nv,
        fair_prob, model_prob, cal_p, projected_stat, start_utc, leg_key from pick_log where id > ? and lower(league)='nba' and model_prob is not null
        and start_utc is not null and shown_at < start_utc and player is not null and market like 'PROP:%' order by id""", (last,)).fetchall()
    max_id = c.execute('select max(id) from pick_log').fetchone()[0]; c.close()
    seen = _logged_keys(); logs = matchup_feed.get_logs(); out = {}; n_dup = 0
    for r in rows:
        r = dict(r); key = (r['venue'], r['leg_key'])
        if key in seen: n_dup += 1; continue
        seen.add(key)
        start = datetime.fromisoformat(r['start_utc'].replace('Z', '+00:00')); pt_date = (start - timedelta(hours=8)).strftime('%Y-%m-%d')
        if pt_date < MIN_PT_DATE: continue
        f = matchup_feed.features_for_row(r, logs) or {}
        side = r['selection']; mnv = r['market_nv'] if r['market_nv'] is not None else r['fair_prob']
        ctx = dict(market=r['market'], projected_stat=r['projected_stat'], **{k: f[k] for k in matchup_feed.FEATURE_KEYS if f.get(k) is not None})
        if r['projected_stat'] is None: ctx.pop('projected_stat')
        rec = dict(leg_key=r['leg_key'], pick_log_id=r['id'], venue=r['venue'], page=r['page'], event_id=r['event_id'], player=r['player'], market=r['market'],
                   selection=side, line=r['line'], shown_at=r['shown_at'], start_utc=r['start_utc'], pt_date=pt_date,
                   ask=r['venue_implied'], venue_price=r['venue_price'], market_nv=mnv, raw_model_prob=r['model_prob'],
                   p_flag_off=cal_blend.cal_prob(r['model_prob'], mnv, side, 'nba'), p_pick_log_cal=r['cal_p'],
                   projected_stat=r['projected_stat'], f_ewm3=f.get('f_ewm3'), b2b=f.get('b2b'), opp_b2b=f.get('opp_b2b'), n_form=f.get('n_form'),
                   team=f.get('team'), opp=f.get('opp'), feature_status=f.get('status'), missing_box_games=f.get('missing_box_games'),
                   feature_asof_date=f.get('asof_date'))
        for t in TERMS:
            rec['p_would_' + t] = matchup_terms.shadow(t, r['model_prob'], side, ctx)
            rec['p_b1_' + t] = _b1(t, r['model_prob'], frozen)
        rec.update(logged_at=now.isoformat(), logged_before_tip=bool(now < start), terms_live_any=matchup_terms.any_live(), terms_params_sha256=params_sha,
                   paper_only=True)
        out.setdefault(pt_date, []).append(rec)
    n = 0
    for d, recs in sorted(out.items()):
        n += len(recs)
        if not dry:
            with open(os.path.join(HERE, f'forward_NBA_{d}.jsonl'), 'a') as fh: fh.write(''.join(json.dumps(x, sort_keys=True) + '\n' for x in recs))
    if not dry and max_id is not None:
        with open(WM, 'a') as fh: fh.write(json.dumps(dict(at=now.isoformat(), last_id_scanned=max_id, scanned=len(rows), logged=n, already_logged=n_dup)) + '\n')
    print(f'{now.isoformat()} scanned={len(rows)} new_legs_logged={n} already_logged={n_dup} nights={sorted(out)} last_id={max_id} dry={dry}')
    return n

if __name__ == '__main__':
    a = sys.argv[1:]
    run(int(a[a.index('--start-id') + 1]) if '--start-id' in a else None, '--dry-run' in a)
