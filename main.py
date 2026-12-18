import asyncio
import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Response
from telethon import TelegramClient
from telethon.sessions import StringSession

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
log = logging.getLogger("telegram-online")

client = None
stop_event = asyncio.Event()


async def wait_or_stop(seconds: int) -> bool:
    """Wait for a delay; return True if shutdown was requested."""
    try:
        await asyncio.wait_for(stop_event.wait(), timeout=seconds)
        return True
    except asyncio.TimeoutError:
        return stop_event.is_set()


async def telegram_connection_loop():
    global client

    api_id = os.getenv("API_ID")
    api_hash = os.getenv("API_HASH")
    session_string = os.getenv("SESSION_STRING")

    if not all((api_id, api_hash, session_string)):
        log.error("Missing API_ID, API_HASH, or SESSION_STRING environment variable.")
        return

    try:
        client = TelegramClient(
            StringSession(session_string),
            int(api_id),
            api_hash,
            auto_reconnect=True,
            connection_retries=None,
            retry_delay=5,
            request_retries=5,
        )
    except (TypeError, ValueError):
        log.exception("Could not initialize Telegram client; check API_ID.")
        return
    except Exception:
        log.exception("Could not initialize Telegram client.")
        return

    retry_delay = 5

    try:
        while not stop_event.is_set():
            try:
                if not client.is_connected():
                    log.info("Connecting to Telegram...")
                    await client.connect()

                if not client.is_connected():
                    raise ConnectionError("Telegram client is not connected after connect().")

                if not await client.is_user_authorized():
                    log.error("Telegram session is not authorized. Replace it securely.")
                    return

                me = await client.get_me()
                log.info("Telegram connection active for account id %s.", me.id)
                retry_delay = 5

                # Check periodically: if the transport drops, reconnect below.
                await wait_or_stop(15)

                if not stop_event.is_set() and not client.is_connected():
                    log.warning("Telegram connection was lost; reconnecting.")

            except asyncio.CancelledError:
                raise
            except Exception:
                log.exception("Telegram connection check failed; retrying in %s seconds.", retry_delay)
                if client.is_connected():
                    await client.disconnect()
                if await wait_or_stop(retry_delay):
                    break
                retry_delay = min(retry_delay * 2, 60)
    finally:
        if client and client.is_connected():
            await client.disconnect()
        log.info("Telegram connection loop stopped.")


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


app = FastAPI(title="Private Telegram connection monitor", lifespan=lifespan)


@app.get("/")
async def home():
    connected = bool(client and client.is_connected())
    return {"service": "running", "telegram_connected": connected}


@app.get("/health")
async def health(response: Response):
    connected = bool(client and client.is_connected())
    if not connected:
        response.status_code = 503
    return {"ok": connected, "telegram_connected": connected}
