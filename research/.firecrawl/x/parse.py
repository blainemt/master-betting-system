import json,sys
def load(f):
    for line in open(f):
        line=line.strip()
        if line.startswith('{'):
            try: return json.loads(line)
            except: pass
    return {}
for f in sys.argv[1:]:
    d=load(f)
    users={u['id']:u for u in d.get('includes',{}).get('users',[])}
    print('=====',f.split('/')[-1], len(d.get('data',[])))
    for p in d.get('data',[]):
        u=users.get(p['author_id'],{})
        print('@'+u.get('username','?'), u.get('public_metrics',{}).get('followers_count'), p['created_at'][:10], 'L',p['public_metrics'].get('like_count'),'|', p['text'][:240].replace('\n',' '))
