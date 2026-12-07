# reverse-string: cost of the reference

## In short
The reference (`.meta/example.sql`) takes O(n^2) time for an input of n characters:
doubling the length makes it about 4 times slower. For the exercise inputs
(at most 11 characters) this cost is far smaller than starting sqlite3.

## How it works
A recursive CTE peels off the last character again and again:
`robot` -> (`robo`, `t`) -> (`rob`, `o`) -> ... -> (``, `r`).
GROUP_CONCAT joins the peeled characters in that order: `tobor`.

## Input size
n = number of characters in `input`. Inputs are plain ASCII text like the test
words (the wide-character and grapheme cases are switched off in `tests.toml`).

## Work, counted exactly
Each step copies the characters that are left, so the CTE makes n + 1 rows and
copies n(n+1)/2 characters in total.

| n | rows | characters copied |
|---|---|---|
| 5 (`robot`) | 6 | 15 |
| 11 (`I'm hungry!`) | 12 | 66 |
| 8,000 | 8,001 | 32,004,000 |
| 16,000 | 16,001 | 128,008,000 |
| 32,000 | 32,001 | 512,016,000 |

Doubling n gives exactly 4 times the copies.

## Timing
Each output was checked to be the exact reverse before timing.
Time of the SQL statement only (`.timer on`), 5 runs per size, median.

| n | median | vs previous size |
|---|---|---|
| 8,000 | 82.6 ms | - |
| 16,000 | 324.8 ms | 3.9x |
| 32,000 | 1,072.6 ms | 3.3x |

## Algorithm vs startup
| What | median |
|---|---|
| Starting sqlite3 (no work) | 5.7 ms |
| Reversing `I'm hungry!` (longest test word) | 0.064 ms |

For test-sized inputs, process startup is about 90 times the algorithm's cost,
so timing the whole program would measure startup, not the algorithm.

## Limits of the conclusion
- Measured on one machine (Apple arm64, macOS, sqlite3 3.54.0, Python 3.14.6);
  the milliseconds will differ elsewhere. The ~4x growth is the result.
- Timings are noisy, so the exact character count above is the main evidence.
- Only ASCII text was measured.
- No speedup is claimed; the reference is unchanged apart from a comment.

## Verify
    python3 work/R08-T005/check.py