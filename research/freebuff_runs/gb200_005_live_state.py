import json, math, os
from collections import defaultdict
import pandas as pd
import numpy as np

# Load NBA live states
rows=[]
with open('research/gb200_zero_miss/inputs/live_states_preholdout.jsonl') as f:
    for line in f:
        line=line.strip()
        if not line: continue
        o=json.loads(line)
        if o.get('league')=='nba':
            rows.append(o)
df=pd.DataFrame(rows)
# keep in-game and finals
df=df[df['status'].isin(['in','post'])].copy()
df['sec_remaining']=pd.to_numeric(df['sec_remaining'], errors='coerce')
df['period']=pd.to_numeric(df['period'], errors='coerce')
df['margin_home']=pd.to_numeric(df['margin_home'], errors='coerce')
df['home_score']=pd.to_numeric(df['home_score'], errors='coerce')
df['away_score']=pd.to_numeric(df['away_score'], errors='coerce')

# final outcome per event
finals=df[df['is_final']==True].sort_values('fetched_at').groupby('event_id').tail(1)
final_margin=dict(zip(finals['event_id'], finals['margin_home']))
final_date=dict(zip(finals['event_id'], finals['date']))

# use only events with known final
df=df[df['event_id'].isin(final_margin)].copy()
df['final_margin_home']=df['event_id'].map(final_margin)
df['date']=df['event_id'].map(final_date)
# exclude final rows themselves (state at end is trivial)
states=df[df['is_final']==False].copy()
# exclude period 0 or weird
states=states[(states['period']>=1)&(states['period']<=5)].copy()
states=states.dropna(subset=['sec_remaining','margin_home','period','final_margin_home'])

# define leading side: if margin_home > 0 home leads, <0 away leads, ==0 tie (exclude)
states=states[states['margin_home']!=0].copy()
states['leader_is_home']=states['margin_home']>0
states['abs_margin']=states['margin_home'].abs()
states['leader_won']=(np.sign(states['margin_home']) == np.sign(states['final_margin_home']))
# handle final_margin_home == 0 as loss for leader? (tie impossible in NBA final?) but just in case
states=states[states['final_margin_home']!=0].copy()

# time remaining in game (approx): regulation 4*12*60=2880 sec; OT 5*60
# for period 1-4: remaining = (4-period)*720 + sec_remaining
# for period >=5 (OT): remaining = (5-period)*300? better use (max_period-period)*period_len + sec_remaining
# but OT length 300s
def total_sec_remaining(row):
    p=int(row['period']); s=float(row['sec_remaining'])
    if p<=4:
        return (4-p)*720 + s
    else:
        # OT periods are 5 min
        return max(0.0, s)  # in OT, only sec_remaining in that OT; treat as small
states['total_sec_remaining']=states.apply(total_sec_remaining, axis=1)
states['total_sec_elapsed']=2880 - states['total_sec_remaining'].clip(upper=2880)
# for OT, elapsed > 2880
states.loc[states['period']>4,'total_sec_elapsed']=2880 + (300 - states['sec_remaining'].clip(upper=300))

# preholdout/holdout split by date: holdout is >=2026-12-28
states['date_str']=states['date'].astype(str)
states['is_holdout']=states['date_str'] >= '2026-12-28'
# also exclude any date >=2026-12-28 from discovery
disc=states[~states['is_holdout']].copy()
hold=states[states['is_holdout']].copy()
print('nba states total',len(states),'disc',len(disc),'hold',len(hold))
print('disc dates',disc['date_str'].nunique(), sorted(disc['date_str'].unique()))
print('hold dates',hold['date_str'].nunique(), sorted(hold['date_str'].unique()))
print('disc events',disc['event_id'].nunique(),'hold events',hold['event_id'].nunique())
print('disc leader_won rate', disc['leader_won'].mean())

# cluster key = event_id (game). For reporting also by date.
# We will evaluate candidate filters. Each candidate is a rule on (period, total_sec_remaining, abs_margin).
# We compute per-state hit rate BUT must cluster by game (a game contributes many states).
# To avoid pseudo-replication, for each (event_id, rule) we can take the LAST state in that game matching the rule
# (closest to decision time) or evaluate per-game: did leader at first time rule triggered win? 
# Better: sample at most 1 state per game per rule - the earliest time the rule becomes true (entry point). That's most realistic.
# We'll compute both: per-state (inflated) and per-game-entry (conservative).

def game_entry_rows(d, mask):
    sub=d[mask].copy()
    # earliest state in game where condition met = smallest total_sec_elapsed? or first fetched
    sub=sub.sort_values(['event_id','fetched_at'])
    return sub.groupby('event_id').head(1)

# define candidate grid
candidates=[]
# margin thresholds and time thresholds
for min_margin in [5,8,10,12,15,18,20,25]:
    for max_sec_remain in [720,600,480,360,300,240,180,120,60]:
        # rule: abs_margin >= min_margin and total_sec_remaining <= max_sec_remain and period>=3
        name=f"margin>={min_margin} & sec_remain<={max_sec_remain} & period>=3"
        candidates.append(('period>=3', min_margin, max_sec_remain, 3, name))
    for max_sec_remain in [360,300,240,180,120,60]:
        name=f"margin>={min_margin} & sec_remain<={max_sec_remain} & period==4"
        candidates.append(('period==4', min_margin, max_sec_remain, 4, name))

# also some combo rules
for min_margin in [10,15,20]:
    for min_period in [3,4]:
        for max_sec_remain in [300,180,120]:
            name=f"margin>={min_margin} & sec_remain<={max_sec_remain} & period>={min_period}"
            candidates.append((f'period>={min_period}', min_margin, max_sec_remain, min_period, name, True))

# dedupe by name
seen=set()
uniq=[]
for c in candidates:
    name=c[4]
    if name in seen: continue
    seen.add(name); uniq.append(c)
candidates=uniq
print('n_candidates',len(candidates))

def eval_rule(d, min_margin, max_sec_remain, min_period, period_exact=False):
    if period_exact:
        mask=(d['abs_margin']>=min_margin)&(d['total_sec_remaining']<=max_sec_remain)&(d['period']==min_period)
    else:
        mask=(d['abs_margin']>=min_margin)&(d['total_sec_remaining']<=max_sec_remain)&(d['period']>=min_period)
    entries=game_entry_rows(d, mask)
    if len(entries)==0:
        return None
    # cluster by game (entry is already 1 per game) and by date
    n_games=entries['event_id'].nunique()
    n_dates=entries['date_str'].nunique()
    hits=entries['leader_won'].sum()
    rate=hits/n_games
    # per-date rates for stability
    date_rates=entries.groupby('date_str')['leader_won'].mean()
    return {
        'n_games':int(n_games),'n_dates':int(n_dates),'hits':int(hits),'rate':float(rate),
        'date_rate_min':float(date_rates.min()),'date_rate_median':float(date_rates.median()),
        'date_rate_10pct':float(date_rates.quantile(0.1)) if len(date_rates)>=5 else float('nan'),
        'dates_ge97':int((date_rates>=0.97).sum()),'dates_total':int(len(date_rates)),
    }

# evaluate all candidates on discovery
rows_out=[]
for c in candidates:
    if len(c)==6:
        _, min_margin, max_sec_remain, min_period, name, period_exact = c
    else:
        _, min_margin, max_sec_remain, min_period, name = c
        period_exact = (min_period==4 and 'period==4' in name)
    res=eval_rule(disc, min_margin, max_sec_remain, min_period, period_exact=period_exact)
    if res is None: continue
    res['rule']=name
    res['min_margin']=min_margin
    res['max_sec_remain']=max_sec_remain
    res['min_period']=min_period
    res['period_exact']=period_exact
    rows_out.append(res)

res_df=pd.DataFrame(rows_out)
print('evaluated',len(res_df))
# filter to those with >=20 games and rate>=0.97
cand97=res_df[(res_df['n_games']>=20)&(res_df['rate']>=0.97)].sort_values(['rate','n_games'],ascending=[False,False])
print('candidates >=97% with >=20 games:', len(cand97))
print(cand97[['rule','n_games','n_dates','hits','rate','date_rate_min','date_rate_median']].head(20).to_string(index=False))

# save full ledger
res_df.to_csv('research/freebuff_runs/gb200_005_variant_ledger.csv', index=False)
cand97.to_csv('research/freebuff_runs/gb200_005_candidates_97.csv', index=False)
