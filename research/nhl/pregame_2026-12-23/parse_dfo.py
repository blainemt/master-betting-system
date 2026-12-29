import json,re
for f in ('dfo_goalies_1223.html','dfo_goalies_1226.html'):
    h=open(f).read()
    m=re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>',h,re.S)
    d=json.loads(m.group(1))
    pp=d['props']['pageProps']
    print('==',f,list(pp.keys()))
    for k,v in pp.items():
        if isinstance(v,list):
            print(' ',k,len(v))
            for g in v[:40]:
                if isinstance(g,dict):
                    print('   ',{kk:g.get(kk) for kk in g if kk in ('date','awayTeamName','homeTeamName','awayGoalieName','homeGoalieName','awayNewsStrengthName','homeNewsStrengthName','awayGoalieSavePercentage','homeGoalieSavePercentage','awayGoalieGoalsAgainstAvg','homeGoalieGoalsAgainstAvg','time','awayTeamAbbrev','homeTeamAbbrev')})
        elif isinstance(v,(str,int,float)): print(' ',k,v)
