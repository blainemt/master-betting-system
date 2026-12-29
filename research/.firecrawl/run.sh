#!/bin/bash
# usage: run.sh slug limit "query"
export PATH=$(npm prefix -g)/bin:$PATH
cd /workspace/master-betting/research/.firecrawl
slug=$1; lim=$2; q=$3
firecrawl search "$q" --scrape --limit $lim --json -o "search-$slug.json" >/dev/null 2>"err-$slug.txt"
echo "$slug $(date +%T) $q" >> searches.log
python3 - "$slug" <<'PY'
import json,sys
s=sys.argv[1]
try: d=json.load(open(f'search-{s}.json'))
except Exception as e: print(s,'ERR',open(f'err-{s}.txt').read()[:300]); sys.exit()
for i,r in enumerate(d.get('data',{}).get('web',[])):
    md=r.get('markdown') or ''
    open(f'{s}-{i}.md','w').write(f"URL: {r.get('url')}\nTITLE: {r.get('title')}\n\n"+md)
    print(s,i,len(md),r.get('url'))
PY
