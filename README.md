# WeBook Ticket Monitor

A lightweight GitHub Actions monitor for the Riyadh International Book Fair 2026 booking page.

## Configure Telegram

1. Create a Telegram bot with **@BotFather** and copy its token.
2. Open the bot chat and press **Start** (or send `/start`).
3. In this repository, open **Settings → Secrets and variables → Actions → New repository secret**.
4. Add these repository secrets:
   - `TELEGRAM_BOT_TOKEN`: the token from BotFather.
   - `TELEGRAM_CHAT_ID`: your Telegram chat ID.
5. Open **Actions**, enable workflows if prompted, select **WeBook Ticket Monitor**, and use **Run workflow**.

Never commit your Telegram token or chat ID into source files or send the token in chat.

## Limitations

- GitHub Actions scheduled jobs are best-effort. The five-minute cron is not an exact or guaranteed timer and can be delayed.
- This first version detects only explicit availability language in the HTML returned by WeBook. If availability is rendered client-side, requires login, or is returned by a protected booking API, the monitor may report `unknown` and will not alert. This intentionally avoids treating a page-load failure as ticket availability.
- Confirm the date/time and complete the booking on the official WeBook page.
