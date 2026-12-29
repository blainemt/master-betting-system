from pathlib import Path
p = Path('research/codex_manager/place2_guards')
s = (p/'place2_orig_snapshot.py').read_text()
s = s.replace("import kq\n", "sys.path.insert(0,os.path.join('/workspace/master-betting','research/codex_manager/place2_guards'))\nfrom place2_guards import new_out_drop, reject_yes_ge_95c, enforce_min_quote\nimport kq\n", 1)
s = s.replace("    EN=J('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries'); EHN=J('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries')", "    fresh_ok=True\n    try:\n        EN=J('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries'); EHN=J('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries')\n        if not isinstance(EN.get('injuries'),list) or not isinstance(EHN.get('injuries'),list): raise ValueError('invalid ESPN injuries')\n    except Exception as ex:\n        bad.append(('injury feeds',str(ex))); EN={'injuries':[]}; EHN={'injuries':[]}; fresh_ok=False")
s = s.replace("    snaps=sorted(glob.glob('/workspace/master-betting/data/raw/nba_v2/injuries/2026-12-02_T*.json'),key=os.path.getmtime); SN=json.load(open(snaps[-1]))\n    SNS={norm(x['athlete']['displayName']):x.get('status') for t in SN['injuries'] for x in t.get('injuries',[])}", "    try:\n        snaps=sorted(glob.glob('/workspace/master-betting/data/raw/nba_v2/injuries/2026-12-02_T*.json'),key=os.path.getmtime); SN=json.load(open(snaps[-1]))\n        SNS={norm(x['athlete']['displayName']):x.get('status') for t in SN['injuries'] for x in t.get('injuries',[])}\n    except Exception as ex:\n        bad.append(('injury snapshot',str(ex))); snaps=['unavailable']; SNS={}; fresh_ok=False")
s = s.replace("    # starters proxy: top-8", "    # Include team-labelled ESPN reports for both sports, including players absent from the forecast.\n    for feed in (EN,EHN):\n        for t in feed['injuries']:\n            team=t.get('team',{}).get('abbreviation')\n            for x in t.get('injuries',[]):\n                name=x.get('athlete',{}).get('displayName','')\n                team_key=team or team_of.get(norm(name))\n                if x.get('status')=='Out':\n                    if not team_key or not name: fresh_ok=False\n                    else: fresh.setdefault(team_key,[]).append(name)\n    # starters proxy: top-8")
s = s.replace("    return bad,dict(rep=rep,te=te,snap=os.path.basename(snaps[-1]),fc_fetched_at=F.get('fetched_at'))", "    _, rejected=reject_yes_ge_95c(r['legs'])\n    _, dropped=new_out_drop(r['legs'],fresh if fresh_ok else None,info['forecast_out'],fresh_ok=fresh_ok)\n    bad.extend((x['leg']['leg'],x['reason']) for x in rejected+dropped)\n    return bad,dict(rep=rep,te=te,snap=os.path.basename(snaps[-1]),fc_fetched_at=F.get('fetched_at'),guard_fresh=fresh,guard_baseline=info['forecast_out'],guard_fresh_ok=fresh_ok)")
s = s.replace("            if not pct>=float(os.environ.get('MINPCT','0.40')): why.append('pct<40%')", "            quote_ok, quote_reasons, _ = enforce_min_quote({'pct':pct},os.environ.get('MINPCT'))\n            if not quote_ok: why.extend(quote_reasons)")
s = s.replace("bad,ev=recheck(r)\nif bad:", "bad,ev=recheck(r)\n_, rejected=reject_yes_ge_95c(r['legs'])\n_, dropped=new_out_drop(r['legs'],ev['guard_fresh'] if ev['guard_fresh_ok'] else None,ev['guard_baseline'],fresh_ok=ev['guard_fresh_ok'])\nbad.extend((x['leg']['leg'],x['reason']) for x in rejected+dropped)\nif bad:")
s = s.replace("('pct','allin','EV','cash')", "('pct','allin','EV','cash','quote mult<MINQ')")
needle = "st,resp=kq.req('PUT',P+f\"/communications/rfqs/{r['rfq']}/quotes/{x['id']}/accept\""
insert = """# Re-pull both ESPN feeds immediately before accepting the fixed combo.
try:
    feeds=[J('https://site.api.espn.com/apis/site/v2/sports/basketball/nba/injuries'),J('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/injuries')]
    fresh2={team:list(names) for team,names in ev['guard_fresh'].items()}
    for feed in feeds:
        if not isinstance(feed.get('injuries'),list): raise ValueError('invalid ESPN injuries')
        for t in feed['injuries']:
            team=t.get('team',{}).get('abbreviation')
            for injury in t.get('injuries',[]):
                if injury.get('status')=='Out':
                    if not team: raise ValueError('Out entry missing team')
                    fresh2.setdefault(team,[]).append(injury['athlete']['displayName'])
    _, dropped=new_out_drop(r['legs'],fresh2,ev['guard_baseline'],fresh_ok=True)
except Exception as ex:
    print('FINAL INJURY RECHECK FAILED',str(ex)); sys.exit(4)
_, rejected=reject_yes_ge_95c(r['legs'])
if dropped or rejected:
    print('FINAL GUARD BAD',[(v['leg']['leg'],v['reason']) for v in dropped+rejected]); sys.exit(4)
"""
assert needle in s
s=s.replace(needle,insert+needle)
(p/'patched_place2_copy.py').write_text(s)
