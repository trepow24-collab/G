import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import sqlite3
import time

TOKEN = "8032107570:AAHNjjbH37w9aYDSeBNfSa7YFLlkiEdjRCk"
OWNER_ID = 8580974325

bot = telebot.TeleBot(TOKEN)

# БД для каналов
conn = sqlite3.connect('channels.db', check_same_thread=False)
cursor = conn.cursor()
cursor.execute('''
CREATE TABLE IF NOT EXISTS channels (
    channel_id TEXT PRIMARY KEY,
    channel_title TEXT,
    channel_username TEXT,
    added_date INTEGER
)
''')
conn.commit()

# ---------- РАБОТА С КАНАЛАМИ ----------
def add_channel_auto(channel_id, title, username):
    try:
        cursor.execute(
            "INSERT OR REPLACE INTO channels (channel_id, channel_title, channel_username, added_date) VALUES (?, ?, ?, ?)",
            (str(channel_id), title, username, int(time.time()))
        )
        conn.commit()
        return True
    except:
        return False

def remove_channel(channel_id):
    cursor.execute("DELETE FROM channels WHERE channel_id = ?", (str(channel_id),))
    conn.commit()
    return cursor.rowcount > 0

def get_all_channels():
    cursor.execute("SELECT channel_id, channel_title, channel_username FROM channels")
    return cursor.fetchall()

# ---------- ПРОВЕРКА ПОДПИСОК ----------
def check_user_subscriptions(user_id):
    channels = get_all_channels()
    not_subscribed = []
    
    for ch_id, title, username in channels:
        try:
            member = bot.get_chat_member(ch_id, user_id)
            if member.status not in ['member', 'administrator', 'creator']:
                not_subscribed.append((ch_id, title, username))
        except:
            not_subscribed.append((ch_id, title, username))
    
    return not_subscribed

def get_subscribe_keyboard(not_subscribed_channels):
    markup = InlineKeyboardMarkup(row_width=1)
    
    for ch_id, title, username in not_subscribed_channels:
        if username:
            link = f"https://t.me/{username}"
            button_text = f"📢 Подписаться: {title or username}"
            markup.add(InlineKeyboardButton(button_text, url=link))
    
    markup.add(InlineKeyboardButton("✅ Проверить подписку", callback_data="check_subs"))
    return markup

# ---------- ЛЮБОЕ СООБЩЕНИЕ ОТ ОБЫЧНОГО ПОЛЬЗОВАТЕЛЯ ----------
@bot.message_handler(func=lambda message: message.from_user.id != OWNER_ID)
def handle_user_message(message):
    user_id = message.from_user.id
    not_subscribed = check_user_subscriptions(user_id)
    
    if not_subscribed:
        markup = get_subscribe_keyboard(not_subscribed)
        text = "🚫 **ДОСТУП ЗАПРЕЩЁН**\n\nПодпишитесь на каналы:\n"
        for ch_id, title, username in not_subscribed:
            text += f"• {title or 'Канал'}"
            if username:
                text += f" (@{username})"
            text += "\n"
        text += "\n✅ После подписки нажмите «Проверить подписку»"
        bot.send_message(user_id, text, parse_mode="Markdown", reply_markup=markup)
        return
    
    # Если подписан на всё — тишина, никаких ответов
    pass

# ---------- КНОПКА ПРОВЕРКИ ПОДПИСОК ----------
@bot.callback_query_handler(func=lambda call: call.data == "check_subs" and call.from_user.id != OWNER_ID)
def check_subscriptions_callback(call):
    user_id = call.from_user.id
    not_subscribed = check_user_subscriptions(user_id)
    
    if not_subscribed:
        markup = get_subscribe_keyboard(not_subscribed)
        text = "❌ **ВЫ НЕ ПОДПИСАНЫ**\n\nОсталось:\n"
        for ch_id, title, username in not_subscribed:
            text += f"• {title or 'Канал'}"
            if username:
                text += f" (@{username})"
            text += "\n"
        bot.edit_message_text(text, call.message.chat.id, call.message.message_id, parse_mode="Markdown", reply_markup=markup)
        bot.answer_callback_query(call.id, "❌ Нет подписки")
    else:
        bot.edit_message_text("✅ **ДОСТУП ОТКРЫТ**\n\nСпасибо за подписки!", call.message.chat.id, call.message.message_id, parse_mode="Markdown")
        bot.answer_callback_query(call.id, "✅ Доступ получен")

# ---------- АДМИН ПАНЕЛЬ (только владелец) ----------
@bot.message_handler(commands=['start', 'admin'])
def admin_panel(message):
    if message.from_user.id != OWNER_ID:
        # Обычный пользователь — проверяем подписки
        user_id = message.from_user.id
        not_subscribed = check_user_subscriptions(user_id)
        if not_subscribed:
            markup = get_subscribe_keyboard(not_subscribed)
            text = "🚫 **ДОСТУП ЗАПРЕЩЁН**\n\nПодпишитесь на каналы:"
            bot.reply_to(message, text, parse_mode="Markdown", reply_markup=markup)
        return
    
    # Владелец — панель управления
    markup = InlineKeyboardMarkup(row_width=1)
    markup.add(InlineKeyboardButton("📢 РАССЫЛКА", callback_data="start_broadcast"))
    markup.add(InlineKeyboardButton("❌ УДАЛИТЬ КАНАЛ", callback_data="show_remove_channels"))
    markup.add(InlineKeyboardButton("📋 СПИСОК КАНАЛОВ", callback_data="list_channels"))
    bot.reply_to(message, "🔧 **АДМИН ПАНЕЛЬ**", parse_mode="Markdown", reply_markup=markup)

# ---------- РАССЫЛКА (ТИХАЯ — ТОЛЬКО ОТПРАВКА) ----------
@bot.callback_query_handler(func=lambda call: call.from_user.id == OWNER_ID and call.data == "start_broadcast")
def ask_broadcast_text(call):
    bot.send_message(OWNER_ID, "✏️ Введите текст для рассылки (бот отправит молча):")
    bot.register_next_step_handler(call.message, send_broadcast_silent)

def send_broadcast_silent(message):
    if message.from_user.id != OWNER_ID:
        return
    
    text = message.text
    channels = get_all_channels()
    
    if not channels:
        bot.send_message(OWNER_ID, "❌ Нет каналов")
        return
    
    # Тихая отправка — без уведомлений владельцу
    for ch_id, title, username in channels:
        try:
            bot.send_message(ch_id, f"📢 {text}")
            time.sleep(0.3)
        except:
            pass  # Молча пропускаем ошибки
    
    # Одно короткое подтверждение владельцу
    bot.send_message(OWNER_ID, "✅ Готово")

# ---------- УДАЛЕНИЕ КАНАЛОВ ----------
@bot.callback_query_handler(func=lambda call: call.from_user.id == OWNER_ID and call.data == "show_remove_channels")
def show_remove_list(call):
    channels = get_all_channels()
    if not channels:
        bot.send_message(OWNER_ID, "📭 Нет каналов")
        return
    
    markup = InlineKeyboardMarkup(row_width=1)
    for ch_id, title, username in channels:
        display = title if title else (f"@{username}" if username else ch_id[:15])
        markup.add(InlineKeyboardButton(f"❌ {display}", callback_data=f"remove_{ch_id}"))
    
    bot.send_message(OWNER_ID, "🗑 Выберите канал для удаления:", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.from_user.id == OWNER_ID and call.data.startswith("remove_"))
def execute_remove(call):
    ch_id = call.data.replace("remove_", "")
    if remove_channel(ch_id):
        bot.answer_callback_query(call.id, "✅ Удалён")
        bot.send_message(OWNER_ID, f"✅ Канал удалён")
    else:
        bot.answer_callback_query(call.id, "❌ Ошибка")

# ---------- СПИСОК КАНАЛОВ ----------
@bot.callback_query_handler(func=lambda call: call.from_user.id == OWNER_ID and call.data == "list_channels")
def list_all_channels(call):
    channels = get_all_channels()
    if not channels:
        txt = "📭 Каналов нет"
    else:
        txt = f"📋 Каналов: {len(channels)}\n\n"
        for ch_id, title, username in channels:
            txt += f"• {title or 'Без названия'}"
            if username:
                txt += f" (@{username})"
            txt += f"\n  ID: {ch_id}\n\n"
    bot.send_message(OWNER_ID, txt)

# ---------- АВТОДОБАВЛЕНИЕ КОГДА БОТА ДЕЛАЮТ АДМИНОМ ----------
@bot.my_chat_member_handler()
def on_bot_added_as_admin(message):
    new_status = message.new_chat_member.status
    old_status = message.old_chat_member.status
    
    if new_status in ["administrator", "member"] and old_status in ["left", "kicked"]:
        channel_id = str(message.chat.id)
        channel_title = message.chat.title or "Без названия"
        channel_username = message.chat.username
        
        if add_channel_auto(channel_id, channel_title, channel_username):
            notify = f"➕ БОТ ДОБАВЛЕН В КАНАЛ\n\n📌 {channel_title}"
            if channel_username:
                notify += f"\n🔗 @{channel_username}"
            notify += f"\n🆔 {channel_id}"
            bot.send_message(OWNER_ID, notify)
            
            try:
                bot.send_message(channel_id, "🤖 Бот активирован")
            except:
                pass
    
    elif new_status in ["left", "kicked"] and old_status in ["administrator", "member"]:
        channel_id = str(message.chat.id)
        remove_channel(channel_id)
        bot.send_message(OWNER_ID, f"❌ Бот удалён из: {message.chat.title or channel_id}")

# ---------- ЗАПУСК ----------
def start_bot():
    print("SWILL бот запущен")
    print("Режим: обязательные подписки на ВСЕ каналы где бот админ")
    print("Расслыка: тихая, только отправка")
    print(f"Владелец: {OWNER_ID}")
    bot.infinity_polling()

if __name__ == "__main__":
    start_bot()