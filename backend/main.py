from contextlib import asynccontextmanager
import tempfile,shutil,re,httpx
from typing import Literal
from uuid import UUID
from urllib.parse import quote,urlsplit
from .services.google_drive import HOSTS
from fastapi import FastAPI,UploadFile,HTTPException,Response,Request
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel
from .config import *
from .database import Base,engine,Session,Meeting
from .workers.jobs import pool,lock,enqueue,process
from .services.yandex_disk import download
from .services.transcription import request
from .services.exporters import render

@asynccontextmanager
async def lifespan(app):
    if hosted:
        yield
        return
    Base.metadata.create_all(engine)
    with Session.begin() as s:
        s.query(Meeting).filter(~Meeting.status.in_(['Готово','Ошибка'])).update(dict(status='Ошибка',error='Обработка прервана'))
    for d in temp.glob('mb-????????'):
        if d.is_dir(): shutil.rmtree(d,ignore_errors=True)
    yield
    pool.shutdown()

app=FastAPI(lifespan=lifespan)
if not hosted:
    app.add_middleware(TrustedHostMiddleware,allowed_hosts=['localhost','127.0.0.1','testserver'])
@app.middleware('http')
async def guard(req:Request,call_next):
    if not hosted and req.method!='GET' and req.headers.get('origin') not in (None,'http://'+req.headers['host']):
        return Response(status_code=403)
    if int(req.headers.get('content-length',0))>limit+65536: return Response(status_code=413)
    return await call_next(req)

@app.get('/api/health')
def health():
    return dict(app='MeetBrief',build=build,hosted=hosted,size=limit//1048576,seconds=maximum,key=bool(key))

@app.get('/api/settings')
def settings():
    state='Ключ не задан'
    if key:
        try:
            request('models')
            state='Подключено'
        except Exception: state='Ошибка подключения'
    return dict(**health(),speech=speech,model=model,db='PostgreSQL' if hosted else str(db),state=state)

downloads={}

@app.get('/api/imports/{token}')
def progress(token:UUID):
    return downloads.get(token,{})

class Link(BaseModel):
    url:str
    token:UUID|None=None

def ingest(file=None,url=None,token=None):
    path=Path(tempfile.mkdtemp(dir=temp,prefix='mb-'))/'video'
    try:
        if file:
            name=file.filename or ''
            if not name.lower().endswith(('.mp4','.webm')): raise ValueError('Нужен MP4 или WebM')
            with path.open('wb') as f:
                while chunk:=file.file.read(1048576):
                    if f.tell()+len(chunk)>limit: raise ValueError('Файл слишком большой')
                    f.write(chunk)
            source='Компьютер'
        else:
            google=urlsplit(url).hostname in HOSTS
            source='Google Диск' if google else 'Яндекс Диск'
            def update(size,total):
                if token: downloads[token]=dict(size=size,total=total)
            name=download(url,path,google,update)
        return dict(id=enqueue(path,name,source))
    except Exception as e:
        shutil.rmtree(path.parent,ignore_errors=True)
        msg=str(e) if type(e)==ValueError else 'Не удалось получить видео.'
        if isinstance(e,(httpx.TimeoutException,TimeoutError)):
            msg='Диск не ответил вовремя. Повторите импорт.'
        elif isinstance(e,(httpx.RequestError,OSError)) and not file:
            msg='Не удалось скачать файл. Проверьте соединение с диском.'
        raise HTTPException(400,msg+(' Загрузите файл с компьютера.' if not file else ''))
    finally:
        downloads.pop(token,None)

base='/api/meetings'
@app.post(base+'/upload')
def upload(file:UploadFile): return ingest(file=file)
@app.post(base+'/import')
def cloud(link:Link): return ingest(url=link.url.strip(),token=link.token)

@app.get(base)
def history():
    with Session() as s:
        return [dict(row._mapping) for row in s.query(Meeting.id,Meeting.title,Meeting.date,Meeting.status).order_by(Meeting.id.desc())]

item=base+'/{i}'
@app.get(item)
@app.get(item+'/status')
def get(i:int):
    with Session() as s:
        m=s.get(Meeting,i)
        if not m: raise HTTPException(404,'Встреча не найдена')
        return m

@app.post(item+'/retry')
def retry(i:int):
    with lock:
        with Session.begin() as s:
            m=s.get(Meeting,i,with_for_update=hosted)
            if not m or m.status!='Ошибка' or not m.transcript: raise HTTPException(409,'Загрузите видео повторно')
            m.status='В очереди'
            if hosted:
                import time
                m.started_at=time.time()
            m.error=None
            s.add(m)
    if hosted: process(i,None,m.transcript)
    else: pool.submit(process,i,None,m.transcript)
    return dict(id=i)

@app.delete(item)
def delete(i:int):
    with lock,Session.begin() as s:
        m=get(i)
        if m.status not in ('Готово','Ошибка'): raise HTTPException(409,'Дождитесь обработки')
        s.delete(m)
        return {}

@app.get(item+'/export')
def export(i:int,format:Literal['pdf','md','txt']='md',content:Literal['summary','transcript','full']='full'):
    m=get(i)
    if not m.transcript or (not m.summary and content!='transcript'): raise HTTPException(409,'Результат ещё не готов')
    title=re.sub(r'[^\w.-]+','_',m.title)[:80]
    name=quote(f'MeetBrief_{title}_{m.date[:10]}.{format}')
    return Response(render(m,format,content),media_type={'pdf':'application/pdf','txt':'text/plain','md':'text/markdown'}[format],headers={'Content-Disposition':"attachment; filename*=UTF-8''"+name})

if hosted:
    from .hosting import install
    install(app)
else:
    app.mount('/',StaticFiles(directory=root/'frontend/dist',html=True,check_dir=False))
