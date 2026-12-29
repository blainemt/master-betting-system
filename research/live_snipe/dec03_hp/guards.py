"""Dec 2 placement guards (offline-testable; network fetchers are injected). Added after CCa (Green Out after snapshot, Booker AST YES 0.96)
and LLa (MINPCT lowered without MINQ, first low quote auto-accepted).
 1 injury_guard / fetch_injuries / assert_pull_fresh : new Out/Doubtful/Questionable vs snapshot drops the leg (player or same-team); stale/failed pull refuses accept.
 2 price_ok : YES ask>=0.95 in ANY sport and YES ask<0.25 are hard-rejected; only bypass is FORCE_HIGH_YES=1 (logged to force_high_yes.log), for when a ticket can't otherwise be built.
 3 quote_policy / quote_ok / ready_to_accept : MINPCT can never lower the floor alone; lowering it needs an explicit MINQ, a >=30 s shop window and >=2 distinct quotes.
 4 leg_set_hash / dup_check : exact duplicate leg set is refused; overlap with filled tickets is reported."""
import os,re,json,glob,time,hashlib
from datetime import datetime
BENIGN={None,'','not listed','Available','Active','Probable','Healthy'}
MAX_PULL_AGE_S=120; PCT_DEFAULT=0.40; MIN_SHOP_S=30; MIN_QUOTES=2
HERE=os.path.dirname(os.path.abspath(__file__))
class GuardError(Exception): pass
class InjuryPullError(GuardError): pass
class DuplicateLegSet(GuardError): pass
def norm(n): return re.sub(r'[^a-z ]','',str(n).lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' iv','').replace(' ii','')).strip()
def is_flag(s): return s not in BENIGN
def _g(l,*ks):
    for k in ks:
        if l.get(k) is not None: return l[k]
    return None
# ---------- 1 injury ----------
def new_flags(base,fresh):
    """names flagged now (anything but benign) whose status is new or changed vs base snapshot"""
    return {n:s for n,s in fresh.items() if is_flag(s) and base.get(n)!=s}
def injury_guard(legs,base,fresh,team_of):
    """returns (kept, dropped[(player, reason)]). NBA/NHL legs only; other sports pass. Drops a leg if its player has a new flag or any same-team player has a new flag."""
    nf=new_flags(base,fresh); teams={}
    for n,s in nf.items():
        t=team_of.get(n)
        if t: teams.setdefault(t,[]).append((n,s))
    kept=[];dropped=[]
    for l in legs:
        sp=l.get('sport')
        if sp not in('nba','nhl'): kept.append(l); continue
        p=norm(_g(l,'leg','player') or ''); tm=f"{sp}:{l.get('team')}"
        if p in nf: dropped.append((p,f'player new {nf[p]}')); continue
        if tm in teams: dropped.append((p,f'teammate new {teams[tm][0][1]}: {teams[tm][0][0]}')); continue
        kept.append(l)
    return kept,dropped
def fetch_injuries(http_json,now=time.time,pdf_status=None):
    """official NBA PDF (pdf_status callable -> dict, optional) + ESPN NBA/NHL injuries -> {'status':{name:status},'fetched_at':epoch}. Any failure raises InjuryPullError."""
    st={}
    try:
        for u in ('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries','https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries'):
            j=http_json(u)
            for t in j.get('injuries',[]):
                for x in t.get('injuries',[]): st[norm(x['athlete']['displayName'])]=x.get('status')
        if pdf_status:
            for n,s in pdf_status().items():
                if is_flag(s) or n not in st: st[n]=s
    except Exception as e: raise InjuryPullError(f'injury pull failed: {e}')
    return dict(status=st,fetched_at=now())
def assert_pull_fresh(pull,now=None,max_age=MAX_PULL_AGE_S):
    now=time.time() if now is None else now
    if not pull or not pull.get('status'): raise InjuryPullError('no injury pull')
    if now-pull['fetched_at']>max_age: raise InjuryPullError(f"injury pull older than {max_age}s at accept ({now-pull['fetched_at']:.0f}s)")
    return True
def snapshot_status(snap_json):
    return {norm(x['athlete']['displayName']):x.get('status') for t in snap_json.get('injuries',[]) for x in t.get('injuries',[])}
# ---------- 2 price ----------
def price_ok(leg,log_dir=HERE):
    """(ok, reason). ask is the worst (highest) of known asks; side defaults yes."""
    side=leg.get('side','yes')
    if side!='yes': return True,''
    ask=max([float(a) for a in (leg.get('ask'),leg.get('live_ask'),leg.get('ask_at_place')) if a is not None] or [0.0])
    why=None
    if ask>=0.95: why=f'YES ask {ask:.2f}>=0.95 (all sports)'
    elif ask<0.25: why=f'YES ask {ask:.2f}<0.25'
    if not why: return True,''
    if os.environ.get('FORCE_HIGH_YES')=='1':
        open(os.path.join(log_dir,'force_high_yes.log'),'a').write(json.dumps(dict(ts=datetime.now().isoformat(timespec='seconds'),ticker=leg.get('ticker'),why=why))+'\n')
        return True,'FORCED:'+why
    return False,why
# ---------- 3 quote floor ----------
def quote_policy(env=None,wait_s=0):
    env=os.environ if env is None else env
    minpct=float(env.get('MINPCT',PCT_DEFAULT)); minq_raw=env.get('MINQ'); minq=float(minq_raw) if minq_raw not in(None,'') else None
    lowered=minpct<PCT_DEFAULT-1e-9
    pol=dict(minpct=minpct,minq=minq or 0.0,lowered=lowered,shop_wait=max(MIN_SHOP_S,int(env.get('MINSHOP',MIN_SHOP_S))) if lowered else 0,min_quotes=MIN_QUOTES if lowered else 1)
    if lowered:
        if not minq or minq<1.0: raise GuardError('MINPCT lowered below 0.40 but MINQ (absolute multiple floor >=1) not explicitly set')
        if wait_s<pol['shop_wait']: raise GuardError(f"MINPCT lowered: --wait must be >= {pol['shop_wait']}s to shop quotes (got {wait_s})")
    return pol
def quote_ok(mult,posted,pol):
    """list of reasons it fails (empty = ok). MINQ floor applies in every mode when set; pct floor never below minpct."""
    why=[]
    if mult/posted<pol['minpct']: why.append('pct<%.2f'%pol['minpct'])
    if pol['minq'] and mult<pol['minq']: why.append('quote mult<MINQ')
    return why
def ready_to_accept(elapsed,seen_ids,ok_n,pol):
    if ok_n<=0: return False
    if not pol['lowered']: return True
    return elapsed>=pol['shop_wait'] and len(set(seen_ids))>=pol['min_quotes']
# ---------- 4 duplicate leg set ----------
def leg_set_hash(legs): return hashlib.sha1('|'.join(sorted(f"{_g(l,'ticker','t')}:{l.get('side','yes')}" for l in legs)).encode()).hexdigest()[:16]
def dup_check(legs,placed_dir=HERE,exclude_tag=None):
    """raises DuplicateLegSet on an identical leg set in any placed_*.json; returns max overlap count with filled tickets."""
    h=leg_set_hash(legs); mine={_g(l,'ticker','t') for l in legs}; mx=0
    for f in glob.glob(os.path.join(placed_dir,'placed_*.json')):
        if exclude_tag and os.path.basename(f)==f'placed_{exclude_tag}.json': continue
        try: pl=json.load(open(f))['legs']
        except Exception: continue
        if leg_set_hash(pl)==h: raise DuplicateLegSet(f'identical leg set already placed: {os.path.basename(f)}')
        mx=max(mx,len(mine&{_g(l,'ticker','t') for l in pl}))
    return mx
# ---------- one call used by builders before an RFQ ----------
def pre_rfq(legs,base,fresh,team_of,placed_dir=HERE):
    """price filter -> injury guard (fresh pull vs pool snapshot) -> duplicate leg set. returns kept, report dict"""
    rep=dict(price_dropped=[],inj_dropped=[],overlap=0)
    ok=[]
    for l in legs:
        g,why=price_ok(l)
        (ok.append(l) if g else rep['price_dropped'].append((_g(l,'ticker','t'),why)))
    kept,rep['inj_dropped']=injury_guard(ok,base,fresh['status'],team_of)
    rep['overlap']=dup_check(kept,placed_dir)
    return kept,rep
# ---------- default wiring for the builders (network only when dry=False) ----------
def _http_json(u):
    import urllib.request
    return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))
def team_of_default():
    t={}
    for fp in glob.glob('/workspace/master-betting/data/predictions/nba_2026-12-03.json')+glob.glob('/workspace/master-betting/data/predictions/nhl_2026-12-03.json'):
        try:
            for v in json.load(open(fp))['players'].values(): t[norm(v['display'])]=('nba:' if '/nba_' in fp else 'nhl:')+str(v['team'])   # Dec 3: league-prefixed (CHI/WSH collide across NBA/NHL)
        except Exception: pass
    return t
def pool_base_default(pool_path=os.path.join(HERE,'pool.json')):
    bp=os.path.join(HERE,'inj_base_pull.json')   # Dec 3: base = full ESPN NBA+NHL pull saved at pool build (NBA-only snapshot made every NHL injury look 'new')
    if os.path.exists(bp): return json.load(open(bp))['status']
    snap=json.load(open(pool_path))['snap']
    return snapshot_status(json.load(open('/workspace/master-betting/data/raw/nba_v2/injuries/'+snap)))
def run_pre_rfq(sel,dry,placed_dir=HERE):
    """builders call this on the chosen legs. dry=True skips the live injury pull (price + duplicate guards still run). returns kept, report, pull(or None)"""
    base=pool_base_default(); pull=None
    if dry: fresh=dict(status=dict(base),fetched_at=time.time())
    else:
        pull=fetch_injuries(_http_json); assert_pull_fresh(pull); fresh=pull
    kept,rep=pre_rfq(sel,base,fresh,team_of_default(),placed_dir)
    return kept,rep,pull
