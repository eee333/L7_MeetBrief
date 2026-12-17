import ipaddress,socket,httpx
from urllib.parse import urlsplit,urljoin,parse_qs
from ..config import cfg,limit

public={'disk.yandex.ru','disk.yandex.com','disk.360.yandex.ru','yadi.sk','disk.yandex.kz','disk.yandex.by'}
def check(url,google=False):
    u=urlsplit(url)
    h=u.hostname or ''
    if google:
        allowed=h in {'drive.google.com','drive.usercontent.google.com','docs.google.com'} or h.endswith('.googleusercontent.com')
    else:
        allowed=h in public or h in {'cloud-api.yandex.net','downloader.disk.yandex.ru','downloader.disk.yandex.com'} or h.endswith(('.disk.yandex.net','.storage.yandex.net','.storage.yandexcloud.net'))
    if u.scheme!='https' or u.username is not None or u.port not in (None,443) or u.netloc.lower()!=h or not allowed:
        raise ValueError('Нужна HTTPS-ссылка Яндекс Диска или Google Диска.')
    if any(not ipaddress.ip_address(a[4][0]).is_global for a in socket.getaddrinfo(h,443)):
        raise ValueError('Запрещённый адрес')
    return u

def verify(r):
    if r.is_error:
        raise ValueError({403:'Доступ закрыт или исчерпан лимит скачиваний.',404:'Файл удалён или ссылка неверна.',429:'Превышен лимит скачиваний.',503:'Диск недоступен.'}.get(r.status_code,f'Ошибка диска ({r.status_code}).'))

def download(url,path,google=False,progress=None):
    from .google_drive import direct_link, confirmation, filename
    timeout=int(cfg['DOWNLOAD_TIMEOUT_SEC'])
    u=check(url,google)
    name=parse_qs(u.query).get('filename',[''])[0]
    expected=None
    transport=httpx.HTTPTransport(retries=2,trust_env=False)
    with httpx.Client(timeout=httpx.Timeout(timeout,connect=min(12,timeout)),trust_env=False,transport=transport) as c:
        if google:
            url=direct_link(u)
        elif u.hostname in public:
            api='https://cloud-api.yandex.net/v1/disk/public/resources'
            check(api)
            params={'public_key':url}
            r=c.get(api,params=params)
            verify(r)
            info=r.json()
            if info['type']!='file': raise ValueError('Выберите файл, а не папку')
            name=info['name']
            if not name.lower().endswith(('.mp4','.webm')): raise ValueError('Нужен MP4 или WebM')
            if info['size']>limit: raise ValueError('Файл слишком большой')
            expected=info['size']
            url=info.get('file')
            if not url:
                r=c.get(api+'/download',params=params)
                verify(r)
                url=r.json()['href']
        for _ in range(6):
            check(url,google)
            with c.stream('GET',url) as r:
                if r.is_redirect:
                    url=urljoin(url,r.headers['location'])
                    continue
                verify(r)
                if google and 'text/html' in r.headers.get('content-type','').lower():
                    url=confirmation(r)
                    continue
                if google:
                    name=filename(r) or 'Google Диск'
                if int(r.headers.get('content-length',0))>limit: raise ValueError('Файл слишком большой')
                total=expected or int(r.headers.get('content-length',0))
                with path.open('wb') as f:
                    for chunk in r.iter_bytes(65536):
                        if f.tell()+len(chunk)>limit: raise ValueError('Файл слишком большой')
                        f.write(chunk)
                        if progress: progress(f.tell(),total)
                if expected is not None and path.stat().st_size!=expected:
                    raise ValueError('Видео скачано не полностью.')
                return name or 'Яндекс Диск'
    raise ValueError('Слишком много перенаправлений')
