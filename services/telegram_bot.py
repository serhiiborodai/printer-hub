"""
Telegram bot: receive PDFs from chat, check allowed user IDs, print via print_manager.
Uses config from get_config() (JSON or .env).
"""
import logging
from pathlib import Path

from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

from config import get_config
from services.print_manager import print_pdf, save_incoming_pdf, get_printer_status

logger = logging.getLogger(__name__)


def _allowed(user_id: int) -> bool:
    cfg = get_config()
    return user_id in set(cfg["telegram"].get("allowed_ids") or [])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _allowed(update.effective_user.id):
        await update.message.reply_text("You do not have access to this bot.")
        return
    await update.message.reply_text(
        "Send a PDF here and I will print it.\n"
        "Commands: /status — printer status."
    )


async def status_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not _allowed(update.effective_user.id):
        await update.message.reply_text("Access denied.")
        return
    try:
        st = get_printer_status()
        detected = st.get("detected") or []
        if detected:
            msg = "Printer: " + ", ".join(d.get("name", "?") for d in detected)
        else:
            msg = "No printer detected. Connect USB printer."
        await update.message.reply_text(msg)
    except Exception as e:
        await update.message.reply_text(f"Error: {e}")


async def document_handler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    user_id = update.effective_user.id
    if not _allowed(user_id):
        await update.message.reply_text("You do not have access to print.")
        return
    doc = update.message.document
    if not doc:
        await update.message.reply_text("Send a file (document), not a photo.")
        return
    name = (doc.file_name or "file").lower()
    if not name.endswith(".pdf"):
        await update.message.reply_text("Only PDF accepted. Send a file with .pdf extension.")
        return
    fname = doc.file_name or "file.pdf"
    logger.info("PDF from user_id=%s: %s (%.1f KB)", user_id, fname, (doc.file_size or 0) / 1024)
    status_msg = await update.message.reply_text(f"Downloading {fname}…")
    try:
        file = await context.bot.get_file(doc.file_id)
        data = await file.download_as_bytearray()
    except Exception as e:
        logger.exception("download file")
        await status_msg.edit_text(f"Failed to download file: {e}")
        return
    path = save_incoming_pdf(bytes(data), prefix="tg")
    if not path:
        await status_msg.edit_text("Failed to save file.")
        return
    try:
        await status_msg.edit_text("Printing…")
        ok, msg = print_pdf(path, job_name=fname)
        if ok:
            logger.info("Printed: %s — %s", fname, msg)
            await status_msg.edit_text(f"Done: {msg}")
        else:
            logger.warning("Print error: %s — %s", fname, msg)
            await status_msg.edit_text(f"Print error: {msg}")
    except Exception as e:
        logger.exception("print error")
        await status_msg.edit_text(f"Error: {e}")
    finally:
        try:
            path.unlink(missing_ok=True)
        except Exception:
            pass


async def only_pdf_reply(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text("Only PDF accepted. Send a file with .pdf extension.")


def main() -> None:
    cfg = get_config()
    token = (cfg.get("telegram") or {}).get("token", "").strip()
    if not token:
        raise SystemExit("Set Telegram bot token in config (web UI or printer-hub.json).")
    allowed_ids = set(cfg["telegram"].get("allowed_ids") or [])
    if not allowed_ids:
        logger.warning("No allowed_ids in config — only /start will work until you add user IDs.")

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("status", status_cmd))
    app.add_handler(MessageHandler(filters.Document.PDF, document_handler))
    app.add_handler(MessageHandler(filters.Document.ALL, only_pdf_reply))

    if app.job_queue:
        async def notify_ready(context: ContextTypes.DEFAULT_TYPE) -> None:
            for uid in allowed_ids:
                try:
                    await context.bot.send_message(chat_id=uid, text="PrinterHub ready. Send PDF to print.")
                    logger.info("Sent ready to user %s", uid)
                except Exception as e:
                    logger.warning("Could not send ready to %s: %s", uid, e)
        app.job_queue.run_once(notify_ready, when=0)

    logger.info("Telegram bot started. Allowed user IDs: %s", allowed_ids)
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    logging.basicConfig(format="%(asctime)s [%(levelname)s] %(name)s: %(message)s", level=logging.INFO)
    main()
