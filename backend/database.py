from sqlalchemy import create_engine, Column, String, JSON, Integer, Float
from sqlalchemy.orm import declarative_base, sessionmaker
from .config import db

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
    duration=Column(Float)
    status=Column(String)
    error=Column(String)
    speech=Column(String)
    model=Column(String)
    transcript=Column(String)
    summary=Column(JSON)

engine=create_engine('sqlite:///'+db.as_posix())
Session=sessionmaker(engine,expire_on_commit=False)
def save(i,**values):
    with Session.begin() as s:
        s.query(Meeting).filter_by(id=i).update(values)
