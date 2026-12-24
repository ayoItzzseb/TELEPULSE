# TELEPULSE user guide

## 1. Create and connect a Telegram bot

In Telegram, open `@BotFather`, create a bot and copy its token. Treat the token like a password: do not share it, paste it into issue reports, or commit it to source control. In TELEPULSE, open **Settings**, paste the token, choose **Save securely**, then choose **Test connection**. The bot username appears in the sidebar when `getMe` succeeds.

## 2. Register an authorized group

Add the bot to the Telegram group and grant only the posting permissions it needs. Find the numeric group chat ID through a trusted method. In **Groups**, choose **Register group**, enter the ID and a local display label, and confirm that you own/administer the group or have explicit permission to post. Select the row and choose **Verify selected**. TELEPULSE uses `getChat` to verify that Telegram recognizes it as a group/supergroup. This does not verify your authority or the bot's posting permission. Finally, check the box to enable the destination.

Unverified groups remain disabled and cannot be sent to. Removing a destination deletes only its local allowlist entry.

## 3. Compose and send

Open **Dashboard**, compose plain text or a link, and review the character counter and preview. Telegram's 4096-character limit is enforced. Choose **Send to verified groups** to review the destination list and message excerpt before confirming. Delivery is sequential. Check **Activity** for per-destination results.

For a test, choose **Send one-group test**, select one destination from the list, and confirm the single-group prompt. The outgoing text is prefixed with `[TELEPULSE TEST]`; no other selected destinations receive it.

A network timeout has an ambiguous delivery outcome. Check Activity before retrying; automatic retries are intentionally avoided except a single retry after Telegram explicitly returns a short `429` rate-limit cooldown.

## 4. Reuse templates

From Dashboard, choose **Save as template**. Open **Templates** to load or delete saved entries. A name collision asks before replacement. Templates are local to this Windows user profile.

## 5. Schedule an announcement

On Dashboard, verify and enable the desired destination groups. Open **Scheduler**, write the message, choose a date/time in the computer's local time zone, then confirm. The scheduled job stores a UTC timestamp and the destination IDs chosen at creation. At send time only destinations that are still verified and enabled are eligible. Select an upcoming schedule to update or cancel it.

TELEPULSE must remain open and the computer awake with internet access at the scheduled time. It is not a Windows service. If no scheduled destination remains eligible, the item is skipped and recorded.

## 6. Review activity and common errors

Use **Activity** to filter recent sent, failed, cancelled and skipped results. Common causes include an invalid/revoked token, bot removed from a group, incorrect chat ID, missing bot post permission, Telegram rate limiting, or unavailable internet. Telegram API error text is displayed without request URLs that contain the bot token.
