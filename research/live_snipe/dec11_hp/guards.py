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
    try:
        from slate_of import slate_date as _sd; _slate=_sd()
    except Exception: _slate='2026-12-08'
    for lg in ('nba','nhl'):   # Dec 9 2026: slate-dated predictions (SLATE_DATE / --date / today PT); fall back to the Dec 8 file if absent
        fps=glob.glob(f'/workspace/master-betting/data/predictions/{lg}_{_slate}.json') or glob.glob(f'/workspace/master-betting/data/predictions/{lg}_2026-12-08.json')
        for fp in fps:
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

# ---------- 5 correlation firm-avoid (Correlation Analyst v2, research/correlation/correlation_rules.json pairing_rules) ----------
# Dec 9 2026 (Grok Bot decision for the Dec 9 wave). Three firm-avoid pairs; the LOWER-RANKED leg of a conflicting pair is dropped.
#   CA-BP2a  NBA same player: points YES + threes NO
#   CA-BP2b  NBA same player: points YES + rebounds NO
#   CA-BP5   NHL teammates (different players, same team): points YES + points NO
# Kill switch: env CORR_FIRM_AVOID=0. Log: corr_firm_avoid.log (one JSON row per drop) + printed 'CORR-AVOID drop ...' line.
CORR_FIRM_AVOID_RULES = {
    'CA-BP2a': 'NBA same player: points YES + threes NO (Correlation Analyst v2 BP2, firm)',
    'CA-BP2b': 'NBA same player: points YES + rebounds NO (Correlation Analyst v2 BP2, firm)',
    'CA-BP5': 'NHL teammates: points YES + teammate points NO (Correlation Analyst v2 BP5 / README v2, firm)',
}
_NBA_TEAMS = {'ATL','BKN','BOS','CHA','CHI','CLE','DAL','DEN','DET','GS','GSW','HOU','IND','LAC','LAL','MEM','MIA','MIL','MIN','NO','NOP','NY','NYK','OKC','ORL','PHI','PHX','POR','SAC','SA','SAS','TOR','UTAH','UTA','WSH','WAS'}
_NHL_TEAMS = {'ANA','BOS','BUF','CAR','CBJ','CGY','CHI','COL','DAL','DET','EDM','FLA','LA','LAK','MIN','MTL','NJ','NJD','NSH','NYI','NYR','OTT','PHI','PIT','SEA','SJ','SJS','STL','TB','TBL','TOR','UTAH','UTA','VAN','VGK','WPG','WSH','WAS'}
_CORR_LOG = os.path.join(HERE, 'corr_firm_avoid.log')

def corr_firm_avoid_enabled(env=None):
    env = os.environ if env is None else env
    return env.get('CORR_FIRM_AVOID', '1') != '0'

def _corr_info(l):
    """(sport, stat, side, player_id, team, game) for prop legs; stat None if not a player-prop stat we check."""
    t = str(_g(l, 'ticker', 't') or '')
    p = t.split('-')
    ser = str(_g(l, 'market', 'ser') or (p[0] if p else '')).upper()
    sport = str(_g(l, 'sport', 'lg') or '').lower()
    if not sport:
        sport = 'nba' if ser.startswith('KXNBA') else ('nhl' if ser.startswith('KXNHL') else '')
    stat = {'KXNBAPTS': 'points', 'KXNBA3PT': 'threes', 'KXNBAREB': 'rebounds', 'KXNHLPTS': 'points'}.get(ser)
    side = str(l.get('side') or 'yes').lower()
    game = p[1][7:] if len(p) > 1 else str(l.get('game') or '')
    seg = p[2] if len(p) > 3 else ''
    player = seg or None
    team = None
    S = _NBA_TEAMS if sport == 'nba' else (_NHL_TEAMS if sport == 'nhl' else set())
    splits = [(game[:i], game[i:]) for i in range(2, max(2, len(game) - 1)) if game[:i] in S and game[i:] in S]
    if len(splits) == 1 and seg:
        c = [x for x in splits[0] if seg.startswith(x)]
        team = max(c, key=len) if c else None
    return sport, stat, side, player, team, game

def corr_conflict(a, b):
    """rule id if legs a and b form one of the three firm-avoid pairs, else None."""
    sa, sta, sda, pa, ta, ga = _corr_info(a)
    sb, stb, sdb, pb, tb, gb = _corr_info(b)
    if not sta or not stb or sa != sb: return None
    if sa == 'nba':
        if not pa or pa != pb: return None
        pair = {(sta, sda), (stb, sdb)}
        if pair == {('points', 'yes'), ('threes', 'no')}: return 'CA-BP2a'
        if pair == {('points', 'yes'), ('rebounds', 'no')}: return 'CA-BP2b'
        return None
    if sa == 'nhl':
        if sta != 'points' or stb != 'points': return None
        if {sda, sdb} != {'yes', 'no'}: return None
        if not pa or not pb or pa == pb: return None          # teammates = different players
        if not ta or not tb or ta != tb: return None          # same team (unknown team -> no drop)
        if ga != gb: return None
        return 'CA-BP5'
    return None

def corr_conflict_with_selected(cand, selected):
    """(rule, kept_leg) if cand conflicts with any already-selected (higher-ranked) leg, else (None, None)."""
    for x in selected:
        r = corr_conflict(cand, x)
        if r: return r, x
    return None, None

def corr_drop_record(dropped, kept, rule, where, tag=None):
    return dict(ts=datetime.now().isoformat(timespec='seconds'), rule=rule, rule_text=CORR_FIRM_AVOID_RULES.get(rule), where=where, tag=tag,
                dropped_ticker=_g(dropped, 'ticker', 't'), dropped_side=dropped.get('side'),
                kept_ticker=_g(kept, 'ticker', 't'), kept_side=kept.get('side'),
                note='dropped leg is lower-ranked (later in selection order)')

_CORR_LOGGED = set()

def log_corr_drop(rec, log_path=None):
    """Logs each distinct (tag, dropped, kept, rule) once per process (pp3/pp4 call build once per cap)."""
    try:
        k = (rec.get('tag'), rec.get('dropped_ticker'), rec.get('dropped_side'), rec.get('kept_ticker'), rec.get('rule'))
        if k in _CORR_LOGGED: return
        _CORR_LOGGED.add(k)
    except Exception: pass
    try:
        print('CORR-AVOID drop', rec['dropped_ticker'], rec['dropped_side'], 'conflicts with kept', rec['kept_ticker'], rec['kept_side'], f"[{rec['rule']}] ({rec['where']})", flush=True)
    except Exception: pass
    try:
        with open(log_path or _CORR_LOG, 'a') as f: f.write(json.dumps(rec, default=str) + '\n')
    except Exception: pass

def corr_firm_avoid(legs, where='post', tag=None, log=True):
    """Post-assembly pass over a leg list in rank order (index 0 = highest ranked). Drops the later (lower-ranked) leg of each
    firm-avoid pair. Returns (kept, drops). No-op when CORR_FIRM_AVOID=0."""
    if not corr_firm_avoid_enabled(): return list(legs), []
    kept = []; drops = []
    for l in legs:
        r, x = corr_conflict_with_selected(l, kept)
        if r:
            rec = corr_drop_record(l, x, r, where, tag)
            drops.append(rec)
            if log: log_corr_drop(rec)
            continue
        kept.append(l)
    return kept, drops

# ---------- Dec 9 2026 (Grok Bot decision before the Dec 9 10 AM wave): ask ceiling + CBB totals-YES exclusion ----------
# (1) Exclude legs with ask >= ASK_CEIL (default 0.95) from every building pool (Forward Tracker report_2026-12-09.json:
#     1,548 legs graded -2.8c/contract, conservative bound < 0). Kill switch: ASK_CEIL=1 (or any value > 1) disables it.
# (2) Exclude every NCAAB/CBB total leg (game total, team total, half totals) on the YES side (1,337 legs at -6.5% ROI).
#     Kill switch: CBB_TOTALS_YES_EXCLUDE=0.
import collections as _collections
_CEIL_DROPS = _collections.Counter()

def ask_ceil():
    v = os.environ.get('ASK_CEIL')
    try:
        return float(v) if v not in (None, '') else 0.95
    except ValueError:
        return 0.95

def over_ask_ceil(ask):
    try:
        return ask is not None and float(ask) >= ask_ceil() - 1e-9
    except (TypeError, ValueError):
        return False

def cbb_totals_yes_excluded():
    return os.environ.get('CBB_TOTALS_YES_EXCLUDE', '1') != '0'

def _leg_is_cbb(l):
    lg = str(l.get('lg') or l.get('sport') or '').lower()
    t = str(l.get('t') or l.get('ticker') or l.get('ev') or '')
    return lg in ('cbb', 'ncaab') or t.startswith('KXNCAAMB')

def is_cbb_total_yes(l):
    if not _leg_is_cbb(l): return False
    mk = ' '.join(str(l.get(k) or '') for k in ('ser', 'market', 'mkt', 'kind')).upper()
    t = str(l.get('t') or l.get('ticker') or '').upper()
    sd = str(l.get('side') or l.get('bet_side') or '').lower()
    return sd == 'yes' and ('TOTAL' in mk or 'TOTAL' in t.split('-')[0])

# ---------- Dec 10 2026 (Grok Bot rule, dec10_hp): CBB alt-spread NO legs need a NON-RAW edge source or they are skipped ----------
# A CBB spread NO leg ("raw p > ask") is skipped unless it carries a certified non-raw edge:
#   (a) l['dk_devig_p'] (a DraftKings no-vig probability for the SAME side/line) > ask + fee, or
#   (b) the frozen CALIBRATION_PREREG_V3 q = ask + w*(p_cal - ask), w = fits['ncaab|spread'].w in
#       research/model_continuous/nightly_2026-12-10/frozen_refits_v3.json, with q > ask + fee.
# No builder in this folder sets dk_devig_p, and w(ncaab|spread)=0.01 makes q - ask = 0.01*(p_cal-ask) < fee, so today
# EVERY CBB alt-spread NO leg is dropped. Kill switch (log it if used): CBB_SPREAD_NO_EDGE_REQUIRE=0.
_V3_PATH = '/workspace/master-betting/research/model_continuous/nightly_2026-12-10/frozen_refits_v3.json'

def cbb_spread_no_edge_required():
    return os.environ.get('CBB_SPREAD_NO_EDGE_REQUIRE', '1') != '0'

def is_cbb_spread_no(l):
    if not _leg_is_cbb(l): return False
    t = str(l.get('t') or l.get('ticker') or '').upper()
    ser = str(l.get('ser') or l.get('market') or l.get('mkt') or '').upper()
    sd = str(l.get('side') or l.get('bet_side') or '').lower()
    return sd == 'no' and ('SPREAD' in ser or t.split('-')[0].endswith('SPREAD'))

def _v3_w_spread():
    try:
        import json as _json
        return float(_json.load(open(_V3_PATH))['fits']['ncaab|spread']['w'])
    except Exception:
        return None   # unreadable/uncertified -> no edge credited

def _taker_fee(ask):
    try:
        import sys as _sys
        _sys.path.insert(0, '/workspace/master-betting')
        from research.live_snipe.preplacement_check import kalshi_taker_fee
        return float(kalshi_taker_fee(float(ask), 1))
    except Exception:
        return 0.07 * float(ask) * (1 - float(ask))

def cbb_spread_no_edge(l):
    """(ok, source, detail). ok only for a certified non-raw edge strictly above ask + fee."""
    try: ask = float(l.get('ask'))
    except (TypeError, ValueError): return False, None, 'no ask'
    fee = _taker_fee(ask)
    dk = l.get('dk_devig_p')
    if dk is not None:
        try:
            if float(dk) > ask + fee: return True, 'dk_devig', 'dk_devig_p %.4f > ask+fee %.4f' % (float(dk), ask + fee)
        except (TypeError, ValueError): pass
    w = _v3_w_spread(); pc = l.get('p_cal') if l.get('p_cal') is not None else l.get('pre')
    if w is not None and pc is not None:
        q = ask + w * (float(pc) - ask)
        if q > ask + fee: return True, 'v3_q', 'v3_q %.4f (w=%.2f) > ask+fee %.4f' % (q, w, ask + fee)
        return False, None, 'v3_q %.4f (w=%.2f) <= ask+fee %.4f' % (q, w, ask + fee)
    return False, None, 'no dk_devig_p and no V3 q'

# ---------- Dec 10 2026 2:20 PM PT (Blindspots QA-0953/1346 fix): fee-aware screen + V3 certified check for ALL CBB ML/spread legs ----------
# (1) fee screen: model p (p_cal, else pre) - ask must be STRICTLY > Kalshi taker fee per contract 0.07*ask*(1-ask).
#     The old "p_cal strictly > ask" screen was fee-blind. Kill switch (log it if used): FEE_SCREEN=0.
# (2) every CBB moneyline (KXNCAAMBGAME) and spread (KXNCAAMBSPREAD) leg, either side, needs a certified edge:
#     dk_devig_p > ask + fee, or frozen V3 q = ask + w*(p - ask) > ask + fee with w = fits['ncaab|moneyline'|'ncaab|spread'].w
#     (today 0.0 / 0.01 -> effectively every CBB ML/spread leg is out). Kill switch (log it if used): CBB_V3_CERT=0.
def fee_screen_enabled():
    return os.environ.get('FEE_SCREEN', '1') != '0'

def cbb_v3_cert_enabled():
    return os.environ.get('CBB_V3_CERT', '1') != '0'

def _model_p(l):
    # Bugs BUG-031 (Dec 10 2026): build5 rows carry cal_p / p_adj (no p_cal / pre), so the fee screen dropped every build5 leg as 'no model p'.
    # fw_pool rows (pp3/pp4/gate09) have p_cal + pre and never reach the new keys.
    for k in ('p_cal', 'pre', 'cal_p', 'p_adj'):
        v = l.get(k)
        if v is not None:
            try: return float(v)
            except (TypeError, ValueError): pass
    return None

def fee_screen_reason(l):
    """None if model p - ask > taker fee, else a drop reason."""
    try: ask = float(l.get('ask'))
    except (TypeError, ValueError): return 'fee screen: no ask'
    p = _model_p(l)
    if p is None: return 'fee screen: no model p'
    fee = _taker_fee(ask)
    if p - ask > fee + 1e-12: return None
    return 'fee screen: p-ask %.4f <= fee %.4f' % (p - ask, fee)

def cbb_line_kind(l):
    """'moneyline' / 'spread' for CBB game-line legs (either side), else None."""
    if not _leg_is_cbb(l): return None
    t = str(l.get('t') or l.get('ticker') or '').upper().split('-')[0]
    ser = str(l.get('ser') or l.get('market') or l.get('mkt') or '').upper() or t
    if 'SPREAD' in ser or t.endswith('SPREAD'): return 'spread'
    if ser.endswith('GAME') or t.endswith('GAME'): return 'moneyline'
    return None

def _v3_w(kind):
    try:
        import json as _json
        return float(_json.load(open(_V3_PATH))['fits']['ncaab|' + kind]['w'])
    except Exception:
        return None

def cbb_v3_cert(l):
    """(ok, detail) for CBB ML/spread legs (both sides): certified edge strictly above ask + fee."""
    kind = cbb_line_kind(l)
    if kind is None: return True, 'n/a'
    try: ask = float(l.get('ask'))
    except (TypeError, ValueError): return False, 'no ask'
    fee = _taker_fee(ask)
    dk = l.get('dk_devig_p')
    if dk is not None:
        try:
            if float(dk) > ask + fee: return True, 'dk_devig_p %.4f > ask+fee %.4f' % (float(dk), ask + fee)
        except (TypeError, ValueError): pass
    w = _v3_w(kind); p = _model_p(l)
    if w is None or p is None: return False, 'no V3 w (ncaab|%s) or no model p' % kind
    q = ask + w * (p - ask)
    if q > ask + fee: return True, 'v3_q %.4f (w=%.2f) > ask+fee %.4f' % (q, w, ask + fee)
    return False, 'v3_q %.4f (w=%.2f ncaab|%s) <= ask+fee %.4f' % (q, w, kind, ask + fee)

def pool_filter_reason(l):
    """None if the leg may enter the building pool, else a drop reason string."""
    if over_ask_ceil(l.get('ask')):
        return 'ask>=ceil %.2f' % ask_ceil()
    if cbb_totals_yes_excluded() and is_cbb_total_yes(l):
        return 'cbb totals YES excluded'
    if cbb_spread_no_edge_required() and is_cbb_spread_no(l) and not cbb_spread_no_edge(l)[0]:
        return 'cbb alt-spread NO: no non-raw edge source'
    if cbb_v3_cert_enabled() and cbb_line_kind(l) and not cbb_v3_cert(l)[0]:
        return 'cbb %s: V3 certified q <= ask+fee' % cbb_line_kind(l)
    if fee_screen_enabled() and l.get('src') != 'live_ingame':
        r = fee_screen_reason(l)
        if r: return r
    return None

def pool_filter(legs, where=''):
    """Filter a candidate list; counts drops (printed by pool_filter_report)."""
    keep = []
    for l in legs:
        r = pool_filter_reason(l)
        if r: _CEIL_DROPS[(where, r)] += 1; continue
        keep.append(l)
    return keep

def pool_filter_drops(where=None):
    return {'%s: %s' % k: v for k, v in _CEIL_DROPS.items() if where is None or k[0] == where}
