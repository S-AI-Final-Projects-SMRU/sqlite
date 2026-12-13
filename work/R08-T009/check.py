#!/usr/bin/env python3
"""R08-T009 check: isolated test runner for matching-brackets.

Runs tools/course_checks/r08-t009.py in several situations and checks the
exit status, the reported case count, that the temporary folder is removed,
and that the learner files are byte-identical before and after every run:
  real reference -> 0, stub -> 1, deliberately failing reference -> 1,
  empty test selection -> 2, SQL error -> 3, a solution that writes into the
  exercise folder -> 4, interrupted run (SIGTERM) -> 130.
Run from the repository root:  python3 work/R08-T009/check.py
Exit code 0 = all checks passed, 1 = at least one check failed.
"""

import hashlib
import json
import os
import platform
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXERCISE = REPO / "exercises" / "practice" / "matching-brackets"
EVIDENCE = Path(__file__).resolve().parent
RUNNER = REPO / "tools" / "course_checks" / "r08-t009.py"
DOC = REPO / "docs" / "maintenance" / "matching-brackets.md"

failures = []
runs = []


def check(condition, message):
    print(("  PASS  " if condition else "  FAIL  ") + message)
    if not condition:
        failures.append(message)
    return condition


def hash_tree(folder):
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file()}


def learner_hashes(files):
    return {f: hashlib.sha256((EXERCISE / f).read_bytes()).hexdigest() for f in files["solution"]}


def run_runner(label, args, exercise=EXERCISE, learner_files=None):
    """Run the runner, return its JSON report; check hashes and temp-folder clean-up."""
    before = hash_tree(EXERCISE)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "report.json"
        proc = subprocess.run([sys.executable, str(RUNNER), str(exercise), *args, "--json", str(out)],
                              capture_output=True, text=True)
        report = json.loads(out.read_text()) if out.exists() else {}
    report["process_exit"] = proc.returncode
    workdir = report.get("workdir")
    check(workdir is None or not Path(workdir).exists(), f"{label}: temporary folder removed")
    check(hash_tree(EXERCISE) == before, f"{label}: real exercise files unchanged (SHA-256 before = after)")
    runs.append({"run": label, "args": args, "exit": proc.returncode, "executed": report.get("executed"),
                 "passed": report.get("passed"), "failed": [f["name"] for f in report.get("failed", [])]})
    return report


def main():
    print("R08-T009 check: isolated runner for matching-brackets\n")
    files = json.loads((EXERCISE / ".meta" / "config.json").read_text())["files"]
    print(f"config.json -> solution={files['solution'][0]}  test={files['test'][0]}  "
          f"example={files['example'][0]}\n")
    stub_before = learner_hashes(files)
    check(RUNNER.exists(), "tools/course_checks/r08-t009.py exists")

    print("\n[1] tests.toml")
    toml = tomllib.loads((EXERCISE / ".meta" / "tests.toml").read_text())
    enabled = [u for u, v in toml.items() if v.get("include", True)]
    check(len(enabled) == 20, f"enabled cases: {len(enabled)} (expected 20)")

    print("\n[2] real reference -> exit 0")
    r = run_runner("reference", [])
    check(r["process_exit"] == 0, f"exit status 0 (got {r['process_exit']})")
    check(r.get("executed", 0) > 0, f"cases executed: {r.get('executed')} (must not be zero)")
    check(r.get("executed") == len(enabled), f"every enabled case executed ({r.get('executed')} of {len(enabled)})")
    check(r.get("passed") == len(enabled), f"all cases pass ({r.get('passed')} of {r.get('executed')})")

    print("\n[3] learner stub -> exit 1 (still unsolved)")
    r = run_runner("stub", ["--solution", str(EXERCISE / files["solution"][0])])
    check(r["process_exit"] == 1, f"exit status 1 (got {r['process_exit']})")
    check(r.get("passed") == 0 and r.get("executed") == len(enabled),
          f"stub passes {r.get('passed')} of {r.get('executed')} cases")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        print("\n[4] deliberately failing reference (braces ignored) -> exit 1")
        bad = tmp / "failing_reference.sql"
        bad.write_text((EXERCISE / files["example"][0]).read_text().replace("'()[]{}' LIKE", "'()[]' LIKE"))
        r = run_runner("failing reference", ["--solution", str(bad)])
        failed = sorted(f["name"] for f in r.get("failed", []))
        check(r["process_exit"] == 1, f"exit status 1 (got {r['process_exit']})")
        check(failed == ["unpaired and nested brackets", "wrong ordered brackets"],
              f"exactly the brace cases fail: {failed}")

        print("\n[5] empty test selection -> exit 2")
        r = run_runner("empty selection", ["--only"])
        check(r["process_exit"] == 2 and r.get("executed") == 0,
              f"exit status 2, 0 cases executed (got {r['process_exit']}, {r.get('executed')})")
        r = run_runner("one selected case", ["--only", enabled[0]])
        check(r["process_exit"] == 0 and r.get("executed") == 1,
              f"selecting 1 case runs exactly 1 (got exit {r['process_exit']}, {r.get('executed')} executed)")

        print("\n[6] SQL error -> exit 3")
        broken = tmp / "syntax_error.sql"
        broken.write_text("SELEC broken;\n")
        r = run_runner("sql error", ["--solution", str(broken)])
        check(r["process_exit"] == 3 and r.get("sqlite3_exit") not in (0, None),
              f"exit status 3, sqlite3 exit {r.get('sqlite3_exit')} (got {r['process_exit']})")

        print("\n[7] solution that writes into the exercise folder -> exit 4")
        target = tmp / "exercise-copy"
        shutil.copytree(EXERCISE, target)
        sneaky = tmp / "writes_outside.sql"
        sneaky.write_text(f".once '{target / files['solution'][0]}'\nSELECT 'solved';\n")
        before = hash_tree(target)
        proc = subprocess.run([sys.executable, str(RUNNER), str(target), "--solution", str(sneaky)],
                              capture_output=True, text=True)
        check(proc.returncode == 4 and hash_tree(target) != before,
              f"change detected, exit status 4 (got {proc.returncode})")
        runs.append({"run": "writes into exercise (temp copy)", "exit": proc.returncode})

        print("\n[8] interrupted run (SIGTERM) -> exit 130")
        slow = tmp / "slow.sql"
        slow.write_text("WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c WHERE x < 2000000000) "
                        "SELECT count(*) FROM c;\n")
        before = hash_tree(EXERCISE)
        proc = subprocess.Popen([sys.executable, str(RUNNER), str(EXERCISE), "--solution", str(slow)],
                                stdout=subprocess.PIPE, text=True)
        workdir = proc.stdout.readline().split(": ", 1)[-1].strip()
        proc.stdout.readline()  # "running sqlite3 ..."
        time.sleep(1)
        existed = os.path.isdir(workdir)
        proc.send_signal(signal.SIGTERM)
        proc.communicate(timeout=30)
        check(existed, "temporary folder existed while running")
        check(proc.returncode == 130, f"exit status 130 (got {proc.returncode})")
        check(not os.path.isdir(workdir), "temporary folder removed after the interrupt")
        check(hash_tree(EXERCISE) == before, "interrupted: real exercise files unchanged (SHA-256 before = after)")
        runs.append({"run": "interrupted (SIGTERM)", "exit": proc.returncode, "workdir_removed": not os.path.isdir(workdir)})

    print("\n[9] learner stub after all runs")
    check(learner_hashes(files) == stub_before, f"{files['solution'][0]} unchanged (same SHA-256)")

    print("\n[10] maintenance document (docs/maintenance/matching-brackets.md)")
    doc = DOC.read_text() if DOC.exists() else ""
    check(bool(doc), "matching-brackets.md exists")
    check("python3 tools/course_checks/r08-t009.py exercises/practice/matching-brackets" in doc, "gives the command")
    check("Python 3.10" in doc and "sqlite3" in doc, "lists the tool requirements")
    check(all(f"`{c}`" in doc for c in ("0", "1", "2", "3", "4", "130")), "documents every exit status")

    sqlite_version = subprocess.run(["sqlite3", "--version"], capture_output=True, text=True).stdout.strip()
    evidence = {"config": files, "enabled_cases": len(enabled), "runs": runs,
                "tools": {"sqlite3": sqlite_version, "python": platform.python_version(),
                          "platform": platform.platform()},
                "failures": failures}
    (EVIDENCE / "results.json").write_text(json.dumps(evidence, indent=2) + "\n")

    print(f"\nsqlite3 {sqlite_version.split()[0]} · python {platform.python_version()}")
    print("evidence saved to work/R08-T009/results.json")
    if failures:
        print(f"\nRESULT: FAIL ({len(failures)} check(s) failed)")
        return 1
    print(f"\nRESULT: PASS ({len(enabled)} cases executed on the reference, all checks passed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

    