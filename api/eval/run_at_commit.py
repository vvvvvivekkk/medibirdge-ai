"""Runs the same two experiments against the app code of a git commit (default: HEAD), without touching the working files.

Run from api/:   python -m eval.run_at_commit            (or: python -m eval.run_at_commit <commit>)
Why: teammates change api/app while the evaluation is written. This shows what the committed code does, next to
what the files on disk do. The commit's api/app is unpacked into a temporary folder with `git archive`; the eval
scripts and the dataset of this folder are used as they are. The result goes into results.json under "earlier_code".
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .common import DATA_DIR, EVAL_DIR, ensure_dataset, save_section


def main():
    commit = sys.argv[1] if len(sys.argv) > 1 else "HEAD"
    repo = EVAL_DIR.parents[1]
    sha = subprocess.run(["git", "rev-parse", "--short", commit], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()
    ensure_dataset(DATA_DIR)
    tmp = Path(tempfile.mkdtemp(prefix="medibridge-eval-commit-"))
    archive = subprocess.run(["git", "archive", sha, "api/app"], cwd=repo, capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(tmp)], input=archive, check=True)
    (tmp / "api" / "eval").mkdir()
    for f in EVAL_DIR.glob("*.py"):
        shutil.copy(f, tmp / "api" / "eval" / f.name)
    for name in ("run_reading", "run_gate"):
        subprocess.run([sys.executable, "-m", f"eval.{name}", "--data", str(DATA_DIR), "--out", str(tmp / "out")], cwd=tmp / "api",
                       check=True, stdout=subprocess.DEVNULL)
    results = json.loads((tmp / "out" / "results.json").read_text())
    path = save_section(EVAL_DIR, "earlier_code", {"commit": sha, "reading": results["reading"], "gate": results["gate"]})
    shutil.rmtree(tmp)
    print(f"Ran both experiments against commit {sha} and saved them under \"earlier_code\" in {path}")


if __name__ == "__main__":
    main()
