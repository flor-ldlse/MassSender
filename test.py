# pip install telethon

import os
import re
import asyncio
import getpass
from telethon import TelegramClient
from telethon.errors import (
    SessionPasswordNeededError,
    PhoneCodeExpiredError,
    PhoneCodeInvalidError,
    FloodWaitError,
)
from telethon.errors.rpcerrorlist import PhoneNumberBannedError
import time

def validate_phone(phone: str) -> bool:
    """Проверка формата: +7 для России, +375 для Беларуси и т.д."""
    if not re.match(r"^\+\d{11,15}$", phone):
        return False
    
    # Дополнительная проверка для РФ
    if phone.startswith('+7'):
        if not re.match(r"^\+7\d{10}$", phone):
            print("⚠️ Российский номер должен быть в формате +79991234567 (11 цифр)")
            return False
    
    return True

async def login(api_id: int, api_hash: str, phone: str, session_name: str):
    """Логин с обработкой ошибок для РУ номеров"""
    
    # Проверка формата телефона
    if not validate_phone(phone):
        print("⚠️ Неверный формат номера!")
        print("Для России: +79991234567")
        print("Для других стран: +380XXXXXXXXX и т.д.")
        return

    # Проверка API ID / HASH
    if not isinstance(api_id, int) or api_id <= 0:
        print("❌ api_id должен быть положительным числом")
        return
    
    if not api_hash or len(api_hash) < 10:
        print("❌ api_hash неправильный")
        return

    session_file = f"{session_name}.session"
    
    if os.path.exists(session_file):
        print(f"ℹ️ Найдена старая сессия: {session_file}")
        ans = input("Удалить старую? (y/n): ").strip().lower()
        if ans == 'y':
            os.remove(session_file)
            print("🗑️ Удалена")
    
    client = TelegramClient(session_name, api_id, api_hash)
    
    try:
        print("🔗 Подключаюсь к Telegram...")
        await client.connect()
        print("✅ Подключен!")
        
        if not await client.is_user_authorized():
            print(f"\n📨 ОТПРАВЛЯЮ КОД НА: {phone}\n")
            
            try:
                result = await client.send_code_request(phone)
                print(f"✅ КОД ОТПРАВЛЕН!")
                print(f"   Hash: {result.phone_code_hash[:15]}...")
                print(f"   Проверь Telegram!\n")
                
            except FloodWaitError as e:
                print(f"⏱️ ФЛУД! Telegram блокирует запросы")
                print(f"   Подожди {e.seconds} секунд и повтори")
                return
            
            except PhoneNumberBannedError:
                print("🚫 ⚠️ НОМЕР ЗАБЛОКИРОВАН В TELEGRAM!")
                print("   Возможные причины:")
                print("   - Множественные неудачные попытки входа")
                print("   - Нарушение правил Telegram")
                print("   - Многократная смена номера")
                print("\n💡 Решение: используй другой номер")
                return
            
            except Exception as e:
                print(f"❌ ОШИБКА при отправке кода:")
                print(f"   {type(e).__name__}: {e}")
                print("\n🔍 Проверь:")
                print("   1. API ID/Hash - правильные ли?")
                print("   2. Интернет подключен?")
                print("   3. Номер не заблокирован?")
                return
            
            # Ввод кода
            max_attempts = 5
            attempt = 0
            
            while attempt < max_attempts:
                code = input("Введите 5-значный код из Telegram: ").strip()
                
                if not code:
                    print("⏳ Запрашиваю новый код...")
                    try:
                        await client.send_code_request(phone)
                        print("✅ Новый код отправлен")
                    except Exception as e:
                        print(f"❌ {e}")
                    continue
                
                try:
                    print("🔐 Авторизую...")
                    await client.sign_in(phone=phone, code=code)
                    print("✅ ВЫ ВОШЛИ В TELEGRAM!\n")
                    break
                    
                except PhoneCodeExpiredError:
                    print("⚠️ КОД ИСТЁК (5 минут)")
                    print("Запрашиваем новый...")
                    await client.send_code_request(phone)
                    
                except PhoneCodeInvalidError:
                    attempt += 1
                    print(f"❌ Неверный код (попытка {attempt}/{max_attempts})")
                    
                except SessionPasswordNeededError:
                    print("🔑 Требуется 2FA пароль")
                    pw = getpass.getpass("Пароль: ")
                    try:
                        await client.sign_in(password=pw)
                        print("✅ 2FA ПРОЙДЕНА!\n")
                        break
                    except Exception as e:
                        print(f"❌ Ошибка 2FA: {e}")
                        return
                
                except Exception as e:
                    print(f"❌ Неожиданная ошибка: {e}")
                    return
            
            if attempt >= max_attempts:
                print("❌ Превышено максимум попыток ввода кода")
                return
        
        else:
            print("✅ Вы уже авторизованы по сессии!\n")
        
        # Проверка статуса
        if await client.is_user_authorized():
            me = await client.get_me()
            print(f"👤 Аккаунт: {me.first_name}")
            print(f"📞 Номер: {me.phone}")
            print(f"💾 Сессия сохранена: {session_file}")
        
    except FloodWaitError as e:
        print(f"⏱️ ФЛУД! Подожди {e.seconds} сек")
        
    except PhoneNumberBannedError:
        print("🚫 НОМЕР ЗАБЛОКИРОВАН")
        
    except Exception as e:
        print(f"❌ ОШИБКА: {type(e).__name__}")
        print(f"   {e}")
        
    finally:
        if client.is_connected():
            await client.disconnect()
            print("\n✅ Отключены от Telegram")

def main():
    print("=" * 70)
    print("🤖 TELETHON: Вход в Telegram")
    print("=" * 70)
    
    try:
        api_id = int(input("\n📝 Введи API ID (число): ").strip())
    except ValueError:
        print("❌ API ID должен быть числом")
        return

    api_hash = input("📝 Введи API Hash: ").strip()
    phone = input("📝 Введи номер (формат: +79991234567): ").strip()
    session_name = input("📝 Имя файла сессии (или Enter): ").strip() or "session"

    print("\n" + "=" * 70)
    asyncio.run(login(api_id, api_hash, phone, session_name))
    print("=" * 70)

if __name__ == "__main__":
    main()
