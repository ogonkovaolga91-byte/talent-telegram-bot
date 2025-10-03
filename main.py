import logging
import os
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes, ConversationHandler


# === НАСТРОЙКИ ===
TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
MANAGER_CHAT_ID = os.environ.get("MANAGER_CHAT_ID")

# File_ID вашего видео (будем получать автоматически)
VIDEO_FILE_IDS = {
    "app_instruction": "BAACAgIAAxkBAAOWaN5bO_I9vm0ByCsrsvkseeU1oxcAAvSAAALUQfhK8aEDmO-2XPE2BA",
}

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Состояния диалога
CHOOSING_ROLE, CHOOSING_QUESTION, CHOOSING_TESTING, CHOOSING_GROUP, AWAITING_MANAGER_MESSAGE, AWAITING_CALLBACK = range(6)

# Хранилище ожидающих ответов
pending_requests = {}

# === БАЗА ДАННЫХ ВОПРОСОВ ===
trainer_questions = {
    "🏢 Как провести тренировку в центре?": 
        "🏋️‍♂️ Наш центр работает по коворкинг-системе:\n\n"
        "• Просторный зал с функциональным оборудованием\n"
        "• Работаете со своей клиентской базой\n"
        "• Бронируете время через приложение\n"
        "• Доступ в зал за 15 минут до тренировки",

    "🔄 Как отменить или перенести тренировку?": 
        "📅 Отмена или перенос тренировки:\n\n"
        "• Не менее чем за 2 часа до начала\n"
        "• Через личный кабинет в приложении\n"
        "• Или через администратора\n\n"
        "⚠️ При поздней отмене время может сгореть",

    "💳 Как оплатить аренду зала?": 
        "💰 Оплата для тренеров:\n\n"
        "• По договору через банковский перевод\n"
        "• Получить счет: кабинет 101 или почта\n"
        "• Пакетные предложения для постоянных тренеров",

    "🎯 Какое оборудование в зале?": 
        "🏋️ Оборудование нашего зала:\n\n"
        "• Функциональные тренировочные зоны\n"
        "• Петли TRX, кеттелбеллы, медицинские мячи\n"
        "• Резинки, коврики, функциональные рамы\n"
        "• Минимум тренажеров - максимум функционала",

    "ℹ️ Что такое Талант?": 
        "🌟 «Талант» — это:\n\n"
        "• Пространство для тренеров по коворкинг-системе\n"
        "• Функциональный фитнес-центр\n"
        "• Центр тестирования физиологии и биомеханики\n"
        "• Сообщество профессионалов фитнеса"
}

guest_questions = {
    "🎯 Тестирования": "Выберите тип тестирования:",
    "👥 Мини-группы": "Выберите мини-группу:",
    "📱 Запись на тренировку": "Информация о записи:",
    "💳 Абонементы": "Информация об абонементах:",
    "🏢 Общая информация": "Общая информация о центре:",
    "📞 Заказать обратный звонок": "Заказать обратный звонок"
}

testing_options = {
    "🧬 Физиологическое тестирование (6000₽)": 
        "🧬 ФИЗИОЛОГИЧЕСКОЕ ТЕСТИРОВАНИЕ - 6000₽\n\n"
        "• Оценка VO2 max\n• Анализ порогов нагрузки\n• Рекомендации по пульсовым зонам\n• Индивидуальный план тренировок\n\n⏱ 60 минут",

    "🦵 Биомеханическое тестирование (6000₽)": 
        "🦵 БИОМЕХАНИЧЕСКОЕ ТЕСТИРОВАНИЕ - 6000₽\n\n"
        "• Анализ осанки и походки\n• Оценка мобильности суставов\n• Выявление мышечных дисбалансов\n\n⏱ 60 минут",

    "🧠 Тестирование интеллекта (6000₽)": 
        "🧠 ТЕСТИРОВАНИЕ ИНТЕЛЛЕКТА - 6000₽\n\n"
        "• Оценка когнитивных функций\n• Анализ скорости реакции\n• Тестирование памяти и внимания\n\n⏱ 45 минут",

    "💉 Тестирование по крови (35000₽)": 
        "💉 ТЕСТИРОВАНИЕ ПО КРОВИ - 35000₽\n\n"
        "• Расширенный биохимический анализ\n• Гормональный профиль\n• Индивидуальные рекомендации по питанию\n\n⏱ Результаты через 3-5 дней"
}

group_options = {
    "🔬 Осанка по науке": 
        "🔬 ОСАНКА ПО НАУКЕ\n\n"
        "• Научный подход к коррекции осанки\n• Упражнения на основе биомеханики\n• Профилактика болей в спине\n\n👥 До 6 человек • ⏱ 60 минут",

    "🌿 Функциональная йога": 
        "🌿 ФУНКЦИОНАЛЬНАЯ ЙОГА\n\n"
        "• Сочетание йоги и функционального тренинга\n• Улучшение мобильности и стабильности\n• Дыхательные практики\n\n👥 До 8 человек • ⏱ 75 минут"
}

app_links = {
    "📱 Скачать приложение": 
        "📲 СКАЧАТЬ ПРИЛОЖЕНИЕ ТАЛАНТ:\n\n"
        "• iOS: https://apps.apple.com/ru/app/talant-sport-%D0%BB%D1%83%D0%B6%D0%BD%D0%B8%D0%BA%D0%B8/id6736369040\n"
        "• Android: https://www.rustore.ru/catalog/app/io.fitbase.sfoursevensixzeroone\n\n"
        "📹 Сейчас отправлю видео-инструкцию..."
}

# === ФУНКЦИИ ===
async def send_video_instruction(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отправляет видео-инструкцию"""
    try:
        file_id = VIDEO_FILE_IDS.get("app_instruction")
        logger.info(f"🔄 Пытаюсь отправить видео с file_id: {file_id}")

        if file_id:
            await update.message.reply_video(
                video=file_id,
                caption="📹 ИНСТРУКЦИЯ ПО ПРИЛОЖЕНИЮ ТАЛАНТ\n\nВ видео: запись на тренировки, покупка абонемента, личный кабинет"
            )
            logger.info("✅ Видео отправлено успешно!")
            return True
        else:
            logger.error("❌ file_id не найден в VIDEO_FILE_IDS")
            await update.message.reply_text("❌ Видео-инструкция временно недоступна.")
            return False

    except Exception as e:
        logger.error(f"❌ Ошибка отправки видео: {e}")
        await update.message.reply_text("❌ Не удалось отправить видео-инструкцию. Используйте ссылки для скачивания приложения.")
        return False

async def test_video(update: Update, context):
    """Тестовая команда для проверки видео"""
    try:
        logger.info("🎬 Начинаем тест отправки видео...")

        file_id = VIDEO_FILE_IDS.get("app_instruction")
        logger.info(f"🔍 File ID: {file_id}")

        if not file_id:
            await update.message.reply_text("❌ File ID не найден")
            return

        logger.info("🔄 Пытаюсь отправить видео...")

        await update.message.reply_text("📹 Отправляю видео...")
        await update.message.reply_video(video=file_id, caption="ТЕСТ: Видео-инструкция")
        await update.message.reply_text("✅ Видео отправлено!")

    except Exception as e:
        error_msg = f"❌ Ошибка отправки видео: {e}"
        logger.error(error_msg)
        await update.message.reply_text(error_msg)

async def get_video_id(update: Update, context):
    """Автоматически получает file_id отправленного видео"""
    try:
        if update.message.video:
            file_id = update.message.video.file_id
            file_unique_id = update.message.video.file_unique_id
            duration = update.message.video.duration
            file_size = update.message.video.file_size

            response_text = (
                f"🎬 File ID этого видео:\n\n"
                f"`{file_id}`\n\n"
                f"📏 Длительность: {duration} сек\n"
                f"📊 Размер: {file_size} байт\n"
                f"🆔 Unique ID: {file_unique_id}"
            )

            await update.message.reply_text(response_text, parse_mode='Markdown')

            print("=" * 50)
            print("🎬 НОВЫЙ FILE_ID ВИДЕО:")
            print(f"FILE_ID: {file_id}")
            print("=" * 50)

            await update.message.reply_text(
                "💡 Чтобы использовать это видео, замените file_id в коде на:\n\n"
                f"`{file_id}`"
            )

        elif update.message.document:
            file_id = update.message.document.file_id
            await update.message.reply_text(
                f"📎 File ID документа:\n\n`{file_id}`",
                parse_mode='Markdown'
            )
            print(f"📎 FILE_ID ДОКУМЕНТА: {file_id}")

        else:
            await update.message.reply_text(
                "📹 Отправьте видео-файл (не как документ), чтобы получить его file_id"
            )

    except Exception as e:
        logger.error(f"❌ Ошибка получения file_id: {e}")
        await update.message.reply_text(f"❌ Ошибка: {e}")

async def notify_manager(update: Update, context: ContextTypes.DEFAULT_TYPE, message_type: str, user_message: str = ""):
    """Отправляет уведомление менеджеру"""
    try:
        user = update.message.from_user
        user_name = f"{user.first_name} {user.last_name or ''}".strip()
        user_info = f"👤 {user_name} (@{user.username or 'нет username'})"
        user_id = f"🆔 {user.id}"

        # Создаем уникальный ID для этого запроса
        request_id = f"{user.id}_{update.update_id}"

        # Формируем текст сообщения
        if message_type == "question":
            message_text = f"❓ НОВЫЙ ВОПРОС\n\n{user_info}\n{user_id}\n\n📝 Вопрос:\n{user_message}"
        elif message_type == "testing":
            message_text = f"🎯 ЗАПРОС НА ТЕСТИРОВАНИЕ\n\n{user_info}\n{user_id}\n\n📝 Тестирование:\n{user_message}"
        elif message_type == "callback":
            message_text = f"📞 ЗАПРОС ОБРАТНОГО ЗВОНКА\n\n{user_info}\n{user_id}\n\n📝 Сообщение:\n{user_message}"
        elif message_type == "free_message":
            message_text = f"💬 СООБЩЕНИЕ ОТ ПОЛЬЗОВАТЕЛЯ\n\n{user_info}\n{user_id}\n\n📝 Текст:\n{user_message}"
        else:
            message_text = f"ℹ️ ЗАПРОС\n\n{user_info}\n{user_id}\n\nТип: {message_type}\n\n📝 Сообщение:\n{user_message}"

        # Добавляем команду для ответа (теперь можно отвечать несколько раз)
        message_text += f"\n\n💬 Ответьте командой:\n/answer_{request_id} [ваш ответ]"

        # Сохраняем запрос
        pending_requests[request_id] = {
            'user_id': user.id,
            'user_name': user_name,
            'question': user_message,
            'type': message_type,
            'message_count': 0  # Счетчик ответов
        }

        logger.info(f"🔔 Отправляю уведомление менеджеру {MANAGER_CHAT_ID}")

        await context.bot.send_message(chat_id=int(MANAGER_CHAT_ID), text=message_text)
        logger.info("✅ Уведомление менеджеру отправлено!")
        return True

    except Exception as e:
        logger.error(f"❌ Ошибка уведомления менеджера: {e}")
        return False

async def handle_manager_answer(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ответов менеджера - можно отвечать несколько раз"""
    try:
        if update.message.from_user.id != int(MANAGER_CHAT_ID):
            return

        message_text = update.message.text

        if message_text.startswith('/answer_'):
            parts = message_text.split(' ', 1)
            if len(parts) == 2:
                request_id = parts[0][8:]  # Убираем '/answer_'
                answer_text = parts[1]

                if request_id in pending_requests:
                    request = pending_requests[request_id]
                    try:
                        # Отправляем ответ пользователю
                        await context.bot.send_message(
                            chat_id=request['user_id'],
                            text=f"💬 Ответ от менеджера:\n\n{answer_text}"
                        )

                        # Увеличиваем счетчик ответов
                        request['message_count'] += 1

                        # Сообщаем менеджеру об успешной отправке
                        await update.message.reply_text(
                            f"✅ Ответ отправлен! (Ответ #{request['message_count']})\n"
                            f"💡 Можете отправить еще один ответ этой же командой"
                        )

                        # Не удаляем запрос сразу - оставляем для возможных дополнительных ответов

                    except Exception as e:
                        logger.error(f"❌ Ошибка отправки ответа пользователю: {e}")
                        await update.message.reply_text("❌ Не удалось отправить ответ пользователю.")
                else:
                    await update.message.reply_text("❌ Запрос не найден. Возможно, он уже был обработан.")

    except Exception as e:
        logger.error(f"❌ Ошибка обработки ответа менеджера: {e}")

async def debug_state(update: Update, context):
    """Показывает текущее состояние бота"""
    user_data = context.user_data

    debug_info = (
        f"🔍 ДЕБАГ ИНФОРМАЦИЯ:\n"
        f"• User ID: {update.effective_user.id}\n"
        f"• User Data: {user_data}\n"
        f"• Active Requests: {len(pending_requests)}"
    )

    print(f"DEBUG: {debug_info}")
    await update.message.reply_text(debug_info)

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Завершает текущий диалог"""
    await update.message.reply_text(
        "Диалог завершен. Используйте /start чтобы начать заново.",
        reply_markup=ReplyKeyboardMarkup([["/start"]], resize_keyboard=True)
    )
    return ConversationHandler.END

# === ОСНОВНЫЕ ФУНКЦИИ ===
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Начало диалога"""
    # Очищаем данные пользователя при новом старте
    context.user_data.clear()

    keyboard = [[KeyboardButton("👨‍🏫 Я тренер"), KeyboardButton("👤 Я гость")]]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True, one_time_keyboard=False)

    await update.message.reply_text(
        "Привет! Я виртуальный менеджер «Талант»! 🏋️‍♂️\nВыбери свою роль:",
        reply_markup=reply_markup
    )
    return CHOOSING_ROLE

async def choose_role(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Выбор роли"""
    user_choice = update.message.text

    if user_choice == "👨‍🏫 Я тренер":
        questions = trainer_questions
    elif user_choice == "👤 Я гость":
        questions = guest_questions
    else:
        await update.message.reply_text("Пожалуйста, выберите роль из кнопок.")
        return CHOOSING_ROLE

    context.user_data['questions'] = questions
    context.user_data['role'] = user_choice

    buttons = [[KeyboardButton(q)] for q in questions.keys()]
    buttons.append([KeyboardButton("🔙 Назад")])
    reply_markup = ReplyKeyboardMarkup(buttons, resize_keyboard=True, one_time_keyboard=False)

    await update.message.reply_text("Выберите вопрос:", reply_markup=reply_markup)
    return CHOOSING_QUESTION

async def answer_question(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ответ на вопрос"""
    user_question = update.message.text
    questions = context.user_data.get('questions', {})

    if user_question == "🔙 Назад":
        return await start(update, context)

    logger.info(f"🔍 Вопрос: {user_question}")

    if user_question in questions:
        answer = questions[user_question]

        # Специальные случаи
        if user_question == "🎯 Тестирования":
            buttons = [[KeyboardButton(t)] for t in testing_options.keys()]
            buttons.append([KeyboardButton("🔙 Назад")])
            reply_markup = ReplyKeyboardMarkup(buttons, resize_keyboard=True, one_time_keyboard=False)
            await update.message.reply_text("Выберите тестирование:", reply_markup=reply_markup)
            return CHOOSING_TESTING

        elif user_question == "👥 Мини-группы":
            buttons = [[KeyboardButton(g)] for g in group_options.keys()]
            buttons.append([KeyboardButton("🔙 Назад")])
            reply_markup = ReplyKeyboardMarkup(buttons, resize_keyboard=True, one_time_keyboard=False)
            await update.message.reply_text("Выберите группу:", reply_markup=reply_markup)
            return CHOOSING_GROUP

        elif user_question == "📱 Запись на тренировку":
            buttons = [
                [KeyboardButton("📱 Скачать приложение"), KeyboardButton("🎥 Видео-инструкция")],
                [KeyboardButton("🔙 Назад")]
            ]
            reply_markup = ReplyKeyboardMarkup(buttons, resize_keyboard=True, one_time_keyboard=False)
            await update.message.reply_text("Запись через приложение:", reply_markup=reply_markup)
            return AWAITING_MANAGER_MESSAGE

        elif user_question == "💳 Абонементы":
            await update.message.reply_text(
                "💳 АБОНЕМЕНТЫ\n\n"
                "📲 Покупка через приложение:\n"
                "• iOS: https://apps.apple.com/ru/app/talant-sport-...\n"
                "• Android: https://www.rustore.ru/...\n\n"
                "🎥 Смотрите видео-инструкцию"
            )

        elif user_question == "🏢 Общая информация":
            await update.message.reply_text(
                "🏢 О НАС\n\n"
                "• Просторный зал • Функциональный фитнес\n"
                "• Коворкинг для тренеров • Центр тестирования\n"
                "• Мини-группы\n\n"
                "🕒 7:00-23:00 ежедневно"
            )

        elif user_question == "📞 Заказать обратный звонок":
            await update.message.reply_text(
                "📞 ЗАКАЗАТЬ ОБРАТНЫЙ ЗВОНОК\n\n"
                "Опишите ваш вопрос и оставьте номер телефона.\n"
                "Наш менеджер свяжется с вами в течение дня!"
            )
            context.user_data['awaiting_callback'] = True
            return AWAITING_CALLBACK

        else:
            await update.message.reply_text(answer)

        # Кнопки продолжения
        buttons = [
            [KeyboardButton("❓ Задать вопрос"), KeyboardButton("📞 Заказать звонок")],
            [KeyboardButton("🔙 К выбору роли"), KeyboardButton("🔙 Назад")]
        ]
        reply_markup = ReplyKeyboardMarkup(buttons, resize_keyboard=True, one_time_keyboard=False)
        await update.message.reply_text("Чем еще могу помочь?", reply_markup=reply_markup)
        return AWAITING_MANAGER_MESSAGE

    await update.message.reply_text("Выберите вопрос из списка.")
    return CHOOSING_QUESTION

async def handle_testing(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка тестирований"""
    choice = update.message.text

    if choice == "🔙 Назад":
        questions = context.user_data.get('questions', {})
        buttons = [[KeyboardButton(q)] for q in questions.keys()]
        buttons.append([KeyboardButton("🔙 Назад")])
        reply_markup = ReplyKeyboardMarkup(buttons, resize_keyboard=True, one_time_keyboard=False)
        await update.message.reply_text("Выберите вопрос:", reply_markup=reply_markup)
        return CHOOSING_QUESTION

    if choice in testing_options:
        info = testing_options[choice]
        buttons = [
            [KeyboardButton("📅 Записаться на тестирование")],
            [KeyboardButton("🔙 Назад")]
        ]
        reply_markup = ReplyKeyboardMarkup(buttons, resize_keyboard=True, one_time_keyboard=False)
        await update.message.reply_text(info, reply_markup=reply_markup)
        context.user_data['selected_testing'] = choice
        return AWAITING_MANAGER_MESSAGE

    return CHOOSING_TESTING

async def handle_groups(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка групп"""
    choice = update.message.text

    if choice == "🔙 Назад":
        questions = context.user_data.get('questions', {})
        buttons = [[KeyboardButton(q)] for q in questions.keys()]
        buttons.append([KeyboardButton("🔙 Назад")])
        reply_markup = ReplyKeyboardMarkup(buttons, resize_keyboard=True, one_time_keyboard=False)
        await update.message.reply_text("Выберите вопрос:", reply_markup=reply_markup)
        return CHOOSING_QUESTION

    if choice in group_options:
        info = group_options[choice]
        buttons = [
            [KeyboardButton("📱 Записаться в группу")],
            [KeyboardButton("🔙 Назад")]
        ]
        reply_markup = ReplyKeyboardMarkup(buttons, resize_keyboard=True, one_time_keyboard=False)
        await update.message.reply_text(info, reply_markup=reply_markup)
        return AWAITING_MANAGER_MESSAGE

    return CHOOSING_GROUP

async def handle_actions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка действий"""
    choice = update.message.text

    if choice == "❓ Задать вопрос":
        await update.message.reply_text("Опишите ваш вопрос...")
        context.user_data['awaiting_question'] = True
        return AWAITING_MANAGER_MESSAGE

    elif choice == "📞 Заказать звонок":
        await update.message.reply_text(
            "📞 ЗАКАЗАТЬ ОБРАТНЫЙ ЗВОНОК\n\n"
            "Опишите ваш вопрос и оставьте номер телефона.\n"
            "Наш менеджер свяжется с вами в течение дня!"
        )
        context.user_data['awaiting_callback'] = True
        return AWAITING_CALLBACK

    elif choice == "📅 Записаться на тестирование":
        testing = context.user_data.get('selected_testing', 'тестирование')
        await notify_manager(update, context, "testing", f"Тестирование: {testing}")
        await update.message.reply_text("✅ Заявка отправлена! Менеджер свяжется с вами.")
        return await start(update, context)

    elif choice == "📱 Записаться в группу":
        await update.message.reply_text(app_links["📱 Скачать приложение"])
        await send_video_instruction(update, context)
        return AWAITING_MANAGER_MESSAGE

    elif choice == "🎥 Видео-инструкция":
        await send_video_instruction(update, context)
        return AWAITING_MANAGER_MESSAGE

    elif choice == "📱 Скачать приложение":
        await update.message.reply_text(app_links["📱 Скачать приложение"])
        return AWAITING_MANAGER_MESSAGE

    elif choice == "🔙 К выбору роли":
        return await start(update, context)

    elif choice == "🔙 Назад":
        questions = context.user_data.get('questions', {})
        buttons = [[KeyboardButton(q)] for q in questions.keys()]
        buttons.append([KeyboardButton("🔙 Назад")])
        reply_markup = ReplyKeyboardMarkup(buttons, resize_keyboard=True, one_time_keyboard=False)
        await update.message.reply_text("Выберите вопрос:", reply_markup=reply_markup)
        return CHOOSING_QUESTION

    # Обработка текстового вопроса
    if context.user_data.get('awaiting_question'):
        await notify_manager(update, context, "question", choice)
        await update.message.reply_text("✅ Вопрос отправлен! Менеджер ответит вам.")
        context.user_data['awaiting_question'] = False
        return await start(update, context)

    # Обработка заказа обратного звонка
    if context.user_data.get('awaiting_callback'):
        await notify_manager(update, context, "callback", choice)
        await update.message.reply_text("✅ Заявка на обратный звонок отправлена! Менеджер свяжется с вами в течение дня.")
        context.user_data['awaiting_callback'] = False
        return await start(update, context)

    # Обработка свободных сообщений (вне кнопок)
    await notify_manager(update, context, "free_message", choice)
    await update.message.reply_text("✅ Мы направили ваш вопрос менеджеру. Ожидайте ответа!")
    return await start(update, context)

async def handle_callback_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка заказа обратного звонка"""
    user_message = update.message.text

    if context.user_data.get('awaiting_callback'):
        await notify_manager(update, context, "callback", user_message)
        await update.message.reply_text("✅ Заявка на обратный звонок отправлена! Менеджер свяжется с вами в течение дня.")
        context.user_data['awaiting_callback'] = False
        return await start(update, context)

    return AWAITING_CALLBACK

async def fallback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик для сообщений вне ConversationHandler"""
    text = update.message.text
    user = update.message.from_user

    # Игнорируем команды
    if text.startswith('/'):
        return

    # Отправляем свободное сообщение менеджеру
    await notify_manager(update, context, "free_message", text)
    await update.message.reply_text("✅ Мы направили ваш вопрос менеджеру. Ожидайте ответа!\n\nИспользуйте /start для возврата в меню.")

def main():
    """Запуск бота"""
    try:
        # Запускаем веб-сервер для поддержания работы 24/7
        keep_alive()
        print("🌐 Веб-сервер запущен для работы 24/7")

        # Проверяем наличие обязательных переменных
        if not TOKEN:
            logger.error("❌ TELEGRAM_BOT_TOKEN не установлен в Secrets!")
            return
        if not MANAGER_CHAT_ID:
            logger.error("❌ MANAGER_CHAT_ID не установлен в Secrets!")
            return

        print(f"🔧 Настройки:")
        print(f"   Токен: {TOKEN[:10]}...")
        print(f"   MANAGER_CHAT_ID: {MANAGER_CHAT_ID}")
        print(f"   VIDEO_FILE_ID: {VIDEO_FILE_IDS.get('app_instruction')}")

        application = ApplicationBuilder().token(TOKEN).build()

        # Добавляем тестовые команды
        application.add_handler(CommandHandler("test_video", test_video))
        application.add_handler(CommandHandler("debug", debug_state))

        # Добавляем обработчик для получения file_id видео
        application.add_handler(MessageHandler(filters.VIDEO | filters.Document.VIDEO, get_video_id))

        # ConversationHandler
        conv_handler = ConversationHandler(
            entry_points=[CommandHandler('start', start)],
            states={
                CHOOSING_ROLE: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, choose_role)
                ],
                CHOOSING_QUESTION: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, answer_question)
                ],
                CHOOSING_TESTING: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, handle_testing)
                ],
                CHOOSING_GROUP: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, handle_groups)
                ],
                AWAITING_MANAGER_MESSAGE: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, handle_actions)
                ],
                AWAITING_CALLBACK: [
                    MessageHandler(filters.TEXT & ~filters.COMMAND, handle_callback_request)
                ]
            },
            fallbacks=[
                CommandHandler('start', start),
                CommandHandler('cancel', cancel)
            ]
        )

        application.add_handler(conv_handler)

        # Обработчик ответов менеджера (только для менеджера)
        application.add_handler(MessageHandler(
            filters.TEXT & filters.User(user_id=int(MANAGER_CHAT_ID)) & filters.COMMAND,
            handle_manager_answer
        ))

        # Обработчик для свободных сообщений (вне ConversationHandler)
        application.add_handler(MessageHandler(
            filters.TEXT & ~filters.COMMAND, 
            fallback_handler
        ))

        logger.info("✅ Бот запущен и готов к работе!")
        application.run_polling()

    except Exception as e:
        logger.critical(f"❌ Критическая ошибка при запуске бота: {e}")

if __name__ == '__main__':
    main()
