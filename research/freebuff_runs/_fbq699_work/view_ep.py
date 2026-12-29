import json, sys
target=sys.argv[1]
themes=sys.argv[2].split(',') if len(sys.argv)>2 else None
rows=[json.loads(l) for l in open('research/freebuff_runs/_fbq699_work/quant_passages.jsonl')]
sel=[r for r in rows if r['episode_id']==target and (not themes or r['theme'] in themes)]
# dedup by word_idx keeping first theme
seen=set(); out=[]
for r in sel:
    if r['word_idx'] in seen: continue
    seen.add(r['word_idx']); out.append(r)
print(f"EP {target} {out[0]['show'] if out else ''} | {out[0]['title'] if out else ''}")
for r in sorted(out,key=lambda x:x['word_idx']):
    print(f"\n--[{r['theme']} @{r['word_idx']}]--\n{r['passage'][:1000]}")
