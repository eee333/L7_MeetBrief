import re
from email.message import Message
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlencode

HOSTS = {'drive.google.com', 'docs.google.com', 'drive.usercontent.google.com'}
DOWNLOAD = 'https://drive.usercontent.google.com/download'


def direct_link(u):
    query = parse_qs(u.query)
    match = re.fullmatch(r'/file/(?:u/\d+/)?d/([\w-]+)(?:/view|/preview|/edit)?/?', u.path)
    if match:
        file_id = match[1]
    elif u.path in ('/open', '/uc', '/download'):
        file_id = query.get('id', [''])[0]
    else:
        raise ValueError('Нужна ссылка на отдельный файл Google Диска.')
    if not re.fullmatch(r'[a-zA-Z0-9_-]{10,200}', file_id):
        raise ValueError('Некорректный идентификатор файла Google Диска.')
    params = {'id': file_id, 'export': 'download'}
    if 'resourcekey' in query:
        params['resourcekey'] = query['resourcekey'][0]
    return DOWNLOAD + '?' + urlencode(params)


class DownloadForm(HTMLParser):
    active = False

    def __init__(self):
        super().__init__()
        self.params = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'form':
            self.active = attrs.get('id') == 'download-form' and attrs.get('action') == DOWNLOAD
        if tag == 'input' and self.active and attrs.get('type') == 'hidden':
            if attrs.get('name') in {'id', 'export', 'confirm', 'uuid', 'at', 'resourcekey'}:
                self.params[attrs['name']] = attrs.get('value')

    def handle_endtag(self, tag):
        if tag == 'form':
            self.active = False


def confirmation(response):
    form = DownloadForm()
    for chunk in response.iter_bytes(16384):
        form.feed(chunk.decode('utf-8', errors='replace'))
        if response.num_bytes_downloaded > 262144:
            break
    params = form.params
    if not params.get('confirm') or not params.get('id') or params.get('id') != response.url.params.get('id'):
        raise ValueError('Google Диск не разрешил скачивание. Проверьте доступ по ссылке и лимит загрузок.')
    return DOWNLOAD + '?' + urlencode(params)


def filename(response):
    message = Message()
    message['Content-Disposition'] = response.headers.get('content-disposition', '')
    return re.split(r'[/\\]', message.get_filename() or '')[-1]
