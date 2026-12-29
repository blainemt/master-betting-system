"""B1 offline refit/evaluation. Read-only SQLite, cached public data, no fetches.
Run from repository root. All fit data strictly precedes evaluated dates.
"""
import json
import math
import pickle
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo
from statistics import median
from datetime import timedelta

import numpy as np
from scipy.stats import nbinom, poisson

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine import book_floor, floor_cal
from models import nba
from models.harness import norm_name, nb_sf
from odds_hist.eval import norm as hist_name, devig

OUT = Path(__file__).parent
GRID = [1, 1.5, 2, 3, 5, 8, 12, 20, 35, 60, 100, None]
FLOORS = {('nba','points'):[10,15,20], ('nba','rebounds'):[4,6,8],
          ('nba','assists'):[2,4,6], ('nba','threes'):[1,2,3],
          ('nhl','shots_on_goal'):[1,2,3], ('nhl','points'):[1]}
BANDS = [(.75,.80),(.80,.85),(.85,.90),(.90,.95),(.95,1.0000001)]


def predict(rows, size):
    line = np.array([r['line'] for r in rows]); p = np.array([r['market_p'] for r in rows])
    k = np.array([r['k'] for r in rows]); lo = np.zeros(len(rows)); hi = np.full(len(rows), 200.)
    sf = (lambda k,mu: poisson.sf(k-1,mu)) if size is None else (lambda k,mu: nbinom.sf(k-1,size,size/(size+mu)))
    for _ in range(42):
        mid = (lo+hi)/2; low = sf(np.floor(line)+1,mid) < p
        lo = np.where(low,mid,lo); hi = np.where(low,hi,mid)
    return sf(k,(lo+hi)/2)


def bootstrap(values, games):
    if len(set(games)) < 2: return None
    _, ix = np.unique(games, return_inverse=True)
    sums = np.bincount(ix, weights=values); counts = np.bincount(ix)
    samples = np.random.default_rng(102901).integers(len(sums), size=(4000,len(sums)))
    return np.quantile(sums[samples].sum(1)/counts[samples].sum(1), [.025,.975]).tolist()


def losses(p,y):
    p = np.clip(p,1e-9,1-1e-9)
    return {'brier':(p-y)**2,'logloss':-y*np.log(p)-(1-y)*np.log1p(-p)}


def score(rows, names=('live','book','blend','minimum')):
    if not rows: return {'n':0,'games':0}
    y=np.array([r['y'] for r in rows]); games=[r['event_id'] for r in rows]
    out={'n':len(rows),'games':len(set(games)),'models':{}}
    base=losses(np.array([r['live'] for r in rows]),y) if 'live' in names else None
    for name in names:
        p=np.array([r[name] for r in rows]); ls=losses(p,y)
        m={key:float(v.mean()) for key,v in ls.items()}
        if base:
            m['gain_vs_live']={key:{'mean':float((base[key]-v).mean()),'ci95':bootstrap(base[key]-v,games)} for key,v in ls.items()}
        m['reliability']=[]
        for lo,hi in BANDS:
            ix=(p>=lo)&(p<hi)
            if not ix.any():continue
            m['reliability'].append(dict(band=f'{lo:.2f}-{min(hi,1):.2f}',n=int(ix.sum()),games=len(set(np.array(games)[ix])),stated=float(p[ix].mean()),hit=float(y[ix].mean()),hit_minus_stated_ci95=bootstrap(y[ix]-p[ix],np.array(games)[ix])))
        out['models'][name]=m
    return out


def refit():
    cached=pickle.load(open(ROOT/'research/loop_runs/ideas_2026-10-29/cache_contracts.pkl','rb'))
    results={}; sizes={}
    # Reconstruct median-book anchors from actual paired source rows. The ideas
    # cache's market_p is an arithmetic mean, so do not silently call it median.
    db=ro('odds_hist'); latest={}; source_audit=Counter()
    for raw in db.execute("SELECT * FROM prop_lines WHERE sport IN ('basketball_nba','icehockey_nhl')"):
        q=dict(raw)
        if book_floor.dt(q['snapshot_ts'])>book_floor.dt(q['commence_time'])-timedelta(minutes=5):source_audit['too_late']+=1;continue
        key=(q['sport'],q['event_id'],q['market'],hist_name(q['player']),q['book'])
        if key not in latest or book_floor.dt(q['snapshot_ts'])>book_floor.dt(latest[key]['snapshot_ts']):latest[key]=q
    db.close();paired=defaultdict(list)
    for key,q in latest.items():
        try:p=devig(q['over_price'],q['under_price'])
        except (TypeError,ValueError,ZeroDivisionError):continue
        paired[key[:4]+(q['line'],)].append(p)
    for sport in ('basketball_nba','icehockey_nhl'):
        converted=[]
        for c in cached[sport]:
            key=(sport,c['event_id'],c['market'],hist_name(c['player']),c['line'])
            if key not in paired:source_audit['cache_contract_without_exact_source_name']+=1;continue
            converted.append(dict(c,market_p=median(paired[key])))
        cached[sport]=converted
    for (lg,stat),floors in FLOORS.items():
        rows=[]
        for c in cached['basketball_nba' if lg=='nba' else 'icehockey_nhl']:
            if c['market']!='player_'+stat or abs(c['line']%1-.5)>1e-8 or not .03<c['market_p']<.97:continue
            for k in floors:
                if k <= math.floor(c['line']):rows.append(dict(c,k=k,y=int(c['actual']>=k)))
        # Freeze original season split for honest historic check; deployment refit only pre-Oct2026.
        tr=[r for r in rows if r['date']<'2025-08-01']; te=[r for r in rows if '2025-08-01'<=r['date']<'2026-10-01']
        final=[r for r in rows if r['date']<'2026-10-01']
        def fit(rr):
            y=np.array([r['y'] for r in rr]); scores={str(s):float(np.mean((predict(rr,s)-y)**2)) for s in GRID}
            return min(GRID,key=lambda s:scores[str(s)]),scores
        if not tr or not te:continue
        r0,train_scores=fit(tr); r1,final_scores=fit(final)
        # Runtime NB only: Poisson grid represented as large finite r if selected.
        sizes[lg+':'+stat]=r1 if r1 is not None else 1000000.
        nb=predict(te,r0); pp=predict(te,None); y=np.array([r['y'] for r in te]); games=[r['event_id'] for r in te]
        gain=losses(pp,y)['brier']-losses(nb,y)['brier']
        results[lg+':'+stat]=dict(train_n=len(tr),holdout_n=len(te),holdout_games=len(set(games)),train_r=r0,refit_n=len(final),refit_r=r1,train_grid=train_scores,refit_grid=final_scores,brier_gain_vs_poisson=float(gain.mean()),gain_ci95=bootstrap(gain,games),holdout=score([dict(r,book=float(p)) for r,p in zip(te,nb)],('book',)))
        print('refit',lg,stat,r0,r1,flush=True)
    result=dict(cutoff_exclusive='2026-10-01',anchor='median paired no-vig, latest source snapshot per book <= source commence minus 5 minutes; modal cache identity/strike',source_audit=dict(source_audit),objective='Brier on strictly softer predefined floors; half-line main contracts only',sizes=sizes,markets=results)
    (OUT/'B1_refit.json').write_text(json.dumps(result,indent=2))
    return result


def ro(name):
    c=sqlite3.connect(f'file:{ROOT}/data/{name}.db?mode=ro',uri=True);c.row_factory=sqlite3.Row;return c


def live_replay(rows):
    """Literal CURRENT live floor_cal replay, clearly retrospective diagnostic.

    Means use strictly earlier PT slate dates (stricter than UTC day); current shape/posthoc may
    contain test dates, so this comparator never authorizes promotion.
    """
    runtime=nba.Runtime(); result={}; coef=runtime.coef['r']
    for day in sorted({r['date'] for r in rows if r['league']=='nba'}):
        prior=[x for h in runtime.by.values() for x in h if x['date']<day]
        minutes=sum(x['minutes'] for x in prior)
        rates={st:sum(x[st] for x in prior)/minutes for st in coef} if minutes else runtime.league
        needed={norm_name(r['player']) for r in rows if r['date']==day and r['league']=='nba'}
        for name in needed:
            f=nba.feats([x for x in runtime.by.get(name,[]) if x['date']<day],rates)
            if f:result[day,name]=f
    for r in rows:
        st=r['market']; f=result.get((r['date'],norm_name(r['player'])))
        if r['league']=='nba' and f and st in coef:
            mu=max(.05,f[st]); p=floor_cal.probability('nba',st,r['floor'],mu)
            r['current_live']=p if p is not None else nb_sf(r['floor']-.5,mu,coef[st])
    return rows


def main():
    fit=json.loads((OUT/'B1_refit.json').read_text()) if '--reuse-refit' in sys.argv else refit()
    for key,size in fit['sizes'].items():book_floor.SIZES[tuple(key.split(':'))]=size
    c,s=ro('master'),ro('snapshots')
    rows=json.loads((ROOT/'research/loop_runs/wave29plus_2026-10-29/W29_rungs.json').read_text())
    ledger=[json.loads(x) for x in (ROOT/'data/iteration/soft_leg_ledger.jsonl').read_text().splitlines()]
    # Additional already-graded plan artifacts; no writes/freezes or network.
    plans=[]
    for p in sorted((ROOT/'research/plans').glob('*.json')):
        try:d=json.loads(p.read_text())
        except (ValueError,OSError):continue
        if not isinstance(d,dict):continue
        for r in d.get('list_a_soft',[]):
            if r.get('result') not in ('win','loss') or not r.get('start_utc') or not r.get('fetched_at'):continue
            plans.append(dict(r,source_file=str(p.relative_to(ROOT))))
    picks=[]; pick_audit=Counter()
    for raw in c.execute("SELECT p.*, e.start_utc AS event_start FROM pick_log p LEFT JOIN events e ON p.event_id=e.event_id WHERE p.venue='Kalshi' AND p.selection='over' AND p.market LIKE 'PROP:%' AND p.model_prob IS NOT NULL AND p.result IN ('win','loss') ORDER BY p.shown_at"):
        r=dict(raw); start=r.get('start_utc') or r.get('event_start')
        if not start or book_floor.dt(r['shown_at'])>=book_floor.dt(start):pick_audit['missing_start_or_in_game']+=1;continue
        if r.get('line') is None or abs(r['line']%1-.5)>1e-8:pick_audit['not_half_integer_threshold']+=1;continue
        ticker=re.search(r'kalshi_ticker=([^\"\s]+)',r.get('flags') or '')
        ticker=ticker.group(1).rstrip(',]') if ticker else r['leg_key']
        picks.append(dict(ticker=ticker,league=r['league'],event_id=r['event_id'],player=r['player'],market=book_floor.stat_name(r['market']),floor=int(math.floor(r['line'])+1),model=r['model_prob'],actual=r['actual'],y=int(r['result']=='win'),date=book_floor.dt(start).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat(),fetched_at=r['shown_at'],start_utc=start,forecast_time_provenance='pick_log shown_at (recorded fill timestamp)',pick_log_id=r['id']))
    # One retained probability per unique contract; earliest pregame record.
    picks=list({r['ticker']:r for r in reversed(picks)}.values())
    index=book_floor.QuoteIndex.from_connections(c,s,{r['event_id'] for r in rows+picks})
    exclusions=Counter(); anchors={}; matched=[]
    for r in rows:
        key=(r['league'],r['event_id'],norm_name(r['player']),r['market'],r['fetched_at'],r['start_utc'])
        if key not in anchors:anchors[key]=index.anchor(*key[:4],key[5],key[4])
        a=anchors[key]
        if not a:exclusions['no_timestamp_safe_paired_main_proxy']+=1;continue
        p=book_floor.book_floor_prob(a['line'],a['p_over_nv'],r['floor'],r['market'],r['league'])
        if p is None:exclusions['unsupported_market']+=1;continue
        rr=dict(r,book=p,book_anchor=a)
        matched.append(rr)
    live_replay(matched)
    def cohort(rr,field):
        out=[]
        for r in rr:
            if r.get(field) is None:continue
            p=r[field]; b=r['book'];out.append(dict(r,live=p,blend=(p+b)/2,minimum=min(p,b)))
        return out
    asof=cohort(matched,'model');literal=cohort(matched,'current_live')
    # Ledger grades/model are observable but missing served timestamps: do not
    # assign W29's last quote timestamp to a different saved forecast.
    ladder={r['ticker']:r for r in rows}; ledger_audit=Counter(); ledger_rows=[]
    for r in ledger:
        if r.get('result') not in ('win','loss'):ledger_audit['ungraded']+=1;continue
        if r.get('floor') is None:ledger_audit['not_player_floor']+=1;continue
        if r['ticker'] not in ladder:ledger_audit['no_ladder_event_mapping']+=1;continue
        ledger_audit['mapped_but_missing_saved_forecast_time']+=1
        ledger_rows.append(dict(ticker=r['ticker'],model=r.get('model'),date=r['date'],status='excluded: no timestamp on saved model observation'))
    saved=[]; saved_by_ticker={}
    for r in picks:
        fields=index.fields(r['league'],r['event_id'],r['player'],r['market'],r['floor'],r['start_utc'],r['fetched_at'])
        if fields['book_nb'] is None:pick_audit['no_safe_book']+=1;continue
        rr=dict(r,book=fields['book_nb'],book_anchor=fields['book_nb_anchor'])
        saved.append(rr);saved_by_ticker[r['ticker']]=rr
    ledger_matched=[]
    for r in ledger:
        p=saved_by_ticker.get(r['ticker'])
        if p and r.get('model') is not None and abs(p['model']-r['model'])<1e-8:
            ledger_matched.append(p)
    for row in ledger_rows:
        p=saved_by_ticker.get(row['ticker'])
        if p and row.get('model') is not None and abs(p['model']-row['model'])<1e-8:
            row.update(status='recorded-model diagnostic: exact pregame pick_log ticker/probability match; model generation time unknown', pick_log_id=p['pick_log_id'], recorded_at=p['fetched_at'], book_anchor=p['book_anchor'])
    ledger_audit['recovered_exact_probability_and_ticker_from_pregame_pick_log']=len(ledger_matched)
    saved=cohort(saved,'model');ledger_matched=cohort(ledger_matched,'model')
    result=dict(promotion=False,gate_default=False,coverage=dict(w29_total=len(rows),timestamp_safe_book=len(matched),past_only_replay_model=len(asof),current_literal_model=len(literal),exclusions=dict(exclusions),ledger_total=len(ledger),ledger_audit=dict(ledger_audit),additional_graded_plan_rows=len(plans),pregame_saved_pick_contracts=len(picks),saved_pick_book_matched=len(saved),saved_pick_audit=dict(pick_audit)),
                caveats=['Main line inferred by modal coverage across latest paired book snapshots, not explicitly labelled in store.', 'W29 model is earlier-month floor_cal replay, NOT a retained served Model %. NBA means use earlier-date boxes; W29 NHL points is a diagnostic, not daily_plan SOG.', 'Current live replay uses current fitted parameters retrospectively; diagnostic only, cannot authorize promotion.', 'Ledger lacks forecast timestamps; recover only exact ticker+probability matches from pregame pick_log. shown_at on these records is a fill timestamp, not an independently retained model-generation timestamp; no historical model version supplied. This is a recorded-model diagnostic, not certified served floor_cal validation.', 'Historical dates reused in prior research; no fresh blind validation.'],
                oos_past_only_replay=dict(pooled=score(asof),by_pt_date={d:score([r for r in asof if r['date']==d]) for d in sorted({r['date'] for r in asof})}),
                current_live_retrospective_diagnostic=dict(pooled=score(literal),by_pt_date={d:score([r for r in literal if r['date']==d]) for d in sorted({r['date'] for r in literal})}),
                saved_pregame_pick_log=dict(pooled=score(saved),by_pt_date={d:score([r for r in saved if r['date']==d]) for d in sorted({r['date'] for r in saved})}),
                ledger_exact_pick_log_matches=dict(pooled=score(ledger_matched),by_pt_date={d:score([r for r in ledger_matched if r['date']==d]) for d in sorted({r['date'] for r in ledger_matched})}),
                softer_only=score([r for r in asof if r['floor']<=math.floor(r['book_anchor']['line'])]),
                soft_ask_cohort=score([r for r in asof if r['model']>=.85 and .8<=r['yes_ask']<=.97]),
                gate_diagnostic=dict(retained=score([r for r in asof if r['book']>=.8]),dropped=score([r for r in asof if r['book']<.8])))
    (OUT/'B1_results.json').write_text(json.dumps(result,indent=2))
    (OUT/'B1_saved_predictions.json').write_text(json.dumps(saved,indent=1))
    (OUT/'B1_predictions.json').write_text(json.dumps(matched,indent=1))
    (OUT/'B1_ledger_audit.json').write_text(json.dumps(ledger_rows,indent=1))
    print(json.dumps(result['coverage'],indent=2),flush=True)
    c.close();s.close()

if __name__=='__main__':main()
