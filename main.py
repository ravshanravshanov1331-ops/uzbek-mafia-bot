import os, random
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, ContextTypes
from telegram.constants import ChatMemberStatus

TOKEN = os.environ["BOT_TOKEN"]
GROUP_ID = os.environ.get("REQUIRED_GROUP_ID", "")      # keyin qo'yamiz: -100...
GROUP_LINK = os.environ.get("GROUP_LINK", "https://t.me/uzbek_mafia_13_bot")

games = {}  # chat_id -> {"players": {user_id: name}, "started": False}

async def is_member(bot, user_id):
    if not GROUP_ID:
        return True
    try:
        m = await bot.get_chat_member(int(GROUP_ID), user_id)
        return m.status in (ChatMemberStatus.MEMBER, ChatMemberStatus.ADMINISTRATOR, ChatMemberStatus.OWNER)
    except Exception:
        return False

def join_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("👥 Guruhga qo'shilish", url=GROUP_LINK)],
        [InlineKeyboardButton("✅ Qo'shildim, tekshirish", callback_data="check")],
    ])

async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private":
        await update.message.reply_text("🎭 Uzbek Mafia shu yerda! O'yin ochish uchun /oyin yozing.")
        return
    if not await is_member(ctx.bot, update.effective_user.id):
        await update.message.reply_text(
            "🔒 Botdan foydalanish uchun avval guruhimizga qo'shiling.\nQo'shilgach pastdagi tugmani bosing 👇",
            reply_markup=join_keyboard())
        return
    await update.message.reply_text(
        "🎭 Uzbek Mafia ga xush kelibsiz!\n\n"
        "O'yin guruhda o'ynaladi. Guruhda /oyin yozing, "
        "➕ Qo'shilish tugmasini bosing. Kamida 4 kishi kerak.")

async def check(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if await is_member(ctx.bot, q.from_user.id):
        await q.edit_message_text("✅ Rahmat! Endi botdan foydalana olasiz.\nGuruhda /oyin yozib o'yin oching 🎭")
    else:
        await q.answer("❌ Hali guruhda ko'rinmadingiz. Avval qo'shiling.", show_alert=True)

async def chat_id(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(f"🆔 Guruh ID: `{update.effective_chat.id}`", parse_mode="Markdown")

async def oyin(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if chat.type == "private":
        await update.message.reply_text("🎭 O'yin guruhda ochiladi. Guruhda /oyin yozing.", reply_markup=join_keyboard())
        return
    games[chat.id] = {"players": {}, "started": False}
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ Qo'shilish", callback_data="join")],
        [InlineKeyboardButton("▶️ Boshlash", callback_data="begin")],
    ])
    await update.message.reply_text("🎭 Mafia o'yini ochildi!\nQo'shilish tugmasini bosing. Kamida 4 kishi kerak.", reply_markup=kb)

async def join(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    game = games.get(q.message.chat.id)
    if not game or game["started"]:
        await q.answer("O'yin ochilmagan. /oyin yozing.", show_alert=True); return
    if not await is_member(ctx.bot, q.from_user.id):
        await q.answer("Avval guruhga qo'shiling!", show_alert=True); return
    game["players"][q.from_user.id] = q.from_user.first_name
    await q.answer("✅ Qo'shildingiz!")
    await ctx.bot.send_message(q.message.chat.id,
        f"✅ {q.from_user.first_name} qo'shildi. Jami: {len(game['players'])} kishi")

async def begin(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    game = games.get(q.message.chat.id)
    if not game:
        await q.answer("O'yin ochilmagan.", show_alert=True); return
    players = list(game["players"].items())
    if len(players) < 4:
        await q.answer(f"Kamida 4 kishi kerak. Hozir {len(players)} kishi.", show_alert=True); return
    game["started"] = True
    random.shuffle(players)
    roles = ["🔪 Mafia", "💊 Doktor", "🕵️ Komissar"] + ["👤 Tinch aholi"] * (len(players) - 3)
    for (uid, name), role in zip(players, roles):
        try:
            await ctx.bot.send_message(uid, f"🎭 Sizning rolingiz: {role}\nHech kimga aytmang!")
        except Exception:
            await ctx.bot.send_message(q.message.chat.id,
                f"⚠️ {name}, botga kirib /start bosing, rolingiz yetib bormadi!")
    await q.answer("O'yin boshlandi!")
    await ctx.bot.send_message(q.message.chat.id,
        "🌙 O'yin boshlandi! Rollar bot orqali yuborildi.\nShahar uxlaydi... Mafia uyg'onadi 🔪")

def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("oyin", oyin))
    app.add_handler(CommandHandler("id", chat_id))
    app.add_handler(CallbackQueryHandler(check, pattern="^check$"))
    app.add_handler(CallbackQueryHandler(join, pattern="^join$"))
    app.add_handler(CallbackQueryHandler(begin, pattern="^begin$"))
    port = int(os.environ.get("PORT", "10000"))
    url = os.environ.get("RENDER_EXTERNAL_URL", "")
    if url:
        app.run_webhook(listen="0.0.0.0", port=port, url_path=TOKEN, webhook_url=f"{url}/{TOKEN}")
    else:
        app.run_polling()

if __name__ == "__main__":
    main()
