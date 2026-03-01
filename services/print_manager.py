"""
Print queue and driver dispatch. Uses config and drivers plugin system.
"""
import logging
import threading
from pathlib import Path

from config import get_config, PRINTS_DIR

logger = logging.getLogger(__name__)
_print_lock = threading.Lock()


def _get_printer():
    """Instantiate printer from config (driver + optional vid/pid)."""
    try:
        from drivers import detect_printers, create_printer, get_driver
    except ImportError:
        return None
    cfg = get_config()["printer"]
    driver_id = cfg.get("driver") or "auto"
    vid = cfg.get("vid")
    pid = cfg.get("pid")
    label_mm = (cfg.get("label_width_mm", 101.6), cfg.get("label_height_mm", 101.6))

    if driver_id == "auto":
        detected = detect_printers()
        if not detected:
            return None
        d = detected[0]
        driver_id = d.get("driver_id", "tspl")
        vid = vid or d.get("vid")
        pid = pid or d.get("pid")

    printer = create_printer(driver_id, vid=vid or 0, pid=pid or 0)
    if printer is None:
        return None
    return printer, label_mm


def print_pdf(pdf_path: Path, job_name: str = "telegram") -> tuple[bool, str]:
    """Print PDF using configured driver. Thread-safe."""
    if not pdf_path.exists():
        return False, "File not found"
    if pdf_path.suffix.lower() != ".pdf":
        return False, "PDF only"

    with _print_lock:
        out = _get_printer()
        if out is None:
            return False, "No printer configured or detected"
        printer, label_mm = out
        return printer.print_pdf(pdf_path, label_size_mm=label_mm)


def save_incoming_pdf(data: bytes, prefix: str = "tg") -> Path | None:
    """Save downloaded PDF to temp dir. Caller should unlink when done."""
    PRINTS_DIR.mkdir(parents=True, exist_ok=True)
    path = PRINTS_DIR / f"{prefix}_{id(data)}_{hash(data) % 10**6}.pdf"
    try:
        path.write_bytes(data)
        return path
    except Exception as e:
        logger.exception("save_incoming_pdf: %s", e)
        return None


def get_printer_status() -> dict:
    """Return current printer info for status API."""
    try:
        from drivers import detect_printers
        detected = detect_printers()
        cfg = get_config()["printer"]
        return {
            "configured_driver": cfg.get("driver", "auto"),
            "detected": detected,
            "label_mm": (cfg.get("label_width_mm", 101.6), cfg.get("label_height_mm", 101.6)),
        }
    except Exception as e:
        return {"error": str(e), "detected": [], "configured_driver": None}
