#!/usr/bin/env python3
"""Classify Kalshi NHL busted legs into fat-tail modes, with counterfactual necessity and goalie context."""
import json, sys, collections
sys.path.insert(0, '/workspace/master-betting/research/nhl_specialist')
from cos065_pbp_autopsy import *
import pandas as pd
o = json.load(open(HERE + '/_kalshi_bust_autopsy.json'))
gf = pd.read_pickle(R + '/nhl/goalie_features_cache/team_goalie_flags.pkl')
gf['date'] = gf['date'].astype(str).str[:10]
gfi = {(int(r.gameId), r.team): r for r in gf.itertuples()}
pg = pd.read_pickle(R + '/nhl/goalie_features_cache/nhl_games.pkl')
pg = pg[pg.gameId.astype(str).str.startswith('2026')]
role = {(int(r.gameId), int(r.playerId)): r for r in pg.itertuples()}

def goalie_ctx(gid, team):
    a = gfi.get((gid, team))
    if a is None: return {}
    return dict(own_backup=bool(a.backup), opp_backup=bool(a.opp_backup), opp_gq=round(float(a.opp_g_q),3) if a.opp_g_q==a.opp_g_q else None,
                opp_starter=a.opp_starter, team_b2b=bool(a.team_b2b))

def classify_prop(r):
    ev = r['events']; fam = r['fam']; k = r['strike']
    sel = [e for e in ev if fam=='PTS' or (fam=='GOAL' and e['role']=='G') or (fam=='AST' and e['role'] in ('A1','A2'))]
    is_ot = lambda e: e['ptype'] == 'OT'
    is_en = lambda e: e['st'].startswith('eng')
    is_pp = lambda e: e['st'] == 'pp'
    n = len(sel)
    nec = dict(ot = n - sum(is_ot(e) for e in sel) < k,
               en = n - sum(is_en(e) and not is_ot(e) for e in sel) < k,
               pp = n - sum(is_pp(e) and not is_ot(e) for e in sel) < k)
    dec = sel[k-1] if n >= k else None
    if n < k: mode = 'settlement_mismatch'
    elif dec and is_ot(dec): mode = 'M4_OT'
    elif dec and is_en(dec): mode = 'M3_EN'
    elif dec and is_pp(dec): mode = 'M2_PP'
    else: mode = 'M1_discrete'
    tags = []
    if any(is_ot(e) for e in sel): tags.append('ot_involved')
    if any(is_en(e) for e in sel): tags.append('en_involved')
    if any(is_pp(e) for e in sel): tags.append('pp_involved')
    if dec and dec['role'] == 'A2': tags.append('decisive_secondary_assist')
    if sum(e['role']=='A2' for e in sel) >= 1: tags.append('has_secondary_assist')
    return mode, nec, tags, dec, n

rows = []
for r in o:
    gid = r['gid']; G = load(gid)
    rec = {k: r.get(k) for k in ('date','ticker','side','fam','ask','model_p','p','n_inst','name','player','strike','final')}
    rec['gid'] = gid
    tot = (G['final'][0] or 0) + (G['final'][1] or 0)
    rec['game_total'] = tot
    if r['fam'] in ('PTS','GOAL','AST'):
        mode, nec, tags, dec, n = classify_prop(r)
        rec.update(mode=mode, nec=nec, tags=tags, pbp_count=n, decisive=dec)
        tm = MAP.get(r.get('team'), r.get('team'))
        # team of player from roster
        rr = G['ros'].get(r.get('pid'))
        pteam = None
        if rr is not None:
            pteam = None
        pr = role.get((gid, r.get('pid')))
        if pr is not None:
            pteam = pr.team
            rec['pp_toi'] = round(float(pr.pp),2) if pr.pp==pr.pp else None
            rec['toi'] = round(float(pr.toi),2) if pr.toi==pr.toi else None
            rec['pos'] = pr.positionCode
        rec['pteam'] = pteam
        if pteam: rec.update(goalie_ctx(gid, pteam))
    else:
        gl = G['goals']
        eng = [x for x in gl if x['goalie'] is None or (len(x['sit'])==4 and (x['sit'][0]=='0' or x['sit'][3]=='0'))]
        rec['eng_goals'] = len(eng); rec['last'] = G['last']
        rec['away'], rec['home'] = G['away'], G['home']
        parts = r['ticker'].split('-')
        if r['fam'] == 'TOTAL':
            k = int(parts[2])  # over (k-0.5)
            # YES over k-0.5 busts if total < k ; NO busts if total >= k
            if r['side']=='no':
                nec_en = tot - len(eng) < k
                ot_goal = G['last'] in ('OT',) and tot >= k and tot - 1 < k
                rec['mode'] = 'M3_EN' if nec_en else ('M4_OT' if ot_goal else 'M5_highscore')
                rec['nec'] = dict(en=nec_en, ot=bool(ot_goal))
            else:
                rec['mode'] = 'M1_lowscore'; rec['nec'] = {}
        elif r['fam'] == 'SPREAD':
            tm = ''.join(ch for ch in parts[2] if ch.isalpha()); k = int(''.join(ch for ch in parts[2] if ch.isdigit()))
            tm = MAP.get(tm, tm)
            mar = (G['final'][1] - G['final'][0]) if tm == G['home'] else (G['final'][0] - G['final'][1])
            # margin without ENG goals
            def mg(lst):
                a = sum(1 for x in lst if x['team']==G['away']); h = len(lst)-a
                return (h-a) if tm==G['home'] else (a-h)
            m_noen = mg([x for x in gl if x not in eng])
            rec.update(spread_team=tm, strike=k, margin=mar, margin_no_eng=m_noen)
            # NO "team wins by over (k-0.5)" busts when margin >= k
            nec_en = mar >= k and m_noen < k
            rec['nec'] = dict(en=nec_en)
            rec['mode'] = 'M3_EN' if nec_en else 'M5_blowout'
            rec.update(goalie_ctx(gid, tm))
        else:
            rec['mode'] = 'live_in_game_ML'; rec['nec'] = {}
    rows.append(rec)
json.dump(rows, open(HERE + '/_kalshi_bust_modes.json', 'w'), indent=1, default=str)
c = collections.Counter((r['fam'], r['mode']) for r in rows)
for k in sorted(c): print(k, c[k])
print(collections.Counter(r['mode'] for r in rows))
for r in rows:
    if r['fam'] in ('PTS','GOAL','AST'):
        print(r['date'], r['fam'], r['ticker'].split('-')[2], round(r['p'],3), r['mode'], {k:v for k,v in r['nec'].items() if v}, r['tags'], r.get('pos'), 'pp', r.get('pp_toi'), 'opp_bk', r.get('opp_backup'), 'gq', r.get('opp_gq'), 'tot', r['game_total'])
    elif r['fam']=='SPREAD':
        print(r['date'], 'SPREAD', r.get('spread_team'), r.get('strike'), r['side'], round(r['p'],3), r['mode'], r['margin'], r['margin_no_eng'], 'eng', r['eng_goals'], 'bk', r.get('own_backup'), r.get('opp_backup'), r['final'])
    else:
        print(r['date'], r['fam'], r['ticker'].split('-')[2], r['side'], round(r['p'],3), r['mode'], r.get('nec'), 'eng', r.get('eng_goals'), r['final'])
