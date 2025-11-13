import os
import json
import asyncio
import hashlib
from telethon import TelegramClient
from telethon.sessions import StringSession
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

API_ID = int(os.getenv('API_ID'))
API_HASH = os.getenv('API_HASH')

SCHEDULE_FILE = 'schedule.json'
REGISTERED_USERS_FILE = 'registered_users.json'
PAID_USERS_FILE = 'paid_users.json'
BLOCKED_USERS_FILE = 'blocked_users.json'

user_clients = {}
schedule_lock = asyncio.Lock()

config_hashes = {}
config_check_interval = 5

def get_config_hash(user_id):
    '''Получить хеш конфига для отслеживания изменений'''
    config_file = f'broadcasts_user_{user_id}.json'
    try:
        if os.path.exists(config_file):
            with open(config_file, 'r', encoding='utf-8') as f:
                content = f.read()
                return hashlib.md5(content.encode()).hexdigest()
    except:
        pass
    return None

def config_changed(user_id):
    '''Проверить, изменился ли конфиг пользователя'''
    new_hash = get_config_hash(user_id)
    old_hash = config_hashes.get(user_id)
    
    if new_hash != old_hash:
        config_hashes[user_id] = new_hash
        return True
    
    return False

def load_registered_users():
    '''Загрузить зарегистрированных пользователей'''
    if os.path.exists(REGISTERED_USERS_FILE):
        try:
            with open(REGISTERED_USERS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}
    return {}

def load_paid_users():
    '''Загрузить список оплачивших пользователей'''
    if os.path.exists(PAID_USERS_FILE):
        try:
            with open(PAID_USERS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}
    return {}

def load_blocked_users():
    '''Загрузить список заблокированных пользователей'''
    if os.path.exists(BLOCKED_USERS_FILE):
        try:
            with open(BLOCKED_USERS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}
    return {}

def is_user_paid(user_id):
    '''Проверить, оплатил ли пользователь'''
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

def is_user_blocked(user_id):
    '''Проверить, заблокирован ли пользователь'''
    blocked = load_blocked_users()
    return str(user_id) in blocked

def load_all_user_broadcasts():
    '''Загрузить все рассылки от всех пользователей'''
    all_broadcasts = {}
    for filename in os.listdir('.'):
        if filename.startswith('broadcasts_user_') and filename.endswith('.json'):
            try:
                user_id = filename.replace('broadcasts_user_', '').replace('.json', '')
                with open(filename, 'r', encoding='utf-8') as f:
                    user_config = json.load(f)
                    all_broadcasts[user_id] = user_config
            except Exception as e:
                print(f"[{user_id}] ❌ Ошибка: {e}")
                continue
    return all_broadcasts

def load_schedule():
    '''Загрузить расписание отправок'''
    if os.path.exists(SCHEDULE_FILE):
        try:
            with open(SCHEDULE_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            return {}
    return {}

async def save_schedule_safe(schedule):
    '''Сохранить расписание потокобезопасно'''
    async with schedule_lock:
        try:
            with open(SCHEDULE_FILE, 'w', encoding='utf-8') as f:
                json.dump(schedule, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"❌ Ошибка сохранения: {e}")

def add_watermark(message_text, user_id):
    '''Добавить водяной знак, если пользователь не оплатил'''
    if is_user_paid(user_id):
        print(f"[{user_id}] 💳 Пользователь оплатил - водяной знак НЕ добавляется")
        return message_text
    
    watermark = f"\n\n[MassSender - бот для рассылки](https://t.me/поставь свою ссылку)"
    print(f"[{user_id}] 📌 Добавляю водяной знак в сообщение")
    return message_text + watermark

async def get_user_client(user_id):
    '''Получить или создать Telegram клиент для пользователя'''
    if user_id in user_clients:
        client = user_clients[user_id]
        try:
            if await client.is_user_authorized():
                return client
        except:
            pass
    
    users = load_registered_users()
    user_data = users.get(str(user_id))
    
    if not user_data:
        print(f"[{user_id}] ⚠️ Пользователь не найден в registered_users.json")
        return None
    
    session_file = user_data.get('session_file')
    session_string = user_data.get('session')
    
    if not session_file and not session_string:
        print(f"[{user_id}] ⚠️ Нет session_file или session_string")
        return None
    
    try:
        if session_file and os.path.exists(session_file):
            print(f"[{user_id}] 📁 Используется session_file: {session_file}")
            client = TelegramClient(session_file, API_ID, API_HASH)
        elif session_string:
            print(f"[{user_id}] 🔑 Используется session_string")
            client = TelegramClient(StringSession(session_string), API_ID, API_HASH)
        else:
            print(f"[{user_id}] ❌ Нет ни session_file, ни session_string")
            return None
        
        await client.connect()
        
        if not await client.is_user_authorized():
            print(f"[{user_id}] ❌ Клиент не авторизован!")
            await client.disconnect()
            return None
        
        user_clients[user_id] = client
        print(f"[{user_id}] ✅ Подключен и авторизован")
        return client
    
    except Exception as e:
        print(f"[{user_id}] ❌ Ошибка подключения: {str(e)[:60]}")
        return None

async def send_broadcast(user_id, chat_id, message_text, photo_path=None):
    '''Отправить сообщение от имени пользователя'''
    try:
        client = await get_user_client(user_id)
        if not client:
            print(f"[{user_id}] ❌ Клиент не получен для {chat_id}")
            return False

        message_with_watermark = add_watermark(message_text, user_id)
        
        try:
            chat_int = int(chat_id)
        except:
            chat_int = chat_id
        
        try:
            if photo_path and os.path.exists(photo_path):
                await client.send_file(
                    chat_int,
                    photo_path,
                    caption=message_with_watermark,
                    link_preview=False
                )
                
                print(f"[{user_id}] ✅ Отправлено фото в {chat_id}")
            else:

                await client.send_message(
                    chat_int,
                    message_with_watermark,
                    parse_mode='markdown',
                    link_preview=False
                )
                
                print(f"[{user_id}] ✅ Отправлено сообщение в {chat_id}")
            
            return True
        
        except Exception as send_error:
            print(f"[{user_id}] ⚠️ {chat_id}: {str(send_error)[:50]}")
            return False
    
    except Exception as e:
        print(f"[{user_id}] ❌ {str(e)[:60]}")
        return False

async def disconnect_clients():
    '''Отключить всех клиентов'''
    print("\n🔌 Отключение клиентов...")
    for user_id, client in user_clients.items():
        try:
            await client.disconnect()
            print(f"[{user_id}] ✅ Отключен")
        except:
            pass

async def user_broadcast_loop(user_id, broadcasts):
    '''Loop для одного пользователя - отправляет его рассылки С REAL-TIME обновлениями'''
    print(f"\n[{user_id}] 🚀 Loop запущен с {len(broadcasts)} рассылками")
    print(f"[{user_id}] 📧 Рассылки: {list(broadcasts.keys())}")
    
    is_paid = is_user_paid(user_id)
    status = "✅ ОПЛАЧЕНО (без водяного знака)" if is_paid else "❌ БЕЗ ОПЛАТЫ (с водяным знаком)"
    print(f"[{user_id}] 💳 Статус: {status}")

    if is_user_blocked(user_id):
        blocked = load_blocked_users()
        block_info = blocked.get(str(user_id), {})
        reason = block_info.get('reason', 'без причины')
        print(f"[{user_id}] 🚫 ПОЛЬЗОВАТЕЛЬ ЗАБЛОКИРОВАН!")
        print(f"[{user_id}] 📝 Причина: {reason}")
        print(f"[{user_id}] ❌ Рассылка НЕ начнётся")
        return
    
    schedule = load_schedule()
    last_config_check = 0
    
    while True:
        try:
            current_time = datetime.now()
            current_timestamp = current_time.timestamp()
            sent_count = 0

            if is_user_blocked(user_id):
                print(f"[{user_id}] 🚫 ПОЛЬЗОВАТЕЛЬ БЫЛ ЗАБЛОКИРОВАН СЕЙЧАС!")
                return

            if current_timestamp - last_config_check >= config_check_interval:
                if config_changed(user_id):
                    print(f"[{user_id}] 🔄 КОНФИГ ИЗМЕНЁН! Перезагружаю настройки...")
                    config_file = f'broadcasts_user_{user_id}.json'
                    if os.path.exists(config_file):
                        try:
                            with open(config_file, 'r', encoding='utf-8') as f:
                                broadcasts = json.load(f)
                            print(f"[{user_id}] ✅ Новые рассылки загружены: {list(broadcasts.keys())}")
                        except Exception as e:
                            print(f"[{user_id}] ❌ Ошибка загрузки конфига: {e}")

                new_paid_status = is_user_paid(user_id)
                if new_paid_status != is_paid:
                    is_paid = new_paid_status
                    status = "✅ ОПЛАЧЕНО (без водяного знака)" if is_paid else "❌ БЕЗ ОПЛАТЫ (с водяным знаком)"
                    print(f"[{user_id}] 💳 Статус обновлён: {status}")
                
                last_config_check = current_timestamp

            for chat_id, settings in broadcasts.items():
                try:
                    if not settings.get('active', False):
                        continue
                    
                    message = settings.get('message', '').strip()
                    photo = settings.get('photo_path')
                    delay_minutes = settings.get('delay_minutes', 60)
                    
                    if not message or not chat_id:
                        print(f"[{user_id}] ⚠️ {chat_id}: нет сообщения или ID")
                        continue
                    
                    schedule_key = f"{user_id}_{chat_id}"
                    last_sent_str = schedule.get(schedule_key)
                    
                    should_send = False
                    
                    if not last_sent_str:
                        should_send = True
                        print(f"[{user_id}] ⏰ {chat_id}: первая отправка")
                    else:
                        try:
                            last_sent = datetime.fromisoformat(last_sent_str)
                            next_send_time = last_sent + timedelta(minutes=delay_minutes)
                            
                            if current_time >= next_send_time:
                                should_send = True
                                time_diff = (current_time - last_sent).total_seconds() / 60
                                print(f"[{user_id}] ⏰ {chat_id}: прошло {time_diff:.0f} мин (нужно {delay_minutes})")
                        except:
                            should_send = True
                    
                    if should_send:
                        if await send_broadcast(user_id, chat_id, message, photo):
                            schedule[schedule_key] = current_time.isoformat()
                            await save_schedule_safe(schedule)
                            sent_count += 1
                        
                        await asyncio.sleep(2)
                
                except Exception as e:
                    print(f"[{user_id}] ❌ Ошибка {chat_id}: {str(e)[:50]}")
                    continue
            
            if sent_count > 0:
                print(f"[{user_id}] ✅ Отправлено в этом цикле: {sent_count}")

            await asyncio.sleep(10)
        
        except Exception as e:
            print(f"[{user_id}] ❌ Ошибка loop: {str(e)[:60]}")
            await asyncio.sleep(30)

async def main():
    try:
        print("\n" + "="*70)
        print("🚀 РАССЫЛКА ЗАПУЩЕНА")
        print("="*70)
        
        users = load_registered_users()
        print(f"\n📋 Всего пользователей: {len(users)}")
        
        for uid in users.keys():
            paid_status = "⭐ ОПЛАЧЕНО" if is_user_paid(int(uid)) else "📌 БЕЗ ОПЛАТЫ"
            blocked_status = "🚫 ЗАБЛОКИРОВАН" if is_user_blocked(int(uid)) else "✅ АКТИВЕН"
            print(f" - {uid} {paid_status} {blocked_status}")
        
        all_broadcasts = load_all_user_broadcasts()
        
        if not all_broadcasts:
            print("\n📭 Нет рассылок! Жду...")
            while True:
                await asyncio.sleep(60)
                all_broadcasts = load_all_user_broadcasts()
                if all_broadcasts:
                    print("\n✅ Рассылки найдены! Начинаем работу...")
                    break
        
        print(f"\n📧 Всего рассылок: {len(all_broadcasts)}")
        for user_id, bcasts in all_broadcasts.items():
            print(f" {user_id}: {len(bcasts)} рассылок")

        for user_id in all_broadcasts.keys():
            get_config_hash(user_id)
        
        tasks = []
        for user_id, broadcasts in all_broadcasts.items():
            task = asyncio.create_task(user_broadcast_loop(user_id, broadcasts))
            tasks.append(task)
        
        print(f"\n⚡ Запущено {len(tasks)} асинхронных loop-ов")
        print("="*70 + "\n")
        
        await asyncio.gather(*tasks)
    
    except Exception as e:
        print(f"❌ Критическая ошибка: {e}")
    
    finally:
        print("\n⏹️ Завершение работы...")
        await disconnect_clients()

if __name__ == '__main__':
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n⏹️ Остановлено пользователем")
    except Exception as e:
        print(f"❌ Критическая ошибка: {e}")
