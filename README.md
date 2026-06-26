# Telegram Bot

A smart Telegram bot that answers questions by searching the internet, supports multiple languages (Persian, English, Arabic), and sends relevant images on request.

## Features

- 🔍 Web search answers via DuckDuckGo
- 🖼 Image search on request
- 🌍 Supports English, Persian (فارسی), and Arabic (عربي)
- 💬 Responds to "Who created you?" with creator info
- ⚡ Fast and lightweight

## Setup

1. Set `TELEGRAM_BOT_TOKEN` as an environment variable (already done via Replit Secrets).
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the bot:
   ```bash
   python bot.py
   ```

## Commands

| Command | Description |
|---------|-------------|
| `/start` | Welcome message and feature overview |

## Usage

- **Ask anything**: Type any question and the bot searches the internet.
- **Request images**: Include words like "photo", "image", "عکس", "صورة" in your message.
- **Who created you?**: The bot will tell you it was created by Sayed Mahdi Hedayati.
