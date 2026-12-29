"""Single registered historical study; fails closed on source contract problems."""
import collections
import datetime as dt
import gzip
import hashlib
import importlib.util
import json
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
LEDGER = ROOT / 'research/codex_manager/look_ledger'
SCORED = LEDGER / 'NCAAF_R27849_TOTAL_SCORED.jsonl'
ABORT = LEDGER / 'NCAAF_R27849_TOTAL_ABORT.jsonl'
PREV = HERE.parent / 'round_27848/study.py'
spec = importlib.util.spec_from_file_location('prior_study', PREV)
old = importlib.util.module_from_spec(spec); spec.loader.exec_module(old)
np = old.np


def parse(doc, year, week):
    events = doc.get('events')
    if not isinstance(events, list) or not events or len(events) >= 1000:
        raise ValueError(f'{year} week {week}: empty, invalid or capped events')
    count = doc.get('count')
    if isinstance(count, int) and count > len(events):
        raise ValueError(f'{year} week {week}: truncated events')
    rows = []
    for e in events:
        season = e.get('season') or {}
        if season.get('year') != year or season.get('type') != 2:
            raise ValueError(f'{year} week {week}: unexpected season identity')
        competitions = e.get('competitions') or []
        if len(competitions) != 1: raise ValueError('invalid competition count')
        c = competitions[0]
        if not (((c.get('status') or e.get('status') or {}).get('type') or {}).get('completed')):
            continue
        teams = c.get('competitors') or []
        sides = {x.get('homeAway'): x for x in teams}
        if len(teams) != 2 or set(sides) != {'home','away'}: raise ValueError('invalid sides')
        h,a = sides['home'],sides['away']
        hid,aid = (h.get('team') or {}).get('id'),(a.get('team') or {}).get('id')
        if not e.get('id') or not hid or not aid or hid == aid: raise ValueError('invalid identity')
        try:
            scores = [int(h['score']), int(a['score'])]
            if any(str(score) != str(raw['score']) for score,raw in zip(scores,(h,a))): raise ValueError('non-integer score')
            timestamp = dt.datetime.fromisoformat(e['date'].replace('Z','+00:00'))
            if timestamp.tzinfo is None: raise ValueError('missing timezone')
            date = timestamp.astimezone(dt.timezone.utc).date().isoformat()
        except (TypeError,ValueError,KeyError) as ex: raise ValueError('invalid scores or timestamp') from ex
        if min(scores) < 0 or scores[0] == scores[1]: raise ValueError('invalid final scores')
        rows.append({'id':str(e['id']),'home':str(hid),'away':str(aid),'total':sum(scores),'date':date,'season':year,'neutral':bool(c.get('neutralSite'))})
    return rows


def predict(rows):
    by_day = collections.defaultdict(list)
    for r in rows: by_day[r['date']].append(r)
    histories = collections.defaultdict(lambda: collections.deque(maxlen=10))
    waiting = collections.deque(); residuals=[]; predictions=[]
    for day, games in sorted(by_day.items()):
        cutoff = dt.date.fromisoformat(day) - dt.timedelta(days=2)
        while waiting and dt.date.fromisoformat(waiting[0][0]) <= cutoff:
            _, matured_games, matured_residuals = waiting.popleft()
            residuals.extend(matured_residuals)
            for r in matured_games:
                histories[r['home']].append(r['total']); histories[r['away']].append(r['total'])
        pending=[]
        for r in games:
            h,a = histories[r['home']],histories[r['away']]
            if len(h)<5 or len(a)<5: continue
            anchor = (sum(h)/len(h)+sum(a)/len(a))/2
            probs=old.probs(anchor,residuals)
            if r['season'] in (2023,2024,2025) and probs is not None:
                predictions.append((r['id'],r['season'],r['total']>=50,*probs))
            pending.append(r['total']-anchor)
        waiting.append((day,games,pending))
    return predictions


def calculate(preds):
    # Reuse paired estimator with its RNG replaced by the fixed round seed.
    y=np.array([r[2] for r in preds],dtype=float)
    if not len(y): raise ValueError('no scoreable games')
    a=np.array([r[3] for r in preds]); b=np.array([r[4] for r in preds]); rng=np.random.default_rng(27849)
    comparisons=[]
    for metric in ('brier','log_loss'):
        def loss(p):
            if metric=='brier': return (p-y)**2
            p=np.clip(p,.001,.999); return -(y*np.log(p)+(1-y)*np.log1p(-p))
        la,lb=loss(a),loss(b); d=lb-la; boot=np.empty(5000)
        for i in range(5000): boot[i]=d[rng.integers(0,len(y),len(y))].mean()
        pv=min(1.,(1+np.count_nonzero(np.abs(boot-d.mean())>=abs(d.mean())))/5001)
        comparisons.append({'metric':metric,'baseline':float(la.mean()),'candidate':float(lb.mean()),'difference':float(d.mean()),'ci95':np.quantile(boot,[.025,.975]).tolist(),'p':pv})
    for row,p in zip(comparisons,old.holm([x.pop('p') for x in comparisons])): row['holm_p']=float(p)
    return {'n_games':len(y),'season_counts':dict(collections.Counter(str(r[1]) for r in preds)), 'baseline_mean':float(a.mean()), 'candidate_mean':float(b.mean()), 'hit_rate':float(y.mean()), 'comparisons':comparisons}


def main():
    if SCORED.exists() or ABORT.exists() or (HERE/'results.json').exists(): raise SystemExit('already scored or aborted')
    hashes={}; all_rows=[]; coverage={}
    try:
        for year in (2022,2023,2024,2025):
            yr=[]
            for week in range(1,16):
                url=f'https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard?dates={year}&seasontype=2&week={week}&groups=80&limit=1000'
                request=urllib.request.Request(url,headers={'User-Agent':'paper-research/1.0'})
                with urllib.request.urlopen(request,timeout=30) as response: raw=response.read(12_000_001)
                if len(raw)>12_000_000: raise ValueError('oversized response')
                path=HERE/f'espn_{year}_week{week:02d}.json.gz'
                with path.open('xb') as f:
                    with gzip.GzipFile(fileobj=f,mode='wb',mtime=0) as z: z.write(raw)
                hashes[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
                yr.extend(parse(json.loads(raw),year,week))
            if len(yr)<600: raise ValueError(f'{year}: only {len(yr)} final games')
            coverage[str(year)]={'final_games':len(yr),'neutral_site':sum(r['neutral'] for r in yr)}
            all_rows.extend(yr)
        if len({r['id'] for r in all_rows})!=len(all_rows): raise ValueError('duplicate IDs across requests')
        result=calculate(predict(all_rows)); result.update({'source_sha256':hashes,'coverage':coverage})
        (HERE/'results.json').write_text(json.dumps(result,indent=2)+'\n')
        SCORED.write_text(json.dumps({'status':'SCORED','round':27849,'family_id':'ncaaf|game_total_50|empirical_residual_cdf_vs_normal','sample_id':'NCAAF-REGULAR-TOTAL-2023-2025-ESPN','family_look_index':1,'sample_look_index':1,'n_games':result['n_games'],'holm_p':[x['holm_p'] for x in result['comparisons']],'prereg_commit':'0df3be049','results_path':str((HERE/'results.json').relative_to(ROOT))})+'\n')
        print(json.dumps(result,indent=2))
    except Exception as ex:
        ABORT.write_text(json.dumps({'status':'ABORTED','round':27849,'family_id':'ncaaf|game_total_50|empirical_residual_cdf_vs_normal','sample_id':'NCAAF-REGULAR-TOTAL-2023-2025-ESPN','reason':str(ex),'scored_looks':0,'source_sha256':hashes})+'\n')
        raise

if __name__=='__main__': main()
