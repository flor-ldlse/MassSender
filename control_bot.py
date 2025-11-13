import os
import json
import asyncio
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    filters,
    ContextTypes,
    PreCheckoutQueryHandler,
)
from telegram.error import TelegramError, BadRequest
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv('BOT_TOKEN')
BOT_USERNAME = os.getenv('BOT_USERNAME', 'YOUR_BOT_USERNAME')
ADMIN_ID = int(os.getenv('ADMIN_ID', 0))
ADMIN_USERNAME = os.getenv('ADMIN_USERNAME', 'ldlse')
TELETHON_API_ID = int(os.getenv('API_ID'))
TELETHON_API_HASH = os.getenv('API_HASH')
CHANNEL_USERNAME = os.getenv('CHANNEL_USERNAME', 'YOUR_CHANNEL')
CHANNEL_ID = int(os.getenv('CHANNEL_ID', '-100000000000'))

REGISTERED_USERS_FILE = 'registered_users.json'
BLOCKED_USERS_FILE = 'blocked_users.json'
PAID_USERS_FILE = 'paid_users.json'
REFERRAL_FILE = 'referrals.json'

os.makedirs('sessions', exist_ok=True)
os.makedirs('photos', exist_ok=True)

STICKERS = {
    'add': '➕',
    'list': '📋',
    'edit': '✏️',
    'delay': '⏱️',
    'toggle': '🔀',
    'delete': '🗑️',
    'payment': '⭐',
    'referral': '🎁',
    'manage': '👥',
    'back': '◀️',
    'subscribe': '📢',
    'check': '✅',
    'ok': '✅',
    'error': '❌',
    'warning': '⚠️',
    'info': 'ℹ️',
    'menu': '🤖',
    'security': '🔐',
    'no_security': '🔓',
    'paid': '💳',
    'free': '📌',
    'referrals': '👥',
    'bonus': '⭐',
    'chat': '💬',
    'photo': '📷',
    'link': '🔗',
    'code': '📝',
    'minutes': '🕐',
    'block': '🚫',
    'admin': '👨‍💼',
    'copy': '📋',
    'send': '📤',
    'user': '👤',
    'channels': '📺',
    'success': '🎉',
    'star': '⭐',
    'heart': '❤️',
    'setting': '⚙️',
}

async def safe_callback_answer(query, text="", show_alert=False):
    """Безопасный ответ на callback"""
    try:
        await query.answer(text=text, show_alert=show_alert, cache_time=0)
        return True
    except BadRequest as e:
        error_msg = str(e)
        if "too old" in error_msg.lower() or "timeout" in error_msg.lower():
            print(f"Предупреждение: Устаревший запрос - {error_msg}")
        else:
            print(f"Ошибка BadRequest: {error_msg}")
        return False
    except Exception as e:
        print(f"Предупреждение: Ошибка при ответе - {e}")
        return False

def save_config(user_id, config):
    """Сохранить конфиг И создать сигнал для userbot"""
    config_file = f'broadcasts_user_{user_id}.json'
    try:
        with open(config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, ensure_ascii=False, indent=2)
        print(f"[{user_id}] ✅ Конфиг сохранен")
        
        flag_file = f'update_signal_{user_id}.flag'
        with open(flag_file, 'w') as f:
            f.write(str(datetime.now().timestamp()))
        print(f"[{user_id}] 🚀 Сигнал отправлен юзерботу (обновления через 5 сек)")
        return True
    except Exception as e:
        print(f"[{user_id}] ❌ Ошибка сохранения: {e}")
        return False

def load_blocked_users():
    if os.path.exists(BLOCKED_USERS_FILE):
        try:
            with open(BLOCKED_USERS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_blocked_users(blocked):
    with open(BLOCKED_USERS_FILE, 'w', encoding='utf-8') as f:
        json.dump(blocked, f, ensure_ascii=False, indent=2)

def is_user_blocked(user_id):
    blocked = load_blocked_users()
    return str(user_id) in blocked

def block_user(user_id, reason=""):
    blocked = load_blocked_users()
    blocked[str(user_id)] = {
        'blocked_at': str(datetime.now()),
        'reason': reason
    }
    save_blocked_users(blocked)
    print(f"[{user_id}] 🚫 Пользователь заблокирован: {reason}")

def unblock_user(user_id):
    blocked = load_blocked_users()
    if str(user_id) in blocked:
        del blocked[str(user_id)]
    save_blocked_users(blocked)
    print(f"[{user_id}] ✅ Пользователь разблокирован")

def load_paid_users():
    if os.path.exists(PAID_USERS_FILE):
        try:
            with open(PAID_USERS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_paid_users(paid):
    with open(PAID_USERS_FILE, 'w', encoding='utf-8') as f:
        json.dump(paid, f, ensure_ascii=False, indent=2)

def is_user_paid(user_id):
    paid = load_paid_users()
    user_paid = paid.get(str(user_id), {})
    
    if not user_paid:
        return False
    
    if 'expires_at' in user_paid:
        try:
            expires = datetime.fromisoformat(user_paid['expires_at'])
            if datetime.now() > expires:
                return False
        except:
            pass
    
    return True

def add_user_to_paid(user_id, days=None, amount=300):
    paid = load_paid_users()
    expires_at = None
    if days:
        expires_at = (datetime.now() + timedelta(days=days)).isoformat()
    
    paid[str(user_id)] = {
        'paid_at': str(datetime.now()),
        'status': 'active',
        'amount': amount,
        'expires_at': expires_at
    }
    save_paid_users(paid)

def remove_user_from_paid(user_id):
    paid = load_paid_users()
    if str(user_id) in paid:
        del paid[str(user_id)]
    save_paid_users(paid)

def load_referrals():
    if os.path.exists(REFERRAL_FILE):
        try:
            with open(REFERRAL_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_referrals(referrals):
    with open(REFERRAL_FILE, 'w', encoding='utf-8') as f:
        json.dump(referrals, f, ensure_ascii=False, indent=2)

def get_referral_code(user_id):
    referrals = load_referrals()
    if str(user_id) not in referrals:
        referrals[str(user_id)] = {
            'code': f"ref_{user_id}",
            'referrals': [],
            'bonus_balance': 0,
            'created_at': str(datetime.now())
        }
        save_referrals(referrals)
    return referrals[str(user_id)]['code']

def add_referral(referrer_id, referral_id):
    referrals = load_referrals()
    if str(referrer_id) not in referrals:
        referrals[str(referrer_id)] = {
            'code': f"ref_{referrer_id}",
            'referrals': [],
            'bonus_balance': 0,
            'created_at': str(datetime.now())
        }
    if str(referral_id) not in referrals[str(referrer_id)]['referrals']:
        referrals[str(referrer_id)]['referrals'].append(str(referral_id))
    save_referrals(referrals)

def is_user_referred(user_id):
    referrals = load_referrals()
    for referrer_id, data in referrals.items():
        if str(user_id) in data.get('referrals', []):
            return referrer_id
    return None

def get_referrer_id_from_code(code):
    if not code.startswith('ref_'):
        return None
    try:
        return int(code.replace('ref_', ''))
    except:
        return None

def add_referrer_bonus(referrer_id, days=7):
    add_user_to_paid(referrer_id, days=days, amount=0)
    print(f"[{referrer_id}] 🎁 Получил бонус на {days} дней за реферала!")

def get_referral_info(user_id):
    referrals = load_referrals()
    user_ref = referrals.get(str(user_id), {})
    return {
        'code': user_ref.get('code', f"ref_{user_id}"),
        'referrals': len(user_ref.get('referrals', [])),
        'bonus_balance': user_ref.get('bonus_balance', 0)
    }

def load_registered_users():
    if os.path.exists(REGISTERED_USERS_FILE):
        try:
            with open(REGISTERED_USERS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_registered_users(users):
    with open(REGISTERED_USERS_FILE, 'w', encoding='utf-8') as f:
        json.dump(users, f, ensure_ascii=False, indent=2)

def find_and_load_sessions():
    users = load_registered_users()
    sessions_dir = 'sessions'
    
    if not os.path.exists(sessions_dir):
        os.makedirs(sessions_dir, exist_ok=True)
    
    for filename in os.listdir(sessions_dir):
        if filename.endswith('.session'):
            try:
                user_id_str = filename.replace('session_', '').replace('.session', '')
                user_id = int(user_id_str)
                
                if str(user_id) not in users:
                    session_path = os.path.join(sessions_dir, filename)
                    users[str(user_id)] = {
                        'phone': 'Imported',
                        'api_id': TELETHON_API_ID,
                        'api_hash': TELETHON_API_HASH,
                        'session_file': session_path,
                        'has_2fa': False,
                        'registered_at': str(datetime.now()),
                        'session_imported': True
                    }
                else:
                    session_path = os.path.join(sessions_dir, filename)
                    users[str(user_id)]['session_file'] = session_path
            except ValueError:
                continue
    
    save_registered_users(users)
    return users

def load_config(user_id):
    config_file = f'broadcasts_user_{user_id}.json'
    if os.path.exists(config_file):
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}
    return {}

async def is_user_subscribed(bot, user_id, channel_id):
    try:
        print(f"[{user_id}] 🔍 Проверяю подписку...")
        member = await bot.get_chat_member(chat_id=channel_id, user_id=user_id)
        status = str(member.status).lower()
        
        is_sub = status in ["member", "administrator", "creator", "restricted"]
        status_text = "✅ ПОДПИСАН" if is_sub else "❌ НЕ ПОДПИСАН"
        print(f"[{user_id}] 📊 Результат: {status_text}")
        return is_sub
    
    except Exception as e:
        error_msg = str(e)
        print(f"[{user_id}] 📋 Telegram Error: {error_msg[:80]}")
        
        if "chat not found" in error_msg.lower():
            print(f"[{user_id}] ❌ ОШИБКА: Канал не найден!")
            return False
        
        if "not a member" in error_msg.lower() or "user not found" in error_msg.lower():
            print(f"[{user_id}] ❌ Не подписан на канал")
            return False
        
        if "CREATOR" in error_msg.upper():
            print(f"[{user_id}] ✅ CREATOR - владелец канала подписан")
            return True
        
        return False

async def check_subscription(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    print(f"[{user_id}] 🔔 Проверяю подписку...")
    
    is_subscribed = await is_user_subscribed(context.bot, user_id, CHANNEL_ID)
    
    if not is_subscribed:
        print(f"[{user_id}] ❌ Не подписан - показываю меню подписки")
        keyboard = [
            [InlineKeyboardButton(f"{STICKERS['subscribe']} Подписаться на канал", url=f"https://t.me/{CHANNEL_USERNAME}")],
            [InlineKeyboardButton(f"{STICKERS['check']} Проверить подписку", callback_data='check_sub')]
        ]
        
        text = (
            f"{STICKERS['subscribe']} ПОДПИШИТЕСЬ НА КАНАЛ\n\n"
            f"Чтобы получить доступ, подпишитесь на наш канал {STICKERS['heart']}\n\n"
            f"После подписки нажмите 'Проверить подписку' {STICKERS['check']}"
        )
        
        if update.callback_query:
            await update.callback_query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
        else:
            await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
        
        return False
    
    print(f"[{user_id}] ✅ Подписан - даю доступ")
    return True

async def check_subscription_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = update.effective_user.id
    
    print(f"[{user_id}] 🔄 Пользователь нажал 'Проверить подписку'")
    
    try:
        await safe_callback_answer(query)
        
        is_subscribed = await is_user_subscribed(context.bot, user_id, CHANNEL_ID)
        
        if is_subscribed:
            print(f"[{user_id}] ✅ Подписка подтверждена!")
            await query.edit_message_text(f"{STICKERS['ok']} Спасибо за подписку! Добро пожаловать! {STICKERS['success']}")
            await asyncio.sleep(1.5)
            await start(update, context)
        else:
            print(f"[{user_id}] ❌ По-прежнему не подписан")
            await safe_callback_answer(query, f"{STICKERS['error']} Вы ещё не подписаны на канал. Убедитесь, что подписались и попробуйте снова.", show_alert=True)
    
    except Exception as e:
        print(f"[{user_id}] ❌ Ошибка проверки: {e}")
        await safe_callback_answer(query, f"{STICKERS['error']} Ошибка: {str(e)[:100]}", show_alert=True)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Главное меню"""
    user_id = update.effective_user.id
    
    if not await check_subscription(update, context):
        return
    
    if is_user_blocked(user_id):
        blocked = load_blocked_users()
        block_info = blocked.get(str(user_id), {})
        reason = block_info.get('reason', 'без причины')
        
        text = (
            f"{STICKERS['block']} ВЫ ЗАБЛОКИРОВАНЫ\n\n"
            f"📅 Дата: {block_info.get('blocked_at', '?')}\n"
            f"{STICKERS['info']} Причина: {reason}\n\n"
            f"{STICKERS['error']} Доступ запрещён"
        )
        
        if update.callback_query:
            await update.callback_query.edit_message_text(text)
        else:
            await update.message.reply_text(text)
        return
    
    users = find_and_load_sessions()
    
    if str(user_id) not in users:
        text = (
            f"{STICKERS['error']} ВЫ НЕ ЗАРЕГИСТРИРОВАНЫ\n\n"
            f"📞 Обратитесь к администратору:\n\n"
            f"@{ADMIN_USERNAME}\n\n"
            f"{STICKERS['chat']} Напишите админу и получите доступ"
        )
        
        if update.callback_query:
            await update.callback_query.edit_message_text(text, parse_mode='HTML')
        else:
            await update.message.reply_text(text, parse_mode='HTML')
        return
    
    user_info = users.get(str(user_id), {})
    has_2fa = user_info.get('has_2fa', False)
    session_file = user_info.get('session_file')
    
    if not session_file or not os.path.exists(session_file):
        text = (
            f"{STICKERS['error']} Session файл не найден\n\n"
            f"📞 Обратитесь к администратору:\n\n"
            f"@{ADMIN_USERNAME}"
        )
        
        if update.callback_query:
            await update.callback_query.edit_message_text(text, parse_mode='HTML')
        else:
            await update.message.reply_text(text, parse_mode='HTML')
        return
    
    paid_status = f"{STICKERS['paid']} БЕЗ ВОДЯНОГО ЗНАКА" if is_user_paid(user_id) else f"{STICKERS['free']} НА БЕСПЛАТНОЙ ВЕРСИИ"
    referrer_id = is_user_referred(user_id)
    ref_info = get_referral_info(user_id)
    ref_bonus = f"\n{STICKERS['referrals']} Рефералов: {ref_info['referrals']}" if ref_info['referrals'] > 0 else ""
    
    keyboard = [
        [InlineKeyboardButton(f"{STICKERS['add']} Добавить рассылку", callback_data='add')],
        [InlineKeyboardButton(f"{STICKERS['list']} Мои рассылки", callback_data='list')],
        [InlineKeyboardButton(f"{STICKERS['edit']} Редактировать", callback_data='edit')],
        [InlineKeyboardButton(f"{STICKERS['delay']} Задержка", callback_data='delay')],
        [InlineKeyboardButton(f"{STICKERS['toggle']} Вкл/Выкл", callback_data='toggle')],
        [InlineKeyboardButton(f"{STICKERS['delete']} Удалить", callback_data='delete')],
        [InlineKeyboardButton(f"{STICKERS['payment']} Удалить водяной знак", callback_data='payment')],
        [InlineKeyboardButton(f"{STICKERS['referral']} Реферальная ссылка", callback_data='referral')],
    ]
    
    if user_id == ADMIN_ID:
        keyboard.append([InlineKeyboardButton(f"{STICKERS['manage']} Управление", callback_data='manage_access')])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    security = f"{STICKERS['security']} 2FA" if has_2fa else f"{STICKERS['no_security']} Без 2FA"
    text = f"{STICKERS['menu']} ГЛАВНОЕ МЕНЮ\n{security}\n{paid_status}{ref_bonus}\n\nВыберите действие:"
    
    if update.callback_query:
        await update.callback_query.edit_message_text(text, reply_markup=reply_markup)
    else:
        await update.message.reply_text(text, reply_markup=reply_markup)

async def back_to_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Возврат в меню"""
    await start(update, context)

async def referral_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    user_id = update.effective_user.id
    ref_info = get_referral_info(user_id)
    ref_code = ref_info['code']
    ref_link = f"https://t.me/{BOT_USERNAME}?start={ref_code}"
    
    text = (
        f"{STICKERS['referral']} РЕФЕРАЛЬНАЯ ПРОГРАММА\n\n"
        f"{STICKERS['code']} Код: {ref_code}\n"
        f"{STICKERS['link']} Ссылка: {ref_link}\n\n"
        f"{STICKERS['referrals']} Друзей: {ref_info['referrals']}\n"
        f"{STICKERS['bonus']} Бонус: {'Активен' if is_user_paid(user_id) else 'Нет'}\n\n"
        f"За каждого оплатившего друга:\n"
        f" - Получишь 7 дней {STICKERS['payment']} БЕЗ ВОДЯНОГО ЗНАКА\n"
        f" - Друг получит скидку 20% (240 вместо 300)"
    )
    
    keyboard = [
        [InlineKeyboardButton(f"{STICKERS['copy']} Скопировать ссылку", callback_data='copy_ref')],
        [InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='back')]
    ]
    
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def copy_ref_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = update.effective_user.id
    
    try:
        await safe_callback_answer(query)
        
        ref_info = get_referral_info(user_id)
        ref_code = ref_info['code']
        ref_link = f"https://t.me/{BOT_USERNAME}?start={ref_code}"
        
        text = (
            f"{STICKERS['referral']} ТВОЯ РЕФЕРАЛЬНАЯ ССЫЛКА\n\n"
            f"`{ref_link}`\n\n"
            f"{STICKERS['send']} Отправь друзьям!\n"
            f"Когда они оплатят {STICKERS['payment']} ты получишь бонус {STICKERS['bonus']}"
        )
        
        keyboard = [[InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='referral')]]
        
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')
        print(f"[{user_id}] ✅ Реф-ссылка скопирована")
    
    except Exception as e:
        print(f"[{user_id}] ❌ Ошибка: {e}")

async def add_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    user_id = update.effective_user.id
    
    await safe_callback_answer(query)
    context.user_data.clear()
    context.user_data['state'] = 'add_waiting_chat_id'
    
    await query.edit_message_text(f"{STICKERS['info']} Введите ID чата или username:")

async def handle_add_broadcast_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    if query.data == 'add_photo_yes':
        context.user_data['state'] = 'add_waiting_photo'
        await query.edit_message_text(f"{STICKERS['send']} Отправьте фото:")
    elif query.data == 'add_photo_no':
        context.user_data['photo_path'] = None
        await save_add_broadcast(query, context, update.effective_user.id)

async def save_add_broadcast(update_or_query, context, user_id):
    try:
        chat_id = context.user_data.get('chat_id')
        message = context.user_data.get('message')
        photo_path = context.user_data.get('photo_path')
        
        if not chat_id or not message:
            return
        
        config = load_config(user_id)
        config[chat_id] = {
            'message': message,
            'photo_path': photo_path,
            'delay_minutes': 60,
            'active': True
        }
        
        save_config(user_id, config)
        
        keyboard = [[InlineKeyboardButton(f"{STICKERS['back']} В меню", callback_data='back')]]
        text = f"{STICKERS['ok']} Рассылка добавлена!\n{STICKERS['chat']} Чат: {chat_id}\n{STICKERS['delay']} Задержка: 60 мин"
        
        try:
            await update_or_query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
        except:
            try:
                await update_or_query.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
            except:
                pass
        
        context.user_data.clear()
    
    except Exception as e:
        print(f"❌ ОШИБКА: {e}")
        context.user_data.clear()

async def list_broadcasts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    user_id = update.effective_user.id
    config = load_config(user_id)
    
    if not config:
        await query.edit_message_text(f"{STICKERS['info']} Нет рассылок")
        return
    
    text = f"{STICKERS['list']} РАССЫЛКИ:\n\n"
    
    for idx, (chat_id, settings) in enumerate(config.items(), 1):
        status = f"{STICKERS['ok']}" if settings.get('active', True) else f"{STICKERS['error']}"
        delay = settings.get('delay_minutes', 60)
        text += f"{idx}. {status} {chat_id} ({delay} {STICKERS['minutes']})\n"
    
    keyboard = [[InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='back')]]
    
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def toggle_broadcasts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    user_id = update.effective_user.id
    config = load_config(user_id)
    
    if not config:
        await query.edit_message_text(f"{STICKERS['info']} Нет рассылок")
        return
    
    chat_ids = list(config.keys())
    context.user_data['chat_ids'] = chat_ids
    
    keyboard = []
    for idx, chat_id in enumerate(chat_ids):
        status = f"{STICKERS['ok']}" if config[chat_id].get('active', True) else f"{STICKERS['error']}"
        keyboard.append([InlineKeyboardButton(f"{status} {chat_id}", callback_data=f"toggle_{idx}")])
    
    keyboard.append([InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='back')])
    
    await query.edit_message_text(f"{STICKERS['toggle']} Выберите рассылку:", reply_markup=InlineKeyboardMarkup(keyboard))

async def toggle_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    idx = int(query.data.replace('toggle_', ''))
    chat_ids = context.user_data.get('chat_ids', [])
    
    if idx >= len(chat_ids):
        return
    
    chat_id = chat_ids[idx]
    user_id = update.effective_user.id
    config = load_config(user_id)
    
    if chat_id in config:
        config[chat_id]['active'] = not config[chat_id].get('active', True)
        save_config(user_id, config)
        
        status = f"{STICKERS['ok']} ВКЛЮЧЕНА" if config[chat_id]['active'] else f"{STICKERS['error']} ВЫКЛЮЧЕНА"
        await safe_callback_answer(query, f"Рассылка {status}", show_alert=True)
        
        keyboard = []
        for i, cid in enumerate(chat_ids):
            s = f"{STICKERS['ok']}" if config[cid].get('active', True) else f"{STICKERS['error']}"
            keyboard.append([InlineKeyboardButton(f"{s} {cid}", callback_data=f"toggle_{i}")])
        
        keyboard.append([InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='back')])
        
        await query.edit_message_text(f"{STICKERS['toggle']} Выберите рассылку:", reply_markup=InlineKeyboardMarkup(keyboard))

async def edit_broadcasts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    user_id = update.effective_user.id
    config = load_config(user_id)
    
    if not config:
        await query.edit_message_text(f"{STICKERS['info']} Нет рассылок")
        return
    
    chat_ids = list(config.keys())
    context.user_data['chat_ids'] = chat_ids
    
    keyboard = []
    for idx, chat_id in enumerate(chat_ids):
        keyboard.append([InlineKeyboardButton(f"{STICKERS['edit']} {chat_id}", callback_data=f"edit_{idx}")])
    
    keyboard.append([InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='back')])
    
    await query.edit_message_text(f"{STICKERS['edit']} Выберите рассылку:", reply_markup=InlineKeyboardMarkup(keyboard))

async def edit_options(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    idx = int(query.data.replace('edit_', ''))
    chat_ids = context.user_data.get('chat_ids', [])
    
    if idx >= len(chat_ids):
        return
    
    chat_id = chat_ids[idx]
    context.user_data['edit_chat_id'] = chat_id
    context.user_data['state'] = 'edit_message'
    
    user_id = update.effective_user.id
    config = load_config(user_id)
    settings = config.get(chat_id, {})
    
    text = f"{STICKERS['chat']} Чат: {chat_id}\n{STICKERS['info']} Текст: {settings.get('message', '')[:50]}...\n\nВведите новый текст:"
    
    await query.edit_message_text(text)


async def delay_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    user_id = update.effective_user.id
    config = load_config(user_id)
    
    if not config:
        await query.edit_message_text(f"{STICKERS['info']} Нет рассылок")
        return
    
    chat_ids = list(config.keys())
    context.user_data['chat_ids'] = chat_ids
    
    keyboard = []
    for idx, chat_id in enumerate(chat_ids):
        delay = config[chat_id].get('delay_minutes', 60)
        keyboard.append([InlineKeyboardButton(f"{STICKERS['delay']} {chat_id} ({delay}м)", callback_data=f"delay_{idx}")])
    
    keyboard.append([InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='back')])
    
    await query.edit_message_text(f"{STICKERS['delay']} Выберите рассылку:", reply_markup=InlineKeyboardMarkup(keyboard))

async def select_delay_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    idx = int(query.data.replace('delay_', ''))
    chat_ids = context.user_data.get('chat_ids', [])
    
    if idx >= len(chat_ids):
        return
    
    chat_id = chat_ids[idx]
    context.user_data['delay_chat_id'] = chat_id
    context.user_data['state'] = 'delay_waiting_input'
    
    await query.edit_message_text(f"{STICKERS['delay']} Введите задержку (минуты):")

async def delete_broadcasts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    user_id = update.effective_user.id
    config = load_config(user_id)
    
    if not config:
        await query.edit_message_text(f"{STICKERS['info']} Нет рассылок")
        return
    
    chat_ids = list(config.keys())
    context.user_data['chat_ids'] = chat_ids
    
    keyboard = []
    for idx, chat_id in enumerate(chat_ids):
        keyboard.append([InlineKeyboardButton(f"{STICKERS['delete']} {chat_id}", callback_data=f"del_broadcast_{idx}")])
    
    keyboard.append([InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='back')])
    
    await query.edit_message_text(f"{STICKERS['delete']} Выберите рассылку:", reply_markup=InlineKeyboardMarkup(keyboard))

async def confirm_delete(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    idx = int(query.data.replace('del_broadcast_', ''))
    chat_ids = context.user_data.get('chat_ids', [])
    
    if idx >= len(chat_ids):
        return
    
    chat_id = chat_ids[idx]
    user_id = update.effective_user.id
    config = load_config(user_id)
    
    if chat_id in config:
        del config[chat_id]
        save_config(user_id, config)
        
        await query.edit_message_text(f"{STICKERS['ok']} Рассылка удалена!")
    else:
        await query.edit_message_text(f"{STICKERS['error']} Не найдена")
    
    context.user_data.clear()

async def payment_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    user_id = update.effective_user.id
    
    if is_user_paid(user_id):
        paid_info = load_paid_users().get(str(user_id), {})
        expires = paid_info.get('expires_at')
        
        expires_text = ""
        if expires:
            try:
                expires_date = datetime.fromisoformat(expires).strftime("%d.%m.%Y")
                expires_text = f"\n📅 Действительно до: {expires_date}"
            except:
                pass
        
        await query.edit_message_text(
            f"{STICKERS['ok']} ВЫ УЖЕ ОПЛАТИЛИ!\n\n"
            f"{STICKERS['payment']} Водяной знак удален из ваших рассылок"
            f"{expires_text}\n\n"
            f"Спасибо {STICKERS['heart']}!",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='back')]])
        )
        
        return
    
    referrer_id = is_user_referred(user_id)
    
    discount = 0
    price = 300
    discount_text = ""
    
    if referrer_id:
        discount = 60
        price = 240
        discount_text = f"\n\n{STICKERS['bonus']} СКИДКА 20% за реферальную ссылку!\n{STICKERS['star']} Цена: 240 звёзд (вместо 300)"
    
    context.user_data['payment_price'] = price
    context.user_data['payment_referrer'] = referrer_id
    
    keyboard = [
        [InlineKeyboardButton(f"{STICKERS['star']} Оплатить {price} звёзд", callback_data='pay_stars')],
        [InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='back')]
    ]
    
    text = (
        f"{STICKERS['payment']} УДАЛИТЬ ВОДЯНОЙ ЗНАК\n\n"
        f"{STICKERS['info']} Водяной знак: 'MassSender - бот для рассылки'\n\n"
        f"{STICKERS['star']} Цена: {price} звёзд\n"
        f"♾️ Доступ: НАВСЕГДА\n"
        f"{discount_text}\n\n"
        f"Нажмите ниже для оплаты:"
    )
    
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def pay_stars(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    user_id = update.effective_user.id
    price = context.user_data.get('payment_price', 300)
    
    title = "Удаление водяного знака MassSender"
    description = "Получи доступ без водяного знака навсегда"
    payload = f"payment_{user_id}_{int(datetime.now().timestamp())}"
    provider_token = ""
    currency = "XTR"
    prices = [LabeledPrice(label="Удаление водяного знака", amount=price)]
    
    try:
        await context.bot.send_invoice(
            chat_id=user_id,
            title=title,
            description=description,
            payload=payload,
            provider_token=provider_token,
            currency=currency,
            prices=prices,
            is_flexible=False,
        )
        
        print(f"[{user_id}] ✅ Инвойс отправлен (цена: {price} звёзд)")
    
    except Exception as e:
        print(f"[{user_id}] ❌ Ошибка инвойса: {e}")
        await query.edit_message_text(f"{STICKERS['error']} Ошибка: {e}")

async def pre_checkout_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.pre_checkout_query
    await query.answer(ok=True)
    print(f"✅ Pre-checkout passed for {query.from_user.id}")

async def successful_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    payment = update.message.successful_payment
    price = context.user_data.get('payment_price', 300)
    referrer_id = context.user_data.get('payment_referrer')
    
    print(f"[{user_id}] ✅✅✅ УСПЕШНАЯ ОПЛАТА!")
    print(f" Сумма: {payment.total_amount} звёзд")
    print(f" ID платежа: {payment.telegram_payment_charge_id}")
    
    add_user_to_paid(user_id, amount=payment.total_amount)
    
    if referrer_id:
        add_referrer_bonus(referrer_id, days=7)
        print(f"[{referrer_id}] ⭐ БОНУС: получил 7 дней за реферала {user_id}")
    
    keyboard = [[InlineKeyboardButton(f"{STICKERS['back']} В меню", callback_data='back')]]
    
    discount_text = ""
    if price == 240:
        discount_text = f"\n{STICKERS['bonus']} Скидка 20% за реферальную ссылку"
    
    text = (
        f"{STICKERS['ok']} СПАСИБО ЗА ОПЛАТУ! {STICKERS['success']}\n\n"
        f"{STICKERS['star']} Сумма: {payment.total_amount} звёзд{discount_text}\n"
        f"♾️ Доступ: НАВСЕГДА\n\n"
        f"{STICKERS['payment']} Водяной знак удален!\n\n"
        f"Теперь в ваших рассылках не будет 'MassSender' {STICKERS['ok']}"
    )
    
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def manage_access_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    user_id = update.effective_user.id
    
    if user_id != ADMIN_ID:
        await safe_callback_answer(query, f"{STICKERS['error']} Только админ", show_alert=True)
        return
    
    keyboard = [
        [InlineKeyboardButton(f"{STICKERS['add']} Добавить пользователя", callback_data='add_access')],
        [InlineKeyboardButton(f"{STICKERS['list']} Список пользователей", callback_data='list_access')],
        [InlineKeyboardButton(f"{STICKERS['delete']} Удалить пользователя", callback_data='delete_access')],
        [InlineKeyboardButton(f"{STICKERS['block']} Блокировка", callback_data='block_access')],
        [InlineKeyboardButton(f"{STICKERS['payment']} Управление оплатой", callback_data='manage_payment')],
        [InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='back')]
    ]
    
    await query.edit_message_text(f"{STICKERS['manage']} УПРАВЛЕНИЕ:", reply_markup=InlineKeyboardMarkup(keyboard))

async def list_access_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    users = load_registered_users()
    blocked = load_blocked_users()
    paid = load_paid_users()
    
    if not users:
        await query.edit_message_text(f"{STICKERS['info']} Нет пользователей")
        return
    
    text = f"{STICKERS['manage']} ПОЛЬЗОВАТЕЛИ:\n\n"
    
    for uid, data in users.items():
        security = f"{STICKERS['security']}" if data.get('has_2fa', False) else f"{STICKERS['no_security']}"
        is_blocked_user = f"{STICKERS['block']}" if uid in blocked else f"{STICKERS['ok']}"
        is_paid_user = f"{STICKERS['paid']}" if uid in paid else f"{STICKERS['free']}"
        text += f"{is_blocked_user} {is_paid_user} ID: {uid} {security}\n"
    
    text += f"\n{STICKERS['ok']} Активный | {STICKERS['block']} Заблокирован\n{STICKERS['paid']} Оплатил | {STICKERS['free']} Не оплатил"
    
    keyboard = [[InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='manage_access')]]
    
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def add_access_user_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    context.user_data['state'] = 'admin_adding_user'
    
    await query.edit_message_text(f"{STICKERS['user']} Введите ID пользователя:")

async def delete_access_user_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    users = load_registered_users()
    
    if not users:
        await query.edit_message_text(f"{STICKERS['info']} Нет пользователей")
        return
    
    user_ids = list(users.keys())
    context.user_data['user_ids'] = user_ids
    
    keyboard = []
    for idx, uid in enumerate(user_ids):
        keyboard.append([InlineKeyboardButton(f"{STICKERS['delete']} {uid}", callback_data=f"del_access_{idx}")])
    
    keyboard.append([InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='manage_access')])
    
    await query.edit_message_text(f"{STICKERS['delete']} Выберите:", reply_markup=InlineKeyboardMarkup(keyboard))

async def confirm_delete_access(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    idx = int(query.data.replace('del_access_', ''))
    user_ids = context.user_data.get('user_ids', [])
    
    if idx >= len(user_ids):
        return
    
    uid = user_ids[idx]
    users = load_registered_users()
    
    if uid in users:
        del users[uid]
        save_registered_users(users)
        
        await query.edit_message_text(f"{STICKERS['ok']} Удален!")
    else:
        await query.edit_message_text(f"{STICKERS['error']} Не найден")
    
    context.user_data.clear()

async def block_access_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    users = load_registered_users()
    blocked = load_blocked_users()
    
    if not users:
        await query.edit_message_text(f"{STICKERS['info']} Нет пользователей")
        return
    
    user_ids = list(users.keys())
    context.user_data['user_ids'] = user_ids
    
    keyboard = []
    for idx, uid in enumerate(user_ids):
        status = f"{STICKERS['block']}" if uid in blocked else f"{STICKERS['ok']}"
        keyboard.append([InlineKeyboardButton(f"{status} {uid}", callback_data=f"block_toggle_{idx}")])
    
    keyboard.append([InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='manage_access')])
    
    await query.edit_message_text(f"{STICKERS['block']} Блокировка пользователей:", reply_markup=InlineKeyboardMarkup(keyboard))

async def toggle_block_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    idx = int(query.data.replace('block_toggle_', ''))
    user_ids = context.user_data.get('user_ids', [])
    
    if idx >= len(user_ids):
        return
    
    uid = user_ids[idx]
    
    if is_user_blocked(uid):
        unblock_user(uid)
        status_text = f"{STICKERS['ok']} РАЗБЛОКИРОВАН"
        await safe_callback_answer(query, f"Блокировка {status_text}", show_alert=True)
    else:
        context.user_data['block_uid'] = uid
        context.user_data['state'] = 'admin_entering_block_reason'
        
        await query.edit_message_text(f"{STICKERS['info']} Введите причину блокировки:")
        return
    
    keyboard = []
    for i, u_id in enumerate(user_ids):
        stat = f"{STICKERS['block']}" if is_user_blocked(u_id) else f"{STICKERS['ok']}"
        keyboard.append([InlineKeyboardButton(f"{stat} {u_id}", callback_data=f"block_toggle_{i}")])
    
    keyboard.append([InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='manage_access')])
    
    await query.edit_message_text(f"{STICKERS['block']} Блокировка пользователей:", reply_markup=InlineKeyboardMarkup(keyboard))

async def manage_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    user_id = update.effective_user.id
    
    if user_id != ADMIN_ID:
        await safe_callback_answer(query, f"{STICKERS['error']} Только админ", show_alert=True)
        return
    
    keyboard = [
        [InlineKeyboardButton(f"{STICKERS['add']} Добавить оплату", callback_data='add_payment')],
        [InlineKeyboardButton(f"{STICKERS['list']} Список оплативших", callback_data='list_payment')],
        [InlineKeyboardButton(f"{STICKERS['delete']} Удалить оплату", callback_data='remove_payment')],
        [InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='manage_access')]
    ]
    
    text = f"{STICKERS['payment']} УПРАВЛЕНИЕ ОПЛАТОЙ\n\nВыберите:"
    
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def add_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    users = load_registered_users()
    paid = load_paid_users()
    
    if not users:
        await query.edit_message_text(f"{STICKERS['info']} Нет пользователей")
        return
    
    unpaid_user_ids = [uid for uid in users.keys() if uid not in paid]
    
    if not unpaid_user_ids:
        await query.edit_message_text(
            f"{STICKERS['ok']} ВСЕ ОПЛАТИЛИ!",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='manage_payment')]])
        )
        return
    
    context.user_data['unpaid_user_ids'] = unpaid_user_ids
    
    keyboard = []
    for idx, uid in enumerate(unpaid_user_ids):
        keyboard.append([InlineKeyboardButton(f"{STICKERS['add']} {uid}", callback_data=f"add_pay_{idx}")])
    
    keyboard.append([InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='manage_payment')])
    
    await query.edit_message_text(f"{STICKERS['payment']} Выберите пользователя:", reply_markup=InlineKeyboardMarkup(keyboard))

async def confirm_add_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    idx = int(query.data.replace('add_pay_', ''))
    unpaid_user_ids = context.user_data.get('unpaid_user_ids', [])
    
    if idx >= len(unpaid_user_ids):
        return
    
    uid = unpaid_user_ids[idx]
    
    add_user_to_paid(uid)
    
    await safe_callback_answer(query, f"{STICKERS['ok']} Добавлено для {uid}", show_alert=True)
    
    unpaid_user_ids.remove(uid)
    context.user_data['unpaid_user_ids'] = unpaid_user_ids
    
    if not unpaid_user_ids:
        await query.edit_message_text(
            f"{STICKERS['ok']} ВСЕ ОБРАБОТАНЫ!",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='manage_payment')]])
        )
        return
    
    keyboard = []
    for i, u_id in enumerate(unpaid_user_ids):
        keyboard.append([InlineKeyboardButton(f"{STICKERS['add']} {u_id}", callback_data=f"add_pay_{i}")])
    
    keyboard.append([InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='manage_payment')])
    
    await query.edit_message_text(f"{STICKERS['payment']} Выберите пользователя:", reply_markup=InlineKeyboardMarkup(keyboard))

async def list_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    paid = load_paid_users()
    
    if not paid:
        await query.edit_message_text(
            f"{STICKERS['info']} Нет оплативших",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='manage_payment')]])
        )
        return
    
    text = f"{STICKERS['payment']} ОПЛАТИВШИХ:\n\n"
    
    for uid, data in paid.items():
        paid_at = data.get('paid_at', '?')
        amount = data.get('amount', '?')
        expires = data.get('expires_at')
        
        expires_text = ""
        if expires:
            try:
                expires_date = datetime.fromisoformat(expires).strftime("%d.%m.%Y")
                expires_text = f" (до {expires_date})"
            except:
                pass
        
        text += f"{STICKERS['user']} ID: {uid}\n{STICKERS['star']} Звёзд: {amount}\n📅 Дата: {paid_at}{expires_text}\n\n"
    
    keyboard = [[InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='manage_payment')]]
    
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

async def remove_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    paid = load_paid_users()
    
    if not paid:
        await query.edit_message_text(
            f"{STICKERS['info']} Нет оплативших",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='manage_payment')]])
        )
        return
    
    paid_user_ids = list(paid.keys())
    context.user_data['paid_user_ids'] = paid_user_ids
    
    keyboard = []
    for idx, uid in enumerate(paid_user_ids):
        keyboard.append([InlineKeyboardButton(f"{STICKERS['delete']} {uid}", callback_data=f"remove_pay_{idx}")])
    
    keyboard.append([InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='manage_payment')])
    
    await query.edit_message_text(f"{STICKERS['delete']} Выберите пользователя:", reply_markup=InlineKeyboardMarkup(keyboard))

async def confirm_remove_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await safe_callback_answer(query)
    
    idx = int(query.data.replace('remove_pay_', ''))
    paid_user_ids = context.user_data.get('paid_user_ids', [])
    
    if idx >= len(paid_user_ids):
        return
    
    uid = paid_user_ids[idx]
    
    remove_user_from_paid(uid)
    
    await safe_callback_answer(query, f"{STICKERS['error']} Удалено для {uid}", show_alert=True)
    
    paid_user_ids.remove(uid)
    context.user_data['paid_user_ids'] = paid_user_ids
    
    if not paid_user_ids:
        await query.edit_message_text(
            f"{STICKERS['ok']} ВСЕ ОБРАБОТАНЫ!",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='manage_payment')]])
        )
        return
    
    keyboard = []
    for i, u_id in enumerate(paid_user_ids):
        keyboard.append([InlineKeyboardButton(f"{STICKERS['delete']} {u_id}", callback_data=f"remove_pay_{i}")])
    
    keyboard.append([InlineKeyboardButton(f"{STICKERS['back']} Назад", callback_data='manage_payment')])
    
    await query.edit_message_text(f"{STICKERS['delete']} Выберите пользователя:", reply_markup=InlineKeyboardMarkup(keyboard))

async def handle_photo_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Защита: Проверяем наличие пользователя"""
    if update.effective_user is None or update.effective_chat is None:
        return
    
    if update.effective_chat.type != 'private':
        return
    
    state = context.user_data.get('state', '')
    user_id = update.effective_user.id
    
    if state != 'add_waiting_photo':
        return
    
    try:
        photo = update.message.photo[-1]
        file = await context.bot.get_file(photo.file_id)
        
        os.makedirs('photos', exist_ok=True)
        photo_path = f"photos/{photo.file_id}.jpg"
        
        await file.download_to_drive(photo_path)
        
        context.user_data['photo_path'] = photo_path
        
        await save_add_broadcast(update, context, user_id)
    
    except Exception as e:
        print(f"Ошибка фото: {e}")

async def handle_all_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик текстового ввода"""
    if update.effective_user is None or update.effective_chat is None:
        return
    
    if update.effective_chat.type != 'private':
        return
    
    if update.message is None:
        return
    
    user_id = update.effective_user.id
    state = context.user_data.get('state', '')
    text = update.message.text.strip() if update.message.text else ""
    
    print(f"[{user_id}] Текст: state={state}, text={text[:50]}")
    
    try:
        if state == 'add_waiting_chat_id':
            if not text:
                await update.message.reply_text(f"{STICKERS['error']} ID не может быть пустым!")
                return
            
            context.user_data['chat_id'] = text
            context.user_data['state'] = 'add_waiting_message'
            
            await update.message.reply_text(f"{STICKERS['chat']} Введите текст сообщения:")
        
        elif state == 'add_waiting_message':
            if not text:
                await update.message.reply_text(f"{STICKERS['error']} Сообщение не может быть пустым!")
                return
            
            context.user_data['message'] = text
            context.user_data['state'] = 'add_waiting_photo_choice'
            
            keyboard = [
                [InlineKeyboardButton(f"{STICKERS['photo']} Добавить фото", callback_data='add_photo_yes')],
                [InlineKeyboardButton(f"{STICKERS['send']} Без фото", callback_data='add_photo_no')]
            ]
            
            await update.message.reply_text(f"{STICKERS['photo']} Добавить фото?", reply_markup=InlineKeyboardMarkup(keyboard))
        
        elif state == 'edit_message':
            if not text:
                await update.message.reply_text(f"{STICKERS['error']} Не может быть пустым!")
                return
            
            chat_id = context.user_data.get('edit_chat_id')
            config = load_config(user_id)
            
            if chat_id in config:
                config[chat_id]['message'] = text
                save_config(user_id, config)
                
                keyboard = [[InlineKeyboardButton(f"{STICKERS['back']} В меню", callback_data='back')]]
                
                await update.message.reply_text(f"{STICKERS['ok']} Текст обновлён!", reply_markup=InlineKeyboardMarkup(keyboard))
                context.user_data.clear()
        
        elif state == 'delay_waiting_input':
            try:
                delay = int(text)
                chat_id = context.user_data.get('delay_chat_id')
                config = load_config(user_id)
                
                if chat_id and chat_id in config:
                    config[chat_id]['delay_minutes'] = delay
                    save_config(user_id, config)
                    
                    keyboard = [[InlineKeyboardButton(f"{STICKERS['back']} В меню", callback_data='back')]]
                    
                    await update.message.reply_text(
                        f"{STICKERS['ok']} Задержка изменена на {delay} {STICKERS['minutes']}!",
                        reply_markup=InlineKeyboardMarkup(keyboard)
                    )
                    
                    context.user_data.clear()
                else:
                    await update.message.reply_text(f"{STICKERS['error']} Конфиг не найден")
            
            except ValueError:
                await update.message.reply_text(f"{STICKERS['error']} Введите число!")
        
        elif state == 'admin_adding_user':
            try:
                uid = int(text)
                users = load_registered_users()
                
                if str(uid) in users:
                    await update.message.reply_text(f"{STICKERS['warning']} Пользователь уже добавлен")
                    return
                
                users[str(uid)] = {
                    'phone': 'Manual',
                    'api_id': TELETHON_API_ID,
                    'api_hash': TELETHON_API_HASH,
                    'has_2fa': False,
                    'registered_at': str(datetime.now())
                }
                
                save_registered_users(users)
                
                keyboard = [[InlineKeyboardButton(f"{STICKERS['back']} В меню", callback_data='manage_access')]]
                
                await update.message.reply_text(f"{STICKERS['ok']} Пользователь {uid} добавлен!", reply_markup=InlineKeyboardMarkup(keyboard))
                context.user_data.clear()
            
            except ValueError:
                await update.message.reply_text(f"{STICKERS['error']} ID должен быть числом!")
        
        elif state == 'admin_adding_payment':
            try:
                uid = int(text)
                
                add_user_to_paid(uid, amount=300)
                
                keyboard = [[InlineKeyboardButton(f"{STICKERS['back']} В меню", callback_data='manage_payment')]]
                
                await update.message.reply_text(
                    f"{STICKERS['ok']} Оплата добавлена для {uid}!",
                    reply_markup=InlineKeyboardMarkup(keyboard)
                )
                context.user_data.clear()
            
            except ValueError:
                await update.message.reply_text(f"{STICKERS['error']} ID должен быть числом!")
        
        elif state == 'admin_entering_block_reason':
            uid = context.user_data.get('block_uid')
            
            if not uid:
                await update.message.reply_text(f"{STICKERS['error']} UID не найден")
                return
            
            reason = text if text else "без причины"
            
            block_user(uid, reason)
            
            keyboard = [[InlineKeyboardButton(f"{STICKERS['back']} В меню", callback_data='manage_access')]]
            
            await update.message.reply_text(
                f"{STICKERS['block']} Пользователь {uid} ЗАБЛОКИРОВАН\n"
                f"{STICKERS['info']} Причина: {reason}",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
            
            context.user_data.clear()
    
    except Exception as e:
        print(f"[{user_id}] Ошибка обработки: {e}")

def main():
    app = Application.builder().token(BOT_TOKEN).build()
    
    find_and_load_sessions()

    app.add_handler(CommandHandler('start', start_with_referral))
    app.add_handler(CallbackQueryHandler(back_to_menu, pattern='^back$'))
    app.add_handler(CallbackQueryHandler(check_subscription_callback, pattern='^check_sub$'))

    app.add_handler(CallbackQueryHandler(add_broadcast, pattern='^add$'))
    app.add_handler(CallbackQueryHandler(handle_add_broadcast_callback, pattern='^add_photo_'))

    app.add_handler(CallbackQueryHandler(list_broadcasts, pattern='^list$'))

    app.add_handler(CallbackQueryHandler(toggle_broadcasts, pattern='^toggle$'))
    app.add_handler(CallbackQueryHandler(toggle_status, pattern='^toggle_\\d'))

    app.add_handler(CallbackQueryHandler(edit_broadcasts, pattern='^edit$'))
    app.add_handler(CallbackQueryHandler(edit_options, pattern='^edit_'))

    app.add_handler(CallbackQueryHandler(delay_menu, pattern='^delay$'))
    app.add_handler(CallbackQueryHandler(select_delay_chat, pattern='^delay_'))

    app.add_handler(CallbackQueryHandler(delete_broadcasts, pattern='^delete$'))
    app.add_handler(CallbackQueryHandler(confirm_delete, pattern='^del_broadcast_'))

    app.add_handler(CallbackQueryHandler(referral_menu, pattern='^referral$'))
    app.add_handler(CallbackQueryHandler(copy_ref_link, pattern='^copy_ref$'))

    app.add_handler(CallbackQueryHandler(payment_menu, pattern='^payment$'))
    app.add_handler(CallbackQueryHandler(pay_stars, pattern='^pay_stars$'))
    app.add_handler(PreCheckoutQueryHandler(pre_checkout_query))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, successful_payment))

    app.add_handler(CallbackQueryHandler(manage_access_menu, pattern='^manage_access$'))
    app.add_handler(CallbackQueryHandler(list_access_users, pattern='^list_access$'))
    app.add_handler(CallbackQueryHandler(add_access_user_request, pattern='^add_access$'))
    app.add_handler(CallbackQueryHandler(delete_access_user_request, pattern='^delete_access$'))
    app.add_handler(CallbackQueryHandler(confirm_delete_access, pattern='^del_access_'))

    app.add_handler(CallbackQueryHandler(block_access_menu, pattern='^block_access$'))
    app.add_handler(CallbackQueryHandler(toggle_block_user, pattern='^block_toggle_'))

    app.add_handler(CallbackQueryHandler(manage_payment, pattern='^manage_payment$'))
    app.add_handler(CallbackQueryHandler(add_payment, pattern='^add_payment$'))
    app.add_handler(CallbackQueryHandler(confirm_add_payment, pattern='^add_pay_'))
    app.add_handler(CallbackQueryHandler(list_payment, pattern='^list_payment$'))
    app.add_handler(CallbackQueryHandler(remove_payment, pattern='^remove_payment$'))
    app.add_handler(CallbackQueryHandler(confirm_remove_payment, pattern='^remove_pay_'))

    app.add_handler(MessageHandler(filters.PHOTO & filters.ChatType.PRIVATE, handle_photo_input))
    app.add_handler(MessageHandler(filters.TEXT & filters.ChatType.PRIVATE, handle_all_text_input))
    
    print("\n" + "="*70)
    print("✅ БОТ ЗАПУЩЕН!")
    print("="*70)
    
    app.run_polling()

async def start_with_referral(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка реферальных ссылок"""
    user_id = update.effective_user.id

    if not await check_subscription(update, context):
        return

    if is_user_blocked(user_id):
        blocked = load_blocked_users()
        block_info = blocked.get(str(user_id), {})
        reason = block_info.get('reason', 'без причины')
        
        text = (
            f"{STICKERS['block']} ВЫ ЗАБЛОКИРОВАНЫ\n\n"
            f"📅 Дата: {block_info.get('blocked_at', '?')}\n"
            f"{STICKERS['info']} Причина: {reason}\n\n"
            f"{STICKERS['error']} Доступ запрещён"
        )
        
        await update.message.reply_text(text)
        return

    args = context.args
    if args and len(args) > 0:
        ref_code = args[0]
        referrer_id = get_referrer_id_from_code(ref_code)
        
        if referrer_id and referrer_id != user_id:
            already_referred = is_user_referred(user_id)
            if not already_referred:
                add_referral(referrer_id, user_id)
                print(f"[{user_id}] ✅ Добавлен в рефералы {referrer_id}")
    
    await start(update, context)

if __name__ == '__main__':
    main()
