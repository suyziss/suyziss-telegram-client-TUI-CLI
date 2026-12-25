# Suyziss Telegram — Termux ARM64

Hybrid Telegram client foundation: interactive terminal UI + CLI commands.
Uses Telegram MTProto through Telethon.

## Termux installation

```bash
pkg update && pkg upgrade
pkg install python clang rust libffi openssl
python -m pip install --upgrade pip
git clone https://github.com/suyziss/suyziss-telegram-client-TUI-CLI.git
cd suyziss-telegram-client-TUI-CLI
pip install -r requirements.txt
cp .env.example .env
nano .env
```

Create API credentials through Telegram's official developer portal and put
`TG_API_ID` and `TG_API_HASH` in `.env`. Keep these credentials and the
generated session file private. Never commit `.env` or `*.session`.

## First login and start

```bash
python -m suyziss_tg
```

The first run requests your phone number, login code, and (if enabled)
two-step verification password.

## Interactive commands

- `chats [limit]`
- `history <chat> [limit]`
- `send <chat> <message>`
- `reply <chat> <message_id> <message>`
- `edit <chat> <message_id> <message>`
- `delete <chat> <message_id>`
- `search <chat> <query>`
- `contacts`
- `profile`
- `download <chat> <message_id> [directory]`
- `upload <chat> <file_path> [caption]`
- `logout`, `help`, `exit`

Chat references can be numeric IDs, usernames, or a unique fragment of a
visible dialog title.

## Direct CLI examples

```bash
python -m suyziss_tg chats
python -m suyziss_tg history @somechannel 30
python -m suyziss_tg send @someuser "Hello from Suyziss Telegram"
python -m suyziss_tg search @somechannel "release notes"
python -m suyziss_tg download @somechat 123
```

## Project status

Version 0.1.0 is an initial runnable foundation. Implemented: MTProto login,
dialogs, history, send/reply/edit/delete, search, contacts, profile, media
upload/download, and interactive command mode.

Planned: richer terminal chat navigation, forwarding, albums, reactions,
pinned messages, forum topics, drafts, inline buttons, background
notifications, multi-account profiles, and automated tests.

Telegram permissions and API restrictions apply.
