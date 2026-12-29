"""Preserve the pass-1 CLA-762 report verbatim before pass 2b replaces the report file."""
import os, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(os.path.dirname(HERE), "cla-762_cross_sport_transfer_follow_through_on_report_cla_713_implem.md")
dst = os.path.join(HERE, "pass1_report_snapshot.md")
if not os.path.exists(dst):
    shutil.copyfile(src, dst)
print(os.path.getsize(dst), "bytes at", dst)
