# Hints

## Choosing an approach

The score is a binary number: each allergen is one binary digit.
Eggs is the 1s digit, peanuts the 2s digit, shellfish the 4s digit, and so on up to cats, the 128s digit.

### Worked example: score 34

| allergen | value | part of 34? |
| -------- | ----- | ----------- |
| eggs | 1 | no |
| peanuts | 2 | **yes** |
| shellfish | 4 | no |
| strawberries | 8 | no |
| tomatoes | 16 | no |
| chocolate | 32 | **yes** |
| pollen | 64 | no |
| cats | 128 | no |

34 = 32 + 2, so the list is `peanuts, chocolate`.
There is only one way to build each score, because every value is larger than all the smaller values added together.

### Two ways to read the digits

1. **Test each value.**
   Keep the eight values in a table and ask whether the score contains each one, using the bitwise AND operator `&`.
   For example, `34 & 2` is `2` (contained) and `34 & 4` is `0` (not contained).
   This is short and fast: one check per allergen. You need to know what `&` does.

2. **Halve the score.**
   Divide by 2 again and again; the remainder (0 or 1) at each step is the next digit, from eggs up to cats.
   34 → 17 remainder 0 (eggs: no), 17 → 8 remainder 1 (peanuts: yes), 8 → 4 remainder 0, 4 → 2 remainder 0, 2 → 1 remainder 0, 1 → 0 remainder 1 (chocolate: yes).
   This uses only division and remainder and shows why the score works,
   but it needs a recursive query with eight steps for every score, which is more work.

### Values of 256 and more

Either way, read only the first eight digits.
Parts of the score worth 256 or more are not listed allergens and must be ignored: 257 means just `eggs`.
A score with no listed allergens, such as `0` or `256`, has an empty list.