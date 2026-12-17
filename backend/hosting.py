"""Routes and access control for the single-owner Vercel installation."""
import hashlib
import hmac
import os
import secrets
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


def signature(secret,stamp):
    return hmac.new(secret.encode(),('meetbrief:'+stamp).encode(),hashlib.sha256).hexdigest()


def valid(secret,cookie):
    stamp,_,mac=cookie.partition('.')
    return (stamp.isascii() and stamp.isdigit() and len(stamp)<=11
            and int(stamp)>time.time() and mac.isascii() and secrets.compare_digest(signature(secret,stamp),mac))


def install(app):
    @app.middleware('http')
    async def protect(req:Request,call_next):
        secret=os.getenv('MEETBRIEF_PASSWORD','')
        if len(secret)<16:
            return JSONResponse({'detail':'Задайте MEETBRIEF_PASSWORD длиной от 16 символов.'},503)
        path=req.url.path
        if req.method!='GET' and req.headers.get('origin') not in (None,'https://'+req.headers['host']):
            return Response(status_code=403)
        if path=='/api/login' and req.method=='POST':
            if not secrets.compare_digest(await req.body(),secret.encode()):
                return JSONResponse({'detail':'Неверный пароль.'},401)
            stamp=str(int(time.time())+43200)
            response=JSONResponse({'ok':True})
            response.set_cookie('__Host-meetbrief',stamp+'.'+signature(secret,stamp),
                                secure=True,httponly=True,samesite='strict',max_age=43200)
            return response
        if not valid(secret,req.cookies.get('__Host-meetbrief','')):
            return JSONResponse({'detail':'Введите пароль MeetBrief.'},401)
        response=await call_next(req)
        response.headers['Cache-Control']='private, no-store'
        return response

    @app.post('/api/logout')
    def logout(response:Response):
        response.delete_cookie('__Host-meetbrief',secure=True,httponly=True,samesite='strict')
        return {}

app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
install(app)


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
