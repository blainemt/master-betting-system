#!/usr/bin/env python3
"""Post-check for the live tracker (added Dec 15 2026 after the box reset).
compute.py only checks live box-score stats for legs that have a placement-log row, and only for
KMARKET series (KXNHLAST / KXNHLGOAL etc. are missing). Tickets Blaine places himself have no log row,
so a leg already decided by the box score (e.g. NO on 2+ assists when the player has 2) stayed 'open'
and the ticket showed ALIVE with a small chance.

This script runs right after compute.py. For every open Kalshi row it pulls the combo's legs from the
Kalshi API and checks each unsettled player-prop leg against the ESPN box score (monotone 'X+' props):
  stat >= X  -> YES won / NO lost ;  game final and stat < X -> YES lost / NO won.
If any leg is lost, the row becomes lost/busted with hit 0, max_reach 0, and generated_at is bumped so
the publisher picks it up. It never raises a chance. Read-only against Kalshi/ESPN; rewrites latest.json
only when it changes something. On any error it leaves latest.json alone."""
import json, os, re, sys, time, datetime as dt, urllib.request
from zoneinfo import ZoneInfo
ROOT = '/workspace/master-betting'
LT = os.path.join(ROOT, 'research', 'live_tracker', 'latest.json')
sys.path.append(os.path.join(ROOT, 'research', 'live_snipe'))
import kq
PT = ZoneInfo('America/Los_Angeles')
SERIES = {  # series -> (sport, stat)
 'KXNBAPTS': ('nba','points'), 'KXNBAREB': ('nba','rebounds'), 'KXNBAAST': ('nba','assists'), 'KXNBA3PT': ('nba','threes'),
 'KXNBASTL': ('nba','steals'), 'KXNBABLK': ('nba','blocks'), 'KXNBAPRA': ('nba','pra'), 'KXNBAPR': ('nba','pr'),
 'KXNBAPA': ('nba','pa'), 'KXNBARA': ('nba','ra'), 'KXNBASTOCKS': ('nba','stocks'), 'KXNBASTOCK': ('nba','stocks'),
 'KXNHLPTS': ('nhl','points'), 'KXNHLAST': ('nhl','assists'), 'KXNHLGOAL': ('nhl','goals'), 'KXNHLSOG': ('nhl','sog'),
 'KXNHLANYGOAL': ('nhl','goals'),
}
NBA = {'points':['PTS'],'rebounds':['REB'],'assists':['AST'],'threes':['3PT'],'steals':['STL'],'blocks':['BLK'],
       'pra':['PTS','REB','AST'],'pr':['PTS','REB'],'pa':['PTS','AST'],'ra':['REB','AST'],'stocks':['STL','BLK']}
NHL = {'points':['G','A'],'goals':['G'],'assists':['A'],'sog':['SOG','S'],'blocks':['BS']}
NHL_KEYS = {'goals':['goals'],'assists':['assists'],'sog':['shotsTotal'],'blocks':['blockedShots']}
ESPN = {'nba':'basketball/nba','nhl':'hockey/nhl'}
# BUG-045: this map was inverted (ESPN -> Kalshi), so Kalshi NJ became NJD and never matched ESPN's NJ, while Kalshi
# SAS/GSW/NYK/NOP/UTA/WAS were never mapped to ESPN SA/GS/NY/NO/UTAH/WSH. Keys are Kalshi codes, values ESPN codes.
AB = {'SAS':'SA', 'GSW':'GS', 'NYK':'NY', 'NOP':'NO', 'WAS':'WSH'}
AB_NBA = {'UTA': 'UTAH'}   # NBA Utah is UTAH on ESPN; NHL Utah is UTA on both, so this applies to NBA only

def jget(url):
    for i in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0'}), timeout=20) as r:
                return json.loads(r.read())
        except Exception:
            time.sleep(0.5)
    return None

def kget(path):
    for i in range(3):
        try:
            s, b = kq.req('GET', path)
            if s == 200: return b
        except Exception: pass
        time.sleep(0.5)
    return None

def norm(s):
    import unicodedata
    s = unicodedata.normalize('NFKD', s or '').encode('ascii','ignore').decode().lower()
    return re.sub(r'[^a-z]', '', s.replace(' jr','').replace(' iii',''))

def num(v):
    # BUG-045: ESPN writes made-attempted stats as 'made-attempted' (NBA 3PT '2-5', FG, FT). Same rule as compute.py num():
    # take the made part. Before this, float('2-5') failed and every threes leg was silently skipped by the post-check.
    try: return float(str(v).split('-')[0])
    except Exception: return None

def _ab(sport, code):
    if sport == 'nba' and code in AB_NBA:
        return AB_NBA[code]
    return AB.get(code, code)


class ESPNData:
    def __init__(self):
        self.boards = {}; self.boxes = {}
    def board(self, sport, ymd):
        k = (sport, ymd)
        if k not in self.boards:
            d = jget(f'https://site.api.espn.com/apis/site/v2/sports/{ESPN[sport]}/scoreboard?dates={ymd}')
            ev = []
            for e in (d or {}).get('events', []):
                c = e['competitions'][0]; t = {x['homeAway']: x for x in c['competitors']}
                ev.append({'id': e['id'], 'state': e['status']['type']['state'],
                           'home': t['home']['team']['abbreviation'].upper(), 'away': t['away']['team']['abbreviation'].upper()})
            self.boards[k] = ev
        return self.boards[k]
    def find(self, sport, ymd, code):
        for e in self.board(sport, ymd):
            for i in range(2, len(code)-1):
                a, h = code[:i], code[i:]
                if _ab(sport, a) == e['away'] and _ab(sport, h) == e['home']:
                    return e
        return None
    def players(self, sport, eid):
        k = (sport, eid)
        if k in self.boxes: return self.boxes[k]
        d = jget(f'https://site.api.espn.com/apis/site/v2/sports/{ESPN[sport]}/summary?event={eid}')
        out = {}
        for t in ((d or {}).get('boxscore') or {}).get('players', []):
            for g in t.get('statistics', []):
                labels = g.get('labels') or []
                keys = g.get('keys') or []
                for a in g.get('athletes', []):
                    st = a.get('stats') or []
                    if not st: continue
                    row = dict(zip(labels, st)); row.update({'_k_'+k2: v for k2, v in zip(keys, st)})
                    out[norm(a['athlete']['displayName'])] = row
        self.boxes[k] = out
        return out

def stat_val(sport, stat, row):
    if sport == 'nba':
        tot = 0.0
        for lab in NBA[stat]:
            v = num(row.get(lab))
            if v is None: return None
            tot += v
        return tot
    def one(name):
        if name == 'points':
            g, a = one('goals'), one('assists')
            return None if g is None or a is None else g + a
        for lab in NHL.get(name, []):
            if lab in row and num(row[lab]) is not None: return num(row[lab])
        for k2 in NHL_KEYS.get(name, []):
            if '_k_'+k2 in row and num(row['_k_'+k2]) is not None: return num(row['_k_'+k2])
        return None
    return one(stat)

def check_leg(espn, lt, side, m):
    """Return (state or None, detail)."""
    parts = lt.split('-')
    if len(parts) < 4: return None, ''
    ser = parts[0]
    if ser not in SERIES: return None, ''
    sport, stat = SERIES[ser]
    dc, code = parts[1][:7], parts[1][7:]
    try:
        ymd = dt.datetime.strptime(dc, '%y%b%d').strftime('%Y%m%d')
    except Exception:
        return None, ''
    thr = num(parts[-1])
    if thr is None: return None, ''
    title = (m or {}).get('yes_sub_title') or (m or {}).get('title') or ''
    mm = re.match(r'\s*(.+?):\s*(\d+)\+', title)
    if not mm: return None, ''
    player = mm.group(1).strip()
    e = espn.find(sport, ymd, code)
    if not e or e['state'] == 'pre': return None, ''
    row = espn.players(sport, e['id']).get(norm(player))
    if row is None: return None, ''
    v = stat_val(sport, stat, row)
    if v is None: return None, ''
    yes = side == 'yes'
    det = f'{player} {stat} {v:g} vs {thr:g}+'
    if v >= thr:
        return ('won' if yes else 'lost'), det + (' (final)' if e['state']=='post' else ' (live, already reached)')
    if e['state'] == 'post':
        return ('lost' if yes else 'won'), det + ' (final)'
    return None, det

def main():
    d = json.load(open(LT))
    rows = [r for r in d.get('rows', []) if r.get('platform') == 'Kalshi' and not r.get('closed') and r.get('ticker')]
    if not rows: print('postcheck: no open Kalshi rows'); return
    espn = ESPNData(); changed = []; report = []
    for r in rows:
        c = kget('/trade-api/v2/markets/' + r['ticker'])
        legs = ((c or {}).get('market') or {}).get('mve_selected_legs') or []
        if not legs: continue
        lost, won_extra = [], 0
        for l in legs:
            lt, side = l['market_ticker'], l['side']
            m = (kget('/trade-api/v2/markets/' + lt) or {}).get('market') or {}
            res = m.get('result') or ''
            if res in ('yes', 'no'):
                continue  # compute.py already applies settled results
            st, det = check_leg(espn, lt, side, m)
            if st == 'lost': lost.append(f"{(m.get('yes_sub_title') or lt)} {'YES' if side=='yes' else 'NO'} · {det}")
        report.append((r['name'].strip(), len(legs), lost))
        if lost and r.get('status') != 'lost':
            r['lost'] = max(int(r.get('lost') or 0), len(lost)); r['open'] = max(0, int(r.get('open') or 0) - len(lost))
            r['status'] = 'lost'; r['hit_pct'] = 0.0; r['ev'] = 0.0
            if 'model_kind' in r:   # model win chance is 0 once a leg has missed
                r['model_pct'] = 0.0; r['model_kind'] = 'lost'
            dg = [{'leg': x, 'state': 'lost', 'p_now': 0.0, 'p_pre': None, 'detail': 'decided by box score (Kalshi not yet settled)'} for x in lost]
            r['danger'] = dg + [x for x in (r.get('danger') or [])]
            changed.append(r['name'].strip())
    for n, nl, lost in report:
        print('postcheck:', n, 'legs', nl, 'box-score lost:', lost or 'none')
    if not changed:
        print('postcheck: nothing to change'); return
    slot = d['page_slot']; names = set(changed)
    loststake = 0.0
    for s in slot.get('rows', []):
        if s.get('platform') == 'Kalshi' and s.get('name','').strip() in names:
            src = next(r for r in rows if r['name'].strip() == s['name'].strip())
            s['status'] = 'lost'; s['bucket'] = 'busted'; s['hit'] = 0.0; s['back'] = 0.0; s['max_reach'] = 0.0
            if 'model_kind' in s:
                s['model'] = 0.0; s['model_kind'] = 'lost'
            s['lost'] = src['lost']; s['open'] = src['open']
            s['danger'] = [{'leg': x['leg'], 'state': 'lost', 'p': 0.0, 'detail': x['detail']} for x in src['danger'] if x.get('state') == 'lost']
            s['danger_total'] = len(s['danger'])
    live = [s for s in slot.get('rows', []) if s.get('platform') == 'Kalshi']
    slot['n_alive'] = sum(1 for s in slot.get('rows', []) if s.get('bucket') == 'alive')
    slot['n_busted'] = sum(1 for s in slot.get('rows', []) if s.get('bucket') == 'busted')
    slot['kalshi_ev'] = round(sum((s.get('payout') or 0) * (s.get('hit') or 0) / 100 for s in live if s.get('bucket') == 'alive'), 4)
    best = max([s for s in live if s.get('bucket') == 'alive'], key=lambda s: s.get('hit') or 0, default=None)
    if isinstance(slot.get('best_full'), dict) and (best is None or slot['best_full'].get('name','').strip() in names):
        slot['best_full'] = {'name': best['name'].strip() if best else '', 'pct': best.get('hit') if best else -1, 'partial': False}
    if isinstance(slot.get('best_back'), dict) and slot['best_back'].get('name','').strip() in names:
        slot['best_back'] = {'name': best['name'].strip() if best else '', 'pct': best.get('hit') if best else -1}
    summ = d.get('summary', {})
    for k in ('n_alive', 'n_busted', 'kalshi_ev'):
        if k in summ: summ[k] = slot[k]
    now = dt.datetime.now(PT)
    d['generated_at'] = now.isoformat()
    slot['updated'] = now.strftime('%b ') + str(now.day) + now.strftime(', ') + now.strftime('%I:%M %p').lstrip('0') + ' PT'
    d['postcheck'] = {'at': d['generated_at'], 'busted_by_box_score': changed}
    tmp = LT + f'.postcheck.{os.getpid()}.tmp'
    with open(tmp, 'w') as fh: json.dump(d, fh, indent=1, ensure_ascii=False)
    os.replace(tmp, LT)
    print('postcheck: marked busted ->', changed)

if __name__ == '__main__':
    try:
        main()
    except Exception as ex:
        print('postcheck: error, latest.json left as is:', type(ex).__name__, ex)
