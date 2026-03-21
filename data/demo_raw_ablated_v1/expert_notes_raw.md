# SQL Notes (Ablated)

- Start with the table / row / column mental model.
- `SELECT ... FROM` is the base query shape.
- `WHERE` filters rows before sorting or limiting.
- `ORDER BY` controls presentation order.
- `LIMIT` is often taught with ordering, but some examples in the pack omit the explicit dependency.
- `COUNT`, `SUM`, and `AVG` summarize one-table data.
- `GROUP BY` is introduced, but the notes only partially explain when it depends on aggregates and grouped columns.
- Common trouble spot: learners try to select a non-grouped column alongside aggregated output.
