#!/usr/bin/env python3
"""R08-T002 check: sieve test-generation round trip.

All work happens in temporary copies; the real exercise files are never changed.
  1. Reads file paths from the exercise's .meta/config.json.
  2. Runs every test against the reference solution -> all must pass.
  3. Runs the tests against the learner stub -> it must still be unsolved.
  4. Runs tools/course_checks/r08-t002.py: regenerates the tests twice and
     compares them with each other and with the committed files.
  5. Checks the learner stub and generated files are byte-for-byte unchanged.
  6. Saves results and tool versions in work/R08-T002/.

Exit code 0 = every check passed. Exit code 1 = at least one check failed.

Run from the repository root:  python3 work/R08-T002/check.py
"""

import hashlib
import json
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXERCISE = REPO / "exercises" / "practice" / "sieve"
EVIDENCE = Path(__file__).resolve().parent
ROUND_TRIP = REPO / "tools" / "course_checks" / "r08-t002.py"

failures = []


def check(condition, message):
    print(("  PASS  " if condition else "  FAIL  ") + message)
    if not condition:
        failures.append(message)
    return condition


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_tests(solution_sql, test_file, solution_file):
    """Copy the exercise to a temp folder, put solution_sql into the COPY's
    solution file, run the tests, return (exit_code, stderr, results)."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "exercise"
        shutil.copytree(EXERCISE, work)
        (work / solution_file).write_text(solution_sql)
        with open(work / test_file, "rb") as stdin:
            proc = subprocess.run(["sqlite3", "-bail"], stdin=stdin, cwd=work,
                                  capture_output=True, text=True)
        out = work / "output.json"
        results = json.loads(out.read_text()) if out.exists() else []
        return proc.returncode, proc.stderr.strip(), results


def main():
    print("R08-T002 check: sieve\n")
    files = json.loads((EXERCISE / ".meta" / "config.json").read_text())["files"]
    solution_file, test_file, example_file = files["solution"][0], files["test"][0], files["example"][0]
    print(f"config.json -> solution={solution_file}  test={test_file}  example={example_file}\n")

    watched = [solution_file, "create_test_table.sql", "data.csv"]
    hashes_before = {f: sha256(EXERCISE / f) for f in watched}
    evidence = {"config": files}

    print("[1] reference solution (example.sql)")
    code, err, results = run_tests((EXERCISE / example_file).read_text(), test_file, solution_file)
    check(code == 0, f"sqlite3 exit code is 0 (got {code}) {err}")
    check(len(results) > 0, f"tests executed: {len(results)} (must not be zero)")
    check(len(results) == 5, f"all 5 cases from tests.toml executed (got {len(results)})")
    check(results and all(r["status"] == "pass" for r in results), f"all {len(results)} cases pass")
    evidence["reference"] = [{"description": r.get("description"), "status": r["status"],
                              "message": r["message"]} for r in results]

    print("\n[2] learner stub")
    code, err, results = run_tests((EXERCISE / solution_file).read_text(), test_file, solution_file)
    fails = [r for r in results if r["status"] != "pass"]
    check(len(fails) > 0, f"stub is still unsolved ({len(fails)} of {len(results)} cases fail)")

    print("\n[3] regeneration round trip (tools/course_checks/r08-t002.py)")
    report_path = EVIDENCE / "regeneration.json"
    proc = subprocess.run([sys.executable, str(ROUND_TRIP), "sieve", "--json", str(report_path)],
                          cwd=REPO, capture_output=True, text=True)
    print("\n".join("    " + line for line in proc.stdout.strip().splitlines()))
    check(proc.returncode == 0, f"round-trip check exit code 0 (got {proc.returncode})")

    print("\n[4] working tree")
    for f in watched:
        check(sha256(EXERCISE / f) == hashes_before[f], f"{f} unchanged (same SHA-256 before and after)")

    sqlite_version = subprocess.run(["sqlite3", "--version"], capture_output=True, text=True).stdout.strip()
    try:
        import jinja2
        jinja_version = jinja2.__version__
    except ImportError:
        jinja_version = "not installed"
    evidence["tools"] = {"sqlite3": sqlite_version, "python": platform.python_version(),
                         "jinja2": jinja_version, "platform": platform.platform()}
    evidence["failures"] = failures
    (EVIDENCE / "results.json").write_text(json.dumps(evidence, indent=2) + "\n")

    print(f"\nsqlite3 {sqlite_version.split()[0]} · python {platform.python_version()} · jinja2 {jinja_version}")
    print("evidence saved to work/R08-T002/results.json and work/R08-T002/regeneration.json")
    if failures:
        print(f"\nRESULT: FAIL ({len(failures)} check(s) failed)")
        return 1
    print(f"\nRESULT: PASS ({len(evidence['reference'])} cases executed, all checks passed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
