# Looker Studio v2: build guide

The new "Budget Management v2" report reads only BigQuery tables made for it
(`marts.rpt_*` plus a few `marts.mart_*`). Every number is already calculated, so the
report needs no blending and almost no calculated fields: you pick a table, drag fields.
Design background: `docs/technical-design.md` section 9.1.

Time: about an hour. You can build one page, check it, and continue later.

---

## 0. Before you start

The tables appear after the first nightly run that includes Phase 5 (or run the
"Deploy finpipe" workflow once). Check in BigQuery:

```sql
SELECT * FROM marts.rpt_kpi_month;
```

One row for the current month means you're ready.

## 1. Create the report and add the data sources

1. Open https://lookerstudio.google.com → **Blank report**.
2. In "Add data to report", choose **BigQuery** → **My projects** → `budget-manage-1` →
   dataset `marts` → table `rpt_kpi_month` → **Add** → **Add to report**.
3. Add the other tables the same way: menu **Resource → Manage added data sources →
   Add a data source → BigQuery → … → marts →** table.

| Data source (table in `marts`) | Used on page |
|---|---|
| `rpt_kpi_month` | 1 This Month |
| `mart_envelope_status_mtd` | 1 This Month |
| `rpt_budget_vs_actual` | 2 Budget vs Actual |
| `rpt_monthly_trend` | 3 Trends |
| `rpt_category_month` | 3 Trends |
| `mart_credit_monthly` | 4 Credit & Loans |
| `mart_loans_by_counterparty` | 4 Credit & Loans |
| `mart_sinking_funds` | 5 Goals & Funds |
| `rpt_transactions` | 6 Transactions |

4. For each data source: **Resource → Manage added data sources → Edit**:
   - **Data freshness**: 12 hours. The data changes once a night, and this avoids re-querying
     BigQuery on every page view.
   - Money fields (`spend`, `income`, `budgeted`, `actual`, `spent_mtd`, `amount`, …):
     Type **Number → Currency → Vietnamese Dong (₫)**.
   - Ratio fields (`pct_used`, `savings_rate`, `extra_share`, `budget_used_pct`,
     `projected_vs_budget`, `vs_prev_3m_pct`): Type **Number → Percent**. They are stored
     as fractions (0.69 = 69%).
   - `month_start`: Type **Date & Time → Year Month**.
5. Rename the report **Budget Management v2**. Theme: **Theme and layout → Constellation (dark)**
   or your current colors.

Keep the report **private** (Share → Restricted). It uses your own credentials to read
BigQuery, so anyone you share it with sees your finances.

## 2. Page 1: This Month

Purpose: one look tells you whether this month is on track.

| Widget | Data source | Setup |
|---|---|---|
| Header text | – | Text box: "This Month". Add a scorecard next to it with `month_label` (metric: Text → `month_label`, aggregation None) if you want the month shown. |
| Scorecard "Spent" | `rpt_kpi_month` | Metric `spend`. Compact numbers on. |
| Scorecard "Budget" | `rpt_kpi_month` | Metric `spend_budget`. |
| Gauge "Budget used" | `rpt_kpi_month` | Chart type **Gauge**. Metric `budget_used_pct`, axis max 1.2, ranges: 0–0.8 green, 0.8–1 orange, 1–1.2 red. |
| Scorecard "Projected month-end" | `rpt_kpi_month` | Metric `projected_spend`. Add a second scorecard with `projected_vs_budget` (Percent) under it. |
| Scorecard "Saved this month" | `rpt_kpi_month` | Metric `savings_rate` (Percent). |
| Scorecard "Extra (unplanned)" | `rpt_kpi_month` | Metric `extra_share` (Percent). Target from the analysis: under 15%. |
| Scorecard "vs last 3 months" | `rpt_kpi_month` | Metric `projected_vs_prev_3m` (Percent). Negative = spending less than usual. |
| Table "Envelopes" | `mart_envelope_status_mtd` | Dimensions `category`, `status`. Metrics `budgeted`, `spent_mtd`, `pct_used`, `projected_eom`, `safe_to_spend_per_day`. Sort `pct_used` descending. Style: `pct_used` **Bar**, show number. Conditional formatting: `status` equals `over` → red background; equals `warn` or `projected_over` → orange. |

Every widget on this page reads a one-month table, so the page needs no date range control.

## 3. Page 2: Budget vs Actual

| Widget | Data source | Setup |
|---|---|---|
| Pivot table with heatmap | `rpt_budget_vs_actual` | Row dimension `category`, column dimension `month_start` (Year Month), metric `pct_used` (Percent, aggregation Max). Style: **Heatmap**, color scale green (0) → red (1.2). Filter: `has_budget` = true. |
| Bar chart "This month" | `rpt_budget_vs_actual` | Dimension `category`, metrics `budgeted`, `actual`. Filter: `is_current_month` = true AND `has_budget` = true. |
| Table "Unbudgeted spending" | `rpt_budget_vs_actual` | Dimensions `month_start`, `category`, metric `actual`. Filter: `status` = `no budget`. Shows where an envelope is missing. |
| Drop-down control | `rpt_budget_vs_actual` | Control field `category`. |

## 4. Page 3: Trends

| Widget | Data source | Setup |
|---|---|---|
| Combo chart "Income vs spending" | `rpt_monthly_trend` | Dimension `month_start` (Year Month). Metrics: `fixed_spend` and `extra_spend` as **stacked bars**, `income` as **line**, `spend_3m_avg` as **line** (dashed). Sort by `month_start` ascending. |
| Line chart "Cumulative saved" | `rpt_monthly_trend` | Dimension `month_start`, metric `cumulative_net_saved`. |
| Column chart "Savings rate" | `rpt_monthly_trend` | Dimension `month_start`, metric `savings_rate` (Percent). Add a reference line at 0.2 (target). |
| Stacked column "By category" | `rpt_category_month` | Dimension `month_start`, breakdown dimension `category`, metric `spend`. |
| Table "This month vs usual" | `rpt_category_month` | Dimensions `category`, metrics `spend`, `avg_prev_3_months`, `vs_prev_3m_pct`. Filter: `month_start` = the current month (add a filter `month_label` equals the current month, or use a date range control on `month_start` set to "This month"). |
| Date range control | – | Default: last 12 months. |

For Looker Studio to apply the date range control, set each chart's **Date Range Dimension**
(chart **Setup** panel) to `month_start`.

## 5. Page 4: Credit & Loans

| Widget | Data source | Setup |
|---|---|---|
| Column chart "Card: bought vs paid" | `mart_credit_monthly` | Dimension `month_start`, metrics `purchased`, `paid`. |
| Line chart "Card balance owed" | `mart_credit_monthly` | Dimension `month_start`, metric `running_outstanding`. |
| Table "Loans" | `mart_loans_by_counterparty` | Dimension `counterparty`; metrics `lent`, `repaid_to_me`, `open_receivable`, `borrowed`, `repaid_by_me`, `open_payable`, `last_date`. Filter: exclude `counterparty` in `Momo PayLater`, `Cake` (pay-later purchases were logged as expenses, so their balances don't mean anything). |

## 6. Page 5: Goals & Funds

| Widget | Data source | Setup |
|---|---|---|
| Table "Sinking funds" | `mart_sinking_funds` | Dimensions `fund`, `currency`, `next_due_date`; metrics `payment_amount`, `payments_left`, `total_vnd`, `monthly_contribution_vnd`, `days_to_next_due`. Filter `is_active` = true. |
| Scorecard "Next payment in" | `mart_sinking_funds` | Metric `days_to_next_due` (aggregation Min). |

Fill `NEXT_DUE_DATE` and the emergency-fund target in the sheet's `Sinking_Funds` tab, and
these widgets update the next morning.

## 7. Page 6: Transactions

| Widget | Data source | Setup |
|---|---|---|
| Table | `rpt_transactions` | Dimensions `txn_date`, `account`, `transaction_type`, `spending_type`, `category`, `sub_category`, `note`, `is_regretted`. Metric `amount` (Sum). Sort `txn_date` descending. Rows per page 50. |
| Scorecard | `rpt_transactions` | Metric `spend_amount` (Sum): total spending for the current filters. |
| Date range control | – | Default "Last 30 days". Table **Date Range Dimension** = `txn_date`. |
| Drop-down controls | `rpt_transactions` | `category`, `account`, `spending_type`, `is_regretted`, `needs_review`. |
| Input box control | `rpt_transactions` | Field `note`, condition "Contains". Finds e.g. all entries with "Lam". |

## 8. Retire the old report

Your current report reads the old Ver1.1 tab with Flow-in/Flow-out, which counts loans,
card payments and transfers as income and spending. Once v2 works:

- Rename the old one "Budget Management v1 (archive)", or delete it.
- Before archiving it, delete the widget bound to the dead Universal Analytics source
  (the yellow warning banner).

## Cost

Each widget runs a small query when the page loads. The `rpt_*` tables are a few MB,
the 12-hour freshness setting caches results, and everything stays inside BigQuery's
1 TB/month free query tier.

## Changing what the pages show

The tables come from dbt models in `transformation/dbt/models/reporting/`. To add a
column, change the model; the nightly job rebuilds the tables, and Looker Studio picks the
new field up after **Resource → Manage added data sources → Edit → Refresh fields**.
