# Hints

## SQLite: a NULL starting row

A common way to walk through `text` one character at a time is a recursive CTE.
Its first row has no character yet, so it uses `NULL` to mean "nothing here", and that row must be removed before the characters are joined back together.

To test for `NULL`, use `IS NULL` / `IS NOT NULL` (or the shorter `ISNULL` / `NOTNULL`).
A comparison such as `= NULL` or `!= NULL` is never true: comparing anything with `NULL` gives `NULL` ("unknown"), so the row is never kept.

### Example: removing the NULL row

```sql
WITH letters (chr) AS (VALUES (NULL), ('a'), ('b'))
SELECT quote(group_concat(chr, '')) FROM letters WHERE chr NOTNULL;
```

Output:

```text
'ab'
```

### Pitfall: `!= NULL` keeps nothing

```sql
WITH letters (chr) AS (VALUES (NULL), ('a'), ('b'))
SELECT quote(group_concat(chr, '')) FROM letters WHERE chr != NULL;
```

Output:

```text
NULL
```

No row passes the filter, so there is nothing to join and the whole result is `NULL` instead of `'ab'`.
In this exercise that would make every result `NULL`.

Leaving the `NULL` row in is not safe either: `char(NULL)` is not `NULL` but a string holding one zero character, which would end up at the start of every result.

See [NULL handling in SQLite](https://www.sqlite.org/nulls.html) and the `IS`, `ISNULL` and `NOTNULL` operators in [SQL expressions](https://www.sqlite.org/lang_expr.html).
