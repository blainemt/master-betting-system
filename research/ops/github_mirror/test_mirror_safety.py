import json, subprocess, sys, tempfile, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from quarantine_leaks import quarantine

class MirrorSafetyTests(unittest.TestCase):
    def test_scrub_includes_new_and_tracked_files(self):
        with tempfile.TemporaryDirectory(dir="/var/tmp") as d:
            p = Path(d)
            subprocess.run(["git", "init", "-q", d], check=True)
            email = "blaine" + "mtanner@" + "gmail.com"
            (p / "tracked.json").write_text(json.dumps({"email": email}))
            subprocess.run(["git", "-C", d, "add", "tracked.json"], check=True)
            (p / "new.json").write_text(json.dumps({"email": email, "cash_before": 12}))
            subprocess.run([sys.executable, str(HERE / "scrub_mirror.py"), d], check=True, capture_output=True)
            for name in ("tracked.json", "new.json"):
                self.assertNotIn(email, (p / name).read_text())
            self.assertEqual(json.loads((p / "new.json").read_text())["cash_before"], "<redacted>")
            r = subprocess.run(["git", "-C", d, "grep", "--untracked", "-q", email])
            self.assertEqual(r.returncode, 1)

    def test_quarantine_removes_only_flagged_mirror_files(self):
        with tempfile.TemporaryDirectory(dir="/var/tmp") as d:
            p = Path(d) / "repo"
            p.mkdir()
            (p / "flagged.txt").write_text("flagged")
            (p / "ok.txt").write_text("ok")
            report = Path(d) / "report.json"
            report.write_text(json.dumps([{"File": str(p / "flagged.txt")}]))
            self.assertEqual(quarantine(p, report), 1)
            self.assertFalse((p / "flagged.txt").exists())
            self.assertTrue((p / "ok.txt").exists())

    def test_quarantine_rejects_outside_paths_before_deleting(self):
        with tempfile.TemporaryDirectory(dir="/var/tmp") as d:
            p = Path(d) / "repo"
            p.mkdir()
            (p / "flagged.txt").write_text("flagged")
            outside = Path(d) / "outside.txt"
            outside.write_text("outside")
            report = Path(d) / "report.json"
            report.write_text(json.dumps([{"File": str(p / "flagged.txt")}, {"File": str(outside)}]))
            with self.assertRaises(ValueError):
                quarantine(p, report)
            self.assertTrue((p / "flagged.txt").exists())
            self.assertTrue(outside.exists())

    def test_sync_script_syntax(self):
        subprocess.run(["bash", "-n", str(HERE / "sync_mirror.sh")], check=True)

if __name__ == "__main__":
    unittest.main()
