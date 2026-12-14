#!/usr/bin/env python3
"""Isolated test runner for one exercise (default: matching-brackets).

Reads the solution/test/example paths from .meta/config.json, copies the whole
exercise (dotfiles included) to a temporary folder, puts the solution to test
(default: the reference, files.example[0]) in place of the stub IN THE COPY,
runs `sqlite3 -bail < <test file>` there and reads output.json.
The real exercise folder is never written to; its file hashes are compared
before and after the run. The temporary folder is always removed, also on a
failure or on Ctrl+C / SIGTERM.

Exit status:
  0  every selected case ran and passed
  1  at least one case failed (assertion failure)
  2  zero cases ran (for example, an empty --only selection)
  3  sqlite3 exited non-zero, output.json missing/unreadable, or bad config
  4  a file in the real exercise folder changed during the run
  130 interrupted (Ctrl+C or SIGTERM)

Usage (from the repository root):
    python3 tools/course_checks/r08-t009.py [exercise-dir] [--solution FILE]
                                            [--only UUID ...] [--json OUT]
"""

import argparse
import hashlib
import json
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_EXERCISE = REPO / "exercises" / "practice" / "matching-brackets"
REPORTER_LINE = ".read ./test_reporter.sql"


def hash_tree(folder: Path) -> dict:
    """SHA-256 of every file in the folder, keyed by relative path."""
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file()}


def on_sigterm(signum, frame):
    raise KeyboardInterrupt  # so the same clean-up path runs as for Ctrl+C


def run(exercise: Path, solution: Path | None, only: list[str] | None) -> dict:
    files = json.loads((exercise / ".meta" / "config.json").read_text())["files"]
    solution_file, test_file = files["solution"][0], files["test"][0]
    source = solution or exercise / files["example"][0]
    report = {"exercise": exercise.name, "solution_tested": str(source), "test_file": test_file,
              "selection": only, "executed": 0, "passed": 0, "failed": [], "sqlite3_exit": None}

    with tempfile.TemporaryDirectory(prefix="r08-t009-") as tmp:
        report["workdir"] = tmp
        print(f"workdir: {tmp}", flush=True)
        work = Path(tmp) / exercise.name
        shutil.copytree(exercise, work)  # copies dotfiles (.meta, .docs) too
        for leftover in ("output.json", "user_output.md"):
            (work / leftover).unlink(missing_ok=True)
        (work / solution_file).write_bytes(source.read_bytes())

        if only is not None:  # keep only the selected cases, in the COPY of the test file
            test_sql = (work / test_file).read_text()
            if REPORTER_LINE not in test_sql:
                report["error"] = f"cannot apply --only: '{REPORTER_LINE}' not found in {test_file}"
                return report
            # An empty selection must delete every case. (Not "uuid NOT IN (NULL)":
            # a comparison with NULL is never true, so that would delete nothing.)
            keep = ", ".join("'" + u.replace("'", "''") + "'" for u in only)
            delete = f"DELETE FROM tests WHERE uuid NOT IN ({keep});" if only else "DELETE FROM tests;"
            test_sql = test_sql.replace(REPORTER_LINE, f"{delete}\n{REPORTER_LINE}", 1)
            (work / test_file).write_text(test_sql)

        print("running sqlite3 ...", flush=True)
        with open(work / test_file, "rb") as stdin:
            proc = subprocess.run(["sqlite3", "-bail"], stdin=stdin, cwd=work,
                                  capture_output=True, text=True)
        report["sqlite3_exit"] = proc.returncode
        report["stderr"] = proc.stderr.strip()
        try:
            text = (work / "output.json").read_text()
            # sqlite3's JSON mode writes nothing at all (not "[]") when there are no rows
            results = json.loads(text) if text.strip() else []
        except (OSError, ValueError) as e:
            report["error"] = f"output.json missing or unreadable: {e}"
            return report

    report["executed"] = len(results)
    report["passed"] = sum(r["status"] == "pass" for r in results)
    report["failed"] = [{"name": r["name"], "message": r["message"]} for r in results if r["status"] != "pass"]
    return report


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("exercise", nargs="?", default=str(DEFAULT_EXERCISE))
    parser.add_argument("--solution", help="SQL file to test instead of the reference")
    parser.add_argument("--only", nargs="*", metavar="UUID", help="run only these test cases")
    parser.add_argument("--json", help="write the report as JSON here")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, on_sigterm)

    exercise = Path(args.exercise).resolve()
    before = hash_tree(exercise)
    try:
        report = run(exercise, Path(args.solution).resolve() if args.solution else None, args.only)
        interrupted = False
    except KeyboardInterrupt:
        report, interrupted = {"exercise": exercise.name, "interrupted": True}, True
    except (OSError, ValueError, KeyError, IndexError) as e:  # bad config or unreadable files
        report = {"exercise": exercise.name, "error": f"{type(e).__name__}: {e}", "sqlite3_exit": None}
        interrupted = False
    after = hash_tree(exercise)
    report["exercise_unchanged"] = before == after
    report["changed_files"] = sorted(k for k in before.keys() | after.keys() if before.get(k) != after.get(k))

    if interrupted:
        code, verdict = 130, "INTERRUPTED (temporary folder removed)"
    elif not report["exercise_unchanged"]:
        code, verdict = 4, f"EXERCISE CHANGED: {report['changed_files']}"
    elif report.get("error") or report["sqlite3_exit"] != 0:
        first_err = (report.get("stderr") or "").splitlines()[:1]
        code, verdict = 3, f"ERROR: sqlite3 exit {report['sqlite3_exit']} {report.get('error', '')} {' '.join(first_err)}"
    elif report["executed"] == 0:
        code, verdict = 2, "NO TESTS RAN (0 cases executed)"
    elif report["failed"]:
        code, verdict = 1, f"FAIL ({report['passed']} of {report['executed']} cases passed)"
        for f in report["failed"]:
            print(f"  failed: {f['name']}: {f['message']}")
    else:
        code, verdict = 0, f"PASS ({report['executed']} of {report['executed']} cases passed)"
    report["exit_code"] = code
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2) + "\n")
    print(f"{report['exercise']}: {verdict}")
    return code


if __name__ == "__main__":
    sys.exit(main())
    