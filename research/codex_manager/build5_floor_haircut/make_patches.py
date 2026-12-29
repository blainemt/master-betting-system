from pathlib import Path
import difflib,json
D=Path(__file__).resolve().parent
orig=(D/'build5_head.py').read_text()
b=orig.replace("min(ask, p_cal_regular)-0.02 for spread/total", "min(ask-0.02, p_cal_regular) for spread/total")
b=b.replace("MINRAW={", "CBB_SPREAD_TOTAL_HAIRCUT=float(os.environ.get('CBB_SPREAD_TOTAL_HAIRCUT','0.02'))\nif not 0 <= CBB_SPREAD_TOTAL_HAIRCUT <= 0.02: raise ValueError('CBB_SPREAD_TOTAL_HAIRCUT must be between 0 and 0.02')\nMINRAW={")
b=b.replace("cal_use=min(a, c['p_cal'])\n    if c['mkt'] in ('SPREAD','TOTAL'):\n        cal_use=cal_use-0.02", "cal_use=min(a - (CBB_SPREAD_TOTAL_HAIRCUT if c['mkt'] in ('SPREAD','TOTAL') else 0), c['p_cal'])")
b=b.replace("highest model p_adj {best['p_adj']:.3f} >= floor {F}", "highest model p_adj {best['p_adj']:.3f}; {best['floor_rule']} at floor {F}")
b=b.replace("'MINLEAD','PLACER_ID')", "'MINLEAD','PLACER_ID','CBB_SPREAD_TOTAL_HAIRCUT')")
module='''"""Experimental settled ask-bin calibration; not approved for live use."""\nimport json\nfrom pathlib import Path\nTABLE=json.loads(Path(__file__).with_name('nba_nhl_ask_cal_table.json').read_text())\nFAMILIES=%s\ndef lookup(lg, series, side, ask):\n    family=FAMILIES[series]\n    b=str(min(19,max(0,int(float(ask)*20+1e-9))))\n    p=ask*.973 if lg=='nba' and side=='yes' else ask-(.105 if lg=='nhl' and side=='no' and ask>=.90 else .015)\n    for cells,key in zip(TABLE,(f'{side}|{b}',f'{lg}|{side}|{b}',f'{lg}|{family}|{side}|{b}')):\n        n,s=cells.get(key,(0,0)); p=(s+200*p)/(n+200)\n    return p\n''' % repr({'KXNBA3PT':'player_threes','KXNBAPTS':'player_points','KXNBAREB':'player_rebounds','KXNBAAST':'player_assists','KXNBAPRA':'player_points_rebounds_assists','KXNHLPTS':'player_points'})
a=b.replace("import guards\n", "import guards\nfrom nba_nhl_ask_cal import lookup\n")
a=a.replace("if c['p_adj']<F: continue", "cal_use=lookup(lg,c['ser'],sd,a)\n    if cal_use<F: continue")
a=a.replace('cal_use=policy_p(lg,sd,a),fee=', 'cal_use=cal_use,fee=')
a=a.replace("floor_rule='p_adj_ge_floor'))", "floor_rule='cal_use_ge_floor'))")
a=a.replace("rule=='p_adj_ge_floor' and l['p_adj']>=F", "rule=='cal_use_ge_floor' and l['cal_use']>=F")
a=a.replace("cal_use = probability policy (NBA YES .973*ask, NBA NO ask-.015, NHL NO ask-.015 / ask-.105 if ask>=.90,", "cal_use = fitted NBA/NHL family/side/ask calibration and")
a=a.replace("highest model p_adj {best['p_adj']:.3f}; {best['floor_rule']} at floor {F}", "highest model p_adj {best['p_adj']:.3f}; cal_use {best['cal_use']:.3f} >= floor {F}")
a=a.replace("rule=='cal_use_ge_floor' and l['cal_use']>=F, (l.get('ticker'),l['sport'],rule,l['p_adj'],F)", "rule=='cal_use_ge_floor' and l['cal_use']>=F, (l.get('ticker'),l['sport'],rule,l['cal_use'],F)")
a=a.replace("Floor gate: NBA/NHL on p_adj (floor_rule='p_adj_ge_floor'); CBB on cal_use", "Floor gate: NBA/NHL and CBB on cal_use")
for opt,src in [('a',a),('b',b)]:
    (D/f'build5_option_{opt}.py').write_text(src)
    patch=''.join(difflib.unified_diff(orig.splitlines(keepends=True),src.splitlines(keepends=True),fromfile='a/research/live_snipe/dec03_hp/build5.py',tofile='b/research/live_snipe/dec03_hp/build5.py'))
    if opt=='a':
        for name,content in [('nba_nhl_ask_cal.py',module),('nba_nhl_ask_cal_table.json',(D/'calibration_table.json').read_text()+'\n')]:
            (D/name).write_text(content)
            patch+=''.join(difflib.unified_diff([],content.splitlines(keepends=True),fromfile='/dev/null',tofile='b/research/live_snipe/dec03_hp/'+name))
    (D/f'build5_option_{opt}.patch').write_text(patch)
