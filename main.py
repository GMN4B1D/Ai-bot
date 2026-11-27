
import os
import io
import urllib.parse
import httpx

from telegram import Update
from telegram.constants import ChatAction
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

TOKEN = os.environ["9080128377:AAH7_FHBcwqj9abledu_2Qon0DAJC_kxwtc"]
API_KEY = os.environ["AQ.Ab8RN6IJbsWZlDMsOKAIjoc3j1Q4SElQ6celbUEOZ-bRCGmtQw"]

MODEL = "gemini-2.5-flash"

GEMINI_URL = (
    f"https://generativelanguage.googleapis.com/"
    f"v1beta/models/{MODEL}:generateContent"
)

SYSTEM = (
    "You are a helpful AI assistant. "
    "Reply in the language used by the user. "
    "For programming requests, provide clean working code."
)


async def ask_ai(prompt, history=None, system=SYSTEM):
    contents = list(history or [])
    contents.append({
        "role": "user",
        "parts": [{"text": prompt}]
    })

    body = {
        "system_instruction": {
            "parts": [{"text": system}]
        },
        "contents": contents
    }

    async with httpx.AsyncClient(timeout=90) as client:
        response = await client.post(
            GEMINI_URL,
            params={"key": API_KEY},
            json=body
        )

    if response.status_code != 200:
        return f"Gemini error: {response.text[:500]}"

    try:
        return response.json()["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError):
        return "Sorry! AI could not generate an answer."


async def send_long(update, message):
    for i in range(0, len(message), 4000):
        await update.message.reply_text(message[i:i + 4000])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 Welcome to My AI Bot!\n\n"
        "💬 Send a message to chat.\n\n"
        "/code - Generate code\n"
        "/pic - Generate an image\n"
        "/clear - Clear chat history\n"
        "/help - Show commands"
    )


async def help_cmd(update, context):
    await update.message.reply_text(
        "Available commands:\n\n"
        "/start - Start bot\n"
        "/code your prompt - Code generator\n"
        "/pic your prompt - Image generator\n"
        "/clear - Clear conversation"
    )


async def code_cmd(update, context):
    prompt = " ".join(context.args)

    if not prompt:
        await update.message.reply_text(
            "Example: /code Create a Python calculator"
        )
        return

    await update.message.chat.send_action(ChatAction.TYPING)

    answer = await ask_ai(
        prompt,
        system=(
            "You are an expert programmer. "
            "Provide complete, working code in Markdown. "
            "Add a short explanation."
        )
    )

    await send_long(update, answer)


async def pic_cmd(update, context):
    prompt = " ".join(context.args)

    if not prompt:
        await update.message.reply_text(
            "Example: /pic A futuristic purple robot"
        )
        return

    await update.message.chat.send_action(ChatAction.UPLOAD_PHOTO)

    url = (
        "https://image.pollinations.ai/prompt/"
        + urllib.parse.quote(prompt, safe="")
        + "?width=1024&height=1024&nologo=true"
    )

    try:
        async with httpx.AsyncClient(
            timeout=120,
            follow_redirects=True
        ) as client:
            response = await client.get(url)

        if (
            response.status_code == 200
            and response.headers.get("content-type", "").startswith("image/")
        ):
            await update.message.reply_photo(
                photo=io.BytesIO(response.content),
                caption=prompt[:1000]
            )
        else:
            await update.message.reply_text(
                "Image generation failed. Please try again."
            )

    except Exception:
        await update.message.reply_text(
            "Image service is unavailable. Try again later."
        )


async def clear_cmd(update, context):
    context.user_data["history"] = []
    await update.message.reply_text("✅ Chat history cleared!")


async def chat(update, context):
    await update.message.chat.send_action(ChatAction.TYPING)

    history = context.user_data.setdefault("history", [])
    prompt = update.message.text

    answer = await ask_ai(prompt, history)

    if answer.startswith("Gemini error:"):
        await send_long(update, answer)
        return

    history.extend([
        {"role": "user", "parts": [{"text": prompt}]},
        {"role": "model", "parts": [{"text": answer}]}
    ])

    context.user_data["history"] = history[-20:]

    await send_long(update, answer)


def main():
    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("code", code_cmd))
    app.add_handler(CommandHandler("pic", pic_cmd))
    app.add_handler(CommandHandler("clear", clear_cmd))

    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, chat)
    )

    print("AI Telegram Bot is running!")

    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
