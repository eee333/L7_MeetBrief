from fastapi.testclient import TestClient
from backend import main
from backend.workers import jobs
from backend import database
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import time

def test_flow(tmp_path,monkeypatch):
    engine=create_engine('sqlite:///'+(tmp_path/'test.db').as_posix())
    session=sessionmaker(engine,expire_on_commit=False)
    for module in (main,jobs,database):
        monkeypatch.setattr(module,'Session',session)
    monkeypatch.setattr(main,'engine',engine)
    monkeypatch.setattr(main,'temp',tmp_path)
    monkeypatch.setattr(jobs,'probe',lambda p:2)
    monkeypatch.setattr(jobs,'extract',lambda p:p)
    calls=[]
    def speech(p):
        calls.append(p)
        return 'Тест'
    monkeypatch.setattr(jobs,'transcribe',speech)
    monkeypatch.setattr(jobs,'analyze',lambda t:1/0)
    with TestClient(main.app) as c:
        base='/api/meetings'
        def send(name):
            return c.post(base+'/upload',files={'file':(name,b'123')}).json()['id']
        i=send('a.mp4')
        url=base+'/'+str(i)
        def wait():
            for _ in range(100):
                data=c.get(url).json()
                if data['status'] in ['Ошибка','Готово']: return data
                time.sleep(.03)
        assert wait()['transcript']=='Тест'
        monkeypatch.setattr(jobs,'analyze',lambda t:{'title':'Тест'})
        assert c.post(url+'/retry').is_success
        assert wait()['status']=='Готово'
        assert send('b.mp4')==i and len(calls)==1
        assert c.get(base).json()[0]['title']=='Тест'
        assert c.delete(url).is_success
    engine.dispose()
