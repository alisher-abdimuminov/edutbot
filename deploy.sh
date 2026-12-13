#!/usr/bin/env bash
# Ubuntu serverda botni systemd xizmati sifatida o'rnatadi va ishga tushiradi.
# Ishlatish: loyiha papkasida  ->  bash deploy.sh
set -euo pipefail

SERVICE=edubot
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN_USER="$(id -un)"

if [ "$(id -u)" -eq 0 ]; then SUDO=""; else SUDO="sudo"; fi

echo "==> Papka: $APP_DIR, foydalanuvchi: $RUN_USER"
cd "$APP_DIR"

# 1. Git repo bo'lsa, oxirgi kodni olish
if [ -d .git ] && git remote get-url origin >/dev/null 2>&1; then
    echo "==> git pull"
    git pull --ff-only
fi

# 2. Kerakli paketlar
if ! command -v curl >/dev/null 2>&1; then
    echo "==> curl o'rnatilmoqda"
    $SUDO apt-get update -y
    $SUDO apt-get install -y curl
fi

# 3. uv o'rnatish
export PATH="$HOME/.local/bin:$PATH"
if ! command -v uv >/dev/null 2>&1; then
    echo "==> uv o'rnatilmoqda"
    curl -LsSf https://astral.sh/uv/install.sh | sh
fi
UV_BIN="$(command -v uv)"
echo "==> uv: $UV_BIN ($("$UV_BIN" --version))"

# 4. .env tekshirish
if [ ! -f .env ]; then
    cp .env.example .env
    echo "!! .env yaratildi. BOT_TOKEN va ADMINS ni to'ldiring:  nano $APP_DIR/.env"
    echo "!! So'ng deploy.sh ni qayta ishga tushiring."
    exit 1
fi
if grep -q "your-token" .env; then
    echo "!! .env da BOT_TOKEN hali to'ldirilmagan:  nano $APP_DIR/.env"
    exit 1
fi
chmod 600 .env

# 5. Bog'liqliklarni o'rnatish (Python ham kerak bo'lsa uv o'zi yuklaydi)
echo "==> uv sync"
"$UV_BIN" sync --frozen --no-dev

# 6. systemd xizmati
echo "==> systemd xizmati yozilmoqda: /etc/systemd/system/$SERVICE.service"
$SUDO tee "/etc/systemd/system/$SERVICE.service" >/dev/null <<EOF
[Unit]
Description=Edubot Telegram bot
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$RUN_USER
WorkingDirectory=$APP_DIR
ExecStart=$APP_DIR/.venv/bin/python bot.py
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
EOF

$SUDO systemctl daemon-reload
$SUDO systemctl enable "$SERVICE" >/dev/null
$SUDO systemctl restart "$SERVICE"

sleep 3
if $SUDO systemctl is-active --quiet "$SERVICE"; then
    echo "✅ Bot ishga tushdi."
else
    echo "❌ Bot ishga tushmadi. Loglar:"
    $SUDO journalctl -u "$SERVICE" -n 30 --no-pager
    exit 1
fi

echo
echo "Foydali buyruqlar:"
echo "  Loglar:        sudo journalctl -u $SERVICE -f"
echo "  Qayta ishga:   sudo systemctl restart $SERVICE"
echo "  To'xtatish:    sudo systemctl stop $SERVICE"
