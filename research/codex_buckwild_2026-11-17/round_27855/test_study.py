import importlib.util
from pathlib import Path
spec=importlib.util.spec_from_file_location('study',Path(__file__).with_name('study.py'))
s=importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

def test_features_use_only_previous_days_and_signed_margins():
    games=[(str(i),2023,f'2023-05-{i:02d}','h','a',10) for i in range(1,6)]
    games += [('6',2023,'2023-05-08','h','a',-40)]
    row=s.features(games)[0]
    assert row[0]=='6' and row[4:]==(1.0,-1.0,0)
    games[-1]=('6',2023,'2023-05-08','h','a',40)
    row2=s.features(games)[0]
    assert row[4:]==row2[4:] and row[3]!=row2[3]

def test_rest_cap_and_difference():
    games=[(str(i),2023,f'2023-05-{i:02d}','h','a',1) for i in range(1,6)]
    games += [('x',2023,'2023-05-08','h','z',1),('y',2023,'2023-05-10','a','w',1),('q',2023,'2023-05-11','h','a',1)]
    row=[r for r in s.features(games) if r[0]=='q'][0]
    assert row[-1]==2
