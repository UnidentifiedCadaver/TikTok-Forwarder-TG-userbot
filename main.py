"""
Telegram Userbot для автоматической загрузки и пересылки видео из TikTok.

Бот перехватывает ссылки TikTok в личных сообщениях, отправляет их боту-загрузчику,
а затем пересылает полученное видео обратно отправителю.
"""

import asyncio
import os
import re
from typing import Dict, Optional
from dotenv import load_dotenv
from pyrogram import Client, filters, idle
from pyrogram.types import Message

# Загружаем переменные окружения из .env файла
load_dotenv()

# Конфигурация из переменных окружения
API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "")
DOWNLOADER_BOT_USERNAME = os.getenv("DOWNLOADER_BOT_USERNAME", "")

# Словарь для отслеживания связи между запросами и отправителями
# Ключ: message_id сообщения, отправленного боту-загрузчику
# Значение: (chat_id отправителя, original_message_id)
pending_requests: Dict[int, tuple] = {}


async def is_tiktok_link(text: str) -> bool:
    """Проверяет, содержит ли текст ссылку на TikTok."""
    if not text:
        return False
    # Паттерн для поиска ссылок TikTok
    pattern = r'(?:https?://)?(?:www\.)?(?:vm\.|vt\.)?tiktok\.com/[^\s]+'
    return bool(re.search(pattern, text, re.IGNORECASE))


async def extract_tiktok_link(text: str) -> Optional[str]:
    """Извлекает ссылку TikTok из текста."""
    if not text:
        return None
    pattern = r'(?:https?://)?(?:www\.)?(?:vm\.|vt\.)?tiktok\.com/[^\s]+'
    match = re.search(pattern, text, re.IGNORECASE)
    return match.group(0) if match else None


# Создаем клиент Pyrogram
app = Client(
    "tiktok_forwarder",
    api_id=API_ID,
    api_hash=API_HASH,
    workdir="."  # Сессия будет сохранена в текущей директории
)


@app.on_message(filters.private & filters.incoming & filters.text)
async def handle_private_message(client: Client, message: Message):
    """
    Обработчик входящих текстовых сообщений в личных чатах.
    
    Если сообщение содержит ссылку TikTok, пересылает её боту-загрузчику.
    """
    # Проверяем, что сообщение не от самого бота-загрузчика
    if message.from_user and message.from_user.username == DOWNLOADER_BOT_USERNAME:
        return
    
    # Проверяем наличие ссылки TikTok
    if not await is_tiktok_link(message.text):
        return
    
    # Извлекаем ссылку
    tiktok_link = await extract_tiktok_link(message.text)
    if not tiktok_link:
        return
    
    print(f"Получена ссылка TikTok от {message.from_user.id}: {tiktok_link}")
    
    try:
        # Отправляем ссылку боту-загрузчику
        sent_message = await client.send_message(
            DOWNLOADER_BOT_USERNAME,
            tiktok_link
        )
        
        # Сохраняем информацию о запросе
        # Ключ: message_id сообщения, отправленного боту-загрузчику
        # Значение: (chat_id отправителя, original_message_id)
        pending_requests[sent_message.id] = (
            message.chat.id,
            message.id
        )
        
        print(f"Ссылка отправлена боту-загрузчику. Сохранен запрос: {sent_message.id} -> {message.chat.id}")
        
    except Exception as e:
        print(f"Ошибка при отправке ссылки боту-загрузчику: {e}")


@app.on_message(filters.private & filters.incoming)
async def handle_downloader_response(client: Client, message: Message):
    """
    Обработчик ответов от бота-загрузчика.
    
    Когда бот-загрузчик отвечает видео, копирует его обратно отправителю
    и удаляет сообщение от бота-загрузчика.
    """
    # Проверяем, что сообщение от бота-загрузчика
    if not message.from_user or message.from_user.username != DOWNLOADER_BOT_USERNAME:
        return
    
    print(f"Получено сообщение от бота-загрузчика. ID: {message.id}, Reply to: {message.reply_to_message.id if message.reply_to_message else None}")
    
    # Определяем ID сообщения, на которое отвечает бот-загрузчик
    reply_to_id = None
    if message.reply_to_message:
        reply_to_id = message.reply_to_message.id
        print(f"Бот-загрузчик ответил на сообщение {reply_to_id}")
    else:
        # Если бот-загрузчик не отвечает на сообщение, ищем последний запрос в этом чате
        # Берем последний (самый свежий) запрос
        if pending_requests:
            # Находим последний запрос (самый большой message_id)
            reply_to_id = max(pending_requests.keys())
            print(f"Бот-загрузчик не ответил на сообщение. Используем последний запрос: {reply_to_id}")
        else:
            print("Нет активных запросов для обработки")
            return
    
    # Проверяем, есть ли этот запрос в нашем словаре
    if reply_to_id not in pending_requests:
        print(f"Запрос {reply_to_id} не найден в pending_requests. Доступные: {list(pending_requests.keys())}")
        return
    
    # Получаем информацию об отправителе
    target_chat_id, original_message_id = pending_requests[reply_to_id]
    
    print(f"Получен ответ от бота-загрузчика. Отправка видео пользователю {target_chat_id}")
    # Детальное логирование всех типов медиа
    print(f"Детальная информация о сообщении:")
    print(f"  - video: {bool(message.video)}")
    print(f"  - document: {bool(message.document)}")
    print(f"  - animation: {bool(message.animation)}")
    print(f"  - photo: {bool(message.photo)}")
    print(f"  - video_note: {bool(message.video_note)}")
    print(f"  - sticker: {bool(message.sticker)}")
    print(f"  - text: {bool(message.text)}")
    print(f"  - media_group_id: {message.media_group_id if hasattr(message, 'media_group_id') else None}")
    print(f"  - message.media: {message.media if hasattr(message, 'media') else None}")
    
    try:
        # Просто пересылаем сообщение от бота-загрузчика отправителю
        # forward_message работает для всех типов сообщений
        print(f"Пересылка сообщения пользователю {target_chat_id}...")
        
        try:
            # Пересылаем сообщение отправителю
            forwarded = await client.forward_messages(
                chat_id=target_chat_id,
                from_chat_id=message.chat.id,
                message_ids=message.id
            )
            print(f"Сообщение успешно переслано пользователю {target_chat_id}")
            
            # Удаляем сообщение от бота-загрузчика
            try:
                await message.delete()
                print(f"Сообщение от бота-загрузчика удалено")
            except Exception as delete_error:
                print(f"Не удалось удалить сообщение от бота-загрузчика: {delete_error}")
            
            # Удаляем запрос из словаря после успешной пересылки
            if reply_to_id in pending_requests:
                del pending_requests[reply_to_id]
                print(f"Запрос {reply_to_id} удален из pending_requests")
                
        except Exception as forward_error:
            print(f"Ошибка при пересылке сообщения: {forward_error}")
            import traceback
            traceback.print_exc()
            # Если пересылка не удалась, пробуем отправить текстом
            try:
                await client.send_message(
                    chat_id=target_chat_id,
                    text=f"Не удалось переслать сообщение от бота-загрузчика. Ошибка: {forward_error}"
                )
            except:
                pass
            return
        
    except Exception as e:
        print(f"Ошибка при обработке ответа от бота-загрузчика: {e}")
        import traceback
        traceback.print_exc()


async def main():
    """Основная функция запуска бота."""
    print("Запуск TikTok Forwarder Userbot...")
    print(f"API ID: {API_ID}")
    print(f"Downloader Bot: @{DOWNLOADER_BOT_USERNAME}")
    
    # Проверяем наличие необходимых переменных
    if not API_ID or not API_HASH or not DOWNLOADER_BOT_USERNAME:
        print("ОШИБКА: Необходимо указать API_ID, API_HASH и DOWNLOADER_BOT_USERNAME в .env файле!")
        return
    
    # Запускаем клиент
    await app.start()
    print("Бот успешно запущен!")
    print("Ожидание сообщений...")
    
    # Держим бота запущенным
    await idle()


if __name__ == "__main__":
    try:
        # Запускаем бота
        app.run(main())
    except KeyboardInterrupt:
        print("\nОстановка бота...")
    except Exception as e:
        print(f"Критическая ошибка: {e}")

