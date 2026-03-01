# PrinterHub

**Print PDFs from Telegram (and optionally WhatsApp) to a thermal label printer connected to a Raspberry Pi.**

- **Raspberry Pi Zero 2 W** (or Pi 3/4/5) runs the stack
- **USB thermal label printer** (e.g. Xprinter XP-480B) — driver plugins for TSPL, more can be added
- **Telegram bot** — send a PDF in chat, it prints
- **Optional WhatsApp** — via Meta WhatsApp Business Cloud API
- **WiFi setup** — via config file on the SD card boot partition or via captive portal (optional)

---

## Supported hardware

| Device | Notes |
|--------|--------|
| Raspberry Pi Zero 2 W | Recommended; 64-bit OS |
| Raspberry Pi 3/4/5 | Supported |
| Xprinter XP-480B | TSPL driver (tested); other TSPL printers may work |

---

## Quick start (3 steps)

### 1. Flash the SD card

On your Mac or PC:

```bash
git clone https://github.com/YOUR_ORG/printer-hub.git
cd printer-hub
python3 setup.py
```

- Insert a blank SD card.
- Run `setup.py`; choose the SD card when prompted (all data will be erased).
- The script downloads Raspberry Pi OS Lite (64-bit), flashes it, and copies the first-run script and config template to the boot partition.
- Eject the SD card when done.

**Alternative:** Use [Raspberry Pi Imager](https://www.raspberrypi.com/software/) to flash **Raspberry Pi OS (64-bit) Lite**, then copy `scripts/firstrun.sh` and `config.example.json` (as `printer-hub.json`) to the boot partition. Edit `scripts/firstrun.sh` and set `PRINTERHUB_REPO` to this repo (or your fork). Add to `cmdline.txt`:  
` systemd.run=/bin/bash /boot/firmware/firstrun.sh systemd.run_success_action=reboot systemd.run_failure_action=reboot`

### 2. First boot and install

- Insert the SD card into the Pi and power it on.
- On first boot, the script installs packages, clones the repo to `/opt/printer-hub`, and reboots.
- After reboot, the Pi will use WiFi if it was preconfigured in Imager; otherwise configure WiFi (see below).

### 3. Configure

**Option A — SD card (no SSH)**  
- Power off the Pi, remove the SD card, insert it into your computer.
- Open the **boot** partition and edit **`printer-hub.json`** (or create it from `config.example.json`):
  - `wifi.ssid` and `wifi.password` — your network
  - `telegram.token` — from [@BotFather](https://t.me/BotFather)
  - `telegram.allowed_ids` — comma-separated Telegram user IDs (e.g. `123456789,987654321`)
  - `printer.driver` — `"auto"` or `"tspl"`; set `label_width_mm` / `label_height_mm` for your labels (e.g. 101.6 × 101.6 mm).
- Eject the SD card, put it back in the Pi, power on.

**Option B — WiFi file (simplest)**  
- On the boot partition create **`wifi.txt`**:
  ```
  SSID=YourNetworkName
  PASSWORD=YourPassword
  ```
- Put the SD back in the Pi and boot. Then configure Telegram and printer via SSH (see Manual install) or by editing `printer-hub.json` on the boot partition.

**Option C — Captive portal (optional)**  
- If you enable AP mode and the web UI (see docs below), connect to the Pi’s WiFi and open the config page in a browser.

---

## Manual install (SSH)

If you already have Raspberry Pi OS running and SSH access:

```bash
sudo apt-get update
sudo apt-get install -y git python3-venv poppler-utils libusb-1.0-0-dev
git clone https://github.com/YOUR_ORG/printer-hub.git /opt/printer-hub
cd /opt/printer-hub
python3 -m venv venv
./venv/bin/pip install -r requirements.txt
# Copy and edit config
cp config.example.json printer-hub.json
# Install systemd services
sudo cp systemd/printer-hub.service systemd/printer-hub-wifi.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable printer-hub.service printer-hub-wifi.service
sudo systemctl start printer-hub-wifi   # apply WiFi from printer-hub.json or wifi.txt
sudo systemctl start printer-hub       # start Telegram bot
```

Default install path is `/opt/printer-hub`. For a single-user setup you can use `/home/pi/printer-hub` and point the systemd units to that path.

---

## Configuration reference

**`printer-hub.json`** (on boot partition or next to the app):

| Section | Keys | Description |
|--------|------|-------------|
| `wifi` | `ssid`, `password` | Network to connect to |
| `telegram` | `token`, `allowed_ids` | Bot token from BotFather; list of Telegram user IDs allowed to print |
| `whatsapp` | `api_token`, `phone_id`, `allowed_numbers` | Optional; WhatsApp Business Cloud API |
| `printer` | `driver`, `label_width_mm`, `label_height_mm`, `vid`, `pid` | `driver`: `"auto"` or `"tspl"`; label size in mm; optional USB vid/pid |

You can still use **`.env`** (e.g. `TELEGRAM_BOT_TOKEN`, `ALLOWED_USER_IDS`, `ESCPOS_USB_VID`, `ESCPOS_USB_PID`). JSON takes precedence.

---

## Adding a printer driver

Drivers live in **`drivers/`**. Each driver is a class that extends **`BasePrinter`** in `drivers/base.py`:

- `driver_id()` — unique string (e.g. `"tspl"`, `"escpos"`)
- `detect()` — static method that returns a list of detected printers (each with `name`, `vid`, `pid`, `label_width_mm`, `label_height_mm`)
- `print_pdf(pdf_path, label_size_mm)` — print the PDF; return `(success: bool, message: str)`
- `info()` — return `{name, status, label_width_mm, label_height_mm}`

See **`drivers/tspl.py`** for a full example. Register the new driver in **`drivers/__init__.py`** (import the module and add the class to `_DRIVERS`).

---

## WhatsApp Business Cloud API (optional)

To receive PDFs via WhatsApp you need:

1. A [Meta Business](https://business.facebook.com) account and a verified WhatsApp Business API setup.
2. A phone number and **WhatsApp Business Cloud API** access (e.g. via [Meta Cloud API](https://developers.facebook.com/docs/whatsapp/cloud-api)).
3. Webhook URL (your Pi must be reachable from the internet or use a tunnel).

Config in **`printer-hub.json`**:

- `whatsapp.api_token` — Meta Graph API token
- `whatsapp.phone_id` — WhatsApp Phone Number ID
- `whatsapp.allowed_numbers` — list of phone numbers allowed to send print jobs

Run the webhook server (e.g. on port 5001):

```bash
/opt/printer-hub/venv/bin/python -m services.whatsapp_bot
```

Configure your Meta app to send webhooks to `https://your-server:5001/webhook`. The current implementation includes a stub that receives the webhook; full media download and print dispatch can be extended in `services/whatsapp_bot.py`.

---

## Troubleshooting

| Problem | What to check |
|--------|----------------|
| Pi not on WiFi after boot | Edit `wifi.txt` or `printer-hub.json` on the boot partition; ensure SSID/password are correct. Reboot. |
| Bot does not reply | Check `telegram.token` and `telegram.allowed_ids`. Run `journalctl -u printer-hub -n 50`. |
| “Printer not found” | Connect the USB printer; check udev rules: `lsusb` and `sudo systemctl restart printer-hub`. TSPL driver auto-detects known Xprinter IDs. |
| First-run script did not run | Ensure `firstrun.sh` is on the boot partition and that `cmdline.txt` includes the `systemd.run=...firstrun.sh` line. Check `/var/log/printerhub-firstrun.log` after boot. |

---

## Project layout

```
printer-hub/
  setup.py              # SD card flasher (run on Mac/PC)
  config.example.json   # Example config
  requirements.txt
  bot.py               # Entry point → services.telegram_bot
  print_pdf.py         # Thin wrapper → services.print_manager
  config.py            # Load config from JSON or .env
  wifi_apply.py         # Apply WiFi from config or wifi.txt
  drivers/             # Printer plugins
    base.py            # BasePrinter ABC
    tspl.py            # TSPL (Xprinter XP-480B)
  services/
    telegram_bot.py    # Telegram bot
    whatsapp_bot.py    # WhatsApp webhook
    print_manager.py   # Queue + driver dispatch
    wifi_manager.py    # AP/client WiFi helpers
  web/                 # Captive portal (optional)
    app.py
    templates/
    static/
  systemd/             # Service units
  scripts/
    firstrun.sh        # First-boot install script
```

---

## License

MIT.
