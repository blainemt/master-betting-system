"""Build one row per ticket-leg for every settled Kalshi combo that has a final-regrade row.
Reads data/real_kalshi_combos.jsonl (read-only), fetches public box scores/game logs (cached),
writes research/loss_autopsy/legs_all.jsonl."""
import json, re, collections, datetime as dt, unicodedata, sys
sys.path.insert(0, '/workspace/master-betting/research/loss_autopsy')
import fetch
ROOT = fetch.ROOT
OUT = ROOT + 'research/loss_autopsy/legs_all.jsonl'
MON = {'JAN':1,'FEB':2,'MAR':3,'APR':4,'MAY':5,'JUN':6,'JUL':7,'AUG':8,'SEP':9,'OCT':10,'NOV':11,'DEC':12}

SUFFIX = re.compile(r'\b(JR|SR|II|III|IV)\.?$', re.I)
def clean_name(s):
    return SUFFIX.sub('', (s or '').strip()).strip()

def norm(s):
    s = clean_name(s)
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode()
    return re.sub(r'[^A-Z]', '', s.upper())

def tdate(ticker):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', ticker)
    return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{m.group(3)}"

def sport_of(t):
    if t.startswith('KXNBA'): return 'nba'
    if t.startswith('KXNHL'): return 'nhl'
    if t.startswith('KXNCAAMB'): return 'cbb'
    if t.startswith('KXNFL'): return 'nfl'
    return '?'

def fnum(x):
    try: return float(x)
    except Exception: return None

def pt(s):
    if not s: return None
    try:
        s = s.replace('Z', '+00:00')
        return dt.datetime.fromisoformat(s)
    except Exception:
        return None

LEGGRADES = {}
LEGGRADE_FROM = '2026-12-08'   # only slates after the Dec 8 autopsy use this path; earlier rows unchanged

def load_tickets():
    rows = [json.loads(l) for l in open(ROOT + 'data/real_kalshi_combos.jsonl') if l.strip()]
    fr = {}
    for r in rows:
        if r.get('event') == 'missed_legs_final_regrade':
            fr[r['ticker']] = r          # later rows supersede earlier (Q5 complete regrade)
    # Dec 9 extension: settled tickets (slate >= LEGGRADE_FROM) that have a complete Results & Grading leg_grades row but no
    # missed_legs_final_regrade row (e.g. Dec 8 FW1-FW3). Missed/void sets come from the per-leg Kalshi outcomes.
    lg = {}
    for r in rows:
        if r.get('row_type') == 'leg_grades' and r.get('ticker'): lg[r['ticker']] = r
    LEGGRADES.clear(); LEGGRADES.update(lg)
    for r in rows:
        t = r.get('ticker')
        if r.get('event') != 'settlement' or not t or t in fr or r.get('won') is not False: continue
        g = lg.get(t)
        if not g or not g.get('graded_complete') or g.get('n_unfinalized'): continue
        if not g['legs'] or min(tdate(x['market_ticker']) for x in g['legs']) < LEGGRADE_FROM: continue
        fr[t] = dict(tag=r['tag'], n_legs=g['n_legs'], n_missed_final=g['n_miss'], won=False, pnl=r['pnl'], stake=r['stake'],
                     settled_time=r['settled_time'], from_leg_grades=True,
                     missed_legs_final=[dict(ticker=x['market_ticker'], side=x['side']) for x in g['legs'] if x.get('outcome') == 'miss'],
                     voided_legs=[dict(ticker=x['market_ticker'], side=x['side']) for x in g['legs'] if x.get('outcome') == 'void'])
    # Dec 10: newer final_regrade rows (e.g. DEC09A) omit won/pnl/stake/settled_time; fill them from the settlement row
    st = {r['ticker']: r for r in rows if r.get('event') == 'settlement' and r.get('ticker')}
    for t, g in fr.items():
        s0 = st.get(t) or {}
        for k in ('won', 'pnl', 'stake', 'settled_time'):
            if k not in g: g[k] = s0.get(k)
        # Partial corrections omit the full leg-grade lists. Recover all misses and
        # voids from complete per-leg grades; the correction itself lists only new misses.
        if 'n_missed_final' not in g:
            full = lg.get(t) or {}
            if not full.get('graded_complete') or full.get('n_unfinalized') or not full.get('legs'):
                raise ValueError(f'Incomplete final grading for autopsy ticket {t}')
            g = dict(g)
            g['missed_legs_final'] = [
                dict(ticker=x.get('market_ticker') or x['ticker'], side=x['side'])
                for x in full['legs'] if x.get('outcome') == 'miss'
            ]
            g['voided_legs'] = [
                dict(ticker=x.get('market_ticker') or x['ticker'], side=x['side'])
                for x in full['legs'] if x.get('outcome') == 'void'
            ]
            g['n_missed_final'] = len(g['missed_legs_final'])
            for k in ('pnl', 'stake', 'won', 'settled_time'):
                if g.get(k) is None:
                    g[k] = s0.get(k)
            fr[t] = g
    src = {}
    for r in rows:
        # Newer fills store mve as an object; older fills store the market ticker.
        mve = r.get('mve')
        if isinstance(mve, dict):
            mve = mve.get('market_ticker')
        candidates = (mve, r.get('ticker'))
        key = next((c for c in candidates if isinstance(c, str) and c in fr), None)
        if key and isinstance(r.get('legs'), list) and r['legs'] and isinstance(r['legs'][0], dict) and 'ticker' in r['legs'][0]:
            src.setdefault(key, r)
    tickets = []
    for t, g in fr.items():
        s = src.get(t)
        legs = []
        placed = None
        if s:
            legs = s['legs']
            placed = s.get('ts_rfq') or s.get('ts_pt') or s.get('placed_at')
        elif g['tag'] == 'Q5COT2EIU':
            lf = json.load(open(ROOT + 'data/real_bets/blaine_nov30_nfl_spreads_12leg_Q5COT2EIU_20261130_legs.json'))
            legs = [dict(ticker=x['market_ticker'], side=x['side'], leg=x.get('yes_sub_title'), market='KXNFLSPREAD') for x in lf]
            placed = '2026-11-30T19:46:44-08:00'
        elif g['tag'] == 'J7A2Q2TVG':
            # 5 YES moneylines per LEDGER.md line 1555; tickers for non-missed legs reconstructed (marked)
            legs = [dict(ticker='KXNBAGAME-26DEC07BKNCHI-CHI', side='yes', leg='Chicago Bulls win', market='KXNBAGAME', ask_note='prior-day 0.55 per Results & Grading; not logged'),
                    dict(ticker='KXNBAGAME-26DEC07CHATOR-TOR', side='yes', leg='Toronto wins', market='KXNBAGAME', reconstructed=True),
                    dict(ticker='KXNBAGAME-26DEC07GSWNOP-GSW', side='yes', leg='Golden State wins', market='KXNBAGAME', reconstructed=True),
                    dict(ticker='KXNBAGAME-26DEC07MIAIND-IND', side='yes', leg='Indiana wins', market='KXNBAGAME', reconstructed=True),
                    dict(ticker='KXNFLGAME-26DEC07DALSEA-SEA', side='yes', leg='Seattle wins', market='KXNFLGAME', reconstructed=True)]
            placed = '2026-12-07T15:28:00-08:00'
        missed = {(m.get('ticker') or m['market_ticker'], m['side']) for m in g.get('missed_legs_final') or []}
        voided = {(m.get('ticker') or m['market_ticker'], m['side']) for m in g.get('voided_legs') or []}
        reuse = set(s.get('reused_legs') or []) if s else set()
        tickets.append(dict(from_leg_grades=bool(g.get('from_leg_grades')), tag=g['tag'], ticker=t, n_legs=g['n_legs'], n_missed=g['n_missed_final'], won=g['won'],
                            pnl=g['pnl'], stake=g['stake'], settled=g['settled_time'], placed=placed,
                            slate_date=(s or {}).get('slate_date'), model_floor=(s or {}).get('model_floor'),
                            target_multiple=(s or {}).get('target_multiple'), legs=legs, missed=missed, voided=voided, reuse=reuse,
                            ticket_reuse_flag=bool((s or {}).get('reuse'))))
    return tickets

# ---------- box resolution ----------
ALIAS = {'UTAH':'UTA','GS':'GSW','NO':'NOP','SA':'SAS','NY':'NYK','WSH':'WAS','SJS':'SJ','NJD':'NJ','LAK':'LA','TBL':'TB','WAS':'WSH','LV':'VGK','JAX':'JAC'}
def variants(a):
    v = {a}
    if a in ALIAS: v.add(ALIAS[a])
    for k, x in ALIAS.items():
        if x == a: v.add(k)
    return v

_sb = {}
_start = {}
def find_event(sport, date, code):
    """Return (event_id, away, home, away_score, home_score) for a Kalshi game code like CLECHI."""
    key = (sport, date, code)
    if key in _sb: return _sb[key]
    res = None
    if sport == 'nhl':
        d = fetch.nhl_score(date) or {}
        for g in d.get('games', []):
            a, h = g['awayTeam']['abbrev'], g['homeTeam']['abbrev']
            if code in {x + y for x in variants(a) for y in variants(h)}:
                res = (str(g['id']), a, h, g['awayTeam'].get('score'), g['homeTeam'].get('score')); _start[key] = g.get('startTimeUTC'); break
    else:
        d = fetch.espn_scoreboard(sport, date.replace('-', '')) or {}
        for e in d.get('events', []):
            cs = e['competitions'][0]['competitors']
            a = [c for c in cs if c['homeAway'] == 'away'][0]; h = [c for c in cs if c['homeAway'] == 'home'][0]
            A, H = a['team']['abbreviation'], h['team']['abbreviation']
            if code in {x + y for x in variants(A) for y in variants(H)}:
                res = (e['id'], A, H, fnum(a.get('score')), fnum(h.get('score'))); _start[key] = e.get('date'); break
    _sb[key] = res
    return res

def mins(s):
    if s in (None, '', '--'): return None
    s = str(s)
    if ':' in s:
        m, sec = s.split(':'); return int(m) + int(sec) / 60
    return fnum(s)

_nba_box = {}
def nba_players(eid):
    if eid in _nba_box: return _nba_box[eid]
    d = fetch.espn_summary('nba', eid) or {}
    out = []
    for t in (d.get('boxscore') or {}).get('players', []):
        tm = t['team']['abbreviation']
        for b in t['statistics']:
            keys = b['keys']
            for a in b['athletes']:
                st = dict(zip(keys, a.get('stats') or []))
                th = st.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted', '')
                out.append(dict(team=tm, id=a['athlete']['id'], name=a['athlete']['displayName'], short=a['athlete'].get('shortName', ''),
                                jersey=str(a['athlete'].get('jersey', '')), dnp=bool(a.get('didNotPlay')), reason=a.get('reason', ''),
                                starter=a.get('starter'), min=mins(st.get('minutes')), pts=fnum(st.get('points')), reb=fnum(st.get('rebounds')),
                                ast=fnum(st.get('assists')), stl=fnum(st.get('steals')), blk=fnum(st.get('blocks')), threes=fnum(th.split('-')[0]) if '-' in th else None))
    _nba_box[eid] = out
    return out

_nhl_box = {}
def nhl_players(gid):
    if gid in _nhl_box: return _nhl_box[gid]
    d = fetch.nhl_box(gid) or {}
    out = []
    for side in ('awayTeam', 'homeTeam'):
        tm = (d.get(side) or {}).get('abbrev')
        for pos in ('forwards', 'defense'):
            for a in ((d.get('playerByGameStats') or {}).get(side) or {}).get(pos, []):
                out.append(dict(team=tm, id=a['playerId'], name=a['name']['default'], jersey=str(a['sweaterNumber']), pos=a.get('position'),
                                min=mins(a.get('toi')), pts=a.get('points'), goals=a.get('goals'), ast=a.get('assists'), sog=a.get('sog'), ppg=a.get('powerPlayGoals')))
    _nhl_box[gid] = out
    return out

def match_player(players, name, jersey, teamcands):
    nm = norm(name)
    last = norm(clean_name(name).split()[-1]) if name else ''
    cands = [p for p in players if (not teamcands or p['team'] in teamcands)]
    for p in cands:
        if norm(p['name']) == nm: return p
    if jersey:
        js = [p for p in cands if p['jersey'] == jersey]
        for p in js:
            if last and last in norm(p['name']): return p
        if len(js) == 1: return js[0]
    ls = [p for p in cands if last and norm(p['name']).endswith(last)]
    if len(ls) == 1: return ls[0]
    return None

STATK = {'KXNBAPTS': 'pts', 'KXNBAREB': 'reb', 'KXNBAAST': 'ast', 'KXNBA3PT': 'threes', 'KXNHLPTS': 'pts',
         # Dec 9: markets first seen on the Dec 8 slate (no earlier ticket used them)
         'KXNBASTL': 'stl', 'KXNBABLK': 'blk', 'KXNHLGOAL': 'goals', 'KXNHLAST': 'ast'}

def parse_prop(l):
    t = l['ticker']; parts = t.split('-')
    game = parts[1][7:]
    pseg = parts[2]
    thr = fnum(parts[3]) if len(parts) > 3 else None
    jm = re.search(r'(\d+)$', pseg)
    jersey = jm.group(1) if jm else ''
    return game, pseg, jersey, thr

# ---------- pregame history ----------
def nba_hist(aid, before):
    d = fetch.nba_gamelog(aid) or {}
    names = d.get('names') or []
    evs = d.get('events') or {}
    out = []
    for st in d.get('seasonTypes', []):
        if 'Regular' not in st.get('displayName', '') and 'Cup' not in st.get('displayName', ''):
            continue
        for c in st.get('categories', []):
            for e in c.get('events', []) or []:
                gd = (evs.get(e['eventId']) or {}).get('gameDate', '')[:10]
                s = dict(zip(names, e['stats']))
                th = s.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted', '')
                out.append(dict(date=gd, eid=e['eventId'], min=mins(s.get('minutes')), pts=fnum(s.get('points')), reb=fnum(s.get('totalRebounds')),
                                ast=fnum(s.get('assists')), stl=fnum(s.get('steals')), blk=fnum(s.get('blocks')), threes=fnum(th.split('-')[0]) if '-' in th else None))
    # ESPN gameDate is UTC; a 7 PM PT game shows next UTC day. Exclude the game itself by event id later.
    out = [r for r in out if r['date'] and r['date'] <= before]
    out.sort(key=lambda r: r['date'])
    return out

def nhl_hist(pid, before):
    d = fetch.nhl_gamelog(pid) or {}
    out = [dict(date=g['gameDate'], gid=str(g['gameId']), min=mins(g.get('toi')), pts=g.get('points'), ppp=g.get('powerPlayPoints'), sog=g.get('shots'), goals=g.get('goals'), ast=g.get('assists'))
           for g in d.get('gameLog', [])]
    out = [r for r in out if r['date'] < before]
    out.sort(key=lambda r: r['date'])
    return out

def feat_from_hist(h, stat, thr, side, exclude_id=None, idk='eid'):
    h = [r for r in h if r.get(idk) != exclude_id]
    h = [r for r in h if r.get('min') not in (None, 0)]
    l5 = h[-5:]; l10 = h[-10:]
    f = {}
    f['n_prior'] = len(h)
    f['l5_min'] = round(sum(r['min'] for r in l5) / len(l5), 2) if l5 else None
    f['season_min'] = round(sum(r['min'] for r in h) / len(h), 2) if h else None
    vals10 = [r[stat] for r in l10 if r.get(stat) is not None]
    if thr is not None and vals10:
        reach = sum(1 for v in vals10 if v >= thr) / len(vals10)
        f['l10_reach'] = round(reach, 3)
        f['l10_side_rate'] = round(reach if side == 'yes' else 1 - reach, 3)
        f['l10_mean'] = round(sum(vals10) / len(vals10), 2)
    if 'ppp' in (h[-1] if h else {}):
        f['l10_ppp'] = sum((r.get('ppp') or 0) for r in l10)
    return f

def main():
    tickets = load_tickets()
    rows = []
    hist_cache = {}
    for T in tickets:
        placed = pt(T['placed'])
        for l in T['legs']:
            t = l['ticker']; side = l['side']; sp = sport_of(t)
            d = tdate(t)
            key = (t, side)
            res = 'miss' if key in T['missed'] else ('void' if key in T['voided'] else 'hit')
            ask = fnum(l.get('side_ask')) or fnum(l.get('live_ask'))
            if ask is None and l.get('ask') is not None:
                a = fnum(l['ask']); ask = a if side == 'yes' else (None if a is None else a)
            tip = pt(l.get('tip')) if l.get('tip') and 'T' in str(l.get('tip')) else None
            lead_h = fnum(l.get('lead_h'))
            if lead_h is None and tip and placed:
                lead_h = round((tip - placed).total_seconds() / 3600, 2)
            if lead_h is None and placed and not tip:
                # no tip logged (Q5/J7): approximate tip as 10:00 AM PT on the game date (NFL early window) -> lower bound on lead
                approx = dt.datetime.fromisoformat(d + 'T10:00:00-08:00')
                lead_h = round((approx - placed).total_seconds() / 3600, 2)
                if lead_h < 0: lead_h = None
            r = dict(tag=T['tag'], combo=T['ticker'], date=d, slate_date=T['slate_date'] or d, placed=T['placed'], ticket_won=T['won'],
                     ticket_n_legs=T['n_legs'], ticket_n_missed=T['n_missed'], ticket_pnl=T['pnl'], ticket_reuse=T['ticket_reuse_flag'],
                     leg_reused_flag=t in T['reuse'], sport=sp, ticker=t, side=side, market=l.get('market') or t.split('-')[0],
                     player=l.get('leg'), team=l.get('team'), line=l.get('line'), ask=ask, model_p=fnum(l.get('model_p')),
                     p_adj=fnum(l.get('p_adj')), cal_use=fnum(l.get('cal_use')), cal_p=fnum(l.get('cal_p')), spread=fnum(l.get('side_spread') or l.get('spread')),
                     lead_h=lead_h, injury_at_entry=l.get('injury_at_entry'), floor_rule=l.get('floor_rule'), result=res,
                     reconstructed=bool(l.get('reconstructed')), ask_note=l.get('ask_note'),
                     p_source=l.get('p_source') or l.get('model_source'), live_state_reason=l.get('live_state_reason'),
                     ticket_from_leg_grades=bool(T.get('from_leg_grades')))
            gl = {(x['market_ticker'], x['side']): x for x in (LEGGRADES.get(T['ticker']) or {}).get('legs', [])}.get((t, side))
            if gl:
                r['kalshi_outcome'] = gl.get('outcome'); r['kalshi_value'] = gl.get('expiration_value')
                if r['p_source'] is None and gl.get('model_source'): r['p_source'] = gl['model_source']
            # ---- actuals ----
            try:
                if sp in ('nba', 'nhl') and r['market'] in STATK:
                    game, pseg, jersey, thr = parse_prop(l)
                    ev = find_event(sp, d, game)
                    r['thr'] = thr; r['stat'] = STATK[r['market']]
                    if ev:
                        eid, A, H, sa, sh = ev
                        r['event_id'] = eid; r['final'] = f"{A} {sa} @ {H} {sh}"
                        r['game_margin_abs'] = None if sa is None or sh is None else abs(sa - sh)
                        players = nba_players(eid) if sp == 'nba' else nhl_players(eid)
                        teamc = variants(A) | variants(H)
                        pteam = None
                        for tc in sorted(teamc, key=len, reverse=True):
                            if pseg.startswith(tc): pteam = tc; break
                        tcands = variants(pteam) if pteam else teamc
                        p = match_player(players, l.get('leg'), jersey, tcands)
                        if p:
                            r['actual'] = p.get(r['stat']); r['minutes'] = p.get('min'); r['dnp'] = p.get('dnp'); r['dnp_reason'] = p.get('reason')
                            r['starter'] = p.get('starter'); r['pos'] = p.get('pos'); r['player_id'] = p['id']; r['player_team'] = p['team']
                            my = sa if p['team'] in variants(A) else sh; op = sh if p['team'] in variants(A) else sa
                            if my is not None and op is not None: r['team_margin'] = my - op
                            hk = (sp, p['id'], d)
                            if hk not in hist_cache:
                                hist_cache[hk] = nba_hist(p['id'], (dt.date.fromisoformat(d) + dt.timedelta(days=1)).isoformat()) if sp == 'nba' else nhl_hist(p['id'], d)
                            h = hist_cache[hk]
                            if sp == 'nba':
                                # drop the game itself (by event id) and anything after it
                                h2 = [x for x in h if x['eid'] != eid and x['date'] <= d]
                                r.update(feat_from_hist(h2, r['stat'], thr, side, idk='eid'))
                            else:
                                r.update(feat_from_hist(h, r['stat'], thr, side, idk='gid'))
                elif sp in ('cbb', 'nfl', 'nba', 'nhl') and r['market'] in ('KXNCAAMBTOTAL', 'KXNCAAMBSPREAD', 'KXNCAAMBGAME', 'KXNCAAMBML', 'KXNFLSPREAD', 'KXNFLGAME', 'KXNBAGAME',
                                                                   'KXNBASPREAD', 'KXNBATOTAL', 'KXNBATEAMTOTAL', 'KXNHLSPREAD', 'KXNHLTOTAL', 'KXNHLGAME'):
                    parts = t.split('-'); game = parts[1][7:]; suf = parts[2]
                    sp2 = 'nfl' if 'NFL' in t else ('nba' if 'KXNBA' in t else ('nhl' if 'KXNHL' in t else 'cbb'))
                    ev = None
                    if sp2 == 'cbb' and l.get('game') and str(l.get('game')).isdigit():
                        s = fetch.espn_summary('cbb', str(l['game'])) or {}
                        cs = ((s.get('header') or {}).get('competitions') or [{}])[0].get('competitors', [])
                        if cs:
                            a = [c for c in cs if c['homeAway'] == 'away'][0]; h = [c for c in cs if c['homeAway'] == 'home'][0]
                            ev = (str(l['game']), a['team']['abbreviation'], h['team']['abbreviation'], fnum(a.get('score')), fnum(h.get('score')),
                                  a['team'].get('location', '') + '|' + a['team'].get('displayName', ''), h['team'].get('location', '') + '|' + h['team'].get('displayName', ''))
                    else:
                        e = find_event(sp2, d, game)
                        if e: ev = e + ('', '')
                    if ev:
                        eid, A, H, sa, sh, an, hn = ev
                        r['event_id'] = eid; r['final'] = f"{A} {sa} @ {H} {sh}"
                        r['game_margin_abs'] = abs(sa - sh) if sa is not None and sh is not None else None
                        if 'TEAMTOTAL' in t:
                            code = re.match(r'[A-Z]+', suf).group(0)
                            r['thr'] = fnum(re.sub(r'[^0-9.]', '', suf)) - 0.5; r['team_code'] = code
                            r['actual'] = sa if (game.startswith(code) or code in variants(A)) else sh
                        elif 'TOTAL' in t:
                            r['thr'] = fnum(re.sub(r'[^0-9.]', '', suf)) - 0.5
                            r['actual'] = sa + sh
                        else:
                            # team code = leading letters of suffix; decide which side it is
                            code = re.match(r'[A-Z]+', suf).group(0)
                            num = re.sub(r'[A-Z]', '', suf)
                            team_is_away = None
                            if game.startswith(code) and not game.endswith(code): team_is_away = True
                            elif game.endswith(code) and not game.startswith(code): team_is_away = False
                            elif code in variants(A) or A.startswith(code) or code.startswith(A): team_is_away = True
                            elif code in variants(H) or H.startswith(code) or code.startswith(H): team_is_away = False
                            else:
                                txt = norm(l.get('leg') or '')
                                if any(norm(x) and norm(x) in txt for x in an.split('|')): team_is_away = True
                                elif any(norm(x) and norm(x) in txt for x in hn.split('|')): team_is_away = False
                                elif game.startswith(code): team_is_away = True
                                elif game.endswith(code): team_is_away = False
                            if team_is_away is not None and sa is not None:
                                tm = (sa - sh) if team_is_away else (sh - sa)
                                r['team_code'] = code; r['team_margin'] = tm
                                r['thr'] = (fnum(num) - 0.5) if num else 0.0
                                r['actual'] = tm
            except Exception as e:
                r['actual_err'] = repr(e)[:200]
            # ---- Dec 9 (new slates only): Kalshi expiration value as actual when the box score didn't resolve; lead from event start ----
            if (r['slate_date'] or d) >= LEGGRADE_FROM:
                if r.get('actual') is None and r['market'] in STATK and fnum(r.get('kalshi_value')) is not None:
                    r['actual'] = fnum(r['kalshi_value']); r['actual_src'] = 'kalshi_expiration_value'
                    if r.get('thr') is None: r['thr'] = parse_prop(l)[3]
                st = _start.get((sp, d, t.split('-')[1][7:]))
                if st and placed and not l.get('tip'):
                    r['lead_h'] = round((pt(st) - placed).total_seconds() / 3600, 2); r['lead_h_src'] = 'event_start'
                if r.get('lead_h') is not None: r['placed_in_game'] = r['lead_h'] < 0
            # ---- margin (signed distance from the winning side; negative = missed by that much) ----
            a = r.get('actual'); thr = r.get('thr')
            if a is not None and thr is not None:
                if r['market'] in STATK:
                    # YES wins if a >= thr ; NO wins if a <= thr-1
                    r['margin'] = (a - thr) if side == 'yes' else ((thr - 1) - a)
                else:
                    # totals/spreads/ML: YES wins if a > thr (thr is x.5 or 0 for ML)
                    r['margin'] = (a - thr) if side == 'yes' else (thr - a)
            rows.append(r)
    with open(OUT, 'w') as fh:
        for r in rows:
            fh.write(json.dumps(r, default=str) + '\n')
    print('legs', len(rows), 'tickets', len(tickets))

if __name__ == '__main__':
    main()
