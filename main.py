
import os
import io
import logging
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

# ---------------- CONFIGURATION ----------------

TOKEN = os.environ["9080128377:AAFNSiDgHcpm1x6PTAtqD-4wyaqg3iaLVKM"]
GEMINI_API_KEY = os.environ["AQ.Ab8RN6IJbsWZlDMsOKAIjoc3j1Q4SElQ6celbUEOZ-bRCGmtQw"]

MODEL = "gemini-2.5-flash"

GEMINI_URL = (
    f"https://generativelanguage.googleapis.com/"
    f"v1beta/models/{MODEL}:generateContent"
)

WEBHOOK_PATH = "telegram-webhook"

BASE_URL = os.environ.get(
    "RENDER_EXTERNAL_URL",
    os.environ.get("WEBHOOK_URL", "")
).rstrip("/")

PORT = int(os.environ.get("PORT", "10000"))

if not BASE_URL:
    raise RuntimeError(
        "RENDER_EXTERNAL_URL or WEBHOOK_URL is missing."
    )

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SYSTEM = (
    "You are a helpful AI assistant. "
    "Reply in the user's language. "
    "For programming requests, provide clean, working code."
)


# ---------------- GEMINI AI ----------------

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
            params={"key": GEMINI_API_KEY},
            json=body
        )

    if response.status_code != 200:
        logger.error(
            "Gemini request failed: %s",
            response.status_code
        )
        return "AI service error. Please try again later."

    try:
        data = response.json()

        return (
            data["candidates"][0]
            ["content"]["parts"][0]["text"]
        )

    except (KeyError, IndexError, TypeError):
        return "Sorry! AI could not generate an answer."


# ---------------- LONG MESSAGE ----------------

async def send_long(update, message):

    for i in range(0, len(message), 4000):

        await update.message.reply_text(
            message[i:i + 4000]
        )


# ---------------- START ----------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    await update.message.reply_text(
        "👋 Welcome to My AI Bot!\n\n"
        "🤖 Powered by Gemini AI\n\n"
        "💬 Send any message to chat.\n\n"
        "Commands:\n"
        "/start - Start bot\n"
        "/chat - AI Chat\n"
        "/code - Code generator\n"
        "/pic - Image generator\n"
        "/clear - Clear chat history\n"
        "/help - Help"
    )


# ---------------- HELP ----------------

async def help_cmd(update, context):

    await update.message.reply_text(
        "🤖 AI BOT COMMANDS\n\n"
        "/start - Start bot\n"
        "/chat your message - AI chat\n"
        "/code your prompt - Generate code\n"
        "/pic your prompt - Generate image\n"
        "/clear - Clear conversation\n\n"
        "You can also send normal messages!"
    )


# ---------------- CODE GENERATOR ----------------

async def code_cmd(update, context):

    prompt = " ".join(context.args)

    if not prompt:
        await update.message.reply_text(
            "Example:\n/code Create a Python calculator"
        )
        return

    await update.message.chat.send_action(
        ChatAction.TYPING
    )

    answer = await ask_ai(
        prompt,
        system=(
            "You are an expert programmer. "
            "Provide complete, working code in Markdown "
            "code blocks. Explain the code briefly."
        )
    )

    await send_long(update, answer)


# ---------------- IMAGE GENERATOR ----------------

async def pic_cmd(update, context):

    prompt = " ".join(context.args)

    if not prompt:
        await update.message.reply_text(
            "Example:\n/pic A beautiful purple robot"
        )
        return

    await update.message.chat.send_action(
        ChatAction.UPLOAD_PHOTO
    )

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

        content_type = response.headers.get(
            "content-type", ""
        )

        if (
            response.status_code == 200
            and content_type.startswith("image/")
        ):

            await update.message.reply_photo(
                photo=io.BytesIO(response.content),
                caption=prompt[:1000]
            )

        else:

            await update.message.reply_text(
                "Image generation failed. Try again later."
            )

    except Exception as error:

        logger.error("Image generation failed: %s", error)

        await update.message.reply_text(
            "Image service is unavailable. Try again later."
        )


# ---------------- CLEAR HISTORY ----------------

async def clear_cmd(update, context):

    context.user_data["history"] = []

    await update.message.reply_text(
        "✅ Chat history cleared!"
    )


# ---------------- CHAT COMMAND ----------------

async def chat_cmd(update, context):

    prompt = " ".join(context.args)

    if not prompt:
        await update.message.reply_text(
            "Send a message or use /chat your question"
        )
        return

    await process_chat(update, context, prompt)


# ---------------- NORMAL CHAT ----------------

async def process_chat(update, context, prompt):

    await update.message.chat.send_action(
        ChatAction.TYPING
    )

    history = context.user_data.setdefault(
        "history", []
    )

    answer = await ask_ai(prompt, history)

    if answer.startswith("AI service error"):
        await send_long(update, answer)
        return

    history.extend([
        {
            "role": "user",
            "parts": [{"text": prompt}]
        },
        {
            "role": "model",
            "parts": [{"text": answer}]
        }
    ])

    context.user_data["history"] = history[-20:]

    await send_long(update, answer)


async def normal_chat(update, context):

    await process_chat(
        update,
        context,
        update.message.text
    )


# ---------------- ERROR HANDLER ----------------

async def error_handler(update, context):

    logger.error(
        "Telegram update failed",
        exc_info=context.error
    )


# ---------------- MAIN ----------------

def main():

    app = (
        ApplicationBuilder()
        .token(TOKEN)
        .build()
    )

    app.add_handler(
        CommandHandler("start", start)
    )

    app.add_handler(
        CommandHandler("help", help_cmd)
    )

    app.add_handler(
        CommandHandler("code", code_cmd)
    )

    app.add_handler(
        CommandHandler("pic", pic_cmd)
    )

    app.add_handler(
        CommandHandler("clear", clear_cmd)
    )

    app.add_handler(
        CommandHandler("chat", chat_cmd)
    )

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            normal_chat
        )
    )

    app.add_error_handler(error_handler)

    logger.info("Starting Telegram webhook...")

    app.run_webhook(
        listen="0.0.0.0",
        port=PORT,
        url_path=WEBHOOK_PATH,
        webhook_url=f"{BASE_URL}/{WEBHOOK_PATH}",
        drop_pending_updates=True,
    )


if __name__ == "__main__":
    main()
