from __future__ import annotations

import asyncio
import shutil
import subprocess
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import uvicorn
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware import Middleware
from starlette.requests import Request
from starlette.responses import FileResponse, HTMLResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
from starlette.datastructures import UploadFile

from .client import Telegram
from .config import APP_DIR


WEB_DIR = Path(__file__).with_name("web")
MAX_UPLOAD_BYTES = 50 * 1024 * 1024
state: Optional["WebTelegram"] = None


class WebTelegram:
    def __init__(self):
        self.telegram = Telegram()
        self.authorized = False
        self.phone = self.telegram.phone
        self.phone_code_hash: Optional[str] = None
        self.entities: dict[int, object] = {}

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
        from telethon.errors import SessionPasswordNeededError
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

    async def dialogs(self, limit: int = 100, folder: int = 0):
        self.require_auth()
        items = await self.telegram.client.get_dialogs(
            limit=max(1, min(limit, 200)), folder=folder
        )
        self.entities.update({int(item.id): item.entity for item in items})
        result = []
        for item in items:
            entity = item.entity
            last = item.message
            media = getattr(last, "media", None) if last else None
            preview = ""
            if last:
                preview = last.message or (
                    "Фото" if getattr(last, "photo", None)
                    else "Видео" if getattr(last, "video", None)
                    else "Голосовое сообщение" if getattr(last, "voice", None)
                    else "Вложение" if media else ""
                )
            result.append({
                "id": int(item.id),
                "title": item.name or "Без названия",
                "username": getattr(entity, "username", None),
                "unread": int(item.unread_count or 0),
                "preview": preview,
                "date": last.date.isoformat() if last and last.date else None,
                "is_group": bool(
                    getattr(entity, "megagroup", False)
                    or getattr(entity, "gigagroup", False)
                ),
                "is_channel": bool(getattr(entity, "broadcast", False)),
                "pinned": bool(getattr(item, "pinned", False)),
                "archived": folder == 1,
                "last_message_id": int(last.id) if last else 0,
                "avatar_url": f"/api/chats/{int(item.id)}/avatar",
            })
        return result

    def entity(self, chat_id: int):
        entity = self.entities.get(chat_id)
        if entity is None:
            raise HTTPException(
                status_code=404,
                detail="Чат не найден. Обнови список диалогов.",
            )
        return entity

    async def messages(
        self, chat_id: int, limit: int = 50, offset_id: int = 0, min_id: int = 0
    ):
        self.require_auth()
        entity = self.entity(chat_id)
        items = await self.telegram.client.get_messages(
            entity,
            limit=max(1, min(limit, 100)),
            offset_id=max(0, offset_id),
            min_id=max(0, min_id),
        )
        result = []
        for message in reversed(items):
            sender = await message.get_sender() if message.sender_id else None
            sender_name = (
                getattr(sender, "first_name", None)
                or getattr(sender, "title", None)
                or getattr(sender, "username", None)
                or ("Вы" if message.out else "Telegram")
            )
            media_kind = None
            if getattr(message, "photo", None):
                media_kind = "photo"
            elif getattr(message, "video", None):
                media_kind = "video"
            elif getattr(message, "voice", None):
                media_kind = "voice"
            elif getattr(message, "audio", None):
                media_kind = "audio"
            elif getattr(message, "document", None):
                media_kind = "document"
            elif message.media:
                media_kind = "file"
            result.append({
                "id": int(message.id),
                "text": message.message or "",
                "date": message.date.isoformat() if message.date else None,
                "out": bool(message.out),
                "sender": sender_name,
                "sender_id": int(message.sender_id) if message.sender_id else None,
                "media": bool(message.media),
                "media_kind": media_kind,
                "reply_to": message.reply_to_msg_id,
                "edited": bool(message.edit_date),
                "views": getattr(message, "views", None),
                "post_author": getattr(message, "post_author", None),
                "media_url": f"/api/chats/{chat_id}/messages/{int(message.id)}/media" if message.media else None,
            })
        return result


def runtime() -> WebTelegram:
    if state is None:
        raise HTTPException(status_code=503, detail="Сервер запускается.")
    return state


async def json_body(request: Request) -> dict:
    try:
        data = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Некорректный JSON.") from exc
    if not isinstance(data, dict):
        raise HTTPException(status_code=400, detail="Ожидался JSON-объект.")
    return data


def path_id(request: Request, name: str) -> int:
    try:
        return int(request.path_params[name])
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Некорректный ID.") from exc


def query_int(request: Request, name: str, default: int) -> int:
    try:
        return int(request.query_params.get(name, default))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=f"Параметр {name} должен быть числом.") from exc


async def index(request: Request):
    return FileResponse(WEB_DIR / "index.html")


async def api_state(request: Request):
    current = runtime()
    if not current.authorized:
        return JSONResponse({"authorized": False, "phone": current.phone or ""})
    me = await current.telegram.profile()
    return JSONResponse({
        "authorized": True,
        "profile": {
            "id": int(me.id),
            "name": " ".join(part for part in [me.first_name, me.last_name] if part),
            "username": me.username,
        },
    })


async def auth_send_code(request: Request):
    data = await json_body(request)
    phone = str(data.get("phone", ""))[:32]
    return JSONResponse(await runtime().send_code(phone))


async def auth_verify_code(request: Request):
    data = await json_body(request)
    code = str(data.get("code", "")).strip()
    if not code or len(code) > 32:
        raise HTTPException(status_code=422, detail="Некорректный код.")
    return JSONResponse(await runtime().verify_code(code))


async def auth_verify_password(request: Request):
    data = await json_body(request)
    password = str(data.get("password", ""))
    if not password or len(password) > 256:
        raise HTTPException(status_code=422, detail="Некорректный пароль.")
    return JSONResponse(await runtime().verify_password(password))


async def api_dialogs(request: Request):
    limit = query_int(request, "limit", 100)
    folder = query_int(request, "folder", 0)
    if folder not in (0, 1):
        raise HTTPException(status_code=422, detail="Недопустимая папка диалогов.")
    return JSONResponse(await runtime().dialogs(limit, folder))


async def api_messages(request: Request):
    chat_id = path_id(request, "chat_id")
    limit = query_int(request, "limit", 50)
    offset_id = query_int(request, "offset_id", 0)
    min_id = query_int(request, "min_id", 0)
    if offset_id < 0 or min_id < 0:
        raise HTTPException(status_code=422, detail="ID сообщения не может быть отрицательным.")
    return JSONResponse(await runtime().messages(chat_id, limit, offset_id, min_id))


async def api_send(request: Request):
    current = runtime()
    current.require_auth()
    chat_id = path_id(request, "chat_id")
    data = await json_body(request)
    text = str(data.get("text", "")).strip()
    reply_to = data.get("reply_to")
    if not text or len(text) > 4096:
        raise HTTPException(status_code=422, detail="Сообщение должно содержать от 1 до 4096 символов.")
    if reply_to is not None:
        try:
            reply_to = int(reply_to)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail="Некорректный ID ответа.") from exc
    sent = await current.telegram.send(current.entity(chat_id), text, reply_to)
    return JSONResponse({"ok": True, "id": int(sent.id)})


async def api_edit(request: Request):
    current = runtime()
    current.require_auth()
    chat_id = path_id(request, "chat_id")
    message_id = path_id(request, "message_id")
    data = await json_body(request)
    text = str(data.get("text", "")).strip()
    if not text or len(text) > 4096:
        raise HTTPException(status_code=422, detail="Текст должен содержать от 1 до 4096 символов.")
    await current.telegram.edit(current.entity(chat_id), message_id, text)
    return JSONResponse({"ok": True})


async def api_delete(request: Request):
    current = runtime()
    current.require_auth()
    await current.telegram.delete(
        current.entity(path_id(request, "chat_id")),
        path_id(request, "message_id"),
    )
    return JSONResponse({"ok": True})


async def api_react(request: Request):
    current = runtime()
    current.require_auth()
    data = await json_body(request)
    emoji = str(data.get("emoji", "")).strip()
    if not emoji or len(emoji) > 16:
        raise HTTPException(status_code=422, detail="Некорректная реакция.")
    await current.telegram.react(
        current.entity(path_id(request, "chat_id")),
        path_id(request, "message_id"),
        emoji,
    )
    return JSONResponse({"ok": True})


async def api_read(request: Request):
    current = runtime()
    current.require_auth()
    await current.telegram.mark_read(current.entity(path_id(request, "chat_id")))
    return JSONResponse({"ok": True})


async def api_upload(request: Request):
    current = runtime()
    current.require_auth()
    form = await request.form()
    upload = form.get("file")
    if not isinstance(upload, UploadFile):
        raise HTTPException(status_code=422, detail="Файл не передан.")
    suffix = Path(upload.filename or "upload.bin").suffix
    caption = str(form.get("caption", ""))[:1024]
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix="suyziss-", suffix=suffix, delete=False
        ) as tmp:
            temporary_path = Path(tmp.name)
            total = 0
            while chunk := await upload.read(1024 * 1024):
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(status_code=413, detail="Файл больше 50 МБ.")
                tmp.write(chunk)
        sent = await current.telegram.upload(
            current.entity(path_id(request, "chat_id")),
            str(temporary_path),
            caption,
        )
        return JSONResponse({"ok": True, "id": int(sent.id)})
    finally:
        await upload.close()
        if temporary_path and temporary_path.exists():
            temporary_path.unlink(missing_ok=True)


async def api_download(request: Request):
    current = runtime()
    current.require_auth()
    message = await current.telegram.message_info(
        current.entity(path_id(request, "chat_id")),
        path_id(request, "message_id"),
    )
    target = APP_DIR / "downloads"
    target.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = await current.telegram.client.download_media(message, file=str(target))
    if not path:
        raise HTTPException(status_code=404, detail="Не удалось скачать вложение.")
    return FileResponse(path, filename=Path(path).name)


async def api_media(request: Request):
    current = runtime()
    current.require_auth()
    chat_id = path_id(request, "chat_id")
    message_id = path_id(request, "message_id")
    message = await current.telegram.message_info(current.entity(chat_id), message_id)
    if not message.media:
        raise HTTPException(status_code=404, detail="У сообщения нет вложения.")
    cache_dir = APP_DIR / "web-cache" / str(chat_id)
    cache_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    cached = next(cache_dir.glob(f"{message_id}.*"), None)
    if cached and cached.is_file() and cached.stat().st_size:
        return FileResponse(cached, filename=cached.name)
    downloaded = await current.telegram.client.download_media(
        message, file=str(cache_dir / str(message_id))
    )
    if not downloaded:
        raise HTTPException(status_code=404, detail="Не удалось загрузить медиа.")
    path = Path(downloaded)
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return FileResponse(path, filename=path.name)


async def api_chat_avatar(request: Request):
    current = runtime()
    current.require_auth()
    chat_id = path_id(request, "chat_id")
    entity = current.entity(chat_id)
    cache_dir = APP_DIR / "web-cache" / "avatars"
    cache_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = cache_dir / f"chat-{chat_id}.jpg"
    if not target.exists() or not target.stat().st_size:
        downloaded = await current.telegram.client.download_profile_photo(entity, file=str(target))
        if not downloaded:
            raise HTTPException(status_code=404, detail="Аватар отсутствует.")
    return FileResponse(target, media_type="image/jpeg")


async def api_profile_avatar(request: Request):
    current = runtime()
    current.require_auth()
    me = await current.telegram.profile()
    cache_dir = APP_DIR / "web-cache" / "avatars"
    cache_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = cache_dir / "profile.jpg"
    if not target.exists() or not target.stat().st_size:
        downloaded = await current.telegram.client.download_profile_photo(me, file=str(target))
        if not downloaded:
            raise HTTPException(status_code=404, detail="Аватар профиля отсутствует.")
    return FileResponse(target, media_type="image/jpeg")


async def api_search(request: Request):
    current = runtime()
    current.require_auth()
    chat_id = query_int(request, "chat_id", 0)
    query = request.query_params.get("q", "").strip()
    limit = query_int(request, "limit", 50)
    if not query or len(query) > 256:
        raise HTTPException(status_code=422, detail="Укажи поисковый запрос.")
    items = await current.telegram.search(current.entity(chat_id), query, limit)
    return JSONResponse([{
        "id": int(item.id),
        "text": item.message or ("Вложение" if item.media else ""),
        "date": item.date.isoformat() if item.date else None,
        "out": bool(item.out),
        "media": bool(item.media),
    } for item in reversed(items)])


class LocalOnlyMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        host = request.headers.get("host", "").split(":")[0].strip("[]").lower()
        if host not in {"127.0.0.1", "localhost"}:
            return HTMLResponse("Local access only", status_code=403)
        origin = request.headers.get("origin")
        if origin and (urlparse(origin).hostname or "").lower() not in {
            "127.0.0.1", "localhost"
        }:
            return HTMLResponse("Invalid origin", status_code=403)
        return await call_next(request)


@asynccontextmanager
async def lifespan(app):
    global state
    state = WebTelegram()
    await state.start()
    try:
        yield
    finally:
        await state.close()
        state = None


routes = [
    Route("/", index, methods=["GET"]),
    Route("/api/state", api_state, methods=["GET"]),
    Route("/api/auth/send-code", auth_send_code, methods=["POST"]),
    Route("/api/auth/verify-code", auth_verify_code, methods=["POST"]),
    Route("/api/auth/verify-password", auth_verify_password, methods=["POST"]),
    Route("/api/dialogs", api_dialogs, methods=["GET"]),
    Route("/api/chats/{chat_id}/messages", api_messages, methods=["GET"]),
    Route("/api/chats/{chat_id}/messages", api_send, methods=["POST"]),
    Route("/api/chats/{chat_id}/messages/{message_id}/edit", api_edit, methods=["POST"]),
    Route("/api/chats/{chat_id}/messages/{message_id}", api_delete, methods=["DELETE"]),
    Route("/api/chats/{chat_id}/messages/{message_id}/reaction", api_react, methods=["POST"]),
    Route("/api/chats/{chat_id}/messages/{message_id}/download", api_download, methods=["GET"]),
    Route("/api/chats/{chat_id}/messages/{message_id}/media", api_media, methods=["GET"]),
    Route("/api/chats/{chat_id}/avatar", api_chat_avatar, methods=["GET"]),
    Route("/api/profile/avatar", api_profile_avatar, methods=["GET"]),
    Route("/api/chats/{chat_id}/upload", api_upload, methods=["POST"]),
    Route("/api/chats/{chat_id}/read", api_read, methods=["POST"]),
    Route("/api/search", api_search, methods=["GET"]),
    Mount("/assets", app=StaticFiles(directory=str(WEB_DIR)), name="assets"),
]

app = Starlette(
    routes=routes,
    middleware=[Middleware(LocalOnlyMiddleware)],
    lifespan=lifespan,
)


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
