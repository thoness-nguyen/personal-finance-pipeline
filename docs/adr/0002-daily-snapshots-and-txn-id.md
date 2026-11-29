# 2. Immutable daily snapshots and a TXN_ID per row

**Status:** accepted

**Context.** v1 appended sheet rows to one CSV and de-duplicated on content. Editing an amount
created a second row (double counting); deleted rows never disappeared; two identical coffees
on one day collapsed into one.

**Decision.** Each run stores a full, never-modified snapshot of every tab in GCS
(`raw/<tab>/dt=YYYY-MM-DD/`) and replaces that day's BigQuery partition. Every sheet row has a
stable `TXN_ID`, stamped by Apps Script or the bot; staging reads the latest snapshot.

**Why.** The sheet is small, so a full snapshot is cheap, and edits and deletes become correct
by construction. History is kept for audit.

**Consequences.** Never edit a `TXN_ID`. Validation runs per snapshot: errors reject a row,
warnings load it and report it.
