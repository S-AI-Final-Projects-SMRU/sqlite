#!/usr/bin/env python3
"""R08-T010 check: rail-fence-cipher contract walkthrough (.docs/hints.md).

1. Reference passes every enabled case; learner stub still unsolved.
2. The decision table in hints.md has exactly the test inputs and expected
   results (read from create_test_table.sql), no more and no fewer.
3. Each expected result and each "characters per rail" count is re-computed
   with a small independent zig-zag written here, so the table follows from
   the specification, not only from the tests.
4. The facts the hint states about the tested inputs are true, and the hint
   adds no extra rule (errors, conversions, ordering) and no full solution.
5. Evidence only (not pass/fail): what the reference does on inputs the
   exercise does not specify.
Everything runs in temporary copies; the real exercise files are never changed.
Run from the repository root:  python3 work/R08-T010/check.py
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
EXERCISE = REPO / "exercises" / "practice" / "rail-fence-cipher"
EVIDENCE = Path(__file__).resolve().parent
HINTS = EXERCISE / ".docs" / "hints.md"
TABLE = 'CREATE TABLE "rail-fence-cipher" (property TEXT NOT NULL, msg TEXT NOT NULL, rails INTEGER NOT NULL, result text);'

failures = []


def check(condition, message):
    print(("  PASS  " if condition else "  FAIL  ") + message)
    if not condition:
        failures.append(message)
    return condition


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --- independent zig-zag (written from the instructions, not from example.sql) ---
def rail_of_each_position(length, rails):
    rail, step, out = 0, 1, []
    for _ in range(length):
        out.append(rail)
        if rail == 0:
            step = 1
        elif rail == rails - 1:
            step = -1
        rail += step
    return out


def per_rail(length, rails):
    z = rail_of_each_position(length, rails)
    return [z.count(r) for r in range(rails)]


def encode(msg, rails):
    z = rail_of_each_position(len(msg), rails)
    return "".join(msg[i] for r in range(rails) for i in range(len(msg)) if z[i] == r)


def decode(cipher, rails):
    z = rail_of_each_position(len(cipher), rails)
    order = [i for r in range(rails) for i in range(len(cipher)) if z[i] == r]
    plain = [""] * len(cipher)
    for ch, i in zip(cipher, order):
        plain[i] = ch
    return "".join(plain)


def run_tests(solution_sql, test_file, solution_file):
    """Copy the exercise to a temp folder, put solution_sql in the COPY,
    run the tests, return (exit_code, stderr, results)."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "exercise"
        shutil.copytree(EXERCISE, work)
        (work / solution_file).write_text(solution_sql)
        with open(work / test_file, "rb") as stdin:
            proc = subprocess.run(["sqlite3", "-bail"], stdin=stdin, cwd=work,
                                  capture_output=True, text=True, timeout=120)
        out = work / "output.json"
        results = json.loads(out.read_text()) if out.exists() else []
        return proc.returncode, proc.stderr.strip(), results


def test_cases():
    """The selected test inputs and outcomes, read by sqlite3 from create_test_table.sql."""
    proc = subprocess.run(["sqlite3", "-json", ":memory:", ".read create_test_table.sql",
                           "SELECT property, msg, rails, expected FROM tests ORDER BY rowid;"],
                          cwd=EXERCISE, capture_output=True, text=True)
    return [(r["property"], r["msg"], int(r["rails"]), r["expected"]) for r in json.loads(proc.stdout)]


def hint_table(hints):
    """Rows of the decision table: | encode/decode | `msg` | rails | counts | `result` |"""
    rows = []
    for line in hints.splitlines():
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if len(cells) == 5 and cells[0] in ("encode", "decode"):
            rows.append((cells[0], cells[1], int(cells[2]), [int(n) for n in cells[3].split(",")], cells[4]))
    return rows


def reference_on(reference_sql, property_, msg, rails):
    """Evidence only: run the reference on one unspecified input, with a time limit."""
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "reference.sql").write_text(reference_sql)
        quoted = msg.replace("'", "''")
        args = ["sqlite3", ":memory:", TABLE,
                f"INSERT INTO \"rail-fence-cipher\" VALUES ('{property_}', '{quoted}', {rails}, NULL);",
                ".read reference.sql", "SELECT quote(result) FROM \"rail-fence-cipher\";"]
        try:
            proc = subprocess.run(args, cwd=tmp, capture_output=True, text=True, timeout=5)
            return proc.stdout.strip() or proc.stderr.strip()
        except subprocess.TimeoutExpired:
            return "did not finish within 5 s"


def main():
    print("R08-T010 check: rail-fence-cipher contract walkthrough\n")
    files = json.loads((EXERCISE / ".meta" / "config.json").read_text())["files"]
    solution_file, test_file, example_file = files["solution"][0], files["test"][0], files["example"][0]
    print(f"config.json -> solution={solution_file}  test={test_file}  example={example_file}\n")
    stub_hash = sha256(EXERCISE / solution_file)
    reference = (EXERCISE / example_file).read_text()
    evidence = {"config": files}

    print("[1] tests.toml")
    toml = tomllib.loads((EXERCISE / ".meta" / "tests.toml").read_text())
    enabled = [u for u, v in toml.items() if v.get("include", True)]
    check(len(enabled) == 6, f"enabled cases: {len(enabled)} (expected 6)")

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

    print("\n[4] decision table in hints.md == the selected test cases")
    cases = test_cases()
    hints = HINTS.read_text() if HINTS.exists() else ""
    table = hint_table(hints)
    check(len(cases) == len(enabled), f"create_test_table.sql has {len(cases)} cases")
    check(sorted((p, m, r, e) for p, m, r, _, e in table) == sorted(cases),
          f"hint table rows ({len(table)}) have exactly the test inputs and expected results")
    evidence["cases"] = []
    for p, m, r, counts, result in table:
        recomputed = encode(m, r) if p == "encode" else decode(m, r)
        ok = check(recomputed == result and counts == per_rail(len(m), r),
                   f"{p} {m[:12]}{'...' if len(m) > 12 else ''} on {r} rails -> {result[:12]}"
                   f"{'...' if len(result) > 12 else ''} (per rail {counts}) follows from the zig-zag")
        evidence["cases"].append({"property": p, "msg": m, "rails": r, "expected": result,
                                  "recomputed": recomputed, "per_rail": counts, "ok": ok})

    print("\n[5] worked examples in the hint")
    check(all(s in hints for s in ("`ES`", "`XIE`", "`ECS`", "`R`", "`ESXIEECSR`")),
          "encode walkthrough: EXERCISES on 4 rails -> ES, XIE, ECS, R")
    sizes = per_rail(22, 3)
    pieces = ["TEITELHDVLSNHDTISEIIEA"[sum(sizes[:i]):sum(sizes[:i + 1])] for i in range(3)]
    check(all(f"`{p}`" in hints for p in pieces) and "6, 11 and 5" in hints,
          f"decode walkthrough: pieces {pieces} (sizes {sizes})")

    print("\n[6] statements about the tested inputs are true")
    msgs = [m for _, m, _, _ in cases]
    rails = [r for _, _, r, _ in cases]
    check(min(map(len, msgs)) >= 9, f"every test message has at least 9 characters (shortest: {min(map(len, msgs))})")
    check(all(re.fullmatch(r"[A-Z0-9]+", m) for m in msgs), "only capital letters or digits, no spaces")
    check(min(rails) == 2 and max(rails) == 6, f"rails between 2 and 6 ({min(rails)}..{max(rails)})")
    check(all(r <= len(m) for m, r in zip(msgs, rails)), "never more rails than characters")
    pairs = [(m, r) for _, m, r, _ in cases]
    check(len(pairs) == len(set(pairs)), "no msg + rails pair is used twice")

    print("\n[7] no extra rules, no full solution")
    check("What the tests do not specify" in hints, "has a section for unspecified behaviour")
    for topic in ("1 rail", "more rails than characters", "an empty message", "spaces"):
        check(topic in hints, f"names unspecified input: {topic}")
    rule_words = ("error", "raise", "exception", "must return", "should return", "convert", "upper(", "lower(")
    sql_words = ("UPDATE ", "WITH RECURSIVE", "JSON_", "GROUP_CONCAT")  # SQL keywords, matched in capitals
    found = [w for w in rule_words if w in hints.lower()] + [w.strip() for w in sql_words if w in hints]
    check(not found, f"no extra rule or SQL solution in the hint (found: {found})")

    print("\n[8] evidence only: reference on inputs the exercise does not specify")
    probes = [("encode", "HELLO", 1), ("encode", "HELLO", 9), ("encode", "HELLO", 0),
              ("encode", "WE ARE", 3), ("encode", "", 3)]
    evidence["unspecified"] = []
    for p, m, r in probes:
        out = reference_on(reference, p, m, r)
        print(f"        {p} {m!r} rails={r}: {out}")
        evidence["unspecified"].append({"property": p, "msg": m, "rails": r, "reference_result": out})

    sqlite_version = subprocess.run(["sqlite3", "--version"], capture_output=True, text=True).stdout.strip()
    evidence["tools"] = {"sqlite3": sqlite_version, "python": platform.python_version(),
                         "platform": platform.platform()}
    evidence["failures"] = failures
    (EVIDENCE / "results.json").write_text(json.dumps(evidence, indent=2) + "\n")

    print(f"\nsqlite3 {sqlite_version.split()[0]} · python {platform.python_version()}")
    print("evidence saved to work/R08-T010/results.json")
    if failures:
        print(f"\nRESULT: FAIL ({len(failures)} check(s) failed)")
        return 1
    print(f"\nRESULT: PASS ({len(enabled)} cases executed, decision table matches the tests)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
    