import os,re,json,hashlib
from pathlib import Path
R=Path('/workspace/master-betting');F=R/'research/agent37_fleet';J=F/'jobs';S=J/'afl19_stage'
files={
'board16.parquet':J/'afl16_inputs/board16.parquet',
'ticket_legs16.parquet':J/'afl16_inputs/ticket_legs16.parquet',
'tickets16.parquet':J/'afl16_inputs/tickets16.parquet',
'forward_tickets.parquet':J/'afl17_inputs/forward_tickets.parquet',
'player_features.parquet':J/'afl15_inputs/player_features.parquet',
'ticket_preplacement.parquet':J/'afl15_inputs/ticket_preplacement.parquet',
'ticket_times.parquet':J/'afl15_inputs/ticket_times.parquet',
'ticket_legs_original.parquet':J/'afl15_inputs/ticket_legs.parquet',
'contracts.parquet':J/'afl15_inputs/contracts.parquet',
'team_aliases.json':J/'afl15_inputs/team_aliases.json',
'canonical_tipoff_utc.parquet':J/'afl15_inputs/canonical_tipoff_utc.parquet',
'box_pg.parquet':J/'afl4_priced_inputs/track_c/box_pg.parquet',
'box_team.parquet':J/'afl4_priced_inputs/track_c/box_team.parquet',
'fs_nhl_dataset.parquet':J/'afl4_priced_inputs/track_c/fs_nhl_dataset.parquet',
'nba_pid_names.parquet':J/'afl4_priced_inputs/track_c/nba_pid_names.parquet',
'nhl_pid_names.parquet':J/'afl4_priced_inputs/track_c/nhl_pid_names.parquet',
'nfl_week_2026.csv':R/'data/raw/nfl_week_2026.csv',
'snap_counts_2026.csv':R/'data/raw/nfl_v2/snap_counts_2026.csv',
'nfl_games.csv':R/'data/raw/nfl_games.csv',
'nba_recent.parquet':R/'research/runpod_gpu/batch10_build/nba_box_player_games.parquet',
'nhl_recent.parquet':R/'research/runpod_gpu/batch10_build/nhl_box_player_games.parquet',
'fullboard_features.parquet':J/'afl9_inputs/fullboard_features.parquet',
}
manifest={}
for n,p in files.items():
 rp=p.resolve()
 assert not re.search(r'(master\.db|pm\.db|snapshots\.db|odds_hist\.db|checkpoint\.sqlite|-wal$|-shm$)',str(rp)),p
 assert p.is_file(),p
 with open(p,'rb') as f: head=f.read(16)
 assert not head.startswith(b'SQLite format 3'),p
 d=S/n
 if not d.exists():os.link(p,d)
 manifest[n]=dict(source=str(p),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
(F/'jobs/afl19_stage_sources.json').write_text(json.dumps(manifest,indent=2))
print('files',len(files),'bytes',sum(v['bytes'] for v in manifest.values()))
