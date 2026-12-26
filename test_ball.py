import io, tempfile, unittest
from pathlib import Path
from PIL import Image
from app import app, init, attempts

class GameTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        app.config.update(TESTING=True,DATABASE=Path(tmp.name)/'test.db',CODE='test')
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

if __name__=='__main__':
    unittest.main()
