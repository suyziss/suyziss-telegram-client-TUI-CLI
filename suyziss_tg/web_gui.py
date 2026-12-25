from __future__ import annotations

import asyncio
import shutil
import subprocess
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

import uvicorn
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from telethon.errors import SessionPasswordNeededError

from .client import Telegram
from .config import APP_DIR


WEB_DIR = Path(__file__).with_name("web")
MAX_UPLOAD_BYTES = 50 * 1024 * 1024


class PhoneRequest(BaseModel):
    phone: str = Field(default="", max_length=32)


class CodeRequest(BaseModel):
    code: str = Field(min_length=1, max_length=32)


class PasswordRequest(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class SendRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4096)
    reply_to: Optional[int] = None


class EditRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4096)


class ReactionRequest(BaseModel):
    emoji: str = Field(min_length=1, max_length=16)


class WebTelegram:
    def __init__(self):
        self.telegram = Telegram()
        self.authorized = False
        self.phone = self.telegram.phone
        self.phone_code_hash: Optional[str] = None
        self.entities: dict[int, object] = {}
        self.lock = asyncio.Lock()

    async def start(self):
        await self.telegram.client.connect()
        self.authorized = await self.telegram.client.is_user_authorized()

    async def close(self):
        await self.telegram.close()

    def require_auth(self):
        if not self.authorized:
            raise HTTPException(status_code=401, detail="Требуется авторизация Telegram.")

    async def send_code(self, phone: str):
        value = (phone or self.phone or "").strip()
        if not value:
            raise HTTPException(status_code=422, detail="Укажи номер телефона.")
        sent = await self.telegram.client.send_code_request(value)
        self.phone = value
        self.phone_code_hash = sent.phone_code_hash
        return {"ok": True, "next": "code"}

    async def verify_code(self, code: str):
        if not self.phone or not self.phone_code_hash:
            raise HTTPException(status_code=400, detail="Сначала запроси код.")
        try:
            await self.telegram.client.sign_in(
                phone=self.phone,
                code=code.strip(),
                phone_code_hash=self.phone_code_hash,
            )
        except SessionPasswordNeededError:
            return {"ok": True, "next": "password"}
        self.authorized = await self.telegram.client.is_user_authorized()
        self._secure_session()
        return {"ok": self.authorized, "next": "ready"}

    async def verify_password(self, password: str):
        await self.telegram.client.sign_in(password=password)
        self.authorized = await self.telegram.client.is_user_authorized()
        self._secure_session()
        return {"ok": self.authorized, "next": "ready"}

    @staticmethod
    def _secure_session():
        session_file = Path(f"{APP_DIR / 'account'}.session")
        if session_file.exists():
            try:
                session_file.chmod(0o600)
            except OSError:
                pass

    async def dialogs(self, limit: int = 100):
        self.require_auth()
        items = await self.telegram.dialogs(max(1, min(limit, 200)))
        self.entities = {int(item.id): item.entity for item in items}
        result = []
        for item in items:
            entity = item.entity
            title = item.name or "Без названия"
            last = item.message
            preview = ""
            if last:
                preview = last.message or ("Фото" if getattr(last, "photo", None) else "Вложение" if last.media else "")
            result.append({
                "id": int(item.id),
                "title": title,
                "username": getattr(entity, "username", None),
                "unread": int(item.unread_count or 0),
                "preview": preview,
                "date": last.date.isoformat() if last and last.date else None,
                "is_group": bool(getattr(entity, "megagroup", False) or getattr(entity, "gigagroup", False)),
                "is_channel": bool(getattr(entity, "broadcast", False)),
            })
        return result

    def entity(self, chat_id: int):
        entity = self.entities.get(chat_id)
        if entity is None:
            raise HTTPException(status_code=404, detail="Чат не найден. Обнови список диалогов.")
        return entity

    async def messages(self, chat_id: int, limit: int = 50):
        self.require_auth()
        entity = self.entity(chat_id)
        items = await self.telegram.history(entity, max(1, min(limit, 100)))
        result = []
        for message in reversed(items):
            sender = message.sender if message.sender_id else None
            sender_name = (
                getattr(sender, "first_name", None)
                or getattr(sender, "title", None)
                or getattr(sender, "username", None)
                or ("Вы" if message.out else "Telegram")
            )
            result.append({
                "id": int(message.id),
                "text": message.message or "",
                "date": message.date.isoformat() if message.date else None,
                "out": bool(message.out),
                "sender": sender_name,
                "media": bool(message.media),
                "media_kind": "photo" if getattr(message, "photo", None) else "file" if message.media else None,
                "reply_to": message.reply_to_msg_id,
                "edited": bool(message.edit_date),
            })
        return result


state: Optional[WebTelegram] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global state
    state = WebTelegram()
    await state.start()
    try:
        yield
    finally:
        await state.close()
        state = None


app = FastAPI(title="Suyziss Telegram", docs_url=None, redoc_url=None, lifespan=lifespan)


@app.middleware("http")
async def localhost_only(request, call_next):
    host = request.headers.get("host", "").split(":")[0].strip("[]").lower()
    if host not in {"127.0.0.1", "localhost"}:
        return HTMLResponse("Local access only", status_code=403)
    origin = request.headers.get("origin")
    if origin:
        from urllib.parse import urlparse
        origin_host = (urlparse(origin).hostname or "").lower()
        if origin_host not in {"127.0.0.1", "localhost"}:
            return HTMLResponse("Invalid origin", status_code=403)
    return await call_next(request)


@app.get("/", response_class=HTMLResponse)
async def index():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/api/state")
async def api_state():
    if state is None:
        raise HTTPException(status_code=503, detail="Сервер запускается.")
    if not state.authorized:
        return {"authorized": False, "phone": state.phone or ""}
    me = await state.telegram.profile()
    return {
        "authorized": True,
        "profile": {
            "id": int(me.id),
            "name": " ".join(part for part in [me.first_name, me.last_name] if part),
            "username": me.username,
        },
    }


@app.post("/api/auth/send-code")
async def auth_send_code(payload: PhoneRequest):
    return await state.send_code(payload.phone)


@app.post("/api/auth/verify-code")
async def auth_verify_code(payload: CodeRequest):
    return await state.verify_code(payload.code)


@app.post("/api/auth/verify-password")
async def auth_verify_password(payload: PasswordRequest):
    return await state.verify_password(payload.password)


@app.get("/api/dialogs")
async def api_dialogs(limit: int = 100):
    return await state.dialogs(limit)


@app.get("/api/chats/{chat_id}/messages")
async def api_messages(chat_id: int, limit: int = 50):
    return await state.messages(chat_id, limit)


@app.post("/api/chats/{chat_id}/messages")
async def api_send(chat_id: int, payload: SendRequest):
    state.require_auth()
    sent = await state.telegram.send(state.entity(chat_id), payload.text.strip(), payload.reply_to)
    return {"ok": True, "id": int(sent.id)}


@app.post("/api/chats/{chat_id}/messages/{message_id}/edit")
async def api_edit(chat_id: int, message_id: int, payload: EditRequest):
    state.require_auth()
    await state.telegram.edit(state.entity(chat_id), message_id, payload.text)
    return {"ok": True}


@app.delete("/api/chats/{chat_id}/messages/{message_id}")
async def api_delete(chat_id: int, message_id: int):
    state.require_auth()
    await state.telegram.delete(state.entity(chat_id), message_id)
    return {"ok": True}


@app.post("/api/chats/{chat_id}/messages/{message_id}/reaction")
async def api_react(chat_id: int, message_id: int, payload: ReactionRequest):
    state.require_auth()
    await state.telegram.react(state.entity(chat_id), message_id, payload.emoji)
    return {"ok": True}


@app.post("/api/chats/{chat_id}/read")
async def api_read(chat_id: int):
    state.require_auth()
    await state.telegram.mark_read(state.entity(chat_id))
    return {"ok": True}


@app.post("/api/chats/{chat_id}/upload")
async def api_upload(chat_id: int, file: UploadFile = File(...), caption: str = ""):
    state.require_auth()
    suffix = Path(file.filename or "upload.bin").suffix
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(prefix="suyziss-", suffix=suffix, delete=False) as tmp:
            temporary_path = Path(tmp.name)
            total = 0
            while chunk := await file.read(1024 * 1024):
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="Файл больше 50 МБ.")
                tmp.write(chunk)
        sent = await state.telegram.upload(state.entity(chat_id), str(temporary_path), caption)
        return {"ok": True, "id": int(sent.id)}
    finally:
        await file.close()
        if temporary_path and temporary_path.exists():
            temporary_path.unlink(missing_ok=True)


@app.get("/api/chats/{chat_id}/messages/{message_id}/download")
async def api_download(chat_id: int, message_id: int):
    state.require_auth()
    message = await state.telegram.message_info(state.entity(chat_id), message_id)
    target = APP_DIR / "downloads"
    target.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = await state.telegram.client.download_media(message, file=str(target))
    if not path:
        raise HTTPException(status_code=404, detail="Не удалось скачать вложение.")
    return FileResponse(path, filename=Path(path).name)


@app.get("/api/search")
async def api_search(chat_id: int, q: str, limit: int = 50):
    state.require_auth()
    entity = state.entity(chat_id)
    items = await state.telegram.search(entity, q, limit)
    return [{
        "id": int(item.id),
        "text": item.message or ("Вложение" if item.media else ""),
        "date": item.date.isoformat() if item.date else None,
        "out": bool(item.out),
        "media": bool(item.media),
    } for item in reversed(items)]


app.mount("/assets", StaticFiles(directory=WEB_DIR), name="assets")


async def run_gui(host: str = "127.0.0.1", port: int = 8765):
    config = uvicorn.Config(app, host=host, port=port, log_level="warning")
    server = uvicorn.Server(config)
    url = f"http://{host}:{port}"
    print(f"Suyziss Telegram GUI: {url}")
    async def open_browser_after_start():
        await asyncio.sleep(1)
        opener = shutil.which("termux-open-url")
        if opener:
            try:
                subprocess.Popen(
                    [opener, url],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except OSError:
                pass

    asyncio.create_task(open_browser_after_start())
    await server.serve()
