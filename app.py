from pathlib import Path
import io, os, re, secrets, sqlite3, time, unicodedata
from flask import Flask, request, session, abort, jsonify, g, send_file
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from PIL import Image, ImageOps

root = Path(__file__).parent / 'instance'
root.mkdir(exist_ok=True)
def invitation():
    if os.getenv("BALL_CODE"):
        return os.environ["BALL_CODE"]
    path = root / "invite.txt"
    if not path.exists():
        with path.open("x", encoding="utf-8") as f:
            f.write(secrets.token_hex(5).upper())
    code = path.read_text(encoding="utf-8").strip()
    if not code:
        raise ValueError("Empty invitation code")
    return code

app = Flask(__name__)
app.config.update(SECRET_KEY=secrets.token_bytes(32), SESSION_COOKIE_SAMESITE='Strict',
                  MAX_CONTENT_LENGTH=42*1024**2, DATABASE=root/'ball.db',
                  CODE=invitation())
ph = PasswordHasher()
Image.MAX_IMAGE_PIXELS = 20000000
attempts = {}

def db():
    if 'conn' not in g:
        g.conn = sqlite3.connect(app.config['DATABASE'], timeout=8)
        g.conn.row_factory = sqlite3.Row
        g.conn.execute('pragma foreign_keys=on')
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
        insert or ignore into event values (1,0);
        """)

@app.before_request
def guard():
    if request.host.split(':')[0] not in ('127.0.0.1','localhost'):
        abort(403)
    if request.method=='POST' and request.headers.get('X-Ball')!='1':
        abort(403)
    if request.path.startswith('/api/') and request.path not in ('/api/enter','/api/exit','/api/state'):
        if not session.get('uid'):
            abort(401)
        if ended():
            abort(403)

@app.after_request
def headers(response):
    response.headers['Cache-Control']='no-store' if request.path.startswith('/api') else 'no-cache'
    response.headers['Content-Security-Policy']="default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'"
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='no-referrer'
    return response

def ended():
    return bool(db().execute('select ended from event').fetchone()[0])

@app.get('/')
def home():
    return app.send_static_file('index.html')

@app.post('/api/enter')
def enter():
    if ended():
        return 'Бал завершён',403
    ip=request.remote_addr
    now=time.time()
    attempts[ip]=[t for t in attempts.get(ip,[]) if t>now-60]
    if len(attempts[ip])>=8:
        return 'Слишком много попыток. Подождите минуту.',429
    attempts[ip].append(now)
    f=request.form
    name=unicodedata.normalize('NFKC',f.get('name','')).strip()
    login=name.casefold()
    pw=f.get('password','')
    if not secrets.compare_digest(f.get('code','').strip().encode(),app.config['CODE'].encode()):
        return 'Проверьте код приглашения',403
    if not 2<=len(name)<=24 or not 8<=len(pw)<=128 or f.get('adult')!='on':
        return 'Нужны имя, пароль от 8 символов и подтверждение 18+',400
    if f.get('mode')=='new':
        try:
            with db():
                uid=db().execute('insert into users(name,login,password) values(?,?,?)',(name,login,ph.hash(pw))).lastrowid
        except sqlite3.IntegrityError:
            return 'Это имя занято. Выберите другое или войдите.',409
    else:
        user=db().execute('select * from users where login=?',(login,)).fetchone()
        try:
            if not user or not ph.verify(user['password'],pw):
                return 'Проверьте имя и пароль',403
        except VerifyMismatchError:
            return 'Проверьте имя и пароль',403
        uid=user['id']
    attempts[ip].pop(0) if attempts[ip] else None
    session.clear()
    session['uid']=uid
    return '',204

@app.post('/api/exit')
def logout():
    session.clear()
    return '',204

@app.get('/api/state')
def state():
    uid=session.get('uid')
    if ended():
        return jsonify(ended=True)
    if not uid:
        return jsonify(uid=None)
    heroes=[dict(r) for r in db().execute('select id,name,race,hair,outfit,shoes from heroes join users using(id)')]
    return jsonify(uid=uid,heroes=heroes,clock=time.time())

@app.post('/api/hero')
def create():
    f=request.form
    uid=session['uid']
    photos=request.files.getlist('photos')
    if len(photos)>10:
        return 'Максимум 10 фото',400
    bio=f.get('bio','').strip()
    link=f.get('link','').strip()
    if not 1<=len(bio)<=1000 or f.get('share')!='on':
        return 'Заполните описание и подтвердите показ анкеты',400
    if link and not re.fullmatch(r'https://t\.me/[A-Za-z0-9_]+(?:/\d+){0,3}(?:\?[A-Za-z0-9_=&%-]+)?',link):
        return 'Нужна ссылка на анкету вида https://t.me/…',400
    keys=('race','hair','outfit','shoes')
    if any(f.get(k) not in ('0','1','2') for k in keys):
        return 'Выберите образ',400
    images=[]
    for photo in photos:
        if not photo.filename:
            continue
        try:
            with Image.open(photo.stream,formats=['JPEG','PNG','WEBP']) as pic:
                if pic.width*pic.height>20000000:
                    return 'Фото больше 20 Мп',400
                pic.thumbnail((1280,1280))
                clean=ImageOps.exif_transpose(pic).convert('RGB')
                buf=io.BytesIO()
                clean.save(buf,'JPEG',quality=86,exif=b'')
                images.append(buf.getvalue())
        except (OSError,ValueError,Image.DecompressionBombError):
            return 'Проверьте формат фотографий',400
    try:
        with db():
            db().execute('insert into heroes values(?,?,?,?,?,?,?)',(uid,*(int(f[k]) for k in keys),bio,link))
            db().executemany('insert into pictures(owner,data) values(?,?)',[(uid,b) for b in images])
    except sqlite3.IntegrityError:
        return 'Персонаж уже существует',409
    return '',204

@app.get('/api/hero/<int:uid>')
def profile(uid):
    row=db().execute('select name,bio,link from heroes join users using(id) where id=?',(uid,)).fetchone()
    if not row:
        abort(404)
    return jsonify(**dict(row),photos=[r[0] for r in db().execute('select id from pictures where owner=?',(uid,))])

@app.get('/api/photo/<int:pid>')
def photo(pid):
    row=db().execute('select data from pictures where id=?',(pid,)).fetchone()
    if not row:
        abort(404)
    return send_file(io.BytesIO(row[0]),mimetype='image/jpeg')

@app.cli.command('finish')
def finish():
    init()
    with db():
        db().execute('update event set ended=1')

if __name__=='__main__':
    init()
    app.run(host='127.0.0.1',port=5178)

