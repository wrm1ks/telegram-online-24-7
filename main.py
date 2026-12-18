import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from telethon import TelegramClient
from telethon.sessions import StringSession

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("telegram-online")

client = None
stop_event = asyncio.Event()


async def telegram_connection_loop():
    global client

    api_id = os.getenv("API_ID")
    api_hash = os.getenv("API_HASH")
    session_string = os.getenv("SESSION_STRING")

    if not all((api_id, api_hash, session_string)):
        log.error("Missing API_ID, API_HASH, or SESSION_STRING environment variable.")
        return

    try:
        client = TelegramClient(StringSession(session_string), int(api_id), api_hash)
    except Exception:
        log.exception("Could not initialize Telegram client.")
        return

    while not stop_event.is_set():
        try:
            if not client.is_connected():
                log.info("Connecting to Telegram...")
                await client.connect()

            if not await client.is_user_authorized():
                log.error("Telegram session is not authorized. Create a new session securely.")
                await client.disconnect()
                return

            log.info("Telegram client connected.")
            await stop_event.wait()
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Telegram connection failed; retrying in 20 seconds.")
            await asyncio.sleep(20)
        finally:
            if stop_event.is_set() and client and client.is_connected():
                await client.disconnect()


@asynccontextmanager
async def lifespan(app: FastAPI):
    stop_event.clear()
    task = asyncio.create_task(telegram_connection_loop())
    try:
        yield
    finally:
        stop_event.set()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        if client and client.is_connected():
            await client.disconnect()


app = FastAPI(title="Private Telegram connection monitor", lifespan=lifespan)


@app.get("/")
async def home():
    return {"service": "running", "telegram_connected": bool(client and client.is_connected())}


@app.get("/health")
async def health(response: Response):
    connected = bool(client and client.is_connected())
    if not connected:
        response.status_code = 503
    return {"ok": connected, "telegram_connected": connected}
