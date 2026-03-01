"""
Configuration: loads from JSON on boot partition first, then falls back to .env.
Path: /boot/firmware/printer-hub.json or /boot/printer-hub.json
"""
import json
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

CONFIG_JSON_PATHS = [
    Path("/boot/firmware/printer-hub.json"),
    Path("/boot/printer-hub.json"),
    Path(__file__).resolve().parent / "printer-hub.json",
]

PRINTS_DIR = Path(os.environ.get("PRINTS_DIR", "/tmp/printer_hub_prints"))
PRINTS_DIR.mkdir(parents=True, exist_ok=True)


def _load_json_config() -> dict | None:
    for p in CONFIG_JSON_PATHS:
        if p.exists():
            try:
                return json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                pass
    return None


def _parse_allowed_ids(raw: str | list) -> set[int]:
    if isinstance(raw, list):
        return {int(x) for x in raw if isinstance(x, (int, str)) and str(x).isdigit()}
    if isinstance(raw, str):
        return {int(s.strip()) for s in raw.replace(" ", "").split(",") if s.strip().isdigit()}
    return set()


def get_config() -> dict:
    """Return merged config: JSON overrides .env."""
    cfg = _load_json_config() or {}
    wifi = cfg.get("wifi") or {}
    telegram = cfg.get("telegram") or {}
    whatsapp = cfg.get("whatsapp") or {}
    printer_cfg = cfg.get("printer") or {}

    # Telegram: env fallback
    TELEGRAM_BOT_TOKEN = telegram.get("token") or os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    raw_ids = telegram.get("allowed_ids") or os.environ.get("ALLOWED_USER_IDS", "")
    ALLOWED_USER_IDS = _parse_allowed_ids(raw_ids) if isinstance(raw_ids, (list, str)) else set()
    if isinstance(raw_ids, str) and not ALLOWED_USER_IDS:
        ALLOWED_USER_IDS = _parse_allowed_ids(raw_ids)

    # WhatsApp
    WHATSAPP_API_TOKEN = whatsapp.get("api_token") or os.environ.get("WHATSAPP_API_TOKEN", "").strip()
    WHATSAPP_PHONE_ID = whatsapp.get("phone_id") or os.environ.get("WHATSAPP_PHONE_ID", "").strip()
    raw_wa = whatsapp.get("allowed_numbers") or os.environ.get("WHATSAPP_ALLOWED_NUMBERS", "")
    WHATSAPP_ALLOWED = set()
    if isinstance(raw_wa, list):
        WHATSAPP_ALLOWED = {str(x).strip() for x in raw_wa}
    elif isinstance(raw_wa, str):
        WHATSAPP_ALLOWED = {s.strip() for s in raw_wa.replace(" ", "").split(",") if s.strip()}

    # Printer
    driver = printer_cfg.get("driver") or "auto"
    label_w = float(printer_cfg.get("label_width_mm", 101.6))
    label_h = float(printer_cfg.get("label_height_mm", 101.6))
    vid = printer_cfg.get("vid")
    pid = printer_cfg.get("pid")
    if isinstance(vid, str):
        vid = int(vid.replace("0x", ""), 16) if vid else None
    if isinstance(pid, str):
        pid = int(pid.replace("0x", ""), 16) if pid else None

    _vid_env = os.environ.get("ESCPOS_USB_VID", "").strip()
    _pid_env = os.environ.get("ESCPOS_USB_PID", "").strip()
    if _vid_env and _pid_env:
        try:
            vid = vid or int(_vid_env.replace("0x", ""), 16)
            pid = pid or int(_pid_env.replace("0x", ""), 16)
        except ValueError:
            pass

    return {
        "wifi": {"ssid": wifi.get("ssid") or "", "password": wifi.get("password") or ""},
        "telegram": {
            "token": TELEGRAM_BOT_TOKEN,
            "allowed_ids": list(ALLOWED_USER_IDS),
        },
        "whatsapp": {
            "api_token": WHATSAPP_API_TOKEN,
            "phone_id": WHATSAPP_PHONE_ID,
            "allowed_numbers": list(WHATSAPP_ALLOWED),
        },
        "printer": {
            "driver": driver,
            "label_width_mm": label_w,
            "label_height_mm": label_h,
            "vid": vid,
            "pid": pid,
        },
        "_raw": cfg,
    }


# Legacy single-load for backward compatibility
_cfg = get_config()
TELEGRAM_BOT_TOKEN = _cfg["telegram"]["token"]
ALLOWED_USER_IDS = set(_cfg["telegram"]["allowed_ids"])
PRINTER_NAME = os.environ.get("PRINTER_NAME", "").strip() or None
ESCPOS_USB_VID = _cfg["printer"].get("vid")
ESCPOS_USB_PID = _cfg["printer"].get("pid")


def save_config(cfg: dict) -> bool:
    """Save config to first writable JSON path (usually boot partition)."""
    for p in CONFIG_JSON_PATHS:
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
            return True
        except Exception:
            continue
    return False
