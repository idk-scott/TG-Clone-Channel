import asyncio
import json
import os
import sys
import time
from datetime import datetime

CONTROL_FILE = ".copy_control.json"
STATUS_FILE = ".copy_status.json"
LOGS_FILE = ".copy_logs.txt"
REQUEST_FILE = ".copy_request.json"


def write_status(status: dict):
    with open(STATUS_FILE, "w", encoding="utf-8") as f:
        json.dump(status, f, ensure_ascii=False)


def write_log(message: str):
    timestamp = datetime.now().strftime("%H:%M:%S")
    with open(LOGS_FILE, "a", encoding="utf-8") as f:
        f.write(f"[{timestamp}] {message}\n")


def get_control() -> str:
    if os.path.exists(CONTROL_FILE):
        try:
            with open(CONTROL_FILE, "r") as f:
                data = json.load(f)
                return data.get("action", "run")
        except:
            pass
    return "run"


async def run_copy(params: dict):
    from pyrogram import Client
    from pyrogram.errors import FloodWait, ChannelPrivate, ChatAdminRequired
    from database import Database
    from config import config
    
    api_id = params["api_id"]
    api_hash = params["api_hash"]
    source = params["source"]
    target = params["target"]
    copy_config = params.get("copy_config", {})
    
    delay = copy_config.get("delay_between_messages", 1.0)
    max_messages = copy_config.get("max_messages", 0)
    
    db = Database()
    stats = {"total": 0, "copied": 0, "skipped": 0, "failed": 0}
    
    write_status({"state": "connecting", "stats": stats})
    write_log("Подключение к Telegram...")
    
    client = Client(
        name=config.telegram.session_name,
        api_id=api_id,
        api_hash=api_hash,
        workdir="."
    )
    
    try:
        await client.start()
        write_log("Подключено")

        async def resolve_channel(channel_input: str):
            channel_input = channel_input.strip()

            if channel_input.startswith("@"):
                return await client.get_chat(channel_input)

            if "t.me/+" in channel_input or "t.me/joinchat/" in channel_input:
                if "t.me/+" in channel_input:
                    invite_hash = channel_input.split("t.me/+")[-1].split("?")[0].split("/")[0]
                else:
                    invite_hash = channel_input.split("joinchat/")[-1].split("?")[0].split("/")[0]

                async for dialog in client.get_dialogs():
                    if dialog.chat.invite_link:
                        if invite_hash in dialog.chat.invite_link:
                            return dialog.chat

                write_log(f"Поиск по названию в диалогах...")
                async for dialog in client.get_dialogs():
                    if dialog.chat.title and invite_hash.lower() in dialog.chat.title.lower():
                        return dialog.chat

                raise Exception(f"Канал не найден по ссылке: {channel_input}")

            if "t.me/" in channel_input:
                username = channel_input.split("t.me/")[-1].split("?")[0].split("/")[0]
                if username:
                    try:
                        return await client.get_chat(f"@{username}")
                    except Exception as e:
                        write_log(f"Не удалось найти @{username}, ищем в диалогах...")

            try:
                return await client.get_chat(int(channel_input))
            except:
                pass

            async for dialog in client.get_dialogs():
                if dialog.chat.title and channel_input.lower() in dialog.chat.title.lower():
                    return dialog.chat

            raise Exception(f"Канал не найден: {channel_input}")

        try:
            write_log(f"Поиск канала-источника: {source}")
            source_chat = await resolve_channel(source)
            write_log(f"Поиск целевого канала: {target}")
            target_chat = await resolve_channel(target)
        except Exception as e:
            write_status({"state": "error", "error": str(e), "stats": stats})
            write_log(f"Ошибка: {e}")
            await client.stop()
            return

        write_log(f"Источник: {source_chat.title}")
        write_log(f"Цель: {target_chat.title}")
        
        messages = []
        write_status({"state": "fetching", "stats": stats})
        write_log("Получение сообщений...")
        
        async for msg in client.get_chat_history(source_chat.id):
            if get_control() == "stop":
                write_log("Остановлено пользователем")
                break
            
            if db.is_message_copied(source_chat.id, msg.id):
                stats["skipped"] += 1
                continue
                
            messages.append(msg)
            
            if max_messages > 0 and len(messages) >= max_messages:
                break
        
        messages.reverse()
        stats["total"] = len(messages)
        write_log(f"Найдено {stats['total']} новых сообщений")
        write_status({"state": "copying", "stats": stats})
        
        for i, msg in enumerate(messages):
            control = get_control()
            
            if control == "stop":
                write_log("Остановлено пользователем")
                break
            
            while control == "pause":
                write_status({"state": "paused", "stats": stats})
                time.sleep(1)
                control = get_control()
                if control == "stop":
                    break
            
            if control == "stop":
                break
            
            write_status({"state": "copying", "stats": stats, "current": i + 1})
            
            try:
                await client.copy_message(target_chat.id, source_chat.id, msg.id)
                db.mark_as_copied(source_chat.id, msg.id, target_chat.id)
                stats["copied"] += 1
                
                if (i + 1) % 10 == 0:
                    write_log(f"Скопировано {stats['copied']}/{stats['total']}")
                
                await asyncio.sleep(delay)
                
            except FloodWait as e:
                write_log(f"FloodWait: ждём {e.value} сек")
                await asyncio.sleep(e.value)
            except Exception as e:
                stats["failed"] += 1
                write_log(f"Ошибка копирования: {e}")
        
        write_status({"state": "completed", "stats": stats})
        write_log(f"Завершено: {stats['copied']} скопировано, {stats['skipped']} пропущено, {stats['failed']} ошибок")
        
        await client.stop()
        
    except Exception as e:
        write_status({"state": "error", "error": str(e), "stats": stats})
        write_log(f"Ошибка: {e}")
        try:
            await client.stop()
        except:
            pass


def main():
    if not os.path.exists(REQUEST_FILE):
        print("No request file")
        sys.exit(1)
    
    with open(REQUEST_FILE, "r") as f:
        params = json.load(f)
    
    os.remove(REQUEST_FILE)
    
    if os.path.exists(LOGS_FILE):
        os.remove(LOGS_FILE)
    
    asyncio.run(run_copy(params))


if __name__ == "__main__":
    main()

