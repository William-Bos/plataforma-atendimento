from hmac import compare_digest
from typing import Annotated

import httpx
from fastapi import APIRouter, Header, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select, text

from app.canais import conecta
from app.config import configuracao
from app.dependencias import Banco, Logado, exige
from app.modelos import Canal, Empresa, TipoCanal
from app.servicos.atendimento import Atendimento

rotas = APIRouter(prefix="/api/conecta", tags=["conecta"])
Acesso = exige("canais")


class EntradaConecta(BaseModel):
    id: str = Field(min_length=1, max_length=120)
    conta: str = Field(pattern=r"^[0-9]{8,15}$")
    telefone: str = Field(pattern=r"^[0-9]{8,15}$")
    nome: str = Field(max_length=120)
    texto: str = Field(min_length=1, max_length=65536)


class AjustesConecta(BaseModel):
    digitando: bool
    intervalo: int = Field(ge=0, le=60)


def _estado() -> dict:
    if not conecta.configurado():
        return {"estado": "indisponivel"}
    try:
        return conecta.chamar("GET", "/estado")
    except httpx.HTTPError:
        return {"estado": "fora_do_ar"}


@rotas.get("/estado")
def estado(resposta: Response, _: Acesso) -> dict:
    resposta.headers["Cache-Control"] = "no-store"
    return _estado()


@rotas.get("/estado-atendimento")
def estado_atendimento(banco: Banco, _: Logado) -> dict:
    canal_ativo = banco.scalar(select(Canal.id).where(Canal.tipo == TipoCanal.CONECTA, Canal.ativo))
    estado = _estado() if canal_ativo else {"estado": "indisponivel"}
    return {"estado": estado["estado"]}


@rotas.get("/ajustes")
def ajustes(banco: Banco, _: Acesso) -> AjustesConecta:
    empresa = Atendimento(banco).empresa()
    return AjustesConecta(digitando=empresa.conecta_digitando, intervalo=empresa.conecta_intervalo)


@rotas.put("/ajustes")
def salvar_ajustes(dados: AjustesConecta, banco: Banco, _: Acesso) -> AjustesConecta:
    empresa = Atendimento(banco).empresa()
    empresa.conecta_digitando = dados.digitando
    empresa.conecta_intervalo = dados.intervalo
    banco.commit()
    return dados


@rotas.post("/parear")
def parear(resposta: Response, banco: Banco, _: Acesso) -> dict:
    if not conecta.configurado():
        raise HTTPException(409, "Conecta está indisponível nesta instalação")
    canal = banco.scalar(select(Canal).where(Canal.tipo == TipoCanal.CONECTA))
    resposta.headers["Cache-Control"] = "no-store"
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
