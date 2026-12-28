#!/usr/bin/env bash
# Запускает тестовую версию рядом с другими сервисами. Чужие контейнеры,
# настройки веб-сервера и порты скрипт не меняет.
# Использование: ./deploy/deploy.sh ball.example.ru [порт]
set -euo pipefail
cd "$(dirname "$0")/.."

domain="${1:-}"
[[ "$domain" =~ ^[a-z0-9.-]+\.[a-z0-9-]+$ ]] || { echo "Укажите домен: ./deploy/deploy.sh ball.example.ru [порт]"; exit 1; }
port="${2:-5178}"
[[ "$port" =~ ^[0-9]+$ ]] || { echo "Порт должен быть числом"; exit 1; }
docker compose version >/dev/null 2>&1 || { echo "Нужен Docker с плагином compose. Скрипт ничего не устанавливает."; exit 1; }

# Порт может быть занят только прошлым запуском самой игры.
ours="$(docker ps -q --filter label=com.docker.compose.project=vampire-ball)"
if (exec 3<>"/dev/tcp/127.0.0.1/$port") 2>/dev/null; then
  if [[ -z "$ours" ]] || ! docker port "$ours" 2>/dev/null | grep -q ":$port\$"; then
    echo "Порт $port занят другим сервисом. Выберите свободный: ./deploy/deploy.sh $domain 5179"; exit 1
  fi
fi

printf 'BALL_HOSTS=%s\nBALL_PORT=%s\nBALL_MAX_GUESTS=60\n' "$domain" "$port" > .env
docker compose up -d --build --wait
echo
echo "Игра отвечает на 127.0.0.1:$port. Код приглашения: $(docker compose exec -T game cat /data/invite.txt)"
echo "Осталось направить на неё $domain, см. deploy/README.md."
