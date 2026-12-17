import subprocess
import uuid
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend import hosting
from backend.database import Base,Part
from backend.config import binary


def test_auth_and_parts(tmp_path,monkeypatch):
    password='testing-only-password'
    monkeypatch.setenv('MEETBRIEF_PASSWORD',password)
    engine=create_engine('sqlite:///'+(tmp_path/'db.sqlite').as_posix())
    Base.metadata.create_all(engine)
    session=sessionmaker(engine)
    monkeypatch.setattr(hosting,'initialize',lambda:None)
    monkeypatch.setattr(hosting,'temp',tmp_path)
    monkeypatch.setattr(hosting,'Session',session)
    monkeypatch.setattr(hosting,'CHUNK',3)
    monkeypatch.setattr(hosting,'enqueue',lambda path,*args:path.read_bytes().decode())
    app=FastAPI()
    hosting.install(app)
    url='/api/uploads/'+str(uuid.uuid4())
    with TestClient(app,base_url='https://testserver') as c:
        assert c.put(url+'/0',content=b'abc').status_code==401
        assert c.post('/api/login',content='bad').status_code==401
        assert c.post('/api/login',content=password).status_code==200
        assert c.put(url+'/0',content=b'abc',headers={'Origin':'https://outside.org'}).status_code==403
        assert c.put(url+'/0',content=b'abc').is_success
        assert c.put(url+'/1',content=b'de').is_success
        assert c.post(url,json=dict(name='abc.mp4',size=5)).json()=={'id':'abcde'}
        assert c.put(url+'/1',content=b'de').is_success
        assert c.post(url,json=dict(name='abc.mp4',size=5)).status_code==400
        with session() as s: assert s.query(Part).count()==0
        assert c.post('/api/logout').is_success
        assert c.delete(url).status_code==401
    engine.dispose()


@pytest.mark.parametrize('ext',['webm','mp4'])
def test_serverless_video(tmp_path,ext):
    pytest.importorskip('av')
    from backend.services.media import probe,extract
    path=tmp_path/('video.'+ext)
    subprocess.run([binary('ffmpeg'),'-loglevel','error','-f','lavfi','-i','color=size=160x120','-f','lavfi','-i','sine','-t','2',path],check=True)
    assert 1.9<probe(path)<2.1
    path=path.rename(tmp_path/'video')
    assert extract(path).stat().st_size>1000
