import asyncio
import os
from aiogram import Bot, Dispatcher, types
from aiogram.filters import CommandStart
from aiogram.types import (
    InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
)

# Бот ищет токен в переменных окружения на хостинге.
# Если не находит, берет пустую строку (чтобы не падать).
BOT_TOKEN = os.getenv("BOT_TOKEN", "")

RADAR_URL = "https://samsasamsa1213-prog.github.io/vinera-radar/"

if not BOT_TOKEN:
    print("❌ ОШИБКА: Токен BOT_TOKEN не задан в переменных окружения!")
    exit(1)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

webapp_btn = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="🛸 Открыть Vinera Radar", web_app=WebAppInfo(url=RADAR_URL))]
])


@dp.message(CommandStart())
async def start_handler(message: types.Message):
    await message.answer(
        "Здравствуйте! 👋\n\n"
        "Открывайте радар по кнопке ниже:",
        reply_markup=webapp_btn
    )


async def main():
    print("✅ Бот запущен и готов к работе")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
