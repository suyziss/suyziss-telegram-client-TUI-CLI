# Suyziss Telegram — Termux ARM64

Hybrid Telegram client: interactive terminal mode (TUI-style command shell) and direct CLI commands. Built on Telegram MTProto through Telethon.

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
Do not share or commit `.env` or the account session file. The session is stored
under `~/.suyziss-telegram/`.

## Run

Interactive command mode:

```bash
python -m suyziss_tg
```

Direct commands (quotes are preserved by the shell):

```bash
python -m suyziss_tg chats 50
python -m suyziss_tg history @channel 25
python -m suyziss_tg send @username "Hello from Suyziss Telegram"
python -m suyziss_tg search @channel "release notes"
python -m suyziss_tg upload @username "/sdcard/Download/photo.jpg" "Photo"
python -m suyziss_tg download @channel 123 ~/storage/downloads
```

## Commands

| Command | Description |
|---|---|
| `chats [limit]` | List dialogs |
| `history <chat> [limit]` | Read recent messages |
| `send <chat> <message>` | Send a message |
| `reply <chat> <id> <message>` | Reply to a message |
| `edit <chat> <id> <message>` | Edit a message |
| `delete <chat> <id>` | Delete a message where permitted |
| `search <chat> <query>` | Search messages |
| `forward <source> <id> <destination>` | Forward a message |
| `pin <chat> <id>` / `unpin <chat> <id>` | Pin or unpin |
| `react <chat> <id> <emoji>` | Send a reaction |
| `read <chat>` | Mark a chat as read |
| `info <chat> <id>` | Show message metadata |
| `contacts`, `profile` | Account information |
| `upload`, `download` | Transfer media/files |
| `logout`, `help`, `exit` | Session and application controls |

Inside interactive mode, quote multi-word text and file paths.

## Security

- API credentials belong only in the local `.env` file.
- Never upload `.env`, `*.session`, or session journals to GitHub.
- Treat the session file like an account password.
- Telegram's server permissions, privacy settings, and API limits still apply.

## Status

Version 0.2.0 development update. This remains a terminal-based client, not an official Telegram GUI replacement. The command set is growing; real-account integration tests on Termux are still required. Features not listed above are not claimed as implemented.
