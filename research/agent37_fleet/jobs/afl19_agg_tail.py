
stage=json.load(open(I/'stage_audit.json'))
for c in stage['checks'].values():
 bad+=int(c.get('rows_ge_2026_12_27',0))
 if c.get('max'):dates.append(c['max'])
overlap=0
for s in R:
 for k in ['folds','gate_folds','model_folds']:
  overlap+=sum(int(x.get('game_overlap',0)) for x in R[s]['details'].get(k,[]))
verification=dict(shards_verified=len(V),max_game_date=max(dates),rows_ge_2026_12_27=bad,final_holdout_rows=bad,
 game_overlap=overlap,protected_databases_staged=0,odds_api_credits_used=0,preregistration_sha256=prehash)
assert verification['max_game_date']<='2026-12-26' and bad==0 and overlap==0
by={r['description']:r for r in rows}
promoted=[r for r in rows if r['promoted']]
aut={n:R[s]['details']['autopsy'] for s,n in [(16,'all574'),(17,'confirmed_pregame404'),(18,'dec26')]}
aut.update(R[19]['details']['autopsies'])
assert aut['all574']['tickets']==574 and aut['confirmed_pregame404']['tickets']==404 and aut['dec26']['tickets']==40
md=['# AFL-19 — Kalshi player-role bust models and ticket autopsy','','Research/paper only. No live models, trading scripts, or bets were changed.','']
def table(head,data):
 md.append('| '+' | '.join(head)+' |');md.append('|'+'|'.join(['---']*len(head))+'|')
 for row in data:md.append('| '+' | '.join(cl(x) for x in row)+' |')
 md.append('')
def money(x):
 if not finite(x):return '—'
 return ('-$' if float(x)<0 else '$')+format(abs(float(x)),',.2f')
def tt(r):return num(r.get('t_game'))+' / '+num(r.get('t_date'))
md += [f"- Main batch: {telemetry['main_batch_id']}; 36/36 logical shards succeeded.",
 f"- Total Agent37 cost including inspection and staging: {telemetry['total_cost_usd']:.6f} USD; remaining balance {telemetry['balance_usd']:.6f} USD.",
 f"- Cleanup errors: {json.dumps(telemetry['cleanup_errors'])}; remaining AFL-19 sandboxes: {len(telemetry['afl19_sandboxes_remaining'])}.",
 f"- Maximum game date: {verification['max_game_date']}; rows on or after 2026-12-27: {bad}.",
 f"- Tests: {len(rows)} ({len(P)} primary, {len(rows)-len(P)} exploratory). Promoted: {len(promoted)}.",
 f"- Board forward period starts {R[0]['details'].get('forward_cut')}. These historical dates were examined in earlier batches and are not an untouched prospective holdout.",'',
 '## Primary hypotheses','']
table(['ID','Hypothesis','N','Games','Dates','Effect','t game / date','Primary BH q','Primary Bonferroni','Full BH q','Full Bonferroni','Promoted'],
 [[r['primary_id'],r['description'],r['n'],r['games'],r['dates'],num(r.get('effect'),4),tt(r),
 pv(r['bh_q_primary']),pv(r['bonferroni_p_primary']),pv(r['bh_q_full']),pv(r['bonferroni_p_full']),'yes' if r['promoted'] else 'no'] for r in P])
md+=['## Track 1 — Player-role and floor features','','Forward CORE5 player props with ask >= $0.80. Returns include the Kalshi taker fee.','']
table(['Flag','Legs','Games','Bust rate','Mean ask','Excess bust','Net ROI','t game / date'],
 [[r['description'].split('|')[-1],r['n'],r['games'],'—' if not finite(r.get('bust_rate')) else f"{100*r['bust_rate']:.1f}%",
 '—' if not finite(r.get('mean_ask')) else f"{r['mean_ask']:.3f}",num(r.get('excess_bust_pp'))+' pp',pct(r.get('roi')),tt(r)] for r in rows if r['shard']==0])
md+=['### Walk-forward models','']
table(['Model / subset','Legs','Brier model','Brier raw ask','Brier skill','t game / date'],
 [[r['description'],r['n'],f"{r['brier_model']:.5f}" if r['n'] else '—',f"{r['brier_raw']:.5f}" if r['n'] else '—',pct(r.get('brier_skill')),tt(r)] for r in rows if r['kind']=='brier'])
def gates(rs):
 table(['Test','N','Skipped','Net savings','Gross losses prevented','Baseline ROI','Retained ROI','Excess-bust reduction','t game / date','Ex-top','LODO min'],
 [[(r['primary_id']+' ' if r['primary'] else '')+r['description'],r['n'],r.get('flagged',0),money(r.get('profit')),money(r.get('gross_losses_prevented_usd')),
 pct(r.get('baseline_roi')),pct(r.get('retained_roi')),num(r.get('excess_bust_reduction_pp'))+' pp',tt(r),num(r.get('ex_top'),4),num(r.get('lodo_min'),4)] for r in rs])
md+=['Board savings assume a $1 stake on each leg. Tickets use actual stakes.','']
gates([r for r in rows if r['track']=='T1' and r['kind']=='board_veto'])
md+=['## Track 2 — Mechanistic autopsy','',
 'Factors are observable warning signs, not proof of causation. A flagged leg can still lose through normal variance, and an unflagged leg is not necessarily unavoidable. Unique legs are ticker + side.','']
for name,title in [('all574','All 574 real tickets'),('confirmed_pregame404','404 confirmed-pregame CORE5 tickets'),('dec26','December 26 — 40 tickets')]:
 a=aut[name];u=a['unique'];o=a['occurrences']
 md += [f'### {title}','',
 f"{a['tickets']} tickets; stake {money(a['stake'])}; P&L {money(a['pnl'])}; ROI {pct(a['roi'])}. {u['n']} unique busted high-probability legs across {o['n']} ticket-leg occurrences. Graded high-probability occurrences: {a['high_prob_graded']}; expected busts from recorded asks: {a['expected_high_prob_busts']:.1f}.",'']
 uf={x['factor']:x for x in u['factors']};of={x['factor']:x for x in o['factors']};tw={x['factor']:x for x in a['ticket_waterfall']}
 data=[]
 for j,w in enumerate(u['waterfall']):
  c=w['factor'];uc=uf[c]['count'] if c in uf else u['unflagged'];oc=of[c]['count'] if c in of else o['unflagged'];t=tw.get(c,{})
  data.append([w['label'],uc,f"{100*uc/u['n'] if u['n'] else 0:.1f}%",w['count'],f"{w['pct'] or 0:.1f}%",oc,
   f"{100*oc/o['n'] if o['n'] else 0:.1f}%",t.get('tickets',0),money(t.get('loss_usd',0))])
 table(['Factor','Unique legs (overlap allowed)','Unique %','Exclusive waterfall','Waterfall %','Occurrences','Occurrence %','Tickets in dollar waterfall','Ticket losses'],data)
 md += ['Coverage among busted occurrences: '+json.dumps(a['coverage'])+'.','',
 'Role subflags (unique legs): '+', '.join(f"{k} {v['count']} ({v['pct'] or 0:.1f}%)" for k,v in u['subflags'].items())+'.','',
 'Most common exact Venn combinations (unique legs):','']
 for v in u['venn'][:12]:md.append(f"- {cl(v['combination'])}: {v['count']} ({v['pct']:.1f}%)")
 md.append('')
md+=['### Correlated busts','']
corr=R[22]['details']['correlations'];data=[]
for name,d in corr.items():
 for typ in ['same_player','same_game_different_player','different_game']:
  if typ in d:
   z=d[typ];data.append([name,typ,z['pairs'],f"{100*z['co_bust_rate']:.2f}%",f"{100*z['independent_expected_rate']:.2f}%"])
table(['Cohort','Pair type','Pairs','Co-bust rate','Independent expectation'],data)
md+=['## Track 3 — Pre-placement bust-risk gate','',
 'The enhanced gate is ABCD_2.0 plus up to two role/floor flags selected daily from earlier data. Tickets are skipped in full. December 26 is a single-day diagnostic.','']
gates([r for r in rows if r['track']=='T3'])
table(['Test','Primary BH q','Primary Bonferroni','Full BH q','Full Bonferroni'],
 [[(r['primary_id']+' ' if r['primary'] else '')+r['description'],pv(r['bh_q_primary']),pv(r['bonferroni_p_primary']),pv(r['bh_q_full']),pv(r['bonferroni_p_full'])]
 for r in rows if r['track']=='T3' and (r['primary'] or 'dec26' in r['description'] or r['description'].endswith('ABCD_2.0'))])
counts=collections.Counter(f for x in R[24]['details']['gate_folds'] if x['date']>=R[0]['details']['forward_cut'] for f in x['chosen'])
fence=chr(96)*3
md+=['Selected additional flags across forward dates: '+json.dumps(dict(counts))+'.','',
 '## Data coverage and limitations','',fence+'json',
 json.dumps(dict(history=stage['history'],coverage=stage['coverage'],ticket_spread_sources=stage['ticket_spread_sources']),indent=2),fence,'',
 '- Missed-game returns are inferred from prior team games and do not establish that the absence was an injury.',
 '- NHL starter rate is a proxy based on prior time on ice of at least 14 minutes. NFL workload is offensive snap share.',
 '- Missing bid/ask or player history is treated as unknown, not as evidence that the leg was safe.',
 '- NCAAB is shadow-only and excluded from promotion.',
 '- The board uses the latest valid pregame quote per contract, as in AFL-16; alternative lines from the same game are correlated.','']
t=by['gate|tickets|forward265|enhanced']
if finite(t.get('retained_roi')) and t['retained_roi']<0:
 rec='AFL-20 should freeze the current paper veto and study ticket construction itself: test whether limiting correlated exposure and the number of high-probability legs per ticket improves retained ROI, using only pre-placement information and a small preregistered family. Also improve immutable capture of bid/ask, injury, and lineup snapshots before placement.'
else:
 rec='AFL-20 should run a narrow paper-only replication of the frozen enhanced gate on additional previously unused historical data, without opening December 27 onward or the final holdout.'
md+=['## Recommendation for AFL-20','',rec,'']
(O/'summary.md').write_text('\n'.join(md))
dump(O/'summary.json',dict(version='AFL-19',telemetry=telemetry,verification=verification,
 tests=dict(total=len(rows),primary=len(P),exploratory=len(rows)-len(P),promoted=len(promoted)),primary=P,
 track1=dict(coverage=R[0]['details'].get('coverage'),results=[r for r in rows if r['track']=='T1']),
 track2=dict(autopsies=aut,correlations=corr,hit_vs_bust=R[23]['details']['hit_vs_bust']),
 track3=dict(results=[r for r in rows if r['track']=='T3'],selected_flags=dict(counts),gate_folds=R[24]['details']['gate_folds']),
 staging=stage,recommendation_afl20=rec))
dump(O/'candidates.json',dict(version='AFL-19',promoted=promoted,primary_candidates=P,
 exploratory_positive=[r for r in rows if not r['primary'] and r.get('forward') and not r.get('shadow') and finite(r.get('t_game')) and finite(r.get('t_date')) and r['t_game']>=2 and r['t_date']>=2],
 note='Research/paper only; no live deployment.'))
shutil.copyfile(I/'preregistration.json',O/'preregistration.json')
print(json.dumps(dict(tests=len(rows),promoted=len(promoted),cost=telemetry['total_cost_usd'],balance=telemetry['balance_usd'])))
