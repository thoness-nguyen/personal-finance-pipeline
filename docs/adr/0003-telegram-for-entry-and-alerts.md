# 3. Telegram for quick entry and alerts

**Status:** accepted

**Context.** Entry needed to be faster than opening the sheet, and the system must push
alerts (envelope over budget, pipeline failure) every night.

**Decision.** A Telegram bot (Node/TypeScript on Cloud Run) handles entry and alerts.

**Alternatives.** Messenger: a bot may message you only within 24 hours of your last message,
so scheduled alerts would be blocked; it also needs a Facebook Page and a Meta app.
WhatsApp Business: paid for business-initiated messages. Zalo notifications: paid.

**Consequences.** Free, no review process. The bot accepts only the owner's chat id and
requests carrying the webhook secret header.
