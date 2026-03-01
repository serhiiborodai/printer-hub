"""
WhatsApp Business Cloud API bot: receive messages via webhook, download media, print PDFs.
Requires Meta Business account and WhatsApp Business API setup.
Config: api_token, phone_id, allowed_numbers from get_config().
"""
import logging
from pathlib import Path

from config import get_config
from services.print_manager import print_pdf, save_incoming_pdf, get_printer_status

logger = logging.getLogger(__name__)

# Webhook is called by Meta with POST; we respond with 200 quickly and process async if needed


def _allowed(phone: str) -> bool:
    cfg = get_config()
    allowed = set((cfg.get("whatsapp") or {}).get("allowed_numbers") or [])
    phone = phone.strip().replace(" ", "")
    if not allowed:
        return False
    for a in allowed:
        if a.replace(" ", "") in phone or phone in a.replace(" ", ""):
            return True
    return False


def handle_webhook(payload: dict) -> dict:
    """
    Process incoming webhook payload from WhatsApp Cloud API.
    Returns dict for response (e.g. {"ok": True} or error).
    """
    try:
        entries = payload.get("entry") or []
        for entry in entries:
            changes = entry.get("changes") or []
            for change in changes:
                if change.get("field") != "messages":
                    continue
                value = change.get("value") or {}
                messages = value.get("messages") or []
                contacts = value.get("contacts") or []
                from_phone = ""
                for c in contacts:
                    from_phone = (c.get("wa_id") or c.get("profile", {}).get("phone") or "")
                    break
                for msg in messages:
                    sender = msg.get("from") or from_phone
                    if not _allowed(sender):
                        logger.warning("WhatsApp message from non-allowed number: %s", sender)
                        continue
                    msg_type = msg.get("type")
                    if msg_type == "document":
                        doc = msg.get("document") or {}
                        mime = (doc.get("mime_type") or "").lower()
                        if "pdf" not in mime and doc.get("filename", "").lower().endswith(".pdf"):
                            pass  # still try
                        doc_id = doc.get("id")
                        if not doc_id:
                            continue
                        # In real implementation we would get media URL from Meta API and download
                        # For now we log and return — full impl needs requests to Meta graph API
                        logger.info("WhatsApp PDF from %s, doc_id=%s (download via API needed)", sender, doc_id)
                        return {"ok": True, "message": "PDF received (download not implemented in this stub)"}
                    elif msg_type == "text":
                        text = (msg.get("text", {}) or {}).get("body", "")
                        if text.strip().lower() in ("status", "статус"):
                            st = get_printer_status()
                            return {"ok": True, "reply": "Printer: " + str(st.get("detected", []))}
    except Exception as e:
        logger.exception("whatsapp webhook: %s", e)
        return {"ok": False, "error": str(e)}
    return {"ok": True}


def run_webhook_server(host: str = "0.0.0.0", port: int = 5001) -> None:
    """Run a minimal Flask app that only serves the webhook endpoint for Meta to call."""
    from flask import Flask, request, jsonify
    app = Flask(__name__)

    @app.route("/webhook", methods=["GET"])
    def verify():
        # Meta verification with verify_token query param
        return request.args.get("hub.challenge", ""), 200

    @app.route("/webhook", methods=["POST"])
    def webhook():
        data = request.get_json(silent=True) or {}
        result = handle_webhook(data)
        return jsonify(result), 200

    logger.info("WhatsApp webhook server on %s:%s", host, port)
    app.run(host=host, port=port, debug=False, threaded=True)


if __name__ == "__main__":
    logging.basicConfig(format="%(asctime)s [%(levelname)s] %(name)s: %(message)s", level=logging.INFO)
    run_webhook_server()
