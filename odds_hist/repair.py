"""Budgeted repair for earlier listings whose start estimate changed in history."""
import argparse
import fcntl
from datetime import datetime,timedelta
from .pull import Client,database,data_dir,iso,parse,MissingEvent,StopBudget


def main():
    p=argparse.ArgumentParser();p.add_argument('--sport',required=True);p.add_argument('--max-spend',type=int,required=True);p.add_argument('--floor',type=int,default=10000);p.add_argument('--run-set',required=True);p.add_argument('--sport-cap',type=int,required=True);args=p.parse_args()
    root=data_dir()
    with (root/'odds_hist.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        db=database(root);c=Client(root,db,args.max_spend,args.floor,run_set=args.run_set,sport_cap=args.sport_cap,set_cap=90000)
        groups={}
        for eid,start,snap,market in db.execute('SELECT DISTINCT event_id,commence_time,snapshot_ts,market FROM prop_lines WHERE sport=?',(args.sport,)):
            cutoff=datetime.fromisoformat(start.replace('Z','+00:00'))-timedelta(minutes=5)
            if datetime.fromisoformat(snap.replace('Z','+00:00'))>cutoff:
                groups.setdefault((eid,iso(cutoff)),set()).add(market)
        try:
            for (eid,snapshot),markets in sorted(groups.items()):
                params={'regions':'us','markets':','.join(sorted(markets)),'oddsFormat':'american','date':snapshot}
                try:payload=c.get(args.sport,'/'+eid+'/odds',params,10*len(markets))
                except MissingEvent:continue
                cutoff=datetime.fromisoformat(payload['data']['commence_time'].replace('Z','+00:00'))-timedelta(minutes=5)
                if datetime.fromisoformat(payload['timestamp'].replace('Z','+00:00'))<=cutoff:
                    parse(db,args.sport,payload)
        except StopBudget as exc:print('Stopped repair:',exc,flush=True)
        finally:
            print('Repair spend',c.spent,'remaining',c.remaining,'candidate events',len(groups),flush=True)
            db.close()


if __name__=='__main__':main()
