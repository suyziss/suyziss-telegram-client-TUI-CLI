from pathlib import Path

from telethon import TelegramClient, functions, types
from telethon.errors import FloodWaitError, RPCError, SessionPasswordNeededError

from .config import credentials, SESSION_PATH


class Telegram:
    def __init__(self):
        api_id, api_hash, self.phone = credentials()
        self.client = TelegramClient(
            str(SESSION_PATH),
            api_id,
            api_hash,
            device_model="Suyziss Telegram CLI",
            system_version="Android / Termux ARM64",
            app_version="0.3.0",
        )

    async def connect(self):
        await self.client.connect()
        if not await self.client.is_user_authorized():
            phone = self.phone or input("Номер телефона (+996...): ").strip()
            sent = await self.client.send_code_request(phone)
            code = input("Код из Telegram: ").strip()
            try:
                await self.client.sign_in(
                    phone=phone,
                    code=code,
                    phone_code_hash=sent.phone_code_hash,
                )
            except SessionPasswordNeededError:
                password = input("Пароль двухэтапной проверки: ")
                await self.client.sign_in(password=password)

        session_file = Path(f"{SESSION_PATH}.session")
        if session_file.exists():
            try:
                session_file.chmod(0o600)
            except OSError:
                pass

        me = await self.client.get_me()
        return getattr(me, "username", None) or str(me.id)

    async def close(self):
        if self.client.is_connected():
            await self.client.disconnect()

    async def resolve_chat(self, value):
        if not isinstance(value, (str, int)):
            if hasattr(value, "id"):
                return value
            raise ValueError("Неизвестный тип адресата.")

        value = str(value).strip()
        if not value:
            raise ValueError("Не указан чат.")

        if value.lstrip("-").isdigit():
            return await self.client.get_entity(int(value))

        try:
            return await self.client.get_entity(value)
        except FloodWaitError:
            raise
        except (ValueError, TypeError, RPCError):
            # Invalid usernames and title-like input fall back to cached dialogs.
            pass

        dialogs = await self.client.get_dialogs(limit=1000)
        matches = [
            dialog.entity
            for dialog in dialogs
            if value.casefold() in (dialog.name or "").casefold()
        ]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            names = [
                dialog.name or str(getattr(dialog.entity, "id", "?"))
                for dialog in dialogs
                if dialog.entity in matches
            ]
            raise ValueError(
                "Найдено несколько чатов: " + ", ".join(names[:10])
            )
        raise ValueError(f"Чат не найден: {value}")

    async def dialogs(self, limit=40):
        return await self.client.get_dialogs(limit=max(1, min(limit, 200)))

    async def history(self, chat, limit=30):
        entity = await self.resolve_chat(chat)
        return await self.client.get_messages(entity, limit=max(1, min(limit, 100)))

    async def send(self, chat, message, reply_to=None):
        entity = await self.resolve_chat(chat)
        return await self.client.send_message(
            entity, message, reply_to=reply_to
        )

    async def edit(self, chat, message_id, message):
        entity = await self.resolve_chat(chat)
        return await self.client.edit_message(entity, int(message_id), message)

    async def delete(self, chat, message_id, revoke=True):
        entity = await self.resolve_chat(chat)
        return await self.client.delete_messages(
            entity, [int(message_id)], revoke=revoke
        )

    async def search(self, chat, query, limit=30):
        entity = await self.resolve_chat(chat)
        return await self.client.get_messages(
            entity, search=query, limit=max(1, min(limit, 100))
        )

    async def contacts(self):
        result = await self.client.get_contacts()
        return result.users

    async def upload(self, chat, path, caption=""):
        file_path = Path(path).expanduser()
        if not file_path.is_file():
            raise FileNotFoundError(f"Файл не найден: {file_path}")
        entity = await self.resolve_chat(chat)
        return await self.client.send_file(
            entity, str(file_path), caption=caption or None
        )

    async def download(self, chat, message_id, directory="."):
        entity = await self.resolve_chat(chat)
        message = await self.client.get_messages(entity, ids=int(message_id))
        if not message or not message.media:
            raise ValueError("У сообщения нет медиафайла.")
        target = Path(directory).expanduser()
        target.mkdir(parents=True, exist_ok=True)
        return await self.client.download_media(message, file=str(target))

    async def forward(self, source, message_id, destination):
        source_entity = await self.resolve_chat(source)
        destination_entity = await self.resolve_chat(destination)
        return await self.client.forward_messages(
            destination_entity, int(message_id), source_entity
        )

    async def pin(self, chat, message_id, notify=False):
        entity = await self.resolve_chat(chat)
        return await self.client.pin_message(
            entity, int(message_id), notify=notify
        )

    async def unpin(self, chat, message_id):
        entity = await self.resolve_chat(chat)
        return await self.client.unpin_message(entity, int(message_id))

    async def mark_read(self, chat):
        entity = await self.resolve_chat(chat)
        return await self.client.send_read_acknowledge(entity)

    async def react(self, chat, message_id, emoji):
        entity = await self.resolve_chat(chat)
        reaction = types.ReactionEmoji(emoticon=emoji)
        request = functions.messages.SendReactionRequest(
            peer=entity,
            msg_id=int(message_id),
            reaction=[reaction],
        )
        return await self.client(request)

    async def message_info(self, chat, message_id):
        entity = await self.resolve_chat(chat)
        message = await self.client.get_messages(entity, ids=int(message_id))
        if not message:
            raise ValueError("Сообщение не найдено.")
        return message

    async def profile(self):
        return await self.client.get_me()
