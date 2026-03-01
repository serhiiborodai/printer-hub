#!/bin/bash
# Запусти с Mac, когда Pi включён в той же сети:
#   cd /Users/borodai/projects/printer-hub && bash scripts/deploy_from_mac.sh
# При запросе введи пароль пользователя admin (один или два раза).
# Чтобы не вводить пароль: ssh-copy-id admin@printer-hub.local

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
# Можно передать IP или хост: bash deploy_from_mac.sh 192.168.31.209
HOST="${1:-printer-hub.local}"
REMOTE="admin@$HOST"
REMOTE_DIR="/home/admin/printer-hub"

echo "=== Подключение к $HOST ==="
if ! ping -c 1 -t 2 "$HOST" &>/dev/null && ! nc -z -w 2 "$HOST" 22 &>/dev/null; then
  echo "Ошибка: $HOST недоступен. Проверь, что Pi включён и в той же Wi‑Fi."
  echo "Если знаешь IP Pi, запусти: bash scripts/deploy_from_mac.sh 192.168.31.XXX"
  exit 1
fi

echo "=== Копирование проекта на Pi ==="
echo "Первый раз спросит пароль (admin). Копирование может занять 1–2 минуты — не прерывай."
rsync -avz --progress --exclude 'venv' --exclude '__pycache__' --exclude '.git' \
  "$PROJECT_DIR/" "$REMOTE:$REMOTE_DIR/"

echo "=== Запуск установки на Pi ==="
echo "Снова введи пароль (admin). Установка на Pi может занять 2–5 минут — подожди."
ssh "$REMOTE" "bash $REMOTE_DIR/scripts/setup_on_pi.sh"

echo ""
echo "Готово. Бот должен быть запущен. Проверка: ssh $REMOTE 'systemctl status printer-hub-bot'"
echo "Логин на Pi: admin / admin"
