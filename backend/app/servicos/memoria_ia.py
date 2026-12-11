import hashlib
import unicodedata

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modelos import AprendizadoIA
from app.relogio import agora


def chave_pergunta(pergunta: str) -> str:
    texto = unicodedata.normalize("NFKC", pergunta.casefold())
    return hashlib.sha256(" ".join(texto.split()).encode()).hexdigest()


def resposta_aprovada(banco: Session, assistente_id: int, pergunta: str) -> str | None:
    return banco.scalar(
        select(AprendizadoIA.resposta).where(
            AprendizadoIA.assistente_id == assistente_id,
            AprendizadoIA.chave_pergunta == chave_pergunta(pergunta),
            AprendizadoIA.estado == "aprovada",
        ).order_by(AprendizadoIA.id.desc()).limit(1)
    )


def registrar_pendencia(banco: Session, assistente_id: int, pergunta: str) -> None:
    dados = insert(AprendizadoIA).values(
        assistente_id=assistente_id, pergunta=pergunta, chave_pergunta=chave_pergunta(pergunta),
        resposta="", origem="pendencia", estado="pendente", criado_em=agora(),
    )
    banco.execute(dados.on_conflict_do_nothing())
