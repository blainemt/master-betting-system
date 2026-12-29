"""Exploratory repair: observed offense snaps + independent box0 is not a DNP.

Never invent nonzero PBP timing. New panel/results only; primary stays intact.
"""
import os
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
import sys,json,math
from pathlib import Path
from collections import defaultdict,Counter
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from models.harness import norm_name
from scripts.matchup_E_eval import OUT,RAW,build,gain,metrics,selectors

def eligible_zero(position,stat,snap,prior_positive=False):
    try:ok=math.isfinite(float(snap)) and float(snap)>0
    except (TypeError,ValueError):return False
    if not ok:return False
    if stat=='pass_yds':return position=='QB' or prior_positive
    if stat=='rush_yds':return position in ['QB','RB','FB'] or prior_positive
    return position in ['RB','FB','WR','TE'] or prior_positive

def main():
    panel=pd.read_pickle(RAW/'nfl_panel.pkl.gz');existing=set(zip(panel.game,panel.player,panel.stat));games={r['game']:r for r in panel[['game','date','start']].drop_duplicates('game').to_dict('records')};native=pd.read_csv(ROOT/'data/raw/nfl_games.csv').fillna('');sch={r['game_id']:r for r in native.to_dict('records')};snaps={}
    for season in [2023,2024,2025,2026]:
        for r in pd.read_csv(ROOT/f'data/raw/nfl_v2/snap_counts_{season}.csv').to_dict('records'):
            if pd.notna(r.get('offense_pct')):
                k=(str(r['game_id']),str(r['team']),norm_name(r['player']));snaps[k]=max(snaps.get(k,0),float(r['offense_pct']))
    boxes=[]
    for season in [2023,2024,2025,2026]:
        for r in pd.read_csv(ROOT/f'data/raw/nfl_week_{season}.csv',low_memory=False).fillna('').to_dict('records'):
            game=r.get('game_id');team=r.get('team',r.get('recent_team',''))
            if not game:game=next((g for g,v in sch.items() if v['season']==r['season'] and v['week']==r['week'] and team in [v['home_team'],v['away_team']]),None)
            if game in games:boxes.append(dict(r,game=str(game),team=team,date=games[game]['date']))
    positives=defaultdict(list)
    for r in panel[panel.full>0].to_dict('records'):positives[(r['player'],r['stat'])].append(r['date'])
    columns={'pass_yds':'passing_yards','rush_yds':'rushing_yards','reception_yds':'receiving_yards','receptions':'receptions'};added=[];counts=Counter()
    for b in boxes:
        game=b['game'];player=str(b['player_id']);name=b.get('player_display_name') or b.get('player_name');snap=snaps.get((game,b['team'],norm_name(name)));pos=b.get('position','')
        for stat,col in columns.items():
            if (game,player,stat) in existing:continue
            prior=any(d<b['date'] for d in positives[(player,stat)])
            if not eligible_zero(pos,stat,snap,prior):counts['no_observed_offense_exposure_or_prior_role']+=1;continue
            try:value=float(b[col])
            except (ValueError,TypeError):continue
            if value!=0:counts['nonzero_missing_PBP_not_invented']+=1;continue
            added.append(dict(sport='nfl',game=game,date=b['date'],start=games[game]['start'],player=player,name=name,stat=stat,full=0.,cp=[0.,0.,0.],path=[[0.,0.]],minutes=None,exposure=snap,exposure_kind='snap_fraction',starter=None,team=b['team'],zero_role_repair=True));existing.add((game,player,stat));counts[stat+'_zero_added']+=1
    repaired=pd.concat([panel,pd.DataFrame(added)],ignore_index=True).sort_values(['date','game','player','stat']);assert not repaired.duplicated(['game','player','stat']).any();repaired.to_pickle(RAW/'nfl_zero_role_panel.pkl.gz')
    posted=json.loads((OUT/'E_POSTED_INPUTS.json').read_text())['rows'];new=build('nfl',posted,pseudo=False,suffix='_ZERO_ROLE',panel_tag='_zero_role');new['q']=.75*new.p+.25*new.empirical
    old=pd.read_pickle(OUT/'E_NFL_SCORED.pkl.gz');old=old[old.cohort=='posted_saved_model'];keys=['game','player','stat','line','side'];common=new.merge(old[keys+['empirical_blend']],on=keys,validate='one_to_one');common['old_empirical']=common.empirical_blend
    results={}
    for label,df in [('all_repaired_posted',new),('common_original_contracts',common)]:
        results[label]=dict(n=len(df),games=int(df.game.nunique()),dates=int(df.date.nunique()),gain=gain(df,'q'),sides={s:dict(before=metrics(z,'p'),after=metrics(z,'q')) for s,z in df.groupby('side')},selectors_rank_only=selectors(df,'p'),decision='NOT PROMOTED: post-primary data-completeness supplement; only2 games; current serving/source vintage not certified')
    common_compare=common.copy();common_compare['p']=common_compare.old_empirical;results['repair_vs_original_empirical_on_same_contracts']=gain(common_compare,'q')
    (OUT/'E_NFL_ZERO_ROLE_RESULTS.json').write_text(json.dumps(results,indent=2,allow_nan=False));(OUT/'E_NFL_ZERO_ROLE_INVENTORY.json').write_text(json.dumps(dict(original_rows=len(panel),repaired_rows=len(repaired),added_rows=len(added),counts=dict(counts),principle='Only independent full-game box0 with observed offense snap>0 and plausible current/prior role; never DNP=0 or fabricated nonzero timing.'),indent=2));new.to_pickle(OUT/'E_NFL_ZERO_ROLE_SCORED.pkl.gz');print('NFL zero-role repair',len(added),'additional rows; real scored',len(new),'common',len(common),flush=True)
if __name__=='__main__':main()
