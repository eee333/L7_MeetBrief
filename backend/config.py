from pathlib import Path
from dotenv import dotenv_values
import shutil

root = Path(__file__).resolve().parents[1]
def build_stamp():
    files = [root/'launcher.py',root/'.env',root/'frontend/dist/index.html',
             *(root/'backend').rglob('*.py')]
    return str(max(p.stat().st_mtime_ns for p in files if p.exists()))

build = build_stamp()
cfg = {**dotenv_values(root/'.env.example'), **dotenv_values(root/'.env')}
key = cfg['OPENAI_API_KEY']
port = int(cfg['APP_PORT'])
if cfg['APP_HOST'] not in ('localhost','127.0.0.1'):
    raise ValueError('Только локальный адрес')
db, temp, logs = [(root/cfg[k]).resolve() for k in ('DATABASE_PATH','TEMP_DIR','LOG_DIR')]
for path in (db.parent,temp,logs):
    path.mkdir(parents=True,exist_ok=True)
limit = int(cfg['MAX_FILE_SIZE_MB'])*1048576
maximum = int(cfg['MAX_VIDEO_DURATION_SEC'])
speech, model = cfg['TRANSCRIPTION_MODEL'], cfg['SUMMARY_MODEL']
def binary(name):
    return shutil.which(name) or str(root/f'frontend/node_modules/@{name}-installer/win32-x64/{name}.exe')
