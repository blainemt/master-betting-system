import json, time
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/fbq_ac1229_2_work'
T0 = time.time()
def log(m): print(f'[{time.time()-T0:6.1f}s] {m}', flush=True)

SHARP = {'betonlineag','bovada'}
MARKET_MAP = {'pts':'player_points','reb':'player_rebounds','ast':'player_assists','tpm':'player_threes'}

# causal prior role/rest features allowed (explicitly exclude closing-line fields)
ROLE_COLS = {
 'NBA': ['f_rest_days','f_b2b','f_three_in_four','f_opp_b2b','starter','position','home_flag',
         'f_min_mean','f_min_sd','f_pct_min24','f_pct_min20','f_pace','f_dvp','f_p_pf36','f_prior_over'],
 'NFL': ['f_rest_days','f_b2b','f_travel','f_tz','f_rest','f_is_qb','f_is_rb','f_is_wr','f_is_te',
         'f_toi','f_target_share','f_wopr','f_pp_share','f_ewm5_stat','f_min_mean','f_min_sd',
         'f_prior_over','f_pace','f_dvp','home_flag'],
 'NHL': ['f_b2b','f_opp_b2b','f_rest','f_toi','f_pp_toi','f_pp_share','f_shifts','f_rate_prior',
         'f_rate_prior3','f_toi_trend','f_min_mean','home_flag'],
}

def prep_sport(sp):
    p = f'/workspace/master-betting/research/freebuff_runs/gh029_work/panel_{sp}.parquet'
    cols = ['season','date_et','event_id','book','market','pn','line','snap','lead_min','ev_pos',
            'n_snap_ev','pnv','po','pu','overround','y_over','close_cons']
    df = pd.read_parquet(p, columns=cols)
    df['date_et'] = df.date_et.astype(str)
    df['snap'] = pd.to_numeric(df.snap, errors='coerce')
    df['line'] = pd.to_numeric(df.line, errors='coerce')
    df['pnv'] = pd.to_numeric(df.pnv, errors='coerce')
    df['po'] = pd.to_numeric(df.po, errors='coerce'); df['pu'] = pd.to_numeric(df.pu, errors='coerce')
    df['lead_min'] = pd.to_numeric(df.lead_min, errors='coerce')
    df['y_over'] = pd.to_numeric(df.y_over, errors='coerce')
    df['close_cons'] = pd.to_numeric(df.close_cons, errors='coerce')
    df = df[df.pnv.between(1e-4,1-1e-4) & df.po.between(1e-4,1-1e-4) & df.pu.between(1e-4,1-1e-4) & df.line.notna()].copy()
    df['is_sharp'] = df.book.isin(SHARP).astype(int)
    # consensus per book-snapshot group
    g = df.groupby(['season','date_et','event_id','market','pn','line','snap'], observed=True)
    cons = g.agg(
        fair_over=('pnv','median'), fair_mean=('pnv','mean'), fair_sd=('pnv','std'),
        n_books=('pnv','size'), pnv_min=('pnv','min'), pnv_max=('pnv','max'),
        raw_over=('po','median'), raw_under=('pu','median'), overround=('overround','mean'),
        lead_min=('lead_min','first'), ev_pos=('ev_pos','first'), n_snap_ev=('n_snap_ev','first'),
        y_over=('y_over','first'), close_cons=('close_cons','first'),
    ).reset_index()
    # sharp consensus
    sh = df[df.is_sharp==1].groupby(['season','date_et','event_id','market','pn','line','snap'], observed=True)['pnv'].median().reset_index().rename(columns={'pnv':'sharp_over'})
    cons = cons.merge(sh, on=['season','date_et','event_id','market','pn','line','snap'], how='left')
    cons['fair_mean'] = cons['fair_mean'].astype(float)
    cons['fair_sd'] = cons['fair_sd'].fillna(0.0)
    # first snapshot modal line per leg (player/market)
    firsts = cons[cons.ev_pos == 1].copy()
    if len(firsts):
        # pick modal line by count of books at first snapshot per event/market/pn
        f_line = (firsts.sort_values(['season','date_et','event_id','market','pn','n_books','line'], ascending=[True,True,True,True,True,False,True])
                  .groupby(['season','date_et','event_id','market','pn'], observed=True)
                  .agg(first_line=('line','first'), first_fair_any=('fair_over','first'),
                       first_raw_any=('raw_over','first'), first_snap=('snap','first'), first_lead=('lead_min','first')).reset_index())
        cons = cons.merge(f_line, on=['season','date_et','event_id','market','pn'], how='left')
        cons = cons.merge(cons[['season','date_et','event_id','market','pn','line','snap','fair_over','raw_over']]
                          .rename(columns={'fair_over':'first_fair_same','raw_over':'first_raw_same'}),
                          left_on=['season','date_et','event_id','market','pn','line','first_snap'],
                          right_on=['season','date_et','event_id','market','pn','line','snap'],
                          how='left', suffixes=('','_fdup'))
        cons = cons.drop(columns=[c for c in ['snap_fdup'] if c in cons.columns])
    else:
        cons['first_line']=np.nan; cons['first_fair_any']=np.nan; cons['first_raw_any']=np.nan
        cons['first_snap']=np.nan; cons['first_lead']=np.nan; cons['first_fair_same']=np.nan; cons['first_raw_same']=np.nan
    # eligible entry rows (non-close snapshots with exact-line close + outcome)
    e = cons[(cons.ev_pos < cons.n_snap_ev) & cons.close_cons.between(1e-4,1-1e-4) &
             cons.y_over.isin([0.0,1.0]) & (cons.lead_min >= 60)].copy()
    # canonical = latest non-close snapshot per leg (lead>=60)
    e = e.sort_values(['season','date_et','event_id','market','pn','line','ev_pos'])
    e['is_canonical'] = e.groupby(['season','date_et','event_id','market','pn','line'], observed=True)['ev_pos'].transform('max') == e.ev_pos
    e['is_canonical_120'] = False
    e120 = e[e.lead_min >= 120].copy()
    if len(e120):
        canon120 = e120.sort_values('ev_pos').groupby(['season','date_et','event_id','market','pn','line'], observed=True)['ev_pos'].transform('max')
        e.loc[e120.index, 'is_canonical_120'] = (e120.ev_pos.to_numpy() == canon120.to_numpy())
    # merge role/rest features
    hp = f'/workspace/master-betting/research/freebuff_runs/fbq943_work/hist_legs_mapped_{sp.lower()}.parquet'
    hl = pd.read_parquet(hp)
    hl['market'] = hl.market.replace(MARKET_MAP)
    keep = [c for c in ROLE_COLS[sp] if c in hl.columns]
    hl = hl[['event_id','player_key','market','line'] + keep].copy()
    hl['line'] = pd.to_numeric(hl.line, errors='coerce')
    hl = hl.drop_duplicates(['event_id','player_key','market','line'], keep='first')
    e = e.merge(hl.rename(columns={'player_key':'pn'}), on=['event_id','pn','market','line'], how='left')
    e['sport'] = sp
    log(f'{sp}: raw {len(df):,}; consensus {len(cons):,}; entry rows {len(e):,}; canonical {int(e.is_canonical.sum()):,}; canon120 {int(e.is_canonical_120.sum()):,}')
    return e

parts = [prep_sport(sp) for sp in ['NBA','NFL','NHL']]
e = pd.concat(parts, ignore_index=True)
# expand both sides (over/under)
rows=[]
for side in ['over','under']:
    d = e.copy()
    d['side'] = side
    if side == 'over':
        d['entry_fair'] = d.fair_over
        d['entry_raw'] = d.raw_over
        d['first_fair'] = d.first_fair_same.fillna(d.first_fair_any)
        d['first_raw'] = d.first_raw_same.fillna(d.first_raw_any)
        d['sharp_fair_side'] = d.sharp_over
        d['close_fair'] = d.close_cons
        d['y'] = d.y_over
    else:
        d['entry_fair'] = 1.0 - d.fair_over
        d['entry_raw'] = d.raw_under
        d['first_fair'] = 1.0 - d.first_fair_same.fillna(d.first_fair_any)
        d['first_raw'] = 1.0 - d.first_raw_same.fillna(d.first_raw_any)
        d['sharp_fair_side'] = 1.0 - d.sharp_over
        d['close_fair'] = 1.0 - d.close_cons
        d['y'] = 1.0 - d.y_over
    rows.append(d)
legs = pd.concat(rows, ignore_index=True)
legs['entry_fair'] = legs.entry_fair.clip(1e-4,1-1e-4)
legs['first_fair'] = legs.first_fair.clip(1e-4,1-1e-4)
legs['close_fair'] = legs.close_fair.clip(1e-4,1-1e-4)
legs['sharp_fair_side'] = legs.sharp_fair_side.clip(1e-4,1-1e-4)
legs['has_sharp'] = legs.sharp_fair_side.notna().astype(int)
legs['sharp_minus_cons'] = legs.sharp_fair_side - legs.entry_fair
legs['disp_sd'] = legs.fair_sd.astype(float)
legs['disp_range'] = legs.pnv_max - legs.pnv_min
legs['raw_minus_fair'] = legs.entry_raw - legs.entry_fair
legs['overround'] = legs.overround.astype(float)
legs['n_books'] = legs.n_books.astype(float)
legs['log_n_books'] = np.log1p(legs.n_books)
legs['log_lead'] = np.log1p(legs.lead_min)
legs['first_fair_same_present'] = legs.first_fair_same.notna().astype(int)
legs['move_pp_since_first'] = legs.entry_fair - legs.first_fair
legs['move_logit_since_first'] = np.log(legs.entry_fair/(1-legs.entry_fair)) - np.log(legs.first_fair/(1-legs.first_fair))
legs['raw_move_since_first'] = legs.entry_raw - legs.first_raw
legs['line_changed'] = (legs.line != legs.first_line).astype(int)
legs['line_move'] = legs.line - legs.first_line
legs['entry_band_35_95'] = legs.entry_fair.between(0.35-1e-9,0.95+1e-9)
legs['entry_raw_band_35_95'] = legs.entry_raw.between(0.35-1e-9,0.95+1e-9)
legs['entry_band_35_70'] = legs.entry_fair.between(0.35-1e-9,0.70+1e-9)
legs['raw_band_35_70'] = legs.entry_raw.between(0.35-1e-9,0.70+1e-9)
legs['date_et'] = legs.date_et.astype(str)
legs['gid'] = legs.event_id.astype(str)
out = WORK / 'hist_legs.parquet'
legs.to_parquet(out, index=False)
# audit counts canonical by season and by date for split choice
can = legs[legs.is_canonical]
aud = dict(
    rows_all=int(len(legs)), rows_canonical=int(len(can)),
    canonical_by_season={str(k): int(v) for k,v in can.groupby(['sport','season']).size().items()},
    canonical_by_sport={str(k): int(v) for k,v in can.groupby('sport').size().items()},
    canonical_band_35_95={str(k): int(v) for k,v in can[can.entry_band_35_95].groupby('sport').size().items()},
    year_month_canonical={str(k): int(v) for k,v in can.assign(ym=can.date_et.str[:7]).groupby('ym').size().items()},
    date_min=can.date_et.min(), date_max=can.date_et.max(),
)
(WORK / 'hist_prep_audit.json').write_text(json.dumps(aud, indent=2))
log(f'wrote {out} rows={len(legs):,}, canonical={len(can):,}')
print(json.dumps({k: aud[k] for k in ['canonical_by_season','canonical_by_sport','canonical_band_35_95']}, indent=2))
print('ym tail:', dict(list(aud['year_month_canonical'].items())[-12:]))
