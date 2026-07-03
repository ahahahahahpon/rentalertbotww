import telebot
from telebot import types
import json
import os
from datetime import datetime

# Лучше задавать через переменные окружения на VPS:
# export BOT_TOKEN="..."
# export ADMIN_ID="7976124416"
TOKEN = os.environ.get("BOT_TOKEN", "8294836523:AAFCGS9YNrroJIIHcgkWz8RZZ2FDb476HVk")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "7976124416"))

bot = telebot.TeleBot(TOKEN, parse_mode="HTML")
DB_FILE = "rent_bot_db.json"

DEFAULT_NFTS = [
    {"username": "@soltaba", "title": "отпускал"},
    {"username": "@vagonker", "title": "вагончик"},
    {"username": "@preverbal", "title": "превербовал"},
    {"username": "@bayukanie", "title": "баюкакание"},
    {"username": "@perecek", "title": "пересек"},
    {"username": "@nasedanie", "title": "наседания"},
    {"username": "@otvazhnyy", "title": "отважный"},
    {"username": "@nihrenovyi", "title": "нихреновый"},
    {"username": "@obizhennaya", "title": "обиженная"},
    {"username": "@vipovskyi", "title": "виповский"},
    {"username": "@razrezalin", "title": "разрезалин"},
    {"username": "@otomstila", "title": "отомстила"},
    {"username": "@umbralord", "title": "повелитель тьмы"},
    {"username": "@godrnode", "title": "бог узлов"},
    {"username": "@regalterror", "title": "королевский террор"},
    {"username": "@xyiarit", "title": "хуярит"},
    {"username": "@swatnulsia", "title": "сватнулся"},
    {"username": "@koldyet", "title": "колдует транслит"},
    {"username": "@docketing", "title": "регистрация, 15 TON ставка"},
    {"username": "@obvinil", "title": "обвинил"},
    {"username": "@nefigovyi", "title": "не фиговый"},
    {"username": "@utashchil", "title": "утащил"},
    {"username": "@dostoynyy", "title": "достойный"},
    {"username": "@otlizavay", "title": "отлизывай"},
    {"username": "@princelyr", "title": "50 TON ставка, княжеский"},
    {"username": "@zaaebal", "title": "заебал"},
]

DEFAULT_PRICES = {
    "day": {"rub": 30.0, "ton": 0.24, "name": "1 день"},
    "week": {"rub": 100.0, "ton": 0.8, "name": "1 неделя"},
    "month": {"rub": 300.0, "ton": 2.4, "name": "1 месяц"},
}

DEFAULT_SETTINGS = {
    "welcome": "👋 <b>Добро пожаловать в бот аренды NFT-юзов!</b>\n\nВыберите действие:",
    "rent_title": "🛒 <b>Аренда NFT-юзов</b>\n\nНажмите на нужные юзы, они добавятся в корзину.",
    "rules": "📖 <b>Правила аренды</b>\n\n1. Выберите NFT-юзы.\n2. Добавьте их в корзину.\n3. Выберите срок аренды.\n4. Выберите оплату балансом или создайте заказ без оплаты.\n5. Администратор примет заказ и свяжется с вами.",
    "support": "☎️ <b>Поддержка</b>\n\nНапишите администратору.",
}

DEFAULT_IMAGES = {
    "welcome": None,
    "rent": None,
    "rules": None,
    "support": None,
}

user_cart = {}
waiting_promo = set()
admin_state = {}
checkout_state = {}


def load_db():
    if not os.path.exists(DB_FILE):
        db = {}
    else:
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                db = json.load(f)
        except Exception:
            db = {}

    db.setdefault("orders", [])
    db.setdefault("promocodes", {})
    db.setdefault("users", {})
    db.setdefault("nfts", DEFAULT_NFTS)
    db.setdefault("prices", DEFAULT_PRICES)
    db.setdefault("settings", DEFAULT_SETTINGS)
    db.setdefault("images", DEFAULT_IMAGES)

    if not isinstance(db.get("nfts"), list) or not db["nfts"]:
        db["nfts"] = DEFAULT_NFTS
    for key, value in DEFAULT_PRICES.items():
        db["prices"].setdefault(key, value)
    for key, value in DEFAULT_SETTINGS.items():
        db["settings"].setdefault(key, value)
    for key, value in DEFAULT_IMAGES.items():
        db["images"].setdefault(key, value)

    for uid, u in db.get("users", {}).items():
        u.setdefault("balance", 0.0)
        u.setdefault("discount", 0)

    save_db(db)
    return db


def save_db(db):
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)


def register_user(user):
    db = load_db()
    uid = str(user.id)
    db["users"].setdefault(uid, {})
    db["users"][uid].update({
        "id": user.id,
        "username": user.username or "без username",
        "first_name": user.first_name or "",
        "last_seen": datetime.now().strftime("%d.%m.%Y %H:%M"),
    })
    db["users"][uid].setdefault("discount", 0)
    db["users"][uid].setdefault("balance", 0.0)
    save_db(db)


def get_user_record(user_id):
    db = load_db()
    return db.get("users", {}).get(str(user_id), {})


def get_discount(user_id):
    return int(get_user_record(user_id).get("discount", 0))


def get_balance(user_id):
    return round(float(get_user_record(user_id).get("balance", 0)), 2)


def change_balance(user_id, amount):
    db = load_db()
    uid = str(user_id)
    db["users"].setdefault(uid, {"id": int(user_id), "username": "неизвестно", "discount": 0, "balance": 0.0})
    current = float(db["users"][uid].get("balance", 0))
    db["users"][uid]["balance"] = round(current + float(amount), 2)
    save_db(db)
    return db["users"][uid]["balance"]


def set_discount(user_id, discount):
    db = load_db()
    db["users"].setdefault(str(user_id), {"id": user_id})
    db["users"][str(user_id)]["discount"] = int(discount)
    save_db(db)


def price_with_discount(price, discount):
    rub = round(float(price["rub"]) * (100 - discount) / 100, 2)
    ton = round(float(price["ton"]) * (100 - discount) / 100, 3)
    return rub, ton


def rub_text(rub):
    rub = round(float(rub), 2)
    return f"{int(rub)}₽" if rub.is_integer() else f"{rub}₽"


def money_text(rub, ton=None):
    if ton is None:
        return rub_text(rub)
    return f"{rub_text(rub)} или {ton} TON"


def safe_edit(call, text, reply_markup=None):
    try:
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=reply_markup)
    except Exception:
        bot.send_message(call.message.chat.id, text, reply_markup=reply_markup)


def answer(call, text=None):
    try:
        bot.answer_callback_query(call.id, text or "")
    except Exception:
        pass


def send_or_edit_screen(chat_id, key, text, reply_markup=None, call=None):
    db = load_db()
    image_id = db.get("images", {}).get(key)
    if call and not image_id:
        return safe_edit(call, text, reply_markup)
    if image_id:
        try:
            bot.send_photo(chat_id, image_id, caption=text, reply_markup=reply_markup)
            return
        except Exception:
            pass
    bot.send_message(chat_id, text, reply_markup=reply_markup)


def main_menu(user_id=None):
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(types.InlineKeyboardButton("🛒 Арендовать NFT", callback_data="menu_rent"))
    kb.add(types.InlineKeyboardButton("👤 Профиль", callback_data="menu_profile"), types.InlineKeyboardButton("🎟 Промокоды", callback_data="menu_promo"))
    kb.add(types.InlineKeyboardButton("📖 Правила", callback_data="menu_rules"), types.InlineKeyboardButton("☎️ Поддержка", callback_data="menu_support"))
    if user_id == ADMIN_ID:
        kb.add(types.InlineKeyboardButton("👑 Админ-панель", callback_data="admin_menu"))
    return kb


def back_main_button():
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("⬅️ Главное меню", callback_data="main_menu"))
    return kb


def admin_keyboard():
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(types.InlineKeyboardButton("📦 Заказы", callback_data="admin_orders"))
    kb.add(types.InlineKeyboardButton("📝 NFT", callback_data="admin_nfts"), types.InlineKeyboardButton("💰 Цены", callback_data="admin_prices"))
    kb.add(types.InlineKeyboardButton("💳 Балансы", callback_data="admin_balance"), types.InlineKeyboardButton("🎟 Промокоды", callback_data="admin_promos"))
    kb.add(types.InlineKeyboardButton("🖼 Картинки", callback_data="admin_images"), types.InlineKeyboardButton("✏️ Тексты", callback_data="admin_texts"))
    kb.add(types.InlineKeyboardButton("📊 Статистика", callback_data="admin_stats"))
    kb.add(types.InlineKeyboardButton("⬅️ Главное меню", callback_data="main_menu"))
    return kb


def back_admin_button():
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("⬅️ Админ-панель", callback_data="admin_menu"))
    return kb


def send_main(chat_id, user_id):
    db = load_db()
    send_or_edit_screen(chat_id, "welcome", db["settings"]["welcome"], main_menu(user_id))


def show_rent_menu(chat_id, message_id=None):
    db = load_db()
    kb = types.InlineKeyboardMarkup(row_width=1)
    for i, item in enumerate(db["nfts"]):
        kb.add(types.InlineKeyboardButton(f"⚪️ {item['username']} — {item['title']}", callback_data=f"add_{i}"))
    kb.add(types.InlineKeyboardButton("🧺 Корзина", callback_data="cart"))
    kb.add(types.InlineKeyboardButton("⬅️ Главное меню", callback_data="main_menu"))
    text = db["settings"].get("rent_title", DEFAULT_SETTINGS["rent_title"])
    if message_id and not db.get("images", {}).get("rent"):
        try:
            bot.edit_message_text(text, chat_id, message_id, reply_markup=kb)
        except Exception:
            bot.send_message(chat_id, text, reply_markup=kb)
    else:
        send_or_edit_screen(chat_id, "rent", text, kb)


def cart_text(user_id):
    cart = user_cart.get(user_id, [])
    if not cart:
        return "🧺 <b>Корзина пустая</b>"
    text = "🧺 <b>Корзина</b>\n\n"
    for item in cart:
        text += f"• {item['username']} — {item['title']}\n"
    text += f"\nВсего: <b>{len(cart)}</b> NFT"
    return text


def cart_keyboard(user_id):
    db = load_db()
    discount = get_discount(user_id)
    kb = types.InlineKeyboardMarkup(row_width=1)
    for key, price in db["prices"].items():
        rub, ton = price_with_discount(price, discount)
        kb.add(types.InlineKeyboardButton(f"{price['name']} — {money_text(rub, ton)}", callback_data=f"period_{key}"))
    kb.add(types.InlineKeyboardButton("🗑 Очистить корзину", callback_data="clear_cart"))
    kb.add(types.InlineKeyboardButton("⬅️ Назад к списку", callback_data="menu_rent"))
    return kb


def checkout_keyboard():
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(types.InlineKeyboardButton("💳 Оплатить балансом", callback_data="pay_balance"))
    kb.add(types.InlineKeyboardButton("📩 Создать заказ без оплаты", callback_data="pay_manual"))
    kb.add(types.InlineKeyboardButton("⬅️ Назад в корзину", callback_data="cart"))
    return kb


def create_order(user, draft, payment_type):
    db = load_db()
    status = "paid_balance" if payment_type == "balance" else "active"
    order = {
        "id": len(db["orders"]) + 1,
        "user_id": user.id,
        "username": user.username or "без username",
        "items": draft["items"],
        "period": draft["period"],
        "rub": draft["rub"],
        "ton": draft["ton"],
        "discount": draft["discount"],
        "payment_type": payment_type,
        "status": status,
        "created_at": datetime.now().strftime("%d.%m.%Y %H:%M"),
    }
    db["orders"].append(order)
    save_db(db)
    return order


def order_admin_notify(order):
    pay = "💳 баланс бота" if order.get("payment_type") == "balance" else "📩 без оплаты / взять заказ"
    text = (
        "🔔 <b>Новый заказ</b>\n\n"
        f"Заказ: <b>#{order['id']}</b>\n"
        f"Пользователь: @{order['username']}\n"
        f"ID: <code>{order['user_id']}</code>\n"
        f"Срок: <b>{order['period']}</b>\n"
        f"Оплата: <b>{pay}</b>\n"
        f"Скидка: <b>{order['discount']}%</b>\n"
        f"Сумма: <b>{money_text(order['rub'], order['ton'])}</b>\n\n"
        "<b>NFT:</b>\n"
    )
    for item in order["items"]:
        text += f"• {item['username']} — {item['title']}\n"
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(types.InlineKeyboardButton("✅ Взять", callback_data=f"take_{order['id']}"))
    kb.add(types.InlineKeyboardButton("✅ Завершить", callback_data=f"complete_{order['id']}"))
    kb.add(types.InlineKeyboardButton("❌ Отменить", callback_data=f"cancel_{order['id']}"))
    bot.send_message(ADMIN_ID, text, reply_markup=kb)


def show_profile(call):
    db = load_db()
    uid = call.from_user.id
    orders = [o for o in db["orders"] if int(o["user_id"]) == uid]
    active = [o for o in orders if o["status"] in ["active", "taken", "paid_balance"]]
    completed = [o for o in orders if o["status"] == "completed"]
    cancelled = [o for o in orders if o["status"] == "cancelled"]
    discount = get_discount(uid)
    balance = get_balance(uid)
    text = (
        "👤 <b>Профиль</b>\n\n"
        f"ID: <code>{uid}</code>\n"
        f"💳 Баланс: <b>{rub_text(balance)}</b>\n"
        f"Всего заказов: <b>{len(orders)}</b>\n"
        f"🟢 Действующие: <b>{len(active)}</b>\n"
        f"✅ Завершённые: <b>{len(completed)}</b>\n"
        f"❌ Отменённые: <b>{len(cancelled)}</b>\n"
        f"🎟 Скидка: <b>{discount}%</b>\n"
    )
    if active:
        text += "\n<b>Действующие заказы:</b>\n"
        for o in active[-5:]:
            text += f"#{o['id']} — {o['period']} — {money_text(o['rub'], o['ton'])}\n"
    safe_edit(call, text, back_main_button())


def admin_only(call):
    if call.from_user.id != ADMIN_ID:
        answer(call, "Нет доступа")
        return False
    return True


@bot.message_handler(commands=["start"])
def start(message):
    register_user(message.from_user)
    send_main(message.chat.id, message.from_user.id)


@bot.message_handler(commands=["admin"])
def admin(message):
    register_user(message.from_user)
    if message.from_user.id != ADMIN_ID:
        return bot.send_message(message.chat.id, "⛔ У вас нет доступа.")
    bot.send_message(message.chat.id, "👑 <b>Админ-панель</b>", reply_markup=admin_keyboard())


@bot.callback_query_handler(func=lambda call: call.data == "main_menu")
def cb_main(call):
    register_user(call.from_user)
    answer(call)
    db = load_db()
    if db.get("images", {}).get("welcome"):
        send_or_edit_screen(call.message.chat.id, "welcome", db["settings"]["welcome"], main_menu(call.from_user.id))
    else:
        safe_edit(call, db["settings"]["welcome"], main_menu(call.from_user.id))


@bot.callback_query_handler(func=lambda call: call.data == "menu_rent")
def cb_rent(call):
    register_user(call.from_user)
    answer(call)
    show_rent_menu(call.message.chat.id, call.message.message_id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("add_"))
def cb_add(call):
    register_user(call.from_user)
    uid = call.from_user.id
    index = int(call.data.split("_")[1])
    db = load_db()
    if index >= len(db["nfts"]):
        return answer(call, "NFT не найден")
    user_cart.setdefault(uid, [])
    item = db["nfts"][index]
    if item not in user_cart[uid]:
        user_cart[uid].append(item)
        answer(call, f"✅ Добавлено. В корзине: {len(user_cart[uid])}")
    else:
        answer(call, "Уже в корзине")


@bot.callback_query_handler(func=lambda call: call.data == "cart")
def cb_cart(call):
    register_user(call.from_user)
    answer(call)
    safe_edit(call, cart_text(call.from_user.id), cart_keyboard(call.from_user.id))


@bot.callback_query_handler(func=lambda call: call.data == "clear_cart")
def cb_clear_cart(call):
    user_cart[call.from_user.id] = []
    checkout_state.pop(call.from_user.id, None)
    answer(call, "Корзина очищена")
    safe_edit(call, cart_text(call.from_user.id), cart_keyboard(call.from_user.id))


@bot.callback_query_handler(func=lambda call: call.data.startswith("period_"))
def cb_period(call):
    register_user(call.from_user)
    answer(call)
    period = call.data.split("_")[1]
    uid = call.from_user.id
    cart = user_cart.get(uid, [])
    if not cart:
        return safe_edit(call, "🧺 Корзина пустая", back_main_button())
    db = load_db()
    price = db["prices"][period]
    discount = get_discount(uid)
    rub_one, ton_one = price_with_discount(price, discount)
    draft = {
        "items": list(cart),
        "period": price["name"],
        "rub": round(rub_one * len(cart), 2),
        "ton": round(ton_one * len(cart), 3),
        "discount": discount,
    }
    checkout_state[uid] = draft
    text = (
        "💰 <b>Выберите способ оплаты</b>\n\n"
        f"Срок: <b>{draft['period']}</b>\n"
        f"NFT: <b>{len(cart)}</b>\n"
        f"Сумма: <b>{money_text(draft['rub'], draft['ton'])}</b>\n"
        f"Ваш баланс: <b>{rub_text(get_balance(uid))}</b>\n\n"
        "Можно оплатить балансом бота или просто создать заказ, чтобы администратор взял его вручную."
    )
    safe_edit(call, text, checkout_keyboard())


@bot.callback_query_handler(func=lambda call: call.data == "pay_balance")
def cb_pay_balance(call):
    register_user(call.from_user)
    answer(call)
    uid = call.from_user.id
    draft = checkout_state.get(uid)
    if not draft:
        return safe_edit(call, "Заказ устарел. Соберите корзину заново.", back_main_button())
    balance = get_balance(uid)
    if balance < draft["rub"]:
        return safe_edit(call, f"❌ Недостаточно баланса. Нужно {rub_text(draft['rub'])}, у вас {rub_text(balance)}.", checkout_keyboard())
    change_balance(uid, -draft["rub"])
    order = create_order(call.from_user, draft, "balance")
    user_cart[uid] = []
    checkout_state.pop(uid, None)
    text = (
        "✅ <b>Заказ оплачен балансом!</b>\n\n"
        f"Номер: <b>#{order['id']}</b>\n"
        f"Срок: <b>{order['period']}</b>\n"
        f"Списано: <b>{rub_text(order['rub'])}</b>\n"
        f"Остаток баланса: <b>{rub_text(get_balance(uid))}</b>\n\n"
        "Администратор получил уведомление."
    )
    safe_edit(call, text, back_main_button())
    order_admin_notify(order)


@bot.callback_query_handler(func=lambda call: call.data == "pay_manual")
def cb_pay_manual(call):
    register_user(call.from_user)
    answer(call)
    uid = call.from_user.id
    draft = checkout_state.get(uid)
    if not draft:
        return safe_edit(call, "Заказ устарел. Соберите корзину заново.", back_main_button())
    order = create_order(call.from_user, draft, "manual")
    user_cart[uid] = []
    checkout_state.pop(uid, None)
    text = (
        "✅ <b>Заказ создан!</b>\n\n"
        f"Номер: <b>#{order['id']}</b>\n"
        f"Срок: <b>{order['period']}</b>\n"
        f"Сумма: <b>{money_text(order['rub'], order['ton'])}</b>\n\n"
        "Администратор получил уведомление."
    )
    safe_edit(call, text, back_main_button())
    order_admin_notify(order)


@bot.callback_query_handler(func=lambda call: call.data == "menu_profile")
def cb_profile(call):
    register_user(call.from_user)
    answer(call)
    show_profile(call)


@bot.callback_query_handler(func=lambda call: call.data == "menu_promo")
def cb_promo(call):
    register_user(call.from_user)
    answer(call)
    waiting_promo.add(call.from_user.id)
    safe_edit(call, "🎟 <b>Промокод</b>\n\nВведите промокод одним сообщением.", back_main_button())


@bot.callback_query_handler(func=lambda call: call.data == "menu_rules")
def cb_rules(call):
    answer(call)
    db = load_db()
    send_or_edit_screen(call.message.chat.id, "rules", db["settings"]["rules"], back_main_button(), call=None)


@bot.callback_query_handler(func=lambda call: call.data == "menu_support")
def cb_support(call):
    answer(call)
    db = load_db()
    send_or_edit_screen(call.message.chat.id, "support", db["settings"]["support"], back_main_button(), call=None)


@bot.callback_query_handler(func=lambda call: call.data == "admin_menu")
def cb_admin_menu(call):
    if not admin_only(call):
        return
    answer(call)
    safe_edit(call, "👑 <b>Админ-панель</b>", admin_keyboard())


@bot.callback_query_handler(func=lambda call: call.data == "admin_balance")
def cb_admin_balance(call):
    if not admin_only(call):
        return
    answer(call)
    admin_state[ADMIN_ID] = {"action": "add_balance"}
    text = (
        "💳 <b>Выдача баланса</b>\n\n"
        "Отправьте так:\n"
        "<code>123456789 500</code>\n\n"
        "Где первое — ID пользователя, второе — сумма в рублях.\n"
        "Можно списать баланс отрицательным числом: <code>123456789 -100</code>"
    )
    safe_edit(call, text, back_admin_button())


@bot.callback_query_handler(func=lambda call: call.data == "admin_texts")
def cb_admin_texts(call):
    if not admin_only(call):
        return
    answer(call)
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(types.InlineKeyboardButton("✏️ Главное меню", callback_data="text_edit_welcome"))
    kb.add(types.InlineKeyboardButton("✏️ Экран аренды", callback_data="text_edit_rent_title"))
    kb.add(types.InlineKeyboardButton("✏️ Правила", callback_data="text_edit_rules"))
    kb.add(types.InlineKeyboardButton("✏️ Поддержка", callback_data="text_edit_support"))
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin_menu"))
    safe_edit(call, "✏️ <b>Редактирование надписей</b>\n\nВыберите текст, который хотите изменить.", kb)


@bot.callback_query_handler(func=lambda call: call.data.startswith("text_edit_"))
def cb_text_edit(call):
    if not admin_only(call):
        return
    answer(call)
    key = call.data.replace("text_edit_", "")
    admin_state[ADMIN_ID] = {"action": "edit_text", "key": key}
    db = load_db()
    current = db["settings"].get(key, "")
    safe_edit(call, f"✏️ <b>Новый текст</b>\n\nСейчас:\n<code>{current}</code>\n\nОтправьте новый текст одним сообщением. HTML-теги типа &lt;b&gt; можно использовать.", back_admin_button())


@bot.callback_query_handler(func=lambda call: call.data == "admin_images")
def cb_admin_images(call):
    if not admin_only(call):
        return
    answer(call)
    kb = types.InlineKeyboardMarkup(row_width=1)
    for key, name in [("welcome", "Главное меню"), ("rent", "Экран аренды"), ("rules", "Правила"), ("support", "Поддержка")]:
        kb.add(types.InlineKeyboardButton(f"🖼 Поставить: {name}", callback_data=f"image_set_{key}"))
        kb.add(types.InlineKeyboardButton(f"🗑 Убрать: {name}", callback_data=f"image_remove_{key}"))
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin_menu"))
    safe_edit(call, "🖼 <b>Картинки экранов</b>\n\nВыберите экран и отправьте картинку после нажатия.", kb)


@bot.callback_query_handler(func=lambda call: call.data.startswith("image_set_"))
def cb_image_set(call):
    if not admin_only(call):
        return
    answer(call)
    key = call.data.replace("image_set_", "")
    admin_state[ADMIN_ID] = {"action": "set_image", "key": key}
    safe_edit(call, "🖼 Отправьте картинку следующим сообщением. Бот сохранит её file_id и будет показывать на выбранном экране.", back_admin_button())


@bot.callback_query_handler(func=lambda call: call.data.startswith("image_remove_"))
def cb_image_remove(call):
    if not admin_only(call):
        return
    answer(call)
    key = call.data.replace("image_remove_", "")
    db = load_db()
    db["images"][key] = None
    save_db(db)
    safe_edit(call, "✅ Картинка убрана.", back_admin_button())


@bot.callback_query_handler(func=lambda call: call.data == "admin_orders")
def cb_admin_orders(call):
    if not admin_only(call):
        return
    answer(call)
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(types.InlineKeyboardButton("🟢 Активные", callback_data="orders_active"), types.InlineKeyboardButton("🟡 В работе", callback_data="orders_taken"))
    kb.add(types.InlineKeyboardButton("💳 Оплачены", callback_data="orders_paid_balance"), types.InlineKeyboardButton("✅ Завершённые", callback_data="orders_completed"))
    kb.add(types.InlineKeyboardButton("❌ Отменённые", callback_data="orders_cancelled"), types.InlineKeyboardButton("📦 Все", callback_data="orders_all"))
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin_menu"))
    safe_edit(call, "📦 <b>Заказы</b>\n\nВыберите раздел:", kb)


@bot.callback_query_handler(func=lambda call: call.data.startswith("orders_"))
def cb_orders_list(call):
    if not admin_only(call):
        return
    answer(call)
    status = call.data.replace("orders_", "")
    db = load_db()
    orders = db["orders"]
    if status != "all":
        orders = [o for o in orders if o["status"] == status]
    orders = orders[-20:]
    text = "📦 <b>Заказы</b>\n\n"
    if not orders:
        text += "Пока пусто."
    else:
        for o in orders:
            pay = "баланс" if o.get("payment_type") == "balance" else "ручной"
            text += f"#{o['id']} | @{o['username']} | {o['status']} | {pay} | {money_text(o['rub'], o.get('ton'))}\n"
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin_orders"))
    safe_edit(call, text, kb)


def update_order_status(call, new_status, user_message, admin_message):
    if not admin_only(call):
        return
    answer(call)
    order_id = int(call.data.split("_")[1])
    db = load_db()
    for order in db["orders"]:
        if int(order["id"]) == order_id:
            order["status"] = new_status
            save_db(db)
            bot.send_message(call.message.chat.id, admin_message.format(id=order_id))
            bot.send_message(order["user_id"], user_message.format(id=order_id))
            return
    bot.send_message(call.message.chat.id, "Заказ не найден.")


@bot.callback_query_handler(func=lambda call: call.data.startswith("take_"))
def cb_take(call):
    update_order_status(call, "taken", "✅ Ваш заказ #{id} взят администратором.", "✅ Заказ #{id} взят.")


@bot.callback_query_handler(func=lambda call: call.data.startswith("complete_"))
def cb_complete(call):
    update_order_status(call, "completed", "✅ Ваш заказ #{id} завершён.", "✅ Заказ #{id} завершён.")


@bot.callback_query_handler(func=lambda call: call.data.startswith("cancel_"))
def cb_cancel(call):
    update_order_status(call, "cancelled", "❌ Ваш заказ #{id} отменён.", "❌ Заказ #{id} отменён.")


def back_admin_nfts():
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin_nfts"))
    return kb


@bot.callback_query_handler(func=lambda call: call.data == "admin_nfts")
def cb_admin_nfts(call):
    if not admin_only(call):
        return
    answer(call)
    db = load_db()
    text = f"📝 <b>NFT</b>\n\nВсего: <b>{len(db['nfts'])}</b>"
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(types.InlineKeyboardButton("📄 Список NFT", callback_data="nft_list"))
    kb.add(types.InlineKeyboardButton("➕ Добавить NFT", callback_data="nft_add"))
    kb.add(types.InlineKeyboardButton("➖ Удалить NFT", callback_data="nft_delete_menu"))
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin_menu"))
    safe_edit(call, text, kb)


@bot.callback_query_handler(func=lambda call: call.data == "nft_list")
def cb_nft_list(call):
    if not admin_only(call):
        return
    answer(call)
    db = load_db()
    text = "📄 <b>Список NFT</b>\n\n"
    for i, item in enumerate(db["nfts"], 1):
        text += f"{i}. {item['username']} — {item['title']}\n"
    safe_edit(call, text, back_admin_nfts())


@bot.callback_query_handler(func=lambda call: call.data == "nft_add")
def cb_nft_add(call):
    if not admin_only(call):
        return
    answer(call)
    admin_state[ADMIN_ID] = {"action": "add_nft"}
    safe_edit(call, "➕ <b>Добавление NFT</b>\n\nОтправьте так:\n<code>@username описание</code>", back_admin_nfts())


@bot.callback_query_handler(func=lambda call: call.data == "nft_delete_menu")
def cb_nft_delete_menu(call):
    if not admin_only(call):
        return
    answer(call)
    db = load_db()
    kb = types.InlineKeyboardMarkup(row_width=1)
    for i, item in enumerate(db["nfts"]):
        kb.add(types.InlineKeyboardButton(f"❌ {item['username']}", callback_data=f"nft_delete_{i}"))
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin_nfts"))
    safe_edit(call, "➖ <b>Выберите NFT для удаления</b>", kb)


@bot.callback_query_handler(func=lambda call: call.data.startswith("nft_delete_"))
def cb_nft_delete(call):
    if not admin_only(call):
        return
    idx = int(call.data.split("_")[2])
    db = load_db()
    if 0 <= idx < len(db["nfts"]):
        deleted = db["nfts"].pop(idx)
        save_db(db)
        answer(call, "Удалено")
        safe_edit(call, f"✅ Удалено: {deleted['username']}", back_admin_nfts())
    else:
        answer(call, "Не найдено")


def back_admin_prices():
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin_prices"))
    return kb


@bot.callback_query_handler(func=lambda call: call.data == "admin_prices")
def cb_admin_prices(call):
    if not admin_only(call):
        return
    answer(call)
    db = load_db()
    text = "💰 <b>Цены</b>\n\n"
    kb = types.InlineKeyboardMarkup(row_width=1)
    for key, price in db["prices"].items():
        text += f"{price['name']}: {money_text(price['rub'], price['ton'])}\n"
        kb.add(types.InlineKeyboardButton(f"✏️ {price['name']}", callback_data=f"price_edit_{key}"))
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin_menu"))
    safe_edit(call, text, kb)


@bot.callback_query_handler(func=lambda call: call.data.startswith("price_edit_"))
def cb_price_edit(call):
    if not admin_only(call):
        return
    answer(call)
    key = call.data.split("_")[2]
    admin_state[ADMIN_ID] = {"action": "edit_price", "key": key}
    db = load_db()
    price = db["prices"][key]
    safe_edit(call, f"✏️ <b>{price['name']}</b>\n\nТекущая цена: {money_text(price['rub'], price['ton'])}\n\nОтправьте новую цену так:\n<code>300 2.4</code>", back_admin_prices())


def back_admin_promos():
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin_promos"))
    return kb


@bot.callback_query_handler(func=lambda call: call.data == "admin_promos")
def cb_admin_promos(call):
    if not admin_only(call):
        return
    answer(call)
    db = load_db()
    text = "🎟 <b>Промокоды</b>\n\n"
    if db["promocodes"]:
        for code, discount in db["promocodes"].items():
            text += f"{code}: {discount}%\n"
    else:
        text += "Промокодов пока нет."
    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(types.InlineKeyboardButton("➕ Создать промокод", callback_data="promo_add"))
    kb.add(types.InlineKeyboardButton("➖ Удалить промокод", callback_data="promo_delete_menu"))
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin_menu"))
    safe_edit(call, text, kb)


@bot.callback_query_handler(func=lambda call: call.data == "promo_add")
def cb_promo_add(call):
    if not admin_only(call):
        return
    answer(call)
    admin_state[ADMIN_ID] = {"action": "add_promo"}
    safe_edit(call, "➕ <b>Создание промокода</b>\n\nОтправьте так:\n<code>PROMO 20</code>", back_admin_promos())


@bot.callback_query_handler(func=lambda call: call.data == "promo_delete_menu")
def cb_promo_delete_menu(call):
    if not admin_only(call):
        return
    answer(call)
    db = load_db()
    kb = types.InlineKeyboardMarkup(row_width=1)
    for code in db["promocodes"]:
        kb.add(types.InlineKeyboardButton(f"❌ {code}", callback_data=f"promo_delete_{code}"))
    kb.add(types.InlineKeyboardButton("⬅️ Назад", callback_data="admin_promos"))
    safe_edit(call, "➖ <b>Выберите промокод для удаления</b>", kb)


@bot.callback_query_handler(func=lambda call: call.data.startswith("promo_delete_"))
def cb_promo_delete(call):
    if not admin_only(call):
        return
    code = call.data.replace("promo_delete_", "")
    db = load_db()
    if code in db["promocodes"]:
        del db["promocodes"][code]
        save_db(db)
        answer(call, "Удалено")
        safe_edit(call, f"✅ Промокод {code} удалён.", back_admin_promos())
    else:
        answer(call, "Не найден")


@bot.callback_query_handler(func=lambda call: call.data == "admin_stats")
def cb_admin_stats(call):
    if not admin_only(call):
        return
    answer(call)
    db = load_db()
    orders = db["orders"]
    total_rub = sum(float(o.get("rub", 0)) for o in orders if o.get("status") != "cancelled")
    total_ton = sum(float(o.get("ton", 0)) for o in orders if o.get("status") != "cancelled")
    balances = sum(float(u.get("balance", 0)) for u in db["users"].values())
    text = (
        "📊 <b>Статистика</b>\n\n"
        f"👥 Пользователей: <b>{len(db['users'])}</b>\n"
        f"📦 Заказов: <b>{len(orders)}</b>\n"
        f"🟢 Активных: <b>{len([o for o in orders if o.get('status') == 'active'])}</b>\n"
        f"💳 Оплаченных балансом: <b>{len([o for o in orders if o.get('payment_type') == 'balance'])}</b>\n"
        f"✅ Завершённых: <b>{len([o for o in orders if o.get('status') == 'completed'])}</b>\n"
        f"💵 Сумма заказов: <b>{money_text(round(total_rub, 2), round(total_ton, 3))}</b>\n"
        f"🏦 Балансов у пользователей: <b>{rub_text(balances)}</b>"
    )
    safe_edit(call, text, admin_keyboard())


@bot.message_handler(content_types=["text", "photo"])
def message_handler(message):
    register_user(message.from_user)
    uid = message.from_user.id

    if uid in waiting_promo and message.content_type == "text":
        waiting_promo.remove(uid)
        code = message.text.strip().upper()
        db = load_db()
        if code in db["promocodes"]:
            discount = int(db["promocodes"][code])
            set_discount(uid, discount)
            bot.send_message(message.chat.id, f"✅ Промокод применён. Ваша скидка: <b>{discount}%</b>", reply_markup=main_menu(uid))
        else:
            bot.send_message(message.chat.id, "❌ Такого промокода нет.", reply_markup=main_menu(uid))
        return

    if uid == ADMIN_ID and ADMIN_ID in admin_state:
        state = admin_state.pop(ADMIN_ID)
        action = state.get("action")
        db = load_db()

        if action == "set_image":
            if message.content_type != "photo":
                admin_state[ADMIN_ID] = state
                return bot.send_message(message.chat.id, "Нужно отправить именно картинку.", reply_markup=back_admin_button())
            file_id = message.photo[-1].file_id
            db["images"][state["key"]] = file_id
            save_db(db)
            return bot.send_message(message.chat.id, "✅ Картинка сохранена.", reply_markup=back_admin_button())

        if message.content_type != "text":
            admin_state[ADMIN_ID] = state
            return bot.send_message(message.chat.id, "Нужно отправить текст.", reply_markup=back_admin_button())

        if action == "add_balance":
            try:
                target_id, amount = message.text.replace(",", ".").split()[:2]
                target_id = int(target_id)
                amount = float(amount)
                new_balance = change_balance(target_id, amount)
                bot.send_message(target_id, f"💳 Ваш баланс изменён на <b>{rub_text(amount)}</b>. Сейчас: <b>{rub_text(new_balance)}</b>")
                return bot.send_message(message.chat.id, f"✅ Баланс пользователя <code>{target_id}</code>: <b>{rub_text(new_balance)}</b>", reply_markup=back_admin_button())
            except Exception:
                return bot.send_message(message.chat.id, "Ошибка. Формат: <code>123456789 500</code>", reply_markup=back_admin_button())

        if action == "edit_text":
            db["settings"][state["key"]] = message.text
            save_db(db)
            return bot.send_message(message.chat.id, "✅ Текст изменён.", reply_markup=back_admin_button())

        if action == "add_nft":
            parts = message.text.strip().split(maxsplit=1)
            if len(parts) < 2 or not parts[0].startswith("@"):
                return bot.send_message(message.chat.id, "Ошибка. Формат: <code>@username описание</code>", reply_markup=back_admin_nfts())
            db["nfts"].append({"username": parts[0], "title": parts[1]})
            save_db(db)
            return bot.send_message(message.chat.id, f"✅ NFT {parts[0]} добавлен.", reply_markup=back_admin_nfts())

        if action == "edit_price":
            try:
                rub, ton = message.text.replace(",", ".").split()[:2]
                key = state["key"]
                db["prices"][key]["rub"] = float(rub)
                db["prices"][key]["ton"] = float(ton)
                save_db(db)
                return bot.send_message(message.chat.id, "✅ Цена изменена.", reply_markup=back_admin_prices())
            except Exception:
                return bot.send_message(message.chat.id, "Ошибка. Формат: <code>300 2.4</code>", reply_markup=back_admin_prices())

        if action == "add_promo":
            try:
                code, discount = message.text.strip().split()[:2]
                code = code.upper()
                discount = int(discount)
                if discount <= 0 or discount > 100:
                    raise ValueError
                db["promocodes"][code] = discount
                save_db(db)
                return bot.send_message(message.chat.id, f"✅ Промокод {code} создан: {discount}%", reply_markup=back_admin_promos())
            except Exception:
                return bot.send_message(message.chat.id, "Ошибка. Формат: <code>PROMO 20</code>", reply_markup=back_admin_promos())

    bot.send_message(message.chat.id, "Выберите действие:", reply_markup=main_menu(uid))


print("Bot started...")
bot.infinity_polling(timeout=20, long_polling_timeout=20)
