import argparse
import asyncio

from prompt_toolkit import PromptSession
from prompt_toolkit.history import FileHistory
from rich.console import Console
from rich.panel import Panel

from .client import Telegram
from .commands import execute
from .config import APP_DIR

console = Console()


async def run_shell(tg):
    console.print(
        Panel.fit(
            "[bold #B998DD]SUYZISS TELEGRAM SHELL[/]\n"
            "[dim]MTProto • Termux ARM64[/]\n"
            "Введите [bold]help[/] для списка команд.",
            border_style="#63589F",
        )
    )
    session = PromptSession(
        history=FileHistory(str(APP_DIR / "command_history"))
    )
    while True:
        try:
            line = await session.prompt_async("suyziss> ")
        except (EOFError, KeyboardInterrupt):
            break
        try:
            if not await execute(tg, line):
                break
        except Exception as exc:
            console.print(f"[red]Ошибка:[/] {type(exc).__name__}: {exc}")


async def async_main():
    parser = argparse.ArgumentParser(
        prog="suyziss-tg",
        description="Suyziss Telegram — mobile GUI with optional TUI/CLI",
    )
    parser.add_argument(
        "command",
        nargs="?",
        default="gui",
        help="gui (по умолчанию), tui или команда CLI",
    )
    parser.add_argument("args", nargs=argparse.REMAINDER)
    parser.add_argument(
        "--shell",
        action="store_true",
        help="запустить интерактивную командную оболочку",
    )
    args = parser.parse_args()

    if args.command == "gui" and not args.shell:
        from .web_gui import run_gui
        await run_gui()
        return

    tg = Telegram()
    try:
        username = await tg.connect()
        console.print(f"[green]Подключено:[/] {username}")
        if args.shell:
            await run_shell(tg)
        elif args.command == "tui":
            from .tui import SuyzissApp
            app = SuyzissApp(tg)
            await app.run_async()
        else:
            await execute(tg, [args.command, *args.args])
    finally:
        await tg.close()


def main():
    try:
        asyncio.run(async_main())
    except KeyboardInterrupt:
        console.print("\n[yellow]Остановлено.[/]")
    except Exception as exc:
        console.print(f"[red]Ошибка запуска:[/] {type(exc).__name__}: {exc}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
