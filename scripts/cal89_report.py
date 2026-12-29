"""Read-only confidence audit; run from any directory with python3 scripts/cal89_report.py."""
import json
import math
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from research.cal89.refresh import contracts, timing, timestamp
from scripts.model_reliability import wilson
from engine import parlay_rules


def stats(rows):
    rows = list(rows)
    n = len(rows)
    wins = sum(r['y'] for r in rows)
    return dict(n=n, wins=wins, hit_rate=wins/n if n else None,
                wilson95=wilson(wins, n),
                mean_model=sum(r['p'] for r in rows)/n if n else None)


def joint(row):
    """Requested subset; full admission additionally requires confirmed lineup etc."""
    p, ask = row.get('p'), row.get('ask')
    return (p is not None and .89 <= p <= 1 and ask is not None and 0 < ask <= .90
            and p-ask <= .15+1e-12 and (not row.get('player') or row.get('starter') is True))


def tables(rows):
    return {label: stats(r for r in rows if lo <= r['p'] < hi)
            for lo, hi, label in [(0,.5,'<50'),(.5,.7,'50-70'),(.7,.8,'70-80'),
                                  (.8,.89,'80-89'),(.89,.9,'89-90'),(.9,.95,'90-95'),(.95,1.000001,'95-100'),(.89,1.000001,'>=89')]}


def load(c):
    picks, conflicts = contracts(c)
    out = []
    for r in picks:
        if r['timing'] != 'pregame' or r['y'] is None or r['model_p'] is None: continue
        raw = dict(c.execute('SELECT * FROM pick_log WHERE id=?', (r['source_id'],)).fetchone())
        extra = json.loads(raw.get('entry_snapshot_json') or '{}')
        if not isinstance(extra, dict): extra = {}
        out.append(dict(extra, source='pick_log', source_id=r['source_id'], p=r['model_p'], ask=r['price'],
                        y=r['y'], player=raw['player'], market=r['market'], league=r['league'], event_id=raw['event_id'],
                        date=r['start_utc'][:10], captured_at=r['captured_at'], start_utc=r['start_utc'],
                        starter=extra.get('starter', extra.get('pregame_starter'))))
    import daily_top50
    seen = set()
    for s in sorted(daily_top50.official(c, '*'), key=lambda s:s['created_at']):
        grades = daily_top50.grades(c, s['id'])
        for i, r in enumerate(s['rows']):
            key = tuple(r.get(k) for k in ('league','event_id','player','market','selection','line'))
            if key in seen: continue
            seen.add(key)  # earliest capture, before outcome/probability filters
            cap = r.get('frozen_at') or r.get('shown_at') or s['created_at']
            if timing(cap,r.get('start_utc')) != 'pregame' or grades.get(i) not in ('win','loss'): continue
            if r.get('prob_source','model') != 'model' or r.get('hit_prob') is None: continue
            ask = r.get('yes_ask')
            ask = ask/100 if ask is not None else r.get('venue_price') if r.get('venue') == 'Kalshi' else None
            out.append(dict(r, source='official_list', source_id=f"{s['id']}:{i}", p=r['hit_prob'], ask=ask,
                            y=int(grades[i]=='win'), date=r['start_utc'][:10], captured_at=cap,
                            starter=r.get('starter',r.get('pregame_starter'))))
    return out, conflicts


def backtest(rows):
    """Enumerate 2–4 leg combinations of earliest frozen contracts, separately per source/night.

    Candidate universe is graded-only, so this is conditional coverage, not an executable strategy.
    All legs must have been captured before the earliest start on the ticket.
    """
    nights = defaultdict(list)
    rejected = Counter()
    for r in rows:
        ok, reasons = parlay_rules.admit(r)
        if ok: nights[(r['source'],r['date'])].append(r)
        else: rejected.update(reasons)
    results = []
    for (source,date), legs in sorted(nights.items()):
        for size in (2,3,4):
            count = wins = 0; expected = 0.; ids = []
            for combo in combinations(legs,size):
                if max(timestamp(r['captured_at']) for r in combo) >= min(timestamp(r['start_utc']) for r in combo): continue
                if parlay_rules.combo_reasons(combo): continue
                count += 1; wins += int(all(r['y'] for r in combo)); expected += math.prod(r['p'] for r in combo)
                ids.append([r['source_id'] for r in combo])
            results.append(dict(source=source,date=date,legs=size,n=count,wins=wins,
                                joint_hit=wins/count if count else None, independent_estimate=expected/count if count else None,
                                tickets=ids))
    return dict(n_admitted_legs=sum(map(len,nights.values())),rejection_reasons=dict(rejected),nights=results,
                n_tickets=sum(r['n'] for r in results))


def live_replay():
    """Original logged estimator, exact scan batches, local finals only; no refit."""
    from research.live_snipe.select_combo import to_leg
    from research.model_v2.live_eval import outcome
    finals=json.loads((ROOT/'data/live_snipe/finals_2026-10-21.json').read_text())
    scans=defaultdict(dict)
    for line in (ROOT/'data/live_snipe/scans_2026-10-21.jsonl').read_text().splitlines():
        r=json.loads(line)
        if r.get('ask') is None or r.get('est') is None: continue
        y=outcome(r,finals)
        if y is None: continue
        leg=to_leg(r,'v1')
        if parlay_rules.admit(leg)[0]:
            scans[r['scan_ts']][r['ticker']]=dict(leg,y=y)
    seen=set(); tickets=[]
    for ts, batch in sorted(scans.items()):
        for size in (2,3,4):
            for combo in combinations(batch.values(),size):
                key=tuple(sorted(r['ticker'] for r in combo))
                if key in seen or parlay_rules.combo_reasons(combo): continue
                seen.add(key)
                tickets.append(dict(scan_ts=ts,tickers=key,legs=size,y=int(all(r['y'] for r in combo)),
                                    independent_estimate=math.prod(r['p'] for r in combo)))
    return dict(methodology='Original v1 logged live estimates, exact scan_ts batches only; first admission per ticker-set; current full rules. No final-box starter evidence injected. Separate from pregame replay and v2 evaluation.',
                by_size={str(n):dict(n=len(rs := [r for r in tickets if r['legs']==n]),
                                     wins=sum(r['y'] for r in rs),
                                     joint_hit=sum(r['y'] for r in rs)/len(rs) if rs else None,
                                     independent_estimate=sum(r['independent_estimate'] for r in rs)/len(rs) if rs else None) for n in (2,3,4)},tickets=tickets)


def history_freezes(c):
    """Separate diagnostic of earliest history-bearing capture; never pool with official lists."""
    import daily_top50
    seen = set(); rows = []; coverage = Counter()
    snapshots = c.execute('SELECT * FROM list_snapshots ORDER BY created_at,id').fetchall()
    key_of = lambda r: tuple(r.get(k) if r.get(k) is not None else '' for k in ('league','event_id','player','market','selection','line'))
    # Grades can arrive on another version/list; never borrow that version's model/metadata.
    outcomes = defaultdict(set)
    for snap in snapshots:
        grades = daily_top50.grades(c, snap['id'])
        for i, r in enumerate(json.loads(snap['rows_json'])):
            if grades.get(i) is not None: outcomes[key_of(r)].add(grades[i])
    # Pick-log grades are another available exact-contract outcome source.
    if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='pick_log'").fetchone():
        for pick in c.execute('SELECT league,event_id,player,market,selection,line,result FROM pick_log WHERE result IS NOT NULL'):
            outcomes[key_of(dict(pick))].add(pick['result'])
    for snap in snapshots:
        for i, r in enumerate(json.loads(snap['rows_json'])):
            if r.get('history_n') is None: continue
            coverage['history_bearing_rows'] += 1
            if r.get('hit_prob') is None or r['hit_prob'] < .89: continue
            coverage['history_bearing_ge89_rows'] += 1
            cap = r.get('frozen_at') or r.get('shown_at') or snap['created_at']
            if timing(cap,r.get('start_utc')) != 'pregame': continue
            key = key_of(r)
            if key in seen: continue
            seen.add(key)
            coverage['unique_pregame_ge89_history_contracts'] += 1
            grade_set = outcomes[key]
            if len(grade_set) > 1:
                coverage['conflicting_grade_contracts'] += 1
                continue
            if grade_set not in ({'win'}, {'loss'}):
                coverage['ungraded_or_nonbinary_contracts'] += 1
                continue
            if r.get('prob_source','model') != 'model': continue
            rows.append(dict(p=r['hit_prob'],y=int(grade_set=={'win'}),history_n=r['history_n']))
    coverage['joined_binary_contracts'] = len(rows)
    return dict(coverage=dict(coverage), strata={label:stats(r for r in rows if lo<=r['history_n']<hi)
        for lo,hi,label in [(0,10,'0-9'),(10,30,'10-29'),(30,float('inf'),'30+')]},
        methodology='All freeze versions, earliest history-bearing >=89 pregame capture per contract; exact-contract grades joined across all versions, conflicting/nonbinary grades excluded. Diagnostic selection differs from official lists; not an OOS shrink comparison.')


def main():
    with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True) as c:
        c.row_factory=sqlite3.Row; c.execute('BEGIN'); rows, conflicts=load(c); freeze_history=history_freezes(c)
    cohorts={s:[r for r in rows if r['source']==s] for s in ('pick_log','official_list')}
    report=dict(generated_at=datetime.now(timezone.utc).isoformat(),status='NOT-READY',conflicting_pick_contracts=conflicts,
                methodology='Offline retrospective audit. Earliest exact contract before filtering; source cohorts overlap and are never pooled. Binary grades only; void/push/ungraded excluded. No independently locked forward test or held-out date split is asserted. Wilson intervals assume independent trials; correlated legs and overlapping tickets violate that assumption.',
                cohorts={s:dict(buckets=tables(rs),joint=stats(filter(joint,rs)),
                               full_admission=stats(r for r in rs if parlay_rules.admit(r)[0]),
                               dates=sorted({r['date'] for r in rs}),
                               missing_starter_ge89=sum(r['p']>=.89 and bool(r.get('player')) and r.get('starter') is None for r in rs)) for s,rs in cohorts.items()},
                parlay=backtest(rows))
    high=[r for r in rows if r['source']=='official_list' and r['p']>=.89]
    report['history']={label:stats(r for r in high if r.get('history_n') is not None and lo<=r['history_n']<hi)
                       for lo,hi,label in [(0,10,'0-9'),(10,30,'10-29'),(30,float('inf'),'30+')]}
    report['live_parlay_replay']=live_replay()
    report['history_freezes']=freeze_history
    report['history'].update(status='NOT-YET', missing=sum(r.get('history_n') is None for r in high),
                             reason='Descriptive strata only; no frozen shrink counterfactual or independent forward validation. Do not change weights.')
    diag=json.loads((ROOT/'research/model_v2/extra_diag_2026-10-21.json').read_text())
    report['live']=dict(first_crossing=diag['cal_ge_089_first_crossing'],v2=diag['prop_v2_ge_089_ask_le_090'],
                        source='research/model_v2/extra_diag_2026-10-21.json; data/live_snipe scans/finals; research/live_snipe/grade_2026-10-21.txt',
                        risk='One night, four prop games / three game-line games; repeated scan rows are not independent trials. v2 threshold result is retrospective after fitting; blowout/margin fallback is heuristic and in-sample. Post-start pick_log Model% is not a live estimator grade.')
    dest=ROOT/'research/cal89'; (dest/'w4_confidence_2026-10-28.json').write_text(json.dumps(report,indent=2)+'\n')
    lines=['# W4 confidence audit — NOT-READY','',report['methodology'],'', '| Source | Cohort | Wins/n | Hit | Wilson 95% | Mean Model |','|---|---|---:|---:|---|---:|']
    def add(source,label,b):
        pc=lambda x:'—' if x is None else f'{x:.1%}'
        ci=b['wilson95'];lines.append(f"| {source} | {label} | {b['wins']}/{b['n']} | {pc(b['hit_rate'])} | {pc(ci[0])+'–'+pc(ci[1]) if ci else '—'} | {pc(b['mean_model'])} |")
    for s,b in report['cohorts'].items():
        for label,x in b['buckets'].items():add(s,label,x)
        add(s,'requested joint filter',b['joint']);add(s,'full parlay_rules admission',b['full_admission'])
        lines.extend(['',f"{s}: dates {b['dates']}; ≥89 props missing starter evidence: {b['missing_starter_ge89']}.",''])
    lines+=['','## Paper combo replay','', 'Graded universe only; earliest captures must all precede the first start. Full current combo_reasons applied without threshold changes. This omits unknown outcomes and cannot estimate prospective strategy performance. UTC start dates define nights. Overlapping tickets are dependent; no ticket CI is claimed.', '',f"Admitted legs: {report['parlay']['n_admitted_legs']}; 2–4 leg tickets: {report['parlay']['n_tickets']}.",'', '| Source | Night | Legs | Wins/n | Joint hit | Independent estimate |','|---|---|---:|---:|---:|---:|']
    for r in report['parlay']['nights']:
        lines.append(f"| {r['source']} | {r['date']} | {r['legs']} | {r['wins']}/{r['n']} | {r['joint_hit']} | {r['independent_estimate']} |")
    lines+=['','Rejection counts (a row may have several): '+str(report['parlay']['rejection_reasons']),'','Live scan replay (original logged estimator; separate cohort):',json.dumps(report['live_parlay_replay'],indent=2),'','## history_n / shrink: NOT-YET','']
    for label,b in report['history'].items():
        if isinstance(b,dict):lines.append(f"- {label}: {b}")
    lines += [f"Missing history_n in ≥89 official lists: {report['history']['missing']}.",report['history']['reason'],'',json.dumps(report['history_freezes'],indent=2),'','## Live comparison','',report['live']['risk'],'','First crossing estimates (original artifact rounded rates and CIs, not inferred integer wins):','',json.dumps(report['live']['first_crossing'],indent=2),'','v2 ≥89 with ask ≤90: '+json.dumps(report['live']['v2']),'','**NOT-READY for confident live picks.** Original live ≥89 props hit 77.3% (n=75, CI 66.7–85.3%); game lines 82.1% (n=95, CI 73.2–88.5%). v2 priced subset hit 70% (n=10). These are different cohorts from the pregame table, not a controlled comparison. One-night correlation, missing lineup/history evidence and absent independent forward calibration prevent a confidence claim. No promotion or production changes made.']
    (dest/'W4_CONFIDENCE_2026-10-28.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k in ('status','cohorts','history')},indent=2))

if __name__=='__main__':main()
