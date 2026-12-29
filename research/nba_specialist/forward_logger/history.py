"""Player box-score history for no-lookahead hist_miss_rate flags (definitions match /workspace/lowalt_yes/feats.py).

Store: forward_logger/data/hist_box.jsonl, one compact row per FINAL game: {eid, date (PT tip date), tip, players:[...]}.
Seeded (read-only) from existing local JSON caches, then topped up from the public ESPN summary endpoint:
  data/raw/nba_v2/box/<eid>.json, data/raw/nba_box/<eid>.json (targeted per-file reads, no recursive scans),
  research/nba_specialist/blowout_mixture/cache/summary/<eid>.json, /workspace/lowalt_yes/box/<eid>.json.

CLI:  python3 history.py --backfill 2026-10-20 [--until YYYY-MM-DD]   (idempotent; skips games already stored)
"""
import argparse, json, statistics as S, sys, time
from datetime import date as _date, timedelta
from pathlib import Path
import fl_common as C
import sources as SRC

STORE = C.HERE / 'data' / 'hist_box.jsonl'
SEED_DIRS = [C.ROOT / 'data/raw/nba_v2/box', C.ROOT / 'data/raw/nba_box',
             C.ROOT / 'research/nba_specialist/blowout_mixture/cache/summary', Path('/workspace/lowalt_yes/box')]
STAT = {'player_points': 'PTS', 'player_rebounds': 'REB', 'player_assists': 'AST', 'player_threes': '3PT'}
MIN_N = 5          # lowalt_yes: empirical rate used only when n_prior >= 5 (oos2.py/oos3.py emp())
LOWALT_THR = {'player_rebounds': 4, 'player_assists': 4, 'player_threes': 2, 'player_points': 10}   # lowalt_yes/mech.py LOW
HIGHALT_THR = {'player_rebounds': 6, 'player_assists': 6, 'player_threes': 3, 'player_points': 15}  # lowalt_yes/mech.py HIGH


def _compact(eid, date, tip, box):
    return dict(eid=str(eid), date=date, tip=tip, players=[dict(pid=r['pid'], name=r['name'], team=r['team'], min=r['min'], starter=r['starter'],
                PTS=r['PTS'], REB=r['REB'], AST=r['AST'], **{'3PT': r['3PT']}) for r in box.values() if not r['dnp'] and r['min'] > 0])


def _pt_date(tip):
    return C.parse_ts(tip).astimezone(C.PT).date().isoformat()


def stored_ids():
    return {r['eid'] for r in C.read_jsonl(STORE)}


def add_summary(eid, s, have):
    """Add a FINAL ESPN summary (or raw-box json with 'players' + 'date') to the store. Returns True if added."""
    if str(eid) in have: return False
    if 'boxscore' in s:
        st, box = SRC.box_from_summary(s)
        tip = s.get('header', {}).get('competitions', [{}])[0].get('date')
    elif 'players' in s and 'date' in s:
        st, box = SRC.box_from_summary(dict(header=s.get('header') or {}, boxscore=dict(players=s['players'])))
        tip = s['date']; st = st or 'STATUS_FINAL'
    else:
        return False
    if st != 'STATUS_FINAL' or not box or not tip: return False
    C.append_unique(STORE, [_compact(eid, _pt_date(tip), C.iso(C.parse_ts(tip)), box)], key=lambda r: r['eid'])
    have.add(str(eid)); return True


def backfill(start, until, fetch=True, sleep=0.25):
    have = stored_ids(); stats = dict(seeded=0, fetched=0, failed=0, not_final=0)
    d = _date.fromisoformat(start); end = _date.fromisoformat(until)
    while d <= end:
        try: games = SRC.games_for_date(d.isoformat())
        except Exception as e:
            print(f'[warn] scoreboard {d}: {e}', file=sys.stderr); stats['failed'] += 1; d += timedelta(days=1); continue
        for eid, g in games.items():
            if eid in have: continue
            if g['status_name'] != 'STATUS_FINAL': stats['not_final'] += 1; continue
            done = False
            for sd in SEED_DIRS:
                p = sd / f'{eid}.json'
                if p.exists():
                    try:
                        if add_summary(eid, json.load(open(p)), have): stats['seeded'] += 1; done = True; break
                    except Exception: pass
            if done or not fetch: continue
            try:
                if add_summary(eid, SRC.espn_summary(eid), have): stats['fetched'] += 1
                else: stats['not_final'] += 1
            except Exception as e:
                stats['failed'] += 1; print(f'[warn] summary {eid}: {e}', file=sys.stderr)
            time.sleep(sleep)
        d += timedelta(days=1)
    stats['games_in_store'] = len(have)
    return stats


class History:
    """Index of the store by athlete id and normalized name. All queries use games strictly BEFORE the slate date."""
    def __init__(self, path=STORE):
        self.by_pid, self.by_name = {}, {}
        for g in C.read_jsonl(path):
            for r in g['players']:
                x = dict(r, date=g['date'], eid=g['eid'])
                self.by_pid.setdefault(str(r['pid']), []).append(x)
                self.by_name.setdefault(C.norm(r['name']), []).append(x)
        self.n_games = sum(1 for _ in C.read_jsonl(path)) if Path(path).exists() else 0

    def prior(self, date, pid=None, name=None, exclude_eid=None):
        h = self.by_pid.get(str(pid)) if pid else None
        if not h and name: h = self.by_name.get(C.norm(name), [])
        seen = {}
        for x in h or []:
            if x['date'] < date and x['eid'] != str(exclude_eid): seen[x['date']] = x   # dedupe by date (as feats.py)
        return [seen[k] for k in sorted(seen)]


def feats(hist_rows, market, thr, side):
    """lowalt_yes/feats.py semantics. YES (stat >= thr) misses when value < thr; NO misses when value >= thr.
    hist_miss_rate is None when n < 3 (feats.py returns no rates below 3 games); flags additionally require n >= MIN_N."""
    k = STAT[market]; n = len(hist_rows)
    o = dict(hist_n=n, hist_miss_rate=None, hist_miss_rate_l10=None, hist_mean=None, hist_p_min_lt20=None)
    if n < 3: return o
    vals = [x[k] for x in hist_rows]; mins = [x['min'] for x in hist_rows]; l10 = vals[-10:]
    miss = (lambda v: v < thr) if side == 'yes' else (lambda v: v >= thr)
    o.update(hist_miss_rate=round(sum(miss(v) for v in vals) / n, 4), hist_miss_rate_l10=round(sum(miss(v) for v in l10) / len(l10), 4),
             hist_mean=round(S.mean(vals), 3), hist_p_min_lt20=round(sum(m < 20 for m in mins) / n, 4))
    return o


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--backfill', default='2026-10-20'); ap.add_argument('--until', default=None)
    ap.add_argument('--no-fetch', action='store_true')
    a = ap.parse_args()
    until = a.until or (C.now_pt().date() - timedelta(days=1)).isoformat()
    print(json.dumps(dict(backfill(a.backfill, until, fetch=not a.no_fetch), audit=C.audit_summary())))
