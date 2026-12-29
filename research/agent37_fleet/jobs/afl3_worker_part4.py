

# ---------------------------------------------------------------- dispatch
SHARDS = (
    [("proxy", "NBA"), ("proxy", "NFL"), ("audit", "NFL")]
    + [("real", "NBA", "legs_all"), ("real", "NBA", "combo"), ("real", "NBA", "forward"), ("real", "NFL", "legs_all"), ("real", "NFL", "combo")]
    + [("t2", seg, ds) for seg in ("prot_floor_yes", "ask_band_090_095") for ds in ("union", "fs_forward")]
)


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating,)):
        o = float(o)
    if isinstance(o, float) and not np.isfinite(o):
        return None
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", type=int, required=True)
    a = ap.parse_args()
    spec = SHARDS[a.shard]
    if spec[0] == "proxy":
        res = job_proxy(spec[1], a.shard)
    elif spec[0] == "audit":
        res = job_nfl_tail_audit(a.shard)
    elif spec[0] == "real":
        res = job_real(spec[1], spec[2], a.shard)
    else:
        res = job_track2(spec[1], spec[2], a.shard)
    res["shard"] = a.shard
    res["spec"] = list(spec)
    res["seconds"] = round(time.time() - T0, 1)
    rows = res.pop("rows", [])
    parlays = res.pop("parlays", [])
    pd.DataFrame(rows).to_csv(OUT / "rows.csv", index=False)
    if parlays:
        pd.DataFrame(parlays).to_csv(OUT / "parlays.csv", index=False)
    if res.get("scores"):
        pd.DataFrame(res.pop("scores")).to_csv(OUT / "scores.csv", index=False)
    (OUT / "result.json").write_text(json.dumps(clean(res), indent=1, default=str))
    print(json.dumps({"shard": a.shard, "spec": spec, "n_rows": len(rows), "n_parlays": len(parlays),
                      "holdout_rows": res.get("holdout_rows"), "seconds": res["seconds"]}, default=str))


if __name__ == "__main__":
    main()
