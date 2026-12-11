from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import Field, field_validator
from sqlalchemy import select

from app.dependencias import Banco, exige
from app.esquemas import Modelo
from app.modelos import FonteConhecimento
from app.servicos import conhecimento
from app.servicos.seguranca_conta import validar_texto_de_arquivo

rotas = APIRouter(prefix="/api/conhecimento", tags=["base de conhecimento"])
Acesso = exige("conhecimento")
TipoFonte = Literal["faq", "documento", "site"]


class FonteEntrada(Modelo):
    titulo: str = Field(min_length=1, max_length=160)
    tipo: TipoFonte
    referencia: str | None = Field(default=None, max_length=1000)
    conteudo: str = Field(default="", max_length=conhecimento.LIMITE_CONTEUDO)

    @field_validator("conteudo")
    @classmethod
    def _texto(cls, valor: str) -> str:
        return validar_texto_de_arquivo(valor)

    @field_validator("titulo", mode="before")
    @classmethod
    def limpar_titulo(cls, titulo):
        return titulo.strip() if isinstance(titulo, str) else titulo


class FonteSaida(Modelo):
    id: int
    titulo: str
    tipo: TipoFonte
    referencia: str | None
    criada_em: datetime


class FonteDetalhe(FonteSaida):
    conteudo: str


class TrechoSaida(Modelo):
    fonte: FonteSaida
    texto: str


def _fonte(banco: Banco, codigo: int) -> FonteConhecimento:
    fonte = banco.get(FonteConhecimento, codigo, with_for_update=True)
    if fonte is None:
        raise HTTPException(404, "Fonte não encontrada")
    return fonte


def _salvar(banco: Banco, dados: FonteEntrada, codigo: int | None = None) -> FonteSaida:
    try:
        conteudo = conhecimento.ler_site(dados.referencia or "") if dados.tipo == "site" else dados.conteudo
        fonte = _fonte(banco, codigo) if codigo else FonteConhecimento()
        fonte.titulo, fonte.tipo, fonte.referencia = dados.titulo, dados.tipo, dados.referencia
        fonte.conteudo = conteudo
        banco.add(fonte)
        conhecimento.substituir_trechos(banco, fonte, conteudo)
        banco.commit()
    except conhecimento.ErroConhecimento as erro:
        raise HTTPException(422, str(erro)) from erro
    return FonteSaida.model_validate(fonte)


@rotas.get("")
def listar(banco: Banco, _: Acesso) -> list[FonteSaida]:
    return [
        FonteSaida.model_validate(fonte)
        for fonte in banco.scalars(select(FonteConhecimento).order_by(FonteConhecimento.id.desc()).limit(200))
    ]


@rotas.get("/buscar")
def buscar(banco: Banco, _: Acesso, pergunta: Annotated[str, Query(min_length=1, max_length=400)]) -> list[TrechoSaida]:
    return [
        TrechoSaida(fonte=FonteSaida.model_validate(fonte), texto=trecho.texto)
        for fonte, trecho in conhecimento.buscar(banco, pergunta.strip())
    ]


@rotas.post("", status_code=201)
def criar(dados: FonteEntrada, banco: Banco, _: Acesso) -> FonteSaida:
    return _salvar(banco, dados)


@rotas.get("/{codigo}")
def detalhe(codigo: int, banco: Banco, _: Acesso) -> FonteDetalhe:
    fonte = banco.get(FonteConhecimento, codigo)
    if fonte is None:
        raise HTTPException(404, "Fonte não encontrada")
    return FonteDetalhe.model_validate(fonte)


@rotas.put("/{codigo}")
def editar(codigo: int, dados: FonteEntrada, banco: Banco, _: Acesso) -> FonteSaida:
    return _salvar(banco, dados, codigo)


@rotas.delete("/{codigo}", status_code=204)
def remover(codigo: int, banco: Banco, _: Acesso) -> None:
    banco.delete(_fonte(banco, codigo))
    banco.commit()
