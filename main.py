import os, random, asyncio, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import Application, CallbackQueryHandler, CommandHandler, ContextTypes

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200); self.end_headers(); self.wfile.write(b"Uzbek Mafia ishlayapti")
    def log_message(self, *a): pass

threading.Thread(target=lambda: HTTPServer(("0.0.0.0", int(os.environ.get("PORT", 10000))), H).serve_forever(), daemon=True).start()

TOKEN = os.environ["BOT_TOKEN"]
games = {}
ROLES = {"mafia": "🔪 Mafia", "doctor": "💊 Doktor", "komissar": "🕵️ Komissar", "tinch": "👤 Tinch aholi"}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🎭 Uzbek Mafia ga xush kelibsiz!\n\nBotni guruhga qo‘shing va guruhda /oyin yozing.\nHar bir o‘yinchi avval shu yerda /start bosishi kerak.")

async def oyin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if chat.type == "private":
        await update.message.reply_text("O‘yin guruhda boshlanadi. Botni guruhga qo‘shing.")
        return
    games[chat.id] = {"players": {}, "alive": set(), "roles": {}, "phase": "lobby", "night": {}, "votes": {}, "creator": update.effective_user.id}
    kb = InlineKeyboardMarkup([[InlineKeyboardButton("➕ Qo‘shilish", callback_data="join")],
                               [InlineKeyboardButton("▶️ Boshlash", callback_data="begin")]])
    await update.message.reply_text("🎭 Mafia o‘yini ochildi!\nQo‘shilish tugmasini bosing. Kamida 4 kishi kerak.", reply_markup=kb)

async def tugma(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    chat_id = q.message.chat.id
    g = games.get(chat_id)
    if not g:
        await q.message.reply_text("O‘yin yo‘q. /oyin yozing.")
        return
    uid = q.from_user.id
    if q.data == "join":
        g["players"][uid] = q.from_user.first_name
        await q.message.reply_text(f"✅ {q.from_user.first_name} qo‘shildi. Jami: {len(g['players'])} kishi")
    elif q.data == "begin":
        if uid != g["creator"]:
            await q.message.reply_text("Faqat o‘yin ochgan odam boshlay oladi.")
            return
        if len(g["players"]) < 4:
            await q.message.reply_text(f"Kamida 4 kishi kerak. Hozir {len(g['players'])} kishi bor.")
            return
        await boshlash(q.message, context, chat_id)
    elif q.data.startswith("night_"):
        target = int(q.data.split("_")[1])
        g["night"][uid] = target
        await q.message.reply_text("✅ Tanlovingiz qabul qilindi.")
        await tekshir_tun(context, chat_id)
    elif q.data.startswith("vote_"):
        if uid not in g["alive"]:
            return
        g["votes"][uid] = int(q.data.split("_")[1])
        await q.message.reply_text(f"🗳 {q.from_user.first_name} ovoz berdi.")
        if len(g["votes"]) >= len(g["alive"]):
            await kun_yakuni(context, chat_id)

async def boshlash(message, context, chat_id):
    g = games[chat_id]
    ids = list(g["players"].keys())
    random.shuffle(ids)
    g["alive"] = set(ids)
    mafia_soni = max(1, len(ids) // 4)
    for i, uid in enumerate(ids):
        if i < mafia_soni: role = "mafia"
        elif i == mafia_soni: role = "doctor"
        elif i == mafia_soni + 1: role = "komissar"
        else: role = "tinch"
        g["roles"][uid] = role
        try:
            await context.bot.send_message(uid, f"🎭 Sizning rolingiz: {ROLES[role]}")
        except Exception:
            await message.reply_text(f"⚠️ {g['players'][uid]} botga /start bosmagan, roli yuborilmadi!")
    await message.reply_text("🎭 Rollar yuborildi! O‘yin boshlandi.")
    await tun(context, chat_id)

async def tun(context, chat_id):
    g = games[chat_id]
    g["phase"] = "night"; g["night"] = {}
    await context.bot.send_message(chat_id, "🌙 Tun tushdi. Hamma uxlaydi...")
    for uid in list(g["alive"]):
        role = g["roles"][uid]
        if role == "tinch":
            continue
        kb = [[InlineKeyboardButton(g["players"][t], callback_data=f"night_{t}")] for t in g["alive"] if t != uid]
        text = {"mafia": "🔪 Kimni o‘ldirasiz?", "doctor": "💊 Kimni davolaysiz?", "komissar": "🕵️ Kimni tekshirasiz?"}[role]
        try:
            await context.bot.send_message(uid, text, reply_markup=InlineKeyboardMarkup(kb))
        except Exception:
            pass
    asyncio.create_task(tun_timer(context, chat_id))

async def tun_timer(context, chat_id):
    await asyncio.sleep(60)
    g = games.get(chat_id)
    if g and g["phase"] == "night":
        await tun_yakuni(context, chat_id)

async def tekshir_tun(context, chat_id):
    g = games[chat_id]
    kerak = [u for u in g["alive"] if g["roles"][u] != "tinch"]
    if all(u in g["night"] for u in kerak):
        await tun_yakuni(context, chat_id)

async def tun_yakuni(context, chat_id):
    g = games[chat_id]
    if g["phase"] != "night":
        return
    g["phase"] = "day"
    qurbon = None; davo = None
    for uid, target in g["night"].items():
        if g["roles"][uid] == "mafia": qurbon = target
        if g["roles"][uid] == "doctor": davo = target
        if g["roles"][uid] == "komissar":
            javob = "🔪 Mafia!" if g["roles"][target] == "mafia" else "👤 Mafia emas."
            try: await context.bot.send_message(uid, f"{g['players'][target]}: {javob}")
            except Exception: pass
    if qurbon and qurbon != davo:
        g["alive"].discard(qurbon)
        await context.bot.send_message(chat_id, f"☀️ Tong otdi. Kechasi {g['players'][qurbon]} o‘ldirildi. U {ROLES[g['roles'][qurbon]]} edi.")
    else:
        await context.bot.send_message(chat_id, "☀️ Tong otdi. Kechasi hech kim o‘lmadi!")
    if await g_alaba(context, chat_id):
        return
    g["votes"] = {}
    kb = [[InlineKeyboardButton(g["players"][t], callback_data=f"vote_{t}")] for t in g["alive"]]
    await context.bot.send_message(chat_id, "🗳 Kim mafiya deb o‘ylaysiz? Ovoz bering (60 soniya):", reply_markup=InlineKeyboardMarkup(kb))
    asyncio.create_task(kun_timer(context, chat_id))

async def kun_timer(context, chat_id):
    await asyncio.sleep(60)
    g = games.get(chat_id)
    if g and g["phase"] == "day":
        await kun_yakuni(context, chat_id)

async def kun_yakuni(context, chat_id):
    g = games[chat_id]
    if g["phase"] != "day":
        return
    g["phase"] = "wait"
    if g["votes"]:
        hisob = {}
        for t in g["votes"].values():
            hisob[t] = hisob.get(t, 0) + 1
        chiqdi = max(hisob, key=hisob.get)
        g["alive"].discard(chiqdi)
        await context.bot.send_message(chat_id, f"⚖️ {g['players'][chiqdi]} chiqarildi. U {ROLES[g['roles'][chiqdi]]} edi.")
    else:
        await context.bot.send_message(chat_id, "Hech kim ovoz bermadi.")
    if await g_alaba(context, chat_id):
        return
    await tun(context, chat_id)

async def g_alaba(context, chat_id):
    g = games[chat_id]
    mafia = [u for u in g["alive"] if g["roles"][u] == "mafia"]
    boshqalar = [u for u in g["alive"] if g["roles"][u] != "mafia"]
    if not mafia:
        await context.bot.send_message(chat_id, "🎉 Tinch aholi yutdi! Mafiya topildi.")
    elif len(mafia) >= len(boshqalar):
        await context.bot.send_message(chat_id, "🔪 Mafiya yutdi!")
    else:
        return False
    del games[chat_id]
    return True

app = Application.builder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("oyin", oyin))
app.add_handler(CallbackQueryHandler(tugma))
app.run_polling(drop_pending_updates=True)
