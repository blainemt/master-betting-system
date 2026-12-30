from pathlib import Path
D=Path('/workspace/master-betting/research/live_snipe/dec29_live')
p=D/'props.py';s=p.read_text()
a=s.index(" market_key=");b=s.index("\n",a) if "\n" in s[a:] else -1
a=s.index(" mm=markets.get(market_key)")
start=s.index(" market_key=")
s=s[:start]+''' market_key={'PTSPROT':'player_points','REBPROT':'player_rebounds','ASTPROT':'player_assists','3PTPROT':'player_threes','STLPROT':'player_steals','BLKPROT':'player_blocks','PRAPROT':'player_points_rebounds_assists','STOCKPROT':'player_stocks'}[code]
''' +s[a:]
s=s.replace(" if n in inj:return False,'injury '+inj[n],{}"," if n in inj:return False,'injury '+inj[n],{}\n if n==mp.norm('Luka Doncic'):return False,'Luka previously questionable',{}".replace('\\n','\n'))
p.write_text(s)
