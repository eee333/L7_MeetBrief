from sqlalchemy import create_engine, Column, String, JSON, Integer, Float
from sqlalchemy.orm import declarative_base, sessionmaker
from .config import db, hosted
from sqlalchemy import LargeBinary
import os

Base = declarative_base()
class Meeting(Base):
    __tablename__='meetings'
    __table_args__={'sqlite_autoincrement':True}
    id=Column(Integer,primary_key=True)
    digest=Column(String,unique=True)
    name=Column(String)
    title=Column(String)
    source=Column(String)
    date=Column(String)
    if hosted:
        started_at=Column(Float)
    duration=Column(Float)
    status=Column(String)
    error=Column(String)
    speech=Column(String)
    model=Column(String)
    transcript=Column(String)
    summary=Column(JSON)

class Part(Base):
    __tablename__='meetbrief_parts'
    token=Column(String,primary_key=True)
    number=Column(Integer,primary_key=True)
    created=Column(Float,nullable=False)
    payload=Column(LargeBinary,nullable=False)

if hosted:
    from sqlalchemy.engine import make_url
    from sqlalchemy.pool import NullPool
    url=make_url(os.environ['DATABASE_URL'])
    if url.drivername not in ('postgres','postgresql','postgresql+psycopg'):
        raise RuntimeError('DATABASE_URL must point to PostgreSQL')
    engine=create_engine(url.set(drivername='postgresql+psycopg'),poolclass=NullPool,
                         connect_args={'prepare_threshold':None,'connect_timeout':12})
else:
    engine=create_engine('sqlite:///'+db.as_posix())
Session=sessionmaker(engine,expire_on_commit=False)
def save(i,**values):
    with Session.begin() as s:
        s.query(Meeting).filter_by(id=i).update(values)
