from hmac import compare_digest
from typing import Annotated

import httpx
from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, text

from app.canais import conecta
from app.config import configuracao
from app.dependencias import Banco, Gestor
from app.modelos import Canal, Empresa, TipoCanal
from app.servicos.atendimento import Atendimento

rotas = APIRouter(prefix="/api/conecta", tags=["conecta"])


class EntradaConecta(BaseModel):
    id: str = Field(min_length=1, max_length=120)
    conta: str = Field(pattern=r"^[0-9]{8,15}$")
    telefone: str = Field(pattern=r"^[0-9]{8,15}$")
    nome: str = Field(max_length=120)
    texto: str = Field(min_length=1, max_length=65536)


@rotas.get("/estado")
def estado(_: Gestor) -> dict:
    if not conecta.configurado():
        return {"estado": "indisponivel"}
    try:
        return conecta.chamar("GET", "/estado")
    except httpx.HTTPError:
        return {"estado": "fora_do_ar"}


@rotas.post("/parear")
def parear(banco: Banco, _: Gestor) -> dict:
    if not conecta.configurado():
        raise HTTPException(409, "Conecta está indisponível nesta instalação")
    canal = banco.scalar(select(Canal).where(Canal.tipo == TipoCanal.CONECTA))
    try:
        return conecta.chamar("POST", "/parear", json={"conta": canal.numero if canal else None})
    except httpx.HTTPError as erro:
        raise HTTPException(503, "O serviço do WhatsApp está indisponível") from erro


@rotas.post("/entrada", status_code=204)
def entrada(dados: EntradaConecta, banco: Banco, authorization: Annotated[str | None, Header()] = None) -> None:
    token = configuracao().conecta_token
    if not token or not compare_digest((authorization or "").encode(), f"Bearer {token}".encode()):
        raise HTTPException(401, "Credencial de integração inválida")
    if not dados.texto.strip() or banco.scalar(select(Empresa.id)) is None:
        return
    banco.execute(text("SELECT pg_advisory_xact_lock(hashtext('canal:conecta'))"))
    canal = banco.scalar(select(Canal).where(Canal.tipo == TipoCanal.CONECTA))
    if canal is not None and (canal.numero != dados.conta or not canal.ativo):
        return
    if canal is None:
        canal = Canal(tipo=TipoCanal.CONECTA, nome="WhatsApp Conecta", numero=dados.conta)
        banco.add(canal)
        banco.flush()
    atendimento = Atendimento(banco)
    atendimento.receber(
        canal, dados.telefone, dados.nome, dados.texto.strip(),
        id_externo=f"conecta:{dados.conta}:{dados.telefone}:{dados.id}",
    )
    banco.commit()
