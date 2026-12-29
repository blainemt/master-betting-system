"""Free ESPN settlement of already-frozen observations; no forecasts or paid feeds."""
import collections
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import numpy as np
from research.early_season_spreads import paper
from research.early_season_spreads.run import get, utc, ET, game

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'research/loop_runs'
CACHE = OUT/'cache_20261028'

def in_window(start):
    return start and '2026-10-22' <= utc(start).astimezone(ET).date().isoformat() <= '2026-10-28'

def backup(path):
    dest=CACHE/(Path(path).name+'.before.sqlite')
    if not dest.exists():
        dest.parent.mkdir(parents=True,exist_ok=True)
        with sqlite3.connect(path) as source, sqlite3.connect(dest) as target: source.backup(target)

def run():
    import app
    now=datetime.now(timezone.utc).isoformat()
    backup(ROOT/'data/early_season_spreads.sqlite');backup(ROOT/'data/master.db')
    scores={};sources=[]
    def fetch(url,name):
        path=CACHE/(name+'.json')
        for attempt in range(3):
            try:
                data=get(url,path); break
            except Exception:
                if attempt==2: raise
        sources.append(dict(path=str(path.relative_to(ROOT)),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),url=url))
        return data
    with paper.connect(ROOT/'data/early_season_spreads.sqlite') as c:
        with sqlite3.connect(CACHE/'early_season_spreads.sqlite.before.sqlite') as saved:
            before=saved.execute('select count(*) from grades').fetchone()[0]
        for day in range(22,29):
            data=fetch(f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=202610{day}&limit=1000',f'nba_202610{day}')
            for e in data.get('events',[]):
                scores[e['id']]=e
                paper.grade(c,e,now)
        newly=c.execute('select count(*) from grades').fetchone()[0]-before
        ledger=paper.export(c,ROOT/'research/early_season_spreads/paper_ledger.json')
    first={}
    for r in sorted(ledger['observations'],key=lambda r:(utc(r['captured_at']),r['id'])):
        if in_window(r['start_utc']) and r['timing']=='pregame' and utc(r['captured_at'])<utc(r['start_utc']) and r['early']==1 and r['selection']:
            first.setdefault(r['event_id'],r)
    counts=collections.Counter(r['selection_result'] or 'pending' for r in first.values())
    binary=[int(r['selection_result']=='win') for r in first.values() if r['selection_result'] in ('win','loss')]
    ci=None
    if binary:
        rng=np.random.default_rng(20261028);a=np.array(binary);ci=np.quantile(a[rng.integers(len(a),size=(10000,len(a)))].mean(axis=1),[.025,.975]).tolist()
    spread=dict(n=len(first),record=dict(counts),ats_ci95=ci,first_rows=list(first.values()),new_grades_all_observations=newly,excluded_snapshots=sum(in_window(r['start_utc']) for r in ledger['observations'])-len(first))
    c=sqlite3.connect(ROOT/'data/master.db');c.row_factory=sqlite3.Row
    rows=[dict(r) for r in c.execute('select p.*,e.start_utc as event_start from pick_log p left join events e using(event_id)') if in_window(r['start_utc'] or r['event_start'])]
    eligible=[r for r in rows if r['start_utc'] and utc(r['shown_at'])<utc(r['start_utc']) and (not r['event_start'] or utc(r['shown_at'])<utc(r['event_start']))]
    before=sum(r['result'] is not None for r in eligible);new=0;excluded=0
    leagues={'nba':'basketball/nba','nhl':'hockey/nhl','nfl':'football/nfl','mlb':'baseball/mlb'}
    events={}
    for r in eligible:
        if r['result'] is not None:continue
        flags=str(r.get('flags'))
        if 'real:' in flags or any(t in flags for t in ('paper:kalshi_alt','paper:nfl_alt_dist')):
            excluded+=1;continue
        eid=r['event_id']
        if eid not in events:
            summary=fetch(f"https://site.api.espn.com/apis/site/v2/sports/{leagues[r['league']]}/summary?event={eid}",r['league']+'_'+eid)
            app._box[eid]=summary
            event=summary.get('header',{})
            if not event.get('competitions'):events[eid]=None;continue
            comp=event['competitions'][0];teams={v['homeAway']:v for v in comp['competitors']}
            if not comp.get('status',{}).get('type',{}).get('completed'):events[eid]=None;continue
            events[eid]=dict(event_id=eid,league=r['league'],completed=1,home_score=float(teams['home']['score']),away_score=float(teams['away']['score']))
        e=events[eid]
        if not e:continue
        actual=None
        if r['market'].startswith('PROP:'):
            stat=r['market'][5:]
            combos={'player_points_rebounds_assists':['player_points','player_rebounds','player_assists'],'player_points_rebounds':['player_points','player_rebounds'],'player_points_assists':['player_points','player_assists'],'player_rebounds_assists':['player_rebounds','player_assists']}
            vals=[app.box_stat(e,r['player'],s) for s in combos.get(stat,[stat])]
            if any(v is None for v in vals):continue
            actual=sum(vals);result='push' if actual==r['line'] else 'win' if (actual>r['line'])==(r['selection']=='over') else 'loss'
        else:
            result=app.grade(dict(r,manual_result=None),e)
            actual=e['home_score']+e['away_score'] if r['market']=='TOTAL' else e['home_score']-e['away_score']
        if result:
            c.execute('update pick_log set result=?,actual=?,graded_at=? where id=? and result is null',(result,actual,now,r['id']));r.update(result=result,actual=actual);new+=1
    c.commit();c.close()
    keys=lambda r:(r['event_id'],r['player'],r['market'],r['selection'],r['line'],r['venue'])
    pick=dict(window_rows=len(rows),pregame_rows=len(eligible),unique_contracts=len({keys(r) for r in eligible}),games=len({r['event_id'] for r in eligible}),scheduled_rows=sum(r['ranking_source']=='scheduled_pregame' for r in eligible),already_graded=before,newly_graded=new,remaining_ungraded=sum(r['result'] is None for r in eligible),venue_specific_excluded=excluded,by_league={lg:dict(rows=sum(r['league']==lg for r in eligible),graded=sum(r['league']==lg and r['result'] is not None for r in eligible)) for lg in leagues},captures_by_utc_date=dict(collections.Counter(r['shown_at'][:10] for r in eligible)))
    payload=dict(as_of=now,spread=spread,picks=pick,sources=sources)
    (OUT/'2026-10-28_audit.json').write_text(json.dumps(payload,indent=2))
    lines=['# Forward early-season spread v1 — 2026-10-28','',f'As of {now}; game dates Oct 22–28 Eastern. First genuinely pregame frozen entry per event; no backdated entries.', '',f"N = {len(first)} games; ATS {counts['win']}-{counts['loss']}-{counts['push']} (W-L-P); pending {counts['pending']}. 95% game-cluster bootstrap ATS CI: {ci} (10,000 draws, seed 20261028; pushes excluded).",'',f"Excluded additional/retro snapshots in window: {spread['excluded_snapshots']}. Newly graded observations (including repeat snapshots, not independent bets): {newly}.",'','**NOT-YET** — PAPER_GO: no. The v1 PREREG specifies paper monitoring only and has no numeric GO rule. Under the standing gate (N≥200, ROI lower CI>0, CLV-win lower CI>50%), this sample cannot pass. Ledger stores handicaps but no offered side prices; real-price ROI is unavailable. No independently frozen closing quotes: CLV unavailable. No -110 assumption or postgame close substitution.','', '| Game | Captured UTC | Start UTC | Handicap home | Selection | Result |','|---|---|---|---:|---|---|']
    for r in first.values():lines.append(f"| {r['away']} @ {r['home']} | {r['captured_at']} | {r['start_utc']} | {r['handicap']} | {r['selection']} | {r['selection_result']} |")
    lines+=['','ESPN raw responses, URLs and SHA256 provenance: `research/loop_runs/2026-10-28_audit.json`; cached files under `research/loop_runs/cache_20261028`. Frozen observations dated Oct 24–28 cannot be reconstructed where absent. Oct 28 is an incomplete day at capture time.','', 'Scheduler diagnosis: `data/logs/app.log` shows database lock during daily iteration followed by a second lock in `slog` inside the scheduler exception handler, terminating its daemon thread. `sched_log` ends Oct 22 17:19 UTC; event updates end 17:25 UTC. Fixed scheduler exception recovery and moved isolated free spread hook before other tick jobs. Regression tests verify the double-lock path and hook ordering.']
    (ROOT/'research/early_season_spreads/FORWARD_2026-10-28.md').write_text('\n'.join(lines)+'\n')
    (OUT/'2026-10-28_picks.md').write_text('# Frozen picks audit\n\nGame-start dates Oct 22–28 Eastern; strict UTC timestamp comparisons. Counts include snapshots, with distinct contracts separate.\n\n```json\n'+json.dumps(pick,indent=2)+'\n```\n\nOnly unresolved eligible picks graded from ESPN finals and exact player stat mappings. Missing stats/DNP remain unresolved; real/venue-specific settlements excluded. Existing grades retained. Capture-date counts above show the Oct 23–27 gap and Oct 28 resumption. Oct 28 entries remain pending before start.\n')
    print(json.dumps(dict(spread={k:v for k,v in spread.items() if k!='first_rows'},picks=pick),indent=2))

if __name__=='__main__':run()
