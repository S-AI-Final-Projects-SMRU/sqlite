# Hints

## General

- Each `property` in the `results` table needs its own update; it can help to solve and test them one at a time.

## personalTopThree

- The top three is about **scores**, not **different values**.
  If the same score was achieved twice, it counts twice and can take two of the three places.
- A common mistake is to remove repeated scores before picking the top three.
  The "Personal top when there is a tie" test catches this.
- To check your solution, try a game whose scores are `40, 40`.
  The expected result is `40,40`, not `40`.
  With `40, 20, 40, 30` the expected result is `40,40,30`.
