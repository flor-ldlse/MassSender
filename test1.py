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


def validate_phone(phone: str) -> bool:
    """Проверка формата телефона: должен начинаться с + и содержать только цифры после"""
    return bool(re.match(r"^\+\d{10,15}$", phone))


async def login(api_id: int, api_hash: str, phone: str, session_name: str):
    # Проверка формата телефона
    if not validate_phone(phone):
        print("⚠️ Неверный формат номера! Используй международный формат, например +79991234567")
        return

    # Проверка API ID / HASH
    if not isinstance(api_id, int) or not api_hash or len(api_hash) < 10:
        print("⚠️ Проверь api_id и api_hash — возможно, они неправильные.")
        return

    session_file = f"{session_name}.session"
    if os.path.exists(session_file):
        print(f"ℹ️ Найден файл сессии '{session_file}'.")
        print("Если вход не удаётся — попробуй удалить старую сессию и повторить.")
    else:
        print("🔹 Новая сессия будет создана.")

    client = TelegramClient(session_name, api_id, api_hash)
    await client.connect()

    try:
        if not await client.is_user_authorized():
            print("📨 Отправляется код подтверждения на номер:", phone)
            await client.send_code_request(phone)

            while True:
                code = input("Введите код из Telegram (или Enter, чтобы запросить новый): ").strip()
                if not code:
                    print("⏳ Запрашивается новый код...")
                    await client.send_code_request(phone)
                    continue

                try:
                    await client.sign_in(phone=phone, code=code)
                    break
                except PhoneCodeExpiredError:
                    print("⚠️ Код истёк. Запрашиваем новый...")
                    await client.send_code_request(phone)
                except PhoneCodeInvalidError:
                    print("❌ Введён неверный код. Попробуйте снова.")
                except SessionPasswordNeededError:
                    pw = getpass.getpass("Введите пароль двухфакторной аутентификации (2FA): ")
                    await client.sign_in(password=pw)
                    break

        if await client.is_user_authorized():
            print("✅ Вход успешно выполнен!")
            await client.disconnect()
            if os.path.exists(session_file):
                print(f"💾 Сессия сохранена: {session_file}")
            else:
                print("⚠️ Сессия не найдена, но вход выполнен. Проверь папку.")
        else:
            print("❌ Авторизация не подтверждена.")
    except FloodWaitError as e:
        print(f"⏱️ Превышен лимит запросов. Подожди {e.seconds} секунд и повтори попытку.")
    except PhoneNumberBannedError:
        print("🚫 Этот номер заблокирован Telegram.")
    finally:
        if client.is_connected():
            await client.disconnect()


def main():
    print("=== Telethon: Безопасный вход и сохранение .session для личного аккаунта ===")
    try:
        api_id = int(input("Введите api_id (число): ").strip())
    except ValueError:
        print("api_id должен быть числом.")
        return

    api_hash = input("Введите api_hash: ").strip()
    phone = input("Введите номер телефона (в международном формате, например +79990000000): ").strip()
    session_name = input("Имя файла сессии (например mysession): ").strip() or "session"

    # Проверка на конфликт session
    if os.path.exists(f"{session_name}.session"):
        print(f"⚠️ Файл {session_name}.session уже существует.")
        ans = input("Удалить старую сессию перед входом? (y/n): ").strip().lower()
        if ans == "y":
            os.remove(f"{session_name}.session")
            print("🗑 Старая сессия удалена.")

    asyncio.get_event_loop().run_until_complete(login(api_id, api_hash, phone, session_name))

if __name__ == "__main__":
    main()
