#!/usr/bin/env python3
"""CoS-065 Track 1A: >=80% / >=90% busted-leg autopsy catalog.
Read-only on inputs. Reads data/real_kalshi_combos.jsonl, cached Kalshi public market objects
(/tmp/cos065/all_leg_markets.json, fetched via research/live_snipe/kq.py GET), ESPN public summaries
(/tmp/cos065/espn/*), and Dec 22/23 receipts. Writes only into this folder.
Run: nice -n 15 python3 build_catalog.py
"""
import json, csv, collections, statistics, re, glob, os, unicodedata, datetime

REPO = '/workspace/master-betting'
OUT = os.path.join(REPO, 'research/results_grading/cos065_bust_autopsy')
TMP = '/tmp/cos065'
MON = {m: i for i, m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'], 1)}

def med(vs):
    vs = sorted(v for v in vs if v is not None)
    return statistics.median(vs) if vs else None

def tier(v):
    if v is None: return 'missing'
    if v >= 0.90: return '>=90%'
    if v >= 0.80: return '80-90%'
    return '<80%'

def slate_of(tk):
    m = re.search(r'-(\d\d)([A-Z]{3})(\d\d)', tk)
    return f"20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}" if m else None

SPORT = {'nba':'NBA','nhl':'NHL','nfl':'NFL','cbb':'NCAAB','cfb':'NCAAF','mlb':'MLB','cwbb':'NCAAWB'}
def sport_of(series, sfs=None):
    if sfs: return SPORT.get(sfs, sfs.upper())
    s = series
    if s.startswith('KXNCAAMB'): return 'NCAAB'
    if s.startswith('KXNCAAWB'): return 'NCAAWB'
    if s.startswith('KXNCAAF'): return 'NCAAF'
    for p, n in (('KXNBA','NBA'),('KXNHL','NHL'),('KXNFL','NFL'),('KXMLB','MLB')):
        if s.startswith(p): return n
    return 'OTHER'

STAT = {
 'KXNBA3PT':'3PM','KXNBA3PTPROT':'3PM','KXNBAAST':'AST','KXNBAASTPROT':'AST','KXNBAPTS':'PTS','KXNBAPTSPROT':'PTS',
 'KXNBAREB':'REB','KXNBAREBPROT':'REB','KXNBAPRA':'PRA','KXNBAPRAPROT':'PRA','KXNBASTL':'STL','KXNBABLK':'BLK',
 'KXNBASTOCK':'STL+BLK','KXNBA2DPROT':'double_double',
 'KXNBAGAME':'ML','KXNBASPREAD':'spread','KXNBATOTAL':'total','KXNBATEAMTOTAL':'team_total','KXNBA1H':'1H_ML','KXNBA1HTOTAL':'1H_total',
 'KXNHLPTS':'NHL_points','KXNHLGOAL':'NHL_goals','KXNHLAST':'NHL_assists','KXNHLGAME':'ML','KXNHLSPREAD':'spread','KXNHLTOTAL':'total',
 'KXNFLTD':'anytime_TD','KXNFLRECYDS':'rec_yds','KXNFLRECYDSPROT':'rec_yds','KXNFLRSHYDS':'rush_yds','KXNFLRSHYDSPROT':'rush_yds',
 'KXNFLREC':'receptions','KXNFLRECPROT':'receptions','KXNFLPASSYDS':'pass_yds','KXNFLPASSYDSPROT':'pass_yds',
 'KXNFLPASSTDS':'pass_TD','KXNFLPASSTDSPROT':'pass_TD','KXNFLPASSCOMP':'pass_comp','KXNFLPASSINT':'pass_INT','KXNFLRRYDS':'rush+rec_yds',
 'KXNFLGAME':'ML','KXNFLSPREAD':'spread','KXNFLTOTAL':'total','KXNFLTEAMTOTAL':'team_total',
 'KXNCAAMBGAME':'ML','KXNCAAMBSPREAD':'spread','KXNCAAMBTOTAL':'total','KXNCAAMB1H':'1H_ML','KXNCAAMB1HTOTAL':'1H_total',
 'KXNCAAFGAME':'ML','KXNCAAFSPREAD':'spread','KXNCAAFTOTAL':'total','KXNCAAFTEAMTOTAL':'team_total','KXNCAAF1H':'1H_ML',
 'KXNCAAF1HTOTAL':'1H_total','KXNCAAF1QSPREAD':'1Q_spread','KXNCAAWBGAME':'ML','KXMLBGAME':'ML',
}
LOWCOUNT = {'AST','3PM','STL','BLK','NHL_goals','anytime_TD','receptions','NHL_points','NHL_assists','pass_TD','STL+BLK'}
PLAYER_PROP_STATS = {'3PM','AST','PTS','REB','PRA','STL','BLK','STL+BLK','double_double','NHL_points','NHL_goals','NHL_assists',
                     'anytime_TD','rec_yds','rush_yds','receptions','pass_yds','pass_TD','pass_comp','pass_INT','rush+rec_yds'}

def line_of(m):
    fs = m.get('floor_strike')
    if m.get('strike_type') == 'greater' and fs is not None:
        return fs + 0.5
    return None

def parse_num(ev):
    s = str(ev if ev is not None else '').strip()
    if re.fullmatch(r'-?\d+(\.\d+)?', s): return float(s)
    mm = re.match(r'(-?\d+) ', s)
    if mm: return float(mm.group(1))
    return None

def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z ]', '', s)
    s = re.sub(r'\b(jr|sr|ii|iii|iv|v)\b', '', s)
    return ' '.join(s.split())

# ---------------- ESPN helpers ----------------
def espn_date(iso):
    # ESPN dates are UTC; games at night ET are next-day UTC
    dt = datetime.datetime.fromisoformat(iso.replace('Z', '+00:00'))
    et = dt - datetime.timedelta(hours=5)  # EST; close enough for date matching (+/-1 day window)
    return et.date()

def load_espn(lg):
    C = json.load(open(f'{TMP}/espn_compact.json'))[lg]
    games = []
    for g in C:
        dt = datetime.datetime.fromisoformat(g['date'].replace('Z', '+00:00')) - datetime.timedelta(hours=5)
        games.append(dict(g, date=dt.date()))
    return games

NFL_ALIAS = {'JAC':'JAX','LAR':'LAR','WSH':'WSH','WAS':'WSH'}
NHL_ALIAS = {'NJ':'NJD','SJ':'SJS','TB':'TBL','LA':'LAK','UTA':'UTAH'}
def team_match(code, abbrs, alias):
    cands = {code, alias.get(code, code)}
    return [a for a in abbrs if a in cands]

def find_game(games, slate, code_a_b, alias):
    d0 = datetime.date.fromisoformat(slate)
    hits = []
    for g in games:
        if abs((g['date'] - d0).days) > 1: continue
        ab = list(g['teams'])
        # split code into two team codes
        ok = False
        for i in range(2, len(code_a_b) - 1):
            a, b = code_a_b[:i], code_a_b[i:]
            ma, mb = team_match(a, ab, alias), team_match(b, ab, alias)
            if ma and mb and ma[0] != mb[0]:
                ok = True; break
        if ok: hits.append(g)
    if len(hits) == 1: return hits[0], None
    if not hits: return None, 'no_espn_game_match'
    # prefer exact date
    ex = [g for g in hits if g['date'] == d0]
    if len(ex) == 1: return ex[0], None
    return None, 'ambiguous_espn_game_match'

def nfl_player_stats(g):
    return g['players'], g['tds']

def espn_actual(tk, side, m, stat, nfl_games, nhl_games):
    """Return (actual, source, note) from ESPN for markets whose Kalshi expiration_value is not numeric."""
    series = tk.split('-')[0]
    parts = tk.split('-')
    slate = slate_of(tk)
    title = m.get('title', '')
    if series.startswith('KXNFL'):
        g, err = find_game(nfl_games, slate, parts[1][7:], NFL_ALIAS)
        if g is None: return None, None, err
        if g['status'] != 'Final': return None, None, 'espn_game_not_final'
        sc = {a: float(t.get('score')) for a, t in g['teams'].items()}
        home = [a for a, t in g['teams'].items() if t.get('homeAway') == 'home'][0]
        away = [a for a, t in g['teams'].items() if t.get('homeAway') == 'away'][0]
        src = f"espn_nfl_summary_{g['id']}"
        if stat in ('spread', 'team_total'):
            code = re.match(r'([A-Z]+)', parts[2]).group(1)
            mt = team_match(code, list(sc), NFL_ALIAS)
            if len(mt) != 1: return None, None, 'team_code_unmatched'
            me = mt[0]; opp = [a for a in sc if a != me][0]
            return (sc[me] - sc[opp]) if stat == 'spread' else sc[me], src, f"{away} {int(sc[away])}, {home} {int(sc[home])}"
        if stat == 'total':
            return sum(sc.values()), src, f"{away} {int(sc[away])}, {home} {int(sc[home])}"
        if stat == 'ML':
            return None, src, f"final {away} {int(sc[away])}, {home} {int(sc[home])}"
        ps, tds = nfl_player_stats(g)
        name = norm(title.split(':')[0].replace(' (Protected)', ''))
        p = ps.get(name)
        def gi(d, k):
            try: return float(d.get(k))
            except Exception: return None
        if stat == 'anytime_TD':
            if p is None and tds.get(name, 0) == 0: return None, None, 'player_not_in_espn_box'
            bt = g.get('boxtd', {})
            if name in bt: return float(bt[name]), src, 'td_from_espn_box_td_columns'
            if name in tds: return float(tds[name]), src, 'td_from_espn_scoring_plays'
            return None, None, 'player_not_in_espn_box'
        if p is None: return None, None, 'player_not_in_espn_box'
        if stat == 'pass_yds':
            v = gi(p.get('passing', {}), 'YDS'); return (v if v is not None else 0.0), src, None
        if stat == 'pass_TD':
            v = gi(p.get('passing', {}), 'TD'); return (v if v is not None else 0.0), src, None
        if stat == 'rush_yds':
            v = gi(p.get('rushing', {}), 'YDS'); return (v if v is not None else 0.0), src, None
        if stat == 'rec_yds':
            v = gi(p.get('receiving', {}), 'YDS'); return (v if v is not None else 0.0), src, None
        if stat == 'receptions':
            v = gi(p.get('receiving', {}), 'REC'); return (v if v is not None else 0.0), src, None
        if stat == 'rush+rec_yds':
            a = gi(p.get('rushing', {}), 'YDS') or 0.0; b = gi(p.get('receiving', {}), 'YDS') or 0.0
            return a + b, src, None
        return None, None, 'stat_not_mapped'
    if series in ('KXNHLTOTAL', 'KXNHLSPREAD'):
        g, err = find_game(nhl_games, slate, parts[1][7:], NHL_ALIAS)
        if g is None: return None, None, err
        if not g['status'].startswith('Final'): return None, None, 'espn_game_not_final'
        sc = {a: float(t.get('score')) for a, t in g['teams'].items()}
        src = f"espn_nhl_summary_{g['id']}"
        note = ', '.join(f"{a} {int(v)}" for a, v in sc.items())
        if series == 'KXNHLTOTAL':
            return sum(sc.values()), src, note
        code = re.match(r'([A-Z]+)', parts[2]).group(1)
        mt = team_match(code, list(sc), NHL_ALIAS)
        if len(mt) != 1: return None, None, 'team_code_unmatched'
        me = mt[0]; opp = [a for a in sc if a != me][0]
        return sc[me] - sc[opp], src, note
    return None, None, 'no_espn_source'

def consistency(result, side_yes_is_over, line, actual, stat):
    """Check that actual vs line agrees with Kalshi result. Returns True/False/None."""
    if actual is None or line is None or result not in ('yes', 'no'): return None
    if stat == 'double_double': return None
    implied = 'yes' if actual > line - 0.5 - 1e-9 and actual >= round(line) else 'no'
    # N+ markets: YES iff actual >= N = line (line is integer N)
    implied = 'yes' if actual >= round(line) else 'no'
    return implied == result

# ---------------- load inputs ----------------
def load_all():
    rows = [json.loads(l) for l in open(os.path.join(REPO, 'data/real_kalshi_combos.jsonl')) if l.strip()]
    latest = {}
    for d in rows:
        if d.get('row_type') == 'leg_grades':
            latest[d['ticker']] = d
    M = json.load(open(f'{TMP}/all_leg_markets.json'))
    keep = ('title','strike_type','floor_strike','expiration_value','result','status','yes_sub_title')
    M = {t: {k: m.get(k) for k in keep} for t, m in M.items()}
    return rows, latest, M


# ======================= MAIN BUILD =======================
def price_bucket(v):
    if v is None: return 'missing'
    if v < 0.80: return '<0.80'
    if v < 0.85: return '0.80-0.85'
    if v < 0.90: return '0.85-0.90'
    if v < 0.95: return '0.90-0.95'
    return '0.95-1.00'

def model_bucket(v):
    return price_bucket(v)

def r4(v):
    return None if v is None else round(v, 4)

def main():
    rows, latest, M = load_all()
    nfl = load_espn('nfl'); nhl = load_espn('nhl')
    checked_at = datetime.datetime.now().astimezone().isoformat(timespec='seconds')

    # ---------- historical ticket-legs from latest leg_grades row per ticket ----------
    TL = []  # ticket-leg records
    for t, d in latest.items():
        tag = d.get('tag') or t.split('-')[-1]
        for l in d['legs']:
            tk, side = l['market_ticker'], l['side']
            m = M[tk]
            res = m.get('result') or ''
            outcome = l['outcome']
            outcome_src = 'leg_grades'
            if outcome == 'unfinalized' and res in ('yes', 'no', 'scalar'):
                outcome = 'void' if res == 'scalar' else ('hit' if res == side else 'miss')
                outcome_src = 'kalshi_public_market_refetch_dec23'
            mp, pc, cu, pa = l.get('model_p'), l.get('p_cal'), l.get('cal_use'), l.get('p_adj')
            mh = mp if mp is not None else (pc if pc is not None else cu)
            TL.append(dict(ticket=t, tag=tag, market_ticker=tk, side=side, series=tk.split('-')[0],
                           sport=sport_of(tk.split('-')[0], l.get('sport_from_series')),
                           outcome=outcome, outcome_src=outcome_src, result=res, model_p=mp, p_cal=pc, cal_use=cu, p_adj=pa,
                           model_hier=mh, side_ask=l.get('side_ask'), scope='historical', slate=slate_of(tk)))
    # ---------- unique legs ----------
    U = collections.OrderedDict()
    for r in TL:
        U.setdefault((r['market_ticker'], r['side']), []).append(r)
    UL = []
    for (tk, side), rs in U.items():
        mp = med([r['model_p'] for r in rs]); pc = med([r['p_cal'] for r in rs]); cu = med([r['cal_use'] for r in rs])
        mh = mp if mp is not None else (pc if pc is not None else cu)
        asks = sorted(set(r['side_ask'] for r in rs if r['side_ask'] is not None))
        mhs = sorted(set(round(x, 6) for x in (r['model_hier'] for r in rs) if x is not None))
        UL.append(dict(market_ticker=tk, side=side, series=rs[0]['series'], sport=rs[0]['sport'], outcome=rs[0]['outcome'],
                       outcome_src=rs[0]['outcome_src'], result=rs[0]['result'], model_p=mp, p_cal=pc, cal_use=cu,
                       model_hier=mh, side_ask=med(asks), asks_all=asks, mh_all=mhs,
                       model_mixed=len(set(tier(x) for x in mhs)) > 1, ask_mixed=len(set(tier(x) for x in asks)) > 1,
                       tickets=[(r['ticket'], r['tag']) for r in rs], n_tickets=len(rs), scope='historical', slate=slate_of(tk)))
    return rows, latest, M, nfl, nhl, TL, UL, checked_at


# ======================= ACTUALS, MARGINS, TAGS =======================
def actual_for(tk, side, m, stat, nfl, nhl, result):
    """Return dict(actual, actual_source, actual_note, signed_known)."""
    series = tk.split('-')[0]
    ev = m.get('expiration_value')
    a = parse_num(ev)
    src = 'kalshi_expiration_value' if a is not None else None
    note = None
    if a is None and (series.startswith('KXNFL') or series in ('KXNHLTOTAL', 'KXNHLSPREAD')) and stat != 'ML':
        a, src, note = espn_actual(tk, side, m, stat, nfl, nhl)
        if a is None: src = None
    if stat == 'ML' or stat == '1H_ML':
        return dict(actual=None, actual_source='kalshi_expiration_value', actual_note=f"kalshi expiration_value: {ev}", signed_known=False)
    if stat in ('spread', '1Q_spread') and a is not None:
        # expiration_value for spreads is signed only in some series; if result == no and value > line it is the
        # opponent's winning margin (unsigned). Keep signed value only when it is consistent with the result.
        ln = line_of(m)
        if result == 'yes' and a >= round(ln):
            return dict(actual=a, actual_source=src, actual_note=note, signed_known=True)
        if result == 'no' and a < round(ln):
            # could be signed negative (team lost) or small positive (won by less); both < line, fine for margin
            return dict(actual=a, actual_source=src, actual_note=note, signed_known=True)
        return dict(actual=None, actual_source=src, actual_note=f"spread expiration_value {ev} not signed for the named team (result {result}); margin not derivable", signed_known=False)
    if a is None:
        return dict(actual=None, actual_source=None, actual_note=note or f"expiration_value not numeric: {ev}", signed_known=False)
    return dict(actual=a, actual_source=src, actual_note=note, signed_known=True)

def margin_for(side, stat, line, actual):
    if actual is None or line is None: return None
    N = round(line)
    if side == 'no':
        return actual - N          # 0 = landed exactly on N
    return N - actual              # 1 = missed by 1

def failure_tags(side, stat, line, actual, margin, sport, result):
    tags = []
    N = round(line) if line is not None else None
    if stat == 'ML' or stat == '1H_ML':
        tags.append('heavy_fav_ml_upset' if stat == 'ML' else 'heavy_fav_1h_ml_upset')
        return tags
    if side == 'no':
        tags.append('no_side_threshold_reached')
        if margin is not None:
            if abs(margin) < 1e-9:
                tags.append('exact_boundary_inclusive_n_plus')
            if stat in LOWCOUNT and N is not None and N <= 4:
                tags.append('low_count_discrete_no_variance')
            if margin >= 2:
                tags.append('fat_tail_overshoot')
            elif margin == 1:
                tags.append('no_overshoot_by_one')
        else:
            tags.append('actual_unavailable')
    else:
        if stat in ('spread', '1Q_spread'):
            tags.append('yes_spread_cover_miss')
        elif stat in ('total', 'team_total', '1H_total'):
            tags.append('yes_total_under_miss')
        else:
            tags.append('yes_floor_miss')
        if margin is not None:
            if margin == 1: tags.append('yes_miss_by_one')
            elif margin >= 2 and stat in PLAYER_PROP_STATS: tags.append('yes_miss_by_two_plus')
        else:
            tags.append('actual_unavailable')
    if stat == 'double_double':
        tags = [t for t in tags if t not in ('exact_boundary_inclusive_n_plus',)]
    return tags

# ======================= TONIGHT (DEC 23) =======================
def load_tonight():
    D = json.load(open(f'{TMP}/open_legs2.json'))
    tick, mkt = D['tick'], D['mkt']
    rows = [json.loads(l) for l in open(os.path.join(REPO, 'data/real_kalshi_combos.jsonl')) if l.strip()]
    tag = {}
    for d in rows:
        t = d.get('ticker') or d.get('market_ticker')
        if t and (d.get('tag') or d.get('ticket_id')): tag[t] = d.get('tag') or d.get('ticket_id')
    receipts = {}
    for t in tick:
        for f in sorted(glob.glob(os.path.join(REPO, 'data/real_bets/dec2[23]*receipt*.json'))):
            d = json.load(open(f))
            if (d.get('ticker') or d.get('mve') or d.get('market_ticker')) != t: continue
            for x in d.get('legs') or []:
                k = (x.get('market_ticker') or x.get('ticker'), x.get('side') or 'yes')
                receipts.setdefault(k, []).append(dict(ticket=tag.get(t), file=os.path.basename(f), model_p=x.get('model_p'),
                                                       cal_p=x.get('cal_p'), side_ask=x.get('side_ask'), raw_model_p=x.get('raw_model_p')))
    # ESPN NBA live box
    players = {}
    for f in glob.glob(f'{TMP}/espn/nba_4*.json'):
        d = json.load(open(f))
        for tm in d['boxscore']['players']:
            for st in tm['statistics']:
                for a in st['athletes']:
                    players[norm(a['athlete']['displayName'])] = dict(team=tm['team']['abbreviation'], stats=dict(zip(st['labels'], a.get('stats', []))),
                                                                       dnp=a.get('didNotPlay'), starter=a.get('starter'), game=os.path.basename(f)[4:-5])
    sb = json.load(open(f'{TMP}/espn/nba_sb.json'))
    games = {}
    for e in sb['events']:
        c = e['competitions'][0]
        games[e['shortName']] = dict(id=e['id'], status=e['status']['type']['description'], period=e['status'].get('period'),
                                     score={t['team']['abbreviation']: int(t.get('score') or 0) for t in c['competitors']},
                                     lines={t['team']['abbreviation']: [int(x.get('displayValue') or 0) for x in t.get('linescores', [])] for t in c['competitors']})
    held = collections.defaultdict(set)
    for t, legs in tick.items():
        for l in legs: held[(l['market_ticker'], l['side'])].add(tag.get(t) or t.split('-')[-1])
    return D, tick, mkt, tag, receipts, players, games, held

NBA_STAT = {'KXNBA3PT':'3PT','KXNBA3PTPROT':'3PT','KXNBAAST':'AST','KXNBAASTPROT':'AST','KXNBAPTS':'PTS','KXNBAPTSPROT':'PTS',
            'KXNBAREB':'REB','KXNBAREBPROT':'REB','KXNBAPRA':'PRA','KXNBAPRAPROT':'PRA','KXNBASTL':'STL','KXNBABLK':'BLK'}
def live_stat(p, kind):
    st = p['stats']
    if p['dnp'] or not st: return None
    g = lambda k: int(st.get(k) or 0)
    if kind in ('PTS','REB','AST','STL'): return g(kind)
    if kind == '3PT': return int((st.get('3PT') or '0-0').split('-')[0])
    if kind == 'PRA': return g('PTS') + g('REB') + g('AST')
    return None

NBA_ALIAS = {'UTA':'UTAH', 'GSW':'GS', 'NOP':'NO', 'SAS':'SA', 'NYK':'NY'}
def nba_game_for(tk, games):
    code = tk.split('-')[1][7:]
    for name, g in games.items():
        away, home = [x.strip() for x in name.split('@')]
        for i in range(2, len(code) - 1):
            a, b = code[:i], code[i:]
            if NBA_ALIAS.get(a, a) == away and NBA_ALIAS.get(b, b) == home:
                return name, g, NBA_ALIAS.get(a, a), NBA_ALIAS.get(b, b)
    return None, None, None, None

def tonight_legs():
    D, tick, mkt, tag, receipts, players, games, held = load_tonight()
    out = []
    for (tk, side), tags in held.items():
        m = mkt[tk]; series = tk.split('-')[0]; stat = STAT.get(series, series)
        res = m.get('result') or ''
        status = 'open'; outcome = None; actual = None; asrc = None; note = []
        if res in ('yes', 'no'):
            status = 'kalshi_' + m.get('status')
            outcome = 'hit' if res == side else 'miss'
            actual = parse_num(m.get('expiration_value'))
            asrc = 'kalshi_expiration_value' if actual is not None else None
        elif res == 'scalar':
            status = 'kalshi_' + m.get('status'); outcome = 'void'
        else:
            # live check
            if series in NBA_STAT:
                name = m['title'].split(':')[0]
                p = players.get(norm(name))
                ln = line_of(m)
                if p is not None:
                    v = live_stat(p, NBA_STAT[series])
                    if v is not None:
                        actual = v; asrc = 'espn_nba_live_box_' + p['game']
                        if side == 'no' and ln is not None and v >= round(ln):
                            status = 'live_busted_irreversible'; outcome = 'miss'
                            note.append(f"live ESPN box: {v} with {p['stats'].get('MIN')} min played; stat cannot decrease")
                        else:
                            status = 'live_in_progress'
                    else:
                        status = 'live_dnp_or_no_stats'
                else:
                    status = 'not_started_or_no_box'
            elif series == 'KXNBA1H':
                name, g, away, home = nba_game_for(tk, games)
                code = tk.split('-')[2]
                team = NBA_ALIAS.get(code, code)
                if g and g['period'] is not None and (g['period'] >= 3 or g['status'] in ('Halftime',) or g['status'].startswith('Final')):
                    h1 = {k: sum(v[:2]) for k, v in g['lines'].items()}
                    opp = [k for k in h1 if k != team][0]
                    won = h1[team] > h1[opp]
                    note.append(f"ESPN 1st half: {team} {h1[team]}, {opp} {h1[opp]} ({name}); Kalshi status {m.get('status')}")
                    if side == 'yes' and not won:
                        status = 'decided_in_game_1h_final_kalshi_pending'; outcome = 'miss'
                    else:
                        status = 'decided_in_game_1h_final_kalshi_pending'; outcome = 'hit' if side == 'yes' else 'miss'
                else:
                    status = 'live_in_progress' if g and g['status'] != 'Scheduled' else 'not_started'
            elif series in ('KXNBATOTAL',):
                name, g, away, home = nba_game_for(tk, games)
                ln = line_of(m)
                if g:
                    tot = sum(g['score'].values())
                    if side == 'no' and ln is not None and tot >= round(ln) and not g['status'].startswith('Final'):
                        status = 'live_busted_irreversible'; outcome = 'miss'; actual = tot
            else:
                status = 'open'
        rc = receipts.get((tk, side), [])
        mp = med([x['model_p'] for x in rc]); pc = med([x['cal_p'] for x in rc]); ask = med([x['side_ask'] for x in rc])
        mh = mp if mp is not None else pc
        out.append(dict(market_ticker=tk, side=side, series=series, sport=sport_of(series), stat=stat, title=m.get('title'),
                        line=line_of(m), status=status, outcome=outcome, kalshi_status=m.get('status'), result=res,
                        actual=actual, actual_source=asrc, note='; '.join(note), tags=sorted(tags),
                        model_p=mp, p_cal=pc, model_hier=mh, side_ask=ask,
                        receipt_detail=[dict(ticket=x['ticket'], model_p=x['model_p'], cal_p=x['cal_p'], side_ask=x['side_ask']) for x in rc],
                        yes_bid=m.get('yes_bid_dollars'), yes_ask=m.get('yes_ask_dollars'), expiration_value=m.get('expiration_value'),
                        fetched_at=D.get('fetched_at')))
    return out, D.get('fetched_at')


# ======================= OUTPUT =======================
def ge(v, t): return v is not None and v >= t - 1e-12

def fmt(v, n=4):
    if v is None: return ''
    if isinstance(v, float):
        return round(v, n)
    return v

def build():
    rows, latest, M, nfl, nhl, TL, UL, checked_at = main()
    tonight, tonight_fetched = tonight_legs()

    # ---------- historical unique-leg universe ----------
    for u in UL:
        m = M[u['market_ticker']]
        u['stat'] = STAT.get(u['series'], u['series'])
        u['line'] = line_of(m)
        u['title'] = m.get('title')
        u['expiration_value'] = m.get('expiration_value')
        u['model_source_hier'] = 'model_p' if u['model_p'] is not None else ('p_cal' if u['p_cal'] is not None else ('cal_use' if u['cal_use'] is not None else None))

    # ticket-leg qualification uses its own recorded values
    for r in TL:
        r['stat'] = STAT.get(r['series'], r['series'])

    def qualifies_u(u, t, basis):
        if basis == 'model': return ge(u['model_hier'], t)
        if basis == 'market': return ge(u['side_ask'], t)
        return ge(u['model_hier'], t) or ge(u['side_ask'], t)
    def qualifies_tl(r, t, basis):
        if basis == 'model': return ge(r['model_hier'], t)
        if basis == 'market': return ge(r['side_ask'], t)
        return ge(r['model_hier'], t) or ge(r['side_ask'], t)

    decided_u = [u for u in UL if u['outcome'] in ('hit', 'miss')]
    decided_tl = [r for r in TL if r['outcome'] in ('hit', 'miss')]

    headline = {}
    for view, data in (('unique', decided_u), ('ticket_leg', decided_tl)):
        q = qualifies_u if view == 'unique' else qualifies_tl
        headline[view] = {}
        for t, tn in ((0.8, 'ge80'), (0.9, 'ge90')):
            for basis in ('model', 'market', 'union'):
                sub = [x for x in data if q(x, t, basis)]
                nb = sum(1 for x in sub if x['outcome'] == 'miss')
                mh = [x['model_hier'] for x in sub if x['model_hier'] is not None]
                ak = [x['side_ask'] for x in sub if x['side_ask'] is not None]
                headline[view][f'{tn}_{basis}'] = dict(graded=len(sub), busts=nb, hits=len(sub) - nb,
                    realized_hit_rate=r4(1 - nb / len(sub)) if sub else None,
                    mean_model_hier=r4(statistics.mean(mh)) if mh else None, n_with_model=len(mh),
                    mean_side_ask=r4(statistics.mean(ak)) if ak else None, n_with_ask=len(ak))
        # all decided
        nb = sum(1 for x in data if x['outcome'] == 'miss')
        headline[view]['all_decided'] = dict(graded=len(data), busts=nb, realized_hit_rate=r4(1 - nb / len(data)))
    # strict model_p only
    for view, data in (('unique', decided_u), ('ticket_leg', decided_tl)):
        for t, tn in ((0.8, 'ge80'), (0.9, 'ge90')):
            sub = [x for x in data if ge(x['model_p'], t)]
            nb = sum(1 for x in sub if x['outcome'] == 'miss')
            headline[view][f'{tn}_model_p_strict'] = dict(graded=len(sub), busts=nb, realized_hit_rate=r4(1 - nb / len(sub)) if sub else None)

    # coverage / missing
    miss_u = [u for u in decided_u if u['outcome'] == 'miss']
    coverage = dict(
        latest_leg_grades_tickets=len(latest), ticket_legs=len(TL), unique_legs=len(UL),
        unique_outcomes=dict(collections.Counter(u['outcome'] for u in UL)),
        ticket_leg_outcomes=dict(collections.Counter(r['outcome'] for r in TL)),
        unique_model_hier_source=dict(collections.Counter(str(u['model_source_hier']) for u in UL)),
        unique_with_side_ask=sum(1 for u in UL if u['side_ask'] is not None),
        unique_missing_both_model_and_ask=sum(1 for u in UL if u['model_hier'] is None and u['side_ask'] is None),
        unique_misses_missing_both=sum(1 for u in miss_u if u['model_hier'] is None and u['side_ask'] is None),
        unique_misses_total=len(miss_u),
        unique_model_tier_mixed_across_tickets=sum(1 for u in UL if u['model_mixed']),
        unique_ask_tier_mixed_across_tickets=sum(1 for u in UL if u['ask_mixed']),
        unfinalized_leg_resolved_by_refetch=[f"{u['market_ticker']} {u['side']} -> {u['outcome']}" for u in UL if u['outcome_src'] != 'leg_grades'],
    )
    # model-only / market-only flags among >=80 union busts
    ub = [u for u in miss_u if qualifies_u(u, 0.8, 'union')]
    coverage['unique_ge80_union_busts'] = len(ub)
    coverage['unique_ge80_busts_model_only'] = sum(1 for u in ub if ge(u['model_hier'], .8) and not ge(u['side_ask'], .8) and u['side_ask'] is not None)
    coverage['unique_ge80_busts_market_only'] = sum(1 for u in ub if ge(u['side_ask'], .8) and not ge(u['model_hier'], .8) and u['model_hier'] is not None)
    coverage['unique_ge80_busts_model_missing'] = sum(1 for u in ub if u['model_hier'] is None)
    coverage['unique_ge80_busts_ask_missing'] = sum(1 for u in ub if u['side_ask'] is None)
    coverage['unique_ge80_busts_model_below80_ask_missing'] = sum(1 for u in ub if u['side_ask'] is None and not ge(u['model_hier'], .8))
    coverage['unique_ge80_busts_ask_below80_model_missing'] = sum(1 for u in ub if u['model_hier'] is None and not ge(u['side_ask'], .8))

    # ---------- catalog rows ----------
    cat = []
    exposure_qual = collections.Counter(); exposure_all = collections.Counter()
    for r in TL:
        k = (r['market_ticker'], r['side'])
        exposure_all[k] += 1
        if r['outcome'] == 'miss' and qualifies_tl(r, 0.8, 'union'):
            exposure_qual[k] += 1
    for u in sorted(ub, key=lambda u: (u['slate'] or '', u['sport'], u['market_ticker'], u['side'])):
        k = (u['market_ticker'], u['side'])
        m = M[u['market_ticker']]
        ai = actual_for(u['market_ticker'], u['side'], m, u['stat'], nfl, nhl, u['result'])
        mg = margin_for(u['side'], u['stat'], u['line'], ai['actual'])
        tags = failure_tags(u['side'], u['stat'], u['line'], ai['actual'], mg, u['sport'], u['result'])
        notes = []
        if ai['actual_note']: notes.append(ai['actual_note'])
        if ai['actual_source'] and ai['actual_source'] != 'kalshi_expiration_value': notes.append('actual from ' + ai['actual_source'])
        if u['model_mixed']: notes.append(f"model tier differs across tickets: {u['mh_all']}")
        if u['ask_mixed']: notes.append(f"ask tier differs across tickets: {u['asks_all']}; median used")
        if u['model_hier'] is None: notes.append('no model probability recorded')
        if u['side_ask'] is None: notes.append('no side_ask recorded')
        if u['outcome_src'] != 'leg_grades': notes.append('leg_grades had this leg unfinalized; graded from Kalshi public market refetch')
        cat.append(dict(
            source_scope='historical', slate_date=u['slate'], market_ticker=u['market_ticker'], series=u['series'], sport=u['sport'],
            stat_type=u['stat'], title=u['title'], line=fmt(u['line'], 1), side=u['side'],
            market_price_ask=fmt(u['side_ask']), model_p=fmt(u['model_p']), p_cal=fmt(u['p_cal']), cal_use=fmt(u['cal_use']),
            model_hier=fmt(u['model_hier']), model_hier_source=u['model_source_hier'],
            prob_tier_model=tier(u['model_hier']), prob_tier_market=tier(u['side_ask']),
            prob_gap_model_minus_ask=fmt(u['model_hier'] - u['side_ask']) if (u['model_hier'] is not None and u['side_ask'] is not None) else None,
            ge80_model=ge(u['model_hier'], .8), ge80_market=ge(u['side_ask'], .8),
            ge90_model=ge(u['model_hier'], .9), ge90_market=ge(u['side_ask'], .9),
            ge90_union=ge(u['model_hier'], .9) or ge(u['side_ask'], .9),
            result=u['result'], expiration_value=u['expiration_value'], actual_stat_num=fmt(ai['actual'], 1), actual_source=ai['actual_source'],
            bust_margin=fmt(mg, 1), ticket_exposure_count=exposure_qual[k], ticket_exposure_count_all_tickets=exposure_all[k],
            sample_ticket_tags=';'.join(sorted(set(tg for _, tg in u['tickets'] if tg))[:8]),
            failure_mode_tags=';'.join(tags), context_verified=False,
            context_note='unverified_context: no box-score/injury/lineup context checked for game-context causes',
            tonight_status='', notes=' | '.join(notes)))

    # tonight rows
    tonight_misses = [x for x in tonight if x['outcome'] == 'miss']
    tonight_rows = []
    for x in sorted(tonight_misses, key=lambda x: x['market_ticker']):
        # model: use model_p; p_cal only if it differs from ask (Dec 22 receipts store cal_p == side_ask with raw_model_p null)
        mp = x['model_p']
        pc = x['p_cal']
        pc_is_ask_copy = pc is not None and x['side_ask'] is not None and abs(pc - x['side_ask']) < 1e-9 and mp is None
        mh = mp if mp is not None else (None if pc_is_ask_copy else pc)
        m = dict(title=x['title'], floor_strike=(x['line'] - 0.5) if x['line'] is not None else None, strike_type='greater' if x['line'] is not None else 'structured', expiration_value=x['expiration_value'])
        actual = x['actual']
        mg = margin_for(x['side'], x['stat'], x['line'], actual)
        tags = failure_tags(x['side'], x['stat'], x['line'], actual, mg, x['sport'], x['result'])
        notes = []
        if x['note']: notes.append(x['note'])
        if pc_is_ask_copy: notes.append('receipt cal_p equals side_ask and raw_model_p is null: treated as no model probability')
        if mh is None: notes.append('no model probability recorded')
        if x['side_ask'] is None: notes.append('no placement receipt found (untracked fill); side_ask unknown')
        if x['receipt_detail']:
            notes.append('receipts: ' + '; '.join(f"{d['ticket']} model_p={fmt(d['model_p'])} cal_p={fmt(d['cal_p'])} ask={d['side_ask']}" for d in x['receipt_detail']))
        qual = ge(mh, .8) or ge(x['side_ask'], .8)
        tonight_rows.append(dict(
            source_scope='dec23_tonight', slate_date=slate_of(x['market_ticker']), market_ticker=x['market_ticker'], series=x['series'], sport=x['sport'],
            stat_type=x['stat'], title=x['title'], line=fmt(x['line'], 1), side=x['side'],
            market_price_ask=fmt(x['side_ask']), model_p=fmt(mp), p_cal=fmt(pc), cal_use=None,
            model_hier=fmt(mh), model_hier_source=('model_p' if mp is not None else ('p_cal' if mh is not None else None)),
            prob_tier_model=tier(mh), prob_tier_market=tier(x['side_ask']),
            prob_gap_model_minus_ask=fmt(mh - x['side_ask']) if (mh is not None and x['side_ask'] is not None) else None,
            ge80_model=ge(mh, .8), ge80_market=ge(x['side_ask'], .8), ge90_model=ge(mh, .9), ge90_market=ge(x['side_ask'], .9),
            ge90_union=ge(mh, .9) or ge(x['side_ask'], .9),
            result=x['result'] if x['result'] else ('live_yes_implied' if x['side'] == 'no' else 'live_no_implied'),
            expiration_value=x['expiration_value'], actual_stat_num=fmt(actual, 1), actual_source=x['actual_source'],
            bust_margin=fmt(mg, 1), ticket_exposure_count=len(x['tags']), ticket_exposure_count_all_tickets=len(x['tags']),
            sample_ticket_tags=';'.join(x['tags']), failure_mode_tags=';'.join(tags), context_verified=False,
            context_note='unverified_context: game-context causes not checked',
            tonight_status=x['status'], notes=' | '.join(notes), in_ge80_catalog=qual))
    return dict(headline=headline, coverage=coverage, cat=cat, tonight_rows=tonight_rows, tonight=tonight,
                UL=UL, TL=TL, decided_u=decided_u, decided_tl=decided_tl, checked_at=checked_at, tonight_fetched=tonight_fetched,
                qualifies_u=qualifies_u, qualifies_tl=qualifies_tl)
if __name__ == '__main__' and os.environ.get('COS065_BUILD'):
    B = build()
    print(json.dumps(B['headline'], indent=1))
    print(json.dumps(B['coverage'], indent=1))
    print('catalog rows', len(B['cat']), 'tonight miss rows', len(B['tonight_rows']))

# ======================= BUCKETS =======================
def bucket_tables(B):
    decided_u, decided_tl = B['decided_u'], B['decided_tl']
    out = []
    totals = {}
    for basis in ('market', 'model'):
        for t, tn in ((0.8, 'ge80'), (0.9, 'ge90')):
            totals[(basis, tn, 'u')] = sum(1 for u in decided_u if u['outcome'] == 'miss' and (ge(u['side_ask'], t) if basis == 'market' else ge(u['model_hier'], t)))
            totals[(basis, tn, 'tl')] = sum(1 for r in decided_tl if r['outcome'] == 'miss' and (ge(r['side_ask'], t) if basis == 'market' else ge(r['model_hier'], t)))
    for basis in ('market', 'model'):
        keyf_u = (lambda x: price_bucket(x['side_ask'])) if basis == 'market' else (lambda x: model_bucket(x['model_hier']))
        groups_u = collections.defaultdict(list); groups_tl = collections.defaultdict(list)
        for u in decided_u:
            groups_u[(u['sport'], u['stat'], u['side'], keyf_u(u))].append(u)
        for r in decided_tl:
            groups_tl[(r['sport'], r['stat'], r['side'], keyf_u(r))].append(r)
        for k in sorted(set(groups_u) | set(groups_tl)):
            us = groups_u.get(k, []); ts = groups_tl.get(k, [])
            ub = sum(1 for u in us if u['outcome'] == 'miss'); tb = sum(1 for r in ts if r['outcome'] == 'miss')
            mh = [u['model_hier'] for u in us if u['model_hier'] is not None]
            ak = [u['side_ask'] for u in us if u['side_ask'] is not None]
            hr = (len(us) - ub) / len(us) if us else None
            mmh = statistics.mean(mh) if mh else None
            mak = statistics.mean(ak) if ak else None
            row = dict(bucket_basis=basis, sport=k[0], stat_type=k[1], side=k[2], bucket=k[3],
                       unique_graded=len(us), unique_busts=ub, unique_hits=len(us) - ub,
                       unique_bust_rate=r4(ub / len(us)) if us else None,
                       unique_realized_hit_rate=r4(hr),
                       ticket_leg_graded=len(ts), ticket_leg_busts=tb,
                       ticket_leg_bust_rate=r4(tb / len(ts)) if ts else None,
                       mean_model_hier=r4(mmh), n_unique_with_model=len(mh),
                       mean_side_ask=r4(mak), n_unique_with_ask=len(ak),
                       calib_gap_hit_minus_model=r4(hr - mmh) if (hr is not None and mmh is not None) else None,
                       calib_gap_hit_minus_ask=r4(hr - mak) if (hr is not None and mak is not None) else None)
            for tn in ('ge80', 'ge90'):
                tu, tt = totals[(basis, tn, 'u')], totals[(basis, tn, 'tl')]
                inb = k[3] in (('0.80-0.85', '0.85-0.90', '0.90-0.95', '0.95-1.00') if tn == 'ge80' else ('0.90-0.95', '0.95-1.00'))
                row[f'share_of_{tn}_busts_unique'] = r4(ub / tu) if (inb and tu) else None
                row[f'share_of_{tn}_busts_ticket_leg'] = r4(tb / tt) if (inb and tt) else None
                row[f'share_of_{tn}_bust_exposure_ticket_leg'] = row[f'share_of_{tn}_busts_ticket_leg']
            out.append(row)
    return out, totals

CAT_COLS = ['bust_id','source_scope','slate_date','market_ticker','series','sport','stat_type','title','line','side','market_price_ask',
            'model_p','p_cal','cal_use','model_hier','model_hier_source','prob_tier_model','prob_tier_market','prob_gap_model_minus_ask',
            'ge80_model','ge80_market','ge90_model','ge90_market','ge90_union','result','expiration_value','actual_stat_num','actual_source',
            'bust_margin','ticket_exposure_count','ticket_exposure_count_all_tickets','sample_ticket_tags','failure_mode_tags',
            'context_verified','context_note','tonight_status','notes']

def write_outputs():
    B = build()
    cat = B['cat']
    tonight_in = [r for r in B['tonight_rows'] if r['in_ge80_catalog']]
    tonight_out = [r for r in B['tonight_rows'] if not r['in_ge80_catalog']]
    allrows = cat + tonight_in
    for i, r in enumerate(allrows, 1):
        r['bust_id'] = f'B{i:04d}'
    for i, r in enumerate(tonight_out, 1):
        r['bust_id'] = f'TX{i:03d}'
    def clean(r):
        return {c: ('' if r.get(c) is None else r.get(c)) for c in CAT_COLS}
    with open(os.path.join(OUT, 'bust_catalog.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=CAT_COLS); w.writeheader()
        for r in allrows: w.writerow(clean(r))
    with open(os.path.join(OUT, 'tonight_misses_outside_ge80_catalog.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=CAT_COLS); w.writeheader()
        for r in tonight_out: w.writerow(clean(r))
    buckets, totals = bucket_tables(B)
    bcols = list(buckets[0].keys())
    with open(os.path.join(OUT, 'bucket_summary.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=bcols); w.writeheader()
        for r in buckets: w.writerow({c: ('' if r[c] is None else r[c]) for c in bcols})
    meta = dict(generated_at_pt=B['checked_at'], tonight_kalshi_fetch_pt=B['tonight_fetched'],
                headline=B['headline'], coverage=B['coverage'],
                bucket_bust_totals={f'{b}|{t}|{v}': n for (b, t, v), n in totals.items()},
                catalog_rows=len(allrows), catalog_historical_rows=len(cat), catalog_tonight_rows=len(tonight_in),
                tonight_misses_outside_catalog=len(tonight_out))
    json.dump(dict(meta=meta, rows=[{c: r.get(c) for c in CAT_COLS} for r in allrows],
                   tonight_misses_outside_ge80_catalog=[{c: r.get(c) for c in CAT_COLS} for r in tonight_out],
                   tonight_all_held_legs_status=[dict(market_ticker=x['market_ticker'], side=x['side'], status=x['status'], outcome=x['outcome'],
                                                      kalshi_status=x['kalshi_status'], result=x['result'], tickets=x['tags']) for x in B['tonight']]),
              open(os.path.join(OUT, 'bust_catalog.json'), 'w'), indent=1, default=str)
    json.dump(dict(meta=meta, buckets=buckets), open(os.path.join(OUT, 'bucket_summary.json'), 'w'), indent=1, default=str)
    json.dump(dict(meta=meta, tonight_rows=B['tonight_rows']), open(f'{TMP}/build_meta.json', 'w'), indent=1, default=str)
    return meta, buckets

if __name__ == '__main__':
    meta, buckets = write_outputs()
    print(json.dumps({k: v for k, v in meta.items() if k != 'headline'}, indent=1, default=str))
