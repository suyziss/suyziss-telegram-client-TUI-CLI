# Suyziss Telegram — Termux ARM64

Hybrid Telegram client with a keyboard-driven terminal UI (TUI) and direct CLI commands. Built on Telegram MTProto through Telethon.

## Requirements

- Termux on Android (ARM64 supported)
- Python 3.10+
- Telegram API ID and API Hash from Telegram's official developer portal

## Install

```bash
pkg update && pkg upgrade
pkg install python clang rust libffi openssl git
git clone https://github.com/suyziss/suyziss-telegram-client-TUI-CLI.git
cd suyziss-telegram-client-TUI-CLI
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
nano .env
```

Set `TG_API_ID` and `TG_API_HASH` in `.env`. Optionally set `TG_PHONE`.
Never share or commit `.env`, `*.session`, or session journals. The account
session is stored under `~/.suyziss-telegram/`.

## Run the TUI

```bash
python -m suyziss_tg
```

- Select chats with the arrow keys.
- Enter opens the selected chat.
- Type a message and press Enter to send.
- `/help` shows TUI commands.
- `/refresh` reloads dialogs.
- `/read` marks the active chat as read.
- `/history [limit]`, `/search <query>`
- `/reply <id> <text>`, `/edit <id> <text>`, `/delete <id>`
- `/pin <id>`, `/unpin <id>`, `/react <id> <emoji>`
- `/upload <path> [caption]`, `/download <id> [directory]`
- `/forward <id> <destination>`, `/contacts`, `/profile`
- Ctrl+R refreshes chats; Ctrl+Q quits.

## Run the interactive shell

```bash
python -m suyziss_tg --shell
```

## Direct CLI commands

```bash
python -m suyziss_tg chats 50
python -m suyziss_tg history @channel 25
python -m suyziss_tg send @username "Hello from Suyziss Telegram"
python -m suyziss_tg search @channel "release notes"
python -m suyziss_tg upload @username "/sdcard/Download/photo.jpg" "Photo"
python -m suyziss_tg download @channel 123 ~/storage/downloads
```

## Supported commands

| Command | Description |
|---|---|
| `chats [limit]` | List dialogs |
| `history <chat> [limit]` | Read recent messages |
| `send <chat> <message>` | Send a message |
| `reply <chat> <id> <message>` | Reply |
| `edit <chat> <id> <message>` | Edit a message |
| `delete <chat> <id>` | Delete where permitted |
| `search <chat> <query>` | Search messages |
| `forward <source> <id> <destination>` | Forward |
| `pin <chat> <id>` / `unpin <chat> <id>` | Pin or unpin |
| `react <chat> <id> <emoji>` | React |
| `read <chat>` | Mark chat read |
| `info <chat> <id>` | Message metadata |
| `contacts`, `profile` | Account information |
| `upload`, `download` | File transfer |
| `logout`, `help`, `exit` | Session controls |

## Security

- Keep API credentials in the local `.env` file only.
- Never commit `.env`, `*.session`, or session journals.
- Treat the session file like an account password.
- Telegram server permissions, privacy settings, and API limits apply.

## Status

Development version 0.3.0. TUI navigation, chat history display, message
composition, and CLI operations are implemented. This is not an official
Telegram GUI replacement. Full real-account integration testing on Termux
is still required; features not listed above are not claimed as implemented.
