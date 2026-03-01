#!/bin/bash
# Запустить НА РАСПБЕРРИ PI (или: ssh admin@IP 'bash -s' < scripts/fix_cups_remote.sh)
# Включает доступ к веб-интерфейсу CUPS с других устройств в сети.

set -e
echo "Включаю удалённый доступ к CUPS..."
sudo cupsctl --remote-admin --remote-any --share-printers
sudo systemctl restart cups
echo "Готово. Открой в браузере: http://$(hostname -I | awk '{print $1}'):631"
