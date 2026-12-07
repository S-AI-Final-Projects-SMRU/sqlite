#!/usr/bin/env python3
"""R08-T005 check: reverse-string reference cost study.

1. Checks the tests: reference passes all enabled cases, learner stub still unsolved.
2. Counts the work exactly: rows made and characters copied by the recursive step.
3. Times the algorithm on 3 input sizes (5 runs each, median), measuring only the
   SQL statement (sqlite3 .timer), and measures process startup separately.
Correctness is checked before anything is timed. Everything runs in temporary
copies; the real exercise files are never changed.
Run from the repository root:  python3 work/R08-T005/check.py
Exit code 0 = all checks passed, 1 = at least one check failed.
"""

import hashlib
import json
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXERCISE = REPO / "exercises" / "practice" / "reverse-string"
EVIDENCE = Path(__file__).resolve().parent

SIZES = [8000, 16000, 32000]  # input size n = number of characters
REPEATS = 5
# Valid input: plain ASCII text like the test words (wide characters are excluded in tests.toml)
TEXT = "I'm hungry! The robot put the racecar in the drawer. "
SCHEMA = 'CREATE TABLE "reverse-string" (input TEXT NOT NULL, result TEXT);'

failures = []


def check(condition, message):
    print(("  PASS  " if condition else "  FAIL  ") + message)
    if not condition:
        failures.append(message)
    return condition


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_input(n):
    return (TEXT * (n // len(TEXT) + 1))[:n]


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


def run_one(solution_sql, text, timer=False):
    """Run a solution on ONE input in a fresh sqlite3 process.
    Returns (exit_code, result, statement seconds or None)."""
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "solution.sql").write_text(solution_sql)
        (Path(tmp) / "input.txt").write_text(text)
        args = ["sqlite3", "-bail", ":memory:", SCHEMA,
                "INSERT INTO \"reverse-string\" VALUES (CAST(readfile('input.txt') AS TEXT), NULL);"]
        args += [".timer on", ".read solution.sql", ".timer off"] if timer else [".read solution.sql"]
        args += ['SELECT result FROM "reverse-string";']
        proc = subprocess.run(args, cwd=tmp, capture_output=True, text=True)
        times = [float(t) for t in re.findall(r"Run Time: real ([0-9.]+)", proc.stdout)]
        result = re.sub(r"Run Time: real .*\n?", "", proc.stdout)
        result = result[:-1] if result.endswith("\n") else result
        return proc.returncode, result, (times[0] if len(times) == 1 else None)


def main():
    print("R08-T005 check: reverse-string cost\n")
    files = json.loads((EXERCISE / ".meta" / "config.json").read_text())["files"]
    solution_file, test_file, example_file = files["solution"][0], files["test"][0], files["example"][0]
    print(f"config.json -> solution={solution_file}  test={test_file}  example={example_file}\n")
    stub_hash = sha256(EXERCISE / solution_file)
    reference = (EXERCISE / example_file).read_text()
    evidence = {"config": files}

    print("[1] tests.toml")
    toml = tomllib.loads((EXERCISE / ".meta" / "tests.toml").read_text())
    enabled = [u for u, v in toml.items() if v.get("include", True)]
    check(len(enabled) == 6, f"enabled cases: {len(enabled)} of {len(toml)} (wide-character cases are off)")

    print("\n[2] reference solution (example.sql)")
    code, err, results = run_tests(reference, test_file, solution_file)
    check(code == 0, f"sqlite3 exit code is 0 (got {code}) {err}")
    check(len(results) > 0, f"tests executed: {len(results)} (must not be zero)")
    check(len(results) == len(enabled), f"every enabled case executed ({len(results)} of {len(enabled)})")
    check(results and all(r["status"] == "pass" for r in results), "all cases pass")
    check("O(n^2)" in reference, "example.sql has the cost comment (O(n^2))")

    print("\n[3] learner stub")
    code, err, results = run_tests((EXERCISE / solution_file).read_text(), test_file, solution_file)
    failed = [r for r in results if r["status"] != "pass"]
    check(len(failed) > 0, f"stub is still unsolved ({len(failed)} of {len(results)} cases fail)")

    print("\n[4] correctness BEFORE timing")
    for n in SIZES:
        text = make_input(n)
        code, result, _ = run_one(reference, text)
        check(code == 0 and len(text) == n and result == text[::-1],
              f"n={n}: output is the exact reverse of the input")

    print("\n[5] work done, counted exactly (rows made, characters copied)")
    counter = reference.replace("GROUP_CONCAT(char, '')", "COUNT(*) || ',' || SUM(LENGTH(string))")
    check(counter != reference, "counting copy made (same recursion, counts instead of joining)")
    evidence["operations"] = []
    for n in [5, 11] + SIZES:
        code, out, _ = run_one(counter, make_input(n))
        rows, copied = (int(x) for x in out.split(",")) if code == 0 and "," in out else (-1, -1)
        check(rows == n + 1 and copied == n * (n + 1) // 2,
              f"n={n}: {rows} rows (n + 1), {copied} characters copied (n(n+1)/2)")
        evidence["operations"].append({"n": n, "rows": rows, "characters_copied": copied})

    print(f"\n[6] timing: {len(SIZES)} sizes x {REPEATS} runs, median (SQL statement only)")
    startup = []
    for _ in range(REPEATS):
        t0 = time.perf_counter()
        subprocess.run(["sqlite3", ":memory:", "SELECT 1;"], capture_output=True)
        startup.append(time.perf_counter() - t0)
    startup_ms = statistics.median(startup) * 1000
    test_word_ms = statistics.median(run_one(reference, "I'm hungry!", timer=True)[2] or 0
                                     for _ in range(REPEATS)) * 1000
    print(f"        sqlite3 process startup: median {startup_ms:.2f} ms (NOT part of the algorithm)")
    print(f"        longest test word (11 chars): median {test_word_ms:.3f} ms")
    check(test_word_ms < startup_ms, "for test-sized input, startup costs more than the algorithm")

    timings = []
    for n in SIZES:
        text = make_input(n)
        runs = [run_one(reference, text, timer=True) for _ in range(REPEATS)]
        ok = all(code == 0 and res == text[::-1] and t is not None for code, res, t in runs)
        median_ms = statistics.median(t for _, _, t in runs if t is not None) * 1000 if ok else 0
        timings.append({"n": n, "runs_ms": [round(t * 1000, 3) for _, _, t in runs if t is not None],
                        "median_ms": round(median_ms, 3)})
        check(ok and len(runs) == REPEATS, f"n={n}: {REPEATS} correct runs, median {median_ms:.2f} ms")
    for before, after in zip(timings, timings[1:]):
        ratio = after["median_ms"] / before["median_ms"] if before["median_ms"] else 0
        after["ratio_vs_previous"] = round(ratio, 2)
        print(f"        n {before['n']} -> {after['n']} (2x longer): {ratio:.2f}x slower")
    check(all(a["median_ms"] > b["median_ms"] for b, a in zip(timings, timings[1:])),
          "time grows with input size")
    evidence["timing"] = {"startup_median_ms": round(startup_ms, 3),
                          "test_word_median_ms": round(test_word_ms, 3),
                          "sizes": timings, "repeats": REPEATS}

    print("\n[7] working tree")
    check(sha256(EXERCISE / solution_file) == stub_hash, f"{solution_file} unchanged (same SHA-256)")

    sqlite_version = subprocess.run(["sqlite3", "--version"], capture_output=True, text=True).stdout.strip()
    evidence["tools"] = {"sqlite3": sqlite_version, "python": platform.python_version(),
                         "platform": platform.platform(), "machine": platform.machine()}
    evidence["failures"] = failures
    (EVIDENCE / "results.json").write_text(json.dumps(evidence, indent=2) + "\n")

    print(f"\nsqlite3 {sqlite_version.split()[0]} · python {platform.python_version()}")
    print("evidence saved to work/R08-T005/results.json")
    if failures:
        print(f"\nRESULT: FAIL ({len(failures)} check(s) failed)")
        return 1
    print(f"\nRESULT: PASS ({len(enabled)} cases executed, all checks passed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())