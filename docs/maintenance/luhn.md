# Luhn: file roles and validation

Maintainer notes for `exercises/practice/luhn`.
Learners never see this file.

## File-role map

`.meta/config.json` declares four file roles. Every path is relative to the exercise folder.

| Role (`files.*`) | Path | What it is | How it is made |
|---|---|---|---|
| `solution` | `luhn.sql` | Learner stub: schema comment only, no solution | Hand-written; must stay unsolved |
| `test` | `luhn_test.sql` | Test script; the 22 test cases are written inside it | Hand-written |
| `example` | `.meta/example.sql` | Reference solution, used only to verify the tests | Hand-written |
| `editor` | `data.csv` | Input values shown read-only in the web editor and imported by the tests | **Generated** by `bin/generate_tests` from `.meta/template.data.j2` |

Other files in the folder are not declared in `config.json`:

| Path | What it is | How it is made |
|---|---|---|
| `test_setup.sql` | Read by `luhn_test.sql`: creates the table, runs `luhn.sql`, creates the `tests` table | Hand-written |
| `create_fixture.sql` | Read by `test_setup.sql`: creates table `luhn` and imports `data.csv` | Hand-written |
| `test_reporter.sql` | Read by `luhn_test.sql`: fills in failure messages, writes `output.json` | Hand-written |
| `.meta/tests.toml` | Which canonical cases are enabled (22, none disabled) | Synced with `configlet` |
| `.meta/template.data.j2` | Template that renders `data.csv` | Hand-written |
| `output.json`, `user_output.md` | Written by every test run | **Run artifacts**: not committed |

Regenerate `data.csv` after changing the template or `tests.toml` (needs the problem-specifications cache from `bin/fetch-configlet`):

```bash
python3 bin/generate_tests luhn
```

Do not edit `data.csv` by hand.

## How the tooling finds the files

`bin/verify-exercises` (CI) checks the reference like this:

| File | How it is found |
|---|---|
| Reference | Read from `config.json`: `.files.example[0]` → `.meta/example.sql` |
| Stub | **Not read from `config.json`.** Assumed to be `<slug>.sql` → `luhn.sql`; temporarily replaced by the reference |
| Test | **Not read from `config.json`.** `bin/verify-exercise-example` runs `<slug>_test.sql` → `luhn_test.sql` |

So `files.solution` and `files.test` must keep the names `luhn.sql` and `luhn_test.sql`. If they are renamed only in `config.json`, CI keeps using the old names.

## Validation

Check that every declared path is relative, has no `..`, stays inside the exercise folder and exists, and that the stub and test names match what `bin/verify-exercises` assumes:

```bash
python3 tools/course_checks/r08-t008.py exercises/practice/luhn
```

Expected last line: `CONFIG: VALID`. Exit code 1 means at least one problem, and each problem is printed with its reason (`missing`, `parent-traversal`, `outside-exercise`, `absolute`, `bad-config` or `name-mismatch`).

Run the tests against the reference without touching the stub:

```bash
bin/verify-exercises exercises/practice/luhn
```