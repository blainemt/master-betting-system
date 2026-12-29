import json, os, collections, glob, numpy as np, pandas as pd
ROOT='/workspace/master-betting'
# 1. combos audit
combos=[]
with open(f'{ROOT}/data/real_kalshi_combos.jsonl') as f:
    for line in f:
        try: r=json.loads(line)
        except: continue
        combos.append(r)
print('combo rows',len(combos))
files={r.get('legs_file') for r in combos if r.get('legs_file')}
print('legs files',len(files))
nhl_pairs=[]; nhl_combos=0; nhl_rows=0
for r in combos:
    pass
# index rows by legs_file
byfile=collections.defaultdict(list)
for r in combos: byfile[r.get('legs_file')].append(r)
for lf,rs in byfile.items():
    if not lf or not os.path.exists(lf): continue
    try: d=json.load(open(lf))
    except: continue
    legs=d.get('legs',d) if isinstance(d,dict) else d
    if not isinstance(legs,list): continue
    series=[str(x.get('series') or str(x.get('ticker') or x.get('market_ticker') or '').split('-')[0]) for x in legs]
    if any(s.startswith('KXNHL') for s in series):
        nhl_rows += len(rs)
        # check for spread/game/total + pts same game
        by_event=collections.defaultdict(set)
        for x in legs:
            ser=str(x.get('series') or str(x.get('ticker') or x.get('market_ticker') or '').split('-')[0])
            ev=str(x.get('event') or x.get('game_key') or '') or '-'.join(str(x.get('ticker','')).split('-')[:2])
            if ser.startswith('KXNHL'):
                by_event[ev].add(ser)
        hit=False
        for ev,ss in by_event.items():
            if ('KXNHLPTS' in ss) and any(s in ss for s in ['KXNHLSPREAD','KXNHLGAME','KXNHLTOTAL']):
                hit=True
        if hit:
            nhl_combos+=len(rs)
            for r in rs[:3]:
                nhl_pairs.append({'lf':lf,'mode':r.get('mode'),'side':r.get('side'),'cost':r.get('cost'),'contracts':r.get('contracts'),'max_payout':r.get('max_payout'),'placed_at':r.get('placed_at'),'nlegs':len(legs),'series':dict(collections.Counter(series))})
print('NHL combo rows (any KXNHL leg)',nhl_rows,'with PTS+game-line same event',nhl_combos)
for x in nhl_pairs[:15]: print(x)

# 2. fs dataset: DNP / toi / team feature semantics
fs=pd.read_parquet(f'{ROOT}/research/freebuff_runs/fs_nhl_dataset.parquet',
    columns=['gid','date','season','pid','team','opp','home','pos','cur_toi','pens_drawn','opp_pens_drawn','ppg_for','ppg_against','opp_ppg_for','opp_ppg_against','close_p_ml','close_tot','pull_secs','en_gf','comeback','pdo10','team_gf10','team_ga10','team_sog_f10','team_sog_a10','opp_team_sog_f10','opp_team_sog_a10'])
print('cur_toi min/share0', fs['cur_toi'].min(), (fs['cur_toi']==0).mean(), 'null',fs['cur_toi'].isna().mean())
# check team cols same per gid/team
g=fs[fs['gid']=='2023020001'].drop_duplicates(['team'])
print(g[['team','home','pens_drawn','opp_pens_drawn','ppg_for','ppg_against','opp_ppg_for','opp_ppg_against','close_p_ml','close_tot','pull_secs','en_gf','comeback']].to_string())
# check complementary semantics
x=fs.drop_duplicates(['gid','team']).copy()
piv=x.pivot_table(index='gid',columns='team',values=['pens_drawn','opp_pens_drawn','ppg_for','ppg_against'],aggfunc='first')
# compare home vs away
mv=x[x['home']==1].set_index('gid'); av=x[x['home']==0].set_index('gid')
j=mv.join(av,lsuffix='_h',rsuffix='_a',how='inner')
print('pens_drawn_h == opp_pens_drawn_a', (j['pens_drawn_h']==j['opp_pens_drawn_a']).mean())
print('pens_drawn_h == pens_drawn_a', (j['pens_drawn_h']==j['pens_drawn_a']).mean())
print('ppg_for_h == opp_ppg_for_a', (j['ppg_for_h']==j['opp_ppg_for_a']).mean())
print('sample values', j[['pens_drawn_h','pens_drawn_a','opp_pens_drawn_h','opp_pens_drawn_a','ppg_for_h','ppg_against_h']].head(3).to_string())

# 3. close_alts event -> gid mapping
alts=pd.read_parquet(f'{ROOT}/research/freebuff_runs/fbq797_nhl_alts_raw.parquet')
print('alts rows',len(alts),alts['market'].value_counts().to_dict())
NAME_TO_ABBREV = {
 'Anaheim Ducks':'ANA','Arizona Coyotes':'ARI','Boston Bruins':'BOS','Buffalo Sabres':'BUF',
 'Calgary Flames':'CGY','Carolina Hurricanes':'CAR','Chicago Blackhawks':'CHI','Colorado Avalanche':'COL',
 'Columbus Blue Jackets':'CBJ','Dallas Stars':'DAL','Detroit Red Wings':'DET','Edmonton Oilers':'EDM',
 'Florida Panthers':'FLA','Los Angeles Kings':'LAK','Minnesota Wild':'MIN','Montréal Canadiens':'MTL',
 'Montreal Canadiens':'MTL','Nashville Predators':'NSH','New Jersey Devils':'NJD','New York Islanders':'NYI',
 'New York Rangers':'NYR','Ottawa Senators':'OTT','Philadelphia Flyers':'PHI','Pittsburgh Penguins':'PIT',
 'San Jose Sharks':'SJS','Seattle Kraken':'SEA','St Louis Blues':'STL','St. Louis Blues':'STL',
 'Tampa Bay Lightning':'TBL','Toronto Maple Leafs':'TOR','Utah Hockey Club':'UTA','Utah Mammoth':'UTA',
 'Vancouver Canucks':'VAN','Vegas Golden Knights':'VGK','Washington Capitals':'WSH','Winnipeg Jets':'WPG',
}
alts['home_ab']=alts['home_team'].map(NAME_TO_ABBREV); alts['away_ab']=alts['away_team'].map(NAME_TO_ABBREV)
print('unmapped teams', alts.loc[alts['home_ab'].isna()|alts['away_ab'].isna(),['home_team','away_team']].drop_duplicates().to_dict('records'))
ct=pd.to_datetime(alts['commence_time'],utc=True)
alts['et_date']=ct.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
# game table from fs
gmeta=fs[fs['home']==1].drop_duplicates('gid').copy()
gmeta['et_date']=pd.to_datetime(gmeta['date']).dt.strftime('%Y-%m-%d')
# home/away team from fs
homet=fs[fs['home']==1].groupby('gid')['team'].first(); awayt=fs[fs['home']==0].groupby('gid')['team'].first()
gmeta=gmeta.set_index('gid'); gmeta['home_team']=homet; gmeta['away_team']=awayt
gmeta=gmeta.reset_index()[['gid','et_date','season','home_team','away_team','close_p_ml','close_tot']]
# join event to gid by et_date, home/away
ev=alts[['event_id','et_date','home_ab','away_ab']].drop_duplicates()
k=['et_date','home_ab','away_ab']
gmeta2=gmeta.rename(columns={'home_team':'home_ab','away_team':'away_ab'})
m=ev.merge(gmeta2[k+['gid','season']],on=k,how='left')
print('alts event match rate',m['gid'].notna().mean(),'unmatched events',m['gid'].isna().sum(),'of',len(m))
print(m[m['gid'].isna()].head(5).to_string())
print('matched per season', m.dropna(subset=['gid']).groupby('season')['event_id'].nunique().to_dict())
