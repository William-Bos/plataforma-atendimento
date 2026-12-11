"""Validação offline das licenças da instalação."""

import base64
import json
from datetime import date
from typing import Literal

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.config import configuracao
from app.db import FabricaSessao
from app.esquemas import Modelo
from app.modelos import Empresa
from app.relogio import agora

Edicao = Literal["conecta", "oficial"]


class DadosLicenca(BaseModel):
    versao: Literal[1] = 1
    instalacao: str = Field(pattern=r"^[0-9a-f]{32}$")
    vence_em: date
    edicoes: set[Edicao] = Field(min_length=1)


class EstadoLicenca(Modelo):
    estado: Literal["desativada", "pendente", "ativa", "vencida", "invalida"]
    instalacao: str
    vence_em: date | None = None
    edicoes: list[Edicao] = Field(default_factory=list)


def _codificar(dados: bytes) -> str:
    return base64.urlsafe_b64encode(dados).decode().rstrip("=")


def _decodificar(texto: str) -> bytes:
    return base64.b64decode(texto + "=" * (-len(texto) % 4), altchars=b"-_", validate=True)


def emitir(dados: DadosLicenca, chave: Ed25519PrivateKey) -> str:
    payload = json.dumps({
        "versao": dados.versao, "instalacao": dados.instalacao,
        "vence_em": dados.vence_em.isoformat(), "edicoes": sorted(dados.edicoes),
    }, separators=(",", ":")).encode()
    return _codificar(payload) + "." + _codificar(chave.sign(payload))


def verificar(token: str | None) -> EstadoLicenca:
    config = configuracao()
    instalacao = config.licenca_instalacao
    if not config.licenca_chave_publica:
        return EstadoLicenca(estado="desativada", instalacao=instalacao)
    if not token:
        return EstadoLicenca(estado="pendente", instalacao=instalacao)
    try:
        if len(token) > 4096:
            raise ValueError
        payload, assinatura = map(_decodificar, token.split("."))
        chave = Ed25519PublicKey.from_public_bytes(bytes.fromhex(config.licenca_chave_publica))
        chave.verify(assinatura, payload)
        dados = DadosLicenca.model_validate_json(payload)
        if dados.instalacao != instalacao:
            raise ValueError
    except (InvalidSignature, ValueError):
        return EstadoLicenca(estado="invalida", instalacao=instalacao)
    estado = "ativa" if dados.vence_em >= agora().date() else "vencida"
    return EstadoLicenca(estado=estado, instalacao=instalacao, vence_em=dados.vence_em, edicoes=sorted(dados.edicoes))


def operacao_liberada(edicao: Edicao | None = None) -> bool:
    if not configuracao().licenca_chave_publica:
        return True
    with FabricaSessao() as banco:
        estado = verificar(banco.scalar(select(Empresa.licenca_assinada)))
    return estado.estado == "ativa" and (edicao is None or edicao in estado.edicoes)
