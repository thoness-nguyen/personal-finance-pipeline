# finbot: Telegram bot

Cloud Run service that receives Telegram updates (webhook) and writes expenses into the
Google Sheet. Only the owner's chat id is served; every request must carry the webhook
secret header. Design: `docs/technical-design.md` section 5.4.

## Using it

| You send | It does |
|---|---|
| `35k cf` | Saves 35,000 Food & Drinks › Coffee/Drinks, today, fixed, ACB, bank transfer |
| `120 an toi voi Lam d-1` | Daily meals, note "voi Lam", yesterday |
| `1tr5 quan ao #extra` | 1,500,000 Shopping › Clothes, extra |
| `300k shopee @cc` | Credit-card purchase on the SC card |
| `38.2tr luong` | Salary into SC savings |
| `500k sua xe` | Unknown words: asks for category, then subcategory |

Amounts: `35k`, `35` (= 35k), `1tr5`, `1.5tr`, `2m`, `1.200.000`.
Flags: `#extra` `#regret` `@cash` `@momo` `@cc` (credit card) `@sc` (SC savings account).
Dates: `d-1`, `hqua`, `d-2`, `15/11` (day/month). Default is today (Vietnam time).

Every saved entry has **↩️ Undo** and **Make extra/fixed** buttons. Both check the row's
`TXN_ID` first, so they never touch a row that was edited in the sheet meanwhile.

Commands: `/today` (live from the sheet), `/budget`, `/month` (from last night's marts),
`/sync` (starts the pipeline now; numbers update in ~3 minutes), `/help`.

Word list: `src/catalog.ts` (`ALIASES`). Categories are refreshed from MASTERLIST at startup.

## Develop

```bash
cd finbot && npm ci && npm test
```

Tests cover the parser and every conversation flow with fakes for Sheets, BigQuery,
Cloud Run and Telegram (`test/`).
