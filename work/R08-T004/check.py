#!/usr/bin/env python3
"""R08-T004 check: triangle reference refactor (same behaviour, clearer code).

Compares the reference BEFORE the refactor (work/R08-T004/example_before.sql)
with the reference AFTER it (.meta/example.sql). Everything runs in temporary
copies; the real exercise files are never changed.
Run from the repository root:  python3 work/R08-T004/check.py
Exit code 0 = all checks passed, 1 = at least one check failed.
"""

import hashlib
import json
import platform
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXERCISE = REPO / "exercises" / "practice" / "triangle"
EVIDENCE = Path(__file__).resolve().parent
BEFORE = EVIDENCE / "example_before.sql"

# Extra inputs for the before/after comparison: every mix of these side lengths
GRID_VALUES = [-2, -1, 0, 0.5, 1, 1.5, 2, 3, 5]
PROPERTIES = ["equilateral", "isosceles", "scalene"]
SCHEMA = ("CREATE TABLE triangle (property TEXT NOT NULL, side_a REAL NOT NULL, "
          "side_b REAL NOT NULL, side_c REAL NOT NULL, result BOOLEAN);")

failures = []


def check(condition, message):
    print(("  PASS  " if condition else "  FAIL  ") + message)
    if not condition:
        failures.append(message)
    return condition


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_tests(solution_sql, test_file, solution_file):
    """Copy the exercise to a temp folder, put solution_sql in the COPY, run the
    tests. Returns (exit_code, stderr, test results, rows of the triangle table)."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "exercise"
        shutil.copytree(EXERCISE, work)
        (work / solution_file).write_text(solution_sql)
        with open(work / test_file, "rb") as stdin:
            proc = subprocess.run(["sqlite3", "-bail"], stdin=stdin, cwd=work,
                                  capture_output=True, text=True)
        out = work / "output.json"
        results = json.loads(out.read_text()) if out.exists() else []
        rows = subprocess.run(["sqlite3", "-bail", "-csv", ":memory:", ".read create_fixture.sql",
                               f".read {solution_file}",
                               "SELECT property, side_a, side_b, side_c, quote(result) "
                               "FROM triangle ORDER BY rowid;"],
                              cwd=work, capture_output=True, text=True).stdout.splitlines()
        return proc.returncode, proc.stderr.strip(), results, rows


def run_grid(solution_sql):
    """Run a solution on every combination of GRID_VALUES for each property."""
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "solution.sql").write_text(solution_sql)
        values = ",".join(f"({v})" for v in GRID_VALUES)
        props = ",".join(f"('{p}')" for p in PROPERTIES)
        fill = (f"WITH v(x) AS (VALUES {values}), p(name) AS (VALUES {props}) "
                "INSERT INTO triangle SELECT name, a.x, b.x, c.x, NULL FROM p, v a, v b, v c;")
        proc = subprocess.run(["sqlite3", "-bail", "-csv", ":memory:", SCHEMA, fill, ".read solution.sql",
                               "SELECT property, side_a, side_b, side_c, quote(result) "
                               "FROM triangle ORDER BY rowid;"],
                              cwd=tmp, capture_output=True, text=True)
        return proc.returncode, proc.stdout.splitlines()


def after_first_update(sql):
    """Everything from the 2nd UPDATE on = the 3 classify steps."""
    start = sql.find("UPDATE triangle", sql.find("UPDATE triangle") + 1)
    return sql[start:] if start > 0 else ""


def main():
    print("R08-T004 check: triangle refactor\n")
    files = json.loads((EXERCISE / ".meta" / "config.json").read_text())["files"]
    solution_file, test_file, example_file = files["solution"][0], files["test"][0], files["example"][0]
    print(f"config.json -> solution={solution_file}  test={test_file}  example={example_file}\n")
    watched = [solution_file, "create_test_table.sql", "data.csv"]
    hashes = {f: sha256(EXERCISE / f) for f in watched}
    after = (EXERCISE / example_file).read_text()
    before = BEFORE.read_text() if BEFORE.exists() else ""
    evidence = {"config": files}

    print("[1] tests.toml")
    toml = tomllib.loads((EXERCISE / ".meta" / "tests.toml").read_text())
    enabled = [u for u, v in toml.items() if v.get("include", True)]
    check(len(enabled) == 21, f"enabled cases: {len(enabled)} (expected 21)")

    print("\n[2] reference BEFORE the refactor")
    check(bool(before), "work/R08-T004/example_before.sql exists")
    code, err, before_results, before_rows = run_tests(before, test_file, solution_file)
    check(code == 0, f"sqlite3 exit code is 0 (got {code}) {err}")
    check(len(before_results) == len(enabled), f"tests executed: {len(before_results)} of {len(enabled)}")
    check(before_results and all(r["status"] == "pass" for r in before_results), "all cases pass")

    print("\n[3] reference AFTER the refactor (.meta/example.sql)")
    code, err, after_results, after_rows = run_tests(after, test_file, solution_file)
    check(code == 0, f"sqlite3 exit code is 0 (got {code}) {err}")
    check(len(after_results) > 0, f"tests executed: {len(after_results)} (must not be zero)")
    check(len(after_results) == len(enabled), f"every enabled case executed ({len(after_results)} of {len(enabled)})")
    check(after_results and all(r["status"] == "pass" for r in after_results), "all cases pass")

    print("\n[4] before vs after give the same results")
    check(len(after_rows) == len(enabled) and before_rows == after_rows,
          f"same result on all {len(after_rows)} test inputs")
    grid_before_code, grid_before = run_grid(before)
    grid_after_code, grid_after = run_grid(after)
    expected_grid = len(PROPERTIES) * len(GRID_VALUES) ** 3
    check(grid_before_code == 0 and grid_after_code == 0 and len(grid_after) == expected_grid,
          f"extra inputs ran: {len(grid_after)} of {expected_grid} (sides {GRID_VALUES})")
    differ = [(b, a) for b, a in zip(grid_before, grid_after) if b != a]
    check(not differ and grid_before == grid_after, f"same result on all {len(grid_after)} extra inputs")
    evidence["cases"] = [{"input": row.rsplit(",", 1)[0], "before": b_row.rsplit(",", 1)[1],
                          "after": row.rsplit(",", 1)[1]}
                         for row, b_row in zip(after_rows, before_rows)]
    evidence["extra_inputs"] = {"side_values": GRID_VALUES, "count": len(grid_after),
                                "differences": len(differ)}

    print("\n[5] the change is one scoped readability refactor")
    check(before != after, "example.sql was changed")
    rest_before, rest_after = after_first_update(before), after_first_update(after)
    check(rest_before == rest_after and rest_after != "",
          "only the first UPDATE (the validity check) changed; the 3 classify steps are identical")
    check('result ISNULL means "valid triangle, not yet classified"' in after,
          "comment explains the invariant (result ISNULL = valid, not yet classified)")
    check(after.count("UPDATE triangle") == before.count("UPDATE triangle") == 4,
          "still 4 UPDATE statements on the same table (no new table or dependency)")

    print("\n[6] learner stub and generated files")
    code, err, stub_results, _ = run_tests((EXERCISE / solution_file).read_text(), test_file, solution_file)
    stub_fail = [r for r in stub_results if r["status"] != "pass"]
    check(len(stub_fail) > 0, f"stub is still unsolved ({len(stub_fail)} of {len(stub_results)} cases fail)")
    for f in watched:
        check(sha256(EXERCISE / f) == hashes[f], f"{f} unchanged (same SHA-256)")

    sqlite_version = subprocess.run(["sqlite3", "--version"], capture_output=True, text=True).stdout.strip()
    evidence["tools"] = {"sqlite3": sqlite_version, "python": platform.python_version(),
                         "platform": platform.platform()}
    evidence["failures"] = failures
    (EVIDENCE / "results.json").write_text(json.dumps(evidence, indent=2) + "\n")

    print(f"\nsqlite3 {sqlite_version.split()[0]} · python {platform.python_version()}")
    print("evidence saved to work/R08-T004/results.json")
    if failures:
        print(f"\nRESULT: FAIL ({len(failures)} check(s) failed)")
        return 1
    print(f"\nRESULT: PASS ({len(after_results)} cases executed, all checks passed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())