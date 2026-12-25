"""Database engine and base class."""
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase

from src.backend.app import config


class Base(DeclarativeBase):
    pass


def make_engine(url: str | None = None):
    return create_engine(url or config.DATABASE_URL)
