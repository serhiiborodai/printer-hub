"""
WiFi state machine: AP mode (captive portal) <-> Client mode (connected to user's WiFi).
Uses hostapd + dnsmasq for AP, nmcli for client. Reads/writes config JSON on boot partition.
"""
import logging
import subprocess
import time
from pathlib import Path

logger = logging.getLogger(__name__)

CONFIG_JSON = Path("/boot/firmware/printer-hub.json")
if not CONFIG_JSON.exists():
    CONFIG_JSON = Path("/boot/printer-hub.json")

HOSTAPD_CONF = Path("/etc/hostapd/printer-hub.conf")
DNSMASQ_CONF = Path("/etc/dnsmasq.d/printer-hub.conf")
AP_IP = "192.168.4.1"
AP_SSID_PREFIX = "PrinterHub"


def run(cmd: list[str], timeout: int = 15) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def get_current_ssid() -> str | None:
    r = run(["nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi"])
    for line in (r.stdout or "").splitlines():
        if line.startswith("yes:"):
            return line.split(":", 1)[1]
    return None


def is_ap_mode_active() -> bool:
    """Check if hostapd is running (AP mode)."""
    r = run(["systemctl", "is-active", "hostapd"], timeout=5)
    return r.returncode == 0 and "active" in r.stdout


def ensure_client_mode(ssid: str, password: str) -> bool:
    """Connect to given WiFi via nmcli. Returns True if connected."""
    if get_current_ssid() == ssid:
        return True
    con_name = f"wifi-{ssid}"
    r = run(["nmcli", "dev", "wifi", "connect", ssid, "password", password, "name", con_name], timeout=30)
    if r.returncode == 0:
        run(["nmcli", "con", "mod", con_name, "connection.autoconnect", "yes", "connection.autoconnect-priority", "100"])
        return True
    run(["nmcli", "con", "add", "type", "wifi", "con-name", con_name, "ssid", ssid,
         "wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.psk", password,
         "connection.autoconnect", "yes", "connection.autoconnect-priority", "100"])
    r = run(["nmcli", "con", "up", con_name], timeout=30)
    return r.returncode == 0


def stop_ap_mode() -> bool:
    """Stop hostapd and dnsmasq, bring wlan0 back to NetworkManager."""
    run(["systemctl", "stop", "hostapd"], timeout=5)
    run(["systemctl", "stop", "dnsmasq"], timeout=5)
    run(["systemctl", "unmask", "NetworkManager"], timeout=5)
    run(["nmcli", "radio", "wifi", "on"], timeout=5)
    time.sleep(2)
    return True


def start_ap_mode() -> bool:
    """Configure and start AP (hostapd + dnsmasq). Requires hostapd and dnsmasq installed."""
    if not HOSTAPD_CONF.parent.exists():
        logger.warning("hostapd not configured, skipping AP mode")
        return False
    run(["systemctl", "stop", "NetworkManager"], timeout=5)
    run(["nmcli", "radio", "wifi", "on"], timeout=5)
    run(["ip", "addr", "add", f"{AP_IP}/24", "dev", "wlan0"], timeout=5)
    run(["systemctl", "start", "dnsmasq"], timeout=5)
    run(["systemctl", "start", "hostapd"], timeout=5)
    return True


def get_ap_ssid() -> str:
    """AP SSID: PrinterHub-XXXX from wlan0 MAC suffix."""
    try:
        r = run(["cat", "/sys/class/net/wlan0/address"], timeout=2)
        mac = (r.stdout or "").strip().replace(":", "")[-4:]
        return f"{AP_SSID_PREFIX}-{mac.upper()}"
    except Exception:
        return f"{AP_SSID_PREFIX}-CONFIG"


def should_use_ap_mode() -> bool:
    """True if no WiFi configured or client connection failed (fallback)."""
    import json
    if not CONFIG_JSON.exists():
        return True
    try:
        data = json.loads(CONFIG_JSON.read_text(encoding="utf-8"))
        wifi = data.get("wifi") or {}
        ssid = (wifi.get("ssid") or "").strip()
        if not ssid:
            return True
        # We have SSID configured — try client first; AP is fallback
        return False
    except Exception:
        return True
