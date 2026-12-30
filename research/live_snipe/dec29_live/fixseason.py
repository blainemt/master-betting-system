from pathlib import Path
D=Path('/workspace/master-betting/research/live_snipe/dec29_live')
p=D/'team_forecasts.py';s=p.read_text()
s=s.replace("for season in ([2025,2026]):","for season in ([2025,2026] if sp=='NCAAF' else [2026,2027]):")
s=s.replace("season=j[2],","season=j[2] if sp=='NCAAF' else j[2]-1,")
out=D/'team_forecasts.py';out.write_text(s)
p=D/'fullmodel.py';s=p.read_text()
s=s.replace(""" if sp=='NHL':
  # NHL has no certified full game-score forecast stored here.
  return None,{}
""","")
s=s.replace("model_method='repository pregame forecast' if g['state']=='pre' else 'repository pregame forecast updated with live score and clock')",
"""model_method='repository pregame forecast' if g['state']=='pre' else 'repository pregame forecast updated with live score and clock',
   model_research_only=bool(f.get('research_only')))""")
p.write_text(s)
