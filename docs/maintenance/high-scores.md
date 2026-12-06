# high-scores: mutation check

## In short
The test "Personal top when there is a tie" is the only test that catches code
which removes repeated scores before picking the top three.

## The rule (contract)
`personalTopThree` = the three highest **scores**, biggest first.
A score achieved twice counts twice.

## The mutant
Made in a temporary copy of `.meta/example.sql` (the real file is not changed).
One change: the top-three step keeps only **different** scores
(`SELECT` → `SELECT DISTINCT` when building the sorted list).
This changes behaviour, not just formatting.

## Result

| | Original | Mutant |
|---|---|---|
| Tests passed | 12 / 12 | 11 / 12 |
| Failing test | none | Personal top when there is a tie |

Rejecting test ID: `e6465b6b-5a11-4936-bfe3-35241c4f4f16`

| Input scores | Expected | Original gives | Mutant gives |
|---|---|---|---|
| `40, 20, 40, 30` (the tie test) | `40,40,30` | `40,40,30` | `40,30,20` |
| `40, 40` (smallest input) | `40,40` | `40,40` | `40` |

## Is a new test needed?
No. The existing tie test already rejects this mutant.

## Learner hint
Added to `exercises/practice/high-scores/.docs/hints.md`: it explains the rule
and gives the `40, 40` example, without showing the solution.

## Verify
    python3 work/R08-T003/check.py