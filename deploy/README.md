# Тестовая версия на сервере

Игра работает в отдельном контейнере со своей сетью и томом, лимиты 768 МБ памяти и одно ядро. Порт открыт только на 127.0.0.1. Нужны Docker с плагином compose, обратный прокси (nginx, Caddy и т. п.) и отдельный поддомен. Обычный хостинг для PHP-сайтов без Docker не подойдёт.

## 1. Поддомен

Создайте A-запись, например `ball.example.ru`, на IP сервера. Существующие записи не меняйте.

## 2. Игра

```bash
git clone -b claude/public-test https://github.com/Kabalod/vampire-ball.git
cd vampire-ball
./deploy/deploy.sh ball.example.ru
```

Если порт 5178 занят, скрипт остановится и попросит указать другой: `./deploy/deploy.sh ball.example.ru 5179`. В конце он покажет код приглашения.

## 3. HTTPS

Сначала узнайте, что обслуживает порты 80 и 443: `sudo ss -ltnp '( sport = :80 or sport = :443 )'`.

**nginx.** Добавьте новый файл, старые не редактируйте:

```bash
sudo cp -n deploy/nginx.conf.example /etc/nginx/conf.d/vampire-ball.conf
sudo nano /etc/nginx/conf.d/vampire-ball.conf    # домен и порт
sudo nginx -t && sudo systemctl reload nginx     # reload не обрывает другие сайты
sudo certbot --nginx -d ball.example.ru
```

Если `nginx -t` сообщил об ошибке, удалите новый файл. Работающие сайты не пострадают, пока nginx не перезагружен.

**Caddy.** Добавьте блок и выполните `caddy reload` с вашим файлом настроек:

```
ball.example.ru {
    reverse_proxy 127.0.0.1:5178
}
```

Если прокси сам работает в контейнере, адрес 127.0.0.1 из него недоступен. Тогда подключите его к сети `vampire-ball_default` и направьте на `game:8000`.

Вход работает только по HTTPS: по HTTP браузер не сохранит сессию.

## 4. Ведущий

Зарегистрируйтесь в игре, затем на сервере:

```bash
docker compose exec game flask host "Ваше имя"
```

## Обслуживание

```bash
docker compose logs --tail 100 game   # журнал
docker compose exec game flask finish # закрыть бал
docker compose exec game flask purge  # стереть всех гостей и начать заново
git pull && ./deploy/deploy.sh ball.example.ru   # обновить, данные сохранятся
docker compose down                   # остановить, данные сохранятся
docker compose down -v                # удалить вместе с данными
```

`down` действует только на этот проект. Не используйте `docker system prune`: он затрагивает соседние сервисы.
