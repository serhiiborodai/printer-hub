#!/bin/bash
# Один раз на Pi: печать по USB (ESC/POS), без CUPS.
# Запуск: bash setup_escpos_on_pi.sh VID PID
# Пример: bash setup_escpos_on_pi.sh 0483 5720
# VID и PID — из вывода lsusb (строка ID xxxx:yyyy у Xprinter).

set -e
REPO_DIR="/home/admin/printer-hub"
VID="${1:-}"
PID="${2:-}"

if [ -z "$VID" ] || [ -z "$PID" ]; then
  echo "Запусти: bash setup_escpos_on_pi.sh VID PID"
  echo "Пример: bash setup_escpos_on_pi.sh 0483 5720"
  echo ""
  echo "Узнай VID и PID: выполни lsusb и найди строку с Xprinter (ID xxxx:yyyy)."
  lsusb 2>/dev/null || true
  exit 1
fi

# без 0x в udev
VID_CLEAN="${VID#0x}"
PID_CLEAN="${PID#0x}"
VID_CLEAN="${VID_CLEAN^^}"
PID_CLEAN="${PID_CLEAN^^}"

echo "=== Установка зависимостей ==="
sudo apt install -y libusb-1.0-0-dev
cd "$REPO_DIR" && ./venv/bin/pip install "python-escpos[usb]"

echo "=== Права USB ==="
echo "SUBSYSTEM==\"usb\", ATTRS{idVendor}==\"$VID_CLEAN\", ATTRS{idProduct}==\"$PID_CLEAN\", MODE=\"0666\"" | sudo tee /etc/udev/rules.d/99-xprinter.rules
sudo usermod -aG dialout admin
sudo udevadm control --reload-rules

echo "=== Добавляю ESCPOS в .env ==="
ENV_FILE="$REPO_DIR/.env"
if ! grep -q "ESCPOS_USB_VID" "$ENV_FILE" 2>/dev/null; then
  echo "" >> "$ENV_FILE"
  echo "ESCPOS_USB_VID=0x$VID_CLEAN" >> "$ENV_FILE"
  echo "ESCPOS_USB_PID=0x$PID_CLEAN" >> "$ENV_FILE"
  echo "Добавлено в .env"
else
  echo "ESCPOS уже есть в .env — при необходимости поправь вручную."
fi

echo ""
echo "Готово. Дальше:"
echo "  1. Отключи и снова подключи принтер по USB (или перезагрузись)."
echo "  2. sudo systemctl restart printer-hub-bot"
echo "  3. Отправь PDF боту — печать пойдёт по USB, CUPS не используется."
