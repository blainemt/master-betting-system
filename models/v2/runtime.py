"""Stdlib runtime for v2 models: reads precomputed daily predictions written by models/v2/<dir>/predict_daily.py.
No numpy/xgboost needed at serve time."""
import json, os, glob, math
from ..harness import norm_name
from ..serve_cap import serve_p_or_none
from research.lean.cache import LRU
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PRED = os.path.join(ROOT, "data", "predictions")
DIRS = {"nba": "nba", "nhl": "nhl", "nfl": "nfl"}
_cache = LRU(max_entries=32)  # Old slates/issuances reload from disk when requested.

# train_eval.load_games uses the SBR public archive for NBA/NHL (including
# pre-2021 score histories). All three market artifacts per league inherit it.
# NFL uses nfldata and is unaffected. Block cached daily derivatives as well.
RETIRED_GAME_LEAGUES = frozenset({'NBA', 'NHL'})
GAME_RETIREMENT_REASON = 'SBR-trained NBA/NHL games artifacts retired from live use; use market-derived pricing'


def results(d):
    fp = os.path.join(ROOT, "models", "v2", d, "results.json")
    try:
        stamp = os.stat(fp).st_mtime_ns
        cached = _cache.get(fp)
        if cached and cached[0] == stamp: return cached[1]
        with open(fp) as stream: value = json.load(stream)
        _cache[fp] = (stamp, value)
        return value
    except Exception: return None

def shipped(lg):
    """Markets where the chosen v2 family beat the v1 baseline on the held-out season (lower log loss) -> served by v2."""
    r = results(DIRS.get(lg, lg)); out = {}
    if not r: return out
    for mk, m in (r.get("markets") or {}).items():
        ch = m.get("chosen"); fam = m.get("families", {})
        if m.get("unconfirmed") or fam.get(ch, {}).get("unconfirmed"): continue
        base = next((k for k in fam if k.startswith("v1") or "baseline" in k), None)
        try:
            hc, hb = fam[ch]["holdout"], fam[base]["holdout"]
            if ch != base and hc and hb and hc["logloss"] < hb["logloss"]: out[mk] = ch
        except Exception: pass
    return out

def _load(lg, date):
    from models.nhl_split_toi import prediction_view
    from models.v2.forecast_pin import resolve as resolve_forecast
    fp = resolve_forecast(lg, date, os.path.join(PRED, f"{lg}_{date}.json"))
    # The NFL writer creates immutable versioned exports; serve the newest valid
    # issuance just as the weekend builder does, rather than a stale base file.
    if lg == 'nfl' and str(date) >= '2026-10-31' and os.getenv('NFL_FORECAST_LATEST','1').lower() not in {'0','false','off','no'}:
        from datetime import datetime,timezone
        choices=[]
        for candidate in glob.glob(os.path.join(PRED,f'nfl_{date}*.json')):
            try:
                stamp=os.stat(candidate).st_mtime_ns
                key=('nfl_issuance',candidate); metadata=_cache.get(key)
                if metadata is None or metadata[0]!=stamp:
                    with open(candidate) as stream: payload=json.load(stream)
                    issued=datetime.fromisoformat(payload['generated'].replace('Z','+00:00'))
                    metadata=(stamp,issued,payload.get('date'),payload.get('league'))
                    _cache[key]=metadata
                _,issued,slate,league=metadata
                if slate==date and league=='nfl' and issued.tzinfo is not None and issued<=datetime.now(timezone.utc):
                    choices.append((issued,candidate))
            except (OSError,ValueError,KeyError,TypeError): continue
        if choices: fp=max(choices,key=lambda item:(item[0],item[1]))[1]
    if not os.path.exists(fp): return None
    mt = os.path.getmtime(fp); c = _cache.get(fp)
    if c and c[0] == mt: return prediction_view(lg, date, c[1])
    try:
        with open(fp) as stream: d = json.load(stream)
        if lg == 'games':
            d = dict(d, games=[g for g in d.get('games', [])
                              if str(g.get('league', '')).upper() not in RETIRED_GAME_LEAGUES])
    except Exception: return None
    _cache[fp] = (mt, d); return prediction_view(lg, date, d)

def p_over(lg, date, player, market, line):
    # Daily distributions are authoritative; promotion metadata labels validation,
    # not a reason to substitute a different distribution beneath the same mean.
    d = _load(lg, date)
    if not d or line is None: return None
    pl = d.get("players", {}).get(norm_name(player))
    m = pl and pl.get("markets", {}).get(market)
    if not m: return None
    receipt = participation_review(lg, date, player, market, payload=d)
    if receipt is not None and not receipt['resolved']: return None
    if m.get("pmf"):
        k = math.floor(line) + 1          # P(X >= floor(line)+1) for half-point lines
        if k <= 0: return None
        return serve_p_or_none(max(0.0, min(1.0, 1 - sum(m["pmf"][:k]))))
    q = m.get("quantiles")
    if q:
        n = len(q); below = sum(1 for v in q if v <= line)
        return max(0.5 / (n + 1), min(1 - 0.5 / (n + 1), 1 - (below + 0.5) / (n + 1)))
    return None

def mean(lg, date, player, market):
    d = _load(lg, date); pl = d and d.get("players", {}).get(norm_name(player))
    m = pl and pl.get("markets", {}).get(market)
    return m.get("mean") if m else None

def players(lg, date):
    d = _load(lg, date); return (d or {}).get("players", {})

def game_prob(date, league, home_abbr, away_abbr):
    d = _load("games", date)
    for g in (d or {}).get("games", []):
        if g.get("league") == league and g.get("home_abbr") == home_abbr and g.get("away_abbr") == away_abbr: return g
    return None

def probabilities(lg,date,player,market,line):
    """Count win/loss/push masses; tagged NBA forecasts condition on appearance."""
    d=_load(lg,date);pl=(d or {}).get('players',{}).get(norm_name(player),{});m=pl.get('markets',{}).get(market,{})
    if market not in pl.get('markets', {}): return None
    if line is None or not isinstance(m, dict) or not m: return dict(rejected=True, skip='invalid forecast')
    receipt = participation_review(lg, date, player, market, payload=d)
    if receipt is not None and not receipt['resolved']: return dict(rejected=True, skip='participation unresolved')
    if m.get('pmf'):
        pmf=m['pmf'];over=max(0.,1-sum(pmf[:max(0,math.floor(line)+1)]));under=sum(pmf[:max(0,math.ceil(line))]);push=pmf[int(line)] if line>=0 and float(line).is_integer() and int(line)<len(pmf) else 0.
        result=dict(over=over,under=under,push=push, saturated=serve_p_or_none(over) is None or serve_p_or_none(under) is None)
        baseline=m.get('model_incumbent',{})
        if m.get('split_toi_repaired') and baseline.get('pmf'):
            bp=baseline['pmf'];result['model_incumbent']=dict(over=max(0.,1-sum(bp[:max(0,math.floor(line)+1)])),under=sum(bp[:max(0,math.ceil(line))]),push=bp[int(line)] if line>=0 and float(line).is_integer() and int(line)<len(bp) else 0.)
        return result
    p=p_over(lg,date,player,market,line)
    return dict(over=p,under=1-p,push=0.) if p is not None else dict(rejected=True, skip='invalid forecast')


def forecast_skip(player, market, result):
    from engine.injury_gate import blocked
    market = market if isinstance(market, dict) else {}
    pmf = market.get('pmf') or []
    if blocked(player.get('injury_status')) or (pmf and pmf[0] >= .999):
        return 'player listed Out in projection (prop would void, not win)'
    if result.get('saturated'): return 'saturated model_p'
    if result.get('rejected'): return result.get('skip', 'forecast rejected')
    return None


def participation_review(lg, date, player, market, *, payload=None, as_of=None):
    """Explicit new-schema rejection; None preserves legacy replay behavior."""
    if lg != 'nba': return None
    from models.prop_participation import review
    d = payload if payload is not None else _load(lg, date)
    pl = (d or {}).get('players', {}).get(norm_name(player))
    return review(d, pl, market, as_of=as_of)
