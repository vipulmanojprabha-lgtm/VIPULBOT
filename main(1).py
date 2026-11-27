import os
import re
import asyncio
import logging
import sqlite3
from datetime import datetime, timezone
from contextlib import closing

from aiohttp import web
from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup,
)
from telegram.constants import ChatType
from telegram.error import TelegramError, Forbidden, BadRequest
from telegram.ext import (
    Application, CommandHandler, MessageHandler, ChatJoinRequestHandler,
    ChatMemberHandler, CallbackQueryHandler, ContextTypes, filters,
)

# =========================
# CONFIGURATION
# Set these as Render Environment Variables.
# =========================
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
OWNER_ID = int(os.getenv("OWNER_ID", "6054005253"))
OWNER_USERNAME = os.getenv("OWNER_USERNAME", "myselfvipulkumar").lstrip("@")
CHANNEL_ID = os.getenv("CHANNEL_ID", "").strip()
CHANNEL_TITLE = os.getenv("CHANNEL_TITLE", "VIPUL X TRADER vip")
STORE_URL = os.getenv("STORE_URL", "https://t.me/").strip()
WEBAPP_URL = os.getenv("WEBAPP_URL", "https://example.com").strip()
CHANNELS_URL = os.getenv("CHANNELS_URL", "https://t.me/").strip()
SUPPORT_URL = os.getenv("SUPPORT_URL", f"https://t.me/{OWNER_USERNAME}").strip()
REJOIN_URL = os.getenv("REJOIN_URL", "https://t.me/").strip()
WELCOME_VIDEO = os.getenv("WELCOME_VIDEO", "").strip()
AUTO_APPROVE_JOIN_REQUESTS = os.getenv("AUTO_APPROVE_JOIN_REQUESTS", "false").lower() == "true"
DATABASE_PATH = os.getenv("DATABASE_PATH", "bot_data.sqlite3")
PORT = int(os.getenv("PORT", "10000"))

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
log = logging.getLogger("vipul-bot")


# =========================
# DATABASE
# =========================
def db():
    return sqlite3.connect(DATABASE_PATH)


def init_db():
    with closing(db()) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            active INTEGER DEFAULT 1,
            joined_at TEXT
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS admins (
            user_id INTEGER PRIMARY KEY,
            added_at TEXT
        )""")
        con.commit()


def save_user(user):
    if not user:
        return
    with closing(db()) as con:
        con.execute(
            """INSERT INTO users(user_id, username, first_name, active, joined_at)
               VALUES(?,?,?,?,?)
               ON CONFLICT(user_id) DO UPDATE SET
               username=excluded.username,
               first_name=excluded.first_name,
               active=1""",
            (user.id, user.username or "", user.first_name or "", 1,
             datetime.now(timezone.utc).isoformat()),
        )
        con.commit()


def set_inactive(user_id):
    with closing(db()) as con:
        con.execute("UPDATE users SET active=0 WHERE user_id=?", (user_id,))
        con.commit()


def get_admins():
    with closing(db()) as con:
        return [r[0] for r in con.execute("SELECT user_id FROM admins").fetchall()]


def is_admin(user_id):
    return user_id == OWNER_ID or user_id in get_admins()


def add_admin(user_id):
    with closing(db()) as con:
        con.execute(
            "INSERT OR IGNORE INTO admins(user_id, added_at) VALUES(?,?)",
            (user_id, datetime.now(timezone.utc).isoformat()),
        )
        con.commit()


def remove_admin(user_id):
    with closing(db()) as con:
        con.execute("DELETE FROM admins WHERE user_id=?", (user_id,))
        con.commit()


def user_counts():
    with closing(db()) as con:
        total = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        active = con.execute("SELECT COUNT(*) FROM users WHERE active=1").fetchone()[0]
        return total, active


def active_user_ids():
    with closing(db()) as con:
        return [r[0] for r in con.execute(
            "SELECT user_id FROM users WHERE active=1"
        ).fetchall()]


# =========================
# UTILITIES / MENUS
# =========================
def main_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🛒 Store", url=STORE_URL),
         InlineKeyboardButton("🌐 WebApp", url=WEBAPP_URL)],
        [InlineKeyboardButton("📢 Channels", url=CHANNELS_URL),
         InlineKeyboardButton("🆘 Support", url=SUPPORT_URL)],
    ])


async def admin_only(update: Update):
    uid = update.effective_user.id if update.effective_user else 0
    if not is_admin(uid):
        if update.effective_message:
            await update.effective_message.reply_text("⛔ यह command सिर्फ admin के लिए है।")
        return False
    return True


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    save_user(user)
    msg = (
        f"👋 नमस्ते {user.first_name or 'दोस्त'}!\n\n"
        f"Welcome to *{CHANNEL_TITLE}* 🤝\n"
        "नीचे दिए गए बटन से आगे बढ़ें।"
    )
    await update.effective_message.reply_text(
        msg, parse_mode="Markdown", reply_markup=main_keyboard()
    )


async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "🤖 *Bot Help*\n\n"
        "/start - Main menu\n"
        "/help - Help\n\n"
        "*Admin commands:*\n"
        "/addadmin USER_ID\n"
        "/deladmin USER_ID\n"
        "/admins\n"
        "/stats\n"
        "किसी message पर reply करके /broadcast लिखें।"
    )
    await update.effective_message.reply_text(text, parse_mode="Markdown")


async def addadmin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("उपयोग: /addadmin USER_ID")
        return
    uid = int(context.args[0])
    if uid == OWNER_ID:
        await update.effective_message.reply_text("Owner पहले से admin है।")
        return
    add_admin(uid)
    await update.effective_message.reply_text(f"✅ Admin added: `{uid}`", parse_mode="Markdown")


async def deladmin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    if not context.args or not context.args[0].isdigit():
        await update.effective_message.reply_text("उपयोग: /deladmin USER_ID")
        return
    uid = int(context.args[0])
    remove_admin(uid)
    await update.effective_message.reply_text(f"✅ Admin removed: `{uid}`", parse_mode="Markdown")


async def admins_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    ids = get_admins()
    lines = [f"Owner: `{OWNER_ID}`"] + [f"`{x}`" for x in ids]
    await update.effective_message.reply_text(
        "👮 *Admin List*\n" + "\n".join(lines), parse_mode="Markdown"
    )


async def stats_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    total, active = user_counts()
    await update.effective_message.reply_text(
        f"📊 *Bot Stats*\nTotal users: {total}\nActive users: {active}",
        parse_mode="Markdown",
    )


async def broadcast_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    source = update.effective_message.reply_to_message
    if not source:
        await update.effective_message.reply_text(
            "जिस message को broadcast करना है, उस पर reply करके /broadcast लिखें।"
        )
        return

    ids = active_user_ids()
    status = await update.effective_message.reply_text(
        f"📢 Broadcast शुरू हो रहा है...\nUsers: {len(ids)}"
    )
    sent = failed = 0
    for uid in ids:
        try:
            await context.bot.copy_message(
                chat_id=uid,
                from_chat_id=source.chat_id,
                message_id=source.message_id,
            )
            sent += 1
        except Forbidden:
            set_inactive(uid)
            failed += 1
        except (BadRequest, TelegramError):
            failed += 1
        await asyncio.sleep(0.05)
    await status.edit_text(
        f"✅ Broadcast complete\nSent: {sent}\nFailed: {failed}"
    )


async def user_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.effective_message
    if not user or not message:
        return
    save_user(user)

    if is_admin(user.id):
        # Admin can reply to a forwarded support message.
        if message.reply_to_message:
            original = message.reply_to_message
            target = context.user_data.get("reply_target")
            if target:
                try:
                    await context.bot.copy_message(
                        chat_id=target,
                        from_chat_id=message.chat_id,
                        message_id=message.message_id,
                    )
                    await message.reply_text("✅ Reply user को भेज दिया गया।")
                except TelegramError as exc:
                    await message.reply_text(f"Reply नहीं जा पाया: {exc}")
                return
        return

    try:
        username = f"@{user.username}" if user.username else "No username"
        await context.bot.send_message(
            OWNER_ID,
            f"📩 *New Support Message*\n"
            f"Name: {user.full_name}\n"
            f"Username: {username}\n"
            f"User ID: `{user.id}`\n\n"
            "इस message का reply करने के लिए नीचे दिए गए command का उपयोग करें:\n"
            f"`/reply {user.id} आपका जवाब`",
            parse_mode="Markdown",
        )
        await context.bot.copy_message(
            chat_id=OWNER_ID,
            from_chat_id=message.chat_id,
            message_id=message.message_id,
        )
        await message.reply_text("✅ आपका message support team को भेज दिया गया है।")
    except TelegramError:
        await message.reply_text("अभी message नहीं भेज पाया। कृपया बाद में कोशिश करें।")


async def reply_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not await admin_only(update):
        return
    if len(context.args) < 2 or not context.args[0].isdigit():
        await update.effective_message.reply_text("उपयोग: /reply USER_ID आपका जवाब")
        return
    uid = int(context.args[0])
    text = " ".join(context.args[1:])
    try:
        await context.bot.send_message(uid, f"💬 *Support Reply*\n\n{text}", parse_mode="Markdown")
        await update.effective_message.reply_text("✅ Reply भेज दिया गया।")
    except TelegramError as exc:
        await update.effective_message.reply_text(f"Reply नहीं जा पाया: {exc}")


async def join_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    req = update.chat_join_request
    if not req:
        return
    user = req.from_user
    save_user(user)
    try:
        await context.bot.send_message(
            user.id,
            f"👋 नमस्ते {user.first_name}!\n"
            f"आपकी {CHANNEL_TITLE} join request मिल गई है।",
            reply_markup=InlineKeyboardMarkup([
                [InlineKeyboardButton("📢 Channel खोलें", url=REJOIN_URL)]
            ]),
        )
    except TelegramError:
        pass

    try:
        await context.bot.send_message(
            OWNER_ID,
            f"🔔 Join request\nName: {user.full_name}\n"
            f"User ID: {user.id}\nUsername: @{user.username or 'N/A'}"
        )
    except TelegramError:
        pass

    if AUTO_APPROVE_JOIN_REQUESTS:
        try:
            await req.approve()
        except TelegramError as exc:
            log.warning("Could not approve join request: %s", exc)


async def member_update(update: Update, context: ContextTypes.DEFAULT_TYPE):
    change = update.chat_member
    if not change:
        return
    old = change.old_chat_member.status
    new = change.new_chat_member.status
    user = change.new_chat_member.user
    if old in ("member", "administrator", "creator") and new in ("left", "kicked"):
        try:
            await context.bot.send_message(
                user.id,
                f"आप {CHANNEL_TITLE} से बाहर हो गए हैं। वापस जुड़ने के लिए नीचे क्लिक करें।",
                reply_markup=InlineKeyboardMarkup([
                    [InlineKeyboardButton("🔄 Rejoin", url=REJOIN_URL)]
                ]),
            )
        except TelegramError:
            pass
        try:
            await context.bot.send_message(
                OWNER_ID, f"🚪 Member left\n{user.full_name} | ID: {user.id}"
            )
        except TelegramError:
            pass


async def health_handler(request):
    return web.json_response({"status": "ok", "service": CHANNEL_TITLE + " bot"})


async def run_health_server():
    app = web.Application()
    app.router.add_get("/", health_handler)
    app.router.add_get("/health", health_handler)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    log.info("Health server running on port %s", PORT)


async def post_init(application: Application):
    await run_health_server()
    log.info("Bot started")


def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN environment variable is missing.")
    init_db()
    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("addadmin", addadmin_cmd))
    app.add_handler(CommandHandler("deladmin", deladmin_cmd))
    app.add_handler(CommandHandler("admins", admins_cmd))
    app.add_handler(CommandHandler("stats", stats_cmd))
    app.add_handler(CommandHandler("broadcast", broadcast_cmd))
    app.add_handler(CommandHandler("reply", reply_cmd))
    app.add_handler(ChatJoinRequestHandler(join_request))
    app.add_handler(ChatMemberHandler(member_update, ChatMemberHandler.CHAT_MEMBER))
    app.add_handler(MessageHandler(
        filters.ChatType.PRIVATE & ~filters.COMMAND, user_message
    ))

    log.info("Starting polling...")
    app.run_polling(
        allowed_updates=["message", "chat_member", "chat_join_request"]
    )


if __name__ == "__main__":
    main()
