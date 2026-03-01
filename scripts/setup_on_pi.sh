#!/bin/bash
# Запускать на Raspberry Pi: bash setup_on_pi.sh
# Либо с Mac: ssh pi@printer-hub.local 'bash -s' < scripts/setup_on_pi.sh

set -e
REPO_DIR="/home/admin/printer-hub"
cd "$(dirname "$REPO_DIR")"

echo "=== Обновление системы и установка CUPS, Python ==="
sudo apt update
sudo apt install -y cups python3-venv python3-pip poppler-utils libusb-1.0-0-dev
sudo usermod -aG lpadmin admin

echo "=== Включение доступа к CUPS по сети ==="
sudo cupsctl --remote-admin --remote-any --share-printers 2>/dev/null || true
sudo systemctl restart cups

echo "=== Создание venv и установка зависимостей ==="
cd "$REPO_DIR"
python3 -m venv venv
./venv/bin/pip install -r requirements.txt

echo "=== Установка systemd-сервисов ==="
sudo cp "$REPO_DIR/systemd/printer-hub-bot.service" /etc/systemd/system/
sudo cp "$REPO_DIR/systemd/printer-hub-wifi.service" /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable printer-hub-bot
sudo systemctl enable printer-hub-wifi

echo "=== Проверка принтера (lpstat) ==="
lpstat -p 2>/dev/null || echo "Принтер ещё не добавлен — добавь в CUPS: http://$(hostname -I | awk '{print $1}'):631"

echo "=== Запуск бота ==="
sudo systemctl start printer-hub-bot
sudo systemctl status printer-hub-bot --no-pager || true

echo ""
echo "Готово. Бот запущен. Добавь принтер в CUPS если ещё не добавлен."
echo "Wi‑Fi: положи wifi.txt в корень загрузочного раздела SD (SSID=... PASSWORD=...)."
