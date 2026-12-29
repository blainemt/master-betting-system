import gzip, json, re, sys
CORPUS='research/discovery/podcast_alpha/corpus/episodes.jsonl.gz'
ep=sys.argv[1]; pat=sys.argv[2]; maxhits=int(sys.argv[3]) if len(sys.argv)>3 else 3; half=int(sys.argv[4]) if len(sys.argv)>4 else 90
with gzip.open(CORPUS,'rt') as f:
    for line in f:
        d=json.loads(line)
        if d.get('episode_id')!=ep: continue
        txt=d.get('transcript_text') or ''
        words=txt.split(); low=txt.lower()
        # find sentence windows by word join
        # build char pos per word approx
        occ=[m.start() for m in re.finditer(pat, low, flags=re.I)]
        if len(occ)>maxhits:
            step=len(occ)/maxhits
            occ=[occ[int(i*step)] for i in range(maxhits)]
        print(f"### {ep} | {d['show']} | {d['title'][:80]} | hits={len([m for m in re.finditer(pat, low, flags=re.I)])}")
        for c in occ:
            wi=len(txt[:c].split())
            print(f"-- @{wi} --")
            print(' '.join(words[max(0,wi-half):wi+half]))
        break
