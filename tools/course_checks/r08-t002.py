#!/usr/bin/env python3
"""Regeneration round-trip check for a generated exercise (default: sieve).

Regenerates the exercise's generated test files with bin/generate_tests in TWO
fresh temporary copies of the repo, then checks:
  * both runs succeed,
  * run 1 == run 2 (byte for byte),
  * each run == the committed file,
  * no case is dropped: canonical-data UUIDs (included in tests.toml)
    == UUIDs in the generated create_test_table.sql, and data.csv has one row per case.

The working tree is never written to. Exit 0 = all good, 1 = any difference/failure.

Usage (from the repository root):
    python3 tools/course_checks/r08-t002.py [exercise-slug] [--json OUT]
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GENERATED = ["create_test_table.sql", "data.csv"]
UUID_RE = re.compile(r"'([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})'")


def specs_dir() -> Path:
    """Same lookup as bin/generate_tests."""
    cache = os.getenv("XDG_CACHE_HOME", os.getenv("HOME") + "/.cache")
    return Path(cache) / "exercism/configlet/problem-specifications"


def regenerate(slug: str) -> tuple[int, str, dict[str, bytes]]:
    """Copy bin/ and the exercise into a fresh temp repo, run the generator there,
    and return (exit_code, stderr, {generated file name: bytes})."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        shutil.copytree(REPO / "bin", root / "bin")
        rel = Path("exercises/practice") / slug
        shutil.copytree(REPO / rel, root / rel)  # includes .meta and .docs
        for name in GENERATED:  # delete the outputs so they must be recreated
            (root / rel / name).unlink(missing_ok=True)
        proc = subprocess.run([sys.executable, "bin/generate_tests", slug],
                              cwd=root, capture_output=True, text=True)
        out = {n: (root / rel / n).read_bytes() for n in GENERATED if (root / rel / n).exists()}
        return proc.returncode, proc.stderr.strip(), out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("slug", nargs="?", default="sieve")
    parser.add_argument("--json", help="write a JSON report here")
    args = parser.parse_args()

    exercise = REPO / "exercises/practice" / args.slug
    report = {"exercise": args.slug, "checks": []}
    failures = []

    def check(ok: bool, msg: str) -> bool:
        print(("  PASS  " if ok else "  FAIL  ") + msg)
        report["checks"].append({"ok": ok, "check": msg})
        if not ok:
            failures.append(msg)
        return ok

    print(f"Regeneration round trip: {args.slug}")
    specs = specs_dir()
    canonical_path = specs / "exercises" / args.slug / "canonical-data.json"
    if not check(canonical_path.exists(), f"problem-specifications found ({canonical_path})"):
        return finish(report, failures, args.json)
    spec_rev = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=specs,
                              capture_output=True, text=True).stdout.strip()
    report["problem_specifications_commit"] = spec_rev or "unknown"

    templates = sorted(p.name for p in (exercise / ".meta").glob("template.*.j2"))
    report["templates"] = templates
    check(bool(templates), f"per-exercise templates present: {', '.join(templates) or 'none'}")

    # Two independent regenerations
    runs = []
    for i in (1, 2):
        code, err, files = regenerate(args.slug)
        check(code == 0, f"run {i}: bin/generate_tests exit code 0 (got {code}) {err[-200:]}")
        check(sorted(files) == GENERATED, f"run {i}: produced {', '.join(sorted(files)) or 'nothing'}")
        runs.append(files)

    for name in GENERATED:
        a, b = runs[0].get(name), runs[1].get(name)
        committed = (exercise / name).read_bytes()
        check(a is not None and a == b, f"{name}: run 1 == run 2 (no timestamp or other difference)")
        check(a == committed, f"{name}: regenerated == committed file")

    # No case silently dropped
    toml = tomllib.loads((exercise / ".meta/tests.toml").read_text())
    included = {u for u, v in toml.items() if v.get("include", True)}
    canonical = json.loads(canonical_path.read_text())

    def walk(cases):
        for c in cases:
            yield from walk(c["cases"]) if "cases" in c else [c]

    canon_uuids = [c["uuid"] for c in walk(canonical["cases"])]
    expected = [u for u in canon_uuids if u in included]
    generated_sql = runs[0].get("create_test_table.sql", b"").decode()
    generated_uuids = UUID_RE.findall(generated_sql)
    csv_rows = [r for r in runs[0].get("data.csv", b"").decode().splitlines() if r.strip()]
    report["counts"] = {"canonical": len(canon_uuids), "included_in_tests_toml": len(included),
                        "in_create_test_table": len(generated_uuids), "data_csv_rows": len(csv_rows)}
    check(len(expected) > 0, f"cases to generate: {len(expected)} (must not be zero)")
    check(generated_uuids == expected,
          f"create_test_table.sql has all {len(expected)} included cases, in canonical order")
    check(len(csv_rows) == len(expected), f"data.csv has {len(csv_rows)} rows (one per case)")

    return finish(report, failures, args.json)


def finish(report, failures, out) -> int:
    report["result"] = "FAIL" if failures else "PASS"
    if out:
        Path(out).write_text(json.dumps(report, indent=2) + "\n")
    print(f"RESULT: {report['result']}" + (f" ({len(failures)} failed)" if failures else ""))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
