import asyncio
import logging
import os
import re
from html import escape

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import KeyboardButton, Message, ReplyKeyboardMarkup
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMINS = [int(x) for x in re.split(r"[,\s]+", os.getenv("ADMINS", "")) if x.strip()]

TYPES = {
    "💡 Taklif": "Taklif",
    "❓ Savol": "Savol",
    "⚠️ Shikoyat": "Shikoyat",
}
CANCEL = "❌ Bekor qilish"

main_kb = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text=t) for t in TYPES]],
    resize_keyboard=True,
)
cancel_kb = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text=CANCEL)]],
    resize_keyboard=True,
)
phone_kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="📱 Raqamni yuborish", request_contact=True)],
        [KeyboardButton(text=CANCEL)],
    ],
    resize_keyboard=True,
)


class Appeal(StatesGroup):
    full_name = State()
    workplace = State()
    phone = State()
    content = State()


dp = Dispatcher()


def welcome_text(name: str) -> str:
    return (
        f"👤Assalomu alaykum, {escape(name)}!\n\n"
        "🏛Institut ta'lim sifati qabulxonasiga xush kelibsiz\n\n"
        "⬇️Quyidagi murojaatlardan birini tanlang"
    )


@dp.message(CommandStart())
async def start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(welcome_text(message.from_user.full_name), reply_markup=main_kb)


@dp.message(F.text == CANCEL)
async def cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Murojaat bekor qilindi.\n\n⬇️Quyidagi murojaatlardan birini tanlang", reply_markup=main_kb)


@dp.message(F.text.in_(TYPES))
async def choose_type(message: Message, state: FSMContext) -> None:
    await state.clear()
    await state.update_data(kind=TYPES[message.text])
    await state.set_state(Appeal.full_name)
    await message.answer("✍️ Ism va familiyangizni kiriting:", reply_markup=cancel_kb)


@dp.message(Appeal.full_name, F.text)
async def get_name(message: Message, state: FSMContext) -> None:
    await state.update_data(full_name=message.text.strip())
    await state.set_state(Appeal.workplace)
    await message.answer("🏢 O'qish yoki ish joyingizni kiriting:", reply_markup=cancel_kb)


@dp.message(Appeal.workplace, F.text)
async def get_workplace(message: Message, state: FSMContext) -> None:
    await state.update_data(workplace=message.text.strip())
    await state.set_state(Appeal.phone)
    await message.answer(
        "📞 Telefon raqamingizni kiriting yoki pastdagi tugma orqali yuboring:",
        reply_markup=phone_kb,
    )


@dp.message(Appeal.phone, F.contact)
async def get_phone_contact(message: Message, state: FSMContext) -> None:
    await save_phone(message, state, message.contact.phone_number)


@dp.message(Appeal.phone, F.text)
async def get_phone_text(message: Message, state: FSMContext) -> None:
    phone = re.sub(r"[^\d+]", "", message.text)
    if not re.fullmatch(r"\+?\d{9,15}", phone):
        await message.answer("❗️ Telefon raqam noto'g'ri. Masalan: +998901234567")
        return
    await save_phone(message, state, phone)


async def save_phone(message: Message, state: FSMContext, phone: str) -> None:
    await state.update_data(phone=phone)
    await state.set_state(Appeal.content)
    await message.answer("📝 Murojaatingiz mazmunini yozing:", reply_markup=cancel_kb)


@dp.message(Appeal.content, F.text)
async def get_content(message: Message, state: FSMContext, bot: Bot) -> None:
    data = await state.get_data()
    await state.clear()

    text = (
        f"📩 <b>Yangi murojaat: {escape(data['kind'])}</b>\n\n"
        f"👤 <b>F.I.Sh:</b> {escape(data['full_name'])}\n"
        f"🏢 <b>O'qish/ish joyi:</b> {escape(data['workplace'])}\n"
        f"📞 <b>Telefon:</b> {escape(data['phone'])}\n\n"
        f"📝 <b>Mazmuni:</b>\n{escape(message.text)}"
    )

    sent = 0
    for admin_id in ADMINS:
        try:
            await bot.send_message(admin_id, text)
            sent += 1
        except Exception as e:  # admin botni bloklagan yoki /start bosmagan
            logging.warning("Admin %s ga yuborib bo'lmadi: %s", admin_id, e)

    if sent:
        await message.answer("✅ Murojaatingiz qabul qilindi. Rahmat!", reply_markup=main_kb)
    else:
        await message.answer("⚠️ Xatolik yuz berdi, iltimos keyinroq qayta urinib ko'ring.", reply_markup=main_kb)


@dp.message(StateFilter(Appeal))
async def need_text(message: Message) -> None:
    await message.answer("❗️ Iltimos, matn ko'rinishida yozing.")


@dp.message()
async def fallback(message: Message) -> None:
    await message.answer("⬇️Quyidagi murojaatlardan birini tanlang", reply_markup=main_kb)


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    if not BOT_TOKEN:
        raise SystemExit("BOT_TOKEN .env faylida ko'rsatilmagan")
    if not ADMINS:
        logging.warning("ADMINS ro'yxati bo'sh — murojaatlar hech kimga yuborilmaydi")
    bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
