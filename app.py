import asyncio
import subprocess
from multiprocessing import Process, Queue
import time
import json

try:
    asyncio.get_event_loop()
except RuntimeError:
    asyncio.set_event_loop(asyncio.new_event_loop())

import streamlit as st
from streamlit_autorefresh import st_autorefresh
import os
from typing import Optional
from config import config

AUTH_REQUEST_FILE = ".auth_request.json"
AUTH_STATUS_FILE = ".auth_status.json"
AUTH_CODE_FILE = ".auth_code.json"
COPY_REQUEST_FILE = ".copy_request.json"
COPY_STATUS_FILE = ".copy_status.json"
COPY_CONTROL_FILE = ".copy_control.json"
COPY_LOGS_FILE = ".copy_logs.txt"
CREDENTIALS_FILE = ".credentials.json"


def save_credentials(api_id: int, api_hash: str):
    with open(CREDENTIALS_FILE, "w") as f:
        json.dump({"api_id": api_id, "api_hash": api_hash}, f)


def load_credentials() -> Optional[dict]:
    if os.path.exists(CREDENTIALS_FILE):
        try:
            with open(CREDENTIALS_FILE, "r") as f:
                return json.load(f)
        except:
            return None
    return None


def clear_credentials():
    if os.path.exists(CREDENTIALS_FILE):
        os.remove(CREDENTIALS_FILE)


def start_auth_worker(api_id: int, api_hash: str, phone: str) -> bool:
    for f in [AUTH_REQUEST_FILE, AUTH_STATUS_FILE, AUTH_CODE_FILE]:
        if os.path.exists(f):
            os.remove(f)
    with open(AUTH_REQUEST_FILE, "w") as f:
        json.dump({
            "api_id": api_id, "api_hash": api_hash,
            "phone": phone, "session_name": config.telegram.session_name
        }, f)
    subprocess.Popen(["python3", "auth_worker.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


def get_auth_status() -> Optional[dict]:
    if os.path.exists(AUTH_STATUS_FILE):
        try:
            with open(AUTH_STATUS_FILE, "r") as f:
                return json.load(f)
        except:
            return None
    return None


def send_auth_code(code: str, password: str = None):
    with open(AUTH_CODE_FILE, "w") as f:
        json.dump({"code": code, "password": password}, f)


def cleanup_auth_files():
    for f in [AUTH_REQUEST_FILE, AUTH_STATUS_FILE, AUTH_CODE_FILE]:
        if os.path.exists(f):
            os.remove(f)


def start_copy_worker(api_id: int, api_hash: str, source: str, target: str, copy_config: dict) -> bool:
    for f in [COPY_REQUEST_FILE, COPY_STATUS_FILE, COPY_CONTROL_FILE, COPY_LOGS_FILE]:
        if os.path.exists(f):
            os.remove(f)
    with open(COPY_REQUEST_FILE, "w") as f:
        json.dump({
            "api_id": api_id, "api_hash": api_hash,
            "source": source, "target": target, "copy_config": copy_config
        }, f)
    with open(COPY_CONTROL_FILE, "w") as f:
        json.dump({"action": "run"}, f)
    subprocess.Popen(["python3", "copy_worker.py"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


def get_copy_status() -> Optional[dict]:
    if os.path.exists(COPY_STATUS_FILE):
        try:
            with open(COPY_STATUS_FILE, "r") as f:
                return json.load(f)
        except:
            return None
    return None


def set_copy_control(action: str):
    with open(COPY_CONTROL_FILE, "w") as f:
        json.dump({"action": action}, f)


def get_copy_logs() -> list:
    if os.path.exists(COPY_LOGS_FILE):
        try:
            with open(COPY_LOGS_FILE, "r", encoding="utf-8") as f:
                return f.readlines()[-100:]
        except:
            return []
    return []


def cleanup_copy_files():
    for f in [COPY_REQUEST_FILE, COPY_STATUS_FILE, COPY_CONTROL_FILE, COPY_LOGS_FILE]:
        if os.path.exists(f):
            os.remove(f)


def do_logout(api_id: int, api_hash: str) -> bool:
    import asyncio
    from pyrogram import Client

    async def logout():
        client = Client(name=config.telegram.session_name, api_id=api_id, api_hash=api_hash, workdir=".")
        try:
            await client.start()
            await client.log_out()
            return True
        except:
            return False

    try:
        return asyncio.run(logout())
    except:
        return False


def _run_pyrogram_task(task_type: str, params: dict, result_queue: Queue):
    import asyncio
    from pyrogram import Client

    async def execute():
        client = Client(
            name=config.telegram.session_name,
            api_id=params['api_id'],
            api_hash=params['api_hash'],
            workdir="."
        )
        try:
            if task_type == "check_auth":
                await client.start()
                me = await client.get_me()
                await client.stop()
                return {"success": True, "user": f"{me.first_name} (@{me.username})"}
        except Exception as e:
            try:
                await client.disconnect()
            except:
                pass
            return {"success": False, "error": str(e)}

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        result = loop.run_until_complete(execute())
        result_queue.put({"result": result})
    except Exception as e:
        result_queue.put({"result": {"success": False, "error": str(e)}})
    finally:
        loop.close()


def run_pyrogram_task(task_type: str, params: dict, timeout: int = 120):
    result_queue = Queue()
    process = Process(target=_run_pyrogram_task, args=(task_type, params, result_queue))
    process.start()
    result = None
    start_time = time.time()
    while time.time() - start_time < timeout:
        if not result_queue.empty():
            msg = result_queue.get_nowait()
            if "result" in msg:
                result = msg["result"]
                break
        if not process.is_alive():
            break
        time.sleep(0.1)
    process.join(timeout=5)
    if process.is_alive():
        process.terminate()
    return result, []


st.set_page_config(page_title="TG Clone Channel v1.01", page_icon="📋", layout="wide")

for key, default in [
    ("is_authorized", False), ("api_id", None), ("api_hash", None), ("logs", [])
]:
    if key not in st.session_state:
        st.session_state[key] = default

# Восстановление credentials при перезагрузке страницы
session_exists = os.path.exists(f"{config.telegram.session_name}.session")
saved_creds = load_credentials()
if session_exists and saved_creds and not st.session_state.is_authorized:
    st.session_state.api_id = saved_creds.get("api_id")
    st.session_state.api_hash = saved_creds.get("api_hash")
    st.session_state.is_authorized = True


def add_log(message: str):
    st.session_state.logs.append(message)
    if len(st.session_state.logs) > 500:
        st.session_state.logs = st.session_state.logs[-500:]


def main():
    st.title("📋 TG Clone Channel v1.01")
    st.markdown("---")

    with st.sidebar:
        st.header("🔐 Авторизация Telegram")
        session_exists = os.path.exists(f"{config.telegram.session_name}.session")

        if not st.session_state.is_authorized:
            api_id = st.text_input("API ID", type="password")
            api_hash = st.text_input("API Hash", type="password")

            if session_exists:
                st.success("📁 Найден файл сессии")
                if st.button("🔑 Войти с сохранённой сессией"):
                    if api_id and api_hash:
                        with st.spinner("Проверка авторизации..."):
                            result, _ = run_pyrogram_task("check_auth", {
                                "api_id": int(api_id),
                                "api_hash": api_hash
                            })
                            if result and result.get("success"):
                                st.session_state.api_id = int(api_id)
                                st.session_state.api_hash = api_hash
                                st.session_state.is_authorized = True
                                save_credentials(int(api_id), api_hash)
                                add_log(f"✅ Авторизован как: {result.get('user')}")
                                st.rerun()
                            else:
                                st.error(f"Ошибка: {result.get('error', 'Сессия недействительна')}")
                    else:
                        st.warning("Введите API ID и API Hash")

            st.markdown("---")
            st.subheader("Новая авторизация")

            phone = st.text_input("Номер телефона", placeholder="+79991234567")

            # Проверяем статус воркера авторизации
            auth_status = get_auth_status()

            if auth_status:
                state = auth_status.get("state", "")

                if state == "awaiting_code":
                    st.success(f"📲 {auth_status.get('message', 'Код отправлен')}")
                    code = st.text_input("Код из Telegram", type="password", key="auth_code")
                    password_2fa = st.text_input("Пароль 2FA (если есть)", type="password", key="auth_2fa")

                    if st.button("✅ Подтвердить код"):
                        if code:
                            send_auth_code(code, password_2fa if password_2fa else None)
                            st.info("⏳ Проверка кода...")
                            time.sleep(2)
                            st.rerun()
                        else:
                            st.warning("Введите код")

                    if st.button("❌ Отмена"):
                        cleanup_auth_files()
                        st.rerun()

                elif state == "need_2fa":
                    st.warning("🔐 Требуется пароль двухфакторной аутентификации")
                    password_2fa = st.text_input("Пароль 2FA", type="password", key="auth_2fa_only")

                    if st.button("✅ Подтвердить пароль"):
                        if password_2fa:
                            send_auth_code("", password_2fa)
                            st.info("⏳ Проверка пароля...")
                            time.sleep(2)
                            st.rerun()
                        else:
                            st.warning("Введите пароль")

                elif state == "signing_in":
                    st.info("⏳ Авторизация...")
                    time.sleep(1)
                    st.rerun()

                elif state == "connecting" or state == "sending_code":
                    st.info("⏳ Подключение к Telegram...")
                    time.sleep(1)
                    st.rerun()

                elif state == "success":
                    st.success(f"✅ Авторизован как: {auth_status.get('user')}")
                    st.session_state.api_id = int(api_id) if api_id else None
                    st.session_state.api_hash = api_hash
                    st.session_state.is_authorized = True
                    if api_id and api_hash:
                        save_credentials(int(api_id), api_hash)
                    cleanup_auth_files()
                    add_log(f"✅ Авторизован как: {auth_status.get('user')}")
                    st.rerun()

                elif state == "error":
                    st.error(f"❌ {auth_status.get('error', 'Неизвестная ошибка')}")
                    if st.button("🔄 Попробовать снова"):
                        cleanup_auth_files()
                        st.rerun()
            else:
                # Нет активного процесса авторизации
                if st.button("📲 Отправить код"):
                    if api_id and api_hash and phone:
                        # Удаляем старую сессию
                        session_file = f"{config.telegram.session_name}.session"
                        if os.path.exists(session_file):
                            os.remove(session_file)

                        start_auth_worker(int(api_id), api_hash, phone)
                        st.info("⏳ Отправка кода...")
                        time.sleep(2)
                        st.rerun()
                    else:
                        st.warning("Заполните все поля")
        else:
            st.success("✅ Авторизован")
            if st.button("🚪 Выйти"):
                if st.session_state.api_id and st.session_state.api_hash:
                    with st.spinner("Завершение сессии Telegram..."):
                        do_logout(st.session_state.api_id, st.session_state.api_hash)

                st.session_state.is_authorized = False
                st.session_state.auth_in_progress = False
                st.session_state.api_id = None
                st.session_state.api_hash = None
                clear_credentials()
                cleanup_auth_files()
                cleanup_copy_files()
                session_file = f"{config.telegram.session_name}.session"
                if os.path.exists(session_file):
                    os.remove(session_file)
                journal_file = f"{config.telegram.session_name}.session-journal"
                if os.path.exists(journal_file):
                    os.remove(journal_file)
                st.rerun()

    # Основной контент
    if not st.session_state.is_authorized:
        st.warning("⚠️ Для начала работы авторизуйтесь в Telegram (см. боковую панель)")

        st.markdown("""
        ### 📖 Инструкция:
        1. Получите `API_ID` и `API_HASH` на сайте [my.telegram.org](https://my.telegram.org)
        2. Введите данные в боковой панели
        3. Укажите номер телефона и подтвердите код
        4. После авторизации можно начать копирование
        """)
        return

    # Две колонки: настройки и логи
    col1, col2 = st.columns([1, 1])

    with col1:
        st.header("⚙️ Настройки копирования")

        source_channel = st.text_input(
            "📤 Канал-донор",
            placeholder="@channel_name или https://t.me/channel_name",
            help="Ссылка на канал, откуда копировать контент"
        )

        target_channel = st.text_input(
            "📥 Целевой канал",
            placeholder="@my_channel или https://t.me/my_channel",
            help="Ссылка на канал, куда публиковать контент"
        )

        st.markdown("---")

        with st.expander("🔧 Дополнительные настройки"):
            order = st.selectbox(
                "Порядок копирования",
                ["От старых к новым", "От новых к старым"],
                index=0
            )

            delay = st.slider(
                "Задержка между сообщениями (сек)",
                min_value=1.0,
                max_value=30.0,
                value=2.0,
                step=0.5
            )

            max_messages = st.number_input(
                "Макс. количество сообщений (0 = все)",
                min_value=0,
                value=0
            )

        st.markdown("---")

        copy_status = get_copy_status()
        is_copying = copy_status and copy_status.get("state") in ["connecting", "fetching", "copying", "paused"]
        is_paused = copy_status and copy_status.get("state") == "paused"

        col_start, col_pause, col_stop = st.columns(3)

        with col_start:
            start_disabled = is_copying or not source_channel or not target_channel
            if st.button("▶️ Начать", disabled=start_disabled, use_container_width=True):
                copy_config = {
                    "order": "oldest_first" if order == "От старых к новым" else "newest_first",
                    "delay_between_messages": delay,
                    "max_messages": int(max_messages)
                }
                start_copy_worker(
                    st.session_state.api_id,
                    st.session_state.api_hash,
                    source_channel,
                    target_channel,
                    copy_config
                )
                time.sleep(1)
                st.rerun()

        with col_pause:
            if is_copying and not is_paused:
                if st.button("⏸️ Пауза", use_container_width=True):
                    set_copy_control("pause")
                    st.rerun()
            elif is_paused:
                if st.button("▶️ Продолжить", use_container_width=True):
                    set_copy_control("run")
                    st.rerun()

        with col_stop:
            if st.button("⏹️ Стоп", disabled=not is_copying, use_container_width=True):
                set_copy_control("stop")
                time.sleep(1)
                st.rerun()

    with col2:
        st.header("📋 Статус и логи")

        copy_status = get_copy_status()

        if copy_status:
            state = copy_status.get("state", "")
            stats = copy_status.get("stats", {})

            state_labels = {
                "connecting": "🔄 Подключение...",
                "fetching": "📥 Получение сообщений...",
                "copying": "📤 Копирование...",
                "paused": "⏸️ Пауза",
                "completed": "✅ Завершено",
                "error": "❌ Ошибка"
            }
            st.info(state_labels.get(state, state))

            if state == "error":
                st.error(copy_status.get("error", "Неизвестная ошибка"))

            col_s1, col_s2, col_s3, col_s4 = st.columns(4)
            col_s1.metric("Всего", stats.get("total", 0))
            col_s2.metric("Скопировано", stats.get("copied", 0))
            col_s3.metric("Пропущено", stats.get("skipped", 0))
            col_s4.metric("Ошибок", stats.get("failed", 0))

            total = stats.get("total", 0)
            current = copy_status.get("current", 0)
            if total > 0 and current > 0:
                st.progress(current / total)

        logs = get_copy_logs()
        log_text = "\n".join([log.strip() for log in logs]) if logs else "Логи будут отображаться здесь..."

        is_active = copy_status and copy_status.get("state") in ["connecting", "fetching", "copying"]

        st.text_area("Логи", value=log_text, height=350, disabled=True, key="log_area")

        if is_active:
            st_autorefresh(interval=3000, limit=None, key="logs_refresh")

        col_refresh, col_clear = st.columns(2)
        with col_refresh:
            if st.button("🔄 Обновить", use_container_width=True):
                st.rerun()
        with col_clear:
            if st.button("🗑️ Очистить", use_container_width=True):
                cleanup_copy_files()
                st.rerun()


if __name__ == "__main__":
    main()

