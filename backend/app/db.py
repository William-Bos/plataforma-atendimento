from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import configuracao


class Base(DeclarativeBase):
    pass


motor = create_engine(configuracao().database_url, pool_pre_ping=True)
FabricaSessao = sessionmaker(bind=motor, expire_on_commit=False)


def sessao_banco() -> Iterator[Session]:
    with FabricaSessao() as sessao:
        yield sessao
