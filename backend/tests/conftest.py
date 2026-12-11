import os
from datetime import UTC, datetime, timedelta

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://postgres:postgres@localhost:5432/plataforma_teste")

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app import relogio as modulo_relogio  # noqa: E402
from app.db import Base, motor  # noqa: E402
from app.main import app  # noqa: E402


class RelogioFalso:
    def __init__(self) -> None:
        # quarta-feira, 10h em São Paulo: dentro do horário comercial
        self.momento = datetime(2026, 12, 9, 13, 0, tzinfo=UTC)

    def agora(self) -> datetime:
        return self.momento

    def avancar(self, **tempo) -> None:
        self.momento += timedelta(**tempo)


@pytest.fixture(scope="session", autouse=True)
def banco_migrado():
    with motor.begin() as conexao:
        conexao.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(Config(os.path.join(os.path.dirname(__file__), "..", "alembic.ini")), "head")
    yield


@pytest.fixture(autouse=True)
def limpar_banco():
    tabelas = ", ".join(t.name for t in Base.metadata.sorted_tables)
    with motor.begin() as conexao:
        conexao.execute(text(f"TRUNCATE {tabelas} RESTART IDENTITY CASCADE"))
    yield


@pytest.fixture(autouse=True)
def relogio(monkeypatch):
    falso = RelogioFalso()
    monkeypatch.setattr(modulo_relogio, "relogio", falso)
    return falso


@pytest.fixture
def cliente() -> TestClient:
    return TestClient(app)


@pytest.fixture
def gestor(cliente) -> dict:
    """Instala com o modelo de clínica e devolve os cabeçalhos do gestor."""
    resposta = cliente.post("/api/instalacao", json={
        "empresa": "Clínica Sorriso Pleno", "nome": "Helena Prado", "email": "helena@sorrisopleno.com.br",
        "senha": "senha-forte-1", "modelo": "clinica",
    })
    assert resposta.status_code == 201, resposta.text
    # Os testes pulam horas no relógio falso; sem isso a sessão cairia por inatividade. Os testes de
    # inatividade chamam `definir_inatividade(30)`.
    definir_inatividade(100_000)
    return {"Authorization": f"Bearer {resposta.json()['token']}"}


def definir_inatividade(minutos: int) -> None:
    from app.db import FabricaSessao

    with FabricaSessao() as banco:
        banco.execute(text("UPDATE empresa SET inatividade_minutos = :m"), {"m": minutos})
        banco.commit()


def entrar(cliente, email: str, senha: str) -> dict:
    resposta = cliente.post("/api/login", json={"email": email, "senha": senha})
    assert resposta.status_code == 200, resposta.text
    return {"Authorization": f"Bearer {resposta.json()['token']}"}


def criar_atendente(cliente, gestor, nome: str, email: str, filas: list[int], limite: int = 5) -> dict:
    resposta = cliente.post("/api/usuarios", headers=gestor, json={
        "nome": nome, "email": email, "perfil": "ATENDENTE", "senha": "senha-forte-2",
        "filas": filas, "limiteConversas": limite,
    })
    assert resposta.status_code == 201, resposta.text
    cabecalho = entrar(cliente, email, "senha-forte-2")
    return {"id": resposta.json()["id"], "h": cabecalho}


def cliente_escreve(cliente, cabecalho, texto: str, telefone: str = "5511988887777", nome: str = "Marina Souza"):
    resposta = cliente.post("/api/simulador/mensagens", headers=cabecalho,
                            json={"telefone": telefone, "nome": nome, "texto": texto})
    assert resposta.status_code == 202, resposta.text
    return resposta.json()["conversaId"]
