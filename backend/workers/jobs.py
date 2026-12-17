import hashlib,logging,shutil,time
from threading import Lock
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from ..config import cfg,speech,model,logs,hosted
from ..database import Meeting,Session,save
from ..services.video_processor import probe
from ..services.audio_extractor import extract
from ..services.transcription import transcribe
from ..services.ai_analyzer import analyze
if hosted:
    from ..services.media import probe,extract

pool=ThreadPoolExecutor(max_workers=int(cfg['MAX_CONCURRENT_JOBS']))
lock=Lock()
log=logging.getLogger('jobs')
if not hosted:
    log.addHandler(logging.FileHandler(logs/'jobs.log'))
def process(i,path,text):
    try:
        if not text:
            save(i,status='Извлечение аудио',speech=speech)
            audio=extract(path)
            save(i,status='Распознавание речи')
            text=transcribe(audio)
            save(i,transcript=text)
        save(i,status='AI-анализ',model=model)
        summary=analyze(text)
        with Session.begin() as s:
            m=s.get(Meeting,i)
            m.title=summary['title'].strip() or m.name
            m.summary=summary
            m.status='Готово'
    except Exception as e:
        log.error('job %d %s',i,type(e).__name__)
        save(i,status='Ошибка',error=str(e) if type(e)==ValueError else 'Сбой обработки. Проверьте подключение, модели и FFmpeg.')
    finally:
        if path: shutil.rmtree(path.parent,ignore_errors=True)

def enqueue(path,name,source):
    duration=probe(path)
    with path.open('rb') as f:
        digest=hashlib.file_digest(f,'sha256').hexdigest()
    with lock:
        with Session.begin() as s:
            if hosted:
                from sqlalchemy import text
                s.execute(text('SELECT pg_advisory_xact_lock(:id)'),{'id':int(digest[:15],16)})
            m=s.query(Meeting).filter_by(digest=digest).first()
            if m and m.status!='Ошибка':
                shutil.rmtree(path.parent)
                return m.id
            if not m:
                m=Meeting(name=name,title=name,date=datetime.now().isoformat(timespec='seconds'),source=source,duration=duration,digest=digest)
                s.add(m)
            m.status='В очереди'
            if hosted:
                m.started_at=time.time()
                if not m.date.endswith('Z'):
                    m.date+='Z'
            m.error=None
        if not hosted:
            pool.submit(process,m.id,path,m.transcript)
    if hosted:
        process(m.id,path,m.transcript)
    return m.id
