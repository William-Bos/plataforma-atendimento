from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import Field
from sqlalchemy import select

from app.dependencias import Banco, exige
from app.esquemas import Modelo
from app.modelos import AprendizadoIA
from app.servicos.memoria_ia import chave_pergunta

rotas = APIRouter(prefix="/api/aprendizado-ia", tags=["aprendizado de IA"])
Acesso = exige("ia")
Estado = Literal["pendente", "aprovada", "rejeitada"]


class AprendizadoSaida(Modelo):
    id: int
    assistente_id: int
    pergunta: str
    resposta: str
    estado: Estado
    origem: str
    parecer: str | None


class Revisao(Modelo):
    estado: Literal["aprovada", "rejeitada"]
    pergunta: str = Field(max_length=6000)
    resposta: str = Field(max_length=6000)


@rotas.get("")
def listar(banco: Banco, _: Acesso, estado: Estado = "pendente") -> list[AprendizadoSaida]:
    consulta = select(AprendizadoIA).where(AprendizadoIA.estado == estado).order_by(AprendizadoIA.id.desc()).limit(100)
    return [AprendizadoSaida.model_validate(item) for item in banco.scalars(consulta)]


@rotas.put("/{codigo}")
def revisar(codigo: int, dados: Revisao, banco: Banco, _: Acesso) -> AprendizadoSaida:
    item = banco.get(AprendizadoIA, codigo, with_for_update=True)
    if item is None:
        raise HTTPException(404, "Registro de aprendizado não encontrado")
    pergunta, resposta = dados.pergunta.strip(), dados.resposta.strip()
    if dados.estado == "aprovada" and (not pergunta or not resposta):
        raise HTTPException(422, "Preencha a pergunta e a resposta antes de aprovar")
    item.pergunta, item.resposta = pergunta, resposta
    item.chave_pergunta, item.estado = chave_pergunta(pergunta), dados.estado
    banco.commit()
    return AprendizadoSaida.model_validate(item)
