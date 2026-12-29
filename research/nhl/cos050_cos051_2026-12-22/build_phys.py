import json,glob,collections,os
import pandas as pd
G={g['id']:g for g in json.load(open('games_2026.json'))}
rows=[]; pmods=collections.Counter(); gmods=collections.Counter(); zone_owner=collections.Counter()
for f in sorted(glob.glob('phys/pbp/*.json')):
    p=json.load(open(f)); gid=p['id']; g=G.get(gid)
    if g is None: continue
    tid={'away':p['awayTeam']['id'],'home':p['homeTeam']['id']}
    ab={'away':p['awayTeam']['abbrev'],'home':p['homeTeam']['abbrev']}
    box=json.load(open(f'phys/box/{gid}.json'))
    r={}
    for s in ['away','home']:
        r[s]=dict(gid=gid,date=g['_date'],team=ab[s],opp=ab['home' if s=='away' else 'away'],home=int(s=='home'),
                  gf=g[s+'Team'].get('score'),ga=g[('home' if s=='away' else 'away')+'Team'].get('score'),
                  last_period=(g.get('gameOutcome') or {}).get('lastPeriodType'))
        pb=box['playerByGameStats'][s+'Team']
        sk=pb['forwards']+pb['defense']
        for k in ['hits','blockedShots','pim','giveaways','takeaways','sog']: r[s]['box_'+k]=sum(x.get(k,0) or 0 for x in sk)
        d=pb['defense']
        r[s]['box_D_hits']=sum(x.get('hits',0) or 0 for x in d); r[s]['box_D_blocks']=sum(x.get('blockedShots',0) or 0 for x in d)
        r[s]['dressed_skaters']=len(sk); r[s]['dressed_D']=len(d)
        for k in ['hits_O','hits_D','hits_N','hits','pen_drawn','pen_taken','pen_drawn_O','tk_O','gv_D','gv_D_by_D','sog_pbp','eng_for','eng_against','pp_goals_for']:
            r[s][k]=0
    pos={}
    for rs in p.get('rosterSpots',[]): pos[rs['playerId']]=rs['positionCode']
    side_of={tid['away']:'away',tid['home']:'home'}
    for x in p['plays']:
        t=x['typeDescKey']; dd=x.get('details') or {}
        own=dd.get('eventOwnerTeamId')
        if t=='penalty': pmods[dd.get('descKey')]+=1
        if t=='goal': gmods[dd.get('goalModifier')]+=1
        if own not in side_of: continue
        s=side_of[own]; o='home' if s=='away' else 'away'
        z=dd.get('zoneCode')
        if t=='hit':
            zone_owner[(z)]+=1
            r[s]['hits']+=1; r[s]['hits_'+z]+=1
        elif t=='penalty':
            if dd.get('typeCode') in ('BEN','GAM','MAT','MIS') : pass
            r[s]['pen_taken']+=1; r[o]['pen_drawn']+=1
            if z=='O': r[o]['pen_drawn_O']+=1   # committed in committer's O-zone? zone is from owner perspective
        elif t=='takeaway':
            if z=='O': r[s]['tk_O']+=1
        elif t=='giveaway':
            if z=='D':
                r[s]['gv_D']+=1
                if pos.get(dd.get('playerId'))=='D': r[s]['gv_D_by_D']+=1
        elif t=='shot-on-goal': r[s]['sog_pbp']+=1
        elif t=='goal':
            if dd.get('goalModifier')=='empty-net':
                r[s]['eng_for']+=1; r[o]['eng_against']+=1
    rows+= [r['away'],r['home']]
df=pd.DataFrame(rows)
df.to_pickle('phys_team_game_2026.pkl')
print(df.shape); print(list(df.columns))
print('goal modifiers',gmods)
print('hit zones',zone_owner)
print(df[['box_hits','hits','hits_O','box_blockedShots','pen_drawn','pen_taken','tk_O','gv_D','gv_D_by_D','eng_for']].describe().round(2).T.to_string())
print('corr box hits vs pbp hits', df.box_hits.corr(df.hits))
