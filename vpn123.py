import telebot
import sqlite3
import random
import string
from telebot import types

BOT_TOKEN = "Y"
ADMIN_ID = 7809961786

bot = telebot.TeleBot(BOT_TOKEN)

def init_db():
    conn = sqlite3.connect('proxy_keys.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            has_key BOOLEAN DEFAULT 0,
            key TEXT,
            request_id INTEGER
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            username TEXT,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()


init_db()

def generate_key():
    return ''.join(random.choices(string.ascii_letters + string.digits, k=16))


@bot.message_handler(commands=['start'])
def start(message):
    user_id = message.from_user.id
    username = message.from_user.username or message.from_user.first_name

    conn = sqlite3.connect('proxy_keys.db')
    cursor = conn.cursor()
    cursor.execute('SELECT has_key FROM users WHERE user_id = ?', (user_id,))
    result = cursor.fetchone()

    if result and result[0]:
        cursor.execute('SELECT key FROM users WHERE user_id = ?', (user_id,))
        key = cursor.fetchone()[0]
        bot.reply_to(message, f"Ваш ключ уже выдан:\n`{key}`\n\nПовторно получить ключ нельзя.",
                     parse_mode='Markdown')
    else:
        cursor.execute('SELECT status FROM requests WHERE user_id = ? AND status = "pending"', (user_id,))
        if cursor.fetchone():
            bot.reply_to(message, "⏳ Ваш запрос на ключ уже ожидает рассмотрения админом.")
        else:
            cursor.execute('INSERT OR IGNORE INTO users (user_id, username) VALUES (?, ?)',
                           (user_id, username))
            cursor.execute('INSERT INTO requests (user_id, username) VALUES (?, ?)',
                           (user_id, username))
            request_id = cursor.lastrowid
            cursor.execute('UPDATE users SET request_id = ? WHERE user_id = ?',
                           (request_id, user_id))
            conn.commit()
            conn.close()
            bot.send_message(ADMIN_ID,
                             f"Новый запрос на ключ #{request_id}\n"
                             f"Пользователь: @{username} (ID: {user_id})\n"
                             f"/approve_{request_id} - Одобрить\n"
                             f"/reject_{request_id} - Отклонить")

            bot.reply_to(message,
                         f"Запрос отправлен администратору!\n"
                         f"Ожидайте рассмотрения.\n\n"
                         f"Ваш запрос: #{request_id}")

@bot.message_handler(func=lambda message: message.from_user.id == ADMIN_ID)
def admin_commands(message):
    if message.text.startswith('/approve_'):
        try:
            request_id = int(message.text.split('_')[1])
            conn = sqlite3.connect('proxy_keys.db')
            cursor = conn.cursor()

            cursor.execute('SELECT user_id, username FROM requests WHERE id = ? AND status = "pending"',
                           (request_id,))
            result = cursor.fetchone()

            if result:
                user_id, username = result
                key = generate_key()

                # Выдаем ключ
                cursor.execute('UPDATE users SET has_key = 1, key = ? WHERE user_id = ?',
                               (key, user_id))
                cursor.execute('UPDATE requests SET status = "approved" WHERE id = ?',
                               (request_id,))
                conn.commit()
                conn.close()

                bot.send_message(user_id,
                                 f"Ваш запрос одобрен!\n"
                                 f"Ваш ключ для прокси:\n`{key}`\n\n"
                                 f"Сохраните ключ - повторно выдать нельзя!", parse_mode='Markdown')
                bot.reply_to(message, f"Ключ выдан пользователю @{username} (ID: {user_id})")
            else:
                bot.reply_to(message, "Запрос не найден или уже обработан.")
        except:
            bot.reply_to(message, "Неверный формат команды.")

    elif message.text.startswith('/reject_'):
        try:
            request_id = int(message.text.split('_')[1])
            conn = sqlite3.connect('proxy_keys.db')
            cursor = conn.cursor()

            cursor.execute('SELECT user_id, username FROM requests WHERE id = ? AND status = "pending"',
                           (request_id,))
            result = cursor.fetchone()

            if result:
                user_id, username = result
                cursor.execute('UPDATE requests SET status = "rejected" WHERE id = ?',
                               (request_id,))
                conn.commit()
                conn.close()

                bot.send_message(user_id,
                                 "Ваш запрос на ключ отклонен администратором.")
                bot.reply_to(message, f"Запрос #{request_id} от @{username} отклонен.")
            else:
                bot.reply_to(message, "Запрос не найден или уже обработан.")
        except:
            bot.reply_to(message, "Неверный формат команды.")

    elif message.text == '/stats':
        conn = sqlite3.connect('proxy_keys.db')
        cursor = conn.cursor()
        total_users = cursor.execute('SELECT COUNT(*) FROM users').fetchone()[0]
        with_key = cursor.execute('SELECT COUNT(*) FROM users WHERE has_key = 1').fetchone()[0]
        pending = cursor.execute('SELECT COUNT(*) FROM requests WHERE status = "pending"').fetchone()[0]
        conn.close()

        bot.reply_to(message,
                     f"Статистика:\n"
                     f"Всего пользователей: {total_users}\n"
                     f"С ключами: {with_key}\n"
                     f"Ожидают: {pending}")

@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    if call.from_user.id != ADMIN_ID:
        bot.answer_callback_query(call.id, "У вас нет прав администратора.")
        return

    if call.data.startswith('approve_'):
        request_id = int(call.data.split('_')[1])
        pass
    elif call.data.startswith('reject_'):
        request_id = int(call.data.split('_')[1])
        pass


if __name__ == '__main__':
    print("Бот запущен...")
    bot.polling(none_stop=True)
