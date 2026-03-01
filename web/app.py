"""
Captive portal web app: configure WiFi, Telegram, WhatsApp, printer.
Served when Pi is in AP mode. Port 80.
"""
import json
import sys
from pathlib import Path

# Allow imports from project root when run as script
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import logging
from pathlib import Path

from flask import Flask, jsonify, render_template, request

app = Flask(__name__, template_folder="templates", static_folder="static")
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB

CONFIG_PATHS = [
    Path("/boot/firmware/printer-hub.json"),
    Path("/boot/printer-hub.json"),
]

logger = logging.getLogger(__name__)


def _config_path() -> Path | None:
    for p in CONFIG_PATHS:
        if p.exists():
            return p
    for p in CONFIG_PATHS:
        try:
            p.parent.mkdir(parents=True, exist_ok=True)
            return p
        except Exception:
            continue
    return None


def load_config() -> dict:
    p = _config_path()
    if not p:
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_config(cfg: dict) -> bool:
    p = _config_path()
    if not p:
        return False
    try:
        p.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
        return True
    except Exception as e:
        logger.exception("save_config: %s", e)
        return False


@app.route("/")
def index():
    return render_template("index.html", config=load_config())


@app.route("/api/status")
def api_status():
    try:
        from services import print_manager
        printer = print_manager.get_printer_status()
    except Exception as e:
        printer = {"error": str(e)}
    try:
        from services import wifi_manager
        get_current_ssid = wifi_manager.get_current_ssid
        get_ap_ssid = wifi_manager.get_ap_ssid
        is_ap_mode_active = wifi_manager.is_ap_mode_active
        wifi_ssid = get_current_ssid()
        ap_mode = is_ap_mode_active()
        ap_ssid = get_ap_ssid() if ap_mode else None
    except Exception:
        wifi_ssid = None
        ap_mode = False
        ap_ssid = None
    return jsonify({
        "wifi_connected": wifi_ssid,
        "ap_mode": ap_mode,
        "ap_ssid": ap_ssid,
        "printer": printer,
    })


@app.route("/api/scan_wifi")
def api_scan_wifi():
    import subprocess
    r = subprocess.run(
        ["nmcli", "-t", "-f", "SSID,SIGNAL,SECURITY", "dev", "wifi", "list"],
        capture_output=True, text=True, timeout=15,
    )
    networks = []
    for line in (r.stdout or "").strip().splitlines():
        parts = line.split(":", 2)
        if len(parts) >= 1 and parts[0]:
            networks.append({"ssid": parts[0], "signal": parts[1] if len(parts) > 1 else "", "security": parts[2] if len(parts) > 2 else ""})
    return jsonify({"networks": networks})


@app.route("/api/save", methods=["POST"])
def api_save():
    data = request.get_json(force=True, silent=True) or {}
    cfg = load_config()
    cfg.setdefault("wifi", {})
    cfg.setdefault("telegram", {})
    cfg.setdefault("whatsapp", {})
    cfg.setdefault("printer", {})

    if "wifi" in data:
        cfg["wifi"]["ssid"] = (data["wifi"].get("ssid") or "").strip()
        cfg["wifi"]["password"] = (data["wifi"].get("password") or "").strip()
    if "telegram" in data:
        cfg["telegram"]["token"] = (data["telegram"].get("token") or "").strip()
        raw = data["telegram"].get("allowed_ids")
        if isinstance(raw, list):
            cfg["telegram"]["allowed_ids"] = [int(x) for x in raw if str(x).isdigit()]
        elif isinstance(raw, str):
            cfg["telegram"]["allowed_ids"] = [int(s.strip()) for s in raw.replace(" ", "").split(",") if s.strip().isdigit()]
        else:
            cfg["telegram"]["allowed_ids"] = cfg["telegram"].get("allowed_ids") or []
    if "whatsapp" in data:
        cfg["whatsapp"]["api_token"] = (data["whatsapp"].get("api_token") or "").strip()
        cfg["whatsapp"]["phone_id"] = (data["whatsapp"].get("phone_id") or "").strip()
        raw = data["whatsapp"].get("allowed_numbers")
        if isinstance(raw, list):
            cfg["whatsapp"]["allowed_numbers"] = [str(x).strip() for x in raw if str(x).strip()]
        elif isinstance(raw, str):
            cfg["whatsapp"]["allowed_numbers"] = [s.strip() for s in raw.replace(" ", "").split(",") if s.strip()]
        else:
            cfg["whatsapp"]["allowed_numbers"] = cfg["whatsapp"].get("allowed_numbers") or []
    if "printer" in data:
        p = data["printer"]
        cfg["printer"]["driver"] = (p.get("driver") or "auto").strip()
        cfg["printer"]["label_width_mm"] = float(p.get("label_width_mm", 101.6))
        cfg["printer"]["label_height_mm"] = float(p.get("label_height_mm", 101.6))
        if p.get("vid") is not None:
            cfg["printer"]["vid"] = p["vid"]
        if p.get("pid") is not None:
            cfg["printer"]["pid"] = p["pid"]

    if save_config(cfg):
        return jsonify({"ok": True, "message": "Configuration saved."})
    return jsonify({"ok": False, "message": "Failed to write config."}), 500


def main():
    app.run(host="0.0.0.0", port=80, debug=False, threaded=True)


if __name__ == "__main__":
    main()
