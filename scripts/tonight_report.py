"""Offline report. Run with MB_DB=/tmp/mb_dab.db SCHEDULER=0."""
import os,sys,json,math,re
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
if os.environ.get('MB_DB')!='/tmp/mb_dab.db' or os.environ.get('SCHEDULER')!='0':raise SystemExit('Use isolated /tmp/mb_dab.db with SCHEDULER=0')
import app,app_picks,edge_log,picks
DATE='2026-10-21';B=500.;DAILY=50.
def pct(v):return '—' if v is None else f'{v:.2%}'
def kelly(legs,mode,joint):
    # Optimize the full miss distribution including the absolute $50k cap.
    def growth(stake):return picks.entry_ev(legs,'Dabble',stake,mode,joint=joint,bankroll=B)['log_growth']
    lo,hi=0.,B-.001
    for _ in range(65):
        x=lo+(hi-lo)/3;y=hi-(hi-lo)/3
        if growth(x)<growth(y):lo=x
        else:hi=y
    return (lo+hi)/2 if growth((lo+hi)/2)>0 else 0.
def main():
    app.init();raw=app_picks.candidates(app,DATE)
    # Resolve missing teams from saved provider labels or pre-event history.
    team_labels={}
    import feeds
    with app.db() as c:
        for row in c.execute("select body from direct_feed_cache where url like '%bovada%'"):
            for node in feeds.walk(json.loads(row[0])):
                match=re.search(r' - (.+) \(([A-Z]{2,4})\)$',node.get('description',''))
                if match:team_labels[app.norm_name(match[1])]=match[2]
    for leg in raw:
        if leg.get('player') and not leg.get('team'):
            leg['team']=team_labels.get(app.norm_name(leg['player']))
            rt=app._reg.RT.get(leg['league']) if app._reg else None
            pid=getattr(rt,'byname',{}).get(app.norm_name(leg['player']))
            history=[h for h in getattr(rt,'by',{}).get(pid,[]) if h.get('date','')<DATE]
            if not leg['team'] and history:leg['team']=history[-1].get('team')
    legs=edge_log.enrich(app,[l for l in raw if l['league'] in ('nba','nhl') and l.get('player')],'Dabble')
    with app.db() as c:board={(r['event_id'],r['market'],app.norm_name(r['player']),r['selection'],r['line']) for r in c.execute("select * from quotes where book='Dabble'")}
    pool=[dict(l,book='Dabble',min_edge=0) for l in legs if l.get('playable') and not l.get('started') and not l.get('excluded_reason') and not picks.strong_disagreement(l) and (l['event_id'],l['market'],app.norm_name(l['player']),l['selection'],l['line']) in board and 'auto' in l.get('line_source','')]
    print('candidates',len(legs),'actual-line eligible',len(pool),flush=True)
    comparisons=[]
    for mode,sizes in [('hedge',range(3,17)),('all_in',range(2,13))]:
        for n in sizes:
            chosen,r=app_picks.optimize(pool,n,'Dabble',mode,stake=5,bankroll=B,sims=20000)
            if not r:comparisons.append(dict(n=n,mode=mode,result=None));continue
            joint={k:r[k] for k in ('p_joint','p_independent','miss_count_dist','se','correlation_shrinkage','sims','seed')}
            full=kelly(chosen,mode,joint);quarter=full/4;stake=min(DAILY,quarter)
            qr=picks.entry_ev(chosen,'Dabble',stake,mode,joint=joint,bankroll=B)
            dr=picks.entry_ev(chosen,'Dabble',DAILY,mode,joint=joint,bankroll=B)
            comparisons.append(dict(n=n,mode=mode,legs=chosen,result=qr,daily_result=dr,full_kelly=full,quarter_kelly=quarter,stake=stake,joint=joint))
    valid=[c for c in comparisons if c['result'] and c['result'].get('recommended_eligible') and c['stake']>.01];best=max(valid,key=lambda c:c['result']['log_growth']) if valid else None
    threshold=edge_log.break_even(best['n'],best['mode']) if best else None
    ranked=sorted(pool,key=lambda l:l['rel_edge'],reverse=True)
    edge_log.surface(app,ranked[:30],'tonight_report')
    for comparison in comparisons:
        if comparison.get('result'): edge_log.log_ticket(app,comparison['legs'],comparison['result'],'Dabble',comparison['mode'])
    lines=['# October 21, 2026 · Dabble-line research','',f'Generated {datetime.now(timezone.utc).isoformat()} from /tmp/mb_dab.db; functions called directly, scheduler disabled.',
    'Testing models; probabilities and confidence are estimates, not calibrated profit evidence. Availability uses stored injury records; no fresh injury verification.',
    'Only stored direct Dabble lines qualify; sportsbook probabilities are paired no-vig evidence, with model-based interpolation when lines differ.',
    f'Excluded Out/Doubtful/Injured and strong model disagreements. Eligible legs: {len(pool)}. Bankroll assumption $500; daily ceiling/default $50.',
    'Conditional standard-only estimates (near-even proxy does not prove 1.0x status). Standard payouts use data/dabble_payouts.json; actual betslip, correlations, voids and boosts can change returns. $50,000 cap applied.',
    'Edge is final probability minus Dabble own two-sided no-vig probability; relative edge is final / Dabble implied - 1. Standard proxy: both decimals 1.95–2.05 and implied within 2 pts of 50%. Exact pick multipliers unavailable; non-standard payouts excluded.','',
    '| Player | Team | Market/side | Dabble line | Dabble implied | Book line | Fair prob | Model prob | Final prob | Edge pts / rel % | Confidence | Books | Start PT |',
    '|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|']
    for l in ranked[:30]:
        edge=f"{100*l['abs_edge']:+.2f} / {100*l['rel_edge']:+.2f}%" if l.get('venue_implied') else '—'
        lines.append(f"| {l['player']} | {l.get('team') or 'unknown'} | {l['market'].replace('PROP:player_','')} {l['selection']} | {l['line']:g} | {pct(l.get('venue_implied'))} | {l.get('book_line') if l.get('book_line') is not None else '—'} | {pct(l.get('fair_prob'))} | {pct(l.get('p_model'))} | {pct(l['p'])} | {edge} | {l['confidence']} | {l['n_books']} | {app.pt_time(l['start_utc'])} |")
    if best:
        r=best['result'];d=best['daily_result']
        lines+=['',f"Recommended research entry: {best['n']}-pick {best['mode'].upper()}, highest estimated log growth among heuristic selections for all supported sizes/types.",
        f"Stake: $50 daily default/ceiling; full Kelly ${best['full_kelly']:.2f}, quarter-Kelly ${best['quarter_kelly']:.2f}; recommended min($50, quarter-Kelly) = ${best['stake']:.2f}.",
        f"At recommended stake: P(any return) {pct(r['p_any_return'])}; P(profit) {pct(r['p_profit'])}; net EV/$1 {r['ev']:+.3f}; log growth {r['log_growth']:.6f}.",
        f"At $50 default: P(any return) {pct(d['p_any_return'])}; P(profit) {pct(d['p_profit'])}; net EV/$1 {d['ev']:+.3f}; log growth {d['log_growth']:.6f}.",
        'Joint estimates: correlated Monte Carlo, 20,000 draws, seed 7; sampling error and probability/model uncertainty remain. No exhaustive leg-combination search.','']
        for l in best['legs']:lines.append(f"- {l['player']} ({l.get('team') or 'unknown'}), {l['market'].replace('PROP:player_','')} {l['selection']} {l['line']:g} · {app.pt_time(l['start_utc'])}")
    else:lines+=['','Recommended entry: no qualifying entry; stake $0.']
    lines+=['','| Hedge size | Capped quarter-Kelly stake | P(any return) | P(profit) | Net EV/$1 | Log growth | $50 EV/$1 |', '|---:|---:|---:|---:|---:|---:|---:|']
    for n in (13,16):
        c=next(c for c in comparisons if c['n']==n and c['mode']=='hedge');r=c['result']
        lines.append(f"| {n} | ${c['stake']:.2f} | {pct(r['p_any_return'])} | {pct(r['p_profit'])} | {r['ev']:+.3f} | {r['log_growth']:.6f} | {c['daily_result']['ev']:+.3f} |" if r else f'| {n} | unavailable | — | — | — | — | — |')
    lines+=['','13 vs 16: higher leg count does not ensure higher growth; the $50,000 cap limits 16-Hedge top payout above $5. All dollar figures are research allocations, not placed bets.']
    Path('research/TONIGHT_2026-10-21.md').write_text('\n'.join(lines)+'\n')
    Path('research/tonight_calculations.json').write_text(json.dumps(dict(eligible=len(pool),top5=ranked[:5],best=best,comparisons=comparisons),indent=2))
    print('report lines',len(lines),'best',None if not best else (best['n'],best['mode'],best['stake']),flush=True)
if __name__=='__main__':main()
