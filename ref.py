import asyncio
import logging
import sqlite3
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

# --- НАСТРОЙКИ ---
API_TOKEN = '8393043119:AAEZK5qQo1AxLNLBHgRyYsJUXgx0sHamiC4'
CHANNEL_ID = -1003255441095  # Числовой ID для 3.x
CHANNEL_URL = 'https://t.me/+BnS8DF_l9uMyNjY6'
ADMIN_ID = 8313837447  
MIN_WITHDRAW = 15
BOT_USERNAME = "yourkinvitebot"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=API_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# --- БАЗА ДАННЫХ ---
def init_db():
    conn = sqlite3.connect("bot_data.db")
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY, 
            username TEXT,
            referrer_id INTEGER, 
            balance INTEGER DEFAULT 0, 
            is_verified INTEGER DEFAULT 0,
            referrals_count INTEGER DEFAULT 0
        )
    """)
    # На случай обновления старой базы
    try: cursor.execute("ALTER TABLE users ADD COLUMN referrals_count INTEGER DEFAULT 0")
    except: pass
    try: cursor.execute("ALTER TABLE users ADD COLUMN username TEXT")
    except: pass
    conn.commit()
    return conn, cursor

db_conn, db_cursor = init_db()

class WithdrawStates(StatesGroup):
    waiting_for_amount = State()

# --- ФУНКЦИИ ---
async def is_subscribed(user_id):
    try:
        member = await bot.get_chat_member(chat_id=CHANNEL_ID, user_id=user_id)
        return member.status in ['member', 'administrator', 'creator']
    except Exception:
        return False

def main_menu_kb():
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔗 Моя ссылка", callback_data="my_link")],
        [InlineKeyboardButton(text="💰 Мой баланс", callback_data="stats")],
        [InlineKeyboardButton(text="🏆 Топ лидеров", callback_data="top_players")],
        [InlineKeyboardButton(text="💳 Вывести звезды", callback_data="withdraw")]
    ])
    return kb

# --- ОБРАБОТЧИКИ ---

@dp.message(Command("start"))
async def start(message: types.Message):
    user_id = message.from_user.id
    username = f"@{message.from_user.username}" if message.from_user.username else f"ID: {user_id}"
    
    # Получаем ID пригласителя из команды /start [id]
    args = message.text.split()[1:]
    ref_id = int(args[0]) if args and args[0].isdigit() and int(args[0]) != user_id else None

    db_cursor.execute("SELECT user_id FROM users WHERE user_id = ?", (user_id,))
    user = db_cursor.fetchone()

    if not user:
        db_cursor.execute("INSERT INTO users (user_id, username, referrer_id) VALUES (?, ?, ?)", (user_id, username, ref_id))
        db_conn.commit()
    else:
        db_cursor.execute("UPDATE users SET username = ? WHERE user_id = ?", (username, user_id))
        db_conn.commit()

    if await is_subscribed(user_id):
        await message.answer("Привет! Приглашай друзей и получай звезды ⭐", reply_markup=main_menu_kb())
    else:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📢 Подписаться", url=CHANNEL_URL)],
            [InlineKeyboardButton(text="✅ Проверить", callback_data="verify")]
        ])
        await message.answer("🛑 Чтобы работать, подпишись на канал!", reply_markup=kb)

@dp.callback_query(F.data == "verify")
async def verify(call: types.CallbackQuery):
    user_id = call.from_user.id
    if await is_subscribed(user_id):
        db_cursor.execute("SELECT referrer_id, is_verified FROM users WHERE user_id = ?", (user_id,))
        res = db_cursor.fetchone()
        
        if res and res[1] == 0: 
            ref_id = res[0]
            if ref_id:
                db_cursor.execute("UPDATE users SET balance = balance + 2, referrals_count = referrals_count + 1 WHERE user_id = ?", (ref_id,))
                db_conn.commit()
                try: await bot.send_message(ref_id, "⭐️ Твой друг подписался! +2 звезды и +1 в ТОП.")
                except: pass
            db_cursor.execute("UPDATE users SET is_verified = 1 WHERE user_id = ?", (user_id,))
            db_conn.commit()
            
        await call.message.delete()
        await bot.send_message(user_id, "Вы успешно вошли!", reply_markup=main_menu_kb())
    else:
        await call.answer("❌ Сначала подпишись!", show_alert=True)

@dp.callback_query(F.data == "top_players")
async def show_top(call: types.CallbackQuery):
    db_cursor.execute("SELECT username, referrals_count FROM users WHERE referrals_count > 0 ORDER BY referrals_count DESC LIMIT 10")
    top_users = db_cursor.fetchall()

    text = "🏆 <b>ТАБЛИЦА ЛИДЕРОВ</b>\n\n"
    if not top_users:
        text += "<i>Пока никто не пригласил друзей. Стань первым!</i>"
    else:
        for i, (name, count) in enumerate(top_users, 1):
            emoji = "🥇" if i == 1 else "🥈" if i == 2 else "🥉" if i == 3 else f"{i}."
            text += f"{emoji} {name} — <b>{count} друзей</b>\n"

    text += "\n🎁 <b>Награды:</b>\n1 место — 2 мишки 🧸🧸\n2-3 место — 1 мишка 🧸"
    await call.message.answer(text, parse_mode="HTML")
    await call.answer()

@dp.callback_query(F.data == "stats")
async def stats(call: types.CallbackQuery):
    db_cursor.execute("SELECT balance FROM users WHERE user_id = ?", (call.from_user.id,))
    res = db_cursor.fetchone()
    balance = res[0] if res else 0
    await call.message.answer(f"💰 Твой баланс: <b>{balance} звезд</b>", parse_mode="HTML")
    await call.answer()

@dp.callback_query(F.data == "my_link")
async def my_link(call: types.CallbackQuery):
    link = f"https://t.me/{BOT_USERNAME}?start={call.from_user.id}"
    await call.message.answer(f"🔗 Твоя ссылка:\n<code>{link}</code>", parse_mode="HTML")
    await call.answer()

@dp.callback_query(F.data == "withdraw")
async def withdraw_start(call: types.CallbackQuery, state: FSMContext):
    db_cursor.execute("SELECT balance FROM users WHERE user_id = ?", (call.from_user.id,))
    res = db_cursor.fetchone()
    balance = res[0] if res else 0
    
    if balance < MIN_WITHDRAW:
        await call.answer(f"❌ Минимум {MIN_WITHDRAW}⭐", show_alert=True)
    else:
        await state.set_state(WithdrawStates.waiting_for_amount)
        await call.message.answer(f"Сколько вывести? (Баланс: {balance})")
        await call.answer()

@dp.message(WithdrawStates.waiting_for_amount)
async def process_withdraw(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("Введи число.")
        return

    amount = int(message.text)
    user_id = message.from_user.id
    db_cursor.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,))
    balance = db_cursor.fetchone()[0]

    if amount < MIN_WITHDRAW or amount > balance:
        await message.answer("Ошибка суммы!")
    else:
        db_cursor.execute("UPDATE users SET balance = balance - ? WHERE user_id = ?", (amount, user_id))
        db_conn.commit()
        await message.answer("✅ Заявка принята!")
        await bot.send_message(ADMIN_ID, f"🚀 Вывод: {amount}⭐ от @{message.from_user.username} (ID: {user_id})")
    await state.clear()

async def main():
    print(f"Бот @{BOT_USERNAME} запущен...")
    await dp.start_polling(bot)

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Бот выключен")
