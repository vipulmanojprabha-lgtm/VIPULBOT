# VIPUL X TRADER vip — Telegram Bot

Modular Telegram bot built with `python-telegram-bot`, `python-dotenv`, and SQLite.

## Included
- `/start` menu: Store, WebApp, Channels, Support
- SQLite user tracking and activity timestamps
- Owner-only `/addadmin USER_ID` and `/deladmin USER_ID`
- `/admins`, `/stats`, `/broadcast` (reply to a message)
- Dynamic channel-role checks for database admins: the bot must be a channel admin and the requesting admin must currently be a channel administrator/owner
- Join-request welcome DM (optional video), owner notification, optional auto-approval
- Leave DM (best-effort) and owner notification
- Support relay for text/media; reply to the forwarded support message to respond
- Broadcast text/photo/video/forwarded messages using `copy_message`, conservative pacing, and inactive-user cleanup

## Setup
1. Create a bot with `@BotFather` and copy its token.
2. Copy `.env.example` to `.env`, then fill in `BOT_TOKEN`, `CHANNEL_ID`, and your real URLs.
3. Install Python 3.10+ and dependencies:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
   pip install -r requirements.txt
   ```
4. Add the bot to your channel as an administrator. Grant permission to manage join requests/invite links and view member updates as required.
5. Run:
   ```bash
   python -m bot.main
   ```

## Important Telegram limitations
- A bot cannot initiate a private chat with a user who has never pressed Start, or who has blocked the bot. Join/leave DMs are therefore best-effort; owner notifications still work.
- For reliable leave events, enable channel member updates and keep the bot as an administrator. Telegram's Bot API does not guarantee a private DM can be delivered to a departed member.
- Join-request handling requires the bot to be an administrator with appropriate invite/join-request permissions.
- `AUTO_APPROVE_JOIN_REQUESTS=false` by default. Set true only if you explicitly want automatic approval.
- The bot cannot make a normal Telegram channel join request automatically become a member without approving it.
- `WEBAPP_URL` must be a valid HTTPS URL to a Telegram Web App-compatible site if you intend to use the WebApp button.
- The menu URLs in `.env` are placeholders; replace them before deployment.

## Admin model
- Owner is fixed by `OWNER_ID` (default `6054005253`) and is always treated as owner.
- `/addadmin` and `/deladmin` are owner-only.
- Database admins are only granted admin access if Telegram confirms they are currently administrators/owners of the configured channel. If `CHANNEL_ID` is empty, database admins are denied by design only if dynamic verification is needed; configure the channel to enable admin commands.
- Bot/channel permission failures are logged with diagnostic details.

## Commands
- `/start` — open menu
- `/support` — enter support mode and send text/media
- `/closesupport` — leave support mode
- `/addadmin USER_ID` — owner only
- `/deladmin USER_ID` — owner only
- `/admins` — list database admins
- `/stats` — user statistics
- Reply to any message with `/broadcast` — broadcast a copy to stored users
- Admin replies: reply directly to the support header or copied support message

## Security
- Never share `.env` or your bot token.
- Keep the SQLite database backed up.
- Restrict bot hosting and filesystem access.
- Test with auto-approval disabled before enabling it in production.


## Deploy on Render + UptimeRobot

This project includes `render.yaml` and an HTTP health endpoint at `/health`.
The service binds to Render's `PORT` and returns HTTP 200 JSON while the process is alive.

### GitHub → Render
1. Create a GitHub repository and upload the complete extracted project (including `render.yaml`).
2. In Render, choose **New → Blueprint** (or **New → Web Service**), connect GitHub, and select the repository.
3. If using Blueprint, Render reads `render.yaml`. If creating a Web Service manually:
   - Runtime: Python
   - Build command: `pip install -r requirements.txt`
   - Start command: `python -m bot.main`
   - Health Check Path: `/health`
4. In Render → Environment, add `BOT_TOKEN`, `CHANNEL_ID`, and the real Store/WebApp/Channels/Rejoin URLs. Keep the token secret.
5. Deploy and open `https://YOUR-SERVICE.onrender.com/health`. Expected response:
   `{"status":"ok","service":"VIPUL X TRADER vip bot"}`

### UptimeRobot
1. Create an HTTP(s) monitor.
2. URL: `https://YOUR-SERVICE.onrender.com/health`
3. Monitoring interval: choose what your UptimeRobot plan allows.
4. Save. A `200 OK` response means the health endpoint is reachable.

### SQLite persistence note
The Blueprint declares `/var/data/bot_data.sqlite3`. On Render, attach a persistent disk to the service and mount it at `/var/data` (if your plan supports persistent disks). Without a persistent disk, local SQLite data can be lost on redeploy/restart. A free web service may also spin down when idle depending on Render's current plan rules; UptimeRobot pings may or may not prevent this and should not be treated as a guaranteed keep-alive mechanism.
