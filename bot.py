"""Oltinkolliklar Telegram boti.

Ishga tushirish:
    pip install -r requirements.txt
    BOT_TOKEN=... SITE_URL=https://sizning-sayt.uz ADMIN_ID=123456789 python bot.py
"""
import asyncio
import logging
import os
import sqlite3

from aiogram import BaseMiddleware, Bot, Dispatcher, F, Router
from aiogram.client.session.middlewares.base import BaseRequestMiddleware
from aiogram.methods import EditMessageText, SendMessage
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputMediaPhoto,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

SITE_URL = os.environ.get("SITE_URL", "https://example.com")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0"))  # fikrlar shu ID ga keladi
CHANNEL = os.environ.get("CHANNEL", "@oltinkolliklarinfo")  # majburiy obuna kanali

# ---------------------------------------------------------------- baza
db = sqlite3.connect("oltinkolliklar.db")
db.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, lang TEXT DEFAULT 'uz')")
db.execute(
    "CREATE TABLE IF NOT EXISTS ads ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, text TEXT, "
    "created TEXT DEFAULT CURRENT_TIMESTAMP)"
)
db.commit()


def get_lang(uid: int) -> str:
    row = db.execute("SELECT lang FROM users WHERE id = ?", (uid,)).fetchone()
    return row[0] if row else "uz"


def set_lang(uid: int, lang: str) -> None:
    db.execute(
        "INSERT INTO users (id, lang) VALUES (?, ?) "
        "ON CONFLICT(id) DO UPDATE SET lang = excluded.lang",
        (uid, lang),
    )
    db.commit()


# ---------------------------------------------------------------- matnlar
BTN = {
    "uz": {
        "uy": "🏠 Uy-joy", "avto": "🚗 Avtomobil", "davlat": "🏛 Davlat xizmatlari",
        "sartarosh": "✂️ Sartarosh", "sport": "⚽ Sport", "gaming": "🎮 Gaming",
        "talim": "🎓 Ta'lim", "kafe": "🍽 Kafe", "dorixona": "💊 Dorixona",
        "ustalar": "🔧 Ustalar", "toy": "💍 To'y va tadbir", "savdo": "🛒 Savdo",
        "transport": "🚕 Transport", "dam": "🌳 Dam olish", "kommunal": "⚡ Kommunal",
        "fav": "🚑 Favqulodda",
        "ads": "📋 E'lonlarim", "feedback": "💬 Fikr / Yordam", "about": "ℹ️ Haqida",
        "settings": "⚙️ Sozlamalar", "lang": "🌐 Til / Язык", "portal": "📱 Portalni ochish",
    },
    "ru": {
        "uy": "🏠 Uy-joy", "avto": "🚗 Avtomobil", "davlat": "🏛 Davlat xizmatlari",
        "sartarosh": "✂️ Sartarosh", "sport": "⚽ Sport", "gaming": "🎮 Gaming",
        "talim": "🎓 Ta'lim", "kafe": "🍽 Kafe", "dorixona": "💊 Dorixona",
        "ustalar": "🔧 Ustalar", "toy": "💍 To'y va tadbir", "savdo": "🛒 Savdo",
        "transport": "🚕 Transport", "dam": "🌳 Dam olish", "kommunal": "⚡ Kommunal",
        "fav": "🚑 Экстренные",
        "ads": "📋 Мои объявления", "feedback": "💬 Отзыв / Помощь", "about": "ℹ️ О проекте",
        "settings": "⚙️ Настройки", "lang": "🌐 Til / Язык", "portal": "📱 Открыть портал",
    },
}

# Bo'limlar matnini shu yerda tahrirlang. Real raqamlar tayyor bo'lsa, shu yerga qo'shing.
SOON = {
    "uz": "Bu bo'limga ma'lumotlar tez orada qo'shiladi. Hozircha portaldan qidirib ko'ring.",
    "ru": "Данные для этого раздела скоро появятся. Пока попробуйте поиск на портале.",
}
PH = "+998507008041"

# Har bo'lim uchun rasmlar. Fayllar saytning img papkasida turishi kerak.
PHOTOS = {
    "uy": ["uy-1-mehmonxona.jpg", "uy-2-kopqavatli.jpg", "uy-3-garajli.jpg", "uy-4-hovli.jpg"],
    "sport": ["mini-futbol.jpg", "sport-zal.jpg", "voleybol.jpg"],
    "gaming": ["kompyuter-klub.jpg", "playstation.jpg"],
    "talim": ["oquv-banner.jpg", "oquv-1.jpg", "oquv-2.jpg", "oquv-3.jpg"],
    "kafe": ["kafe-fasad.jpg", "kafe-interyer.jpg"],
    "dorixona": ["ochiq-apteka.png", "ochiq-benzin.png", "ochiq-dokon.png"],
    "ustalar": ["elektrik.jpg", "santexnik.jpg", "tamirlash.jpg", "qurilish.jpg"],
    "savdo": ["dokon-1.jpg", "dokon-2.jpg", "dokon-3.jpg", "dokon-4.jpg", "dokon-5.jpg", "dokon-6.jpg"],
}
SECTIONS = {
    "uy": {"uz": (
        "🏠 Uy-joy va ijara (namuna e'lonlar)\n\n"
        "• Yashash xonasi, 3 xonali: sotiladi\n"
        "• Ko'p qavatli bino, 2 xonali: ijaraga\n"
        "• Garajli ikki qavatli uy: sotiladi\n"
        "• Bir qavatli hovli uyi: ijaraga\n\n"
        "Narxlar tez orada qo'shiladi. E'lon berish uchun \"📋 E'lonlarim\" bo'limidan foydalaning."
    )},
    "avto": {"uz": "🚗 Avtomobil\n\nAvtomobil oldi-sotdi e'lonlari tez orada qo'shiladi."},
    "davlat": {"uz": (
        "🏛 Davlat va ijtimoiy xizmatlar\n\n"
        "Bu rasmiy davlat sayti emas. Ma'lumotlar tekshirilmoqda.\n\n"
        "• Tuman hokimligi\n• Bank filiallari\n• Davlat xizmatlari markazi (DXM)\n"
        "• Notarial idoralar\n• Soliq idorasi\n• Maktablar va bog'chalar\n\n"
        "Manzil va telefonlar tekshirilgach qo'shiladi."
    )},
    "sartarosh": {"uz": (
        "✂️ Sartarosh va go'zallik (namuna)\n\n"
        "• Soch olish va soqol: sartarosh\n• Zamonaviy soch turmagi\n\n"
        "Yozilish uchun telefon tez orada qo'shiladi."
    )},
    "sport": {"uz": (
        "⚽ Sport va mini stadionlar (namuna)\n\n"
        "• Mini-futbol maydoni: sun'iy maysa, 1 soat\n"
        "• Sport zali: trenajyorlar bilan, 1 soat\n"
        "• Voleybol maydoni: ochiq maydon, 1 soat\n\n"
        "Narxlar va band qilish tez orada qo'shiladi."
    )},
    "gaming": {"uz": (
        "🎮 Gaming zonalar (namuna)\n\n"
        "• Kompyuter klub: kompyuterlar zali, 1 soat\n"
        "• PlayStation zona: konsollar, 1 soat\n\n"
        "Narxlar tez orada qo'shiladi."
    )},
    "talim": {"uz": (
        "🎓 Ta'lim: Bilim Markazi (namuna)\n\n"
        "• Ingliz tili: 3 oy, haftasiga 3 marta, 350 000 so'm\n"
        "• Matematika: 3 oy, haftasiga 3 marta, 300 000 so'm\n"
        "• IT kurslar: 4 oy, haftasiga 2 marta, 400 000 so'm\n\n"
        "Yozilish uchun telefon tez orada qo'shiladi."
    )},
    "kafe": {"uz": (
        "🍽 Kafe va ovqatlanish (namuna)\n\n"
        "• Zumrad Cafe: 24/7. Osh 35 000, lag'mon 30 000, shashlik 40 000, manti 25 000, somsa 8 000 so'm\n"
        "• Oltin Food: fast food, 08:00–03:00\n"
        "• Milliy taomlar: milliy oshxona, 06:00–18:00\n\n"
        "📞 Zumrad Cafe: " + PH + " (namuna)\n"
        "Boshqa joylar telefoni tez orada qo'shiladi."
    )},
    "dorixona": {"uz": (
        "💊 Dorixonalar va 24/7 joylar (namuna)\n\n"
        "• Apteka (24/7 dorixona): dori-darmon, tunda ham\n"
        "• 24/7 do'kon (market): oziq-ovqat, kundalik mahsulot\n"
        "• Benzin quyish shoxobchasi: yoqilg'i, 24/7"
    )},
    "ustalar": {"uz": (
        "🔧 Ustalar (namuna)\n\n"
        "• Elektrik\n• Santexnik\n• Ta'mirlash\n• Qurilish\n\n"
        "Ustalar ismi va telefonlari tez orada qo'shiladi."
    )},
    "toy": {"uz": (
        "💍 To'y va tadbir xizmatlari\n\n"
        "To'yxona, foto-video, bezak va musiqa bo'limi tez orada qo'shiladi."
    )},
    "savdo": {"uz": (
        "🛒 Savdo va e'lonlar (namuna)\n\n"
        "• Novvoyxona va kafe\n• Oziq-ovqat do'koni\n• Kiyim-kechak do'koni\n• Bekat mini-market\n\n"
        "E'lon berish uchun \"📋 E'lonlarim\" bo'limidan foydalaning."
    )},
    "transport": {"uz": (
        "🚕 Transport: taksi (namuna)\n\n"
        "• Chevrolet Cobalt (oq), 24 soat, Oltinko'l tumani\n"
        "📞 " + PH + " (namuna)\n\n"
        "Kuryer xizmati tez orada qo'shiladi."
    )},
    "dam": {"uz": (
        "🌳 Dam olish va boshqa xizmatlar\n\n"
        "Dam olish maskanlari va jamoat joylari tez orada qo'shiladi."
    )},
    "kommunal": {
        "uz": (
            "⚡ Kommunal xizmatlar\n\n"
            "Gaz avariya: 104\nTez yordam: 103\n\n"
            "Elektr, gaz va suv dispetcherlarining raqamlari tez orada qo'shiladi."
        ),
        "ru": (
            "⚡ Коммунальные службы\n\n"
            "Газ (авария): 104\nСкорая помощь: 103\n\n"
            "Номера диспетчеров электричества, газа и воды скоро появятся."
        ),
    },
    "fav": {
        "uz": "🚑 Favqulodda raqamlar\n\nTez yordam: 103\nPolitsiya: 102\nO't o'chirish: 101\nGaz avariya: 104",
        "ru": "🚑 Экстренные номера\n\nСкорая помощь: 103\nПолиция: 102\nПожарная: 101\nГаз (авария): 104",
    },
}

# Har bir xabar oxiriga qo'shiladigan ogohlantirish
DISCLAIMER = {
    "uz": "⚠️ Bot demo rejimida ishlamoqda. Berilayotgan ma'lumotlar hamkorlar ko'rishi maqsadida tayyorlangan va haqiqatga to'g'ri kelmasligi mumkin.",
    "ru": "⚠️ Бот работает в демо-режиме. Данные подготовлены для показа партнёрам и могут не соответствовать действительности.",
}


class DisclaimerMiddleware(BaseRequestMiddleware):
    """Botdan chiqadigan har bir matnli xabarga demo ogohlantirishini qo'shadi."""

    async def __call__(self, make_request, bot, method):
        if isinstance(method, (SendMessage, EditMessageText)) and method.text:
            try:
                lang = get_lang(int(method.chat_id))
            except (TypeError, ValueError):
                lang = "uz"
            if DISCLAIMER[lang] not in method.text:
                method = method.model_copy(update={"text": f"{method.text}\n\n{DISCLAIMER[lang]}"})
        return await make_request(bot, method)


T = {
    "uz": {
        "hello": "Oltinkolliklar portaliga xush kelibsiz! Kerakli bo'limni tanlang 👇",
        "about": "Oltinkolliklar: Oltinko'l tumani uchun kafe, kommunal xizmat, usta va e'lonlar bitta joyda.",
        "ads_menu": "📋 E'lonlarim",
        "ad_new": "➕ Yangi e'lon", "ad_list": "📋 Mening e'lonlarim",
        "ad_ask": "E'lon matnini yozing (narx va telefon raqamingiz bilan):",
        "ad_saved": "✅ E'lon saqlandi.",
        "ad_none": "Sizda hali e'lon yo'q.",
        "ad_del": "🗑 O'chirish", "ad_deleted": "E'lon o'chirildi.",
        "ad_long": "Matn juda uzun. 1000 belgidan oshmasin.",
        "fb_ask": "Fikr yoki savolingizni yozing:",
        "fb_ok": "Rahmat! Xabaringiz yuborildi.",
        "settings": "⚙️ Sozlamalar\n\nTil: O'zbekcha",
        "choose_lang": "Tilni tanlang / Выберите язык:",
        "lang_set": "Til o'zgartirildi.",
        "sub_ask": "Botdan foydalanish uchun avval kanalimizga obuna bo'ling 👇",
        "sub_go": "📢 Kanalga o'tish", "sub_check": "✅ Tekshirish",
        "sub_no": "Siz hali obuna bo'lmagansiz. Kanalga obuna bo'lib, qayta bosing.",
    },
    "ru": {
        "hello": "Добро пожаловать на портал Oltinkolliklar! Выберите раздел 👇",
        "about": "Oltinkolliklar: кафе, коммунальные службы, мастера и объявления Алтынкульского района в одном месте.",
        "ads_menu": "📋 Мои объявления",
        "ad_new": "➕ Новое объявление", "ad_list": "📋 Мои объявления",
        "ad_ask": "Напишите текст объявления (с ценой и номером телефона):",
        "ad_saved": "✅ Объявление сохранено.",
        "ad_none": "У вас пока нет объявлений.",
        "ad_del": "🗑 Удалить", "ad_deleted": "Объявление удалено.",
        "ad_long": "Текст слишком длинный. Не более 1000 символов.",
        "fb_ask": "Напишите ваш отзыв или вопрос:",
        "fb_ok": "Спасибо! Сообщение отправлено.",
        "settings": "⚙️ Настройки\n\nЯзык: Русский",
        "choose_lang": "Tilni tanlang / Выберите язык:",
        "lang_set": "Язык изменён.",
        "sub_ask": "Чтобы пользоваться ботом, сначала подпишитесь на наш канал 👇",
        "sub_go": "📢 Перейти на канал", "sub_check": "✅ Проверить",
        "sub_no": "Вы ещё не подписаны. Подпишитесь на канал и нажмите снова.",
    },
}


def menu_kb(lang: str) -> ReplyKeyboardMarkup:
    b = BTN[lang]
    rows = [
        [b["uy"], b["avto"]],
        [b["davlat"], b["sartarosh"]],
        [b["sport"], b["gaming"]],
        [b["talim"], b["kafe"]],
        [b["dorixona"], b["ustalar"]],
        [b["toy"], b["savdo"]],
        [b["transport"], b["dam"]],
        [b["kommunal"], b["fav"]],
        [b["ads"], b["feedback"]],
        [b["about"], b["settings"]],
    ]
    keyboard = [[KeyboardButton(text=t) for t in row] for row in rows]
    keyboard.append([KeyboardButton(text=b["lang"])])
    keyboard.append([KeyboardButton(text=b["portal"], web_app=WebAppInfo(url=SITE_URL))])
    return ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)


def is_btn(key: str):
    return F.text.in_({BTN["uz"][key], BTN["ru"][key]})


class AdForm(StatesGroup):
    text = State()


class Feedback(StatesGroup):
    text = State()


async def subscribed(bot: Bot, uid: int) -> bool:
    """Foydalanuvchi kanalga a'zomi. Bot kanalda admin bo'lmasa, tekshiruv
    ishlamaydi: shunda foydalanuvchilarni to'sib qo'ymaslik uchun ruxsat beriladi."""
    try:
        member = await bot.get_chat_member(CHANNEL, uid)
        return member.status in ("member", "administrator", "creator")
    except Exception as exc:
        logging.warning("Obunani tekshirib bo'lmadi (bot kanalda adminmi?): %s", exc)
        return True


class SubscriptionMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        user = event.from_user
        if isinstance(event, CallbackQuery) and event.data == "sub:check":
            return await handler(event, data)
        if await subscribed(event.bot, user.id):
            return await handler(event, data)
        lang = get_lang(user.id)
        t = T[lang]
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=t["sub_go"], url=f"https://t.me/{CHANNEL.lstrip('@')}")],
            [InlineKeyboardButton(text=t["sub_check"], callback_data="sub:check")],
        ])
        if isinstance(event, CallbackQuery):
            await event.message.answer(t["sub_ask"], reply_markup=kb)
            await event.answer()
        else:
            await event.answer(t["sub_ask"], reply_markup=kb)


router = Router()
router.message.middleware(SubscriptionMiddleware())
router.callback_query.middleware(SubscriptionMiddleware())


# ---------------------------------------------------------------- majburiy obuna
@router.callback_query(F.data == "sub:check")
async def sub_check(c: CallbackQuery):
    lang = get_lang(c.from_user.id)
    if await subscribed(c.bot, c.from_user.id):
        await c.message.answer(T[lang]["hello"], reply_markup=menu_kb(lang))
        await c.answer()
    else:
        await c.answer(T[lang]["sub_no"], show_alert=True)


# ---------------------------------------------------------------- buyruqlar va menyu
@router.message(CommandStart())
async def start(m: Message, state: FSMContext):
    await state.clear()
    lang = get_lang(m.from_user.id)
    set_lang(m.from_user.id, lang)
    await m.answer(T[lang]["hello"], reply_markup=menu_kb(lang))


async def send_photos(m: Message, key: str) -> None:
    """Bo'lim rasmlarini saytdan yuboradi. Xato bo'lsa ham matn yuboriladi."""
    base = SITE_URL.rstrip("/")
    urls = [f"{base}/img/{name}" for name in PHOTOS.get(key, [])]
    if not urls:
        return
    try:
        if len(urls) == 1:
            await m.answer_photo(urls[0])
        else:
            await m.answer_media_group([InputMediaPhoto(media=u) for u in urls[:10]])
    except Exception as exc:
        logging.warning("Rasmlarni yuborib bo'lmadi (%s): %s", key, exc)


def section_handler(key: str):
    async def handler(m: Message, state: FSMContext):
        await state.clear()
        lang = get_lang(m.from_user.id)
        await send_photos(m, key)
        await m.answer(SECTIONS[key].get(lang, SECTIONS[key]["uz"]))

    return handler


for _key in SECTIONS:
    router.message.register(section_handler(_key), is_btn(_key))


@router.message(is_btn("about"))
async def about(m: Message, state: FSMContext):
    await state.clear()
    await m.answer(T[get_lang(m.from_user.id)]["about"])


@router.message(is_btn("settings"))
async def settings(m: Message, state: FSMContext):
    await state.clear()
    lang = get_lang(m.from_user.id)
    await m.answer(T[lang]["settings"])


@router.message(is_btn("lang"))
async def choose_lang(m: Message, state: FSMContext):
    await state.clear()
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🇺🇿 O'zbekcha", callback_data="lang:uz"),
        InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang:ru"),
    ]])
    await m.answer(T[get_lang(m.from_user.id)]["choose_lang"], reply_markup=kb)


@router.callback_query(F.data.startswith("lang:"))
async def set_language(c: CallbackQuery):
    lang = c.data.split(":")[1]
    if lang not in T:
        return await c.answer()
    set_lang(c.from_user.id, lang)
    await c.message.answer(T[lang]["lang_set"], reply_markup=menu_kb(lang))
    await c.answer()


# ---------------------------------------------------------------- e'lonlarim
@router.message(is_btn("ads"))
async def ads_menu(m: Message, state: FSMContext):
    await state.clear()
    t = T[get_lang(m.from_user.id)]
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t["ad_new"], callback_data="ad:new")],
        [InlineKeyboardButton(text=t["ad_list"], callback_data="ad:list")],
    ])
    await m.answer(t["ads_menu"], reply_markup=kb)


@router.callback_query(F.data == "ad:new")
async def ad_new(c: CallbackQuery, state: FSMContext):
    await state.set_state(AdForm.text)
    await c.message.answer(T[get_lang(c.from_user.id)]["ad_ask"])
    await c.answer()


@router.callback_query(F.data == "ad:list")
async def ad_list(c: CallbackQuery):
    t = T[get_lang(c.from_user.id)]
    rows = db.execute(
        "SELECT id, text FROM ads WHERE user_id = ? ORDER BY id DESC LIMIT 20", (c.from_user.id,)
    ).fetchall()
    if not rows:
        await c.message.answer(t["ad_none"])
    for ad_id, text in rows:
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=t["ad_del"], callback_data=f"ad:del:{ad_id}")
        ]])
        await c.message.answer(text, reply_markup=kb)
    await c.answer()


@router.callback_query(F.data.startswith("ad:del:"))
async def ad_delete(c: CallbackQuery):
    ad_id = int(c.data.split(":")[2])
    db.execute("DELETE FROM ads WHERE id = ? AND user_id = ?", (ad_id, c.from_user.id))
    db.commit()
    await c.message.edit_text(T[get_lang(c.from_user.id)]["ad_deleted"])
    await c.answer()


# ---------------------------------------------------------------- fikr / yordam
@router.message(is_btn("feedback"))
async def feedback_start(m: Message, state: FSMContext):
    await state.set_state(Feedback.text)
    await m.answer(T[get_lang(m.from_user.id)]["fb_ask"])


# ---------------------------------------------------------------- holatdagi matnlar
# Menyu tugmalari yuqorida ro'yxatdan o'tgan, shuning uchun ular holatni tozalaydi.
@router.message(AdForm.text, F.text)
async def ad_save(m: Message, state: FSMContext):
    t = T[get_lang(m.from_user.id)]
    if len(m.text) > 1000:
        return await m.answer(t["ad_long"])
    db.execute("INSERT INTO ads (user_id, text) VALUES (?, ?)", (m.from_user.id, m.text))
    db.commit()
    await state.clear()
    await m.answer(t["ad_saved"])


@router.message(Feedback.text, F.text)
async def feedback_send(m: Message, state: FSMContext):
    await state.clear()
    if ADMIN_ID:
        name = m.from_user.full_name
        username = f"@{m.from_user.username}" if m.from_user.username else "-"
        await m.bot.send_message(
            ADMIN_ID, f"💬 Fikr\n{name} ({username}, id {m.from_user.id}):\n\n{m.text}"
        )
    await m.answer(T[get_lang(m.from_user.id)]["fb_ok"])


async def main():
    logging.basicConfig(level=logging.INFO)
    bot = Bot(os.environ["BOT_TOKEN"])
    bot.session.middleware(DisclaimerMiddleware())
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
