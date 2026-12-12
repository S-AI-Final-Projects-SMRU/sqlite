#!/usr/bin/env python3
"""R08-T006 check: allergies, two approaches compared.

Approach A = the reference (.meta/example.sql): lookup table of values + bitwise AND.
Approach B = work/R08-T006/alternative.sql: halve the score, read each remainder.
Both must pass the same enabled tests. They are also compared on every score
0-1023 for every allergen and for the list, and both are timed.
Everything runs in temporary copies; the real exercise files are never changed.
Run from the repository root:  python3 work/R08-T006/check.py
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
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
EXERCISE = REPO / "exercises" / "practice" / "allergies"
EVIDENCE = Path(__file__).resolve().parent
ALTERNATIVE = EVIDENCE / "alternative.sql"

ALLERGENS = ["eggs", "peanuts", "shellfish", "strawberries", "tomatoes", "chocolate", "pollen", "cats"]
MAX_SCORE = 1023
SCHEMA = 'CREATE TABLE allergies (task TEXT, item TEXT, score INT NOT NULL, result TEXT);'
# Scores made only of ignored parts (256, 512, 768): the reference's list is NULL,
# the alternative's is ''. Not covered by any test; recorded, not hidden.
KNOWN_DIFFERENCE_SCORES = [256, 512, 768]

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


def run_all_inputs(solution_sql, timer=False):
    """Run a solution on every score 0..MAX_SCORE x every allergen, plus the list.
    Returns (exit_code, rows, statement seconds or None)."""
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "solution.sql").write_text(solution_sql)
        items = ",".join(f"('{a}')" for a in ALLERGENS)
        fill = (f"WITH RECURSIVE s(x) AS (SELECT 0 UNION ALL SELECT x + 1 FROM s WHERE x < {MAX_SCORE}), "
                f"i(name) AS (VALUES {items}) "
                "INSERT INTO allergies SELECT 'allergicTo', name, x, NULL FROM s, i "
                "UNION ALL SELECT 'list', '', x, NULL FROM s;")
        args = ["sqlite3", "-bail", "-csv", ":memory:", SCHEMA, fill]
        args += [".timer on", ".read solution.sql", ".timer off"] if timer else [".read solution.sql"]
        args += ["SELECT task, item, score, quote(result) FROM allergies ORDER BY rowid;"]
        proc = subprocess.run(args, cwd=tmp, capture_output=True, text=True)
        times = [float(t) for t in re.findall(r"Run Time: real ([0-9.]+)", proc.stdout)]
        rows = [r for r in proc.stdout.splitlines() if not r.startswith("Run Time")]
        return proc.returncode, rows, (sum(times) if times else None)


def main():
    print("R08-T006 check: allergies, two approaches\n")
    files = json.loads((EXERCISE / ".meta" / "config.json").read_text())["files"]
    solution_file, test_file, example_file = files["solution"][0], files["test"][0], files["example"][0]
    print(f"config.json -> solution={solution_file}  test={test_file}  example={example_file}\n")
    stub_hash = sha256(EXERCISE / solution_file)
    reference = (EXERCISE / example_file).read_text()
    alternative = ALTERNATIVE.read_text() if ALTERNATIVE.exists() else ""
    evidence = {"config": files}

    print("[1] tests.toml")
    toml = tomllib.loads((EXERCISE / ".meta" / "tests.toml").read_text())
    enabled = [u for u, v in toml.items() if v.get("include", True)]
    check(len(enabled) == 50, f"enabled cases: {len(enabled)} (expected 50)")

    for label, sql in (("A: reference (lookup table + &)", reference),
                       ("B: alternative (halving)", alternative)):
        print(f"\n[2] {label}")
        code, err, results = run_tests(sql, test_file, solution_file)
        check(code == 0, f"sqlite3 exit code is 0 (got {code}) {err}")
        check(len(results) > 0, f"tests executed: {len(results)} (must not be zero)")
        check(len(results) == len(enabled), f"every enabled case executed ({len(results)} of {len(enabled)})")
        check(results and all(r["status"] == "pass" for r in results), "all cases pass")
        evidence[label] = {"passed": sum(r["status"] == "pass" for r in results), "total": len(results)}

    print("\n[3] B is a genuinely different approach")
    check(bool(alternative), "work/R08-T006/alternative.sql exists")
    check("&" in reference and "&" not in alternative, "A uses bitwise AND (&); B does not")
    check("codes" in reference and "codes" not in alternative, "A stores a codes table; B stores no table")
    check("RECURSIVE" in alternative and "% 2" in alternative, "B halves the score in a recursive query (% 2)")

    print(f"\n[4] A vs B on every score 0-{MAX_SCORE} (each allergen + list)")
    code_a, rows_a, _ = run_all_inputs(reference)
    code_b, rows_b, _ = run_all_inputs(alternative)
    expected_rows = (MAX_SCORE + 1) * (len(ALLERGENS) + 1)
    check(code_a == 0 and code_b == 0 and len(rows_a) == len(rows_b) == expected_rows,
          f"both ran on all {expected_rows} inputs")
    differ = [(a, b) for a, b in zip(rows_a, rows_b) if a != b]
    differ_scores = sorted(int(a.split(",")[2]) for a, _ in differ)
    shown = differ_scores if len(differ_scores) <= 10 else differ_scores[:10] + ["..."]
    check(differ_scores == KNOWN_DIFFERENCE_SCORES,
          f"same answer on {expected_rows - len(differ)} inputs; differ on {len(differ)}: scores {shown} "
          f"(expected only the list for {KNOWN_DIFFERENCE_SCORES})")
    for a, b in differ[:5]:
        print(f"        A: {a}   B: {b}")
    evidence["comparison"] = {"inputs": expected_rows, "differences": [{"A": a, "B": b} for a, b in differ],
                              "note": "list for scores made only of ignored parts: A gives NULL, B gives ''"}

    print("\n[5] extra work (time for all inputs, median of 5)")
    times_a = [run_all_inputs(reference, timer=True)[2] for _ in range(5)]
    times_b = [run_all_inputs(alternative, timer=True)[2] for _ in range(5)]
    ok = all(t is not None for t in times_a + times_b)
    med_a = statistics.median(times_a) * 1000 if ok else 0
    med_b = statistics.median(times_b) * 1000 if ok else 0
    check(ok, f"A: {med_a:.2f} ms, B: {med_b:.2f} ms (B builds 8 rows per score)")
    evidence["timing_ms"] = {"A_median": round(med_a, 3), "B_median": round(med_b, 3), "runs": 5}

    print("\n[6] learner hint (.docs/hints.md)")
    hints_path = EXERCISE / ".docs" / "hints.md"
    hints = hints_path.read_text() if hints_path.exists() else ""
    check(bool(hints), "hints.md exists")
    check("34" in hints and "peanuts, chocolate" in hints, "hint has the worked example (34 -> peanuts, chocolate)")
    check("`&`" in hints and "remainder" in hints, "hint explains both approaches")
    check("more work" in hints and "fast" in hints, "hint states the trade-off")
    check(not any(w in hints for w in ("UPDATE", "SELECT", "RECURSIVE", "group_concat")),
          "hint shows no full SQL solution")

    print("\n[7] learner stub")
    code, err, results = run_tests((EXERCISE / solution_file).read_text(), test_file, solution_file)
    failed = [r for r in results if r["status"] != "pass"]
    check(len(failed) > 0, f"stub is still unsolved ({len(failed)} of {len(results)} cases fail)")
    check(sha256(EXERCISE / solution_file) == stub_hash, f"{solution_file} unchanged (same SHA-256)")

    sqlite_version = subprocess.run(["sqlite3", "--version"], capture_output=True, text=True).stdout.strip()
    evidence["tools"] = {"sqlite3": sqlite_version, "python": platform.python_version(),
                         "platform": platform.platform()}
    evidence["failures"] = failures
    (EVIDENCE / "results.json").write_text(json.dumps(evidence, indent=2) + "\n")

    print(f"\nsqlite3 {sqlite_version.split()[0]} · python {platform.python_version()}")
    print("evidence saved to work/R08-T006/results.json")
    if failures:
        print(f"\nRESULT: FAIL ({len(failures)} check(s) failed)")
        return 1
    print(f"\nRESULT: PASS ({len(enabled)} cases executed on both approaches, all checks passed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())