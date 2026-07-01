import os

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


DATABASE_URL = os.getenv("DATABASE_URL")
engine: Engine | None = None
SessionLocal: sessionmaker[Session] | None = None


class Base(DeclarativeBase):
    pass


def get_engine() -> Engine:
    global engine
    global SessionLocal

    if engine is not None:
        return engine

    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL environment variable is required")

    engine = create_engine(DATABASE_URL, future=True)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return engine


def get_session():
    if SessionLocal is None:
        get_engine()

    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()