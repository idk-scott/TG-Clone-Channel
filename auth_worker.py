import asyncio
import json
import os
import sys
import time

AUTH_REQUEST_FILE = ".auth_request.json"
AUTH_STATUS_FILE = ".auth_status.json"
AUTH_CODE_FILE = ".auth_code.json"


def write_status(status: dict):
    with open(AUTH_STATUS_FILE, "w") as f:
        json.dump(status, f)


def read_code_input(timeout: int = 300):
    start_time = time.time()
    while time.time() - start_time < timeout:
        if os.path.exists(AUTH_CODE_FILE):
            try:
                with open(AUTH_CODE_FILE, "r") as f:
                    data = json.load(f)
                os.remove(AUTH_CODE_FILE)
                return data
            except:
                pass
        time.sleep(0.5)
    return None


async def run_auth(api_id: int, api_hash: str, phone: str, session_name: str):
    from pyrogram import Client
    from pyrogram.errors import (
        SessionPasswordNeeded, PhoneCodeInvalid, PhoneCodeExpired,
        FloodWait, PhoneNumberInvalid
    )

    client = Client(name=session_name, api_id=api_id, api_hash=api_hash, workdir=".")

    try:
        write_status({"state": "connecting"})
        await client.connect()

        write_status({"state": "sending_code"})
        try:
            sent_code = await client.send_code(phone)
        except PhoneNumberInvalid:
            write_status({"state": "error", "error": "Неверный номер телефона"})
            await client.disconnect()
            return
        except FloodWait as e:
            write_status({"state": "error", "error": f"Подождите {e.value} секунд"})
            await client.disconnect()
            return

        phone_code_hash = sent_code.phone_code_hash
        write_status({"state": "awaiting_code", "message": f"Код отправлен на {phone}"})

        code_data = read_code_input(timeout=300)
        if not code_data:
            write_status({"state": "error", "error": "Таймаут ожидания кода"})
            await client.disconnect()
            return

        code = (code_data.get("code") or "").strip()
        password = (code_data.get("password") or "").strip()

        if not code:
            write_status({"state": "error", "error": "Код не введён"})
            await client.disconnect()
            return

        write_status({"state": "signing_in"})
        try:
            await client.sign_in(phone, phone_code_hash, code)
        except SessionPasswordNeeded:
            if password:
                try:
                    await client.check_password(password)
                except Exception as e:
                    write_status({"state": "error", "error": f"Неверный пароль 2FA: {e}"})
                    await client.disconnect()
                    return
            else:
                write_status({"state": "need_2fa", "message": "Требуется пароль 2FA"})
                code_data = read_code_input(timeout=300)
                if code_data and code_data.get("password"):
                    try:
                        await client.check_password(code_data["password"])
                    except Exception as e:
                        write_status({"state": "error", "error": f"Неверный пароль: {e}"})
                        await client.disconnect()
                        return
                else:
                    write_status({"state": "error", "error": "Пароль 2FA не введён"})
                    await client.disconnect()
                    return
        except PhoneCodeInvalid:
            write_status({"state": "error", "error": "Неверный код"})
            await client.disconnect()
            return
        except PhoneCodeExpired:
            write_status({"state": "error", "error": "Код истёк"})
            await client.disconnect()
            return
        except FloodWait as e:
            write_status({"state": "error", "error": f"Подождите {e.value} секунд"})
            await client.disconnect()
            return

        me = await client.get_me()
        await client.disconnect()
        write_status({"state": "success", "user": f"{me.first_name} (@{me.username or 'no username'})"})

    except Exception as e:
        write_status({"state": "error", "error": str(e)})
        try:
            await client.disconnect()
        except:
            pass


def main():
    if not os.path.exists(AUTH_REQUEST_FILE):
        sys.exit(1)

    with open(AUTH_REQUEST_FILE, "r") as f:
        params = json.load(f)
    os.remove(AUTH_REQUEST_FILE)

    asyncio.run(run_auth(
        api_id=params["api_id"],
        api_hash=params["api_hash"],
        phone=params["phone"],
        session_name=params.get("session_name", "bot_cloner")
    ))


if __name__ == "__main__":
    main()

