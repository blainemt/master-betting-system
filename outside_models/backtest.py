"""Regenerate the audit ledger/report from frozen inputs and cached ESPN JSON.

Run from the repository root: python3 -m outside_models.backtest
"""
import csv
import json
import re
import statistics
from collections import Counter,defaultdict
from datetime import datetime,timezone,timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from . import parsers as p,espn,score

RAW=Path('research/outside_models/raw');DEST=RAW.parent
NY=ZoneInfo('America/New_York')

def at(s):return datetime.fromisoformat(s.replace('Z','+00:00'))
def label_date(s):return datetime.strptime(s+' 2026','%b %d %Y').date().isoformat()

def tier(row,event,announcements):
    if not event:return 'excluded','unmatched ESPN event (both teams must agree)',None,None
    start=at(event['start_utc']);date=start.astimezone(NY).date().isoformat()
    if row.get('self_post'):
        post=row['self_post']
        if at(post['posted_utc'])<start:return 'A_self_post',post['tweet_id'],post['posted_utc'],None
        return 'excluded','self post does not precede kickoff',None,None
    if row.get('third_party'):
        picked=row.get('picked_label')
        if row.get('captured_utc') and at(row['captured_utc'])<start:return 'A_third_party',row['source'],row['captured_utc'],None
        if picked and label_date(picked)<date:return 'A_third_party',row['source'],label_date(picked),None
        return 'excluded','third-party capture missing or same-day without resolved pregame time',None,None
    for a in announcements.get(row['capper'],{}).get(row['league'],[]):
        if a.get('games_from'):
            inside=a['games_from']<=date<=a['games_to']
        else:
            # Exact ESPN schedule week is required for undated sheet evidence.
            inside=row.get('week')==a.get('week') and row.get('week')==event.get('week')
        if not inside:continue
        if a.get('excluded'):return 'excluded',a['excluded'],None,None
        if at(a['announced_utc'])<start:return 'B_week_announced',a['tweet_id'],a['announced_utc'],None
        return 'excluded','game precedes announced board',None,None
    return 'excluded','no unambiguous pregame evidence in announcements.json',None,None

def main():
    if not (DEST/'PREREG.md').exists():raise RuntimeError('Preregistration required before scoring')
    announcements=json.loads((DEST/'announcements.json').read_text());manifest=json.loads((RAW/'MANIFEST.json').read_text())
    # Read immutable provenance and timelines; the hand-built proof table is the only evidence authority.
    json.loads((RAW/'x_all.json').read_text())
    for file in (RAW/'x').glob('*.txt'):file.read_text()
    rows=[];errors=[];schedules={};odds_cache={}
    def sched(lg,date=None,week=None):
        key=(lg,date,week)
        if key not in schedules:
            try:schedules[key]=espn.schedule(lg,date,week)
            except Exception as ex:errors.append({'operation':'schedule','league':lg,'date':date,'week':week,'error':type(ex).__name__});schedules[key]=[]
        return schedules[key]
    def add(r,capper,league,source,events):
        r.update(capper=capper,league=league,source=source,raw_sha256=manifest.get('./'+source,{}).get('sha256'),assumed_price=r.get('entry_prob') is None)
        r['posted_price_prob']=r.get('entry_prob') if r.get('priced_line',r['line'])==r['line'] else None
        r['assumed_price']=r['posted_price_prob'] is None
        e=espn.resolve(r,events)
        r['proof_tier'],r['proof_ref'],r['published_at'],_=tier(r,e,announcements)
        r['exclusion_reason']=r['proof_ref'] if r['proof_tier']=='excluded' else ''
        r['event_id']=e['event_id'] if e else r.get('event_id') or ''
        r['start_utc']=e['start_utc'] if e else '';r['minutes_before_start']=None
        if e:
            side=next((s for s in ('home','away') if espn.matches(r['team'],e,s)),None)
            if not side:r.update(proof_tier='excluded',exclusion_reason='pick team not matched to either ESPN competitor')
            r['selection']=side;r['home']=e['home'];r['away']=e['away']
            if r['published_at'] and 'T' in r['published_at']:r['minutes_before_start']=(at(e['start_utc'])-at(r['published_at'])).total_seconds()/60
            if side:
                if r.get('model_home_line') is not None:r['model_line']=r['model_home_line']*(1 if side=='home' else -1)
                elif r.get('projected_home') is not None:r['model_line']=(r['projected_away']-r['projected_home'])*(1 if side=='home' else -1)
                elif r.get('model_team') and r.get('model_line') is not None:
                    r['model_line']*=1 if espn.matches(r['model_team'],e,side) else -1
                if e['completed'] and e.get('home_score') is not None:
                    margin=(e['home_score']-e['away_score'])*(1 if side=='home' else -1);r['margin']=margin;r['result']=score.grade(margin,r['line'])
                    r['priced_result']=score.grade(margin,r.get('priced_line',r['line']))
                    r['publisher_mismatch']=bool(r.get('publisher_grade') and r['publisher_grade']!=r['priced_result' if r.get('third_party') else 'result'])
                else:r['result']='pending'
                # Closing evidence is useful for graded eligible rows; avoid treating future odds as close.
                if r.get('result') in ('win','loss','push') and r['proof_tier']!='excluded':
                    key=(league,e['event_id'])
                    if key not in odds_cache:
                        try:odds_cache[key]=espn.odds(*key)
                        except Exception as ex:errors.append(dict(operation='odds',league=league,event_id=e['event_id'],error=type(ex).__name__));odds_cache[key]=[]
                    providers=odds_cache[key];r['providers']=providers
                    closes=[v for v in providers if v[side]['close']['line'] is not None];r['n_books']=len(closes)
                    if closes:
                        close=statistics.median(v[side]['close']['line'] for v in closes);r['close_line']=close
                        nv=[];profits=[]
                        other='away' if side=='home' else 'home'
                        for v in closes:
                            price=v[side]['close']['price'];opp=v[other]['close']['price']
                            if price is not None:
                                profits.append(score.profit(score.grade(r['margin'],v[side]['close']['line']),price))
                                if opp is not None:nv.append(score.implied(price)/(score.implied(price)+score.implied(opp)))
                        r['close_profit']=score.mean(profits);r['close_nv']=score.mean(nv) if nv else .5;r['close_nv_assumed']=not bool(nv)
                        r['clv_prob']=score.clv_prob(r['line'],close,league,r['close_nv'])
        if r.get('model_line') is not None:r['model_proof_tier']=r['proof_tier']
        rows.append(r)
    for lg,name in [('nfl','sam_nfl_record.html'),('cfb','sam_ncaaf_record.html')]:
        for r in p.sam_record((RAW/name).read_text()):
            # Records use UTC dates for late games; scoreboards use local game dates.
            previous=(datetime.fromisoformat(r['date'])-timedelta(days=1)).date().isoformat()
            events={e['event_id']:e for date in (previous,r['date']) for e in sched(lg,date)}
            add(r,'sam',lg,name,list(events.values()))
    for file in sorted(RAW.glob('sas*Week*.csv')):
        lg='cfb' if file.name.startswith('sascfb') else 'nfl';week=int(re.search(r'Week(\d+)',file.name)[1]);events=sched(lg,week=week)
        for r in p.sheet(file.read_text()):r['week']=week;add(r,'sasser',lg,file.name,events)
    for lg,name in [('nfl','juke.html'),('cfb','jukecfb.html')]:
        for r in p.juke((RAW/name).read_text())+p.juke_pending((RAW/name).read_text()):
            r['date']=label_date(r['date_label']);r['third_party']=True;add(r,'sasser',lg,name,sched(lg,r['date']))
    self_posts=list(announcements['tier_a_self_posts'])
    # These two named picks are explicitly included in the supplied proof-table note.
    for post in announcements['tier_a_self_posts']:
        if 'also Tulane +7 and Coastal Carolina +1.5' in post.get('note',''):
            for pick in ('Tulane +7','Coastal Carolina +1.5'):
                self_posts.append(dict(post,pick=pick,game=post['game'].replace('Washington',pick.rsplit(' ',1)[0])))
    for post in self_posts:
        lg=post['league'];team,line=p.ticket(post['pick']);dates=re.findall(r'2026-\d\d-\d\d',post['game'])
        if not team or not dates:continue
        if 'road game' in post['game']:
            dates=[dates[0],(datetime.fromisoformat(dates[0])+timedelta(days=1)).date().isoformat()]
        candidates=[]
        for date in dates:
            candidates.extend(e for e in sched(lg,date) if espn.matches(team,e,'home') or espn.matches(team,e,'away'))
        if len(candidates)==1:
            e=candidates[0];r=dict(team=team,line=line,home=e['home'],away=e['away'],event_id=e['event_id'],self_post=post)
            if post.get('model_line'):r['model_team'],r['model_line']=p.ticket(post['model_line'])
            add(r,post['capper'],lg,'announcements.json',candidates)
        else:add(dict(team=team,line=line,home='',away='',self_post=post),post['capper'],lg,'announcements.json',[])
    for lg,capper,name in [('nfl','sam','sam_nfl.html'),('nba','sam','sam_nba_index.html'),('cfb','sam','sam_ncaaf_index.html'),('nfl','sasser','sas_nfl.html'),('cfb','sasser','sas_cfb.html')]:
        for r in p.board((RAW/name).read_text(),capper):
            try:date=datetime.strptime(r['day']+' 2026','%B %d %Y').date().isoformat()
            except (TypeError,ValueError):date='2026-10-21'
            r['capture_at']=manifest['./'+name]['fetched_local_mtime'];add(r,capper,lg,name,sched(lg,date))
    with (DEST/'source_observations.csv').open('w',newline='') as f:
        fields=sorted(set().union(*(r.keys() for r in rows)));writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
        for r in rows:writer.writerow({k:json.dumps(v,sort_keys=True) if isinstance(v,(dict,list)) else v for k,v in r.items()})
    # Strongest proof wins; audit every observed side/line difference.
    rank={'A_third_party':0,'A_self_post':1,'B_week_announced':2,'excluded':3};groups=defaultdict(list);unmatched=[]
    for r in rows:
        if r.get('event_id') and r.get('selection'):groups[(r['capper'],r['event_id'])].append(r)
        else:unmatched.append(r)
    final=[];disagreements=[]
    for key,rs in groups.items():
        variants={(r['selection'],r['line']) for r in rs}
        if len(variants)>1:disagreements.append({'capper':key[0],'event_id':key[1],'observations':[dict(source=r['source'],selection=r['selection'],line=r['line'],proof_tier=r['proof_tier']) for r in rs]})
        for side in sorted({r['selection'] for r in rs}):
            candidates=sorted([r for r in rs if r['selection']==side],key=lambda r:rank[r['proof_tier']]);winner=dict(candidates[0]);winner['all_sources']=[r['source'] for r in candidates]
            # Supplement missing model projections only when side AND posted line agree.
            for r in candidates[1:]:
                if r['line']==winner['line']:
                    for field in ('publisher_grade','publisher_mismatch','publisher_home','publisher_away'):
                        if field not in winner and field in r:winner[field]=r[field]
                if r['line']==winner['line'] and winner.get('model_line') is None and r.get('model_line') is not None:winner['model_line']=r['model_line'];winner['model_proof_tier']=r.get('model_proof_tier','excluded')
            final.append(winner)
    final+=unmatched
    for r in rows:
        if r.get('priced_line') is not None and r['priced_line']!=r['line']:
            disagreements.append(dict(capper=r['capper'],event_id=r['event_id'],observations=[dict(source=r['source']+' reveal',selection=r.get('selection'),line=r['line'],proof_tier=r['proof_tier']),dict(source=r['source']+' priced ticket',selection=r.get('selection'),line=r['priced_line'],proof_tier=r['proof_tier'])]))
    fields=sorted(set().union(*(r.keys() for r in final)))
    with (DEST/'history.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for r in final:w.writerow({k:json.dumps(v,sort_keys=True) if isinstance(v,(list,dict)) else v for k,v in r.items()})
    (DEST/'disagreements.json').write_text(json.dumps(disagreements,indent=2))
    results={}
    for capper in ('sam','sasser','pooled'):
        for league in ('nfl','cfb','nba','all'):
            for tiers in ('A','A+B'):
                selected=[r for r in final if (capper=='pooled' or r['capper']==capper) and (league=='all' or r['league']==league) and (r['proof_tier'].startswith('A_') or tiers=='A+B' and r['proof_tier']=='B_week_announced')]
                if capper=='pooled':
                    seen=set();unique=[]
                    for r in sorted(selected,key=lambda r:(rank[r['proof_tier']],r['capper'])):
                        key=(r['event_id'],r.get('selection'))
                        if key not in seen:unique.append(r);seen.add(key)
                    selected=unique
                if selected:results[f'{capper}/{league}/{tiers}']=score.summarize(selected,allow_announced_model=tiers=='A+B')
    tier_counts={f'{c}/{lg}':dict(Counter(r['proof_tier'] for r in final if r['capper']==c and r['league']==lg)) for c in ('sam','sasser') for lg in ('nfl','cfb','nba')}
    counts=Counter(r['proof_tier'] for r in final);excluded=Counter(r.get('exclusion_reason') for r in final if r['proof_tier']=='excluded')
    output=dict(as_of='2026-10-21',go_status={c:'NO-GO: forward live-capture N=0; historical results cannot qualify' for c in ('sam','sasser')},tiers=dict(counts),tier_counts=tier_counts,excluded_reasons=dict(excluded),results=results,disagreements=disagreements,errors=errors,source_rows=len(rows),canonical_rows=len(final),single_provider_rows=sum(r.get('n_books')==1 for r in final))
    Path('data/iteration').mkdir(parents=True,exist_ok=True);Path('data/iteration/outside_models.json').write_text(json.dumps(output,indent=2,sort_keys=True))
    def fmt(v):return 'NA' if v is None else f'{v:.3f}'
    def ci(r,k):return fmt(r.get(k))+(' ['+', '.join(fmt(v) for v in r[k+'_ci'])+']' if r.get(k+'_ci') else '')
    report=['# Outside models — 2026-10-21','','Cappers are candidate inputs scored against results, never followed. Both sources are **NO-GO**: historical results cannot meet the forward preregistered rule. See [PREREG.md](outside_models/PREREG.md).','','## Sources and proof','','Public boards: [Sam NFL](https://samthemodelman.smmodel.workers.dev/nfl/index.html), [Sam NBA](https://samthemodelman.smmodel.workers.dev/nba/index.html), [Sasser NFL](https://davidsasser.com/nfl). Juke and publisher histories are evaluated from the supplied frozen HTML/CSV, without refetching. ESPN request URLs are preserved verbatim inside each cached response envelope.','','Frozen inputs: `research/outside_models/raw/MANIFEST.json`; Sam graded records and current boards; Sasser NFL/CFB Google sheets and boards; Juke third-party captures. X timelines were read; only the supplied `announcements.json` proof table is used. ESPN public scoreboard supplies schedule and authoritative final scores; core odds supplies all returned providers. No Odds API calls.','','Primary A = third-party capture strictly before game local date, or visible timestamped self-post before kickoff. A+B is sensitivity only: week announcements do not freeze contents. Same-day Juke dates without resolved capture time are excluded. Board update stamps alone are not proof.','','Canonical tiers: '+json.dumps(dict(counts))+'. Input observations: '+str(len(rows))+', canonical rows: '+str(len(final))+'. Deduplication uses capper/event/side and strongest evidence. All observations, including superseded evidence and exclusions, are preserved in `outside_models/source_observations.csv`.','','Excluded reasons: '+json.dumps(dict(excluded))+'.','','Tier counts by capper/league: '+json.dumps(tier_counts)+'.','','## Results','','ROI and rates are fractions; intervals are event-clustered percentile 95% bootstrap, 5000 draws, seed 20261021. Pushes excluded from hit rate. ROI -110 is assumed, not an available historical price. Real ROI uses the exact Juke priced line; posted hit rate uses the publisher reveal. Missing prices/closing lines stay missing.','','| Capper / league / tier set | N W-L-P | Hit rate [CI] | Break-even | ROI real [CI] | ROI -110 [CI] | ROI close [CI] | CLV beat [CI] | Mean CLV probability | n close / real |','|---|---|---|---|---|---|---|---|---|---|']
    for key,r in results.items():report.append(f"| {key} | {r['n']} {r['w']}-{r['l']}-{r['p']} | {ci(r,'hit_rate')} | {fmt(r['break_even'])} | {ci(r,'roi_real')} | {ci(r,'roi_minus110')} | {ci(r,'roi_close')} | {ci(r,'clv_beat_rate')} | {ci(r,'clv_prob')} | {r['n_closing']} / {r['n_real_price']} |")
    report+=['','Additional CLV metrics (points and Juke probability movement; 95% clustered CIs):','']
    for key,r in results.items():report.append(f"- {key}: points {ci(r,'clv_points')}; Juke kickoff minus entry {ci(r,'juke_clv')}.")
    report+=['','## Value-add holdout','','Positive delta log loss/Brier means worse than market. Chronological event-date halves; beta fitted on earlier dates only. Underpowered for small samples. Primary A value-add requires the model projection itself to have tier-A evidence; a later sheet projection cannot inherit proof from a Juke pick. A+B allows announced projections. Model signal toward pick is close selected-side spread minus model selected-side spread.','','| Group | Train / test | Method | Delta log loss [CI] | Delta Brier |','|---|---|---|---|---|']
    for key,r in results.items():
        v=r['value_add']
        if v.get('fit_status') and v['fit_status']!='fitted':report.append(f"| {key} | {v.get('n_train',0)} / {v.get('n_test',0)} | Recalibration unavailable: {v['fit_status']} | NA | NA |")
        if not v.get('methods'):report.append(f"| {key} | {v.get('n',0)} eligible projection rows | {v.get('status','underpowered')} | NA | NA |")
        for method,m in v.get('methods',{}).items():report.append(f"| {key} | {v['n_train']} / {v['n_test']} ({v['status']}) | {method} | {fmt(m['delta_logloss'])} {m['ci']} | {fmt(m['delta_brier'])} |")
    report+=['','## Source disagreements','','| Capper | ESPN event | Observations (source, side, line, tier) |','|---|---|---|']
    for d in disagreements:report.append(f"| {d['capper']} | {d['event_id']} | "+'; '.join(f"{v['source']}: {v['selection']} {v['line']:+g} ({v['proof_tier']})" for v in d['observations'])+' |')
    report+=['','## Limits and operational status','',f"Single-provider closing coverage: {output['single_provider_rows']} rows. Every provider/open/close/juice is retained in history.csv; median selected-side closing spread, provider-specific closing juice/regrade for close ROI. Missing paired closing juice is flagged. Publisher-vs-independent mismatches (canonical, graded): {sum(r.get('publisher_mismatch',False) for r in final)}. ESPN retrieval errors: {len(errors)} (details in JSON).",'','Normal-margin CLV is an approximation, not measured ticket win probability. Integer pushes use half-point continuity mass and conditional win/(win+lose). Same-line CLV uses no-vig closing juice. Juke kickoff minus entry probability is a separate same-ticket price metric; see JSON. Sam record dates are matched on the named date and preceding local date (late games cross UTC midnight), requiring both team names and a unique event. Quarter lines are treated as the literal published threshold, not Asian split stakes. Shared inputs != independent confirmation: pooled groups count agreeing event/side once; all CIs cluster by event. Exclusions can create selection bias. Historical records can be edited and cannot establish forward value. No historical source qualifies for GO.','','Collector freezes our first-seen UTC time and versions changed lines/sides. It never fetches members-only props. Stored exact-line pregame quotes provide optional market probability; no offered price means no real-price ROI qualification.']
    Path('research/OUTSIDE_MODELS.md').write_text('\n'.join(report)+'\n')
    print(json.dumps({'tiers':dict(counts),'canonical_rows':len(final),'errors':len(errors),'headline':{k:v for k,v in results.items() if '/all/' in k and not k.startswith('pooled')}},indent=2))

if __name__=='__main__':main()
