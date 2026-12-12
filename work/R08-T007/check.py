#!/usr/bin/env python3
"""R08-T007 check: rotational-cipher SQLite hint (NULL starting row).

1. Reference passes every enabled case; learner stub still unsolved.
2. The construct the hint is about is really in the reference: the recursive
   CTE starts with a NULL row and removes it with `chr NOTNULL`.
3. Every ```sql micro-example in .docs/hints.md is run and its output must match
   the ```text block that follows it in the hint.
4. The pitfall is real for this exercise: replacing `NOTNULL` with `!= NULL`
   in a copy of the reference makes every case fail with a NULL result.
Everything runs in temporary copies; the real exercise files are never changed.
Run from the repository root:  python3 work/R08-T007/check.py
Exit code 0 = all checks passed, 1 = at least one check failed.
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
EXERCISE = REPO / "exercises" / "practice" / "rotational-cipher"
EVIDENCE = Path(__file__).resolve().parent
HINTS = EXERCISE / ".docs" / "hints.md"

# Expected outputs of the two micro-examples, in the order they appear in the hint
EXPECTED_EXAMPLES = ["'ab'", "NULL"]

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


def micro_examples(hints):
    """Return [(sql, expected_output)] for each ```sql block followed by a ```text block."""
    pattern = re.compile(r"```sql\n(.*?)```.*?```text\n(.*?)```", re.S)
    return [(sql.strip(), out.strip()) for sql, out in pattern.findall(hints)]


def main():
    print("R08-T007 check: rotational-cipher NULL hint\n")
    files = json.loads((EXERCISE / ".meta" / "config.json").read_text())["files"]
    solution_file, test_file, example_file = files["solution"][0], files["test"][0], files["example"][0]
    print(f"config.json -> solution={solution_file}  test={test_file}  example={example_file}\n")
    stub_hash = sha256(EXERCISE / solution_file)
    reference = (EXERCISE / example_file).read_text()
    evidence = {"config": files}

    print("[1] tests.toml")
    toml = tomllib.loads((EXERCISE / ".meta" / "tests.toml").read_text())
    enabled = [u for u, v in toml.items() if v.get("include", True)]
    check(len(enabled) == 10, f"enabled cases: {len(enabled)} (expected 10)")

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
    check(sha256(EXERCISE / solution_file) == stub_hash, f"{solution_file} unchanged (same SHA-256)")

    print("\n[4] the construct is really in the reference")
    check("(text, NULL, NULL)" in reference, "recursive CTE starts with a NULL row: (text, NULL, NULL)")
    check("chr NOTNULL" in reference, "the NULL row is removed with: WHERE chr NOTNULL")

    print("\n[5] micro-examples in hints.md")
    hints = HINTS.read_text() if HINTS.exists() else ""
    check(bool(hints), "hints.md exists")
    examples = micro_examples(hints)
    check(len(examples) == len(EXPECTED_EXAMPLES), f"hint has {len(examples)} sql+output examples (expected 2)")
    evidence["micro_examples"] = []
    for i, (sql, expected_in_hint) in enumerate(examples, 1):
        proc = subprocess.run(["sqlite3", "-bail", ":memory:", sql], capture_output=True, text=True)
        actual = proc.stdout.strip()
        check(proc.returncode == 0 and actual == expected_in_hint,
              f"example {i}: sqlite3 prints {actual!r}, hint says {expected_in_hint!r}")
        evidence["micro_examples"].append({"sql": sql, "hint_says": expected_in_hint, "sqlite3_prints": actual})
    check([out for _, out in examples] == EXPECTED_EXAMPLES,
          f"outputs are {EXPECTED_EXAMPLES} (NOTNULL keeps 'ab'; != NULL keeps nothing)")
    check("NOTNULL" in hints and "!= NULL" in hints, "hint names NOTNULL and the != NULL pitfall")
    check("sqlite.org" in hints, "hint links the SQLite language reference")
    check(not any(w in hints.upper() for w in ("UPDATE", "UNICODE(", "SUBSTR(")),
          "hint does not contain the full solution (no UPDATE, UNICODE, SUBSTR)")

    print("\n[6] the pitfall in this exercise: NOTNULL -> != NULL")
    pitfall = reference.replace("chr NOTNULL", "chr != NULL")
    code, err, results = run_tests(pitfall, test_file, solution_file)
    null_results = [r for r in results if "is <NULL>" in (r.get("message") or "")]
    check(code == 0 and results and all(r["status"] != "pass" for r in results),
          f"every case fails ({len(results) - sum(r['status'] == 'pass' for r in results)} of {len(results)})")
    check(len(null_results) == len(results) and results, f"every result is NULL ({len(null_results)} of {len(results)})")
    if results:
        print(f"        e.g. {results[0]['message']}")
    evidence["pitfall"] = {"change": "chr NOTNULL -> chr != NULL", "failed": len(results) - sum(
        r["status"] == "pass" for r in results), "total": len(results)}

    sqlite_version = subprocess.run(["sqlite3", "--version"], capture_output=True, text=True).stdout.strip()
    evidence["tools"] = {"sqlite3": sqlite_version, "python": platform.python_version(),
                         "platform": platform.platform()}
    evidence["failures"] = failures
    (EVIDENCE / "results.json").write_text(json.dumps(evidence, indent=2) + "\n")

    print(f"\nsqlite3 {sqlite_version.split()[0]} · python {platform.python_version()}")
    print("evidence saved to work/R08-T007/results.json")
    if failures:
        print(f"\nRESULT: FAIL ({len(failures)} check(s) failed)")
        return 1
    print(f"\nRESULT: PASS ({len(enabled)} cases executed, all checks passed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
    