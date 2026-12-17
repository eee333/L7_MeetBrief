from pathlib import Path
from dotenv import dotenv_values
import shutil
import os
import tempfile

root = Path(__file__).resolve().parents[1]
def build_stamp():
    files = [root/'launcher.py',root/'.env',root/'frontend/dist/index.html',
             *(root/'backend').rglob('*.py')]
    return str(max(p.stat().st_mtime_ns for p in files if p.exists()))

hosted = os.getenv('MEETBRIEF_CLOUD')=='1'
build = os.getenv('VERCEL_GIT_COMMIT_SHA','cloud')[:12] if hosted else build_stamp()
defaults = dict(APP_PORT='8000',APP_HOST='127.0.0.1',OPENAI_API_KEY='',
                TRANSCRIPTION_MODEL='gpt-4o-mini-transcribe',SUMMARY_MODEL='gpt-4o-mini',
                MIN_VIDEO_DURATION_SEC='1',MAX_VIDEO_DURATION_SEC='600',MAX_FILE_SIZE_MB='500',
                DATABASE_PATH='./data/meetbrief.db',TEMP_DIR='./temp',LOG_DIR='./logs',
                DOWNLOAD_TIMEOUT_SEC='300',MAX_CONCURRENT_JOBS='1',SUMMARY_LANGUAGE='ru')
if not hosted:
    defaults.update(dotenv_values(root/'.env.example'))
cfg = {**defaults, **({k:os.environ[k] for k in defaults if k in os.environ}
                      if hosted else dotenv_values(root/'.env'))}
key = cfg['OPENAI_API_KEY']
port = int(cfg['APP_PORT'])
if cfg['APP_HOST'] not in ('localhost','127.0.0.1'):
    raise ValueError('Только локальный адрес')
db, temp, logs = [(root/cfg[k]).resolve() for k in ('DATABASE_PATH','TEMP_DIR','LOG_DIR')]
if hosted:
    temp=logs=Path(tempfile.gettempdir())/'meetbrief'
    db=temp/'unused.db'
for path in (db.parent,temp,logs):
    path.mkdir(parents=True,exist_ok=True)
limit = int(cfg['MAX_FILE_SIZE_MB'])*1048576
maximum = int(cfg['MAX_VIDEO_DURATION_SEC'])
speech, model = cfg['TRANSCRIPTION_MODEL'], cfg['SUMMARY_MODEL']
def binary(name):
    return shutil.which(name) or str(root/f'frontend/node_modules/@{name}-installer/win32-x64/{name}.exe')
