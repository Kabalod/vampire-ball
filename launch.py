"""Local launcher. Keep the game separate from everyday browser settings."""
import json, logging, os, subprocess, threading, time
from pathlib import Path
from urllib.request import build_opener, ProxyHandler
from urllib.error import URLError

ROOT = Path(__file__).resolve().parent
URL = 'http://127.0.0.1:5178/'
http = build_opener(ProxyHandler({}))
LOG = ROOT / 'launch.log'

def running():
    try:
        with http.open(URL, timeout=3) as response:
            if response.status != 200 or 'Алый бал · mi scusi' not in response.read(8192).decode():
                raise RuntimeError('Порт 5178 занят другим приложением.')
    except URLError as error:
        if isinstance(error.reason, ConnectionRefusedError):
            return False
        raise
    with http.open(URL+'api/state', timeout=3) as response:
        state = json.load(response)
        if response.status != 200 or not ('uid' in state or state.get('ended') is True):
            raise RuntimeError('Игра не отвечает на запрос состояния.')
    return True

def launch():
    server = None
    if not running():
        from app import app, init
        from werkzeug.serving import make_server
        init()
        server = make_server('127.0.0.1',5178,app,threaded=True)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        for _ in range(20):
            if running():
                break
            time.sleep(.15)
        else:
            raise RuntimeError('Сервер не запустился.')
    logging.info('Ready %s', URL)
    paths = [Path(os.environ[k])/browser for browser in
             ('Microsoft/Edge/Application/msedge.exe','Google/Chrome/Application/chrome.exe')
             for k in ('ProgramFiles(x86)','ProgramFiles','LOCALAPPDATA') if k in os.environ]
    exe = next((p for p in paths if p.is_file()),None)
    if not exe:
        raise RuntimeError('Не найден Edge или Chrome')
    profile = Path(os.environ['LOCALAPPDATA'])/'MiScusiBall'/'Browser'
    subprocess.Popen([str(exe),'--app='+URL,'--user-data-dir='+str(profile),
                      '--no-first-run','--no-default-browser-check','--start-maximized',
                      '--proxy-bypass-list=127.0.0.1;localhost'])
    if server:
        print('Алый бал запущен. Для остановки закройте это окно.')
        threading.Event().wait()

if __name__=='__main__':
    logging.basicConfig(filename=LOG,encoding='utf-8',level=logging.INFO,format='%(asctime)s %(message)s')
    logging.getLogger('werkzeug').setLevel(logging.WARNING)
    try:
        launch()
    except (Exception,SystemExit) as exc:
        logging.exception('Startup error')
        print('Не удалось запустить игру.',exc,'Журнал:',LOG)
        raise SystemExit(1)
