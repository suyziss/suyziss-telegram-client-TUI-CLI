from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Footer, Header, Input, Label, ListItem, ListView, RichLog, Static
from rich.text import Text
from telethon import events

from .commands import HELP


class SuyzissApp(App):
    TITLE = "Suyziss Telegram"
    SUB_TITLE = "MTProto • Termux ARM64"
    CSS = """
    Screen { background: #09090d; }
    #workspace { height: 1fr; }
    #sidebar { width: 34%; min-width: 22; border: round #63589f; }
    #chat-pane { width: 1fr; border: round #63589f; }
    #chat-title { height: 3; padding: 1 2; color: #f3e0f7; background: #171420; }
    #chat-log { height: 1fr; padding: 1; }
    #composer { dock: bottom; }
    #status { height: 1; color: #b998dd; padding-left: 1; }
    ListView { background: #0d0b12; }
    ListItem { padding: 0 1; }
    Input { border: tall #63589f; }
    """

    BINDINGS = [
        ("ctrl+r", "refresh_chats", "Refresh"),
        ("ctrl+q", "quit", "Quit"),
        ("f1", "show_help", "Help"),
    ]

    def __init__(self, telegram):
        super().__init__()
        self.telegram = telegram
        self.dialogs = []
        self.current_dialog = None

    def compose(self) -> ComposeResult:
        yield Header()
        with Horizontal(id="workspace"):
            with Vertical(id="sidebar"):
                yield Static("  CHATS", id="chat-title")
                yield ListView(id="chats")
            with Vertical(id="chat-pane"):
                yield Static("Выбери чат слева", id="active-chat")
                yield RichLog(id="chat-log", wrap=True, markup=False, highlight=False)
                yield Input(placeholder="Сообщение…  (Enter — отправить)", id="composer")
        yield Static("Подключение…", id="status")
        yield Footer()

    async def on_mount(self):
        self.telegram.client.add_event_handler(
            self.on_new_message, events.NewMessage(incoming=True)
        )
        self.query_one("#composer", Input).focus()
        await self.load_chats()

    async def on_new_message(self, event):
        if self.current_dialog is None:
            return
        if event.chat_id != self.current_dialog.id:
            return
        sender = await event.get_sender()
        sender_name = (
            getattr(sender, "username", None)
            or getattr(sender, "first_name", None)
            or str(event.sender_id or "Telegram")
        )
        body = event.raw_text or ("[медиа]" if event.message.media else "[событие]")
        log = self.query_one("#chat-log", RichLog)
        log.write(Text(f"{sender_name}  ·  #{event.message.id}\\n", style="bold #b998dd"))
        log.write(body)
        log.write("")
        self.set_status("Новое сообщение получено.")

    def set_status(self, value):
        self.query_one("#status", Static).update(value)

    async def load_chats(self):
        self.set_status("Загружаю диалоги…")
        try:
            self.dialogs = await self.telegram.dialogs(100)
            listing = self.query_one("#chats", ListView)
            await listing.clear()
            for dialog in self.dialogs:
                name = dialog.name or "Без названия"
                unread = f"  [{dialog.unread_count}]" if dialog.unread_count else ""
                await listing.append(ListItem(Label(f"{name}{unread}")))
            self.set_status(f"Диалогов: {len(self.dialogs)} • Ctrl+R обновить")
            if self.dialogs:
                listing.index = 0
                await self.load_dialog(0)
        except Exception as exc:
            self.set_status(f"Ошибка загрузки диалогов: {exc}")

    async def on_list_view_selected(self, event: ListView.Selected):
        index = event.list_view.index
        if index is not None:
            await self.load_dialog(index)

    async def load_dialog(self, index):
        if index < 0 or index >= len(self.dialogs):
            return
        self.current_dialog = self.dialogs[index]
        dialog = self.current_dialog
        title = dialog.name or "Чат"
        self.query_one("#active-chat", Static).update(
            Text(f"{title}  •  ID: {dialog.id}", style="bold #f3e0f7")
        )
        log = self.query_one("#chat-log", RichLog)
        log.clear()
        self.set_status(f"Загружаю историю: {title}")
        try:
            messages = await self.telegram.history(dialog.entity, 50)
            for message in reversed(messages):
                sender = str(message.sender_id or "service")
                body = message.message or ("[медиа]" if message.media else "[событие]")
                log.write(Text(f"{sender}  ·  #{message.id}\n", style="bold #b998dd"))
                log.write(body)
                log.write("")
            await self.telegram.mark_read(dialog.entity)
            self.set_status(f"{title} • {len(messages)} сообщений")
        except Exception as exc:
            log.write(Text(f"Не удалось загрузить историю: {exc}", style="bold red"))
            self.set_status("Ошибка загрузки истории")

    async def on_input_submitted(self, event: Input.Submitted):
        value = event.value.strip()
        event.input.value = ""
        if not value:
            return
        if value.startswith("/"):
            await self.run_slash_command(value[1:])
            return
        if self.current_dialog is None:
            self.set_status("Сначала выбери чат.")
            return
        try:
            sent = await self.telegram.send(self.current_dialog.entity, value)
            log = self.query_one("#chat-log", RichLog)
            log.write(Text(f"Вы  ·  #{sent.id}\n", style="bold #b998dd"))
            log.write(value)
            log.write("")
            self.set_status("Сообщение отправлено.")
        except Exception as exc:
            self.set_status(f"Ошибка отправки: {exc}")

    async def run_slash_command(self, command):
        parts = command.split(maxsplit=1)
        name = parts[0].lower() if parts else ""
        if name in ("help", "?"):
            log = self.query_one("#chat-log", RichLog)
            log.clear()
            log.write(HELP)
            self.set_status("Справка команд")
        elif name in ("refresh", "chats"):
            await self.load_chats()
        elif name == "read" and self.current_dialog is not None:
            await self.telegram.mark_read(self.current_dialog.entity)
            self.set_status("Чат отмечен прочитанным.")
        elif name == "profile":
            user = await self.telegram.profile()
            self.set_status(
                f"{user.first_name or ''} {user.last_name or ''} • "
                f"@{user.username or '—'} • ID {user.id}"
            )
        else:
            self.set_status("Команда не распознана. Введи /help.")

    def action_refresh_chats(self):
        self.run_worker(self.load_chats(), exclusive=True)

    def action_show_help(self):
        self.run_worker(self.run_slash_command("help"), exclusive=True)
