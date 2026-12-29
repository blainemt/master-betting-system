"""Deferred, one-shot v1 initial look. Fail closed on unexpected archive or game status."""
import collections,datetime as dt,glob,json,math,sqlite3,urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
from model import HERE,V1,v1

def get(path):
    req=urllib.request.Request('https://api-web.nhle.com/v1/'+path,headers={'User-Agent':'nhl-price-free-research/2.0'})
    with urllib.request.urlopen(req,timeout=30) as f:return json.load(f)
def main():
    now=dt.datetime.now(ZoneInfo('America/Los_Angeles'))
    if now<dt.datetime(2026,12,5,7,45,tzinfo=now.tzinfo) or now>dt.datetime(2026,12,13,0,0,tzinfo=now.tzinfo):return
    dest=HERE/'v1_initial_assessment.json'
    if dest.exists():return
    # Before reading outcomes, ensure the independent archives still have no usable
    # game markets; if they do, require a proper settlement-matching review.
    if glob.glob(str(HERE.parent/'2026-12-03_asof_capture/data/*nhl*')):raise RuntimeError('New NHL archive requires closing-price review')
    db=HERE.parents[3]/'data/odds_hist.db'
    if not db.exists():raise RuntimeError('Price archive missing: review required')
    with sqlite3.connect(f'file:{db}?mode=ro',uri=True) as c:
        markets={r[0] for r in c.execute("SELECT DISTINCT market FROM prop_lines WHERE sport=?",('icehockey_nhl',))}
    if markets-{'player_points','player_shots_on_goal'}:raise RuntimeError('Archive markets changed; review independent closes first')
    snaps=[json.loads(x) for x in (V1/'predictions_2026-12-03.jsonl').read_text().splitlines() if x.strip()]
    if len(snaps)!=16 or len({s['game_id'] for s in snaps})!=16:raise ValueError('Unexpected first snapshot')
    for s in snaps:
        if dt.datetime.fromisoformat(s['known_at'])>=dt.datetime.fromisoformat(s['start_utc'].replace('Z','+00:00')):raise ValueError('Invalid timestamp')
    games=v1.load_games(); rows,state=v1.rows_and_state(games); home=sum(r['win'] for r in rows)/len(rows);over55=sum(r['total']>5 for r in rows)/len(rows);over65=sum(r['total']>6 for r in rows)/len(rows)
    final={}
    for day in sorted(set(s['game_date'] for s in snaps)):
        for g in get('score/'+day)['games']:final[g['id']]=g
    results=[]
    for s in snaps:
        g=final.get(s['game_id'])
        if not g or g['gameState'] not in ('OFF','FINAL') or g['homeTeam']['abbrev']!=s['home'] or g['awayTeam']['abbrev']!=s['away']:
            raise RuntimeError('Unsettled, postponed, cancelled, or unmatched game: manual prereg review required')
        h,a=g['homeTeam'],g['awayTeam'];w=int(h['score']>a['score']);total=h['score']+a['score']
        # The first snapshot was made before the Dec 3 games, so Elo uses Dec 2 history even for Dec 4.
        f=state.features({'date':s['game_date'],'homeTeam':h,'awayTeam':a});elo=float(v1.expit(v1.np.log(10)*(f[0]*100+50)/400))
        results.append({'id':s['game_id'],'home':s['home'],'away':s['away'],'home_score':h['score'],'away_score':a['score'],'win':w,'total':total,'model':s['home_win_prob'],'elo':elo,'home_rate':home,'over55':s['over_5_5_prob'],'over65':s['over_6_5_prob']})
    def score(p,y):
        p=max(1e-12,min(1-1e-12,p));return -y*math.log(p)-(1-y)*math.log(1-p),(p-y)**2
    metrics={}
    for label,key,target,baseline in [('home_win','model',lambda r:r['win'],home),('over_5_5','over55',lambda r:int(r['total']>5),over55),('over_6_5','over65',lambda r:int(r['total']>6),over65)]:
        comparisons={'model':[score(r[key],target(r)) for r in results],'historical_rate':[score(baseline,target(r)) for r in results]}
        if label=='home_win':comparisons['elo']=[score(r['elo'],target(r)) for r in results]
        metrics[label]={name:{'log_loss':sum(x[0] for x in vals)/len(vals),'brier':sum(x[1] for x in vals)/len(vals)} for name,vals in comparisons.items()}
    bins=[]
    for lo,hi in [(0.7,0.8),(0.8,0.9)]:
        sides=[(p,y) for r in results for p,y in [(r['model'],r['win']),(1-r['model'],1-r['win'])] if lo<=p<hi]
        bins.append({'range':[lo,hi],'n':len(sides),'mean_probability':sum(p for p,y in sides)/len(sides) if sides else None,'hit_rate':sum(y for p,y in sides)/len(sides) if sides else None})
    output={'scored_at':now.isoformat(),'n':len(results),'voids':0,'exclusions':0,'market':'unavailable; independent archive contains only player props and no NHL as-of capture','metrics':metrics,'calibration_both_sides':bins,'games':results}
    with dest.open('x') as f:json.dump(output,f,indent=2);f.write('\n')
    ledger=HERE.parent.parent/'look_ledger/NHL_V1_DEC03_INITIAL_SCORED.jsonl'
    row={'sample_id':'nhl_v1_first_snapshot_20261203_16_games','status':'scored','look_index':1,'n':len(results),'scored_at':now.isoformat(),'result_path':str(dest.relative_to(HERE.parents[3])),'note':'Initial full-cohort assessment; see results for metrics. Four Dec 4 games overlap v2 cohort.'}
    with ledger.open('x') as f:f.write(json.dumps(row,sort_keys=True)+'\n')
if __name__=='__main__':main()
