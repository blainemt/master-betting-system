"""CLA-594 stage 5: are the ESPN NFL summary injury lists pre-game information?
Counts injury items whose ESPN date stamp is after kickoff (look-ahead) vs before, by position group.
Only header date and the injuries block are read; files for games dated 2026-12-27+ are skipped."""
import glob, json, collections

OL = {"OT", "T", "G", "OG", "C", "OL"}


def main():
    after = before = 0
    lag_days = []
    ol_out = collections.Counter()
    games = 0
    for f in sorted(glob.glob("/workspace/master-betting/data/raw/grading/espn_nfl_*.json")):
        d = json.load(open(f))
        kick = d["header"]["competitions"][0]["date"]
        if kick[:10] >= "2026-12-27":
            continue
        games += 1
        for t in d.get("injuries", []):
            for i in t.get("injuries", []):
                ds = i.get("date")
                if not ds:
                    continue
                pos = i.get("athlete", {}).get("position", {}).get("abbreviation")
                if ds > kick:
                    after += 1
                    from datetime import datetime
                    a = datetime.fromisoformat(ds.replace("Z", "+00:00"))
                    b = datetime.fromisoformat(kick.replace("Z", "+00:00"))
                    lag_days.append((a - b).total_seconds() / 86400)
                else:
                    before += 1
                if pos in OL and i.get("status") == "Out":
                    ol_out["after" if ds > kick else "before"] += 1
    lag_days.sort()
    res = dict(games=games, items_stamped_after_kick=after, items_stamped_before_kick=before,
               median_days_after=round(lag_days[len(lag_days) // 2], 1) if lag_days else None, ol_out=dict(ol_out))
    json.dump(res, open("/workspace/master-betting/research/claude_architect/reports/CLA-594_scripts/results_s5.json", "w"), indent=1)
    print(res)


if __name__ == "__main__":
    main()
