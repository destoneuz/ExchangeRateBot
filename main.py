import telebot
from telebot import types
import os
from dotenv import load_dotenv
from logging_config import logger
from utils.api_client import fetch_rate, convert_sum
from utils.charts import load_history, make_chart

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")
bot = telebot.TeleBot(TOKEN)

CURRENCY_LIST = ["USD", "EUR", "GBP", "KZT", "RUB", "CNY"]

def main_menu():
    mk = types.InlineKeyboardMarkup()
    mk.row(
        types.InlineKeyboardButton("💵 Курс валют", callback_data="rates"),
        types.InlineKeyboardButton("💱 Конвертация", callback_data="convert")
    )
    mk.add(types.InlineKeyboardButton("📊 Графики", callback_data="charts"))
    return mk


def back_menu():
    mk = types.InlineKeyboardMarkup()
    mk.add(types.InlineKeyboardButton("🔙 Назад в меню", callback_data="main"))
    return mk

@bot.message_handler(commands=["start"])
def start_handler(msg):
    bot.send_message(
        msg.chat.id,
        "Привет! Это бот для просмотра курсов валют, их конвертации и анализа динамики. Выберите действие:",
        reply_markup=main_menu()
    )
    logger.info(f"Запуск бота пользователем {msg.chat.id}")


@bot.callback_query_handler(func=lambda c: c.data == "main")
def main_return(c):
    bot.send_message(c.message.chat.id, "Главное меню:", reply_markup=main_menu())


@bot.callback_query_handler(func=lambda c: c.data == "rates")
def rate_select(c):
    mk = types.InlineKeyboardMarkup()
    for v in CURRENCY_LIST:
        mk.add(types.InlineKeyboardButton(v, callback_data=f"rate_{v}"))
    mk.add(types.InlineKeyboardButton("🔙 Назад", callback_data="main"))

    bot.send_message(c.message.chat.id, "Выберите валюту:", reply_markup=mk)


@bot.callback_query_handler(func=lambda c: c.data.startswith("rate_"))
def show_rate(c):
    base = c.data.split("_")[1]
    cid = c.message.chat.id

    if base == "KZT":
        bot.answer_callback_query(c.id, "KZT уже является целевой валютой.")
        return

    try:
        rate = fetch_rate(base, "KZT")
        bot.send_message(
            cid,
            f"1 {base} = {rate:.2f} KZT",
            reply_markup=back_menu()
        )
        logger.info(f"Запрос курса {base}/KZT от {cid}")

    except Exception as err:
        bot.send_message(cid, f"Ошибка получения курса: {err}")
        logger.error(err)

@bot.callback_query_handler(func=lambda c: c.data == "charts")
def chart_choose(c):
    mk = types.InlineKeyboardMarkup()

    for v in CURRENCY_LIST:
        if v != "KZT":
            mk.add(types.InlineKeyboardButton(v, callback_data=f"chart_{v}"))

    mk.add(types.InlineKeyboardButton("🔙 Назад", callback_data="main"))

    bot.send_message(c.message.chat.id, "Выберите валюту для графика:", reply_markup=mk)

@bot.callback_query_handler(func=lambda c: c.data.startswith("chart_"))
def show_chart(c):
    base = c.data.split("_")[1]
    cid = c.message.chat.id

    try:
        history = load_history(base, "KZT", span=7)
        img_path = make_chart(base, "KZT", history, span=7)

        bot.send_photo(cid, open(img_path, "rb"), reply_markup=back_menu())
        logger.info(f"График {base}/KZT отправлен пользователю {cid}")

    except Exception as err:
        bot.send_message(cid, f"Ошибка построения графика: {err}")
        logger.error(err)

@bot.callback_query_handler(func=lambda c: c.data == "convert")
def convert_start(c):
    bot.send_message(
        c.message.chat.id,
        "Введите сумму и валюты в формате:\n\n100 USD KZT",
        reply_markup=back_menu()
    )
    logger.info(f"Пользователь {c.message.chat.id} начал конвертацию")


@bot.message_handler(func=lambda m: len(m.text.split()) == 3)
def convert_handler(m):
    try:
        amount, src, dst = m.text.split()
        amount = float(amount)
        src = src.upper()
        dst = dst.upper()

        if src not in CURRENCY_LIST or dst not in CURRENCY_LIST:
            bot.send_message(m.chat.id, "Неизвестная валюта.")
            return

        result = convert_sum(amount, src, dst)

        bot.send_message(
            m.chat.id,
            f"{amount:.2f} {src} = {result:.2f} {dst}",
            reply_markup=back_menu()
        )

        logger.info(f"Конвертация {amount} {src} → {dst} пользователем {m.chat.id}")

    except Exception as err:
        bot.send_message(m.chat.id, f"Ошибка: {err}")
        logger.error(f"Ошибка конвертации: {err}")

if __name__ == "__main__":
    logger.info("Бот запущен")
    bot.polling(none_stop=True)
