#!/usr/bin/env python3
"""Path/configuration checker for an exercise's .meta/config.json (default: luhn).

Reads the "files" object (it does not guess file names) and, for every declared
file, checks that the path:
  * is a relative path (not absolute)          -> reason "absolute"
  * has no ".." part (no parent traversal)     -> reason "parent-traversal"
  * resolves inside the exercise folder         -> reason "outside-exercise"
    (also catches symlinks that point out)
  * exists and is a file                        -> reason "missing"
It also checks the structure: solution, test and example must each be a
non-empty list of strings (reason "bad-config"), and that solution/test use the
names bin/verify-exercises assumes, <slug>.sql and <slug>_test.sql
(reason "name-mismatch"), because that script does not read them from config.

Nothing is written. Exit 0 = config valid, 1 = at least one problem.

Usage (from the repository root):
    python3 tools/course_checks/r08-t008.py [exercise-dir] [--json OUT]
"""

import argparse
import json
import sys
from pathlib import Path, PurePosixPath

REPO = Path(__file__).resolve().parents[2]
DEFAULT_EXERCISE = REPO / "exercises" / "practice" / "luhn"
REQUIRED_ROLES = ["solution", "test", "example"]
OPTIONAL_ROLES = ["editor"]


def check_config(exercise: Path) -> dict:
    """Return {"files": [...], "problems": [{"role", "path", "reason", "detail"}]}."""
    exercise = exercise.resolve()
    slug = exercise.name
    problems, checked = [], []

    def problem(role, path, reason, detail):
        problems.append({"role": role, "path": path, "reason": reason, "detail": detail})

    config_path = exercise / ".meta" / "config.json"
    try:
        files = json.loads(config_path.read_text())["files"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        problem("-", str(config_path), "bad-config", f"cannot read files object: {e}")
        return {"exercise": slug, "files": checked, "problems": problems}

    for role in REQUIRED_ROLES + [r for r in OPTIONAL_ROLES if r in files]:
        paths = files.get(role)
        if not isinstance(paths, list) or not paths or not all(isinstance(p, str) and p for p in paths):
            problem(role, repr(paths), "bad-config", "must be a non-empty list of file paths")
            continue
        for raw in paths:
            pure = PurePosixPath(raw)
            target = (exercise / raw).resolve()
            entry = {"role": role, "path": raw, "resolved": str(target)}
            checked.append(entry)
            if pure.is_absolute():
                problem(role, raw, "absolute", "path must be relative to the exercise folder")
            elif ".." in pure.parts:
                problem(role, raw, "parent-traversal", "path must not contain '..'")
            elif not target.is_relative_to(exercise):
                problem(role, raw, "outside-exercise", f"resolves to {target}")
            elif not target.is_file():
                problem(role, raw, "missing", "file does not exist")

    expected_names = {"solution": f"{slug}.sql", "test": f"{slug}_test.sql"}
    for role, name in expected_names.items():
        if isinstance(files.get(role), list) and files[role] and files[role][0] != name:
            problem(role, files[role][0], "name-mismatch",
                    f"bin/verify-exercises assumes {name} and does not read this path")

    return {"exercise": slug, "files": checked, "problems": problems}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("exercise", nargs="?", default=str(DEFAULT_EXERCISE))
    parser.add_argument("--json", help="write the report as JSON here")
    args = parser.parse_args()

    report = check_config(Path(args.exercise))
    bad = {(p["role"], p["path"]) for p in report["problems"]}
    print(f"config check: {report['exercise']}")
    for f in report["files"]:
        print(f"  {'FAIL' if (f['role'], f['path']) in bad else 'ok  '}  {f['role']:<9} {f['path']}")
    for p in report["problems"]:
        print(f"  problem: {p['role']} {p['path']!r}: {p['reason']} ({p['detail']})")
    if args.json:
        Path(args.json).write_text(json.dumps(report, indent=2) + "\n")
    print("CONFIG: VALID" if not report["problems"] else f"CONFIG: INVALID ({len(report['problems'])} problem(s))")
    return 0 if not report["problems"] else 1


if __name__ == "__main__":
    sys.exit(main())
    