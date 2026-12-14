#!/usr/bin/env python3
"""R08-T008 check: luhn file roles and config validation.

1. Reference passes every enabled case; learner stub still unsolved.
2. tools/course_checks/r08-t008.py accepts the real .meta/config.json.
3. The same checker rejects three deliberately broken metadata fixtures,
   each for its intended reason:
     missing reference, missing test, path outside the exercise.
4. docs/maintenance/luhn.md names the real paths and the generated files.
Everything runs in temporary copies; the real exercise files are never changed.
Run from the repository root:  python3 work/R08-T008/check.py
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
SLUG = "luhn"
EXERCISE = REPO / "exercises" / "practice" / SLUG
EVIDENCE = Path(__file__).resolve().parent
CHECKER = REPO / "tools" / "course_checks" / "r08-t008.py"
DOC = REPO / "docs" / "maintenance" / "luhn.md"

failures = []


def check(condition, message):
    print(("  PASS  " if condition else "  FAIL  ") + message)
    if not condition:
        failures.append(message)
    return condition


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_exercise(tmp):
    """Copy the exercise (dotfiles included) to tmp/exercises/practice/luhn and return it.
    A sibling exercise is copied too, so an outside path can point at a real file."""
    work = Path(tmp) / "exercises" / "practice" / SLUG
    shutil.copytree(EXERCISE, work)
    shutil.copytree(EXERCISE.parent / "two-fer", work.parent / "two-fer")
    return work


def run_tests(solution_sql, files):
    """Put solution_sql in a COPY of the exercise, run the tests, return (exit_code, stderr, results)."""
    with tempfile.TemporaryDirectory() as tmp:
        work = copy_exercise(tmp)
        (work / files["solution"][0]).write_text(solution_sql)
        with open(work / files["test"][0], "rb") as stdin:
            proc = subprocess.run(["sqlite3", "-bail"], stdin=stdin, cwd=work,
                                  capture_output=True, text=True)
        out = work / "output.json"
        results = json.loads(out.read_text()) if out.exists() else []
        return proc.returncode, proc.stderr.strip(), results


def run_checker(exercise):
    """Run the config checker on a folder, return (exit_code, report)."""
    with tempfile.TemporaryDirectory() as tmp:
        report_path = Path(tmp) / "report.json"
        proc = subprocess.run([sys.executable, str(CHECKER), str(exercise), "--json", str(report_path)],
                              capture_output=True, text=True)
        report = json.loads(report_path.read_text()) if report_path.exists() else {"problems": []}
        return proc.returncode, report


def fixture(name, break_it, expected):
    """Break a COPY of the exercise, run the checker, and check it fails for exactly the expected reason."""
    with tempfile.TemporaryDirectory() as tmp:
        work = copy_exercise(tmp)
        config_path = work / ".meta" / "config.json"
        config = json.loads(config_path.read_text())
        change = break_it(work, config["files"])
        config_path.write_text(json.dumps(config, indent=2) + "\n")
        code, report = run_checker(work)
    found = sorted((p["role"], p["path"], p["reason"]) for p in report["problems"])
    check(code == 1, f"{name}: checker exits 1 (got {code})")
    check(found == [expected], f"{name}: reason is {expected} (got {found})")
    return {"fixture": name, "change": change, "exit_code": code, "expected": list(expected),
            "problems": report["problems"]}


def main():
    print("R08-T008 check: luhn file roles and config validation\n")
    files = json.loads((EXERCISE / ".meta" / "config.json").read_text())["files"]
    solution_file, test_file, example_file = files["solution"][0], files["test"][0], files["example"][0]
    print(f"config.json -> solution={solution_file}  test={test_file}  example={example_file}  "
          f"editor={files.get('editor')}\n")
    stub_hash = sha256(EXERCISE / solution_file)
    config_hash = sha256(EXERCISE / ".meta" / "config.json")
    evidence = {"config": files}

    print("[1] tests.toml")
    toml = tomllib.loads((EXERCISE / ".meta" / "tests.toml").read_text())
    enabled = [u for u, v in toml.items() if v.get("include", True)]
    check(len(enabled) == 22, f"enabled cases: {len(enabled)} (expected 22)")

    print("\n[2] reference solution (example.sql)")
    code, err, results = run_tests((EXERCISE / example_file).read_text(), files)
    check(code == 0, f"sqlite3 exit code is 0 (got {code}) {err}")
    check(len(results) > 0, f"tests executed: {len(results)} (must not be zero)")
    check(len(results) == len(enabled), f"every enabled case executed ({len(results)} of {len(enabled)})")
    check(results and all(r["status"] == "pass" for r in results), "all cases pass")
    evidence["reference"] = {"passed": sum(r["status"] == "pass" for r in results), "total": len(results)}

    print("\n[3] learner stub")
    code, err, results = run_tests((EXERCISE / solution_file).read_text(), files)
    failed = [r for r in results if r["status"] != "pass"]
    check(len(failed) > 0, f"stub is still unsolved ({len(failed)} of {len(results)} cases fail)")
    check(sha256(EXERCISE / solution_file) == stub_hash, f"{solution_file} unchanged (same SHA-256)")

    print("\n[4] checker on the real config")
    check(CHECKER.exists(), "tools/course_checks/r08-t008.py exists")
    code, report = run_checker(EXERCISE)
    check(code == 0 and not report["problems"], f"real config is valid (exit {code}, {len(report['problems'])} problems)")
    roles = sorted({f["role"] for f in report.get("files", [])})
    check(roles == ["editor", "example", "solution", "test"], f"all four roles checked: {roles}")
    evidence["real_config"] = {"exit_code": code, "report": report}

    print("\n[5] checker on three broken fixtures (temporary copies)")

    def missing_reference(work, f):
        f["example"] = [".meta/missing-example.sql"]
        return "files.example -> .meta/missing-example.sql (no such file)"

    def missing_test(work, f):
        (work / f["test"][0]).unlink()
        return "luhn_test.sql deleted; config unchanged"

    def outside_exercise(work, f):
        f["example"] = ["../two-fer/.meta/example.sql"]
        return "files.example -> ../two-fer/.meta/example.sql (a real file in another exercise)"

    evidence["fixtures"] = [
        fixture("missing reference", missing_reference, ("example", ".meta/missing-example.sql", "missing")),
        fixture("missing test", missing_test, ("test", "luhn_test.sql", "missing")),
        fixture("outside exercise", outside_exercise,
                ("example", "../two-fer/.meta/example.sql", "parent-traversal")),
    ]
    check(sha256(EXERCISE / ".meta" / "config.json") == config_hash, "real config.json unchanged (same SHA-256)")

    print("\n[6] maintenance document (docs/maintenance/luhn.md)")
    doc = DOC.read_text() if DOC.exists() else ""
    check(bool(doc), "luhn.md exists")
    for path in (solution_file, test_file, example_file, "data.csv"):
        check(f"`{path}`" in doc, f"names the real path {path}")
    check("Generated" in doc and "template.data.j2" in doc, "marks data.csv as generated (from template.data.j2)")
    check("output.json" in doc and "not committed" in doc, "marks output.json / user_output.md as run artifacts")
    check("python3 tools/course_checks/r08-t008.py exercises/practice/luhn" in doc, "gives the validation command")

    sqlite_version = subprocess.run(["sqlite3", "--version"], capture_output=True, text=True).stdout.strip()
    evidence["tools"] = {"sqlite3": sqlite_version, "python": platform.python_version(),
                         "platform": platform.platform()}
    evidence["failures"] = failures
    (EVIDENCE / "results.json").write_text(json.dumps(evidence, indent=2) + "\n")

    print(f"\nsqlite3 {sqlite_version.split()[0]} · python {platform.python_version()}")
    print("evidence saved to work/R08-T008/results.json")
    if failures:
        print(f"\nRESULT: FAIL ({len(failures)} check(s) failed)")
        return 1
    print(f"\nRESULT: PASS ({len(enabled)} cases executed, real config valid, 3 broken fixtures rejected)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
    