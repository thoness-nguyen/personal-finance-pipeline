# 4. Dashboard as code (Streamlit) rather than a hand-built report

**Status:** accepted

**Context.** Looker Studio has no API for editing report content, so a report built there
cannot be reviewed, tested or rebuilt from the repository.

**Decision.** The main dashboard is a Streamlit app on Cloud Run reading `marts.rpt_*` tables
(one per page), with Google sign-in limited to one account. A Looker Studio guide remains for
anyone who prefers it (`docs/looker-studio-v2.md`).

**Consequences.** Every page is rendered headless in CI on synthetic data; numbers are
checked. The `rpt_*` tables keep business logic in dbt, so either front end shows the same
figures.
