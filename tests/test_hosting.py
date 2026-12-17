import subprocess
import pytest
from fastapi.testclient import TestClient
from backend import hosting
from backend.config import binary


def test_public_export():
    with TestClient(hosting.app,base_url='https://testserver') as c:
        assert c.get('/api/health').json()['hosted']
        assert c.post('/api/export',headers={'Origin':'https://outside.org'}).status_code==403
        doc=dict(title='Тема',name='test',duration=5,date='2026-12-17',transcript='Тест')
        assert 'Тест' in c.post('/api/export?format=txt&content=transcript',json=doc).text
        assert not c.cookies
        assert c.post('/api/login').status_code==404
        assert c.post('/api/logout').status_code==404


def test_public_analysis(monkeypatch):
    monkeypatch.setattr(hosting,'analyze',lambda text: {'title':text})
    monkeypatch.setattr(hosting,'_counts',{})
    monkeypatch.setattr(hosting.time,'monotonic',lambda:120)
    with TestClient(hosting.app,base_url='https://testserver') as c:
        for _ in range(12):
            r=c.post('/api/summary',json={'transcript':'Тест'})
            assert r.json()['summary']['title']=='Тест'
        assert c.post('/api/summary',json={'transcript':'Тест'}).status_code==429
        assert c.get('/api/health').is_success


@pytest.mark.parametrize('ext',['webm','mp4'])
def test_serverless_video(tmp_path,ext):
    pytest.importorskip('av')
    from backend.services.media import probe,extract
    path=tmp_path/('video.'+ext)
    subprocess.run([binary('ffmpeg'),'-loglevel','error','-f','lavfi','-i','color=size=160x120','-f','lavfi','-i','sine','-t','2',path],check=True)
    assert 1.9<probe(path)<2.1
    path=path.rename(tmp_path/'video')
    assert extract(path).stat().st_size>1000
