from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError
from .config import credentials, SESSION_PATH

class Telegram:
    def __init__(self):
        api_id, api_hash, self.phone = credentials()
        self.client = TelegramClient(str(SESSION_PATH), api_id, api_hash)

    async def connect(self):
        await self.client.connect()
        if not await self.client.is_user_authorized():
            phone = self.phone or input("Номер телефона (+996...): ").strip()
            await self.client.send_code_request(phone)
            code = input("Код из Telegram: ").strip()
            try:
                await self.client.sign_in(phone=phone, code=code)
            except SessionPasswordNeededError:
                password = input("Пароль двухэтапной проверки: ")
                await self.client.sign_in(password=password)
        me = await self.client.get_me()
        return getattr(me, "username", None) or str(me.id)

    async def close(self):
        await self.client.disconnect()

    async def resolve_chat(self, value):
        value = str(value).strip()
        if value.lstrip("-").isdigit():
            return await self.client.get_entity(int(value))
        try:
            return await self.client.get_entity(value)
        except Exception:
            dialogs = await self.client.get_dialogs(limit=500)
            matches = [
                d.entity for d in dialogs
                if value.casefold() in (d.name or "").casefold()
            ]
            if len(matches) == 1:
                return matches[0]
            if len(matches) > 1:
                names = [
                    getattr(x, "title", None) or getattr(x, "first_name", "?")
                    for x in matches[:10]
                ]
                raise ValueError("Несколько совпадений: " + ", ".join(names))
            raise ValueError(f"Чат не найден: {value}")

    async def dialogs(self, limit=40):
        return await self.client.get_dialogs(limit=limit)

    async def history(self, chat, limit=30):
        entity = await self.resolve_chat(chat)
        return await self.client.get_messages(entity, limit=limit)

    async def send(self, chat, message, reply_to=None):
        entity = await self.resolve_chat(chat)
        return await self.client.send_message(entity, message, reply_to=reply_to)

    async def edit(self, chat, message_id, message):
        entity = await self.resolve_chat(chat)
        return await self.client.edit_message(entity, int(message_id), message)

    async def delete(self, chat, message_id):
        entity = await self.resolve_chat(chat)
        return await self.client.delete_messages(entity, [int(message_id)])

    async def search(self, chat, query, limit=30):
        entity = await self.resolve_chat(chat)
        return await self.client.get_messages(entity, search=query, limit=limit)

    async def contacts(self):
        result = await self.client.get_contacts()
        return result.users

    async def upload(self, chat, path, caption=""):
        entity = await self.resolve_chat(chat)
        return await self.client.send_file(entity, path, caption=caption or None)

    async def download(self, chat, message_id, directory="."):
        entity = await self.resolve_chat(chat)
        msg = await self.client.get_messages(entity, ids=int(message_id))
        if not msg or not msg.media:
            raise ValueError("У сообщения нет медиафайла.")
        return await self.client.download_media(msg, file=directory)

    async def profile(self):
        return await self.client.get_me()
