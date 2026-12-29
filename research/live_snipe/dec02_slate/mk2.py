s=open('../dec02_hp/place.py').read()
s=s.replace("EVMIN=0.40","EVMIN=0.95").replace("source='dec02_hp_forced'","source='dec02_slate_forced'").replace("label='forced attempt/high-payout'","label='forced attempt'")
s=s.replace("EV_note='cal EV and shrunk EV < 1.0 -> forced attempt at Blaine Dec 2 1:49 PM PT explicit request (50x/100x/250x/500x+ $1 parlays)'","EV_note='no leg clears p >= ask + fee + 1c and ticket cal EV < 1.0 -> forced attempt per standing rule (you gotta try), EV floor 0.95'")
s=s.replace("placer='research/live_snipe/dec02_hp/place.py'","placer='research/live_snipe/dec02_slate/place.py'")
s=s.replace('"""Dec 2 forced-attempt placer.','"""Dec 2 slate bankroll-builder forced-attempt placer (copied from dec02_hp/place.py, EV floor 0.95).')
assert s.count('dec02_slate')>=3 and 'EVMIN=0.95' in s
open('place.py','w').write(s)
