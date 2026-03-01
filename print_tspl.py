"""
Печать PDF на Xprinter XP-480B (TSPL) через USB (pyusb).
Конвертирует PDF → монохромный растр → TSPL BITMAP → отправляет на принтер.
Печатает ВСЕ страницы PDF.
"""
import glob
import logging
import subprocess
import tempfile
import threading
import time
from pathlib import Path

logger = logging.getLogger(__name__)

_print_lock = threading.Lock()

LABEL_WIDTH_MM = 101.6
LABEL_HEIGHT_MM = 101.6
DPI = 203.2


def _get_page_count(pdf_path: Path) -> int:
    """Количество страниц в PDF."""
    try:
        r = subprocess.run(
            ["pdfinfo", str(pdf_path)],
            capture_output=True, text=True, timeout=10,
        )
        for line in r.stdout.splitlines():
            if line.lower().startswith("pages:"):
                return int(line.split(":")[1].strip())
    except Exception:
        pass
    return 1


def _pdf_page_to_pbm(pdf_path: Path, page: int, max_width: int, max_height: int) -> tuple[int, int, bytes] | None:
    """Конвертирует одну страницу PDF в монохромный PBM."""
    with tempfile.NamedTemporaryFile(suffix=".pbm", delete=False) as pbm:
        pbm_base = pbm.name.removesuffix(".pbm")
    try:
        subprocess.check_call(
            [
                "pdftoppm", "-mono", "-singlefile",
                "-f", str(page), "-l", str(page),
                "-scale-to-x", str(max_width - 1),
                "-scale-to-y", str(max_height),
                str(pdf_path), pbm_base,
            ],
            timeout=60,
        )
        pbm_path = Path(pbm_base + ".pbm")
        if not pbm_path.exists():
            return None
        with open(pbm_path, "rb") as f:
            header = f.readline()
            if header.strip() != b"P4":
                return None
            wh = f.readline().decode("ascii")
            raw = f.read()
        data = bytes(x ^ 0xFF for x in raw)
        w, h = map(int, wh.strip().split())
        return w, h, data
    except Exception as e:
        logger.exception("pdf_page_to_pbm page %d: %s", page, e)
        return None
    finally:
        for p in glob.glob(pbm_base + "*"):
            try:
                Path(p).unlink(missing_ok=True)
            except Exception:
                pass


def _build_tspl(image_w: int, image_h: int, image_data: bytes) -> bytes:
    """Собирает TSPL-команды для печати растрового изображения по центру этикетки."""
    label_w = int(round(LABEL_WIDTH_MM / 25.4 * DPI))
    label_h = int(round(LABEL_HEIGHT_MM / 25.4 * DPI))
    paste_x = max(0, (label_w - image_w) // 2)
    paste_y = max(0, (label_h - image_h) // 2)
    row_bytes = (image_w + 7) // 8

    tspl = (
        f"\r\n\r\nSIZE {LABEL_WIDTH_MM} mm,{LABEL_HEIGHT_MM} mm\r\n"
        f"CLS\r\n"
        f"BITMAP {paste_x},{paste_y},{row_bytes},{image_h},0,"
    ).encode("ascii")
    tspl += image_data
    tspl += b"\r\nPRINT 1,1\r\n"
    return tspl


KNOWN_XPRINTER_IDS = [
    (0x20d1, 0x7009),
    (0x2d37, 0x81f7),
]


def _open_usb(vid: int = 0, pid: int = 0):
    """Открывает USB-устройство. Если vid/pid=0, автодетект по известным ID."""
    import usb.core
    import usb.util

    dev = None
    if vid and pid:
        dev = usb.core.find(idVendor=vid, idProduct=pid)

    if dev is None:
        for v, p in KNOWN_XPRINTER_IDS:
            dev = usb.core.find(idVendor=v, idProduct=p)
            if dev is not None:
                logger.info("Автодетект: принтер %04x:%04x", v, p)
                break

    if dev is None:
        all_devs = list(usb.core.find(find_all=True, bDeviceClass=0))
        for d in all_devs:
            try:
                cfg = d.get_active_configuration()
                if cfg is None:
                    d.set_configuration()
                    cfg = d.get_active_configuration()
                intf = cfg[(0, 0)]
                if intf.bInterfaceClass == 7:  # Printer class
                    dev = d
                    logger.info("Автодетект по классу: принтер %04x:%04x", d.idVendor, d.idProduct)
                    break
            except Exception:
                continue

    if dev is None:
        return None, None

    try:
        if dev.is_kernel_driver_active(0):
            dev.detach_kernel_driver(0)
    except (NotImplementedError, Exception):
        pass

    try:
        dev.set_configuration()
    except Exception:
        pass

    cfg = dev.get_active_configuration()
    intf = cfg[(0, 0)]
    out_ep = usb.util.find_descriptor(
        intf, custom_match=lambda e: usb.util.endpoint_direction(e.bEndpointAddress) == usb.util.ENDPOINT_OUT,
    )
    return dev, out_ep


def print_pdf(pdf_path: Path, job_name: str = "telegram",
              vid: int = 0, pid: int = 0,
              progress_cb=None) -> tuple[bool, str]:
    """
    Печатает ВСЕ страницы PDF на XP-480B по TSPL через USB.
    progress_cb(page, total) — вызывается после печати каждой страницы (опционально).
    """
    import usb.util

    if not pdf_path.exists():
        return False, "Файл не найден"

    total_pages = _get_page_count(pdf_path)
    label_w_px = int(round(LABEL_WIDTH_MM / 25.4 * DPI))
    label_h_px = int(round(LABEL_HEIGHT_MM / 25.4 * DPI))

    with _print_lock:
        dev, out_ep = _open_usb(vid, pid)
        if dev is None:
            return False, "Принтер не найден по USB"
        if out_ep is None:
            return False, "Не найден OUT endpoint"

        printed = 0
        errors = []
        try:
            for page in range(1, total_pages + 1):
                result = _pdf_page_to_pbm(pdf_path, page, label_w_px, label_h_px)
                if result is None:
                    errors.append(f"стр.{page}: не удалось конвертировать")
                    continue

                w, h, data = result
                tspl = _build_tspl(w, h, data)

                try:
                    out_ep.write(tspl, timeout=30000)
                    printed += 1
                    if progress_cb:
                        progress_cb(page, total_pages)
                except Exception as e:
                    errors.append(f"стр.{page}: {e}")
                    break

                if page < total_pages:
                    time.sleep(0.5)
        finally:
            try:
                usb.util.dispose_resources(dev)
            except Exception:
                pass
            time.sleep(0.3)

        if printed == 0:
            return False, "Ничего не напечатано. " + "; ".join(errors)
        if errors:
            return True, f"Напечатано {printed}/{total_pages} стр. Ошибки: {'; '.join(errors)}"
        return True, f"Напечатано {printed}/{total_pages} стр."
