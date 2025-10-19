from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import requests
from datetime import datetime

# 🔑 Токен Telegram
TOKEN = "8477797617:AAFQMF0ynVMDL5miWba4vBmfgLPf9Sgn6_w"

# 🔑 API-ключ Яндекс (Places API)
YANDEX_API_KEY = "d9f2d781-b6a7-4987-aee7-ab36824da8bd"

# === МЕНЮ ===
def main_menu():
    keyboard = [
        ["🚗 Водитель", "🧳 Попутчик"],
        ["➕ Дополнительно"]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def extra_menu():
    keyboard = [
        ["📜 История поездок", "📅 Календарь запланированных поездок"],
        ["🔙 Назад"]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def passenger_menu():
    keyboard = [
        ["🗺️ Выбрать новый маршрут", "🚘 Найти водителя"],
        ["📜 История маршрутов"],
        ["🔙 Назад"]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def route_menu():
    keyboard = [
        ["🗺️ Открыть Яндекс.Карты", "📍 Найти адрес"],
        ["🔙 Назад"]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def find_driver_menu():
    keyboard = [
        ["🔎 Поиск по старым критериям", "📝 Выбрать новые критерии"],
        ["🔙 Назад"]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def driver_list_menu(drivers):
    keyboard = [[driver] for driver in drivers] + [["🔙 Назад"]]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def routes_history_menu():
    keyboard = [
        ["🕒 Последние маршруты", "📜 Вся история маршрутов"],
        ["🔙 Назад"]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

# === ФУНКЦИИ ===
def add_route(context, from_address, to_address):
    if "routes" not in context.user_data:
        context.user_data["routes"] = []
    context.user_data["routes"].append({
        "from": from_address,
        "to": to_address,
        "date": datetime.now().strftime("%Y-%m-%d")
    })

async def show_routes(update: Update, context: ContextTypes.DEFAULT_TYPE, last_n=None):
    routes = context.user_data.get("routes", [])
    if not routes:
        await update.message.reply_text("У вас пока нет сохранённых маршрутов 🕓")
        return

    if last_n:
        routes_to_show = routes[-last_n:]
        title = f"📋 Последние {len(routes_to_show)} маршрута(ов):\n"
    else:
        routes_to_show = routes
        title = "📜 Вся история маршрутов:\n"

    message = title
    for i, route in enumerate(routes_to_show, 1):
        message += f"{i}. {route['from']} → {route['to']} ({route['date']})\n"
    await update.message.reply_text(message)

# === КОМАНДЫ ===
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    context.user_data["awaiting_address"] = False
    context.user_data["criteria_step"] = None
    context.user_data["current_menu"] = "main"
    await update.message.reply_text(
        "Здравствуйте! 👋\nВыберите, кто вы:",
        reply_markup=main_menu()
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    awaiting = context.user_data.get("awaiting_address", False)
    step = context.user_data.get("criteria_step")
    menu = context.user_data.get("current_menu", "main")

    # --- Меню выбора маршрута ---
    if text == "🗺️ Открыть Яндекс.Карты":
        context.user_data["awaiting_address"] = False
        context.user_data["current_menu"] = "route"
        await update.message.reply_text(
            "Откройте карту для выбора маршрута 🗺️:\n"
            "👉 [Открыть Яндекс.Карты](https://yandex.ru/maps/)",
            parse_mode="Markdown",
            disable_web_page_preview=False
        )
        await update.message.reply_text("Что хотите сделать дальше?", reply_markup=route_menu())
        return

    if text == "📍 Найти адрес":
        context.user_data["awaiting_address"] = True
        context.user_data["current_menu"] = "route"
        await update.message.reply_text(
            "Введите название места или адрес 📍\n💡 Подсказка: можно писать, например, 'школа 58 Калининград'"
        )
        return

    if awaiting:
        address = text
        try:
            url = f"https://search-maps.yandex.ru/v1/?apikey={YANDEX_API_KEY}&text={address}&lang=ru_RU&type=biz&results=1"
            response = requests.get(url)
            data = response.json()

            if not data["features"]:
                await update.message.reply_text(
                    "❌ Адрес/объект не найден. Попробуйте уточнить запрос.",
                    reply_markup=route_menu()
                )
                return

            coords = data["features"][0]["geometry"]["coordinates"]
            lon, lat = coords
            name = data["features"][0]["properties"]["name"]
            map_link = f"https://yandex.ru/maps/?ll={lon},{lat}&z=17&pt={lon},{lat},pm2rdl"

            # Сохраняем маршрут для выбранного водителя, если есть
            driver = context.user_data.get("selected_driver", "Без водителя")
            add_route(context, from_address="Ваш маршрут", to_address=name)

            await update.message.reply_text(
                f"📍 Найден объект: *{name}*\n👉 [Открыть на Яндекс.Картах]({map_link})",
                parse_mode="Markdown",
                disable_web_page_preview=False
            )

            await update.message.reply_text(
                f"Маршрут сохранён для {driver}! 🚗\nСвяжитесь и договоритесь о поездке.",
                reply_markup=passenger_menu()
            )

        except Exception as e:
            await update.message.reply_text(
                "❌ Ошибка при поиске адреса. Попробуйте ещё раз.",
                reply_markup=route_menu()
            )
            print("Ошибка поиска:", e)

        context.user_data["awaiting_address"] = False
        return

    # --- Ввод критериев новых водителей ---
    if step == "base":
        context.user_data["base_criteria"] = text
        context.user_data["criteria_step"] = "additional"
        await update.message.reply_text("Введите дополнительные критерии (что важно в поездке):")
        return
    elif step == "additional":
        context.user_data["additional_criteria"] = text
        context.user_data["criteria_step"] = "done"

        drivers = ["Водитель А (4.9)", "Водитель B (4.8)", "Водитель C (5.0)"]
        context.user_data["current_menu"] = "drivers"
        await update.message.reply_text(
            "Вот водители, подходящие по вашим критериям:",
            reply_markup=driver_list_menu(drivers)
        )
        return
    elif step == "done":
        if text.startswith("Водитель"):
            context.user_data["selected_driver"] = text
            context.user_data["current_menu"] = "route_selection"
            await update.message.reply_text(
                f"Вы выбрали {text}. Теперь выберите маршрут для этой поездки:",
                reply_markup=route_menu()
            )
            return

    # --- Главное меню ---
    if text == "🚗 Водитель":
        context.user_data["current_menu"] = "main"
        await update.message.reply_text("Вы выбрали режим *Водитель* 🚗", parse_mode="Markdown")

    elif text == "🧳 Попутчик":
        context.user_data["current_menu"] = "passenger"
        await update.message.reply_text(
            "Вы выбрали режим *Попутчик* 🧳\nВыберите действие:",
            reply_markup=passenger_menu()
        )

    elif text == "➕ Дополнительно":
        context.user_data["current_menu"] = "extra"
        await update.message.reply_text(
            "Раздел 'Дополнительно' ⚙️\nВыберите действие:",
            reply_markup=extra_menu()
        )

    # --- Меню "Дополнительно" ---
    elif text == "📜 История поездок":
        await update.message.reply_text("Пока у вас нет завершённых поездок 🕓")

    elif text == "📅 Календарь запланированных поездок":
        await update.message.reply_text("Ваш календарь поездок пока пуст 📅")

    # --- Меню "Попутчик" ---
    elif text == "🗺️ Выбрать новый маршрут":
        context.user_data["current_menu"] = "route"
        await update.message.reply_text(
            "Выберите действие для маршрута:",
            reply_markup=route_menu()
        )

    elif text == "🚘 Найти водителя":
        context.user_data["current_menu"] = "find_driver"
        await update.message.reply_text(
            "Выберите, как хотите искать водителя:",
            reply_markup=find_driver_menu()
        )

    elif text == "📜 История маршрутов":
        context.user_data["current_menu"] = "routes_history"
        await update.message.reply_text(
            "Выберите действие:",
            reply_markup=routes_history_menu()
        )

    # --- Меню "Поиск водителя" ---
    elif text == "🔎 Поиск по старым критериям":
        drivers = ["Водитель А (4.9)", "Водитель B (4.8)"]
        context.user_data["criteria_step"] = "done"
        context.user_data["current_menu"] = "drivers"
        await update.message.reply_text(
            "Водители, с которыми вы уже ездили:",
            reply_markup=driver_list_menu(drivers)
        )

    elif text == "📝 Выбрать новые критерии":
        context.user_data["criteria_step"] = "base"
        context.user_data["current_menu"] = "find_driver"
        await update.message.reply_text("Введите базовые критерии:")

    # --- Меню "История маршрутов" ---
    elif menu == "routes_history":
        if text == "🕒 Последние маршруты":
            await show_routes(update, context, last_n=5)
        elif text == "📜 Вся история маршрутов":
            await show_routes(update, context)
        elif text == "🔙 Назад":
            context.user_data["current_menu"] = "passenger"
            await update.message.reply_text("Возврат в меню Попутчик 🔙", reply_markup=passenger_menu())
        return

    # --- Кнопка "Назад" ---
    elif text == "🔙 Назад":
        context.user_data["awaiting_address"] = False
        context.user_data["criteria_step"] = None
        prev_menu = context.user_data.get("current_menu", "main")

        if prev_menu in ["route", "find_driver", "drivers", "passenger", "route_selection"]:
            context.user_data["current_menu"] = "passenger"
            await update.message.reply_text("Возврат в меню Попутчик 🔙", reply_markup=passenger_menu())
        elif prev_menu == "extra":
            context.user_data["current_menu"] = "main"
            await update.message.reply_text("Возврат в главное меню 🔙", reply_markup=main_menu())
        else:
            context.user_data["current_menu"] = "main"
            await update.message.reply_text("Возврат в главное меню 🔙", reply_markup=main_menu())

    else:
        await update.message.reply_text("Пожалуйста, выберите одну из кнопок 🙂")

# === ЗАПУСК БОТА ===
def main():
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("Бот запущен! Нажмите Ctrl+C для остановки.")
    app.run_polling()

if __name__ == "__main__":
    main()
