-- Alternative approach: read the score as a binary number by halving it.
-- Position 0 is eggs, 1 is peanuts, ... 7 is cats. Each halving step
-- moves to the next position; the remainder (rest % 2) says whether
-- that allergen is present. Only positions 0-7 are read, so parts of
-- the score worth 256 or more are ignored.
UPDATE allergies
SET
  result = (
    WITH RECURSIVE
      allergens (pos, item) AS (
        VALUES
          (0, 'eggs'),
          (1, 'peanuts'),
          (2, 'shellfish'),
          (3, 'strawberries'),
          (4, 'tomatoes'),
          (5, 'chocolate'),
          (6, 'pollen'),
          (7, 'cats')
      ),
      digits (pos, rest) AS (
        SELECT 0, allergies.score
        UNION ALL
        SELECT pos + 1, rest / 2 FROM digits WHERE pos < 7
      ),
      present (pos, item) AS (
        SELECT pos, item
        FROM digits JOIN allergens USING (pos)
        WHERE rest % 2 = 1
      )
    SELECT
      CASE allergies.task
        WHEN 'allergicTo' THEN
          CASE WHEN EXISTS (SELECT 1 FROM present WHERE present.item = allergies.item)
            THEN 'true' ELSE 'false' END
        ELSE COALESCE((SELECT group_concat(item, ', ' ORDER BY pos) FROM present), '')
      END
  );
  