"""CLA-144 inspection helper (read-only). Prints structure of candidate inputs."""
import json, glob, sys, collections

R = "/workspace/master-betting/"


def head(path, n=1, w=1500):
    with open(R + path) as f:
        for i, line in enumerate(f):
            if i >= n:
                break
            print(path, "::", line[:w])


def main():
    fs = sorted(glob.glob(R + "data/nba_factors/summary_slim/*.json"))
    print("slim files", len(fs))
    d = json.load(open(fs[0]))
    print(fs[0], list(d.keys()))
    pl = d.get("plays", [])
    print("plays", len(pl))
    for x in pl[5:8]:
        print(json.dumps(x)[:600])
    for k, v in d.items():
        if k != "plays":
            print(k, "=>", str(v)[:400])
    for p in sys.argv[1:]:
        head(p)


if __name__ == "__main__":
    main()
