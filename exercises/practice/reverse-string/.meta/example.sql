-- Reverses `input` by peeling off its last character again and again.
-- Each recursive step turns (string, char) into
--   (string without its last character, that last character),
-- so the rows come out last character first and GROUP_CONCAT joins
-- them in that order. The first row's char is '' and adds nothing.
--
-- Cost for an input of n characters: n + 1 rows, and each step copies
-- the characters that are left, about n * (n + 1) / 2 character copies
-- in total, so O(n^2) time. Doubling the length takes about 4x as long
-- (see docs/maintenance/reverse-string.md). This is fine for the
-- exercise inputs, which are at most 11 characters.
UPDATE "reverse-string"
SET
  result = (
    WITH RECURSIVE
      reverse_char (string, char) AS (
        VALUES
          (input, '')
        UNION ALL
        SELECT
          SUBSTRING(string, 1, LENGTH(string) - 1),
          SUBSTRING(string, -1)
        FROM
          reverse_char
        WHERE
          string <> ''
      )
    SELECT
      GROUP_CONCAT(char, '')
    FROM
      reverse_char
  );
