import json,requests,concurrent.futures as cf,re,os
D='/workspace/master-betting/research/live_snipe/dec29_nbanhl/'
H={'User-Agent':'Mozilla/5.0'}
paths={'nba':'basketball/nba','nhl':'hockey/nhl','ncaab':'basketball/mens-college-basketball'}
jobs={}
for sp in ['nba','nhl']:
 d=json.load(open(D+'espn_'+sp+'.json'))
 for e in d['events']:
  jobs[f'summary_{sp}_{e["id"]}']=f'https://site.api.espn.com/apis/site/v2/sports/{paths[sp]}/summary?event={e["id"]}'
  for c in e['competitions'][0]['competitors']:
   t=c['team'];jobs[f'roster_{sp}_{t["id"]}']=f'https://site.api.espn.com/apis/site/v2/sports/{paths[sp]}/teams/{t["id"]}/roster'
 d=json.load(open(D+'tr_'+sp+'.json'))
 for pg in range(2,int(d.get('pageCount',1))+1):
  jobs[f'tr_{sp}_p{pg}']=f'https://site.api.espn.com/apis/site/v2/sports/{paths[sp]}/transactions?limit=1000&page={pg}'
jobs['cbs_tr_nba']='https://www.cbssports.com/nba/transactions/'
jobs['cbs_tr_nhl']='https://www.cbssports.com/nhl/transactions/'
jobs['nba_official_api']='https://content.core.api.nba.net/v1/player/transactions?pageSize=100&pageIndex=1'
jobs['roto_tr_nba']='https://www.rotowire.com/basketball/nba/transactions.php'
os.makedirs(D+'details',exist_ok=True)
def run(kv):
 k,u=kv
 try:
  r=requests.get(u,headers=H,timeout=25)
  ext='.json' if 'json' in r.headers.get('content-type','') else '.html'
  open(D+'details/'+k+ext,'w').write(r.text)
  return k,r.status_code,len(r.content)
 except Exception as e:return k,str(e),0
if __name__=='__main__':
 with cf.ThreadPoolExecutor(12) as ex:
  rs=list(ex.map(run,jobs.items()))
 print('done',len(rs))
 for r in rs:
  if r[1]!=200 or not r[0].startswith(('roster','summary')):print(r)
 s=open(D+'nba_transactions.html').read()
 print(sorted(set(re.findall(r'https?://[^"\ ]*(?:transaction|Transaction)[^"\ ]*',s)))[:20])
