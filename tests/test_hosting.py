import subprocess
import pytest
from fastapi.testclient import TestClient
from backend import hosting
from backend.config import binary


def test_auth_and_export(monkeypatch):
    password='testing-only-password'
    monkeypatch.setenv('MEETBRIEF_PASSWORD',password)
    with TestClient(hosting.app,base_url='https://testserver') as c:
        assert c.get('/api/health').status_code==401
        assert c.post('/api/login',content='bad').status_code==401
        assert c.post('/api/login',content=password).status_code==200
        assert c.get('/api/health').json()['hosted']
        assert c.post('/api/export',headers={'Origin':'https://outside.org'}).status_code==403
        doc=dict(title='Тема',name='test',duration=5,date='2026-12-17',transcript='Тест')
        assert 'Тест' in c.post('/api/export?format=txt&content=transcript',json=doc).text
        assert c.post('/api/logout').is_success
        assert c.get('/api/health').status_code==401


@pytest.mark.parametrize('ext',['webm','mp4'])
def test_serverless_video(tmp_path,ext):
    pytest.importorskip('av')
    from backend.services.media import probe,extract
    path=tmp_path/('video.'+ext)
    subprocess.run([binary('ffmpeg'),'-loglevel','error','-f','lavfi','-i','color=size=160x120','-f','lavfi','-i','sine','-t','2',path],check=True)
    assert 1.9<probe(path)<2.1
    path=path.rename(tmp_path/'video')
    assert extract(path).stat().st_size>1000
