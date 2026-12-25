from rich.console import Console
from rich.table import Table
from rich.panel import Panel

console = Console()

HELP = """
[bold #B998DD]Команды Suyziss Telegram[/]
  chats [limit]                         список диалогов
  history <chat> [limit]                история сообщений
  send <chat> <message>                 отправить сообщение
  reply <chat> <message_id> <message>   ответить на сообщение
  edit <chat> <message_id> <message>    изменить своё сообщение
  delete <chat> <message_id>            удалить сообщение
  search <chat> <query>                 поиск в чате
  contacts                              контакты
  profile                               профиль аккаунта
  upload <chat> <file> [caption]        отправить файл
  download <chat> <message_id> [dir]    скачать медиа
  logout                                выйти из аккаунта на этом устройстве
  help                                  справка
  exit                                  выход
"""

def show_chats(dialogs):
    table = Table("ID", "Название", "Тип", "Непрочитано")
    for d in dialogs:
        entity = d.entity
        kind = (
            "channel/group"
            if getattr(entity, "broadcast", False) or getattr(entity, "megagroup", False)
            else "user"
        )
        table.add_row(
            str(getattr(entity, "id", "")),
            d.name or "Без названия",
            kind,
            str(d.unread_count),
        )
    console.print(table)

def show_messages(messages):
    for message in reversed(messages):
        sender = str(message.sender_id or "unknown")
        body = message.message or (
            "[медиа]" if message.media else "[служебное сообщение]"
        )
        console.print(
            Panel(body, title=f"#{message.id} • {sender}", border_style="#63589F")
        )

async def execute(tg, raw):
    import shlex
    try:
        parts = shlex.split(raw.strip())
    except ValueError as exc:
        console.print(f"[red]Ошибка кавычек:[/] {exc}")
        return True

    if not parts:
        return True

    cmd = parts[0].lower()
    if cmd in ("exit", "quit"):
        return False
    if cmd == "help":
        console.print(HELP)
    elif cmd == "chats":
        show_chats(await tg.dialogs(int(parts[1]) if len(parts) > 1 else 40))
    elif cmd == "history" and len(parts) >= 2:
        show_messages(await tg.history(parts[1], int(parts[2]) if len(parts) > 2 else 30))
    elif cmd in ("send", "reply", "edit", "delete", "search", "upload", "download"):
        await execute_message_command(tg, parts)
    elif cmd == "contacts":
        for user in await tg.contacts():
            name = " ".join(x for x in [user.first_name, user.last_name] if x)
            console.print(f"{user.id}  {name}  @{user.username or ''}")
    elif cmd == "profile":
        user = await tg.profile()
        console.print(Panel(
            f"{user.first_name or ''} {user.last_name or ''}\n"
            f"ID: {user.id}\nUsername: @{user.username or '—'}\n"
            f"Phone: {user.phone or '—'}",
            title="Профиль",
        ))
    elif cmd == "logout":
        await tg.client.log_out()
        console.print("[yellow]Сессия завершена на этом устройстве.[/]")
        return False
    else:
        console.print("[red]Неизвестная команда. Введи help.[/]")
    return True

async def execute_message_command(tg, tokens):
    cmd = tokens[0]
    if cmd == "send" and len(tokens) >= 3:
        message = " ".join(tokens[2:])
        result = await tg.send(tokens[1], message)
        console.print(f"Отправлено: #{result.id}")
    elif cmd == "reply" and len(tokens) >= 4:
        message = " ".join(tokens[3:])
        result = await tg.send(tokens[1], message, int(tokens[2]))
        console.print(f"Ответ отправлен: #{result.id}")
    elif cmd == "edit" and len(tokens) >= 4:
        message = " ".join(tokens[3:])
        await tg.edit(tokens[1], tokens[2], message)
        console.print("[green]Изменено.[/]")
    elif cmd == "delete" and len(tokens) >= 3:
        await tg.delete(tokens[1], tokens[2])
        console.print("[green]Удалено (если разрешено Telegram).[/]")
    elif cmd == "search" and len(tokens) >= 3:
        query = " ".join(tokens[2:])
        show_messages(await tg.search(tokens[1], query))
    elif cmd == "upload" and len(tokens) >= 3:
        caption = " ".join(tokens[3:]) if len(tokens) > 3 else ""
        result = await tg.upload(tokens[1], tokens[2], caption)
        console.print(f"Файл отправлен: #{result.id}")
    elif cmd == "download" and len(tokens) >= 3:
        directory = tokens[3] if len(tokens) > 3 else "."
        path = await tg.download(tokens[1], tokens[2], directory)
        console.print(f"[green]Сохранено:[/] {path}")
    else:
        console.print("[yellow]Неверный формат команды. Введи help.[/]")
