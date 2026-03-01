#!/usr/bin/env python3
"""
Apply WiFi from printer-hub.json (wifi section) or /boot/firmware/wifi.txt.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import logging
import re
import subprocess
import sys
import time
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(message)s")
log = logging.getLogger(__name__)

WIFI_TXT_CANDIDATES = [
    Path("/boot/firmware/wifi.txt"),
    Path("/boot/wifi.txt"),
]


def find_wifi_txt() -> Path | None:
    for p in WIFI_TXT_CANDIDATES:
        if p.exists():
            return p
    return None


def parse_wifi_txt(path: Path) -> tuple[str | None, str | None]:
    ssid = password = None
    try:
        text = path.read_text(encoding="utf-8", errors="replace").strip()
    except Exception as e:
        log.warning("Не удалось прочитать %s: %s", path, e)
        return None, None
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"SSID=(.+)", line, re.IGNORECASE)
        if m:
            ssid = m.group(1).strip().strip('"')
            continue
        m = re.match(r"PASSWORD=(.+)", line, re.IGNORECASE)
        if m:
            password = m.group(1).strip().strip('"')
    return ssid, password


def run(args: list[str], timeout: int = 15) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout)


def get_current_ssid() -> str | None:
    """SSID к которому Pi подключён прямо сейчас."""
    r = run(["nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi"])
    for line in r.stdout.splitlines():
        if line.startswith("yes:"):
            return line.split(":", 1)[1]
    return None


def find_connection_for_ssid(ssid: str) -> str | None:
    """Ищет ЛЮБОЙ NM-профиль (netplan, wifi-*, etc) для данного SSID."""
    r = run(["nmcli", "-t", "-f", "NAME,TYPE", "con", "show"])
    for line in r.stdout.splitlines():
        parts = line.split(":")
        if len(parts) >= 2 and "wireless" in parts[1]:
            con_name = parts[0]
            r2 = run(["nmcli", "-t", "-f", "802-11-wireless.ssid", "con", "show", con_name])
            con_ssid = r2.stdout.strip().split(":", 1)[-1] if r2.returncode == 0 else ""
            if con_ssid == ssid:
                return con_name
    return None


def ensure_wifi(ssid: str, password: str) -> bool:
    current = get_current_ssid()
    if current == ssid:
        log.info("Уже подключён к %s — ничего не меняю.", ssid)
        return True

    existing_con = find_connection_for_ssid(ssid)
    if existing_con:
        log.info("Профиль %s найден, активирую…", existing_con)
        r = run(["nmcli", "con", "up", existing_con], timeout=30)
        if r.returncode == 0:
            log.info("Подключено к %s через %s", ssid, existing_con)
            return True
        log.warning("Не удалось активировать %s: %s", existing_con, r.stderr.strip())
        log.info("Обновляю пароль в %s и пробую снова…", existing_con)
        run(["nmcli", "con", "mod", existing_con, "wifi-sec.psk", password])
        r = run(["nmcli", "con", "up", existing_con], timeout=30)
        if r.returncode == 0:
            log.info("Подключено к %s через %s (пароль обновлён)", ssid, existing_con)
            return True
        log.warning("Всё ещё не удалось: %s", r.stderr.strip())

    log.info("Создаю новый профиль wifi-%s…", ssid)
    con_name = f"wifi-{ssid}"

    r = run(["nmcli", "dev", "wifi", "connect", ssid,
             "password", password, "name", con_name], timeout=30)
    if r.returncode == 0:
        run(["nmcli", "con", "mod", con_name,
             "connection.autoconnect", "yes",
             "connection.autoconnect-priority", "100"])
        log.info("Подключено к %s", ssid)
        return True

    log.info("Сеть не в радиусе — сохраняю профиль для автоподключения…")
    r = run(["nmcli", "con", "add", "type", "wifi",
             "con-name", con_name, "ssid", ssid,
             "wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", password,
             "connection.autoconnect", "yes",
             "connection.autoconnect-priority", "100"])
    if r.returncode == 0:
        log.info("Профиль сохранён. Pi подключится когда сеть появится.")
        return True

    log.error("Ошибка: %s", r.stderr.strip())
    return False


def main() -> int:
    ssid, password = None, None
    try:
        from config import get_config
        cfg = get_config()
        w = (cfg.get("wifi") or {})
        if w.get("ssid") and w.get("password"):
            ssid, password = w["ssid"].strip(), w["password"].strip()
    except Exception:
        pass
    if not ssid or not password:
        path = find_wifi_txt()
        if not path:
            log.debug("No WiFi config (JSON or wifi.txt).")
            return 0
        ssid, password = parse_wifi_txt(path)
        if not ssid or not password:
            log.warning("wifi.txt incomplete (need SSID and PASSWORD).")
            return 0
        log.info("wifi.txt: SSID=%s", ssid)
    else:
        log.info("config: SSID=%s", ssid)

    for attempt in range(3):
        if ensure_wifi(ssid, password):
            return 0
        log.info("Попытка %d/3 не удалась, жду 5 сек…", attempt + 1)
        time.sleep(5)

    return 1


if __name__ == "__main__":
    sys.exit(main())
