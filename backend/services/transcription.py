import httpx
from ..config import key,speech
def request(endpoint,**args):
    if not key: raise ValueError('Укажите OPENAI_API_KEY в настройках сервера и перезапустите приложение')
    with httpx.Client(base_url='https://api.openai.com/v1/',headers={'Authorization':'Bearer '+key},timeout=300,trust_env=False) as client:
        r=client.request('POST' if args else 'GET',endpoint,**args)
        if r.is_error: raise ValueError(f'OpenAI ({r.status_code}). Проверьте ключ, модели и лимиты.')
        return r.json()

def transcribe(audio):
    with audio.open('rb') as f:
        text=request('audio/transcriptions',data={'model':speech},files={'file':('audio.mp3',f,'audio/mpeg')})['text'].strip()
    if not text: raise ValueError('Речь не распознана')
    return text
