# Hints

## How the data is stored

Each test is one row of the table `"rail-fence-cipher"`:

| Column | Holds |
|---|---|
| `property` | `'encode'` or `'decode'` |
| `msg` | The text to encode or decode (`TEXT`) |
| `rails` | The number of rails (`INTEGER`) |
| `result` | Empty at the start; your solution sets it |

A test passes when `result` is exactly the expected text, character for character.
The order in which you update the rows does not matter: each test finds its row by `property`, `msg` and `rails`.

## Walkthrough of the tests

Number the rails from the top. The zig-zag goes down to the bottom rail, then back up to the top, and repeats.

**Encode**: write the message along the zig-zag, then join the rails from top to bottom.

`EXERCISES` on 4 rails:

```text
E . . . . . S . .
. X . . . I . E .
. . E . C . . . S
. . . R . . . . .
```

The rails read `ES`, `XIE`, `ECS` and `R`, so the result is `ESXIEECSR`.
The message ends halfway down the zig-zag; that is fine.

**Decode**: first draw the zig-zag for a message of the same length to count how many characters each rail gets.
Cut the ciphertext into pieces of those sizes, put each piece on its rail, then read along the zig-zag.

`TEITELHDVLSNHDTISEIIEA` (22 characters) on 3 rails: the rails get 6, 11 and 5 characters, so the pieces are `TEITEL`, `HDVLSNHDTIS` and `EIIEA`.
Reading along the zig-zag gives `THEDEVILISINTHEDETAILS`.

| property | msg | rails | Characters per rail | result |
|---|---|---|---|---|
| encode | `XOXOXOXOXOXOXOXOXO` | 2 | 9, 9 | `XXXXXXXXXOOOOOOOOO` |
| encode | `WEAREDISCOVEREDFLEEATONCE` | 3 | 7, 12, 6 | `WECRLTEERDSOEEFEAOCAIVDEN` |
| encode | `EXERCISES` | 4 | 2, 3, 3, 1 | `ESXIEECSR` |
| decode | `TEITELHDVLSNHDTISEIIEA` | 3 | 6, 11, 5 | `THEDEVILISINTHEDETAILS` |
| decode | `EIEXMSMESAORIWSCE` | 5 | 3, 4, 4, 4, 2 | `EXERCISMISAWESOME` |
| decode | `133714114238148966225439541018335470986172518171757571896261` | 6 | 6, 12, 12, 12, 12, 6 | `112358132134558914423337761098715972584418167651094617711286` |

Digits are characters like any other: the last test moves them around without doing any arithmetic.

## What the tests do not specify

Every test message has at least 9 characters, uses only capital letters or digits, has no spaces, and uses between 2 and 6 rails, never more rails than characters.
No test uses the same `msg` and `rails` for both `encode` and `decode`.

So the exercise does not say what should happen for:

- 1 rail, 0 rails or a negative number of rails
- more rails than characters
- an empty message
- spaces, lowercase letters or punctuation (the example in the instructions has spaces, but no test does)

No test checks these inputs, so your solution does not need to handle them in any particular way.
