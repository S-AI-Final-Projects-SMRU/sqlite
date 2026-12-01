# pascals-triangle: canonical case rationale

Source: `exercises/practice/pascals-triangle/.meta/tests.toml`
Reference: `exercises/practice/pascals-triangle/.meta/example.sql`

## Case counts

| | Before | After |
|---|---|---|
| Included | 8 | 8 |
| Excluded | 0 | 0 |

No inclusion was changed. Only `comment` keys were added to three cases.

## Selected cases

| UUID | Test | Input | Expected | Why it exists | SQLite part it checks |
|---|---|---|---|---|---|
| `9920ce55-9629-46d5-85d6-4201f4a4234d` | zero rows | 0 | empty | 0 rows must give nothing. Catches code whose loop always starts at 1 and gives `1`. | The recursive CTE `counter` always produces its first row (`SELECT 1`), so the separate `UPDATE ... SET result = '' WHERE input = 0` is needed. |
| `70d643ce-a46d-4e93-af58-12d88dd01f21` | single row | 1 | `1` | 1 row must give only `1`. Catches code that counts one step too far. | The stop condition `WHERE k < input` in the recursive CTE `counter`. |
| `a6e5a2a2-fc9a-4b47-9f4f-ed9ad9fbe4bd` | two rows | 2 | `1` new line `1 1` | First case with two rows. Catches code that joins rows wrongly. | `group_concat(..., char(10))` joins rows with a new line. |

## How each reason was checked

Each rule was broken on purpose in a temporary copy of the reference. The tests were then run with `sqlite3 -bail < pascals-triangle_test.sql`.

| Change made in the copy | First test to fail | Wrong output |
|---|---|---|
| Removed `UPDATE ... WHERE input = 0` | zero rows | `1` instead of empty |
| `k < input` changed to `k <= input` | single row | `1` / `1 1` instead of `1` |
| `char(10)` changed to `' \| '` | two rows | `1 \| 1 1` instead of `1` / `1 1` |

With the unchanged reference, all 8 cases pass.

## Reproduce

    python3 work/R08-T001/check.py