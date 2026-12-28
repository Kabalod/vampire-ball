import io, sqlite3, tempfile, unittest
from pathlib import Path
from PIL import Image
from argon2 import PasswordHasher
from app import app, init, attempts

class GameTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        app.config.update(TESTING=True,DATABASE=Path(tmp.name)/'test.db',CODE='test',MAX_GUESTS=60)
        attempts.clear()
        init()
        self.client=app.test_client()
        self.fields=dict(name='Луна',password='test0001',adult='on',code='test',mode='new')
        self.hero=dict(race='0',hair='1',outfit='2',shoes='1',bio='Тест',share='on')
    def send(self,url,data):
        return self.client.post('/api/'+url,data=data,headers={'X-Ball':'1'}).status_code
    def photo(self):
        buf=io.BytesIO()
        Image.new('RGB',(16,16)).save(buf,'PNG')
        buf.seek(0)
        return (buf,'test.png')
    def test_account(self):
        self.assertEqual(self.send('enter',dict(self.fields,code='bad')),403)
        self.assertEqual(self.send('enter',self.fields),204)
        self.assertEqual(self.send('hero',self.hero),204)
        self.assertEqual(self.send('hero',self.hero),409)
        self.send('exit',{})
        init()
        self.assertEqual(self.send('enter',dict(self.fields,mode='login')),204)
        self.assertEqual(len(self.client.get('/api/state').json['heroes']),1)
    def test_photos(self):
        self.send('enter',self.fields)
        self.assertEqual(self.send('hero',dict(self.hero,photos=[self.photo() for _ in range(11)])),400)
        self.assertEqual(self.send('hero',dict(self.hero,link='https://invalid.example')),400)
        self.assertEqual(self.send('hero',dict(self.hero,photos=[self.photo() for _ in range(10)])),204)
        self.assertEqual(len(self.client.get('/api/hero/1').json['photos']),10)
        other=app.test_client()
        for path in ['/api/hero/1','/api/photo/1']:
            self.assertEqual(other.get(path).status_code,401)
            self.assertEqual(self.client.get(path).status_code,200)
        self.assertEqual(app.test_cli_runner().invoke(args=['finish']).exit_code,0)
        self.assertTrue(self.client.get('/api/state').json['ended'])
        self.assertEqual(self.client.get('/api/photo/1').status_code,403)
        self.assertEqual(self.client.get('/api/hero/1').status_code,403)
    def test_guests(self):
        for i in range(10):
            self.client=app.test_client()
            self.assertEqual(self.send('enter',dict(self.fields,name='Гость '+str(i))),204)
            self.assertEqual(self.send('hero',self.hero),204)
        self.assertEqual(len(self.client.get('/api/state').json['heroes']),10)

    def guest(self,name,hero=True,**extra):
        """Отдельный клиент с аккаунтом и, если нужно, персонажем."""
        client=app.test_client()
        post=lambda url,data={}: client.post('/api/'+url,data=data,headers={'X-Ball':'1'}).status_code
        self.assertEqual(post('enter',dict(self.fields,name=name)),204)
        if hero:
            self.assertEqual(post('hero',dict(self.hero,**extra)),204)
        return client,post
    def test_forget(self):
        ann,post=self.guest('Анна',photos=[self.photo()])
        cookie=ann.get_cookie('ball').value
        self.assertEqual(post('forget'),204)
        # Новый гость получает тот же номер, но старая сессия к нему не подходит.
        bob,_=self.guest('Борис')
        self.assertEqual(bob.get('/api/state').json['uid'],1)
        self.assertEqual(bob.get('/api/photo/1').status_code,404)
        ann.set_cookie('ball',cookie)
        self.assertIsNone(ann.get('/api/state').json['uid'])
        self.assertEqual(ann.get('/api/hero/1').status_code,401)
    def test_own_photo(self):
        ann,post=self.guest('Анна',photos=[self.photo()])
        _,other=self.guest('Борис')
        self.assertEqual(other('photo/1/delete'),404)
        self.assertEqual(post('photo/1/delete'),204)
        self.assertEqual(ann.get('/api/hero/1').json['photos'],[])
    def test_host(self):
        host,hpost=self.guest('Ведущая')
        bad,bpost=self.guest('Гость',photos=[self.photo()])
        self.assertEqual(app.test_cli_runner().invoke(args=['host','нет такого']).exit_code,1)
        self.assertEqual(app.test_cli_runner().invoke(args=['host','ВЕДУЩАЯ']).exit_code,0)
        self.assertEqual(bad.get('/api/host/overview').status_code,403)
        self.assertEqual(bpost('host/finish'),403)
        third,tpost=self.guest('Третий')
        self.assertEqual(tpost('report/2',{'reason':'Чужие фото'}),204)
        self.assertEqual(tpost('report/3',{'reason':'сам на себя'}),404)
        self.assertEqual(host.get('/api/state').json['reports'],1)
        self.assertNotIn('reports',third.get('/api/state').json)
        self.assertEqual(hpost('host/block/1',{'blocked':'1'}),404)
        self.assertEqual(hpost('host/block/2',{'blocked':'1'}),204)
        self.assertIsNone(bad.get('/api/state').json['uid'])
        self.assertEqual(bpost('enter',dict(self.fields,name='Гость',mode='login')),403)
        self.assertEqual(third.get('/api/hero/2').status_code,404)
        self.assertEqual(third.get('/api/photo/1').status_code,404)
        self.assertEqual(host.get('/api/photo/1').status_code,200)
        self.assertEqual(len(third.get('/api/state').json['heroes']),2)
        self.assertEqual(hpost('host/resolve/1'),204)
        self.assertEqual(hpost('host/finish'),204)
        self.assertEqual(third.get('/api/hero/1').status_code,403)
        self.assertEqual(tpost('enter',dict(self.fields,name='Новый')),403)
        self.assertEqual(tpost('enter',dict(self.fields,name='Третий',mode='login')),204)
        self.assertEqual(tpost('forget'),204)
    def test_limits(self):
        for _ in range(8):
            self.assertEqual(self.send('enter',dict(self.fields,code='bad')),403)
        self.assertEqual(self.send('enter',self.fields),429)
        attempts.clear()
        app.config['MAX_GUESTS']=1
        self.assertEqual(self.send('enter',self.fields),204)
        self.assertEqual(self.send('enter',dict(self.fields,name='Вторая')),403)
    def test_boundaries(self):
        self.assertEqual(self.client.get('/',headers={'Host':'evil.example'}).status_code,403)
        self.assertEqual(self.client.post('/api/enter',data=self.fields).status_code,403)
        self.assertEqual(self.client.get('/api/photo/1').status_code,401)
    def test_old_database(self):
        """База первого прототипа обновляется, аккаунты сохраняются."""
        path=Path(app.config['DATABASE']).with_name('old.db')
        con=sqlite3.connect(path)
        con.execute('create table users(id integer primary key, name text, login text unique, password text)')
        con.execute('insert into users values(1,?,?,?)',('Луна','луна',PasswordHasher().hash('test0001')))
        con.commit(); con.close()
        app.config['DATABASE']=path
        init()
        self.assertEqual(self.send('enter',dict(self.fields,mode='login')),204)
        self.assertEqual(self.client.get('/api/state').json['uid'],1)

if __name__=='__main__':
    unittest.main()
