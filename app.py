from pathlib import Path
import io, os, re, secrets, sqlite3, time, unicodedata
import click
from flask import Flask, request, session, abort, jsonify, g, send_file
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from PIL import Image, ImageOps
from werkzeug.middleware.proxy_fix import ProxyFix

root = Path(os.getenv('BALL_DATA') or Path(__file__).parent / 'instance')
root.mkdir(parents=True, exist_ok=True)

def stored(name, make):
    """Секрет создаётся один раз и хранится рядом с базой."""
    path = root / name
    try:
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(make())
    except FileExistsError:
        pass
    value = path.read_text(encoding='utf-8').strip()
    if not value:
        raise ValueError(f'Empty file {name}')
    return value

# BALL_HOSTS включает публичный режим: игра стоит за HTTPS-прокси.
public_hosts = [h.strip().lower() for h in os.getenv('BALL_HOSTS', '').split(',') if h.strip()]

app = Flask(__name__)
app.config.update(SECRET_KEY=stored('secret.txt', lambda: secrets.token_hex(32)),
                  SESSION_COOKIE_SAMESITE='Strict', SESSION_COOKIE_SECURE=bool(public_hosts),
                  SESSION_COOKIE_NAME='ball',
                  MAX_CONTENT_LENGTH=42*1024**2, DATABASE=root/'ball.db',
                  HOSTS=['127.0.0.1', 'localhost', *public_hosts],
                  MAX_GUESTS=int(os.getenv('BALL_MAX_GUESTS', '60')),
                  CODE=os.getenv('BALL_CODE') or stored('invite.txt', lambda: secrets.token_hex(5).upper()))
if public_hosts:
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
ph = PasswordHasher()
Image.MAX_IMAGE_PIXELS = 20000000
attempts = {}

def db():
    if 'conn' not in g:
        g.conn = sqlite3.connect(app.config['DATABASE'], timeout=8)
        g.conn.row_factory = sqlite3.Row
        g.conn.execute('pragma foreign_keys=on')
        # Удалённые фото затираются в файле базы, а не только помечаются.
        g.conn.execute('pragma secure_delete=on')
    return g.conn

@app.teardown_appcontext
def close(_):
    if 'conn' in g:
        g.conn.close()

def init():
    with app.app_context():
        db().executescript("""
        create table if not exists users(id integer primary key, name text, login text unique, password text);
        create table if not exists heroes(id integer primary key references users, race int,hair int,outfit int,shoes int,bio text,link text);
        create table if not exists pictures(id integer primary key, owner integer references heroes, data blob);
        create table if not exists event(id integer primary key, ended int);
        create table if not exists reports(id integer primary key, author integer, target integer, reason text, created real, unique(author,target));
        insert or ignore into event values (1,0);
        """)
        have = {r['name'] for r in db().execute('pragma table_info(users)')}
        with db():
            for name, kind in (('token', 'text'), ('host', 'int not null default 0'), ('blocked', 'int not null default 0')):
                if name not in have:
                    db().execute(f'alter table users add column {name} {kind}')
            for row in db().execute('select id from users where token is null').fetchall():
                db().execute('update users set token=? where id=?', (secrets.token_hex(16), row['id']))

def current():
    """Участник текущей сессии. Номера SQLite используются повторно, поэтому сверяется и ключ."""
    if 'user' not in g:
        row = db().execute('select * from users where id=?', (session.get('uid'),)).fetchone()
        valid = row and not row['blocked'] and secrets.compare_digest(row['token'], session.get('key', ''))
        g.user = row if valid else None
    return g.user

@app.before_request
def guard():
    host = request.host.lower()
    if re.sub(r':\d+$', '', host) not in app.config['HOSTS']:
        abort(403)
    if request.method == 'POST' and request.headers.get('X-Ball') != '1':
        abort(403)
    if not request.path.startswith('/api/') or request.path in ('/api/enter', '/api/exit', '/api/state'):
        return
    if not current():
        abort(401)
    if request.path.startswith('/api/host/'):
        if not current()['host']:
            abort(403)
    # Удалить свои данные можно и после завершения бала.
    elif ended() and request.path != '/api/forget':
        abort(403)

@app.after_request
def headers(response):
    response.headers['Cache-Control'] = 'no-store' if request.path.startswith('/api') else 'no-cache'
    response.headers['Content-Security-Policy'] = "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['X-Robots-Tag'] = 'noindex, nofollow'
    return response

def ended():
    return bool(db().execute('select ended from event').fetchone()[0])

def allowed(key, limit, now):
    """Не больше limit неудач в минуту на один ключ."""
    for old in [k for k, times in attempts.items() if times[-1] <= now-60]:
        attempts.pop(old, None)
    return len([t for t in attempts.get(key, []) if t > now-60]) < limit

def failed(now, *keys):
    for key in keys:
        attempts[key] = [t for t in attempts.get(key, []) if t > now-60] + [now]

def erase(uid):
    """Стирает анкету, фото и аккаунт. Вызывается внутри транзакции."""
    db().execute('delete from pictures where owner=?', (uid,))
    db().execute('delete from reports where author=? or target=?', (uid, uid))
    db().execute('delete from heroes where id=?', (uid,))
    db().execute('delete from users where id=?', (uid,))

@app.get('/')
def home():
    return app.send_static_file('index.html')

@app.get('/healthz')
def health():
    ended()
    return 'ok'

@app.post('/api/enter')
def enter():
    f = request.form
    name = unicodedata.normalize('NFKC', f.get('name', '')).strip()
    login = name.casefold()
    now = time.time()
    # Гости вечеринки часто делят один Wi-Fi, поэтому лимит на адрес мягче лимита на имя.
    keys = 'ip:'+str(request.remote_addr), 'login:'+login[:64]
    if not (allowed(keys[0], 20, now) and allowed(keys[1], 8, now)):
        return 'Слишком много попыток. Подождите минуту.', 429
    pw = f.get('password', '')
    if not secrets.compare_digest(f.get('code', '').strip().encode(), app.config['CODE'].encode()):
        failed(now, *keys)
        return 'Проверьте код приглашения', 403
    if not 2 <= len(name) <= 24 or not 8 <= len(pw) <= 128 or f.get('adult') != 'on':
        return 'Нужны имя, пароль от 8 символов и подтверждение 18+', 400
    if f.get('mode') == 'new':
        if ended():
            return 'Бал завершён', 403
        token = secrets.token_hex(16)
        hashed = ph.hash(pw)
        try:
            with db():
                uid = db().execute('insert into users(name,login,password,token) select ?,?,?,? where (select count(*) from users)<?',
                                   (name, login, hashed, token, app.config['MAX_GUESTS']))
                if not uid.rowcount:
                    return 'Все приглашения заняты. Напишите ведущему.', 403
                uid = uid.lastrowid
        except sqlite3.IntegrityError:
            return 'Это имя занято. Выберите другое или войдите.', 409
    else:
        user = db().execute('select * from users where login=?', (login,)).fetchone()
        try:
            if not user or not ph.verify(user['password'], pw):
                raise VerifyMismatchError
        except VerifyMismatchError:
            failed(now, *keys)
            return 'Проверьте имя и пароль', 403
        if user['blocked']:
            return 'Ведущий закрыл вам вход', 403
        uid, token = user['id'], user['token']
    session.clear()
    session['uid'], session['key'] = uid, token
    return '', 204

@app.post('/api/exit')
def logout():
    session.clear()
    return '', 204

@app.get('/api/state')
def state():
    user = current()
    if not user:
        return jsonify(uid=None, ended=ended())
    base = dict(uid=user['id'], host=bool(user['host']), ended=ended())
    if base['ended']:
        return jsonify(**base)
    heroes = [dict(r) for r in db().execute('select id,name,race,hair,outfit,shoes from heroes join users using(id) where not blocked')]
    if user['host']:
        base['reports'] = db().execute('select count(*) from reports').fetchone()[0]
    return jsonify(**base, heroes=heroes, clock=time.time())

@app.post('/api/hero')
def create():
    f = request.form
    uid = current()['id']
    photos = request.files.getlist('photos')
    if len(photos) > 10:
        return 'Максимум 10 фото', 400
    bio = f.get('bio', '').strip()
    link = f.get('link', '').strip()
    if not 1 <= len(bio) <= 1000 or f.get('share') != 'on':
        return 'Заполните описание и подтвердите показ анкеты', 400
    if link and not re.fullmatch(r'https://t\.me/[A-Za-z0-9_]+(?:/\d+){0,3}(?:\?[A-Za-z0-9_=&%-]+)?', link):
        return 'Нужна ссылка на анкету вида https://t.me/…', 400
    keys = ('race', 'hair', 'outfit', 'shoes')
    if any(f.get(k) not in ('0', '1', '2') for k in keys):
        return 'Выберите образ', 400
    if db().execute('select 1 from heroes where id=?', (uid,)).fetchone():
        return 'Персонаж уже существует', 409
    images = []
    for photo in photos:
        if not photo.filename:
            continue
        try:
            with Image.open(photo.stream, formats=['JPEG', 'PNG', 'WEBP']) as pic:
                if pic.width*pic.height > 20000000:
                    return 'Фото больше 20 Мп', 400
                pic.thumbnail((1280, 1280))
                clean = ImageOps.exif_transpose(pic).convert('RGB')
                buf = io.BytesIO()
                clean.save(buf, 'JPEG', quality=86, exif=b'')
                images.append(buf.getvalue())
        except (OSError, ValueError, Image.DecompressionBombError):
            return 'Проверьте формат фотографий', 400
    try:
        with db():
            db().execute('insert into heroes values(?,?,?,?,?,?,?)', (uid, *(int(f[k]) for k in keys), bio, link))
            db().executemany('insert into pictures(owner,data) values(?,?)', [(uid, b) for b in images])
    except sqlite3.IntegrityError:
        return 'Персонаж уже существует', 409
    return '', 204

def visible(uid):
    """Анкету заблокированного гостя видит только ведущий."""
    return db().execute('select name,bio,link,blocked from heroes join users using(id) where id=? and (not blocked or ?)',
                        (uid, current()['host'])).fetchone()

@app.get('/api/hero/<int:uid>')
def profile(uid):
    row = visible(uid)
    if not row:
        abort(404)
    return jsonify(name=row['name'], bio=row['bio'], link=row['link'],
                   photos=[r[0] for r in db().execute('select id from pictures where owner=?', (uid,))])

@app.get('/api/photo/<int:pid>')
def photo(pid):
    row = db().execute('select owner,data from pictures where id=?', (pid,)).fetchone()
    if not row or not visible(row['owner']):
        abort(404)
    return send_file(io.BytesIO(row['data']), mimetype='image/jpeg')

@app.post('/api/photo/<int:pid>/delete')
def delete_photo(pid):
    with db():
        if not db().execute('delete from pictures where id=? and owner=?', (pid, current()['id'])).rowcount:
            abort(404)
    return '', 204

@app.post('/api/forget')
def forget():
    if current()['host']:
        return 'Ведущий удаляет данные командой на сервере', 409
    with db():
        erase(current()['id'])
    session.clear()
    return '', 204

@app.post('/api/report/<int:uid>')
def report(uid):
    reason = request.form.get('reason', '').strip()
    if not 1 <= len(reason) <= 500:
        return 'Опишите, что случилось (до 500 символов)', 400
    if uid == current()['id'] or not visible(uid):
        abort(404)
    with db():
        db().execute('insert or replace into reports(author,target,reason,created) values(?,?,?,?)',
                     (current()['id'], uid, reason, time.time()))
    return '', 204

@app.get('/api/host/overview')
def overview():
    guests = [dict(r) for r in db().execute('''select u.id,u.name,u.host,u.blocked,h.id is not null hero
        from users u left join heroes h using(id) order by u.name''')]
    reports = [dict(r) for r in db().execute('''select r.id,r.target,t.name target_name,a.name author_name,r.reason
        from reports r join users t on t.id=r.target join users a on a.id=r.author order by r.created desc''')]
    return jsonify(guests=guests, reports=reports, ended=ended())

@app.post('/api/host/block/<int:uid>')
def block(uid):
    value = int(request.form.get('blocked') == '1')
    with db():
        # Новый ключ сразу завершает все открытые сессии гостя.
        if not db().execute('update users set blocked=?, token=? where id=? and not host',
                            (value, secrets.token_hex(16), uid)).rowcount:
            abort(404)
    return '', 204

@app.post('/api/host/resolve/<int:rid>')
def resolve(rid):
    with db():
        db().execute('delete from reports where id=?', (rid,))
    return '', 204

@app.post('/api/host/finish')
def host_finish():
    with db():
        db().execute('update event set ended=1')
    return '', 204

@app.cli.command('finish')
def finish():
    """Закрыть бал."""
    init()
    with db():
        db().execute('update event set ended=1')

@app.cli.command('host')
@click.argument('name')
def make_host(name):
    """Назначить ведущим зарегистрированного гостя."""
    init()
    with db():
        done = db().execute('update users set host=1 where login=?',
                            (unicodedata.normalize('NFKC', name).strip().casefold(),)).rowcount
    if not done:
        raise click.ClickException('Такого гостя нет. Сначала зарегистрируйтесь в игре.')
    click.echo('Готово. Обновите страницу игры.')

@app.cli.command('purge')
@click.confirmation_option(prompt='Стереть всех гостей, анкеты и фото без возможности восстановления?')
def purge():
    """Стереть все данные гостей и открыть бал заново."""
    init()
    with db():
        for table in ('reports', 'pictures', 'heroes', 'users'):
            db().execute('delete from '+table)
        db().execute('update event set ended=0')
    db().execute('vacuum')

if __name__ == '__main__':
    init()
    app.run(host='127.0.0.1', port=5178)
