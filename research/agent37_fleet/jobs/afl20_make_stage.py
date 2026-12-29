from pathlib import Path
import json
J=Path('/workspace/master-betting/research/agent37_fleet/jobs')
s=(J/'afl16_stage_kalshi.py').read_text().splitlines(True)
prefix=''.join(s[:575])
part=(J/'afl16_stage_kalshi_part.py').read_text().splitlines(True)
p=''.join(part[:148])
p=p.replace('def build_props(meta,em):','def build_props20(meta):')
p=p.replace("P['fair']=P.over/(P.over+P.under)","P['fair']=P.over/(P.over+P.under)\n P['vig']=P.over+P.under-1")
a=p.index("   for book,bz in z.groupby('bookmaker',sort=False):")
b=p.index("   audit['matched_contract_sides']+=1")
p=p[:a]+"""   entry=dict(player=str(hits[0]),line=float(line),books={})
   for book,bz in z.groupby('bookmaker',sort=False):
    vals=bz.fair.to_numpy(float)
    if side=='no':vals=1-vals
    entry['books'][str(book)]=(bz.t.to_numpy(float),vals,bz.vig.to_numpy(float))
   timelines[k]=entry
"""+p[b:]
end=p.index(' del P;gc.collect()')
p=p[:end]+" return dict(timelines),P,dict(audit)\n"
out=prefix+'\nimport gzip\n'+p+'\n'+(J/'afl20_stage_body.py').read_text()
(J/'afl20_stage.py').write_text(out)
D=J/'afl20_stage'
inputs=[J/'afl15_inputs'/n for n in ['canonical_tipoff_utc.parquet','contracts.parquet','crossbook.parquet','events.parquet','kalshi.parquet','player_features.parquet','quote_events.parquet','ticket_legs.parquet','ticket_preplacement.parquet','ticket_times.parquet','tickets.parquet','team_aliases.json']]
inputs += [J/'afl19_inputs'/n for n in ['tickets19.parquet','ticket_legs19.parquet','board19.parquet']]
inputs += [J/'afl17_inputs'/n for n in ['rfq_fills.parquet','rfq_features.parquet']]
inputs += [Path('/workspace/master-betting/research/runpod_gpu/batch12_build/data/sharp_event_odds.parquet'),D/'multipliers20.jsonl.gz',J.parent/'outputs/afl19_kalshi_role_bust_models/shards/035/all_ticket_gate_decisions.csv']
for x in inputs:assert x.is_file(),x
(J/'afl20_stage_manifest.json').write_text(json.dumps({'jobs':[{'name':'afl20_stage','script':str(J/'afl20_stage.py'),'inputs':[str(x) for x in inputs]}]},indent=2))
print('input MB',sum(x.stat().st_size for x in inputs)/1e6)
