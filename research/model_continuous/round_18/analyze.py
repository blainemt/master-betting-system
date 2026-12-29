#!/usr/bin/env python3
"""Frozen exposed-data diagnostic; reads local files only, does not fetch or write sources."""
import collections, glob, hashlib, json, math, random, re, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).parent

def read(path):
    return json.loads(path.read_text())

def number(*values):
    for v in values:
        try:
            x=float(v)
            if 1 < x <= 100: x/=100
            if 0 < x < 1 and math.isfinite(x): return x
        except (ValueError,TypeError): pass
    return None

def leglist(path):
    try: obj=read(path)
    except (ValueError,OSError): return []
    rows=obj if isinstance(obj,list) else obj.get('legs',[]) if isinstance(obj,dict) else []
    return [x for x in rows if isinstance(x,dict)] if isinstance(rows,list) else []

def ticker(x): return x.get('ticker') or x.get('kalshi_ticker') or x.get('market_ticker') or ''
def side(x): return str(x.get('side') or 'yes').lower()
def pp(x): return number(x.get('p'),x.get('model_p'),x.get('hit_prob'),x.get('calibrated'),x.get('model'))
def ask(x): return number(x.get('price'),x.get('ask_now'),x.get('market_ask'),x.get('ask'),x.get('yes_ask'))
def game(t):
    m=re.match(r'^KXNHLPTS-(26NOV\d\d[A-Z]+)-',t)
    return m.group(1) if m else None

def stats(rows):
    if not rows:return None
    def loss(r):
        p,a,y=r['p'],r['ask'],r['hit']
        return ((p-y)**2-(a-y)**2, -y*math.log(p)-(1-y)*math.log1p(-p)+y*math.log(a)+(1-y)*math.log1p(-a))
    nights=sorted({r['date'] for r in rows}); blocks=[[loss(r) for r in rows if r['date']==d] for d in nights]
    vals=[v for b in blocks for v in b]; n=len(rows)
    result={'n':n,'games':len({game(r['ticker']) for r in rows if game(r['ticker'])}), 'unknown_game':sum(game(r['ticker']) is None for r in rows),'nights':len(nights),'night_counts':dict(sorted(collections.Counter(r['date'] for r in rows).items())), 'mean_p':sum(r['p'] for r in rows)/n, 'mean_ask':sum(r['ask'] for r in rows)/n,'hit_rate':sum(r['hit'] for r in rows)/n, 'wins':sum(r['hit'] for r in rows),'brier_delta':sum(v[0] for v in vals)/n,'logloss_delta':sum(v[1] for v in vals)/n}
    if len(nights)>1:
        rng=random.Random(18); bs=[]; ls=[]
        for _ in range(10000):
            draw=[blocks[rng.randrange(len(blocks))] for _ in blocks]; length=sum(len(b) for b in draw)
            bs.append(sum(x[0] for b in draw for x in b)/length); ls.append(sum(x[1] for b in draw for x in b)/length)
        bs.sort();ls.sort();result['brier_ci']=[bs[249],bs[9749]];result['logloss_ci']=[ls[249],ls[9749]]
    return result

source=ROOT/'research/strategy_lab/real_legs_graded.json'
raw=read(source); refreshed='--refresh' in sys.argv
refresh_path=OUT/'settlement_refresh.json'
if refreshed:
    records=read(refresh_path)['records']
    for r in raw:
        if r.get('hit') is None or r.get('hit') not in (0,1):
            m=records.get(r.get('ticker'),{}).get('body',{}).get('market',{})
            result=m.get('result')
            if result in ('yes','no'):
                r['hit']=int(result == str(r.get('side') or '').lower());r['result_raw']=result;r['refresh_settlement']=True
allrows=[]; seen={}; duplicates=[]; exclusion=collections.Counter()
for r in raw:
    if not ('2026-11-20'<=str(r.get('date') or '')<='2026-11-29' and str(r.get('ticker') or '').startswith('KXNHLPTS-') and str(r.get('side') or '').lower()=='no'): continue
    if r.get('hit') not in (0,1) or r.get('hit') is None: exclusion['unsettled_or_nonbinary']+=1;continue
    if number(r.get('p')) is None or number(r.get('ask')) is None:exclusion['missing_or_invalid_p_or_ask']+=1;continue
    k=(r['date'],r['ticker'],'no')
    if k in seen: duplicates.append({'key':k,'first':seen[k],'duplicate':r});continue
    r=dict(r);r['p']=number(r['p']);r['ask']=number(r['ask']);r['hit']=int(r['hit']);seen[k]=r;allrows.append(r)

files=sorted(Path(p) for p in glob.glob(str(ROOT/'data/real_bets/*.json')))
orig=collections.defaultdict(list)
for f in files:
    for leg in leglist(f):
        t=ticker(leg)
        if t.startswith('KXNHLPTS-') and side(leg)=='no': orig[(t,'no')].append((f,leg))
combos=[]
combo_path=ROOT/'data/real_kalshi_combos.jsonl'
for line in combo_path.read_text().splitlines():
    c=json.loads(line)
    if c.get('venue')=='Kalshi' and c.get('order_id') and c.get('placed_at') and c.get('legs_file') and c.get('tag')=='real:kalshi_combo': combos.append(c)
placed=collections.defaultdict(list); used=set([source,combo_path]); missing=[]
if refreshed: used.add(refresh_path)
for c in combos:
    f=ROOT/c['legs_file']
    if not f.is_file(): missing.append(c['legs_file']);continue
    used.add(f)
    for leg in leglist(f):
        t=ticker(leg)
        if t.startswith('KXNHLPTS-') and side(leg)=='no': placed[(t,'no')].append((c,f,leg))
for r in allrows:
    k=(r['ticker'],'no'); methods=set(); matched=[]
    for f,l in orig[k]:
        if pp(l) is not None and ask(l) is not None and abs(pp(l)-r['p'])<1e-10 and abs(ask(l)-r['ask'])<1e-10:
            matched.append(str(f.relative_to(ROOT)));used.add(f)
            if l.get('p_method'): methods.add(str(l['p_method']))
    r['method']=next(iter(methods)) if len(methods)==1 else 'ambiguous' if methods else 'unknown'
    r['matched_files']=matched;r['ticket_associated']=bool(placed[k]);r['ticket_ids']=sorted({c['id'] for c,_,_ in placed[k] if c.get('id')}); r['line']=r['ticker'].rsplit('-',1)[-1] if r['ticker'].rsplit('-',1)[-1].isdigit() else 'unknown'
    r['line_group']=r['line'] if r['line'] in ('2','3','unknown') else 'other'

requested={'Eichel':'VGKJEICHEL9-3','Marner':'VGKMMARNER93-2','Raddysh':'TORDRADDYSH43-2','Lapierre':'PITHLAPIERRE22-2','Cooley':'UTALCOOLEY92-2','Nelson':'COLBNELSON11-3','Lehkonen':'COLALEHKONEN62-2'}
killers={}
for name,suffix in requested.items():
    candidates=[r for r in allrows if r['ticker'].startswith('KXNHLPTS-26NOV28') and r['ticker'].endswith(suffix)]
    tick=next((r['ticker'] for r in candidates),None)
    if not tick:
        matches=[t for (t,s) in orig if t.startswith('KXNHLPTS-26NOV28') and t.endswith(suffix)];tick=matches[0] if matches else None
    occurrences=[];have=set()
    if tick:
        for c,f,l in placed[(tick,'no')]:
            market=c.get('market_ticker') or c.get('ticker') or c['id']; key=(market,str(f))
            if key in have:continue
            have.add(key);used.add(f)
            occurrences.append({'ticket':c['id'],'file':str(f.relative_to(ROOT)),'p':pp(l),'ask':ask(l),'method':l.get('p_method'),'graded_hit':candidates[0]['hit'] if candidates else None,'market_ticker':market})
    killers[name]={'ticker':tick,'graded':candidates,'ticket_occurrences':occurrences}

byline={k:stats([r for r in allrows if r['line_group']==k]) for k in ['2','3','other','unknown']}
bymethod={k:stats([r for r in allrows if r['method']==k]) for k in sorted({r['method'] for r in allrows})}
res={'definitions':'All rows are exposed recorded leg observations. Ticket-associated means at least one exact ticker/NO in a combo file explicitly linked to a recorded placed order; the selected row p/ask can be from another file.', 'all':stats(allrows),'ticket':stats([r for r in allrows if r['ticket_associated']]), 'by_line':byline,'by_method':bymethod,'exclusions':dict(exclusion),'duplicates':duplicates,'live_flags':dict(collections.Counter(str(r.get('live')) for r in allrows)), 'source_files':dict(collections.Counter(r['file'] for r in allrows)), 'matched_p_ask':sum(bool(r['matched_files']) for r in allrows),'ticket_associated_occurrence_sum':sum(len(r['ticket_ids']) for r in allrows),'missing_ticket_files':sorted(set(missing)),'killers':killers,'rows':allrows,'input_hashes':{str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(used)}}
(OUT/('results_refreshed.json' if refreshed else 'results.json')).write_text(json.dumps(res,indent=2,sort_keys=True)+'\n')
print(json.dumps({k:res[k] for k in ['all','ticket','by_line','by_method','exclusions','live_flags','matched_p_ask','ticket_associated_occurrence_sum','missing_ticket_files']},indent=2))
for name,k in killers.items(): print(name,k['ticker'],[(o['ticket'],o['p'],o['ask'],o['method'],o['graded_hit']) for o in k['ticket_occurrences']])
