import subprocess
import pytest
from backend.config import binary
from backend.services.video_processor import probe
from backend.services.audio_extractor import extract
from backend.services.yandex_disk import check
from backend.services.exporters import render
from backend.database import Meeting

@pytest.mark.parametrize('ext',['mp4','webm'])
def test_video(tmp_path,ext):
    path=tmp_path/('test.'+ext)
    subprocess.run([binary('ffmpeg'),'-loglevel','error','-f','lavfi','-i','color=size=160x120','-f','lavfi','-i','sine','-t','2',path],check=True)
    assert 1.9<probe(path)<2.1
    assert extract(path).stat().st_size>1000
    from backend.services import video_processor
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(video_processor,'maximum',1)
        with pytest.raises(ValueError): probe(path)

def test_private():
    for url in ['https://127.0.0.1','https://disk.yandex.ru@localhost','https://disk.yandex.ru.example.org']:
        with pytest.raises(ValueError): check(url)

@pytest.mark.parametrize('fmt',['md','txt','pdf'])
def test_export(fmt):
    m=Meeting(name='файл',date='2026-12-16',duration=60,title='Название',transcript='Речь '*4000,summary=dict(overview='Обзор',topics=[],decisions=[],questions=[],tasks=[dict(description='Задача',owner=None,deadline=None)]))
    result=render(m,fmt,'full')
    assert result.startswith(b'%PDF') if fmt=='pdf' else 'Речь' in result and 'Задача' in result
