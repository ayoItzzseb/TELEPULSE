# Security notes

## Credential handling

The bot token is saved only through Python `keyring` to the operating system credential store. On Windows this should be Windows Credential Manager. TELEPULSE has no plaintext fallback. The token is excluded from SQLite, message history and normal diagnostics. Telegram request errors are scrubbed before being displayed or persisted. The OS account and local machine remain security boundaries; malware or an unlocked user session may access credentials.

## Authorization and destinations

Destinations are manually registered and stored in a local SQLite allowlist. `getChat` verifies Telegram's chat identity and group type; it cannot verify the user's ownership, explicit permission, or bot posting rights. The user explicitly attests to authorization during registration. Unverified destinations are disabled and excluded from all send queries. Do not use the software for scraping, unsolicited bulk messaging, automatic joining, or permission bypass.

## Delivery safety

Multi-send requires confirmation and sequential sending with a conservative delay. Telegram `429` responses may be retried once only when Telegram supplies a short cooldown. Transport timeouts are not retried automatically because Telegram may already have accepted the message. The message body is validated against the Bot API's 4096-character limit. Test sends target exactly one group, require confirmation and add a visible test prefix. Pending work can be cancelled between API calls; an in-flight HTTP call may need to time out first.

## Database, logs and configuration

SQLite uses parameterized statements, local application-data storage, foreign-key enforcement and a busy timeout. The rotating log is in the application data directory. Activity content includes the selected message outcome and group label; avoid sensitive message content. The current database is not encrypted. Restrict access to the Windows user profile and back up data securely. `TELEPULSE_DATA_DIR` is provided for test/portable use and should point to a trusted directory.

## Scheduler, threads and availability

Schedule timestamps are stored in UTC. A database claim transitions due schedules out of `pending` before sending to reduce duplicate launches. A schedule is finalized with sent/partial/failed/cancelled/skipped states. This is not an exactly-once guarantee across abrupt process termination, power loss, or ambiguous API acceptance. TELEPULSE is a foreground app; it must remain open and the computer available.

## Reporting vulnerabilities

Do not publish bot tokens, chat IDs or private group content in bug reports. Revoke an exposed token through `@BotFather` immediately, then replace it in the app. Report vulnerabilities privately to the repository owner.
