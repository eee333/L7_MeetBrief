"""Public Vercel API. Meeting history stays in each browser."""
import hashlib
from threading import Lock
import tempfile
import time
from typing import Literal
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from .services.transcription import transcribe,request
from .services.ai_analyzer import analyze,Summary

from .config import temp,limit,maximum,key,model,speech,cfg,build
from .services.exporters import render
from .services.google_drive import HOSTS
from .services.yandex_disk import download


app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)

# Best-effort burst protection per function instance, not a billing ceiling.
_counts={}
_window=-1
_lock=Lock()


def allow_request(client):
    global _window
    minute=int(time.monotonic()//60)
    with _lock:
        if minute!=_window:
            _counts.clear()
            _window=minute
        _counts[client]=_counts.get(client,0)+1
        return _counts[client]<=12


@app.middleware('http')
async def public_api(req:Request,call_next):
    if req.method!='GET' and req.headers.get('origin') not in (None,'https://'+req.headers['host']):
        return Response(status_code=403)
    if req.method=='POST' and req.url.path.rstrip('/') in {'/api/speech','/api/import','/api/summary'}:
        client=req.headers.get('x-vercel-forwarded-for') or (req.client.host if req.client else 'unknown')
        if not allow_request(client):
            return JSONResponse({'detail':'Слишком много запросов. Повторите через минуту.'},
                                429,headers={'Retry-After':'60'})
    response=await call_next(req)
    response.headers['Cache-Control']='private, no-store'
    return response


@app.exception_handler(ValueError)
def invalid(_,exc):
    message=str(exc) if type(exc) is ValueError else 'Не удалось обработать данные.'
    return JSONResponse({'detail':message},400)


@app.get('/api/health')
def health():
    return dict(app='MeetBrief',hosted=True,build=build,size=limit//1048576,seconds=maximum,
                minimum=int(cfg['MIN_VIDEO_DURATION_SEC']),key=bool(key))


@app.get('/api/settings')
def settings():
    state='Ключ не задан'
    if key:
        try:
            request('models')
            state='Подключено'
        except Exception:
            state='Ошибка подключения'
    return dict(**health(),speech=speech,model=model,db='SQLite в этом браузере',state=state)


@app.post('/api/speech')
def speech_to_text(file:UploadFile):
    from av import open as open_media
    with tempfile.TemporaryDirectory(dir=temp) as folder:
        path=Path(folder)/'audio.mp3'
        path.write_bytes(file.file.read(4200001))
        if path.stat().st_size>4200000:
            raise HTTPException(413,'Аудио превышает лимит.')
        with open_media(str(path),format='mp3') as src:
            if not src.duration or src.duration>(maximum+1)*1000000:
                raise ValueError('Проверьте продолжительность аудио.')
        return dict(transcript=transcribe(path),speech=speech)


class Link(BaseModel):
    url:str=Field(max_length=8192)
    known:list[str]=Field(default_factory=list,max_length=20000)


@app.post('/api/import')
def cloud(link:Link):
    from .services.media import probe,extract
    with tempfile.TemporaryDirectory(dir=temp) as folder:
        path=Path(folder)/'video'
        url=link.url.strip()
        google=urlsplit(url).hostname in HOSTS
        try:
            name=download(url,path,google)
        except ValueError:
            raise
        except Exception:
            raise HTTPException(400,'Ошибка скачивания. Загрузите видео с компьютера.') from None
        with path.open('rb') as stream:
            digest=hashlib.file_digest(stream,'sha256').hexdigest()
        if digest in link.known:
            return dict(digest=digest)
        duration=probe(path)
        return dict(name=name,digest=digest,duration=duration,speech=speech,
                    source='Google Диск' if google else 'Яндекс Диск',
                    transcript=transcribe(extract(path)))


class Transcript(BaseModel):
    transcript:str=Field(min_length=1,max_length=150000)


@app.post('/api/summary')
def summary(data:Transcript):
    return dict(model=model,summary=analyze(data.transcript))


class Document(Transcript):
    title:str
    name:str
    date:str
    duration:float
    summary:Summary|None=None


@app.post('/api/export')
def export(data:Document,format:Literal['pdf','md','txt'],content:Literal['summary','transcript','full']):
    if not data.summary and content!='transcript':
        raise HTTPException(409,'Нет конспекта.')
    from types import SimpleNamespace
    output=render(SimpleNamespace(**data.model_dump()),format,content)
    return Response(output,media_type={'pdf':'application/pdf','md':'text/markdown','txt':'text/plain'}[format])
