import sys,time,threading,webbrowser,subprocess,socket
import httpx
from backend.config import *

flag=logs/'stop.request'
address=('127.0.0.1',port)
url=f'http://localhost:{port}'

def listening():
    with socket.socket() as connection:
        connection.settimeout(1)
        return connection.connect_ex(address)==0

def stop_local():
    flag.touch()
    for _ in range(120):
        if not listening():
            return
        time.sleep(.25)
    sys.exit('Сервер ещё занят. Дождитесь завершения обработки и повторите запуск.')

def show():
    if 'headless' not in sys.argv:
        webbrowser.open(url)

if 'stop' in sys.argv:
    stop_local()
    sys.exit()

import uvicorn
from backend.main import app
for tool in ('ffmpeg','ffprobe'):
    subprocess.run([binary(tool),'-version'],stdout=subprocess.DEVNULL,check=True)
if 'check' in sys.argv: sys.exit()
if not (root/'frontend/dist/index.html').exists(): sys.exit('Run install.bat')
if not key: print('OPENAI_API_KEY не задан в .env. Доступны интерфейс и история.')
if not (speech and model and maximum>0 and limit>0): sys.exit('Проверьте .env')
if listening():
    try:
        status=httpx.get(f'http://127.0.0.1:{port}/api/health',trust_env=False,timeout=3).json()
    except (httpx.HTTPError,ValueError):
        sys.exit(f'Порт {port} занят, сервер не ответил.')
    if not isinstance(status,dict) or status.get('app')!='MeetBrief':
        sys.exit(f'Порт {port} занят другим приложением.')
    if status.get('build')==build and not flag.exists():
        show()
        sys.exit()
    stop_local()
flag.unlink(missing_ok=True)
server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,access_log=False))
def monitor():
    while not server.started: time.sleep(.15)
    show()
    while not flag.exists(): time.sleep(.3)
    server.should_exit=True
threading.Thread(target=monitor,daemon=True).start()
server.run()
