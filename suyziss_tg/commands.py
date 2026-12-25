import shlex

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()

HELP = """
[bold #B998DD]SUYZISS TELEGRAM — COMMANDS[/]
  chats [limit]                              список диалогов
  history <chat> [limit]                     история сообщений
  send <chat> <message>                      отправить сообщение
  reply <chat> <message_id> <message>        ответить на сообщение
  edit <chat> <message_id> <message>         изменить своё сообщение
  delete <chat> <message_id>                 удалить сообщение
  search <chat> <query>                      поиск в чате
  forward <source> <message_id> <destination> переслать сообщение
  pin <chat> <message_id>                    закрепить сообщение
  unpin <chat> <message_id>                  открепить сообщение
  react <chat> <message_id> <emoji>          поставить реакцию
  read <chat>                                отметить чат прочитанным
  info <chat> <message_id>                   сведения о сообщении
  contacts                                   контакты
  profile                                    профиль аккаунта
  upload <chat> <file> [caption]             отправить файл
  download <chat> <message_id> [directory]   скачать медиа
  logout                                     завершить Telegram-сессию
  help                                       справка
  exit                                       выход

Совет: заключай фразы и пути с пробелами в кавычки.
"""


def show_chats(dialogs):
    table = Table("ID", "Название", "Тип", "Непрочитано")
    for dialog in dialogs:
        entity = dialog.entity
        if getattr(entity, "broadcast", False):
            kind = "канал"
        elif getattr(entity, "megagroup", False):
            kind = "супергруппа"
        else:
            kind = "личный/группа"
        table.add_row(
            str(getattr(entity, "id", "")),
            dialog.name or "Без названия",
            kind,
            str(dialog.unread_count),
        )
    console.print(table)


def show_messages(messages):
    for message in reversed(messages):
        sender = str(message.sender_id or "unknown")
        body = message.message or (
            "[медиа]" if message.media else "[служебное сообщение]"
        )
        console.print(
            Panel(
                body,
                title=f"#{message.id} • {sender}",
                subtitle=str(message.date),
                border_style="#63589F",
            )
        )


def _message_text(tokens, start):
    return " ".join(tokens[start:]).strip()


async def execute(tg, raw_or_tokens):
    if isinstance(raw_or_tokens, str):
        try:
            tokens = shlex.split(raw_or_tokens.strip())
        except ValueError as exc:
            console.print(f"[red]Ошибка кавычек:[/] {exc}")
            return True
    else:
        tokens = list(raw_or_tokens)

    if not tokens:
        return True

    cmd = tokens[0].lower()
    if cmd in ("exit", "quit"):
        return False
    if cmd == "help":
        console.print(HELP)
    elif cmd == "chats":
        show_chats(await tg.dialogs(int(tokens[1]) if len(tokens) > 1 else 40))
    elif cmd == "history" and len(tokens) >= 2:
        limit = int(tokens[2]) if len(tokens) > 2 else 30
        show_messages(await tg.history(tokens[1], limit))
    elif cmd in {
        "send", "reply", "edit", "delete", "search", "upload",
        "download", "forward", "pin", "unpin", "react", "read", "info",
    }:
        await execute_message_command(tg, tokens)
    elif cmd == "contacts":
        for user in await tg.contacts():
            name = " ".join(
                item for item in [user.first_name, user.last_name] if item
            )
            console.print(f"{user.id}  {name}  @{user.username or ''}")
    elif cmd == "profile":
        user = await tg.profile()
        console.print(
            Panel(
                f"{user.first_name or ''} {user.last_name or ''}\n"
                f"ID: {user.id}\n"
                f"Username: @{user.username or '—'}\n"
                f"Phone: {user.phone or '—'}",
                title="Профиль",
            )
        )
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
        result = await tg.send(tokens[1], _message_text(tokens, 2))
        console.print(f"[green]Отправлено:[/] #{result.id}")

    elif cmd == "reply" and len(tokens) >= 4:
        result = await tg.send(
            tokens[1], _message_text(tokens, 3), int(tokens[2])
        )
        console.print(f"[green]Ответ отправлен:[/] #{result.id}")

    elif cmd == "edit" and len(tokens) >= 4:
        await tg.edit(tokens[1], tokens[2], _message_text(tokens, 3))
        console.print("[green]Сообщение изменено.[/]")

    elif cmd == "delete" and len(tokens) == 3:
        await tg.delete(tokens[1], tokens[2])
        console.print("[green]Запрос на удаление выполнен.[/]")

    elif cmd == "search" and len(tokens) >= 3:
        show_messages(await tg.search(tokens[1], _message_text(tokens, 2)))

    elif cmd == "upload" and len(tokens) >= 3:
        result = await tg.upload(
            tokens[1],
            tokens[2],
            _message_text(tokens, 3) if len(tokens) > 3 else "",
        )
        console.print(f"[green]Файл отправлен:[/] #{result.id}")

    elif cmd == "download" and len(tokens) >= 3:
        directory = tokens[3] if len(tokens) > 3 else "."
        path = await tg.download(tokens[1], tokens[2], directory)
        console.print(f"[green]Сохранено:[/] {path}")

    elif cmd == "forward" and len(tokens) == 4:
        result = await tg.forward(tokens[1], tokens[2], tokens[3])
        console.print("[green]Пересылка выполнена.[/]")

    elif cmd == "pin" and len(tokens) == 3:
        await tg.pin(tokens[1], tokens[2])
        console.print("[green]Сообщение закреплено, если разрешено.[/]")

    elif cmd == "unpin" and len(tokens) == 3:
        await tg.unpin(tokens[1], tokens[2])
        console.print("[green]Сообщение откреплено.[/]")

    elif cmd == "react" and len(tokens) == 4:
        await tg.react(tokens[1], tokens[2], tokens[3])
        console.print("[green]Реакция отправлена.[/]")

    elif cmd == "read" and len(tokens) == 2:
        await tg.mark_read(tokens[1])
        console.print("[green]Чат отмечен прочитанным.[/]")

    elif cmd == "info" and len(tokens) == 3:
        message = await tg.message_info(tokens[1], tokens[2])
        console.print(
            Panel(
                f"ID: {message.id}\n"
                f"Отправитель: {message.sender_id}\n"
                f"Дата: {message.date}\n"
                f"Изменено: {message.edit_date or 'нет'}\n"
                f"Ответ на: {message.reply_to_msg_id or 'нет'}\n"
                f"Медиа: {'да' if message.media else 'нет'}\n\n"
                f"{message.message or '[без текста]'}",
                title="Информация о сообщении",
                border_style="#63589F",
            )
        )

    else:
        console.print("[yellow]Неверный формат команды. Введи help.[/]")
