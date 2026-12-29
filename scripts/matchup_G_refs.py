"""Freeze subjective expert-prior lists before evaluating any G outcomes."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PAIRS={
'nba': [('LAL','GS',.8),('LAL','BOS',1),('BOS','NY',.6),('NY','BKN',.4),('CHI','DET',.7),('MIA','NY',.7),('DAL','SA',.6),('CLE','GS',.6),('LAL','LAC',.4),('PHI','BOS',.8),('SAC','GS',.5)],
'nhl': [('BOS','MTL',1),('PIT','PHI',1),('EDM','CGY',1),('TOR','MTL',.9),('TOR','OTT',.8),('NYR','NYI',.9),('NYR','NJD',.8),('CHI','DET',.8),('COL','DET',.8),('ANA','LAK',.7),('LAK','SJS',.6),('STL','CHI',.8),('BUF','TOR',.6),('VAN','CGY',.7)],
'nfl': [('GB','CHI',1),('DAL','WAS',1),('PIT','BAL',1),('NYG','PHI',.9),('DAL','PHI',.9),('GB','MIN',.8),('KC','LV',.9),('DEN','LV',.8),('SF','SEA',.8),('ATL','NO',.9),('CLE','PIT',.9),('NE','NYJ',.8),('MIA','BUF',.8),('CIN','PIT',.8),('NYG','DAL',.8),('IND','NE',.6)],
'cfb': [('MICH','OSU',1),('ALA','AUB',1),('ARMY','NAVY',1),('OU','TEX',1),('UGA','FLA',1),('USC','UCLA',1),('MISS','MSST',.9),('CLEM','SC',.9),('FSU','FLA',1),('GT','UGA',.9),('ND','USC',1),('TENN','ALA',.9),('BYU','UTAH',.9),('CAL','STAN',.9),('PITT','WVU',.9),('ORE','ORST',.9),('WASH','WSU',.9),('UNC','DUKE',.7),('MINN','WIS',.9),('PUR','IU',.8),('ISU','IOWA',.8),('VT','UVA',.8),('KSU','KU',.8),('OKST','OU',.8),('TCU','BAY',.7)]}
DIV={
'nba':[['BOS','BKN','NY','PHI','TOR'],['CHI','CLE','DET','IND','MIL'],['ATL','CHA','MIA','ORL','WSH'],['DEN','MIN','OKC','POR','UTAH'],['GS','LAC','LAL','PHX','SAC'],['DAL','HOU','MEM','NO','SA']],
'nhl':[['BOS','BUF','DET','FLA','MTL','OTT','TBL','TOR'],['CAR','CBJ','NJD','NYI','NYR','PHI','PIT','WSH'],['CHI','COL','DAL','MIN','NSH','STL','WPG','ARI','UTA'],['ANA','CGY','EDM','LAK','SEA','SJS','VAN','VGK']],
'nfl':[['BUF','MIA','NE','NYJ'],['BAL','CIN','CLE','PIT'],['HOU','IND','JAX','TEN'],['DEN','KC','LAC','LV'],['DAL','NYG','PHI','WAS'],['CHI','DET','GB','MIN'],['ATL','CAR','NO','TB'],['ARI','LAR','SF','SEA']],
'cfb':[]}
def main():
 for sport,rows in PAIRS.items():
  p=ROOT/f'data/ref/rivalries_{sport}.json';p.parent.mkdir(exist_ok=True)
  out=dict(sport=sport,version='G-2026-10-30-v1',knowledge_cutoff='2023-01-01',curation='Subjective fixed expert hypotheses, not estimated rivalry strengths; owner-provided examples expanded before G scoring. No claim of exhaustive official rivalry registry.',aliases={'GSW':'GS','NYK':'NY','SAS':'SA','NOP':'NO','UTA':'UTAH'} if sport=='nba' else {},pairs=[dict(teams=[a,b],weight=w) for a,b,w in rows],divisions=DIV[sport],alignment_note='NBA/NFL stable divisions; NHL modern division proxy only 2024 onward; CFB uses archived event conference IDs (realignment is game-specific). Original Six pair category evaluated separately at weight0.2 unless named pair is stronger.' if sport=='nhl' else 'CFB conference membership taken from target schedule; never current realignment projected backwards.')
  if sport=='nhl':
   seen={frozenset(r['teams']) for r in out['pairs']};six=['BOS','MTL','TOR','NYR','CHI','DET']
   for i,a in enumerate(six):
    for b in six[i+1:]:
     if frozenset([a,b]) not in seen:out['pairs'].append(dict(teams=[a,b],weight=.2))
  with p.open('x') as f:json.dump(out,f,indent=2)
if __name__=='__main__':main()
