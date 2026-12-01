#!/usr/bin/env python3
"""R08-T001 check: pascals-triangle canonical case rationale.

What it does (all in temporary copies; the real exercise files are never changed):
  1. Reads file paths from the exercise's .meta/config.json.
  2. Checks tests.toml still parses and records included/excluded counts.
  3. Runs every test against the reference solution -> all must pass.
  4. Runs the tests against the learner stub -> it must still be unsolved.
  5. Runs 3 deliberate mutants of the reference -> the named case must be the
     first to fail (this is the evidence behind each rationale).
  6. Checks the learner stub is byte-for-byte unchanged afterwards.
  7. Saves inputs, expected vs actual results and tool versions in work/R08-T001/.

Exit code 0 = every check passed. Exit code 1 = at least one check failed.

Run from the repository root:  python3 work/R08-T001/check.py
"""

import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXERCISE = REPO / "exercises" / "practice" / "pascals-triangle"
EVIDENCE = Path(__file__).resolve().parent

# The three cases this task explains: UUID -> test name
SELECTED = {
    "9920ce55-9629-46d5-85d6-4201f4a4234d": "zero rows",
    "70d643ce-a46d-4e93-af58-12d88dd01f21": "single row",
    "a6e5a2a2-fc9a-4b47-9f4f-ed9ad9fbe4bd": "two rows",
}

failures = []


def check(condition, message):
    """Record a pass/fail line; remember failures for the exit code."""
    print(("  PASS  " if condition else "  FAIL  ") + message)
    if not condition:
        failures.append(message)
    return condition


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_config():
    config = json.loads((EXERCISE / ".meta" / "config.json").read_text())
    files = config["files"]
    return files["solution"][0], files["test"][0], files["example"][0]


def run_tests(solution_sql, test_file, solution_file):
    """Copy the exercise (dotfiles included) to a temp folder, put
    `solution_sql` into the solution file of the COPY, run the tests,
    and return (exit_code, list_of_results)."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "exercise"
        shutil.copytree(EXERCISE, work)  # copytree includes .meta and .docs
        (work / solution_file).write_text(solution_sql)
        with open(work / test_file, "rb") as stdin:
            proc = subprocess.run(
                ["sqlite3", "-bail"], stdin=stdin, cwd=work,
                capture_output=True, text=True,
            )
        output = work / "output.json"
        results = json.loads(output.read_text()) if output.exists() else []
        return proc.returncode, proc.stderr.strip(), results


def summarise(results):
    return [{"name": r["name"], "status": r["status"], "message": r["message"]}
            for r in results]


def main():
    print("R08-T001 check: pascals-triangle\n")
    solution_file, test_file, example_file = load_config()
    print(f"config.json -> solution={solution_file}  test={test_file}  example={example_file}\n")

    reference = (EXERCISE / example_file).read_text()
    stub = (EXERCISE / solution_file).read_text()
    stub_hash_before = sha256(EXERCISE / solution_file)
    evidence = {"config": {"solution": solution_file, "test": test_file,
                           "example": example_file}}

    # --- 1. tests.toml ---------------------------------------------------
    print("[1] tests.toml")
    toml = tomllib.loads((EXERCISE / ".meta" / "tests.toml").read_text())
    included = [u for u, v in toml.items() if v.get("include", True)]
    excluded = [u for u, v in toml.items() if not v.get("include", True)]
    check(True, "tests.toml parses")
    check(len(included) == 8 and len(excluded) == 0,
          f"counts: {len(included)} included, {len(excluded)} excluded (expected 8 / 0, same as before)")
    for uuid, name in SELECTED.items():
        entry = toml.get(uuid, {})
        check(entry.get("description") == name and bool(entry.get("comment")),
              f"{name} ({uuid[:8]}) has a rationale comment")
    evidence["toml_counts"] = {"included": len(included), "excluded": len(excluded)}
    expected_names = {toml[u]["description"] for u in included}

    # --- 2. reference passes everything ------------------------------------
    print("\n[2] reference solution (example.sql)")
    code, stderr, results = run_tests(reference, test_file, solution_file)
    names = {r["name"] for r in results}
    check(code == 0, f"sqlite3 exit code is 0 (got {code}) {stderr}")
    check(len(results) > 0, f"tests executed: {len(results)} (must not be zero)")
    check(names == expected_names, "every enabled case in tests.toml was executed")
    check(all(r["status"] == "pass" for r in results),
          f"all {len(results)} cases pass")
    for name in SELECTED.values():
        status = next((r["status"] for r in results if r["name"] == name), "missing")
        check(status == "pass", f"selected case '{name}' passes")
    evidence["reference"] = summarise(results)

    # --- 3. stub is still unsolved -----------------------------------------
    print("\n[3] learner stub")
    code, stderr, results = run_tests(stub, test_file, solution_file)
    fails = [r["name"] for r in results if r["status"] != "pass"]
    check(len(fails) > 0, f"stub is still unsolved ({len(fails)} of {len(results)} cases fail)")
    evidence["stub"] = summarise(results)

    # --- 4. mutants: break one thing, the named case must catch it -----------
    print("\n[4] mutants (each breaks one rule on purpose)")
    second_update = [m.start() for m in re.finditer(r'^UPDATE "pascals-triangle"', reference, re.M)]
    mutants = [
        ("zero rows", "removed the UPDATE ... WHERE input = 0 fix",
         reference[:second_update[1]] if len(second_update) == 2 else None),
        ("single row", "loop stop changed from k < input to k <= input",
         reference.replace("k < input", "k <= input") if reference.count("k < input") == 1 else None),
        ("two rows", "row separator char(10) changed to ' | '",
         reference.replace("char(10)", "' | '") if reference.count("char(10)") == 1 else None),
    ]
    order = ["zero rows", "single row", "two rows", "three rows",
             "four rows", "five rows", "six rows", "ten rows"]
    evidence["mutants"] = []
    for case, change, mutant_sql in mutants:
        if not check(mutant_sql is not None, f"mutant for '{case}' could be built ({change})"):
            continue
        code, stderr, results = run_tests(mutant_sql, test_file, solution_file)
        status = {r["name"]: r for r in results}
        failed = [n for n in order if n in status and status[n]["status"] != "pass"]
        first = failed[0] if failed else None
        check(code == 0 and len(results) == len(expected_names),
              f"mutant run executed {len(results)} cases")
        check(first == case,
              f"'{change}' -> first failing case is '{first}' (expected '{case}')")
        evidence["mutants"].append({
            "case": case, "change": change, "first_failing_case": first,
            "actual_message": status.get(case, {}).get("message"),
            "results": summarise(results),
        })

    # --- 5. real files untouched -------------------------------------------
    print("\n[5] working tree")
    check(sha256(EXERCISE / solution_file) == stub_hash_before,
          "learner stub unchanged (same SHA-256 before and after)")

    # --- save evidence -----------------------------------------------------
    sqlite_version = subprocess.run(["sqlite3", "--version"], capture_output=True,
                                    text=True).stdout.strip()
    evidence["tools"] = {"sqlite3": sqlite_version, "python": platform.python_version(),
                         "platform": platform.platform()}
    evidence["failures"] = failures
    (EVIDENCE / "results.json").write_text(json.dumps(evidence, indent=2) + "\n")

    print(f"\nsqlite3 {sqlite_version.split()[0]} · python {platform.python_version()}")
    print(f"evidence saved to {(EVIDENCE / 'results.json').relative_to(REPO)}")
    if failures:
        print(f"\nRESULT: FAIL ({len(failures)} check(s) failed)")
        return 1
    print(f"\nRESULT: PASS ({len(evidence['reference'])} cases executed, all checks passed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
