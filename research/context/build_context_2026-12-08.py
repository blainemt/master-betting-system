"""Builds research/context/2026-12-08.json. Sources are saved under research/context/raw/ with fetch times. Read-only on repo sources."""
import json, glob, math, re, sys, datetime as dt, zoneinfo
import pandas as pd, numpy as np
sys.path.insert(0,'/workspace/master-betting')
PT=zoneinfo.ZoneInfo('America/Los_Angeles'); UTC=dt.timezone.utc
DATE='2026-12-08'; TODAY=dt.date(2026,12,8)
GEN=dt.datetime.now(PT).isoformat(timespec='seconds')
from models.nba_situ.geo import CITY, miles
from models.nhl_situ.geo import TEAM as NHLT, km
NHLMAP={'SJ':'SJS','NJ':'NJD','TB':'TBL','LA':'LAK'}   # ESPN -> repo abbreviations
ALT_FT={'CGY':3428,'COL':5280,'UTA':4226,'EDM':2159}   # arena-city elevation (public knowledge), NHL
FETCH={'nba_assign':'2026-12-08T15:06:18-08:00','str':'2026-12-08T15:06:27-08:00','espn_sched':'2026-12-08T15:07:55-08:00 (scoreboards) / schedules ~15:08','standings':'2026-12-08T15:14:00-08:00'}
def ptdate(s): return dt.datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(PT)
def load_sched(lg,ab):
    j=json.load(open(f'raw/espn_sched/{lg}_{ab.lower()}.json')); ev=[]
    for e in j['events']:
        c=e['competitions'][0]; me=[x for x in c['competitors'] if x['team']['abbreviation']==j['team']['abbreviation']][0]
        opp=[x for x in c['competitors'] if x is not me][0]
        v=c.get('venue',{}).get('address',{})
        ev.append(dict(id=e['id'],dt=ptdate(e['date']),home=me['homeAway']=='home',opp=opp['team']['abbreviation'],
            city=v.get('city'),completed=e['competitions'][0]['status']['type'].get('completed',False),
            detail=c['status']['type'].get('detail'),neutral=c.get('neutralSite'),
            notes=[n.get('headline') for n in c.get('notes',[])],broadcasts=[b for x in c.get('broadcasts',[]) for b in (x.get('names') or [x.get('media',{}).get('shortName')])]))
    return sorted(ev,key=lambda x:x['dt'])
def rivalry(lg,a,b):
    f=json.load(open(f'/workspace/master-betting/data/ref/rivalries_{lg}.json')); al=f.get('aliases',{})
    n=lambda t:al.get(t,t)
    for p in f['pairs']:
        if {n(a),n(b)}=={n(x) for x in p['teams']}: return p['weight']
    return 0
def team_spot(lg,ab,opp,home,city_fn,tz_fn):
    ev=load_sched(lg,ab); tonight=[e for e in ev if e['dt'].date()==TODAY and e['opp']==opp]
    if not tonight: return None
    t=tonight[0]; prior=[e for e in ev if e['dt']<t['dt'] and e['completed']]; nxt=[e for e in ev if e['dt']>t['dt']]
    d=lambda e:e['dt'].date()
    pdays=[(TODAY-d(e)).days for e in prior]
    rest=pdays[-1]-1 if prior else None
    def n_in(w): return 1+sum(1 for x in pdays if x<=w-1)
    # road trip: consecutive away games ending at tonight (neutral counts as away)
    run=0
    seq=[(not e['home']) for e in prior]
    if not home:
        k=0
        for a in reversed(seq):
            if a: k+=1
            else: break
        trip_no=k+1; after=None
    else:
        k=0
        for a in reversed(seq):
            if a: k+=1
            else: break
        trip_no=0; after=k if k>0 else 0
    last=prior[-1] if prior else None
    tonight_city=t['city']
    out=dict(team=ab,games_before_tonight_in_window=[dict(date=str(d(e)),opp=e['opp'],home=e['home'],city=e['city'],result_detail=e['detail']) for e in prior[-6:]],
        days_rest=rest,back_to_back=(rest==0) if rest is not None else None,
        games_in_last_4_days_incl_tonight=n_in(4),games_in_last_6_days_incl_tonight=n_in(6),games_in_last_8_days_incl_tonight=n_in(8),
        three_in_four=n_in(4)>=3,four_in_six=n_in(6)>=4,five_in_eight=n_in(8)>=5,
        road_trip_game_number_if_away=(trip_no if not home else None),
        first_home_game_after_road_trip_len=(after if home else None),
        prev_game_city=last['city'] if last else None,prev_game_detail=last['detail'] if last else None,
        prev_game_overtime=bool(last and re.search(r'OT|SO',last['detail'] or '')) if last else None)
    out['travel_from_prev_game']=city_fn(last['city'],tonight_city) if last else None
    out['next_game']=dict(date=str(d(nxt[0])),opp=nxt[0]['opp'],home=nxt[0]['home'],days_after=(d(nxt[0])-TODAY).days,rivalry_weight_vs_next_opp=rivalry(lg,ab,nxt[0]['opp']),notes=nxt[0]['notes']) if nxt else None
    out['lookahead_flag']=bool(nxt and rivalry(lg,ab,nxt[0]['opp'])>=0.8 and rivalry(lg,ab,opp)<0.6)
    return out
def nba_travel(c1,c2):
    if c1 is None or c2 is None: return None
    m=miles(c1,c2); 
    tz=lambda c:CITY[c][2] if c in CITY else None
    return dict(from_city=c1,to_city=c2,miles=round(m) if m is not None else None,tz_shift_hours=(tz(c2)-tz(c1)) if tz(c1) is not None and tz(c2) is not None else None)
CITY2NHL={'Montreal':'MTL','Ottawa':'OTT','Boston':'BOS','Sunrise':'FLA','New York':'NYR','Raleigh':'CAR','Philadelphia':'PHI','Winnipeg':'WPG','Chicago':'CHI','Pittsburgh':'PIT','Denver':'COL','St. Louis':'STL','Nashville':'NSH','Calgary':'CGY','Edmonton':'EDM','Saint Paul':'MIN','Seattle':'SEA','San Jose':'SJS','Las Vegas':'VGK','Anaheim':'ANA','Newark':'NJD','Elmont':'NYI','Tampa':'TBL','Columbus':'CBJ','Washington':'WSH','Vancouver':'VAN','Buffalo':'BUF','Detroit':'DET','Toronto':'TOR','Dallas':'DAL','Los Angeles':'LAK','Salt Lake City':'UTA'}
def nhl_travel(c1,c2):
    a,b=CITY2NHL.get(c1),CITY2NHL.get(c2)
    if not a or not b: return dict(from_city=c1,to_city=c2,km=None,tz_shift_hours=None,note='city not in repo geo table')
    return dict(from_city=c1,to_city=c2,km=round(km(a,b)),tz_shift_hours=NHLT[b][2]-NHLT[a][2])
# ---- standings
def standings(lg):
    j=json.load(open(f'raw/espn/standings_{lg}.json')); out={}
    def walk(n):
        if 'standings' in n:
            for e in n['standings']['entries']:
                s={x['name']:x.get('displayValue') for x in e['stats']}; out[e['team']['abbreviation']]=s
        for c in n.get('children',[]): walk(c)
    walk(j); return out
ST={'nba':standings('nba'),'nhl':standings('nhl')}
def mot(lg,ab,note):
    s=ST[lg].get(ab,{})
    return dict(record=s.get('overall') or (f"{s.get('wins')}-{s.get('losses')}" if s.get('wins') else None),playoff_seed=s.get('playoffSeed'),games_behind=s.get('gamesBehind'),streak=s.get('streak'),last10=s.get('Last Ten Games'),points=s.get('points') if lg=='nhl' else None)
# ---- NBA officials
nba_html=open('raw/nba_official_assign_2026-12-08.html',errors='ignore').read()
def clean(t): return re.sub(r'\s*\(#\d+\)','',re.sub(r'\s+',' ',t)).strip()
def nba_crews():
    t=re.sub(r'<script.*?</script>|<style.*?</style>','',nba_html,flags=re.S); t=re.sub(r'<[^>]+>','\n',t); L=[x.strip() for x in t.split('\n') if x.strip()]
    i=L.index('NBA Referee Assignments'); out={}
    k=i
    while k<len(L) and not L[k].startswith('G League'):
        if ' @ ' in L[k]:
            out[L[k]]=[clean(x) for x in L[k+1:k+5] if '(#' in x]
        k+=1
    return out
CREWS=nba_crews()
oi=pd.read_csv('ref_history/nba_official_index.csv').set_index('official')
norm=lambda s:s.replace('J.B.','JB').replace('.','')
oi.index=[norm(x) for x in oi.index]
asof=pd.read_csv('ref_history/nba_games_refs_asof.csv')
sd=dict(whistle=asof[asof.season<=2024].crew_whistle.std(),fta_rate=asof[asof.season<=2024].crew_fta_rate.std(),pace48=asof[asof.season<=2024].crew_pace48.std())
def nba_official_block(game_key):
    names=CREWS.get(game_key); 
    if not names: return None
    roles=['crew_chief','referee','umpire','alternate']; b={r:(names[i] if i<len(names) else None) for i,r in enumerate(roles)}
    prof={}
    for n in names:
        if norm(n) in oi.index:
            r=oi.loc[norm(n)]; prof[n]=dict(games_in_history=int(r.games),whistle_dev_per100poss=round(r.whistle_dev_shrunk,3),fta_dev_per100poss=round(r.fta_rate_dev_shrunk,3),pace_dev_per48=round(r.pace48_dev_shrunk,3),pts_total_dev=round(r.pts_tot_dev_shrunk,2))
        else: prof[n]=None
    ok=[p for p in prof.values() if p]
    crew=None
    if len(ok)>=2:
        crew=dict(whistle_idx=round(np.mean([p['whistle_dev_per100poss'] for p in ok]),3),fta_idx=round(np.mean([p['fta_dev_per100poss'] for p in ok]),3),pace_idx=round(np.mean([p['pace_dev_per48'] for p in ok]),3))
        crew['whistle_z']=round(crew['whistle_idx']/sd['whistle'],2); crew['fta_z']=round(crew['fta_idx']/sd['fta_rate'],2); crew['pace_z']=round(crew['pace_idx']/sd['pace48'],2)
    b.update(source_url='https://official.nba.com/referee-assignments/',fetched_at=FETCH['nba_assign'],ref_profiles=prof,crew_index_asof_through_2025_26=crew,
        index_note='dev = shrunk (k=30) deviation vs rolling-300-game league baseline; whistle=fouls/100 poss (both teams), fta=FTA/100 poss, pace=poss/48. History: ESPN officials 2023-24..2025-26 (repo cache); z = crew idx / SD of crew idx in train seasons. See factor_tests.md: crew effects are UNPROVEN for prop prices.',
        proven_for_model=False)
    return b
# ---- NHL officials
nhl=json.load(open('raw/nhl_refs_parsed_2026-12-08.json'))
try: nri=pd.read_csv('ref_history/nhl_referee_index.csv').set_index('referee'); nl=json.load(open('ref_history/nhl_ref_results.json'))
except Exception: nri=None; nl=None
def pv(x):
    m=re.match(r'([\-\d\.]+%?)\s*(?:\((\d+)\))?',x or ''); 
    if not m: return None
    v=m.group(1); return dict(value=float(v.rstrip('%')),rank=int(m.group(2)) if m.group(2) else None)
def nhl_official_block(full):
    d=nhl.get(full); 
    if not d: return None
    refs=d['referees']; st=d['stats_raw']; prof={}
    for i,r in enumerate(refs):
        e={}
        for lab,key in [('PP Opp/Gm','pp_opp_per_gm'),('Penl/Gm','penalties_per_gm'),('PIM/Gm','pim_per_gm'),('Games','games')]:
            v=st.get(lab)
            if v and len(v)>=4: e[key]={'2025-26':pv(v[2*i]),'2026-27':pv(v[2*i+1])}
        if nri is not None and r in nri.index:
            x=nri.loc[r]; e['asof_index_from_api_history']=dict(games=int(x.games),pp_opp_dev_per_game=round(x.pp_opp_dev_shrunk,3),pim_dev_per_game=round(x.pim_dev_shrunk,3),ppg_dev_per_game=round(x.ppg_dev_shrunk,3))
        prof[r]=e
    crew=None
    if nri is not None and all(r in nri.index for r in refs):
        sdp=nl['validity']['pp_opp']['train']['sd_index']; sdm=nl['validity']['pim']['train']['sd_index']
        pi=float(np.mean([nri.loc[r].pp_opp_dev_shrunk for r in refs])); mi=float(np.mean([nri.loc[r].pim_dev_shrunk for r in refs]))
        crew=dict(pp_opp_idx_per_game=round(pi,3),pp_opp_z=round(pi/sdp,2),pim_idx_per_game=round(mi,3),pim_z=round(mi/sdm,2),note='as-of through games available 12/8/26 (NHL API right-rail history 2023-24..2026-27 YTD); league avg ~5.9 PP opps/game both teams, ~18.3 PIM/game')
    return dict(referees=refs,linespersons=d['linespersons'],crew_index_asof=crew,source_url='https://scoutingtherefs.com/2026/12/56001/todays-nhl-referees-and-linespersons-12-8-26/',fetched_at=FETCH['str'],
        ref_profiles=prof,stats_note="rank in parentheses = scoutingtherefs rank among NHL referees (1 = highest). 2025-26 = full season; 2026-27 = season to date as published 12/8/26.",
        proven_for_model=False)
# ---- games
games={}
def tvflag(names):
    nat=['ESPN','ABC','TNT','NBA TV','Prime Video','NBC','Peacock','NBCSN','ESPN2','TBS','truTV','NHL Net','Disney+','Hulu']
    return [n for n in names if n in nat and 'Local' not in n]
def add_nba():
    j=json.load(open('raw/espn/nba_20261208.json'))
    for e in j['events']:
        c=e['competitions'][0]
        if ptdate(e['date']).date()!=TODAY: continue
        away=[x for x in c['competitors'] if x['homeAway']=='away'][0]['team']['abbreviation']; home=[x for x in c['competitors'] if x['homeAway']=='home'][0]['team']['abbreviation']
        key=f'NBA:{away}@{home}:{DATE}'; tip=ptdate(e['date']); v=c['venue']
        names=[b for x in c.get('broadcasts',[]) for b in x['names']]
        gk={'BOS@ATL':'Boston @ Atlanta','SA@MEM':'San Antonio @ Memphis'}.get(f'{away}@{home}')
        alt=CITY.get(v['address']['city'],(None,None,None,None))[3]
        games[key]=dict(league='NBA',away=away,home=home,espn_event_id=e['id'],tip_pt=tip.isoformat(timespec='minutes'),venue=v['fullName'],venue_city=v['address']['city'],neutral_site=c.get('neutralSite'),indoor=v.get('indoor'),
            national_tv=dict(networks=tvflag(names),all_broadcasts=names,source='ESPN scoreboard',fetched_at=FETCH['espn_sched']),
            officials=nba_official_block(gk),
            schedule=dict(away=team_spot('nba',away,home,False,nba_travel,None),home=team_spot('nba',home,away,True,nba_travel,None),source='ESPN team schedule API',fetched_at=FETCH['espn_sched']),
            altitude=dict(venue_elevation_ft=alt,source='repo models/nba_situ/geo.py city table (public knowledge)'),
            weather=None,weather_note='indoor arena; not applicable',
            motivation=dict(competition=[n['headline'] for n in c.get('notes',[])],stage='NBA Cup - Semifinals' if c.get('notes') else None,away=mot('nba',away,None),home=mot('nba',home,None),
                rivalry_weight=rivalry('nba',away,home),tanking=None,clinched=None,note='Cup semifinal = elimination game (ESPN notes headline). tanking/clinched not determinable in early December (null).',source='ESPN standings + scoreboard notes; rivalry weights from repo data/ref/rivalries_nba.json (subjective)'))
def add_nhl():
    j=json.load(open('raw/espn/nhl_20261208.json')); full={}
    for e in j['events']:
        c=e['competitions'][0]
        if ptdate(e['date']).date()!=TODAY: continue
        away=[x for x in c['competitors'] if x['homeAway']=='away'][0]; home=[x for x in c['competitors'] if x['homeAway']=='home'][0]
        a,h=away['team']['abbreviation'],home['team']['abbreviation']; key=f'NHL:{a}@{h}:{DATE}'; tip=ptdate(e['date']); v=c['venue']; names=[b for x in c.get('broadcasts',[]) for b in x['names']]
        fn=f"{away['team']['displayName']} at {home['team']['displayName']}"
        alt=ALT_FT.get(h)
        games[key]=dict(league='NHL',away=a,home=h,espn_event_id=e['id'],tip_pt=tip.isoformat(timespec='minutes'),venue=v['fullName'],venue_city=v['address']['city'],neutral_site=c.get('neutralSite'),
            national_tv=dict(networks=tvflag(names),all_broadcasts=names,source='ESPN scoreboard',fetched_at=FETCH['espn_sched']),
            officials=nhl_official_block(fn),
            schedule=dict(away=team_spot('nhl',a,h,False,nhl_travel,None),home=team_spot('nhl',h,a,True,nhl_travel,None),source='ESPN team schedule API',fetched_at=FETCH['espn_sched']),
            altitude=dict(venue_elevation_ft=alt if alt else 'sea-level/low (<1000ft) per repo knowledge; not tabulated',source='static public-knowledge table in build script (CGY 3428, COL 5280, UTA 4226, EDM 2159)'),
            weather=None,weather_note='indoor arena; not applicable',
            motivation=dict(away=mot('nhl',a,None),home=mot('nhl',h,None),rivalry_weight=rivalry('nhl',a,h),tanking=None,clinched=None,note='no standings-based tanking/clinch call made in early December (null).',source='ESPN standings; repo data/ref/rivalries_nhl.json (subjective)'))
add_nba(); add_nhl()
for k,g in games.items():
    for s in ('away','home'):
        sp=g['schedule'][s]
        if sp: sp['altitude_note']=None
    # altitude visitor flag
out=dict(date=DATE,generated_at_pt=GEN,schema='LEAGUE:AWAY@HOME:DATE (matches repo ticker-style keys; ESPN abbreviations: NBA SA/GS/NY/NO/UTAH, NHL SJ/NJ/TB/LA)',
    coverage=dict(nba_games=sum(1 for g in games.values() if g['league']=='NBA'),nhl_games=sum(1 for g in games.values() if g['league']=='NHL'),ncaab='NOT COVERED (56 games; no ref/rest data collected, null)',nfl_ncaaf='no NFL/NCAAF games found for 12/8 (Tuesday); this-week weather not collected'),
    sources=dict(nba_officials='https://official.nba.com/referee-assignments/',nhl_officials='https://scoutingtherefs.com/2026/12/56001/todays-nhl-referees-and-linespersons-12-8-26/',schedule='https://site.api.espn.com/apis/site/v2/sports/{basketball/nba,hockey/nhl}/teams/{abbr}/schedule',standings='https://site.api.espn.com/apis/v2/sports/{basketball/nba,hockey/nhl}/standings',raw_snapshots='research/context/raw/'),
    factor_status='ALL ref/schedule factors UNPROVEN for model use as of 2026-12-08 (see factor_tests.md); recorded for monitoring only.',
    games=games)
json.dump(out,open(f'{DATE}.json','w'),indent=1,default=str)
print(len(games),'games')
