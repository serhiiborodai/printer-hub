#!/bin/bash
# Один скрипт — всё настраивает. Запусти с Mac: bash scripts/настроить_всё.sh
# Когда попросит пароль — вводи admin (2–3 раза).

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
REMOTE="admin@192.168.31.209"
REMOTE_DIR="/home/admin/printer-hub"

# VID:PID для Xprinter XP-480B (Zhuhai Poskey) из твоего lsusb
VID="2d37"
PID="81f7"

echo "=== 1. Копирую проект на Pi ==="
rsync -avz --exclude 'venv' --exclude '__pycache__' --exclude '.git' \
  "$PROJECT_DIR/" "$REMOTE:$REMOTE_DIR/"

echo "=== 2. Ставлю зависимости и настраиваю печать по USB (VID=$VID PID=$PID) ==="
ssh "$REMOTE" "cd $REMOTE_DIR && bash scripts/setup_escpos_on_pi.sh $VID $PID"

echo "=== 3. Перезапускаю бота ==="
ssh "$REMOTE" "sudo systemctl restart printer-hub-bot"

echo ""
echo "Готово. Отключи и снова подключи принтер по USB (или перезагрузи Pi), потом отправь PDF боту."
