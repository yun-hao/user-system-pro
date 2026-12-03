from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session

from app.config import get_database_url, STORAGE_TYPE

DATABASE_URL = get_database_url()
if STORAGE_TYPE=='sqlite':
    engine = create_engine(
        DATABASE_URL,
        #sqlite专用参数 关掉sqlite单线程限制
        connect_args={'check_same_thread': False},
    )
elif STORAGE_TYPE=='mysql':
    engine = create_engine(
        DATABASE_URL,
        #mysql专用防断连参数 每次从连接池借出连接前SQLalchemy会先ping一下,要是断了就自动重连
        pool_pre_ping=True,
    )

class Base(DeclarativeBase):
    pass


def get_db():
    with Session(engine) as session:
        yield session


