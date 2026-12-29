"""Player->team map for the gids that have floor legs (ESPN site summary boxscore). Writes compact CSV only."""
import json, os, sys, urllib.request, time, random, concurrent.futures as cf
import pandas as pd
D=os.path.dirname(os.path.abspath(__file__)); R='/workspace/master-betting'
H=f'{R}/research/model_continuous/nba_highp_recal_2026-12-04'
gids=set(pd.read_pickle(f'{H}/hist_legs.pkl').query('p_tc>=.8').gid)|set(pd.read_pickle(f'{H}/legs26.pkl').query('p_tc>=.8').gid)
out=f'{D}/data/player_team.tsv'
done=set(pd.read_csv(out,dtype=str,sep='\t').gid) if os.path.exists(out) else set()
todo=sorted(gids-done); print(len(gids),len(todo),flush=True)
def one(g):
    u=f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={g}'
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30) as r: j=json.load(r)
            rows=[]
            for t in j.get('boxscore',{}).get('players',[]):
                for s in t.get('statistics',[]):
                    for a in s.get('athletes',[]): rows.append((g,str(a['athlete']['id']),str(a['athlete'].get('displayName','')).replace('\t',' '),str(t['team']['id'])))
            return g,rows
        except Exception: time.sleep(2+random.random()*3*(i+1))
    return g,None
with open(out,'a') as fh:
    if not done: fh.write('gid\tpid\tname\tteam_id\n')
    with cf.ThreadPoolExecutor(4) as ex:
        for n,(g,rows) in enumerate(ex.map(one,todo)):
            if rows is None: print('FAIL',g,flush=True); continue
            for r in set(rows): fh.write('\t'.join(r)+'\n')
            if n%200==0: fh.flush(); print(n,flush=True)
