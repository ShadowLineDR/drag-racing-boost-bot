import asyncio
import time
import sqlite3
from aiogram import Bot, Dispatcher, types
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile, InputMediaPhoto
from aiogram.filters import Command
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage

TOKEN = "7981702024:AAG0MZzFOhKnvf6wrKdQZFUjR3_X52CQSi4"
GROUP_ID = -1003850925101

bot = Bot(token=TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# ---------------- DATABASE ----------------

db = sqlite3.connect("reviews.db")
cursor = db.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS reviews(
id INTEGER PRIMARY KEY AUTOINCREMENT,
booster TEXT,
rating INTEGER,
text TEXT,
user TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS orders_log(
id INTEGER PRIMARY KEY,
user TEXT,
booster TEXT,
car_class TEXT,
current_points INTEGER,
target_points INTEGER,
price INTEGER,
status TEXT
)
""")

db.commit()

# ---------------- DATA ----------------

cooldowns = {}
orders = {}

booster_stats = {
    "Алекс": 0,
    "Джек": 0,
    "Трифан": 0
}

BOOSTERS = {
    "alex": "Алекс",
    "jack": "Джек",
    "trifan": "Трифан"
}

BOOSTER_TAGS = {
    "Алекс": "@Alex_Russ21",
    "Джек": "@sed143",
    "Трифан": "@tr3fannn"
}

# ---------------- STATES ----------------

class OrderState(StatesGroup):
    car_class = State()
    current_points = State()
    target_points = State()

class ReviewState(StatesGroup):
    booster = State()
    rating = State()
    text = State()


class DeclineState(StatesGroup):
    reason = State()

# Admin state for order management
class AdminState(StatesGroup):
    wait_order_id = State()

# ---------------- KEYBOARDS ----------------

def main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚀 Заказать буст", callback_data="boost")],
        [InlineKeyboardButton(text="👨‍🔧 Бустеры", callback_data="boosters")],
        [InlineKeyboardButton(text="⭐ Отзывы", callback_data="reviews")],
        [InlineKeyboardButton(text="📦 Мои заказы", callback_data="my_orders")],
        [InlineKeyboardButton(text="❓ FAQ", callback_data="faq")]
    ])

def back():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅ Назад", callback_data="back")]
    ])

# ---------------- START ----------------

@dp.message(Command("start"))
async def start(message: types.Message):

    photo = FSInputFile("start.jpg")

    text = """
🏁 БУСТ ОТ НОМЕРОГРАМ

⚡ Быстро
🔒 Безопасно
🏆 Опытные бустеры
"""

    await message.answer_photo(photo, caption=text, reply_markup=main_menu())

# ---------------- ADMIN ----------------

@dp.message(Command("admin"))
async def admin_panel(message: types.Message):

    if message.from_user.username != "Alex_Russ21":
        return

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📦 Все заказы", callback_data="admin_orders")]
    ])

    await message.answer("🛠 Админ панель", reply_markup=kb)

@dp.callback_query(lambda c: c.data == "admin_orders")
async def admin_orders(callback: types.CallbackQuery, state: FSMContext):

    cursor.execute("SELECT id,user,booster,price,status FROM orders_log ORDER BY id DESC")
    rows = cursor.fetchall()

    if not rows:
        await callback.message.answer("Заказов нет")
        return

    text = "📦 Лог заказов\n\n"

    for oid,user,booster,price,status in rows:

        text += f"""
Заказ #{oid}
Клиент: @{user}
Бустер: {booster}
Цена: {price} RUB
Статус: {status}

"""

    await callback.message.answer(text + "\nВведите номер заказа чтобы управлять им")
    await state.set_state(AdminState.wait_order_id)
# ---------------- BOOST ORDER ----------------

# ---------------- ADMIN ORDER CONTROL ----------------

@dp.message(AdminState.wait_order_id)
async def admin_choose_order(message: types.Message, state: FSMContext):

    if message.from_user.username != "Alex_Russ21":
        return

    try:
        order_id = int(message.text)
    except:
        await message.answer("Введите корректный номер заказа")
        return

    cursor.execute("SELECT id,booster,status FROM orders_log WHERE id=?", (order_id,))
    row = cursor.fetchone()

    if not row:
        await message.answer("Заказ не найден")
        return

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Удалить заказ", callback_data=f"admin_delete_{order_id}")],
        [InlineKeyboardButton(text="⬅ Назад", callback_data="admin_back")]
    ])

    await message.answer(
        f"Заказ #{order_id}\nБустер: {row[1]}\nСтатус: {row[2]}",
        reply_markup=kb
    )
    await state.clear()

# ---------------- BOOST ORDER ----------------

@dp.callback_query(lambda c: c.data == "boost")
async def choose_booster(callback: types.CallbackQuery):

    user = callback.from_user.id

    if user in cooldowns and time.time() - cooldowns[user] < 36000:
        await callback.answer("Вы уже отправляли заказ")
        return

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👤 Алекс", callback_data="booster_alex")],
        [InlineKeyboardButton(text="👤 Джек", callback_data="booster_jack")],
        [InlineKeyboardButton(text="👤 Трифан", callback_data="booster_trifan")],
        [InlineKeyboardButton(text="⬅ Назад", callback_data="back")]
    ])

    await callback.message.edit_caption(caption="Выберите бустера", reply_markup=kb)

@dp.callback_query(lambda c: c.data.startswith("booster_"))
async def booster_selected(callback: types.CallbackQuery, state: FSMContext):

    booster_key = callback.data.split("_")[1]

    await state.update_data(booster=BOOSTERS[booster_key])

    await callback.message.edit_caption(caption="1️⃣ Класс машины")
    await state.set_state(OrderState.car_class)

@dp.message(OrderState.car_class)
async def car_class(message: types.Message, state: FSMContext):

    await state.update_data(car_class=message.text)

    await message.answer("2️⃣ Текущие очки")

    await state.set_state(OrderState.current_points)

@dp.message(OrderState.current_points)
async def current_points(message: types.Message, state: FSMContext):

    await state.update_data(current_points=int(message.text))

    await message.answer("3️⃣ Целевые очки")

    await state.set_state(OrderState.target_points)

@dp.message(OrderState.target_points)
async def target_points(message: types.Message, state: FSMContext):

    data = await state.get_data()

    diff = int(message.text) - data["current_points"]

    price = round((diff/1000)*100)

    await message.answer(f"💰 Предварительная цена: {price} RUB")

    user_id = message.from_user.id
    username = message.from_user.username

    order_id = int(time.time())

    orders[order_id] = {
        "user_id": user_id,
        "booster": data["booster"],
        "status": "active"
    }

    cursor.execute(
"INSERT INTO orders_log VALUES(?,?,?,?,?,?,?,?)",
(
order_id,
username,
data["booster"],
data["car_class"],
data["current_points"],
int(message.text),
price,
"active"
)
)

    db.commit()

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Взять заказ", callback_data=f"take_{order_id}")],
        [InlineKeyboardButton(text="❌ Отказаться", callback_data=f"decline_{order_id}")],
        [InlineKeyboardButton(text="🔄 Передать заказ", callback_data=f"transfer_{order_id}")]
    ])

    msg = await bot.send_message(
        GROUP_ID,
f"""
🚨 НОВЫЙ ЗАКАЗ #{order_id}

👤 Клиент: @{username}

👨‍🔧 Бустер: {data['booster']}

🏎 Класс: {data['car_class']}

🏁 {data['current_points']} → {message.text}

💰 Цена: {price} RUB
""",
reply_markup=keyboard)

    orders[order_id]["msg_id"] = msg.message_id

    cooldowns[user_id] = time.time()

    await message.answer("Заявка отправлена")

    await state.clear()

# ---------------- FINISH ORDER ----------------

@dp.callback_query(lambda c: c.data.startswith("finish_"))
async def finish_order(callback: types.CallbackQuery):

    order_id = int(callback.data.split("_")[1])

    if orders[order_id]["status"] != "active":
        await callback.answer("Заказ уже обработан")
        return

    orders[order_id]["status"] = "completed"

    msg_id = orders[order_id]["msg_id"]

    try:
        await bot.delete_message(GROUP_ID,msg_id)
    except:
        pass

    cursor.execute(
"UPDATE orders_log SET status=? WHERE id=?",
("completed",order_id)
)

    db.commit()

    user_id = orders[order_id]["user_id"]

    review_button = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⭐ Оставить отзыв", callback_data=f"review_after_{orders[order_id]['booster']}")]
    ])

    await bot.send_message(
        user_id,
        "🏁 Буст завершён\n\nОставьте отзыв",
        reply_markup=review_button
    )

# ---------------- REVIEW ----------------

@dp.callback_query(lambda c: c.data.startswith("review_after_"))
async def leave_review(callback: types.CallbackQuery, state: FSMContext):

    booster = callback.data.split("_",2)[2]

    await state.update_data(booster=booster)

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⭐", callback_data="rate_1")],
        [InlineKeyboardButton(text="⭐⭐", callback_data="rate_2")],
        [InlineKeyboardButton(text="⭐⭐⭐", callback_data="rate_3")],
        [InlineKeyboardButton(text="⭐⭐⭐⭐", callback_data="rate_4")],
        [InlineKeyboardButton(text="⭐⭐⭐⭐⭐", callback_data="rate_5")]
    ])

    await callback.message.edit_text("Поставьте оценку", reply_markup=kb)

    await state.set_state(ReviewState.rating)

@dp.callback_query(lambda c: c.data.startswith("rate_"))
async def review_rating(callback: types.CallbackQuery, state: FSMContext):

    await state.update_data(rating=int(callback.data.split("_")[1]))

    await callback.message.edit_text("Напишите отзыв")

    await state.set_state(ReviewState.text)

@dp.message(ReviewState.text)
async def review_text(message: types.Message, state: FSMContext):

    data = await state.get_data()

    user = message.from_user.username or str(message.from_user.id)

    cursor.execute(
"INSERT INTO reviews(booster,rating,text,user) VALUES(?,?,?,?)",
(data["booster"],data["rating"],message.text,user)
)

    db.commit()

    await state.clear()

    photo = FSInputFile("start.jpg")

    await message.answer_photo(
        photo,
        caption="⭐ Спасибо за отзыв!",
        reply_markup=main_menu()
    )


# ---------------- BACK ----------------

@dp.callback_query(lambda c: c.data == "back")
async def back_menu(callback: types.CallbackQuery):

    photo = FSInputFile("start.jpg")

    text = """
🏁 БУСТ ОТ НОМЕРОГРАМ

⚡ Быстро
🔒 Безопасно
🏆 Опытные бустеры
"""

    media = InputMediaPhoto(media=photo, caption=text)

    await callback.message.edit_media(media, reply_markup=main_menu())


# ---------------- BOOSTERS ----------------

@dp.callback_query(lambda c: c.data == "boosters")
async def boosters(callback: types.CallbackQuery):

    text = "👨‍🔧 Бустеры\n\n"

    for name in ["Алекс","Джек","Трифан"]:

        # рейтинг и количество отзывов
        cursor.execute(
            "SELECT AVG(rating), COUNT(*) FROM reviews WHERE booster=?",
            (name,)
        )
        avg, reviews_count = cursor.fetchone()

        rating = round(avg,2) if avg else 0

        # количество завершённых заказов
        cursor.execute(
            "SELECT COUNT(*) FROM orders_log WHERE booster=? AND status='completed'",
            (name,)
        )
        orders_count = cursor.fetchone()[0]

        text += f"{name}\n⭐ Рейтинг: {rating}\n📝 Отзывов: {reviews_count}\n🏁 Заказов: {orders_count}\n\n"

    await callback.message.edit_caption(caption=text, reply_markup=back())


# ---------------- REVIEWS VIEW ----------------

@dp.callback_query(lambda c: c.data == "reviews")
async def reviews(callback: types.CallbackQuery):

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Алекс", callback_data="reviews_Алекс")],
        [InlineKeyboardButton(text="Джек", callback_data="reviews_Джек")],
        [InlineKeyboardButton(text="Трифан", callback_data="reviews_Трифан")],
        [InlineKeyboardButton(text="⬅ Назад", callback_data="back")]
    ])

    await callback.message.edit_caption(
        caption="Выберите бустера",
        reply_markup=kb
    )


@dp.callback_query(lambda c: c.data.startswith("reviews_"))
async def reviews_booster(callback: types.CallbackQuery):

    booster = callback.data.split("_",1)[1]

    cursor.execute(
        "SELECT rating,text,user FROM reviews WHERE booster=? ORDER BY id DESC LIMIT 10",
        (booster,)
    )

    rows = cursor.fetchall()

    if not rows:
        await callback.message.edit_caption(
            caption="Отзывов пока нет",
            reply_markup=back()
        )
        return

    text = f"⭐ Отзывы о {booster}\n\n"

    for rating,review,user in rows:
        stars = "⭐" * rating
        text += f"{stars}\n{review}\n— @{user}\n\n"

    await callback.message.edit_caption(
        caption=text,
        reply_markup=back()
    )


# ---------------- FAQ ----------------

@dp.callback_query(lambda c: c.data == "faq")
async def faq(callback: types.CallbackQuery):

    text = """
❓ FAQ

💰 Цена
100 рублей за 1000 очков

📦 Как проходит заказ
Вы оставляете заявку → бустер берет заказ → после выполнения оставляете отзыв

🔒 Безопасность
Мы не используем читы и не нарушаем правила игры
"""

    await callback.message.edit_caption(caption=text, reply_markup=back())


# ---------------- MY ORDERS ----------------

@dp.callback_query(lambda c: c.data == "my_orders")
async def my_orders(callback: types.CallbackQuery):

    username = callback.from_user.username

    cursor.execute(
        "SELECT id,booster,price,status FROM orders_log WHERE user=? ORDER BY id DESC",
        (username,)
    )

    rows = cursor.fetchall()

    if not rows:
        await callback.message.edit_caption(caption="У вас пока нет заказов", reply_markup=back())
        return

    text = "📦 Ваши заказы\n\n"

    for oid,booster,price,status in rows:
        text += f"""
Заказ #{oid}
Бустер: {booster}
Цена: {price} RUB
Статус: {status}

"""

    await callback.message.edit_caption(caption=text, reply_markup=back())


# ---------------- TAKE ORDER ----------------

@dp.callback_query(lambda c: c.data.startswith("take_"))
async def take_order(callback: types.CallbackQuery):

    order_id = int(callback.data.split("_")[1])

    if orders.get(order_id) is None:
        return

    if orders[order_id]["status"] != "active":
        await callback.answer("Заказ уже обработан")
        return

    booster = orders[order_id]["booster"]

    if callback.from_user.username != BOOSTER_TAGS[booster].replace("@",""):
        await callback.answer("Этот заказ не для вас", show_alert=True)
        return

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🏁 Завершить заказ", callback_data=f"finish_{order_id}")]
    ])

    try:
        await callback.message.edit_reply_markup(reply_markup=keyboard)
    except:
        pass

    await bot.send_message(
        orders[order_id]["user_id"],
        "✅ Ваш заказ принят. Бустер скоро свяжется с вами."
    )


# ---------------- DECLINE ORDER ----------------

@dp.callback_query(lambda c: c.data.startswith("decline_"))
async def decline_order(callback: types.CallbackQuery, state: FSMContext):

    order_id = int(callback.data.split("_")[1])

    await state.update_data(order_id=order_id)

    await callback.message.answer("Напишите причину отказа")

    await state.set_state(DeclineState.reason)


@dp.message(DeclineState.reason)
async def decline_reason(message: types.Message, state: FSMContext):

    data = await state.get_data()
    order_id = data.get("order_id")

    if not order_id or order_id not in orders:
        await state.clear()
        await message.answer("Ошибка заказа")
        return

    orders[order_id]["status"] = "declined"

    cursor.execute(
        "UPDATE orders_log SET status=? WHERE id=?",
        ("declined", order_id)
    )
    db.commit()

    try:
        await bot.delete_message(GROUP_ID, orders[order_id]["msg_id"])
    except:
        pass

    # уведомляем клиента и возвращаем в главное меню
    user_id = orders[order_id]["user_id"]

    photo = FSInputFile("start.jpg")

    await bot.send_photo(
        user_id,
        photo,
        caption=f"❌ Бустер отказался от заказа\nПричина: {message.text}\n\n🏁 БУСТ ОТ НОМЕРОГРАМ",
        reply_markup=main_menu()
    )

    # подтверждение бустеру
    await message.answer("❌ Отказ отправлен")

    await state.clear()


# ---------------- ADMIN DELETE ORDER ----------------

@dp.callback_query(lambda c: c.data.startswith("admin_delete_"))
async def admin_delete_order(callback: types.CallbackQuery):

    order_id = int(callback.data.split("_")[2])

    # удалить сообщение из группы
    if order_id in orders:
        msg_id = orders[order_id].get("msg_id")
        if msg_id:
            try:
                await bot.delete_message(GROUP_ID, msg_id)
            except:
                pass
        del orders[order_id]

    # удалить из базы
    cursor.execute("DELETE FROM orders_log WHERE id=?", (order_id,))
    db.commit()

    await callback.message.edit_text("✅ Заказ полностью удалён")


@dp.callback_query(lambda c: c.data == "admin_back")
async def admin_back(callback: types.CallbackQuery):

    await callback.message.edit_text("Введите номер заказа")

# ---------------- TRANSFER ----------------

@dp.callback_query(lambda c: c.data.startswith("transfer_"))
async def transfer(callback: types.CallbackQuery):

    await callback.message.answer("Напишите @username бустера которому передать заказ")

# ---------------- RUN ----------------

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())