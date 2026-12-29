"""Remove the single CLA-706 index line this session appended to the memory sub-index (the memory file itself
was blocked by the write guard, so the line would dangle). Touches nothing else."""
p = "/home/box/.claude/projects/-workspace-master-betting/memory/index-live-sharp-integration-briefs-cla586-644.md"
lines = open(p).read().split("\n")
keep = [l for l in lines if not l.startswith("- [CLA-706 CLA-670 pass 2](cla706-")]
removed = len(lines) - len(keep)
if removed == 1:
    open(p, "w").write("\n".join(keep))
print("removed", removed)
