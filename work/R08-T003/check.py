#!/usr/bin/env python3
"""R08-T003 check: high-scores mutation test.

Everything runs in temporary copies; the real exercise files are never changed.
Run from the repository root:  python3 work/R08-T003/check.py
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
EXERCISE = REPO / "exercises" / "practice" / "high-scores"
EVIDENCE = Path(__file__).resolve().parent

TIE_TEST = "Personal top when there is a tie"
TIE_UUID = "e6465b6b-5a11-4936-bfe3-35241c4f4f16"

# The mutant: one change in the reference -> keep only DIFFERENT scores in the top three
ORIGINAL_TEXT = "CREATE TEMP TABLE reversed AS\nSELECT\n  scores.game_id,"
MUTANT_TEXT = "CREATE TEMP TABLE reversed AS\nSELECT DISTINCT\n  scores.game_id,"

failures = []


def check(condition, message):
    print(("  PASS  " if condition else "  FAIL  ") + message)
    if not condition:
        failures.append(message)
    return condition


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_tests(solution_sql, test_file, solution_file):
    """Copy the exercise to a temp folder, put solution_sql in the COPY,
    run the tests, return (exit_code, stderr, results)."""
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


def top_three(solution_sql, scores):
    """Run a solution on ONE small game and return its personalTopThree result."""
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "solution.sql").write_text(solution_sql)
        rows = ",".join(f"('g', {s})" for s in scores)
        setup = ('CREATE TABLE scores (game_id TEXT, score INT);'
                 'CREATE TABLE results (game_id TEXT, property TEXT, result TEXT);'
                 f"INSERT INTO scores VALUES {rows};"
                 "INSERT INTO results VALUES ('g', 'personalTopThree', '');")
        proc = subprocess.run(["sqlite3", "-bail", ":memory:", setup, ".read solution.sql",
                               "SELECT result FROM results;"],
                              cwd=tmp, capture_output=True, text=True)
        return proc.returncode, proc.stdout.strip()


def main():
    print("R08-T003 check: high-scores\n")
    files = json.loads((EXERCISE / ".meta" / "config.json").read_text())["files"]
    solution_file, test_file, example_file = files["solution"][0], files["test"][0], files["example"][0]
    print(f"config.json -> solution={solution_file}  test={test_file}  example={example_file}\n")
    stub_hash = sha256(EXERCISE / solution_file)
    reference = (EXERCISE / example_file).read_text()
    evidence = {"config": files}

    print("[1] tests.toml")
    toml = tomllib.loads((EXERCISE / ".meta" / "tests.toml").read_text())
    enabled = [u for u, v in toml.items() if v.get("include", True)]
    check(len(enabled) == 12, f"enabled cases: {len(enabled)} (expected 12)")
    check(TIE_UUID in enabled, f"tie test {TIE_UUID} is enabled")

    print("\n[2] reference solution (example.sql)")
    code, err, results = run_tests(reference, test_file, solution_file)
    check(code == 0, f"sqlite3 exit code is 0 (got {code}) {err}")
    check(len(results) > 0, f"tests executed: {len(results)} (must not be zero)")
    check(len(results) == len(enabled), f"every enabled case executed ({len(results)} of {len(enabled)})")
    check(results and all(r["status"] == "pass" for r in results), "all cases pass")
    evidence["reference"] = {"passed": sum(r["status"] == "pass" for r in results), "total": len(results)}

    print("\n[3] learner stub")
    code, err, results = run_tests((EXERCISE / solution_file).read_text(), test_file, solution_file)
    failed = [r for r in results if r["status"] != "pass"]
    check(len(failed) > 0, f"stub is still unsolved ({len(failed)} of {len(results)} cases fail)")

    print("\n[4] mutant: top three keeps only different scores")
    check(reference.count(ORIGINAL_TEXT) == 1, "the line to mutate appears exactly once in the reference")
    mutant = reference.replace(ORIGINAL_TEXT, MUTANT_TEXT)
    check("".join(mutant.split()) != "".join(reference.split()),
          "mutant is a real change, not only spaces or line breaks")
    code, err, results = run_tests(mutant, test_file, solution_file)
    failed = [r for r in results if r["status"] != "pass"]
    check(code == 0, f"mutant runs without SQL error (exit {code}) {err}")
    check(len(results) == len(enabled), f"every enabled case executed ({len(results)} of {len(enabled)})")
    check([r["name"] for r in failed] == [TIE_TEST],
          f"only '{TIE_TEST}' fails (failing: {[r['name'] for r in failed]})")
    for r in failed:
        print(f"        {r['message']}")
    evidence["mutant"] = {"change": "SELECT -> SELECT DISTINCT when building the sorted top-three list",
                          "passed": len(results) - len(failed), "total": len(results),
                          "failing": [{"name": r["name"], "message": r["message"]} for r in failed]}

    print("\n[5] smallest input: scores 40, 40")
    ref_code, ref_out = top_three(reference, [40, 40])
    mut_code, mut_out = top_three(mutant, [40, 40])
    check(ref_code == 0 and ref_out == "40,40", f"original gives '{ref_out}' (expected '40,40')")
    check(mut_code == 0 and mut_out != "40,40", f"mutant gives '{mut_out}' (wrong, so the mutant is caught)")
    evidence["smallest_input"] = {"scores": [40, 40], "expected": "40,40",
                                  "original": ref_out, "mutant": mut_out}

    print("\n[6] learner hint (.docs/hints.md)")
    hints_path = EXERCISE / ".docs" / "hints.md"
    hints = hints_path.read_text() if hints_path.exists() else ""
    check(bool(hints), "hints.md exists")
    check("40, 40" in hints, "hint gives the small test input '40, 40'")
    sql_words = ("SELECT", "GROUP_CONCAT", "ORDER BY", "UPDATE results")
    check(not any(w in hints for w in sql_words), "hint shows no SQL from the solution")

    print("\n[7] working tree")
    check(sha256(EXERCISE / solution_file) == stub_hash, f"{solution_file} unchanged (same SHA-256)")

    sqlite_version = subprocess.run(["sqlite3", "--version"], capture_output=True, text=True).stdout.strip()
    evidence["tools"] = {"sqlite3": sqlite_version, "python": platform.python_version(),
                         "platform": platform.platform()}
    evidence["failures"] = failures
    (EVIDENCE / "results.json").write_text(json.dumps(evidence, indent=2) + "\n")

    print(f"\nsqlite3 {sqlite_version.split()[0]} · python {platform.python_version()}")
    print("evidence saved to work/R08-T003/results.json")
    if failures:
        print(f"\nRESULT: FAIL ({len(failures)} check(s) failed)")
        return 1
    print(f"\nRESULT: PASS ({evidence['reference']['total']} cases executed, all checks passed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
    