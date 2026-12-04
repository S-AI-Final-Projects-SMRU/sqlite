# sieve: how the tests are generated

## In short

`create_test_table.sql` and `data.csv` are **generated**, not written by hand.
To change a test, change the inputs below and regenerate. Do not edit the generated files directly.

## Inputs (what the generator reads)

| File | What it gives |
|---|---|
| `problem-specifications/exercises/sieve/canonical-data.json` | Every test case: UUID, description, input `limit`, expected primes |
| `exercises/practice/sieve/.meta/tests.toml` | Which UUIDs are included (all 5) |
| `exercises/practice/sieve/.meta/template.create_test_table.j2` | Shape of `create_test_table.sql` |
| `exercises/practice/sieve/.meta/template.data.j2` | Shape of `data.csv` |
| `bin/generate_tests` | The generator (Python + Jinja2) |

`problem-specifications` is not in this repo. The generator looks for it at
`~/.cache/exercism/configlet/problem-specifications` (`bin/configlet sync` downloads it,
or `git clone https://github.com/exercism/problem-specifications`).
Checked with problem-specifications commit `81954f9`.

## Outputs

| File | Generated from | Hand-maintained? |
|---|---|---|
| `create_test_table.sql` | `template.create_test_table.j2` | No (generated) |
| `data.csv` | `template.data.j2` | No (generated) |
| `sieve_test.sql`, `create_fixture.sql` | | Yes |
| `sieve.sql` (stub), `.meta/example.sql` (reference) | | Yes |

## Command

Run from the repository root:

    python3 bin/generate_tests sieve

Needs Python 3.11+ and `jinja2`.

## Case-to-output map

| UUID | Description | limit | Expected primes | `create_test_table.sql` line | `data.csv` row |
|---|---|---|---|---|---|
| `88529125-c4ce-43cc-bb36-1eb4ddd7b44f` | no primes under two | 1 | 0 (empty) | 21 | 1 |
| `4afe9474-c705-4477-9923-840e1024cc2b` | find first prime | 2 | 1 (`2`) | 27 | 2 |
| `974945d8-8cd9-4f00-9463-7d813c7f17b7` | find primes up to 10 | 10 | 4 (`2, 3, 5, 7`) | 33 | 3 |
| `2e2417b7-3f3a-452a-8594-b9af08af6d82` | limit is prime | 13 | 6 (`2, 3, 5, 7, 11, 13`) | 39 | 4 |
| `92102a05-4c7c-47de-9ed0-b7d5fcd00f21` | find primes up to 1000 | 1000 | 168 | 45 | 5 |

5 cases in `canonical-data.json` → 5 included in `tests.toml` → 5 in `create_test_table.sql` → 5 rows in `data.csv`. No case is dropped.

## Is the output the same every time?

Yes. The generator builds a `generated on <timestamp>` header, but the sieve templates do not use it,
so no timestamp is written. Two runs give byte-for-byte identical files, identical to the committed ones.

Note: issue #2 says no per-exercise Jinja template was found. Sieve does have two
(`template.create_test_table.j2`, `template.data.j2`).

## Verify

    python3 tools/course_checks/r08-t002.py
    