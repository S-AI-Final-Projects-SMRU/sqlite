-- A triangle is valid when every side is longer than 0 and any two sides
-- together are at least as long as the third (see .docs/instructions.md).
-- Invalid side lengths are FALSE for every property.
-- After this step, result ISNULL means "valid triangle, not yet classified",
-- so the three updates below only classify valid triangles.
UPDATE triangle
SET
  result = FALSE
WHERE
  NOT (
    side_a > 0
    AND side_b > 0
    AND side_c > 0
    AND side_a + side_b >= side_c
    AND side_b + side_c >= side_a
    AND side_a + side_c >= side_b
  );

UPDATE triangle
SET
  result = (
    side_a = side_b
    AND side_a = side_c
  )
WHERE
  property = 'equilateral'
  AND result ISNULL;

UPDATE triangle
SET
  result = (
    side_a = side_b
    OR side_a = side_c
    OR side_b = side_c
  )
WHERE
  property = 'isosceles'
  AND result ISNULL;

UPDATE triangle
SET
  result = (
    side_a != side_b
    AND side_a != side_c
    AND side_b != side_c
  )
WHERE
  property = 'scalene'
  AND result ISNULL;
