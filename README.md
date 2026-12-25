# Suyziss Telegram — Termux ARM64

Suyziss Telegram is a Telegram MTProto client for Termux. Version 0.4.0 introduces a mobile-first browser GUI while retaining the optional terminal UI and CLI.

## Architecture

- **Telegram engine:** Telethon / MTProto.
- **GUI backend:** Starlette + Uvicorn, running locally in Termux.
- **Mobile interface:** responsive HTML, CSS and JavaScript, styled after the familiar Telegram mobile layout.
- **Local address:** `http://127.0.0.1:8765`.
- **Session storage:** `~/.suyziss-telegram/`.

The GUI is served only on loopback (127.0.0.1). It is not exposed to the Wi-Fi/LAN network. Keep the Termux server running while using the browser interface. This is a local browser-based mobile interface, not an APK or native Android application.

## Install

```bash
pkg update && pkg upgrade
pkg install python git
git clone https://github.com/suyziss/suyziss-telegram-client-TUI-CLI.git
cd suyziss-telegram-client-TUI-CLI
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
nano .env
```

Set your Telegram API ID and API Hash in `.env`:

```env
TG_API_ID=your_api_id
TG_API_HASH=your_api_hash
# Optional:
TG_PHONE=+996...
```

Do not share or commit `.env`, `*.session`, or session journals. The account session is stored under `~/.suyziss-telegram/`.

## Launch the mobile GUI

```bash
python -m suyziss_tg
```

Open this address in the Android browser if it does not open automatically:

```text
http://127.0.0.1:8765
```

The first launch presents the Telegram login flow in the browser, including the login code and optional two-step verification password.

## GUI features in this migration baseline

- Mobile chat list with local filtering and unread counters.
- Chat history and five-second refresh while a conversation is open.
- Send messages and reply to a message.
- Edit and delete your own messages where Telegram permits it.
- Send emoji reactions.
- Upload files up to 50 MB and download message attachments.
- Search messages in the active chat.
- Mark chats as read.
- Profile screen and account details.

The GUI is an initial functional migration baseline. It is not yet feature-complete with the official Telegram client. Group/channel administration, albums, stickers, voice messages, calls, push notifications, advanced settings, and the Suyziss plugin SDK are not implemented in this baseline.

## Optional terminal modes

Terminal UI:

```bash
python -m suyziss_tg tui
```

Interactive shell:

```bash
python -m suyziss_tg --shell
```

Direct CLI examples:

```bash
python -m suyziss_tg chats 50
python -m suyziss_tg history @channel 25
python -m suyziss_tg send @username "Hello from Suyziss Telegram"
```

## Security notes

- The web server binds to `127.0.0.1` only.
- API credentials belong in the local `.env` file.
- Never share `.env`, `*.session`, or session journals.
- Treat the Telethon session file like an account password.
- Telegram permissions, privacy settings, and rate limits still apply.

## Validation status

The GUI code has been added to the development branch. It has not yet been verified on a physical Android/Termux device or against a real Telegram account. Do not treat this migration baseline as a tested release.
