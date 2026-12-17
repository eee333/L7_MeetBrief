import httpx
import pytest
from backend import main
from backend.services import yandex_disk as disk


@pytest.fixture
def simulate(monkeypatch, tmp_path):
    monkeypatch.setattr(main, 'temp', tmp_path)
    monkeypatch.setattr(disk.socket, 'getaddrinfo', lambda *_: [(0,0,0,'',('8.8.8.8',443))])
    monkeypatch.setattr(main, 'enqueue', lambda path,name,source: (path.read_bytes(),name,source))
    def setup(handler):
        monkeypatch.setattr(httpx, 'HTTPTransport', lambda **kw: httpx.MockTransport(handler))
    return setup


def test_yandex_ru_redirect(simulate):
    from uuid import uuid4
    token=uuid4()
    def handler(req):
        if req.url.host == 'cloud-api.yandex.net':
            return httpx.Response(200,json=dict(type='file',name='clip.mp4',size=3,
                file='https://downloader.disk.yandex.ru/download/test'))
        if req.url.host == 'downloader.disk.yandex.ru':
            return httpx.Response(302,headers={'location':'https://mds.storage.yandex.net/test'})
        assert req.url.host == 'mds.storage.yandex.net'
        return httpx.Response(200,content=b'abc')
    simulate(handler)
    assert main.ingest(url='https://disk.yandex.ru/i/test',token=token)['id'] == (b'abc','clip.mp4','Яндекс Диск')
    assert main.progress(token)=={}


@pytest.mark.parametrize('path',['file/d/abcdef123456/view?usp=sharing','open?id=abcdef123456','uc?id=abcdef123456'])
def test_google(simulate,path):
    def handler(req):
        assert req.url.host == 'drive.usercontent.google.com'
        assert req.url.params['id'] == 'abcdef123456'
        if 'confirm' not in req.url.params:
            return httpx.Response(200,headers={'content-type':'text/html'},text="""
            <form id="download-form" action="https://drive.usercontent.google.com/download">
            <input type="hidden" name="id" value="abcdef123456">
            <input type="hidden" name="confirm" value="t">
            </form>""")
        return httpx.Response(200,headers={'content-disposition':'attachment; filename="clip.webm"'},content=b'abc')
    simulate(handler)
    assert main.ingest(url='https://drive.google.com/'+path)['id'] == (b'abc','clip.webm','Google Диск')


@pytest.mark.parametrize('response',[
    httpx.Response(302,headers={'location':'https://127.0.0.1/local'}),
    httpx.Response(200,headers={'content-type':'text/html'},text='Sign in'),
    httpx.Response(403),
    httpx.Response(200,content=b'12345'),
])
def test_rejected(simulate,response,monkeypatch,tmp_path):
    monkeypatch.setattr(disk,'limit',4)
    simulate(lambda req: response)
    with pytest.raises(main.HTTPException):
        main.ingest(url='https://drive.google.com/open?id=abcdef123456')
    assert not list(tmp_path.iterdir())


def test_progress_during_slow_transfer(simulate, tmp_path):
    from uuid import uuid4
    token = uuid4()
    chunk = b'x' * 65536

    def stream():
        yield chunk
        assert main.progress(token) == {'size': len(chunk), 'total': 2*len(chunk)}
        yield chunk

    simulate(lambda req: httpx.Response(200, content=stream(),
        headers={'Content-Length': str(2*len(chunk))}))
    result = main.ingest(url='https://drive.google.com/open?id=abcdef123456',token=token)
    assert result['id'][0] == chunk*2
    assert main.progress(token) == {}
