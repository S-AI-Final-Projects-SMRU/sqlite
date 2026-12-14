# Matching Brackets: isolated test runner

Maintainer notes for `exercises/practice/matching-brackets`.
Learners never see this file.

## Command

Run the tests against the reference solution, from the repository root:

```bash
python3 tools/course_checks/r08-t009.py exercises/practice/matching-brackets
```

Expected last line: `matching-brackets: PASS (20 of 20 cases passed)`.

Options:

| Option | Meaning |
|---|---|
| `--solution FILE` | Test this SQL file instead of the reference (for example a draft fix) |
| `--only UUID ...` | Run only these test cases (UUIDs from `.meta/tests.toml`) |
| `--json OUT` | Also write the full report (counts, failures, exit code) as JSON |

## What it does

1. Reads `files.solution`, `files.test` and `files.example` from `.meta/config.json`.
2. Copies the whole exercise folder, including `.meta` and `.docs`, to a new temporary folder.
3. In the copy only, replaces the stub `matching-brackets.sql` with the solution to test (the reference `.meta/example.sql` by default).
4. Runs `sqlite3 -bail < matching-brackets_test.sql` in the copy and reads `output.json`: every case must have status `pass`; the sqlite3 exit status alone is not enough.
5. Removes the temporary folder, also after a failure, Ctrl+C or SIGTERM.
6. Hashes every file in the real exercise folder before and after the run; they must be identical.

The stub and the other files in the repository are never written to, so the exercise stays unsolved for learners.

## Exit status

| Code | Meaning |
|---|---|
| `0` | Every selected case ran and passed |
| `1` | At least one case failed; each failure is printed |
| `2` | Zero cases ran (for example `--only` with no matching UUID) |
| `3` | sqlite3 exited non-zero, `output.json` is missing or unreadable, or the config is bad |
| `4` | A file in the real exercise folder changed during the run |
| `130` | Interrupted (Ctrl+C or SIGTERM); the temporary folder is still removed |

## Requirements

| Tool | Why |
|---|---|
| Python 3.10 or newer | Runs the script (standard library only) |
| `sqlite3` command-line shell 3.33 or newer | Runs the tests; `.mode json` writes `output.json` |

No `jq`, `bash` or network access is needed.
