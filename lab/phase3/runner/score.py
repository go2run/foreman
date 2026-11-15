"""Score a worker's repo: run one test file against it in a scratch copy.

usage: python3 score.py <repo_dir> <test_file> [--json]
Prints JSON {"passed": n, "total": m, "failed": [...]} . Each test method counts once;
a method with any failing subTest counts as failed. Runs in a subprocess with a time limit.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

INNER = r'''
import json, sys, unittest
sys.path.insert(0, sys.argv[1])
class R(unittest.TestResult):
    def __init__(self):
        super().__init__(); self.bad = set(); self.seen = []
    def startTest(self, t):
        super().startTest(t); self.seen.append(t.id())
    def addFailure(self, t, e): super().addFailure(t, e); self.bad.add(t.id())
    def addError(self, t, e):
        super().addError(t, e); self.bad.add(getattr(t, "id", lambda: str(t))())
    def addSubTest(self, t, s, e):
        super().addSubTest(t, s, e)
        if e is not None: self.bad.add(t.id())
loader = unittest.TestLoader()
try:
    suite = loader.discover(sys.argv[2], pattern=sys.argv[3], top_level_dir=sys.argv[2])
except Exception as ex:
    print(json.dumps({"passed": 0, "total": None, "error": repr(ex)})); sys.exit(0)
r = R(); suite.run(r)
ids = list(dict.fromkeys(r.seen))
errs = [i for i in r.bad if i not in ids]
total = len(ids) + len(errs)
print(json.dumps({"passed": total - len(r.bad), "total": total, "failed": sorted(r.bad)}))
'''


def score(repo, test_file, timeout=180):
    work = tempfile.mkdtemp(prefix="p3score_")
    try:
        dst = os.path.join(work, "repo")
        shutil.copytree(repo, dst, ignore=shutil.ignore_patterns("tests", "__pycache__", ".git"))
        tdir = os.path.join(work, "t")
        os.makedirs(tdir)
        name = os.path.basename(test_file)
        shutil.copy(test_file, os.path.join(tdir, name))
        try:
            p = subprocess.run([sys.executable, "-I", "-c", INNER, dst, tdir, name],
                               capture_output=True, text=True, timeout=timeout, cwd=dst)
        except subprocess.TimeoutExpired:
            return {"passed": 0, "total": None, "error": "scoring timeout"}
        line = (p.stdout.strip().splitlines() or ["{}"])[-1]
        try:
            return json.loads(line)
        except ValueError:
            return {"passed": 0, "total": None, "error": (p.stdout + p.stderr)[-500:]}
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    print(json.dumps(score(sys.argv[1], sys.argv[2])))
