"""Grade Dabble legs from public ESPN box scores (evidence/, boxes/, /tmp/gb151_bt/evidence). Research only."""
import json, os, glob, unicodedata, re

DT = '/workspace/master-betting/research/dabble_tracking'
SRC = [os.path.join(DT, 'evidence'), os.path.join(DT, 'boxes'), '/tmp/gb151_bt/evidence']
_cache = {}

def norm(s):
    s = ''.join(c for c in unicodedata.normalize('NFKD', s or '') if not unicodedata.combining(c))
    s = re.sub(r"[.'’]", '', s.lower()).replace('-', ' ')
    s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s)
    return ' '.join(s.split())

def load_box(lg, eid):
    k = f'{lg}_{eid}'
    if k in _cache:
        return _cache[k]
    out = None
    for d in SRC:
        p = os.path.join(d, k + '.json')
        if os.path.exists(p):
            try:
                j = json.load(open(p))
            except Exception:
                continue
            if 'boxscore' in j and j['boxscore'].get('players'):
                out = j
                break
    _cache[k] = out
    return out

def player_stats(lg, eid):
    """norm name -> dict(stats) or None if DNP; returns None if box missing."""
    j = load_box(lg, eid)
    if not j:
        return None
    res = {}
    if lg == 'nfl':
        for t in j['boxscore']['players']:
            for st in t.get('statistics', []):
                labels = st.get('labels') or []
                cat = st.get('name')
                for a in st.get('athletes', []):
                    nm = norm(a['athlete'].get('displayName'))
                    d = res.get(nm) or {}
                    for k, v in zip(labels, a.get('stats') or []):
                        d[f'{cat}.{k}'] = v
                    res[nm] = d
        return res
    for t in j['boxscore']['players']:
        for st in t.get('statistics', []):
            labels = st.get('labels') or st.get('names') or st.get('keys') or []
            for a in st.get('athletes', []):
                nm = norm(a['athlete'].get('displayName'))
                vals = a.get('stats') or []
                dnp = a.get('didNotPlay') or not vals
                if lg == 'nba' and vals:
                    m = dict(zip(labels, vals)).get('MIN')
                    if m in (None, '', '--', '0'):
                        dnp = True
                if lg == 'nhl' and vals:
                    m = dict(zip(labels, vals)).get('TOI')
                    if m in (None, '', '--', '0:00', '00:00'):
                        dnp = True
                if dnp:
                    res.setdefault(nm, None)
                    continue
                res[nm] = dict(zip(labels, vals))
    return res

def _num(v):
    try:
        return float(v)
    except Exception:
        return None

def stat_value(lg, stat, s):
    if s is None:
        return None
    if lg == 'nba':
        pts, reb, ast = _num(s.get('PTS')), _num(s.get('REB')), _num(s.get('AST'))
        tpm = s.get('3PT')
        threes = _num(str(tpm).split('-')[0]) if tpm else None
        table = dict(points=pts, rebounds=reb, assists=ast, threes=threes,
                     points_rebounds_assists=None if None in (pts, reb, ast) else pts + reb + ast,
                     points_rebounds=None if None in (pts, reb) else pts + reb,
                     points_assists=None if None in (pts, ast) else pts + ast,
                     rebounds_assists=None if None in (reb, ast) else reb + ast,
                     assists_points=None if None in (pts, ast) else pts + ast,
                     assists_rebounds=None if None in (reb, ast) else reb + ast,
                     steals=_num(s.get('STL')), blocks=_num(s.get('BLK')), turnovers=_num(s.get('TO')))
        if stat in ('double_double', 'triple_double'):
            cats = [pts, reb, ast, _num(s.get('STL')), _num(s.get('BLK'))]
            n10 = sum(1 for c in cats if c is not None and c >= 10)
            return float(n10 >= (2 if stat == 'double_double' else 3))
        return table.get(stat)
    if lg == 'nhl':
        g, a = _num(s.get('G')), _num(s.get('A'))
        table = dict(goals=g, assists=a, points=None if None in (g, a) else g + a,
                     shots_on_goal=_num(s.get('S')),  # ESPN NHL box: 'S' = shots on goal; 'SOG' is not shots
                     blocks=_num(s.get('BS')), hits=_num(s.get('HT')))
        return table.get(stat)
    if lg == 'nfl':
        def nv(k):
            return _num(s.get(k))
        rec, recy = nv('receiving.REC'), nv('receiving.YDS')
        ruy, rutd = nv('rushing.YDS'), nv('rushing.TD')
        pyd, ptd = nv('passing.YDS'), nv('passing.TD')
        sack = nv('defensive.SACKS')
        tds = (nv('rushing.TD') or 0) + (nv('receiving.TD') or 0)
        table = dict(receptions=rec or 0.0, reception_yds=recy or 0.0, rush_yds=ruy or 0.0, pass_yds=pyd or 0.0,
                     sacks=sack or 0.0, anytime_td=float(tds >= 1), rush_tds=rutd or 0.0,
                     rush_rec_yds=(ruy or 0) + (recy or 0), pass_rush_yds=(pyd or 0) + (ruy or 0))
        table['anytime-touchdown'] = table['anytime_td']
        table['rushing-touchdowns'] = table['rush_tds']
        return table.get(stat)
    return None

def grade(lg, eid, player, stat, side, line):
    """Return 'win' | 'loss' | 'push' | 'void' | 'no_box' | 'not_found' | 'unsupported'."""
    ps = player_stats(lg, eid)
    if ps is None:
        return 'no_box', None
    nm = norm(player)
    if nm not in ps:
        # loose match on last name + first initial
        cands = [k for k in ps if k.split()[-1:] == nm.split()[-1:] and k[:1] == nm[:1]]
        if len(cands) == 1:
            nm = cands[0]
        else:
            return 'not_found', None
    s = ps[nm]
    if s is None:
        return 'void', None
    v = stat_value(lg, stat, s)
    if v is None:
        return 'unsupported', None
    line = float(line)
    if abs(v - line) < 1e-9:
        return 'push', v
    over = v > line
    side = side.lower()
    if side in ('over', 'more', 'yes'):
        return ('win' if over else 'loss'), v
    return ('loss' if over else 'win'), v

# ---- game -> event id mapping from scoreboards -------------------------------
_sb = None
def _sb_index():
    global _sb
    if _sb is not None:
        return _sb
    idx = {}  # (lg, frozenset team display names) -> list of (date, event id, state)
    files = glob.glob('/tmp/gb151_bt/sb/sb_*.json') + glob.glob(os.path.join(DT, 'boxes', 'sb_*.json'))
    for b in glob.glob(os.path.join(DT, 'builders', '*')):
        files += glob.glob(os.path.join(b, 'sb_*.json'))
    for f in files:
        lg = os.path.basename(f).split('_')[1]
        try:
            j = json.load(open(f))
        except Exception:
            continue
        for e in j.get('events', []):
            try:
                cs = e['competitions'][0]['competitors']
                names = frozenset(c['team']['displayName'] for c in cs)
                state = e['competitions'][0].get('status', {}).get('type', {}).get('state')
            except Exception:
                continue
            idx.setdefault((lg, names), []).append((e.get('date'), str(e['id']), state))
    _sb = idx
    return idx

def find_event(lg, game, start_utc=None):
    if not game or ' @ ' not in game:
        return None
    parts = [t.strip().replace('LA Clippers', 'Los Angeles Clippers') for t in game.split(' @ ')]
    idx = _sb_index()
    cands = idx.get((lg, frozenset(parts)))
    if not cands:
        return None
    if start_utc:
        from datetime import datetime
        try:
            t0 = datetime.fromisoformat(str(start_utc).replace('Z', '+00:00'))
            best = min(cands, key=lambda c: abs((datetime.fromisoformat(c[0].replace('Z', '+00:00')) - t0).total_seconds()))
            if abs((datetime.fromisoformat(best[0].replace('Z', '+00:00')) - t0).total_seconds()) < 36 * 3600:
                return best[1]
        except Exception:
            pass
    return cands[0][1]
