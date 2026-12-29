"""Per-game NHL parsing for the nhl_situ round. Reads cached PBP / shifts / box / right-rail only (no fetching).
Team-game and player-game rows; every field is an observation of THAT game (used only as history for later games,
except explicitly CTK fields: starter goalie, dressed lineup, referees)."""
import glob, gzip, json, os
from collections import defaultdict
from multiprocessing import Pool
import pandas as pd
from models.nhl_r2.pbp import parse_game as r2_parse, seconds

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data')
RAW = os.path.join(ROOT, 'raw')
CACHE = os.path.join(ROOT, 'projection_cache', 'nhl_situ')
FLIP = {'O': 'D', 'D': 'O', 'N': 'N'}


def _load(gid):
    with gzip.open(f'{RAW}/nhl_pbp/{gid}.json.gz', 'rt') as f: g = json.load(f)
    sh = []
    p = f'{RAW}/nhl_shifts/{gid}.json.gz'
    if os.path.exists(p):
        with gzip.open(p, 'rt') as f: sh = json.load(f)
    box = None
    for folder in ('nhl_box', 'nhl_v2/box'):
        p = f'{RAW}/{folder}/{gid}.json'
        if os.path.exists(p): box = json.load(open(p)); break
    rr = None
    p = f'{RAW}/nhl_rightrail/{gid}.json.gz'
    if os.path.exists(p):
        with gzip.open(p, 'rt') as f: rr = json.load(f)
    return g, sh, box, rr


def parse(gid):
    try:
        g, sh, box, rr = _load(gid)
    except Exception as e:
        return None
    if g.get('gameState') not in ('OFF', 'FINAL') or box is None: return None
    hid, aid = g['homeTeam']['id'], g['awayTeam']['id']
    ab = {hid: g['homeTeam']['abbrev'], aid: g['awayTeam']['abbrev']}
    roster = {p['playerId']: p for p in g.get('rosterSpots', [])}
    plays = sorted(g['plays'], key=lambda e: (e['periodDescriptor']['number'], seconds(e['timeInPeriod']), e.get('sortOrder') or 0))
    last_type = max((e['periodDescriptor'] for e in plays), key=lambda d: d['number'])['periodType']
    T = {t: defaultdict(float) for t in (hid, aid)}
    score = {hid: 0, aid: 0}; after2 = None
    # P3 empty-net-while-trailing spells
    spells = {hid: [], aid: []}; cur = {hid: None, aid: None}
    prev_t = None; prev_code = None
    def team_of(pid):
        r = roster.get(pid); return r['teamId'] if r else None
    def flush(t_now):
        pass
    for e in plays:
        per = e['periodDescriptor']; n = per['number']; typ = e['typeDescKey']; d = e.get('details') or {}
        t = seconds(e['timeInPeriod']); code = str(e.get('situationCode') or '')
        if n == 3 and per.get('periodType') == 'REG':
            # accumulate time since previous P3 event under previous code
            if prev_t is not None and len(prev_code or '') == 4:
                for team in (hid, aid):
                    gdig = int(prev_code[3]) if team == hid else int(prev_code[0])
                    opp = aid if team == hid else hid
                    if gdig == 0 and score[team] < score[opp]:
                        cur[team] = (cur[team] or 0) + (t - prev_t)
                    elif cur[team] is not None:
                        spells[team].append(cur[team]); cur[team] = None
            prev_t, prev_code = t, code
        if n == 3 and after2 is None: after2 = dict(score)
        if typ in ('shot-on-goal', 'missed-shot', 'blocked-shot', 'goal'):
            shooter = d.get('scoringPlayerId') if typ == 'goal' else d.get('shootingPlayerId')
            st = team_of(shooter) or (d.get('eventOwnerTeamId') if typ != 'blocked-shot' else None)
            if st in T:
                o = aid if st == hid else hid
                T[st]['cf'] += 1; T[o]['ca'] += 1
                if typ == 'blocked-shot': T[o]['blocks_made'] += 1
        if typ == 'goal' and per.get('periodType') != 'SO':
            st = d.get('eventOwnerTeamId'); o = aid if st == hid else hid
            if st in T and len(code) == 4:
                og = int(code[3]) if o == hid else int(code[0])
                own_sk = int(code[2]) if st == hid else int(code[1]); opp_sk = int(code[1]) if st == hid else int(code[2])
                if og == 0: T[st]['en_gf'] += 1; T[o]['en_ga'] += 1
                if own_sk > opp_sk and og == 1: T[st]['ppg_for'] += 1; T[o]['ppg_against'] += 1
            if st in score: score[st] += 1
        if typ == 'penalty' and d.get('typeCode') in ('MIN', 'MAJ'):
            st = d.get('eventOwnerTeamId')
            if st in T: T[st]['pens'] += 1
        if typ == 'faceoff':
            w = d.get('eventOwnerTeamId')
            if w in T: T[w]['fo_won'] += 1; T[hid]['fo_total'] += 1; T[aid]['fo_total'] += 1
        if typ == 'hit':
            st = d.get('eventOwnerTeamId')
            if st in T: T[st]['hits'] += 1
    for team in (hid, aid):
        if cur[team] is not None: spells[team].append(cur[team])
        T[team]['pull_secs'] = sum(s for s in spells[team] if s >= 20)
    # box
    pbg = box['playerByGameStats']; fin = {hid: box['homeTeam']['score'], aid: box['awayTeam']['score']}
    sog = {hid: box['homeTeam'].get('sog'), aid: box['awayTeam'].get('sog')}
    players = []; goalies = {}
    for side, team in (('homeTeam', hid), ('awayTeam', aid)):
        for grp in ('forwards', 'defense'):
            for p in pbg.get(side, {}).get(grp, []):
                toi = seconds(p.get('toi') or '0:00')
                if toi <= 0: continue
                players.append(dict(pid=p['playerId'], team=ab[team], pos='D' if grp == 'defense' else 'F', toi=toi,
                                    sog=p.get('sog', 0), points=p.get('points', 0), goals=p.get('goals', 0)))
        st = [p for p in pbg.get(side, {}).get('goalies', []) if p.get('starter')]
        if not st:
            st = sorted(pbg.get(side, {}).get('goalies', []), key=lambda p: -seconds(p.get('toi') or '0:00'))[:1]
        goalies[team] = (st[0]['playerId'], st[0].get('shotsAgainst', 0), seconds(st[0].get('toi') or '0:00')) if st else (None, 0, 0)
    # shifts: OZ/DZ starts + R2 PP-unit seconds
    starts = defaultdict(lambda: [0, 0])
    if sh:
        by = defaultdict(list)
        for s in sh:
            if s.get('typeCode') == 517: by[(int(s['period']), seconds(s['startTime']))].append(s)
        for e in plays:
            if e['typeDescKey'] != 'faceoff': continue
            d = e.get('details') or {}; z = d.get('zoneCode'); w = d.get('eventOwnerTeamId')
            if z not in ('O', 'D'): continue
            for s in by.get((e['periodDescriptor']['number'], seconds(e['timeInPeriod'])), []):
                zz = z if s['teamId'] == w else FLIP[z]
                starts[s['playerId']][0 if zz == 'O' else 1] += 1
    pp = {}
    if sh:
        try:
            r = r2_parse(g, sh); pl = r['players']
            team_pp = {}
            for _, x in pl.iterrows(): pp[int(x['pid'])] = x['pp_unit_seconds']
            tp = r['teams']
            for _, x in tp.iterrows(): team_pp[x['team']] = x['pp_unit_seconds']
        except Exception:
            pp = {}; team_pp = {}
    else:
        team_pp = {}
    for p in players:
        p['oz'], p['dz'] = starts.get(p['pid'], [0, 0])
        p['pp_sec'] = pp.get(p['pid']) if sh else None
        p['team_pp_sec'] = team_pp.get(p['team']) if sh else None
    refs = []
    if rr and rr.get('gameInfo'):
        refs = [x['fullName']['default'] for x in rr['gameInfo'].get('referees', [])]
    coach = {}
    if rr and rr.get('gameInfo'):
        for side, team in (('homeTeam', hid), ('awayTeam', aid)):
            coach[team] = ((rr['gameInfo'].get(side) or {}).get('headCoach') or {}).get('default')
    rows = []
    for team in (hid, aid):
        o = aid if team == hid else hid
        a2 = after2 or {hid: 0, aid: 0}
        res_pts = 2 if fin[team] > fin[o] else (1 if last_type in ('OT', 'SO') else 0)
        rows.append(dict(gid=str(g['id']), season=int(str(g['id'])[:4]), date=g['gameDate'], start=g['startTimeUTC'],
                         venue=(g.get('venue') or {}).get('default'), team=ab[team], opp=ab[o], home=team == hid,
                         gf=fin[team], ga=fin[o], sog_f=sog[team], sog_a=sog[o], res_pts=res_pts, ot=last_type in ('OT', 'SO'),
                         so=last_type == 'SO', trail2=a2[team] < a2[o], lead2=a2[team] > a2[o],
                         goalie=goalies[team][0], goalie_sa=goalies[team][1], goalie_toi=goalies[team][2],
                         refs=refs, coach=coach.get(team), has_shifts=bool(sh), has_refs=bool(refs),
                         **{k: T[team][k] for k in ('cf', 'ca', 'blocks_made', 'en_gf', 'en_ga', 'ppg_for', 'ppg_against', 'pens', 'fo_won', 'fo_total', 'hits', 'pull_secs')},
                         opp_pens=T[o]['pens']))
    for p in players: p['gid'] = str(g['id'])
    return rows, players


def build_all(procs=6):
    ids = sorted(os.path.basename(p)[:10] for p in glob.glob(f'{RAW}/nhl_pbp/*.json.gz'))
    ids = [i for i in ids if i[4:6] == '02']
    with Pool(procs) as pool: out = pool.map(parse, ids, chunksize=20)
    tg, pg = [], []
    for o in out:
        if o: tg += o[0]; pg += o[1]
    tg = pd.DataFrame(tg); pg = pd.DataFrame(pg)
    os.makedirs(CACHE, exist_ok=True)
    tg.to_pickle(f'{CACHE}/team_games.pkl'); pg.to_pickle(f'{CACHE}/player_games.pkl')
    return tg, pg

if __name__ == '__main__':
    tg, pg = build_all()
    print(len(tg), len(pg), tg.has_refs.mean(), tg.has_shifts.mean())
