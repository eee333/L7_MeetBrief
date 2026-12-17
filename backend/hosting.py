"""Routes and access control for the single-owner Vercel installation."""
import hashlib
import hmac
import os
import secrets
import tempfile
import time
from functools import lru_cache
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool

from .config import temp,limit
from .database import engine,Base,Session,Part
from .workers.jobs import enqueue

CHUNK=3*1024*1024


class Finish(BaseModel):
    name:str=Field(min_length=1,max_length=255)
    size:int=Field(gt=0,le=limit)


def signature(secret,stamp):
    return hmac.new(secret.encode(),('meetbrief:'+stamp).encode(),hashlib.sha256).hexdigest()


def valid(secret,cookie):
    stamp,_,mac=cookie.partition('.')
    return (stamp.isascii() and stamp.isdigit() and len(stamp)<=11
            and int(stamp)>time.time() and mac.isascii() and secrets.compare_digest(signature(secret,stamp),mac))


@lru_cache(maxsize=1)
def initialize():
    with engine.begin() as conn:
        conn.execute(text('SELECT pg_advisory_xact_lock(17481221)'))
        Base.metadata.create_all(conn)


def cleanup():
    with Session.begin() as s:
        s.query(Part).filter(Part.created<time.time()-86400).delete()
        s.execute(text("""UPDATE meetings SET status='Ошибка',error='Обработка прервана. Повторите попытку.'
                          WHERE status NOT IN ('Готово','Ошибка')
                          AND started_at < :cutoff"""),{'cutoff':time.time()-600})


def store(token,number,data):
    if number<0 or not 0<len(data)<=CHUNK or number*CHUNK+len(data)>limit:
        raise HTTPException(413,'Недопустимый размер части видео.')
    with Session.begin() as s:
        s.merge(Part(token=str(token),number=number,payload=data,created=time.time()))


def discard(token:UUID):
    with Session.begin() as s:
        s.query(Part).filter_by(token=str(token)).delete()


def finish(token:UUID,info:Finish):
    if not info.name.lower().endswith(('.mp4','.webm')):
        raise HTTPException(400,'Нужен MP4 или WebM.')
    with tempfile.TemporaryDirectory(dir=temp,prefix='mb-') as folder:
        path=Path(folder)/'video'
        try:
            with Session() as s,path.open('wb') as out:
                rows=s.query(Part).filter_by(token=str(token)).order_by(Part.number).yield_per(1)
                for i,row in enumerate(rows):
                    if row.number!=i or len(row.payload)!=min(CHUNK,info.size-out.tell()):
                        raise HTTPException(400,'Повреждённая часть файла.')
                    out.write(row.payload)
                if out.tell()!=info.size:
                    raise HTTPException(400,'Загрузка не завершена.')
        finally:
            discard(token)
        try:
            return dict(id=enqueue(path,info.name,'Компьютер'))
        except ValueError as exc:
            raise HTTPException(400,str(exc)) from None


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
        cron=os.getenv('CRON_SECRET','')
        scheduled=path=='/api/cleanup' and cron and secrets.compare_digest(
            req.headers.get('authorization','').encode(),('Bearer '+cron).encode())
        if not scheduled and not valid(secret,req.cookies.get('__Host-meetbrief','')):
            return JSONResponse({'detail':'Введите пароль MeetBrief.'},401)
        await run_in_threadpool(initialize)
        if path in ('/api/health','/api/cleanup'):
            await run_in_threadpool(cleanup)
        response=await call_next(req)
        response.headers['Cache-Control']='private, no-store'
        return response

    @app.get('/api/cleanup')
    def scheduled_cleanup():
        return {'ok':True}

    @app.post('/api/logout')
    def logout(response:Response):
        response.delete_cookie('__Host-meetbrief',secure=True,httponly=True,samesite='strict')
        return {}

    @app.put('/api/uploads/{token}/{number}')
    async def put(token:UUID,number:int,req:Request):
        await run_in_threadpool(store,token,number,await req.body())
        return {}

    app.post('/api/uploads/{token}')(finish)
    app.delete('/api/uploads/{token}')(discard)
